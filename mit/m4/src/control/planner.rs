// SPDX-License-Identifier: MIT
//! Search-derived feasibility and a deterministic, timing-free work estimate.
use super::*;
use rayon::prelude::*;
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
    pub(super) fn sample<T: Real>(self, index: usize) -> Sample {
        let row = index / self.freq.len();
        let scale = self.freq[index % self.freq.len()] / C_LIGHT;
        Sample {
            index,
            weight: self.weights.get::<T>(index),
            u: self.uvw[3 * row] * scale,
            v: self.uvw[3 * row + 1] * scale,
            w: self.uvw[3 * row + 2] * scale,
        }
    }

    pub(super) fn len(self) -> usize {
        (self.uvw.len() / 3) * self.freq.len()
    }

    pub(super) fn active<T: Real>(self, index: usize) -> bool {
        self.mask.is_none_or(|m| m[index] != 0)
            && self.weights.active(index)
            && self.weights.get::<T>(index) != 0.
            && (!self.skip || self.data.get::<T>(index) != Z::default())
    }

    fn geometry<T: Real>(
        self,
        o: &Options,
        budget: usize,
    ) -> Result<(Plan, [f64; 2], [Centers; 4])> {
        let mut p = Plan {
            wmin_d: f64::INFINITY,
            ..Plan::default()
        };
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
        const JOBS: usize = 16;
        const ROWS_PER_JOB: usize = 4096;
        let parallel = matches!(execution::current(), Engine::Tiles | Engine::Simd);
        let cap = budget / (128 * PADS.len() * (JOBS + 1));
        let spacing = PADS.map(|sigma| spacing(&p, sigma));
        let rows = self.uvw.as_chunks::<3>().0;
        let scan = |(chunk, rows): (usize, &[[f64; 3]])| -> Result<Scan> {
            let mut part = Scan::default();
            for (r, xyz) in rows.iter().enumerate() {
                let row = chunk * ROWS_PER_JOB + r;
                let base = row * self.freq.len();
                if xyz.iter().any(|x| !x.is_finite())
                    && (base..base + self.freq.len())
                        .any(|i| self.mask.is_none_or(|m| m[i] != 0) && self.weights.active(i))
                {
                    return Err(format!("non-finite uvw at row {row}"));
                }
                for (c, &hz) in self.freq.iter().enumerate() {
                    if !self.active::<T>(base + c) {
                        continue;
                    }
                    let scale = hz / C_LIGHT;
                    let w = xyz[2] * scale;
                    part.uv[0] = part.uv[0].max((xyz[0] * scale).abs());
                    part.uv[1] = part.uv[1].max((xyz[1] * scale).abs());
                    part.n += 1;
                    part.lo = part.lo.min(w.abs());
                    part.hi = part.hi.max(w.abs());
                    if o.do_wgridding {
                        for (set, dw) in part.sets.iter_mut().zip(spacing) {
                            set.insert(sign(o.flip_w) * w / dw, cap);
                        }
                    }
                }
            }
            Ok(part)
        };
        let mut total = Scan::default();
        // Merge in input order. Bound the number of simultaneous sparse sets
        // even in a very large pool.
        for block in rows.chunks(ROWS_PER_JOB * JOBS).enumerate() {
            let (b, slice) = block;
            let merge = |part| total.merge(part, cap);
            if slice.len() > ROWS_PER_JOB && parallel {
                let parts: Vec<_> = execution::install(|| {
                    slice
                        .par_chunks(ROWS_PER_JOB)
                        .enumerate()
                        .map(|(i, r)| scan((b * JOBS + i, r)))
                        .collect()
                });
                parts
                    .into_iter()
                    .collect::<Result<Vec<_>>>()?
                    .into_iter()
                    .for_each(merge);
            } else {
                for (i, r) in slice.chunks(ROWS_PER_JOB).enumerate() {
                    total.merge(scan((b * JOBS + i, r))?, cap);
                }
            }
        }
        if total.n == 0 {
            return Ok((Plan::default(), total.uv, total.sets));
        }
        p.nvis = total.n;
        p.wmin_d = total.lo;
        p.wmax_d = total.hi;
        Ok((p, total.uv, total.sets))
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

// A half-cell centre encodes both tie rules. For even supports round it
// up to a whole cell, for odd supports round down. Signed division must
// round towards minus infinity even to the left of the origin.
const PADS: [f64; 4] = [1.5, 1.75, 2., 2.5];
fn spacing(p: &Plan, sigma: f64) -> f64 {
    let r = (p.nm1max - p.nshift).abs().max((p.nm1min - p.nshift).abs());
    if r == 0. {
        1.
    } else {
        (0.5 / sigma) / r
    }
}

#[derive(Default)]
struct Centers {
    bits: [u64; 16],
    outer: std::collections::BTreeSet<i64>,
    overflow: bool,
    invalid: bool,
}

impl Centers {
    #[inline]
    fn insert(&mut self, t: f64, cap: usize) {
        if t.abs() <= 2_f64.powi(52) {
            let c = t.ceil();
            let key = 2 * c as i64 - i64::from(c - t >= 0.5);
            if (-512..512).contains(&key) {
                let bit = (key + 512) as usize;
                self.bits[bit / 64] |= 1 << (bit % 64);
            } else {
                self.sparse(key, cap);
            }
        } else {
            self.invalid = true;
        }
    }
    fn sparse(&mut self, key: i64, cap: usize) {
        if !self.overflow && self.outer.insert(key) && self.outer.len() > cap {
            self.overflow = true;
        }
    }
    fn apply(&self, p: &mut Plan) -> Result<usize> {
        if self.invalid {
            return Err("too many w planes".into());
        }
        let mut lo = i64::MAX;
        let mut end = i64::MIN;
        let mut count = 0usize;
        let mut visit = |key: i64| {
            let start =
                (key + i64::from(p.supp.is_multiple_of(2))).div_euclid(2) - (p.supp / 2) as i64;
            let stop = start + p.supp as i64;
            lo = lo.min(start);
            count += (stop - start.max(end)) as usize;
            end = stop;
        };
        for &k in self.outer.range(..0) {
            visit(k);
        }
        for (i, mut word) in self.bits.into_iter().enumerate() {
            while word != 0 {
                visit((64 * i) as i64 + word.trailing_zeros() as i64 - 512);
                word &= word - 1;
            }
        }
        for &k in self.outer.range(0..) {
            visit(k);
        }
        p.nplanes = (end - lo).try_into().map_err(|_| "too many w planes")?;
        p.wmin = lo as f64 * p.dw;
        Ok(count)
    }
}
struct Scan {
    n: usize,
    uv: [f64; 2],
    lo: f64,
    hi: f64,
    sets: [Centers; 4],
}
impl Default for Scan {
    fn default() -> Self {
        Self {
            n: 0,
            uv: [0.; 2],
            lo: f64::INFINITY,
            hi: 0.,
            sets: Default::default(),
        }
    }
}
impl Scan {
    fn merge(&mut self, part: Self, cap: usize) {
        self.n += part.n;
        self.lo = self.lo.min(part.lo);
        self.hi = self.hi.max(part.hi);
        for (a, b) in self.uv.iter_mut().zip(part.uv) {
            *a = a.max(b);
        }
        for (dst, src) in self.sets.iter_mut().zip(part.sets) {
            for (a, b) in dst.bits.iter_mut().zip(src.bits) {
                *a |= b;
            }
            dst.invalid |= src.invalid;
            dst.overflow |= src.overflow;
            for k in src.outer {
                dst.sparse(k, cap);
            }
        }
    }
}

fn planes<T: Real>(
    centers: &[Centers; 4],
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
    let pad = if sensitive(o, p) { 2.5 } else { sigma };
    p.dw = spacing(p, pad);
    let set = &centers[PADS.iter().position(|&x| x == pad).unwrap()];
    if !set.overflow {
        return set.apply(p);
    }
    // Only when even the sparse overflow keys cannot fit the planning
    // allowance, retain the bounded, streaming union for extreme spans.
    let cap = (budget / 256).min(p.nvis);
    if cap == 0 {
        return Err("grid exceeds memory budget".into());
    }
    let (mut lower, mut lo, mut end) = (i64::MIN, i64::MAX, i64::MIN);
    let mut count = 0usize;
    loop {
        let mut keys = std::collections::BTreeSet::new();
        let mut next = i64::MAX;
        for i in (0..input.len()).filter(|&i| input.active::<T>(i)) {
            let t = sign(o.flip_w) * input.sample::<T>(i).w / p.dw;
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
    let (base, uv, centers) = input.geometry::<T>(o, budget)?;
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
            // The row reports the double-precision window target. At low
            // padding, single-precision plane errors dominate (search/floor7.py).
            let floor = if T::SINGLE && k.w == 9 && k.ofactor == 1.5 {
                7e-5
            } else {
                k.epsilon
            };
            if !(o.epsilon >= floor && o.sigma_min <= k.ofactor && k.ofactor <= o.sigma_max) {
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
        let occupied = match planes::<T>(&centers, o, input, &mut p, k.ofactor, budget) {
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn signed_centres_match_explicit_footprints() {
        let mut scan = Scan::default();
        let mut points = Vec::new();
        for base in [-1e9, -257., -256., -32., -1., 0., 31., 255., 256., 1e9] {
            let mut part = Scan::default();
            let tie: f64 = base + 0.5;
            for t in [base, tie.next_down(), tie, tie.next_up()] {
                part.sets[0].insert(t, 100);
                points.push(t);
            }
            scan.merge(part, 100);
        }
        for supp in 5..=16 {
            let mut p = Plan {
                supp,
                dw: 1.,
                ..Plan::default()
            };
            let explicit: std::collections::BTreeSet<_> = points
                .iter()
                .flat_map(|&t| {
                    let a = first(t, supp);
                    a..a + supp as i64
                })
                .collect();
            assert_eq!(scan.sets[0].apply(&mut p).unwrap(), explicit.len());
            assert_eq!(p.wmin, *explicit.first().unwrap() as f64);
            assert_eq!(
                p.nplanes,
                (explicit.last().unwrap() - explicit.first().unwrap() + 1) as usize
            );
        }
        scan.sets[0].insert(2_f64.powi(53), 100);
        assert_eq!(
            scan.sets[0].apply(&mut Plan::default()).unwrap_err(),
            "too many w planes"
        );
    }
}
