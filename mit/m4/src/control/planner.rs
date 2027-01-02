// SPDX-License-Identifier: MIT
//! Search-derived feasibility and a deterministic, timing-free work estimate.
use super::*;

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
}

fn estimate(o: &Options, p: &Plan, occupied: usize) -> Result<Estimate> {
    let cells = size(p.nu, p.nv)?;
    let j = size(o.nx, o.ny)?;
    let layers = if o.do_wgridding { p.supp } else { 1 };
    let copies = size(p.nvis, layers)?;
    let updates = size(copies, p.supp * p.supp)?;
    // Upper bound for one plane, including partial boundary tiles, transform
    // work storage, pixel diagnostics, samples, memberships and split records.
    let tile = tiled::SIDE;
    let tiled_cells = size(size(p.nu.div_ceil(tile), p.nv.div_ceil(tile))?, tile * tile)?;
    // Tiny grids may wrap more than once per axis. At most nine runs
    // per axis for W <= 16 and lengths >= 2, including both endpoints.
    let sample_bytes = if p.nu.min(p.nv) < p.supp { 12288 } else { 2048 };
    let bytes = 64_u128 * cells as u128
        + 17 * tiled_cells as u128
        + 128 * j as u128
        + sample_bytes * p.nvis as u128
        + 32 * copies as u128
        + 1024 * (p.nu as u128 + p.nv as u128);
    let log = |n: usize| (n - 1).ilog2() + 1;
    let cost = 8 * updates as u128
        + occupied as u128 * (cells as u128 * (log(p.nu) + log(p.nv)) as u128 + 4 * j as u128)
        + bytes.div_ceil(64);
    Ok(Estimate {
        occupied,
        updates,
        bytes: bytes.try_into().map_err(|_| "size overflow")?,
        cost,
    })
}

fn geometry(o: &Options, active: &[Sample]) -> Plan {
    let mut p = Plan {
        nvis: active.len(),
        wmin_d: f64::INFINITY,
        ..Plan::default()
    };
    for s in active {
        p.wmin_d = p.wmin_d.min(s.w.abs());
        p.wmax_d = p.wmax_d.max(s.w.abs());
    }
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
            p.nshift = (p.nm1min + p.nm1max) / 2.;
        }
    }
    p
}

pub(super) fn sensitive(o: &Options, p: &Plan) -> bool {
    let radius = (p.nm1max - p.nshift).abs().max((p.nm1min - p.nshift).abs());
    o.do_wgridding && TAU * (0.5 * f64::EPSILON) * (p.wmax_d * radius) >= o.epsilon
}

fn planes(o: &Options, active: &[Sample], p: &mut Plan, sigma: f64) -> Result<usize> {
    if !o.do_wgridding {
        p.nplanes = 1;
        return Ok(1);
    }
    let r = (p.nm1max - p.nshift).abs().max((p.nm1min - p.nshift).abs());
    // Once a single rounded screen product can cost the request, use
    // the control's w coordinate system, independent of uv padding.
    // Its normalised interval is contained in every searched interval.
    let edge = if sensitive(o, p) { 0.2 } else { 0.5 / sigma };
    p.dw = if r == 0. { 1. } else { edge / r };
    let mut starts = Vec::with_capacity(active.len());
    for s in active {
        let t = sign(o.flip_w) * s.w / p.dw;
        if !t.is_finite() || t.abs() > 2_f64.powi(52) {
            return Err("too many w planes".into());
        }
        starts.push(t.ceil() as i64 - (p.supp / 2) as i64);
    }
    starts.sort_unstable();
    p.wmin = starts[0] as f64 * p.dw;
    p.nplanes = usize::try_from(starts[starts.len() - 1] - starts[0] + p.supp as i64)
        .map_err(|_| "too many w planes")?;
    // Cardinality of the union, including both wings but no gaps.
    Ok(p.supp
        + starts
            .windows(2)
            .map(|w| (w[1] - w[0]).min(p.supp as i64) as usize)
            .sum::<usize>())
}

fn choose<T: Real>(op: &mut Operator, budget: usize) -> Result<Estimate> {
    if op.active.is_empty() {
        return Ok(Estimate::default());
    }
    let o = op.options;
    o.check_grid()?;
    if o.kernel.is_none() && T::SINGLE && o.epsilon <= if o.do_wgridding { 8e-9 } else { 1e-9 } {
        return Err(INFEASIBLE.into());
    }
    let base = geometry(o, &op.active);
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
        let Ok(occupied) = planes(o, &op.active, &mut p, k.ofactor) else {
            reason = "too many w planes";
            continue;
        };
        let e = estimate(o, &p, occupied)?;
        if e.bytes > budget {
            reason = "grid exceeds memory budget";
            continue;
        }
        if op.active.iter().any(|s| {
            [s.u * o.pixsize_x * nu as f64, s.v * o.pixsize_y * nv as f64]
                .iter()
                .any(|x| !x.is_finite() || x.abs() > 2_f64.powi(52))
        }) {
            reason = "grid coordinate out of range";
            continue;
        }
        if best.is_none_or(|(_, b)| e.cost < b.cost) {
            best = Some((p, e));
        }
    }
    let (plan, e) = best.ok_or(reason)?;
    op.plan = plan;
    Ok(e)
}

pub(crate) fn prepare<'a, T: Real>(
    o: &'a Options,
    u: &[f64],
    f: &[f64],
    z: VisData,
    w: Weights,
    mask: Option<&[u8]>,
    skip_zero: bool,
    budget: usize,
) -> Result<Operator<'a>> {
    let mut op = Operator::select::<T>(o, u, f, z, w, mask, skip_zero)?;
    if !op.active.is_empty()
        && [o.center_x, o.center_y, o.pixsize_x, o.pixsize_y]
            .iter()
            .chain(f)
            .any(|v| !v.is_finite())
    {
        execution::record(Estimate::default(), Diagnostics::default());
        return Operator::new::<T>(o, u, f, z, w, mask, skip_zero);
    }
    let e = choose::<T>(&mut op, budget)?;
    let mut d = Diagnostics::default();
    if !op.active.is_empty() {
        (op.pixels, d) = field(o, &op.plan)?;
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
    let mut op = Operator::select::<T>(
        o,
        u,
        f,
        z.map_or(VisData::Unit, T::vis_data),
        w.map_or(Weights::None, T::weights),
        mask,
        z.is_some(),
    )?;
    let e = choose::<T>(&mut op, bytes)?;
    if e.occupied > 0 {
        correction(o, &op.plan)?;
    }
    Ok((op.plan, e))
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
    let mut op = Operator::select::<T>(o, u, f, VisData::Unit, Weights::F64(weights), None, false)?;
    let e = choose::<T>(&mut op, Engine::Tiles.budget())?;
    Ok((op.plan, e.bytes))
}
