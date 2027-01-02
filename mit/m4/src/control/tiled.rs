// SPDX-License-Identifier: MIT
//! Stable tile order. All cells of a footprint are local, including the
//! periodic halo. Commit partial sums in tile order, independent of scheduling.
use super::plane::Plane;
use super::planner::{first, fraction, Trial};
use super::*;
use rayon::prelude::*;
use rustfft::num_traits::Zero;

pub(super) const SIDE: usize = 32;
const MAX: usize = 16;
const PITCH: usize = SIDE + MAX;
const AREA: usize = PITCH * PITCH;
const LANES: usize = 16;
type C = Z<f64>;

pub(super) fn zeros<T: Zero + Clone>(n: usize) -> Result<Vec<T>> {
    let mut v = Vec::new();
    v.try_reserve_exact(n)
        .map_err(|_| "plane buffer exceeds memory")?;
    v.resize(n, T::zero());
    Ok(v)
}
pub(super) fn reserve<T>(n: usize) -> Result<Vec<T>> {
    let mut v = Vec::new();
    v.try_reserve_exact(n)
        .map_err(|_| "working buffer exceeds memory")?;
    Ok(v)
}
pub(super) struct Grid<T> {
    pub(super) cells: Vec<Z<T>>,
}
impl<T: Real> Grid<T> {
    pub(super) fn new(p: Plan) -> Result<Self> {
        Ok(Self {
            cells: zeros(size(p.nu, p.nv)?)?,
        })
    }
}

#[derive(Clone, Copy)]
struct Record {
    tile: usize,
    start: i64,
    index: usize,
    local: usize,
    frac: [f64; 3],
    value: C,
    sum: C,
}
impl Record {
    fn new<T: Real>(o: &Options, p: Plan, s: Sample, data: Option<VisData>) -> Self {
        let w = sign(o.flip_w) * s.w;
        let a =
            s.u * o.center_x + s.v * o.center_y + if o.do_wgridding { w * p.nshift } else { 0. };
        let origin = cis(a);
        let x = sign(o.flip_u) * s.u * o.pixsize_x * p.nu as f64;
        let y = sign(o.flip_v) * s.v * o.pixsize_y * p.nv as f64;
        let z = if o.do_wgridding { w / p.dw } else { 0. };
        let u = first(x, p.supp).rem_euclid(p.nu as i64) as usize;
        let v = first(y, p.supp).rem_euclid(p.nv as i64) as usize;
        Self {
            tile: (u / SIDE * SIDE) * p.nv + v / SIDE * SIDE,
            start: if o.do_wgridding { first(z, p.supp) } else { 0 },
            local: (u % SIDE) * PITCH + v % SIDE,
            index: s.index,
            frac: [x, y, z].map(|x| fraction(x, p.supp)),
            value: if let Some(data) = data {
                origin * (data.get::<T>(s.index) * s.weight)
            } else {
                origin.conj() * s.weight
            },
            sum: C::default(),
        }
    }
}
#[path = "counting.rs"]
mod counting;
pub(super) fn storage<T: Real>(p: &Plan, pixels: usize, cells: usize, n: usize) -> u128 {
    let complex = size_of::<Z<T>>() as u128;
    let grid = complex * cells as u128;
    let tiles = complex * AREA as u128 * LANES as u128;
    let field = (size_of::<planner::Screen>()
        + size_of::<C>()
        + plane::sum_width::<T>() * size_of::<f64>()) as u128
        * pixels as u128;
    // Column strip, conservative allowance for FFT scratch and twiddles.
    let axes = p.nu as u128 + p.nv as u128;
    let fft = complex
        * (plane::TASKS as u128 * (plane::STRIP as u128 * p.nu as u128 + 8 * axes) + 32 * axes);
    grid + tiles
        + field
        + fft
        + 32 * axes
        + 16384
        + size_of::<Record>() as u128 * n as u128
        + counting::overhead(n, p)
}

// Copy contiguous runs, including multiple wraps on tiny forced grids.
fn transfer<T: Real, const SPREAD: bool>(
    grid: &mut [Z<T>],
    buf: &mut [Z<T>],
    p: Plan,
    tile: usize,
) {
    let row = tile / p.nv;
    let col = tile % p.nv;
    let width = SIDE + p.supp - 1;
    for i in 0..width {
        let base = (row + i) % p.nu * p.nv;
        let mut left = &mut buf[i * PITCH..i * PITCH + width];
        let mut j = col;
        while !left.is_empty() {
            let n = left.len().min(p.nv - j);
            let cells = &mut grid[base + j..base + j + n];
            if SPREAD {
                for (g, b) in cells.iter_mut().zip(&*left) {
                    *g = *g + *b;
                }
            } else {
                left[..n].copy_from_slice(cells);
            }
            j = 0;
            left = &mut left[n..];
        }
    }
}

#[path = "packets.rs"]
mod packets;
type Job<'a, T> = Option<(&'a mut [Record], &'a mut [Z<T>])>;
struct Schedule<T: Real> {
    fit: packets::Fit<T>,
    records: Vec<Record>,
    starts: Vec<i64>,
    tiles: Vec<std::ops::Range<usize>>,
    positions: Vec<usize>,
    groups: Vec<std::ops::Range<usize>>,
    buffers: Vec<Z<T>>,
    parallel: bool,
}
impl<T: Real> Schedule<T> {
    fn new(op: &Trial, engine: Engine) -> Result<Self> {
        let tile_count = op
            .batch
            .min(op.plan.nu.div_ceil(SIDE) * op.plan.nv.div_ceil(SIDE));
        Ok(Self {
            fit: packets::Fit::new(
                kernel_row(op.plan.kernel_index).unwrap(),
                engine == Engine::Simd,
            ),
            records: reserve(op.batch)?,
            starts: reserve(op.batch.min(op.plan.nplanes))?,
            positions: zeros(op.batch)?,
            tiles: reserve(tile_count)?,
            groups: reserve(tile_count)?,
            buffers: zeros(AREA * LANES)?,
            parallel: engine != Engine::PlaneOrder,
        })
    }
    fn batch(
        &mut self,
        op: &Trial,
        source: &mut impl Iterator<Item = Sample>,
        data: Option<VisData>,
    ) -> bool {
        self.records.clear();
        self.records.extend(
            source
                .take(op.batch)
                .map(|s| Record::new::<T>(op.options, op.plan, s, data)),
        );
        if self.records.is_empty() {
            return false;
        }
        counting::sort(
            &mut self.records,
            self.parallel,
            &mut self.positions,
            &mut self.starts,
            &mut self.tiles,
        );
        true
    }
    fn visit(&mut self, op: &Trial, mut f: impl FnMut(&mut Self, i64)) {
        let mut end = i64::MIN;
        let layers = if op.options.do_wgridding {
            op.plan.supp as i64
        } else {
            1
        };
        for i in 0..self.starts.len() {
            let start = self.starts[i];
            for t in start.max(end)..start + layers {
                self.groups.clear();
                for range in &self.tiles {
                    let offset = range.start;
                    let tile = &self.records[range.clone()];
                    let a = tile.partition_point(|s| s.start <= t - layers);
                    let b = tile.partition_point(|s| s.start <= t);
                    if a < b {
                        self.groups.push(offset + a..offset + b);
                    }
                }
                f(self, t);
            }
            end = start + layers;
        }
    }
    fn mark_rows(&self, p: Plan, active: &mut [bool]) {
        active.fill(false);
        for group in &self.groups {
            let row = self.records[group.start].tile / p.nv;
            for i in row..row + SIDE + p.supp - 1 {
                active[i % p.nu] = true;
            }
        }
    }
    fn apply<const SPREAD: bool>(&mut self, op: &Trial, t: i64, grid: &mut [Z<T>]) {
        let p = op.plan;
        let fit = &self.fit;
        if SPREAD {
            grid.fill(Z::zero());
        }
        for batch in self.groups.chunks(LANES) {
            let mut rest = &mut self.records[..];
            let mut offset = 0;
            let mut tasks: [Job<'_, T>; LANES] = std::array::from_fn(|_| None);
            for ((dst, range), buf) in tasks
                .iter_mut()
                .zip(batch)
                .zip(self.buffers.as_chunks_mut::<AREA>().0)
            {
                let (head, tail) = rest.split_at_mut(range.end - offset);
                let samples = &mut head[range.start - offset..];
                offset = range.end;
                rest = tail;
                if SPREAD {
                    buf.fill(Z::zero());
                } else {
                    transfer::<_, false>(grid, buf, p, samples[0].tile);
                }
                *dst = Some((samples, buf));
            }
            let run =
                |(samples, buf)| fit.sweep::<SPREAD>(buf, samples, t, op.options.do_wgridding);
            if self.parallel && batch.len() > 1 {
                tasks.into_par_iter().flatten().for_each(run);
            } else {
                tasks.into_iter().flatten().for_each(run);
            }
            if SPREAD {
                for (range, buf) in batch.iter().zip(self.buffers.as_chunks_mut::<AREA>().0) {
                    transfer::<_, true>(grid, buf, p, self.records[range.start].tile);
                }
            }
        }
    }
}

pub(crate) fn invert<T: Real>(
    op: &Trial,
    engine: Engine,
    data: VisData,
    out: &mut [T],
) -> Result<()> {
    if let Some(control) = &op.scalar {
        return control.invert(data, out);
    }
    if op.plan.nvis == 0 {
        out.fill(T::zero());
        return Ok(());
    }
    execution::install(|| {
        let mut s = Schedule::<T>::new(op, engine)?;
        let mut transform = Plane::new(op, false, s.parallel)?;
        let stride = plane::sum_width::<T>();
        let mut sums = zeros::<f64>(size(out.len(), stride)?)?;
        out.fill(T::zero());
        let mut source = op.input.samples::<T>();
        while s.batch(op, &mut source, Some(data)) {
            s.visit(op, |s, t| {
                s.mark_rows(op.plan, &mut transform.active);
                s.apply::<true>(op, t, transform.cells());
                transform.invert(op, t, out, &mut sums);
            });
        }
        for ((dst, parts), p) in out
            .iter_mut()
            .zip(sums.chunks_exact(stride))
            .zip(op.pixels.iter())
        {
            let high = if T::SINGLE { parts[1] } else { dst.to() };
            *dst = T::of((high + parts[0]) * p.scale);
        }
        Ok(())
    })
}
pub(crate) fn predict<T: Real>(
    op: &Trial,
    engine: Engine,
    sky: &[T],
    out: &mut [Z<T>],
) -> Result<()> {
    if let Some(control) = &op.scalar {
        control.predict(sky, out);
        return Ok(());
    }
    out.fill(Z::zero());
    if op.plan.nvis == 0 {
        return Ok(());
    }
    execution::install(|| {
        let mut s = Schedule::<T>::new(op, engine)?;
        let mut transform = Plane::new(op, true, s.parallel)?;
        let mut source = op.input.samples::<T>();
        while s.batch(op, &mut source, None) {
            s.visit(op, |s, t| {
                s.mark_rows(op.plan, &mut transform.active);
                transform.predict(op, t, sky);
                s.apply::<false>(op, t, transform.cells());
            });
            for x in &s.records {
                let v = x.value * x.sum;
                out[x.index] = Z::new(T::of(v.re), T::of(v.im));
            }
        }
        Ok(())
    })
}
pub(crate) fn available() -> bool {
    #[cfg(target_arch = "x86_64")]
    {
        is_x86_feature_detected!("avx2") && is_x86_feature_detected!("fma")
    }
    #[cfg(not(target_arch = "x86_64"))]
    {
        false
    }
}

/// Single-plane experiment. Stage exactly the same records, packet loop and
/// halo transfers as the operator. The caller supplies pre-sorted coordinates.
pub struct Inner<T: Real> {
    p: Plan,
    fit: packets::Fit<T>,
    buf: Vec<Z<T>>,
    samples: Vec<Record>,
}
impl<T: Real> Inner<T> {
    pub fn new(index: usize, n: usize, points: impl Iterator<Item = ([f64; 2], Z<T>)>) -> Self {
        let k = kernel_row(index).unwrap();
        let p = Plan {
            nu: n,
            nv: n,
            supp: k.w,
            ..Plan::default()
        };
        let samples = points
            .enumerate()
            .map(|(index, ([x, y], value))| {
                let [a, b] = [x, y].map(|c| first(c, k.w).rem_euclid(n as i64) as usize);
                Record {
                    index,
                    tile: (a / SIDE * SIDE) * n + b / SIDE * SIDE,
                    local: (a % SIDE) * PITCH + b % SIDE,
                    start: 0,
                    frac: [fraction(x, k.w), fraction(y, k.w), 0.],
                    value: C::new(value.re.to(), value.im.to()),
                    sum: C::default(),
                }
            })
            .collect();
        Self {
            p,
            fit: packets::Fit::new(k, true),
            buf: zeros(AREA).unwrap(),
            samples,
        }
    }
    pub fn groups(&self) -> usize {
        self.samples.chunk_by(|x, y| x.tile == y.tile).count()
    }
    pub fn run<const SPREAD: bool>(&mut self, grid: &mut [Z<T>], pred: &mut [Z<T>]) {
        for tile in self.samples.chunk_by_mut(|a, b| a.tile == b.tile) {
            let base = tile[0].tile;
            if SPREAD {
                self.buf.fill(Z::zero());
            } else {
                transfer::<_, false>(grid, &mut self.buf, self.p, base);
            }
            self.fit.sweep::<SPREAD>(&mut self.buf, tile, 0, false);
            if SPREAD {
                transfer::<_, true>(grid, &mut self.buf, self.p, base);
            } else {
                for s in tile {
                    pred[s.index] = Z::new(T::of(s.sum.re), T::of(s.sum.im));
                    s.sum = C::default();
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stable_sample_order() {
        let o = Options {
            nx: 36,
            ny: 20,
            pixsize_x: 0.002,
            pixsize_y: 0.003,
            epsilon: 1e-4,
            ..Options::default()
        };
        let u = [1.; 3 * 101];
        let op = planner::prepare::<f64>(
            &o,
            &u,
            &[C_LIGHT],
            VisData::Unit,
            Weights::None,
            None,
            false,
            usize::MAX,
        )
        .unwrap();
        let mut schedule = Schedule::<f64>::new(&op, Engine::Tiles).unwrap();
        schedule.batch(&op, &mut op.input.samples::<f64>(), None);
        assert!(schedule.records.iter().map(|s| s.index).eq(0..101));
    }
}
