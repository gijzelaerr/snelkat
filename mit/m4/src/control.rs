// SPDX-License-Identifier: MIT
//! Literal Fourier sums on a rank-one decomposition of the spread grid.
//! A sample contributes an outer product of three finite vectors. Transform
//! each vector by the DFT definition before adding the sample to the image.
//! This streams the layers of one footprint at a time, including both wings.
use super::*;
use std::f64::consts::{FRAC_PI_2, TAU};
mod plane;
pub(crate) mod planner;
pub(crate) mod tiled;

fn cis(turns: f64) -> Z<f64> {
    let (s, c) = (TAU * (turns - turns.round())).sin_cos();
    Z::new(c, s)
}
fn sign(flip: bool) -> f64 {
    if flip {
        -1.
    } else {
        1.
    }
}
fn centered(i: usize, n: usize) -> f64 {
    i as f64 - (n / 2) as f64
}

#[derive(Default, Clone, Copy)]
struct Sum {
    value: f64,
    low: f64,
}
impl Sum {
    fn add(&mut self, x: f64) {
        let t = self.value + x;
        self.low += if self.value.abs() >= x.abs() {
            (self.value - t) + x
        } else {
            (x - t) + self.value
        };
        self.value = t;
    }
    fn total(self) -> f64 {
        self.value + self.low
    }
}

fn kernel(k: KernelRow, s: f64) -> f64 {
    let t = 2. * s / k.w as f64;
    if t.abs() > 1. {
        0.
    } else {
        (k.beta * ((1. - t * t).sqrt() - 1.)).exp()
    }
}
// [centre-W/2, centre+W/2). Integer centres include the left endpoint.
struct Window {
    start: i64,
    taps: Vec<f64>,
}
impl Window {
    fn new(k: KernelRow, c: f64) -> Self {
        let start = if k.w % 2 == 1 {
            planner::first(c, k.w)
        } else {
            c.ceil() as i64 - (k.w / 2) as i64
        };
        let taps = (0..k.w)
            .map(|i| kernel(k, (start + i as i64) as f64 - c))
            .collect();
        Self { start, taps }
    }
    fn axis(&self, n: usize, padded: usize) -> Vec<Z<f64>> {
        (0..n)
            .map(|i| {
                let h = i as i128 - (n / 2) as i128;
                let modulus = padded as i128;
                self.taps
                    .iter()
                    .enumerate()
                    .map(|(j, &a)| {
                        let bin = (self.start as i128 + j as i128).rem_euclid(modulus);
                        cis(((bin * h) % modulus) as f64 / padded as f64) * a
                    })
                    .sum()
            })
            .collect()
    }
    fn screen(&self, p: &Pixel) -> Z<f64> {
        // Horner evaluation of sum_t K(t-H) exp(2 pi i tZ).
        let mut poly = Z::default();
        for &a in self.taps.iter().rev() {
            poly = poly * p.step + a
        }
        cis(self.start as f64 * p.z) * poly
    }
}

fn legendre(n: usize, x: f64) -> (f64, f64) {
    let (mut p, mut last) = (1., 0.);
    for j in 1..=n {
        let m = j as f64;
        (p, last) = (((2. * m - 1.) * x * p - (m - 1.) * last) / m, p);
    }
    (p, n as f64 * (last - x * p) / (1. - x * x))
}
struct Response(Vec<(f64, f64)>);
impl Response {
    fn new(k: KernelRow, n: usize) -> Self {
        // Positive half of an even integral, s = W sin(theta)/2.
        // The substitution removes the square root at the endpoints.
        Self(
            (0..n / 2)
                .map(|i| {
                    let mut x = (std::f64::consts::PI * (i as f64 + 0.75) / (n as f64 + 0.5)).cos();
                    for _ in 0..20 {
                        let (p, d) = legendre(n, x);
                        let next = x - p / d;
                        if next == x {
                            break;
                        }
                        x = next;
                    }
                    let d = legendre(n, x).1;
                    let weight = 2. / ((1. - x * x) * d * d);
                    let theta = FRAC_PI_2 * x;
                    let (sin, cos) = theta.sin_cos();
                    let s = k.w as f64 * sin / 2.;
                    // Avoid losing the leading digits of cos(theta)-1 near
                    // the origin. Nyquist responses subtract nearly equal sums.
                    let exponent = -2. * k.beta * (theta / 2.).sin().powi(2);
                    (
                        TAU * s,
                        weight * FRAC_PI_2 * k.w as f64 * cos * exponent.exp(),
                    )
                })
                .collect(),
        )
    }
    fn at(&self, x: f64) -> f64 {
        let mut sum = Sum::default();
        for &(freq, weight) in &self.0 {
            sum.add(weight * (freq * x).cos())
        }
        sum.total()
    }
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Diagnostics {
    pub min_product: f64,
    pub perimeter_inverse: f64,
    pub perimeter_pixel: (usize, usize),
    pub field_inverse: f64,
    pub max_division: f64,
    pub max_relative_change: f64,
}
struct Pixel {
    z: f64,
    step: Z<f64>,
    scale: f64,
}
fn direction(o: &Options, i: usize, j: usize) -> (f64, f64) {
    if !o.do_wgridding {
        return (0., 1.);
    }
    let l = o.center_x + sign(o.flip_u) * centered(i, o.nx) * o.pixsize_x;
    let m = o.center_y + sign(o.flip_v) * centered(j, o.ny) * o.pixsize_y;
    let r = l * l + m * m;
    if r > 1. {
        return (-1. - (r - 1.).sqrt(), if o.divide_by_n { 0. } else { 1. });
    }
    let n = (1. - r).sqrt();
    (-r / (1. + n), if o.divide_by_n { n.recip() } else { 1. })
}

fn correction_change(product: f64, check: f64) -> Result<f64> {
    let change = ((check - product) / product).abs();
    if !product.is_finite() || product.abs() < 1e-10 || !change.is_finite() || change > 1e-11 {
        return Err("unresolved correction denominator".into());
    }
    Ok(change)
}

fn field(o: &Options, p: &Plan) -> Result<(Vec<Pixel>, Diagnostics)> {
    let k = kernel_row(p.kernel_index).ok_or("kernel index out of range")?;
    // Verify the 96-node rule against double the order. The 64-node
    // estimate is under-resolved at the Nyquist edge of forced grids.
    let (verify, primary) = (Response::new(k, 192), Response::new(k, 96));
    let mut diag = Diagnostics {
        min_product: f64::INFINITY,
        ..Diagnostics::default()
    };
    let mut pixels = Vec::new();
    pixels
        .try_reserve_exact(size(o.nx, o.ny)?)
        .map_err(|_| "field too large")?;
    let axis = |n: usize, padded: usize| {
        (0..n)
            .map(|i| {
                let x = centered(i, n) / padded as f64;
                (verify.at(x), primary.at(x))
            })
            .collect::<Vec<_>>()
    };
    let y = axis(o.ny, p.nv);
    for (i, (a, b)) in axis(o.nx, p.nu).into_iter().enumerate() {
        for (j, &(c, d)) in y.iter().enumerate() {
            let (q, divide) = direction(o, i, j);
            let z = p.dw * (q - p.nshift);
            let (e, f) = if o.do_wgridding {
                (verify.at(z), primary.at(z))
            } else {
                (1., 1.)
            };
            let product = b * d * f;
            let change = correction_change(product, a * c * e)?;
            let inv = product.abs().recip();
            diag.min_product = diag.min_product.min(product.abs());
            diag.field_inverse = diag.field_inverse.max(inv);
            diag.max_division = diag.max_division.max(divide);
            diag.max_relative_change = diag.max_relative_change.max(change);
            if (i == 0 || j == 0 || i + 1 == o.nx || j + 1 == o.ny) && inv > diag.perimeter_inverse
            {
                diag.perimeter_inverse = inv;
                diag.perimeter_pixel = (i, j);
            }
            pixels.push(Pixel {
                z,
                step: cis(z),
                scale: divide / product,
            });
        }
    }
    Ok((pixels, diag))
}
pub fn correction(o: &Options, p: &Plan) -> Result<Diagnostics> {
    field(o, p).map(|(_, d)| d)
}

struct Sample {
    index: usize,
    weight: f64,
    u: f64,
    v: f64,
    w: f64,
}
pub(super) struct Operator<'a> {
    pub plan: Plan,
    options: &'a Options,
    active: Vec<Sample>,
    pixels: Vec<Pixel>,
}
impl<'a> Operator<'a> {
    pub(super) fn select<T: Real>(
        o: &'a Options,
        uvw: &[f64],
        freq: &[f64],
        data: VisData,
        weights: Weights,
        mask: Option<&[u8]>,
        skip_zero: bool,
    ) -> Result<Self> {
        let n = size(uvw.len() / 3, freq.len())?;
        if !uvw.len().is_multiple_of(3)
            || !data.fits(n)
            || !weights.fits(n)
            || mask.is_some_and(|x| x.len() != n)
        {
            return Err("visibility arrays must be (nrow, nchan)".into());
        }
        let mut op = Self {
            options: o,
            plan: Plan::default(),
            active: vec![],
            pixels: vec![],
        };
        for (r, row) in uvw.as_chunks::<3>().0.iter().enumerate() {
            for (c, &f) in freq.iter().enumerate() {
                let index = r * freq.len() + c;
                if mask.is_some_and(|m| m[index] == 0) || !weights.active(index) {
                    continue;
                }
                if row.iter().any(|x| !x.is_finite()) {
                    return Err(format!("non-finite uvw at row {r}"));
                }
                let weight = weights.get::<T>(index);
                if weight == 0. || (skip_zero && data.get::<T>(index) == Z::default()) {
                    continue;
                }
                let scale = f / C_LIGHT;
                op.active
                    .try_reserve(1)
                    .map_err(|_| "active samples exceed memory")?;
                op.active.push(Sample {
                    index,
                    weight,
                    u: row[0] * scale,
                    v: row[1] * scale,
                    w: row[2] * scale,
                });
            }
        }
        Ok(op)
    }
    pub fn new<T: Real>(
        o: &'a Options,
        uvw: &[f64],
        freq: &[f64],
        data: VisData,
        weights: Weights,
        mask: Option<&[u8]>,
        skip_zero: bool,
    ) -> Result<Self> {
        let mut op = Self::select::<T>(o, uvw, freq, data, weights, mask, skip_zero)?;
        if op.active.is_empty() {
            return Ok(op);
        }
        o.check_grid()?;
        let p = &mut op.plan;
        p.nvis = op.active.len();
        p.kernel_index = o.kernel.map_or(usize::from(T::SINGLE), |k| k.index);
        let k = kernel_row(p.kernel_index).ok_or("kernel index out of range")?;
        p.supp = k.w;
        // Feasibility is a property of live automatic requests. Empty calls
        // and forced rows still require positive epsilon and valid input arrays.
        let sigma = if o.kernel.is_none() {
            // Both rows require |X|, |Y| <= 1/4, including the corners.
            if !(o.sigma_min <= o.sigma_max && o.sigma_max >= 2.)
                || o.epsilon < 2e-14
                || (T::SINGLE && o.epsilon <= if o.do_wgridding { 8e-9 } else { 1e-9 })
            {
                return Err(INFEASIBLE.into());
            }
            k.ofactor.clamp(o.sigma_min.max(2.), o.sigma_max)
        } else {
            k.ofactor
        };
        let pad = |n: usize| size((sigma * (n / 2) as f64).ceil() as usize, 2);
        (p.nu, p.nv) = if let Some(k) = o.kernel {
            (k.nu, k.nv)
        } else {
            (pad(o.nx)?, pad(o.ny)?)
        };
        size(p.nu, p.nv)?;
        p.ofactor = (p.nu as f64 / o.nx as f64).min(p.nv as f64 / o.ny as f64);
        if [o.center_x, o.center_y, o.pixsize_x, o.pixsize_y]
            .iter()
            .chain(freq)
            .any(|v| !v.is_finite())
        {
            // Q02: accepted non-finite geometry has no finite Fourier map.
            return Ok(op);
        }
        p.wmin_d = f64::INFINITY;
        for s in &op.active {
            p.wmin_d = p.wmin_d.min(s.w.abs());
            p.wmax_d = p.wmax_d.max(s.w.abs());
        }
        p.nplanes = 1;
        if o.do_wgridding {
            p.nm1min = f64::INFINITY;
            p.nm1max = f64::NEG_INFINITY;
            for i in 0..o.nx {
                for j in 0..o.ny {
                    let q = direction(o, i, j).0;
                    p.nm1min = p.nm1min.min(q);
                    p.nm1max = p.nm1max.max(q);
                }
            }
            if o.allow_nshift {
                p.nshift = (p.nm1max + p.nm1min) / 2.
            }
            let radius = (p.nm1max - p.nshift).abs().max((p.nm1min - p.nshift).abs());
            p.dw = if radius == 0. { 1. } else { 0.2 / radius };
            let mut first = i64::MAX;
            let mut last = i64::MIN;
            for s in &op.active {
                let h = sign(o.flip_w) * s.w / p.dw;
                if !h.is_finite() || h.abs() > 2f64.powi(52) {
                    return Err("too many w planes".into());
                }
                let start = if k.w % 2 == 1 {
                    planner::first(h, k.w)
                } else {
                    h.ceil() as i64 - (k.w / 2) as i64
                };
                first = first.min(start);
                last = last.max(start + k.w as i64 - 1);
            }
            p.wmin = first as f64 * p.dw;
            p.nplanes = usize::try_from(last - first + 1).map_err(|_| "too many w planes")?;
        }
        for s in &op.active {
            for v in [
                s.u * o.pixsize_x * p.nu as f64,
                s.v * o.pixsize_y * p.nv as f64,
            ] {
                if !v.is_finite() || v.abs() > 2f64.powi(52) {
                    return Err("grid coordinate out of range".into());
                }
            }
        }
        op.pixels = field(o, p)?.0;
        Ok(op)
    }

    // Shared real-linear column. No approximations to the finite DFT or pruning.
    fn column(&self, s: &Sample, mut visit: impl FnMut(usize, Z<f64>)) {
        let o = self.options;
        let p = self.plan;
        let k = kernel_row(p.kernel_index).unwrap();
        let x = Window::new(k, sign(o.flip_u) * s.u * o.pixsize_x * p.nu as f64).axis(o.nx, p.nu);
        let y = Window::new(k, sign(o.flip_v) * s.v * o.pixsize_y * p.nv as f64).axis(o.ny, p.nv);
        let w = sign(o.flip_w) * s.w;
        let layer = o.do_wgridding.then(|| Window::new(k, w / p.dw));
        let origin = cis(s.u * o.center_x
            + s.v * o.center_y
            + if o.do_wgridding { w * p.nshift } else { 0. });
        for (i, &a) in x.iter().enumerate() {
            let base = origin * a;
            for (j, &b) in y.iter().enumerate() {
                let index = i * o.ny + j;
                let mut value = base * b;
                if let Some(t) = &layer {
                    value *= t.screen(&self.pixels[index])
                }
                visit(index, value);
            }
        }
    }
    pub fn invert<T: Real>(&self, data: VisData, out: &mut [T]) -> Result<()> {
        if self.active.is_empty() {
            out.fill(T::of(0.));
            return Ok(());
        }
        if self.pixels.is_empty() {
            out.fill(T::of(f64::NAN));
            return Ok(());
        }
        let mut sums = Vec::new();
        sums.try_reserve_exact(out.len())
            .map_err(|_| "accumulators exceed memory")?;
        sums.resize(out.len(), Sum::default());
        for s in &self.active {
            let input = data.get::<T>(s.index) * s.weight;
            self.column(s, |i, v| sums[i].add((v * input).re));
        }
        for ((dst, sum), p) in out.iter_mut().zip(sums).zip(&self.pixels) {
            *dst = T::of(sum.total() * p.scale)
        }
        Ok(())
    }
    pub fn predict<T: Real>(&self, sky: &[T], out: &mut [Z<T>]) {
        out.fill(Z::new(T::of(0.), T::of(0.)));
        for s in &self.active {
            if self.pixels.is_empty() {
                out[s.index] = Z::new(T::of(f64::NAN), T::of(f64::NAN));
                continue;
            }
            let (mut re, mut im) = (Sum::default(), Sum::default());
            self.column(s, |i, v| {
                let value = v.conj() * (sky[i].to() * self.pixels[i].scale);
                re.add(value.re);
                im.add(value.im);
            });
            out[s.index] = Z::new(T::of(re.total() * s.weight), T::of(im.total() * s.weight));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn correction_floor() {
        // Equal estimates isolate the magnitude test from quadrature convergence.
        let limit = 1e-10_f64;
        for sign in [-1., 1.] {
            let small = sign * limit.next_down();
            assert_eq!(
                correction_change(small, small).unwrap_err(),
                "unresolved correction denominator"
            );
            for x in [sign * limit, sign * limit.next_up()] {
                assert_eq!(correction_change(x, x).unwrap(), 0.);
            }
        }
    }

    #[test]
    fn signed_plane_limit() {
        // The horizon corner gives q_min = -1, hence dw = 0.2 without a shift.
        let o = Options {
            nx: 2,
            ny: 2,
            pixsize_x: 0.6,
            pixsize_y: 0.8,
            epsilon: 1e-9,
            allow_nshift: false,
            ..Default::default()
        };
        let plan = |w| {
            vis2dirty(
                &o,
                &[0., 0., w],
                &[C_LIGHT],
                &[Z::new(1_f64, 0.)],
                None,
                None,
                &mut [0.; 4],
            )
        };
        let edge = 0.2 * 2_f64.powi(52);
        for sign in [-1., 1.] {
            for w in [edge.next_down(), edge] {
                assert_eq!(plan(sign * w).unwrap().dw, 0.2);
            }
            assert_eq!(
                plan(sign * edge.next_up()).unwrap_err(),
                "too many w planes"
            );
        }
    }

    #[test]
    fn response_sweep() {
        for width in [6, 10, 16] {
            let k = KernelRow {
                w: width,
                beta: BETA_PER_CELL * width as f64,
                ..kernel_row(0).unwrap()
            };
            let (a, b) = (Response::new(k, 64), Response::new(k, 96));
            let mut change: f64 = 0.;
            let mut residual = [0.0_f64; 2];
            for i in -100..=100 {
                let x = i as f64 / 500.;
                let response = b.at(x);
                change = change.max((a.at(x) / response - 1.).abs());
                for j in -64..=64 {
                    let c = j as f64 / 64.;
                    let window = Window::new(k, c);
                    let y: Z<f64> = window
                        .taps
                        .iter()
                        .enumerate()
                        .map(|(i, &weight)| cis((window.start + i as i64) as f64 * x) * weight)
                        .sum();
                    let set = (j & 1) as usize;
                    residual[set] = residual[set].max((y / response - cis(c * x)).norm());
                }
            }
            println!("width {width} calibration/holdout {residual:?} quadrature {change:e}");
            assert!(change < 1e-12);
            for err in residual {
                match width {
                    6 => assert!(err > 1e-7),
                    10 => assert!(err < 1e-7),
                    _ => assert!(err < 1e-13),
                }
            }
        }
    }

    #[test]
    fn phase_origin_and_correction() {
        for curved in [false, true] {
            for shift in [false, true] {
                let o = Options {
                    nx: 26,
                    ny: 14,
                    pixsize_x: 0.006,
                    pixsize_y: 0.004,
                    center_x: -0.03,
                    center_y: 0.01,
                    epsilon: 1e-9,
                    do_wgridding: curved,
                    flip_v: true,
                    flip_w: true,
                    allow_nshift: shift,
                    divide_by_n: true,
                    ..Default::default()
                };
                let mut image = vec![0.; o.nx * o.ny];
                let p = vis2dirty(
                    &o,
                    &[200., -55., 61.],
                    &[C_LIGHT],
                    &[Z::new(1., -0.25)],
                    None,
                    None,
                    &mut image,
                )
                .unwrap();
                assert_eq!(p.nplanes, if curved { p.supp } else { 1 });
                assert_eq!(p.nshift == 0., !curved || !shift);
                let d = correction(&o, &p).unwrap();
                println!("curved={curved}, shifted={shift}: {d:?}");
                assert!(d.max_relative_change < 1e-12 && d.min_product > 1e-10);
                assert!(d.field_inverse >= d.perimeter_inverse);
                let (i, j) = d.perimeter_pixel;
                assert!(i == 0 || i + 1 == o.nx || j == 0 || j + 1 == o.ny);
                for (ix, &actual) in image.iter().enumerate() {
                    let (i, j) = (ix / o.ny, ix % o.ny);
                    let l = o.center_x + centered(i, o.nx) * o.pixsize_x;
                    let m = o.center_y - centered(j, o.ny) * o.pixsize_y;
                    let (q, b) = direction(&o, i, j);
                    let expected = cis(200. * l - 55. * m - 61. * q);
                    assert!((actual - b * (expected.re + 0.25 * expected.im)).abs() < 2e-12);
                }
            }
        }
    }
    #[test]
    fn boundary_diagnostic() {
        let k = kernel_row(0).unwrap();
        for n in [48, 64, 80, 96, 112, 128, 144, 160, 192, 256] {
            let r = Response::new(k, n);
            println!(
                "order {} R(.5) {:.17e} corner {:.12e}",
                n,
                r.at(0.5),
                r.at(0.5).powi(2) * r.at(0.2)
            );
        }
        let o = Options {
            nx: 32,
            ny: 24,
            pixsize_x: 0.003,
            pixsize_y: 0.002,
            epsilon: 1e-9,
            kernel: Some(KernelChoice {
                index: 0,
                nu: 32,
                nv: 24,
            }),
            ..Default::default()
        };
        let mut out = [0_f64; 768];
        let p = vis2dirty(
            &o,
            &[1.; 3],
            &[1e9],
            &[Z::new(1., 0.)],
            None,
            None,
            &mut out,
        )
        .unwrap();
        let diagnostic = correction(&o, &p).unwrap();
        println!("{diagnostic:?}");
        assert!(diagnostic.max_relative_change <= 1e-11);
    }

    #[test]
    fn invalid_correction_and_endpoint() {
        let k = kernel_row(0).unwrap();
        let a = Window::new(k, -2.);
        assert_eq!((a.start, a.taps.len()), (-10, 16));
        assert_eq!(a.taps[0].to_bits(), (-k.beta).exp().to_bits());
        assert_eq!(kernel(k, 8.1), 0.);
        let o = Options {
            nx: 16,
            ny: 16,
            ..Default::default()
        };
        assert!(correction(&o, &Plan::default()).is_err());
    }
}
