// SPDX-License-Identifier: MIT
//! Search-derived feasibility and a deterministic, timing-free work estimate.
use super::*;
#[path = "response.rs"]
mod response;

// W, minimum padding, beta/W, minimum request epsilon. See KERNEL-SEARCH.md.
pub(crate) const ROWS: &[(usize, f64, f64, f64)] = &[
    (6, 2.5, 2.45, 8e-5),
    (8, 1.5, 2.05, 7e-5),
    (8, 1.75, 2.20, 2e-5),
    (8, 2., 2.20, 5e-6),
    (8, 2.5, 2.45, 1e-6),
    (10, 1.75, 2.15, 3e-7),
    (10, 2., 2.25, 5e-8),
    (10, 2.5, 2.40, 1e-8),
    (12, 1.75, 2.15, 7e-9),
    (12, 2., 2.30, 1e-9),
    (12, 2.5, 2.45, 6e-11),
    (14, 1.75, 2.20, 2e-10),
    (14, 2., 2.30, 6e-12),
    (14, 2.5, 2.45, 1e-12),
    (16, 2., 2.30, 3e-13),
    (16, 2.5, 2.50, 7e-14),
    (5, 1.5, 1.95, 1.3e-2),
    (5, 1.75, 2.10, 5e-3),
    (5, 2., 2.25, 2e-3),
    (5, 2.5, 2.40, 8e-4),
    (7, 1.5, 2., 5e-4),
    (7, 1.75, 2.15, 1.2e-4),
    (7, 2., 2.30, 3e-5),
    (7, 2.5, 2.45, 8e-6),
    (9, 1.5, 2.05, 1.2e-5),
    (9, 1.75, 2.20, 2e-6),
    (9, 2., 2.25, 5e-7),
    (9, 2.5, 2.40, 8e-8),
];

pub(crate) fn row(index: usize) -> Option<KernelRow> {
    let &(w, ofactor, beta, epsilon) = ROWS.get(index.checked_sub(2)?)?;
    Some(KernelRow {
        w,
        ofactor,
        epsilon,
        beta: beta * w as f64,
        e0: 0.5,
        ndim: 3,
        singleprec: epsilon >= 8e-9,
    })
}

#[derive(Debug, Default, Clone, Copy)]
pub struct Estimate {
    pub occupied: usize,
    pub updates: usize,
    pub bytes: usize,
    pub cost: u128,
    pub batch: usize,
}

// The caller retains the arrays. Visit selection in row order without materialising
// a second copy of the observation, including when just querying the plan.
#[derive(Clone, Copy)]
pub(super) struct Input<'a> {
    uvw: &'a [f64],
    freq: &'a [f64],
    data: VisData<'a>,
    weights: Weights<'a>,
    mask: Option<&'a [u8]>,
    skip: bool,
}
impl<'a> Input<'a> {
    fn new(
        uvw: &'a [f64],
        freq: &'a [f64],
        data: VisData<'a>,
        weights: Weights<'a>,
        mask: Option<&'a [u8]>,
        skip: bool,
    ) -> Result<Self> {
        let n = size(uvw.len() / 3, freq.len())?;
        if !uvw.len().is_multiple_of(3)
            || !data.fits(n)
            || !weights.fits(n)
            || mask.is_some_and(|m| m.len() != n)
        {
            return Err("visibility arrays must be (nrow, nchan)".into());
        }
        Ok(Self {
            uvw,
            freq,
            data,
            weights,
            mask,
            skip,
        })
    }
    pub(super) fn samples<T: Real>(self) -> impl Iterator<Item = Sample> + 'a {
        self.uvw
            .as_chunks::<3>()
            .0
            .iter()
            .enumerate()
            .flat_map(move |(row, xyz)| {
                self.freq.iter().enumerate().filter_map(move |(c, &hz)| {
                    let index = row * self.freq.len() + c;
                    if self.mask.is_some_and(|m| m[index] == 0) || !self.weights.active(index) {
                        return None;
                    }
                    let weight = self.weights.get::<T>(index);
                    if weight == 0. || (self.skip && self.data.get::<T>(index) == Z::default()) {
                        return None;
                    }
                    let scale = hz / C_LIGHT;
                    Some(Sample {
                        index,
                        weight,
                        u: xyz[0] * scale,
                        v: xyz[1] * scale,
                        w: xyz[2] * scale,
                    })
                })
            })
    }
    fn geometry<T: Real>(self, o: &Options) -> Result<(Plan, [f64; 2])> {
        for (r, row) in self.uvw.as_chunks::<3>().0.iter().enumerate() {
            if row.iter().any(|x| !x.is_finite())
                && (r * self.freq.len()..(r + 1) * self.freq.len())
                    .any(|i| self.mask.is_none_or(|m| m[i] != 0) && self.weights.active(i))
            {
                return Err(format!("non-finite uvw at row {r}"));
            }
        }
        let mut p = Plan {
            wmin_d: f64::INFINITY,
            ..Plan::default()
        };
        let mut uv = [0f64; 2];
        for s in self.samples::<T>() {
            uv[0] = uv[0].max(s.u.abs());
            uv[1] = uv[1].max(s.v.abs());
            p.nvis += 1;
            p.wmin_d = p.wmin_d.min(s.w.abs());
            p.wmax_d = p.wmax_d.max(s.w.abs());
        }
        if p.nvis == 0 {
            return Ok((Plan::default(), uv));
        }
        if o.do_wgridding {
            // q is monotone in squared radius on both sides of the horizon.
            let extrema = |n: usize, c: f64, step: f64| {
                let x = (n as f64 / 2. - c / step).clamp(0., (n - 1) as f64);
                [0, n - 1, x.floor() as usize, x.ceil() as usize]
            };
            p.nm1min = f64::INFINITY;
            p.nm1max = f64::NEG_INFINITY;
            for i in extrema(o.nx, o.center_x, sign(o.flip_u) * o.pixsize_x) {
                for j in extrema(o.ny, o.center_y, sign(o.flip_v) * o.pixsize_y) {
                    let q = direction(o, i, j).0;
                    p.nm1min = p.nm1min.min(q);
                    p.nm1max = p.nm1max.max(q);
                }
            }
            if o.allow_nshift {
                p.nshift = (p.nm1min + p.nm1max) / 2.;
            }
        }
        Ok((p, uv))
    }
}

pub(super) fn sensitive(o: &Options, p: &Plan) -> bool {
    let radius = (p.nm1max - p.nshift).abs().max((p.nm1min - p.nshift).abs());
    o.do_wgridding && TAU * (0.5 * f64::EPSILON) * (p.wmax_d * radius) >= o.epsilon
}

pub(super) fn first(c: f64, w: usize) -> i64 {
    // ceil(c-W/2) without rounding the subtraction at large signed c.
    let down = w % 2 == 1 && c.ceil() - c >= 0.5;
    c.ceil() as i64 - (w / 2) as i64 - i64::from(down)
}

pub(super) fn fraction(c: f64, w: usize) -> f64 {
    let d = c.ceil() - c;
    if w.is_multiple_of(2) {
        d
    } else if d >= 0.5 {
        d - 0.5
    } else {
        d + 0.5
    }
}

// All rows at the same w spacing have just two possible sets of
// support centres (integer or half-cell ties). For a narrow occupied
// span, capture both sets in two words and reuse them across widths.
#[derive(Default)]
struct Centers {
    by_spacing: Vec<(f64, [u128; 2])>,
}
impl Centers {
    fn narrow<T: Real>(&mut self, o: &Options, input: Input, p: &mut Plan) -> usize {
        let starts = if let Some((_, both)) = self.by_spacing.iter().find(|(dw, _)| *dw == p.dw) {
            *both
        } else {
            let mut both = [0u128; 2];
            if p.wmax_d == 0. {
                both = [1 << 60; 2];
            } else {
                for s in input.samples::<T>() {
                    let t = sign(o.flip_w) * s.w / p.dw;
                    let c = t.ceil();
                    let j = (c as i64 + 60) as usize;
                    both[0] |= 1 << j;
                    both[1] |= 1 << (j - usize::from(c - t >= 0.5));
                }
            }
            self.by_spacing.push((p.dw, both));
            both
        };
        let mut bits = starts[p.supp % 2];
        let low = bits.trailing_zeros() as usize;
        p.wmin = (low as i64 - 60 - (p.supp / 2) as i64) as f64 * p.dw;
        p.nplanes = 127 - bits.leading_zeros() as usize - low + p.supp;
        let mut end = low;
        let mut count = 0;
        while bits != 0 {
            let start = bits.trailing_zeros() as usize;
            count += start + p.supp - start.max(end);
            end = start + p.supp;
            bits &= bits - 1;
        }
        count
    }
}

fn planes<T: Real>(
    centers: &mut Centers,
    o: &Options,
    input: Input,
    p: &mut Plan,
    sigma: f64,
    budget: usize,
) -> Result<usize> {
    if !o.do_wgridding {
        p.nplanes = 1;
        return Ok(1);
    }
    let r = (p.nm1max - p.nshift).abs().max((p.nm1min - p.nshift).abs());
    let edge = if sensitive(o, p) { 0.2 } else { 0.5 / sigma };
    p.dw = if r == 0. { 1. } else { edge / r };
    if p.wmax_d / p.dw < 59. {
        return Ok(centers.narrow::<T>(o, input, p));
    }
    // Consecutive starts are common. Count the union, never allocating
    // by signed span. A bounded set handles even sparse, enormous spans.
    let cap = (budget / 128).min(p.nvis);
    if cap == 0 {
        return Err("grid exceeds memory budget".into());
    }
    let mut lower = i64::MIN;
    let mut lo = i64::MAX;
    let mut end = i64::MIN;
    let mut count = 0usize;
    loop {
        let mut keys = std::collections::BTreeSet::new();
        let mut next = i64::MAX;
        for s in input.samples::<T>() {
            let t = sign(o.flip_w) * s.w / p.dw;
            if !t.is_finite() || t.abs() > 2_f64.powi(52) {
                return Err("too many w planes".into());
            }
            let start = first(t, p.supp);
            if start >= lower && start < next && keys.insert(start) && keys.len() > cap {
                next = keys.pop_last().unwrap();
            }
        }
        for start in keys {
            lo = lo.min(start);
            let stop = start + p.supp as i64;
            count += (stop - start.max(end)) as usize;
            end = stop;
        }
        if next == i64::MAX {
            break;
        }
        lower = next;
    }
    p.nplanes = (end - lo).try_into().map_err(|_| "too many w planes")?;
    p.wmin = lo as f64 * p.dw;
    Ok(count)
}

fn estimate<T: Real>(
    o: &Options,
    p: &Plan,
    occupied: usize,
    budget: usize,
) -> Result<Option<Estimate>> {
    let cells = size(p.nu, p.nv)?;
    let j = size(o.nx, o.ny)?;
    let layers = if o.do_wgridding { p.supp } else { 1 };
    let updates = size(size(p.nvis, layers)?, p.supp * p.supp)?;
    let bytes_for = |n| tiled::storage::<T>(p, j, cells, n);
    let mut batch = p.nvis;
    if bytes_for(batch) > budget as u128 {
        let mut high = batch;
        batch = 0;
        while batch + 1 < high {
            let mid = batch + (high - batch) / 2;
            if bytes_for(mid) > budget as u128 {
                high = mid;
            } else {
                batch = mid;
            }
        }
    }
    if batch == 0 {
        return Ok(None);
    }
    let bytes = bytes_for(batch) as usize;
    let log = |n: usize| (n - 1).ilog2() + 1;
    let cost = 8 * updates as u128
        + occupied as u128 * (cells as u128 * (log(p.nu) + log(p.nv)) as u128 + 4 * j as u128)
        + (bytes as u128).div_ceil(64);
    Ok(Some(Estimate {
        occupied,
        updates,
        bytes,
        cost,
        batch,
    }))
}

fn choose<T: Real>(o: &Options, input: Input, budget: usize) -> Result<(Plan, Estimate)> {
    let (base, uv) = input.geometry::<T>(o)?;
    let mut centers = Centers::default();
    if base.nvis == 0 {
        return Ok((base, Estimate::default()));
    }
    o.check_grid()?;
    if o.kernel.is_none() && T::SINGLE && o.epsilon <= if o.do_wgridding { 8e-9 } else { 1e-9 } {
        return Err(INFEASIBLE.into());
    }
    let mut best: Option<(Plan, Estimate)> = None;
    let mut reason = INFEASIBLE;
    let indices = o
        .kernel
        .map_or(2..kernel_count(), |k| k.index..k.index.saturating_add(1));
    if indices.is_empty() {
        return Err("kernel index out of range".into());
    }
    for index in indices {
        let k = kernel_row(index).ok_or("kernel index out of range")?;
        let pad = |n| size((k.ofactor * (n / 2) as f64).ceil() as usize, 2);
        let (nu, nv) = if let Some(k) = o.kernel {
            (k.nu, k.nv)
        } else {
            if !(o.epsilon >= k.epsilon && o.sigma_min <= k.ofactor && k.ofactor <= o.sigma_max) {
                continue;
            }
            let (nu, nv) = (pad(o.nx)?, pad(o.ny)?);
            if nu as f64 / o.nx as f64 > o.sigma_max || nv as f64 / o.ny as f64 > o.sigma_max {
                continue;
            }
            (nu, nv)
        };
        let mut p = Plan {
            kernel_index: index,
            supp: k.w,
            nu,
            nv,
            ofactor: (nu as f64 / o.nx as f64).min(nv as f64 / o.ny as f64),
            ..base
        };
        let occupied = match planes::<T>(&mut centers, o, input, &mut p, k.ofactor, budget) {
            Ok(n) => n,
            Err(e) if e == "too many w planes" => {
                reason = "too many w planes";
                continue;
            }
            Err(e) => return Err(e),
        };
        let Some(e) = estimate::<T>(o, &p, occupied, budget)? else {
            reason = "grid exceeds memory budget";
            continue;
        };
        if [
            uv[0] * o.pixsize_x * nu as f64,
            uv[1] * o.pixsize_y * nv as f64,
        ]
        .iter()
        .any(|x| !x.is_finite() || x.abs() > 2_f64.powi(52))
        {
            reason = "grid coordinate out of range";
            continue;
        }
        // Prefer a single pass, then the frozen work score and table order.
        if best.is_none_or(|(_, b)| (e.batch < p.nvis, e.cost) < (b.batch < p.nvis, b.cost)) {
            best = Some((p, e));
        }
    }
    best.ok_or_else(|| reason.into())
}

pub(super) struct Screen {
    pub(super) scale: f64,
    pub(super) step: Z<f64>,
}

pub(crate) struct Trial<'a> {
    pub plan: Plan,
    pub(super) options: &'a Options,
    pub(super) input: Input<'a>,
    pub(super) batch: usize,
    pub(super) scalar: Option<Operator<'a>>,
    pub(super) pixels: std::sync::Arc<Vec<Screen>>,
}

pub(crate) fn prepare<'a, T: Real>(
    o: &'a Options,
    u: &'a [f64],
    f: &'a [f64],
    z: VisData<'a>,
    w: Weights<'a>,
    mask: Option<&'a [u8]>,
    skip_zero: bool,
    budget: usize,
) -> Result<Trial<'a>> {
    let input = Input::new(u, f, z, w, mask, skip_zero)?;
    let mut op = Trial {
        plan: Plan::default(),
        options: o,
        input,
        batch: 0,
        scalar: None,
        pixels: Default::default(),
    };
    if [o.center_x, o.center_y, o.pixsize_x, o.pixsize_y]
        .iter()
        .chain(f)
        .any(|v| !v.is_finite())
    {
        let control = Operator::new::<T>(o, u, f, z, w, mask, skip_zero)?;
        op.plan = control.plan;
        op.scalar = Some(control);
        execution::record(Estimate::default(), Diagnostics::default());
        return Ok(op);
    }
    let (p, e) = choose::<T>(o, input, budget)?;
    op.plan = p;
    op.batch = e.batch;
    let mut d = Diagnostics::default();
    if p.nvis != 0 {
        if execution::current() == Engine::PlannedControl {
            let mut control = Operator::select::<T>(o, u, f, z, w, mask, skip_zero)?;
            control.plan = p;
            (control.pixels, d) = field(o, &p)?;
            op.scalar = Some(control);
        } else {
            (op.pixels, d) = response::cached::<T>(o, p)?;
        }
    }
    execution::record(e, d);
    Ok(op)
}

pub fn plan_with_budget<T: Real>(
    o: &Options,
    u: &[f64],
    f: &[f64],
    z: Option<&[Z<T>]>,
    w: Option<&[T]>,
    mask: Option<&[u8]>,
    bytes: usize,
) -> Result<(Plan, Estimate)> {
    o.check(f)?;
    let input = Input::new(
        u,
        f,
        z.map_or(VisData::Unit, T::vis_data),
        w.map_or(Weights::None, T::weights),
        mask,
        z.is_some(),
    )?;
    let (p, e) = choose::<T>(o, input, bytes)?;
    if p.nvis > 0 && o.kernel.is_some() {
        correction(o, &p)?;
    }
    Ok((p, e))
}
pub fn plan<T: Real>(
    o: &Options,
    u: &[f64],
    f: &[f64],
    z: Option<&[Z<T>]>,
    w: Option<&[T]>,
    mask: Option<&[u8]>,
) -> Result<Plan> {
    Ok(plan_with_budget(o, u, f, z, w, mask, Engine::Tiles.budget())?.0)
}
pub fn gridding_footprint<T: Real>(
    o: &Options,
    u: &[f64],
    f: &[f64],
    weights: &[f64],
    _held: usize,
) -> Result<(Plan, usize)> {
    o.check(f)?;
    let (p, e) = choose::<T>(
        o,
        Input::new(u, f, VisData::Unit, Weights::F64(weights), None, false)?,
        Engine::Tiles.budget(),
    )?;
    Ok((p, e.bytes))
}
