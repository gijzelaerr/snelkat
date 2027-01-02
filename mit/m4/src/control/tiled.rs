// SPDX-License-Identifier: MIT
//! One plane at a time, one writer per tile. Only independent tap products
//! are vectorised. Neither tile completion order nor worker ID enters a sum.
use super::plane::Plane;
use super::*;
use rayon::prelude::*;

pub(super) const SIDE: usize = 32;
type C = Z<f64>;
type Tile = [C; SIDE * SIDE];
pub(super) struct Grid {
    nv: usize,
    pitch: usize,
    cells: Vec<Tile>,
}
impl Grid {
    fn new(p: Plan) -> Self {
        let pitch = p.nv.div_ceil(SIDE);
        Self {
            nv: p.nv,
            pitch,
            cells: vec![[C::default(); SIDE * SIDE]; pitch * p.nu.div_ceil(SIDE)],
        }
    }
    pub(super) fn read(&self, rows: &mut [C]) {
        for (u, row) in rows.chunks_exact_mut(self.nv).enumerate() {
            for (v, dst) in row.chunks_mut(SIDE).enumerate() {
                let tile = &self.cells[u / SIDE * self.pitch + v];
                let start = u % SIDE * SIDE;
                dst.copy_from_slice(&tile[start..start + dst.len()]);
            }
        }
    }
    pub(super) fn write(&mut self, rows: &[C]) {
        for (u, row) in rows.chunks_exact(self.nv).enumerate() {
            for (v, src) in row.chunks(SIDE).enumerate() {
                let tile = &mut self.cells[u / SIDE * self.pitch + v];
                let start = u % SIDE * SIDE;
                tile[start..start + src.len()].copy_from_slice(src);
            }
        }
    }
}

// A run ends at either a periodic seam or a tile edge. Repeated wraps on
// forced small grids are retained, in ascending tap order.
#[derive(Clone, Copy)]
struct Run {
    bin: usize,
    start: usize,
    len: usize,
}
fn runs(w: &Window, n: usize) -> impl Iterator<Item = Run> {
    let mut bin = w.start.rem_euclid(n as i64) as usize;
    let mut start = 0;
    let width = w.taps.len();
    std::iter::from_fn(move || {
        if start == width {
            return None;
        }
        let len = (width - start).min(SIDE - bin % SIDE).min(n - bin);
        let run = Run { bin, start, len };
        bin = (bin + len) % n;
        start += len;
        Some(run)
    })
}

struct Footprint {
    u: Window,
    v: Window,
    w: Window,
    origin: C,
}
impl Footprint {
    fn new(op: &Operator, s: &Sample) -> Self {
        let p = op.plan;
        let k = kernel_row(p.kernel_index).unwrap();
        let o = op.options;
        let w = sign(o.flip_w) * s.w;
        let a =
            s.u * o.center_x + s.v * o.center_y + if o.do_wgridding { w * p.nshift } else { 0. };
        Self {
            origin: cis(a),
            u: Window::new(k, sign(o.flip_u) * s.u * o.pixsize_x * p.nu as f64),
            v: Window::new(k, sign(o.flip_v) * s.v * o.pixsize_y * p.nv as f64),
            w: if o.do_wgridding {
                Window::new(k, w / p.dw)
            } else {
                Window {
                    start: 0,
                    taps: vec![1.],
                }
            },
        }
    }
    fn weight(&self, t: i64) -> f64 {
        self.w.taps[(t - self.w.start) as usize]
    }
}
struct Schedule {
    windows: Vec<Footprint>,
    copies: Vec<(i64, usize)>,
    parallel: bool,
    vector: bool,
}
impl Schedule {
    fn new(op: &Operator, engine: Engine) -> Self {
        let parallel = engine != Engine::PlaneOrder;
        let make = |s: &Sample| Footprint::new(op, s);
        let windows: Vec<_> = if parallel {
            op.active.par_iter().map(make).collect()
        } else {
            op.active.iter().map(make).collect()
        };
        let mut copies = Vec::with_capacity(op.active.len() * windows[0].w.taps.len());
        for (id, x) in windows.iter().enumerate() {
            for d in 0..x.w.taps.len() {
                copies.push((x.w.start + d as i64, id));
            }
        }
        // The secondary key is the original active-sample ordinal.
        copies.sort_unstable();
        Self {
            windows,
            copies,
            parallel,
            vector: engine == Engine::Simd && available(),
        }
    }
    fn planes(&self) -> impl Iterator<Item = &[(i64, usize)]> {
        self.copies.chunk_by(|a, b| a.0 == b.0)
    }
}

struct Part {
    id: usize,
    u: Run,
    v: Run,
}
fn spread(
    grid: &mut Grid,
    bins: &mut [Vec<Part>],
    p: Plan,
    s: &Schedule,
    plane: &[(i64, usize)],
    values: &[C],
) {
    let t = plane[0].0;
    for b in bins.iter_mut() {
        b.clear();
    }
    for &(_, id) in plane {
        let x = &s.windows[id];
        for u in runs(&x.u, p.nu) {
            for v in runs(&x.v, p.nv) {
                bins[u.bin / SIDE * grid.pitch + v.bin / SIDE].push(Part { id, u, v });
            }
        }
    }
    let apply = |(tile, parts): (&mut Tile, &Vec<Part>)| {
        tile.fill(C::default());
        for &Part { id, u, v } in parts {
            let x = &s.windows[id];
            let base = values[id] * x.weight(t);
            let weights = &x.v.taps[v.start..v.start + v.len];
            for i in 0..u.len {
                let offset = (u.bin % SIDE + i) * SIDE + v.bin % SIDE;
                add(
                    &mut tile[offset..offset + v.len],
                    weights,
                    base * x.u.taps[u.start + i],
                    s.vector,
                );
            }
        }
    };
    if s.parallel {
        grid.cells
            .par_iter_mut()
            .zip(bins.par_iter())
            .for_each(apply);
    } else {
        grid.cells.iter_mut().zip(bins.iter()).for_each(apply);
    }
}

fn gather(grid: &Grid, p: Plan, s: &Schedule, plane: &[(i64, usize)], sums: &mut [(Sum, Sum)]) {
    let read = |&(t, id): &(i64, usize)| {
        let x = &s.windows[id];
        let mut sum = C::default();
        for u in runs(&x.u, p.nu) {
            for i in 0..u.len {
                let mut row = C::default();
                for v in runs(&x.v, p.nv) {
                    let tile = &grid.cells[u.bin / SIDE * grid.pitch + v.bin / SIDE];
                    let offset = (u.bin % SIDE + i) * SIDE + v.bin % SIDE;
                    dot(
                        &mut row,
                        &tile[offset..offset + v.len],
                        &x.v.taps[v.start..v.start + v.len],
                        s.vector,
                    );
                }
                sum += row * x.u.taps[u.start + i];
            }
        }
        sum * x.weight(t)
    };
    let values: Vec<_> = if s.parallel {
        plane.par_iter().map(read).collect()
    } else {
        plane.iter().map(read).collect()
    };
    for (&(_, id), v) in plane.iter().zip(values) {
        sums[id].0.add(v.re);
        sums[id].1.add(v.im);
    }
}

pub(crate) fn invert<T: Real>(
    op: &Operator,
    engine: Engine,
    data: VisData,
    out: &mut [T],
) -> Result<()> {
    if engine == Engine::PlannedControl || op.pixels.is_empty() {
        return op.invert(data, out);
    }
    execution::install(|| {
        let s = Schedule::new(op, engine);
        let values: Vec<_> = op
            .active
            .iter()
            .zip(&s.windows)
            .map(|(a, x)| x.origin * (data.get::<T>(a.index) * a.weight))
            .collect();
        let mut grid = Grid::new(op.plan);
        let mut bins: Vec<_> = (0..grid.cells.len()).map(|_| Vec::new()).collect();
        let mut sums = vec![Sum::default(); out.len()];
        let mut transform = Plane::new(op.plan, false);
        for plane in s.planes() {
            spread(&mut grid, &mut bins, op.plan, &s, plane, &values);
            transform.invert(op, &grid, plane[0].0, &mut sums);
        }
        for ((dst, sum), p) in out.iter_mut().zip(sums).zip(&op.pixels) {
            *dst = T::of(sum.total() * p.scale);
        }
    });
    Ok(())
}

pub(crate) fn predict<T: Real>(
    op: &Operator,
    engine: Engine,
    sky: &[T],
    out: &mut [Z<T>],
) -> Result<()> {
    if engine == Engine::PlannedControl || op.pixels.is_empty() {
        op.predict(sky, out);
        return Ok(());
    }
    execution::install(|| {
        let s = Schedule::new(op, engine);
        let mut grid = Grid::new(op.plan);
        let mut sums = vec![(Sum::default(), Sum::default()); op.active.len()];
        let mut transform = Plane::new(op.plan, true);
        for plane in s.planes() {
            transform.predict(op, &mut grid, plane[0].0, sky);
            gather(&grid, op.plan, &s, plane, &mut sums);
        }
        out.fill(Z::new(T::of(0.), T::of(0.)));
        for ((a, x), (re, im)) in op.active.iter().zip(&s.windows).zip(sums) {
            let v = x.origin.conj() * C::new(re.total(), im.total()) * a.weight;
            out[a.index] = Z::new(T::of(v.re), T::of(v.im));
        }
    });
    Ok(())
}

pub(crate) fn available() -> bool {
    #[cfg(target_arch = "x86_64")]
    {
        is_x86_feature_detected!("avx2")
    }
    #[cfg(not(target_arch = "x86_64"))]
    {
        false
    }
}
fn add(dst: &mut [C], weights: &[f64], value: C, _vector: bool) {
    #[cfg(target_arch = "x86_64")]
    if _vector {
        // SAFETY: Schedule checked AVX2. Both slices have the same tap count.
        return unsafe { packet::add(dst, weights, value) };
    }
    for (d, &w) in dst.iter_mut().zip(weights) {
        *d += value * w;
    }
}
fn dot(acc: &mut C, src: &[C], weights: &[f64], _vector: bool) {
    #[cfg(target_arch = "x86_64")]
    if _vector {
        // SAFETY: as for add. Reduce the products in scalar tap order.
        return unsafe { packet::dot(acc, src, weights) };
    }
    for (&a, &w) in src.iter().zip(weights) {
        *acc += a * w;
    }
}

#[cfg(target_arch = "x86_64")]
mod packet {
    use super::*;
    use std::arch::x86_64::*;
    #[target_feature(enable = "avx2")]
    pub(super) unsafe fn add(dst: &mut [C], weights: &[f64], value: C) {
        let base = _mm256_setr_pd(value.re, value.im, value.re, value.im);
        let (pairs, tail) = dst.as_chunks_mut::<2>();
        for (pair, &[a, b]) in pairs.iter_mut().zip(weights.as_chunks::<2>().0) {
            let tap = _mm256_setr_pd(a, a, b, b);
            // Complex<f64> is repr(C). A pair contains four consecutive doubles.
            let ptr = pair.as_mut_ptr().cast::<f64>();
            let updated = _mm256_add_pd(_mm256_loadu_pd(ptr), _mm256_mul_pd(base, tap));
            _mm256_storeu_pd(ptr, updated);
        }
        if let [d] = tail {
            *d += value * weights[weights.len() - 1];
        }
    }
    #[target_feature(enable = "avx2")]
    pub(super) unsafe fn dot(acc: &mut C, src: &[C], weights: &[f64]) {
        let (pairs, tail) = src.as_chunks::<2>();
        for (pair, &[a, b]) in pairs.iter().zip(weights.as_chunks::<2>().0) {
            let tap = _mm256_setr_pd(a, a, b, b);
            let data = _mm256_loadu_pd(pair.as_ptr().cast::<f64>());
            let mut products = [0.; 4];
            _mm256_storeu_pd(products.as_mut_ptr(), _mm256_mul_pd(data, tap));
            *acc += C::new(products[0], products[1]);
            *acc += C::new(products[2], products[3]);
        }
        if let [d] = tail {
            *acc += *d * weights[weights.len() - 1];
        }
    }
}
