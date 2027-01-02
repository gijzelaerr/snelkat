// SPDX-License-Identifier: MIT
//! The w integral is even. Interpolate on squared distance, and verify
//! independently at endpoints and between nodes before using the series.
use super::*;
use std::cell::RefCell;
use std::sync::Arc;

const TERMS: usize = 18;
struct Series {
    coefficients: [f64; TERMS],
    radius: f64,
    error: f64,
}
impl Series {
    fn new(primary: &Response, verify: &Response, radius: f64) -> Result<Self> {
        let mut c = [Sum::default(); TERMS];
        for i in 0..TERMS {
            let a = std::f64::consts::PI * (i as f64 + 0.5) / TERMS as f64;
            let v = primary.at(radius * (a * 0.5).cos());
            for (d, s) in c.iter_mut().enumerate() {
                s.add(v * (a * d as f64).cos());
            }
        }
        let mut coefficients = c.map(|s| s.total() * 2. / TERMS as f64);
        coefficients[0] *= 0.5;
        let mut fit = Self {
            coefficients,
            radius,
            error: 0.,
        };
        for i in 0..=256 {
            let z = radius * i as f64 / 256.;
            fit.error = fit.error.max(correction_change(fit.at(z), verify.at(z))?);
        }
        Ok(fit)
    }
    #[inline]
    fn at(&self, z: f64) -> f64 {
        let y = z / self.radius;
        let x = 2. * y * y - 1.;
        let (mut a, mut b) = (0., 0.);
        for &c in self.coefficients[1..].iter().rev() {
            (a, b) = (2. * x * a - b + c, a);
        }
        x * a - b + self.coefficients[0]
    }
}
struct Saved {
    options: Options,
    plan: Plan,
    single: bool,
    pixels: Arc<Vec<Screen>>,
    diag: Diagnostics,
}
thread_local! {static LAST:RefCell<Option<Saved>>=const{RefCell::new(None)};}

// Only the deterministic geometry field is cached. No sample data, activity,
// permutation or transform values are shared between requests.
pub(super) fn cached<T: Real>(o: &Options, p: Plan) -> Result<(Arc<Vec<Screen>>, Diagnostics)> {
    LAST.with_borrow_mut(|slot| {
        if let Some(hit) = slot {
            if hit.options == *o && hit.plan == p && hit.single == T::SINGLE {
                return Ok((Arc::clone(&hit.pixels), hit.diag));
            }
        }
        *slot = None;
        let parallel = execution::current() != Engine::PlaneOrder;
        let (pixels, diag) = execution::install(|| build(o, p, parallel))?;
        let pixels = Arc::new(pixels);
        *slot = Some(Saved {
            options: *o,
            plan: p,
            single: T::SINGLE,
            pixels: Arc::clone(&pixels),
            diag,
        });
        Ok((pixels, diag))
    })
}

fn build(o: &Options, p: Plan, parallel: bool) -> Result<(Vec<Screen>, Diagnostics)> {
    let k = kernel_row(p.kernel_index).ok_or("kernel index out of range")?;
    let primary = Response::new(k, 96);
    let verify = Response::new(k, 192);
    let radius = p.dw * (p.nm1max - p.nshift).abs().max((p.nm1min - p.nshift).abs());
    let series = if o.do_wgridding {
        Some(Series::new(&primary, &verify, radius.max(1e-100))?)
    } else {
        None
    };
    let axis = |n, padded| -> Result<Vec<_>> {
        let mut a = tiled::reserve(n)?;
        for i in 0..n {
            let x = centered(i, n) / padded as f64;
            a.push((primary.at(x), verify.at(x)));
        }
        Ok(a)
    };
    let x = axis(o.nx, p.nu)?;
    let y = axis(o.ny, p.nv)?;
    let mut pixels = tiled::reserve(size(o.nx, o.ny)?)?;
    pixels.resize_with(o.nx * o.ny, || Screen {
        scale: 0.,
        step: Z::default(),
    });
    let empty = || Diagnostics {
        min_product: f64::INFINITY,
        ..Diagnostics::default()
    };
    // Store one contiguous screen per retained column, in image order.
    let work = |(j, row): (usize, &mut [Screen])| -> Result<Diagnostics> {
        let mut d = empty();
        let (c, e) = y[j];
        for (i, (dst, &(a, b))) in row.iter_mut().zip(&x).enumerate() {
            let (q, divide) = direction(o, i, j);
            let z = p.dw * (q - p.nshift);
            let r = series.as_ref().map_or(1., |s| s.at(z));
            let product = a * c * r;
            let change =
                correction_change(product, b * e * r)? + series.as_ref().map_or(0., |s| s.error);
            if change > 1e-11 {
                return Err("unresolved correction denominator".into());
            }
            let inv = product.abs().recip();
            d.min_product = d.min_product.min(product.abs());
            d.field_inverse = d.field_inverse.max(inv);
            d.max_relative_change = d.max_relative_change.max(change);
            d.max_division = d.max_division.max(divide);
            if (i == 0 || i + 1 == o.nx || j == 0 || j + 1 == o.ny) && inv > d.perimeter_inverse {
                d.perimeter_inverse = inv;
                d.perimeter_pixel = (i, j);
            }
            *dst = Screen {
                scale: divide / product,
                step: cis(z),
            };
        }
        Ok(d)
    };
    let combine = |mut a: Diagnostics, b: Diagnostics| {
        a.min_product = a.min_product.min(b.min_product);
        a.field_inverse = a.field_inverse.max(b.field_inverse);
        a.max_division = a.max_division.max(b.max_division);
        a.max_relative_change = a.max_relative_change.max(b.max_relative_change);
        if b.perimeter_inverse > a.perimeter_inverse
            || (b.perimeter_inverse == a.perimeter_inverse && b.perimeter_pixel < a.perimeter_pixel)
        {
            a.perimeter_inverse = b.perimeter_inverse;
            a.perimeter_pixel = b.perimeter_pixel;
        }
        Ok::<_, String>(a)
    };
    let diag = if parallel {
        pixels
            .par_chunks_mut(o.nx)
            .enumerate()
            .map(work)
            .try_reduce(empty, combine)?
    } else {
        pixels
            .chunks_mut(o.nx)
            .enumerate()
            .try_fold(empty(), |a, b| combine(a, work(b)?))?
    };
    Ok((pixels, diag))
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn changed_w_range_replaces_the_correction() {
        let o = Options {
            nx: 32,
            ny: 22,
            pixsize_x: 0.001,
            pixsize_y: 0.002,
            epsilon: 1e-4,
            ..Options::default()
        };
        let mut uvw = vec![0.; 3 * 1024];
        let get = |u: &[f64]| plan::<f64>(&o, u, &[C_LIGHT], None, None, None).unwrap();
        let a = get(&uvw);
        let (old, _) = cached::<f64>(&o, a).unwrap();
        for (i, row) in uvw.as_chunks_mut::<3>().0.iter_mut().enumerate() {
            row[2] = (i as f64 - 512.) * 120.;
        }
        let b = get(&uvw);
        assert_ne!(a.kernel_index, b.kernel_index);
        let (fresh, _) = cached::<f64>(&o, b).unwrap();
        let (cold, _) = build(&o, b, false).unwrap();
        assert_ne!(old[0].scale.to_bits(), cold[0].scale.to_bits());
        for (got, want) in fresh.iter().zip(cold) {
            assert_eq!(got.scale.to_bits(), want.scale.to_bits());
            assert_eq!(got.step.re.to_bits(), want.step.re.to_bits());
            assert_eq!(got.step.im.to_bits(), want.step.im.to_bits());
        }
    }

    #[test]
    fn checked_series_and_one_entry_cache() {
        for i in 0..kernel_count() {
            let k = kernel_row(i).unwrap();
            let (a, b) = (Response::new(k, 96), Response::new(k, 192));
            let r = 0.5 / k.ofactor;
            let fit = Series::new(&a, &b, r).unwrap();
            for j in -513..=513 {
                let z = r * j as f64 / 513.;
                assert!((fit.at(z) / b.at(z) - 1.).abs() < 2e-13);
            }
        }
        let mut o = Options {
            nx: 32,
            ny: 22,
            pixsize_x: 0.001,
            pixsize_y: 0.002,
            epsilon: 1e-6,
            ..Options::default()
        };
        let p = plan::<f64>(&o, &[0.; 3], &[C_LIGHT], None, None, None).unwrap();
        let (a, _) = cached::<f64>(&o, p).unwrap();
        let (b, _) = cached::<f64>(&o, p).unwrap();
        assert!(Arc::ptr_eq(&a, &b));
        let (cold, _) = build(&o, p, false).unwrap();
        for (x, y) in b.iter().zip(cold) {
            assert_eq!(x.scale.to_bits(), y.scale.to_bits());
            assert_eq!(x.step.re.to_bits(), y.step.re.to_bits());
            assert_eq!(x.step.im.to_bits(), y.step.im.to_bits());
        }
        o.flip_u = true;
        assert!(!Arc::ptr_eq(&a, &cached::<f64>(&o, p).unwrap().0));
    }
}
