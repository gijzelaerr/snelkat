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
const LANES: usize = 512;

fn lanes(p: &Plan, n: usize) -> usize {
    let tiles = p.nu.div_ceil(SIDE).saturating_mul(p.nv.div_ceil(SIDE));
    n.min(tiles).clamp(16, LANES)
}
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
#[path = "counting.rs"]
mod counting;
pub(super) fn storage<T: Real>(p: &Plan, pixels: usize, cells: usize, n: usize) -> u128 {
    let complex = size_of::<Z<T>>() as u128;
    let grid = complex * cells as u128;
    let tiles = (complex * AREA as u128 + 3 * size_of::<usize>() as u128) * lanes(p, n) as u128;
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

// Read-only for prediction. Include repeated wraps on small forced grids.
fn load<T: Real>(grid: &[Z<T>], buf: &mut [Z<T>], p: Plan, tile: usize) {
    let width = SIDE + p.supp - 1;
    for i in 0..width {
        let base = (tile / p.nv + i) % p.nu * p.nv;
        let mut left = &mut buf[i * PITCH..i * PITCH + width];
        let mut j = tile % p.nv;
        while !left.is_empty() {
            let n = left.len().min(p.nv - j);
            left[..n].copy_from_slice(&grid[base + j..base + j + n]);
            j = 0;
            left = &mut left[n..];
        }
    }
}

fn add<T: Real>(row: &mut [Z<T>], mut col: usize, mut src: &[Z<T>]) {
    while !src.is_empty() {
        let n = src.len().min(row.len() - col);
        for (g, b) in row[col..col + n].iter_mut().zip(src) {
            *g = *g + *b;
        }
        src = &src[n..];
        col = 0;
    }
}

fn store<T: Real>(grid: &mut [Z<T>], buf: &[Z<T>], p: Plan, tile: usize) {
    let width = SIDE + p.supp - 1;
    for i in 0..width {
        let base = (tile / p.nv + i) % p.nu * p.nv;
        add(
            &mut grid[base..base + p.nv],
            tile % p.nv,
            &buf[i * PITCH..i * PITCH + width],
        );
    }
}

// Give workers exclusive strips of output rows. Within each strip replay
// the contributing tiles in order, including the high-row halo last.
fn commit<T: Real>(grid: &mut [Z<T>], buffers: &[Z<T>], tiles: &[usize], p: Plan, parallel: bool) {
    let width = SIDE + p.supp - 1;
    if !parallel || tiles.len() < 8 || p.nu < width {
        for (&tile, buf) in tiles.iter().zip(buffers.as_chunks::<AREA>().0) {
            store(grid, buf, p, tile);
        }
        return;
    }
    const ROWS: usize = 8;
    grid.par_chunks_mut(ROWS * p.nv)
        .enumerate()
        .for_each(|(i, stripe)| {
            let first = i * ROWS;
            let mut replay = |lo: usize| {
                let hi = lo + stripe.len() / p.nv;
                let from = tiles.partition_point(|&tile| tile / p.nv + width <= lo);
                for (k, &tile) in tiles.iter().enumerate().skip(from) {
                    let r = tile / p.nv;
                    if r >= hi {
                        break;
                    }
                    for y in r.max(lo)..hi.min(r + width) {
                        let a = (y - lo) * p.nv;
                        let b = k * AREA + (y - r) * PITCH;
                        add(
                            &mut stripe[a..a + p.nv],
                            tile % p.nv,
                            &buffers[b..b + width],
                        );
                    }
                }
            };
            replay(first);
            if first < width - 1 {
                replay(first + p.nu);
            }
        });
}

#[path = "packets.rs"]
mod packets;
struct Schedule<T: Real> {
    fit: packets::Fit<T>,
    records: Vec<Record>,
    starts: Vec<i64>,
    tiles: Vec<std::ops::Range<usize>>,
    keys: Vec<counting::Key>,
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
            keys: reserve(op.batch)?,
            tiles: reserve(tile_count)?,
            groups: reserve(tile_count)?,
            buffers: zeros(AREA * lanes(&op.plan, op.batch))?,
            parallel: engine != Engine::PlaneOrder,
        })
    }
    fn batch(&mut self, op: &Trial, cursor: &mut usize, data: Option<VisData>) -> bool {
        let end = op.input.len();
        if *cursor == end {
            return false;
        }
        let key = |i| counting::Key::new::<T>(op, i);
        self.keys.clear();
        if op.plan.nvis == end {
            let range = *cursor..end.min(cursor.saturating_add(op.batch));
            *cursor = range.end;
            if self.parallel {
                range
                    .into_par_iter()
                    .map(key)
                    .collect_into_vec(&mut self.keys);
            } else {
                self.keys.extend(range.map(key));
            }
        } else {
            while *cursor < end && self.keys.len() < op.batch {
                let i = *cursor;
                *cursor += 1;
                if op.input.active::<T>(i) {
                    self.keys.push(key(i));
                }
            }
        }
        if self.keys.is_empty() {
            return false;
        }
        counting::sort(
            &mut self.keys,
            self.parallel,
            &mut self.starts,
            &mut self.tiles,
        );
        let build = |k: &counting::Key| k.record::<T>(op, data);
        if self.parallel {
            self.keys
                .par_iter()
                .map(build)
                .collect_into_vec(&mut self.records);
        } else {
            self.records.clear();
            self.records.extend(self.keys.iter().map(build));
        }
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
            if self.parallel {
                grid.par_chunks_mut(16384)
                    .for_each(|block| block.fill(Z::zero()));
            } else {
                grid.fill(Z::zero());
            }
        }
        let mut remaining = &mut self.records[..];
        let mut offset = 0;
        let mut tasks = Vec::with_capacity(self.buffers.len() / AREA);
        let mut tiles = Vec::with_capacity(self.buffers.len() / AREA);
        for batch in self.groups.chunks(self.buffers.len() / AREA) {
            tiles.clear();
            for range in batch {
                let (head, tail) = remaining.split_at_mut(range.end - offset);
                let samples = &mut head[range.start - offset..];
                tiles.push(samples[0].tile);
                tasks.push(samples);
                offset = range.end;
                remaining = tail;
            }
            let run = |(samples, buf): (&mut [Record], &mut [Z<T>])| {
                if SPREAD {
                    buf.fill(Z::zero());
                } else {
                    load(grid, buf, p, samples[0].tile);
                }
                fit.sweep::<SPREAD>(buf, samples, t, op.options.do_wgridding);
            };
            if self.parallel && batch.len() > 1 {
                tasks
                    .par_drain(..)
                    .zip(self.buffers.par_chunks_exact_mut(AREA))
                    .for_each(run);
            } else {
                tasks
                    .drain(..)
                    .zip(self.buffers.as_chunks_mut::<AREA>().0)
                    .for_each(|(samples, buf)| run((samples, buf)));
            }
            if SPREAD {
                commit(grid, &self.buffers, &tiles, p, self.parallel);
            }
        }
    }
}

// Convert between the caller's row-major image and column-major plane
// workspace only once per call. The narrow output strips keep reads local.
fn transpose<T: Send>(
    dst: &mut [T],
    pitch: usize,
    parallel: bool,
    value: impl Fn(usize, usize) -> T + Sync,
) {
    let rows = dst.len() / pitch;
    let run = |(b, block): (usize, &mut [T])| {
        for j in 0..pitch {
            for (r, row) in block.chunks_exact_mut(pitch).enumerate() {
                let i = b * plane::STRIP + r;
                row[j] = value(i * pitch + j, j * rows + i);
            }
        }
    };
    if parallel {
        dst.par_chunks_mut(plane::STRIP * pitch)
            .enumerate()
            .for_each(run);
    } else {
        dst.chunks_mut(plane::STRIP * pitch)
            .enumerate()
            .for_each(run);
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
        let mut source = 0;
        while s.batch(op, &mut source, Some(data)) {
            s.visit(op, |s, t| {
                s.mark_rows(op.plan, &mut transform.active);
                s.apply::<true>(op, t, transform.cells());
                transform.invert(op, t, out, &mut sums);
            });
        }
        // Once all planes are complete, reuse the low part for the
        // corrected answer. The high part in out can then be overwritten.
        let finish = |(i, parts): (usize, &mut [f64])| {
            let high = if T::SINGLE { parts[1] } else { out[i].to() };
            parts[0] = (high + parts[0]) * op.pixels[i].scale;
        };
        if s.parallel {
            sums.par_chunks_exact_mut(stride)
                .enumerate()
                .for_each(finish);
        } else {
            sums.chunks_exact_mut(stride).enumerate().for_each(finish);
        }
        transpose(out, op.options.ny, s.parallel, |_, k| {
            T::of(sums[k * stride])
        });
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
        let mut corrected = zeros::<f64>(sky.len())?;
        transpose(&mut corrected, op.options.nx, s.parallel, |k, i| {
            sky[i].to() * op.pixels[k].scale
        });
        let mut source = 0;
        while s.batch(op, &mut source, None) {
            s.visit(op, |s, t| {
                s.mark_rows(op.plan, &mut transform.active);
                transform.predict(op, t, &corrected);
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
                load(grid, &mut self.buf, self.p, base);
            }
            self.fit.sweep::<SPREAD>(&mut self.buf, tile, 0, false);
            if SPREAD {
                store(grid, &self.buf, self.p, base);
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
    fn ordered_halos_across_full_and_partial_batches() {
        let p = Plan {
            nu: 770,
            nv: 726,
            supp: 16,
            ..Plan::default()
        };
        let tiles: Vec<_> = (0..p.nu)
            .step_by(SIDE)
            .flat_map(|r| (0..p.nv).step_by(SIDE).map(move |c| r * p.nv + c))
            .collect();
        assert!(tiles.len() > LANES);
        let mut serial = vec![Z::<f32>::zero(); p.nu * p.nv];
        let mut parallel = serial.clone();
        let mut buffers = vec![Z::<f32>::zero(); LANES * AREA];
        for batch in tiles.chunks(LANES) {
            for (k, (&tile, buf)) in batch
                .iter()
                .zip(buffers.as_chunks_mut::<AREA>().0)
                .enumerate()
            {
                for (i, x) in buf.iter_mut().enumerate() {
                    // At a seam neighbouring rows and columns overlap. A
                    // reordered commit can lose the unit term entirely.
                    *x = Z::new([1e16, 1., -1e16, 2.][(k + i) % 4], (i + tile) as f32);
                }
                store(&mut serial, buf, p, tile);
            }
            commit(&mut parallel, &buffers, batch, p, true);
        }
        for (a, b) in serial.iter().zip(parallel) {
            assert_eq!(a.re.to_bits(), b.re.to_bits());
            assert_eq!(a.im.to_bits(), b.im.to_bits());
        }
        let bytes = storage::<f32>(&p, 0, p.nu * p.nv, tiles.len());
        assert!(bytes >= ((p.nu * p.nv + AREA * LANES) * size_of::<Z<f32>>()) as u128);
    }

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
        schedule.batch(&op, &mut 0, None);
        assert!(schedule.records.iter().map(|s| s.index).eq(0..101));
    }
}
