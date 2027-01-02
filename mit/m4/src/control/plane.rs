// SPDX-License-Identifier: MIT
//! Plain unnormalised whole-plane transforms using the existing rustfft
//! dependency. Same library calls and buffer layout in all plane-order modes.
use super::tiled::Grid;
use super::*;
use rustfft::num_traits::Zero;
use rustfft::{Fft, FftDirection, FftPlanner};
use std::sync::Arc;

fn screen(t: f64, z: f64, sensitive: bool) -> Z<f64> {
    let turns = t * z;
    // Subtract the integral turns before the product is rounded. Both
    // directions must see the same signed residual.
    cis(if sensitive {
        t.mul_add(z, -turns.round())
    } else {
        turns
    })
}

use rayon::prelude::*;
pub(super) const STRIP: usize = 16;
pub(super) const TASKS: usize = 16;
// Keep the high part in the destination when the destination is f64.
pub(super) fn sum_width<T: Real>() -> usize {
    if T::SINGLE {
        2
    } else {
        1
    }
}

struct Work<T> {
    strip: Vec<Z<T>>,
    scratch: Vec<Z<T>>,
}
pub(super) struct Plane<T: Real> {
    grid: Grid<T>,
    u: Arc<dyn Fft<T>>,
    v: Arc<dyn Fft<T>>,
    work: Vec<Work<T>>,
    phase: Vec<Z<f64>>,
    previous: Option<i64>,
    parallel: bool,
    pub(super) active: Vec<bool>,
}

fn blocks<T: Send, U: Send>(
    a: &mut [T],
    b: &mut [U],
    n: usize,
    parallel: bool,
    f: impl Fn(usize, &mut [T], &mut U) + Sync + Send,
) {
    let run = |(i, (rows, item))| f(i * n, rows, item);
    if parallel {
        a.par_chunks_mut(n)
            .zip(b.par_iter_mut())
            .enumerate()
            .for_each(run);
    } else {
        a.chunks_mut(n).zip(b.iter_mut()).enumerate().for_each(run);
    }
}

// The owner hands out disjoint column ranges in one parallel pass. The
// borrow keeps rows exclusive until every task has finished its writeback.
struct Columns<'a, T> {
    base: *mut Z<T>,
    pitch: usize,
    borrow: std::marker::PhantomData<&'a mut [Z<T>]>,
}
// SAFETY: each value owns an exclusive stripe of every row. It is moved
// into one task, never cloned or shared across tasks.
unsafe impl<T: Send> Send for Columns<'_, T> {}
impl<'a, T: Real> Columns<'a, T> {
    fn bands(cells: &'a mut [Z<T>], pitch: usize, ny: usize, count: usize) -> Vec<(Self, usize)> {
        let mut ranges = Vec::with_capacity(count);
        let base_ptr = cells.as_mut_ptr();
        let per_half = count.div_ceil(2);
        let band = (ny / 2).div_ceil(per_half);
        for base in [0, pitch - ny / 2] {
            for start in (0..ny / 2).step_by(band) {
                ranges.push((
                    Self {
                        base: base_ptr.wrapping_add(base + start),
                        pitch,
                        borrow: std::marker::PhantomData,
                    },
                    band.min(ny / 2 - start),
                ));
            }
        }
        ranges
    }
    // SAFETY: caller passes the length returned with this band. Ranges
    // are subsets of [0,ny/2) and [pitch-ny/2,pitch), never overlapping.
    unsafe fn transform(&mut self, n: usize, fft: &dyn Fft<T>, work: &mut Work<T>) {
        let height = fft.len();
        for start in (0..n).step_by(STRIP) {
            let width = STRIP.min(n - start);
            let strip = &mut work.strip[..height * width];
            for i in 0..height {
                let row = self.base.add(i * self.pitch + start);
                for j in 0..width {
                    strip[j * height + i] = *row.add(j);
                }
            }
            fft.process_with_scratch(strip, &mut work.scratch);
            for i in 0..height {
                let row = self.base.add(i * self.pitch + start);
                for j in 0..width {
                    *row.add(j) = strip[j * height + i];
                }
            }
        }
    }
}

impl<T: Real> Plane<T> {
    pub(super) fn new(op: &planner::Trial, forward: bool, parallel: bool) -> Result<Self> {
        let p = op.plan;
        let mut planner = FftPlanner::new();
        let direction = if forward {
            FftDirection::Forward
        } else {
            FftDirection::Inverse
        };
        let u = planner.plan_fft(p.nu, direction);
        let v = planner.plan_fft(p.nv, direction);
        let count = if parallel {
            rayon::current_num_threads()
                .clamp(2, TASKS)
                .next_multiple_of(2)
        } else {
            2
        };
        let mut work = tiled::reserve(count)?;
        for _ in 0..count {
            work.push(Work {
                scratch: tiled::zeros(
                    u.get_inplace_scratch_len().max(v.get_inplace_scratch_len()),
                )?,
                strip: tiled::zeros(size(p.nu, STRIP)?)?,
            });
        }
        let mut active = tiled::reserve(p.nu)?;
        active.resize(p.nu, false);
        Ok(Self {
            grid: Grid::new(p)?,
            u,
            v,
            work,
            phase: tiled::zeros(op.pixels.len())?,
            previous: None,
            parallel,
            active,
        })
    }
    pub(super) fn cells(&mut self) -> &mut [Z<T>] {
        &mut self.grid.cells
    }

    fn columns(&mut self, ny: usize) {
        let bands = Columns::bands(&mut self.grid.cells, self.v.len(), ny, self.work.len());
        let fft = self.u.as_ref();
        let run = |((mut band, n), w): ((Columns<'_, T>, usize), &mut Work<T>)| {
            // SAFETY: consume each band with its own width, exactly once.
            unsafe {
                band.transform(n, fft, w);
            }
        };
        if self.parallel {
            bands.into_par_iter().zip(&mut self.work).for_each(run);
        } else {
            bands.into_iter().zip(&mut self.work).for_each(run);
        }
    }
    fn rows(&mut self, ny: usize, forward: bool) {
        let nv = self.v.len();
        let n = self.u.len().div_ceil(self.work.len()) * nv;
        let fft = self.v.as_ref();
        let active = &self.active;
        blocks(
            &mut self.grid.cells,
            &mut self.work,
            n,
            self.parallel,
            |start, rows, w| {
                for (i, row) in rows.chunks_exact_mut(nv).enumerate() {
                    if active[start / nv + i] {
                        if forward {
                            row[ny / 2..nv - ny / 2].fill(Z::zero());
                        }
                        fft.process_with_scratch(row, &mut w.scratch);
                    }
                }
            },
        );
    }
    fn phases(&mut self, op: &planner::Trial, t: i64) {
        let sensitive = planner::sensitive(op.options, &op.plan);
        // Restart at absolute multiples, at every gap and for long products.
        let advance = !sensitive && self.previous == Some(t - 1) && t.rem_euclid(16) != 0;
        self.previous = Some(t);
        let o = op.options;
        let update = |(i, row): (usize, &mut [Z<f64>])| {
            if advance {
                for (a, p) in row.iter_mut().zip(&op.pixels[i * o.ny..]) {
                    *a *= p.step;
                }
            } else {
                for (j, a) in row.iter_mut().enumerate() {
                    // Re-form the exact coordinate at a restart instead of
                    // storing a third f64 beside every complex phase step.
                    let z = op.plan.dw * (direction(o, i, j).0 - op.plan.nshift);
                    *a = screen(t as f64, z, sensitive);
                }
            }
        };
        if self.parallel {
            self.phase.par_chunks_mut(o.ny).enumerate().for_each(update);
        } else {
            self.phase.chunks_mut(o.ny).enumerate().for_each(update);
        }
    }
    pub(super) fn invert(&mut self, op: &planner::Trial, t: i64, out: &mut [T], sums: &mut [f64]) {
        let o = op.options;
        self.rows(o.ny, false);
        self.columns(o.ny);
        self.phases(op, t);
        let (nu, nv) = (op.plan.nu, op.plan.nv);
        let stride = sum_width::<T>();
        let run = |(i, (dst, row)): (usize, (&mut [T], &mut [f64]))| {
            let start = (nu - o.nx / 2 + i) % nu * nv;
            let src = &self.grid.cells[start..start + nv];
            let phase = &self.phase[i * o.ny..][..o.ny];
            for (j, (parts, &a)) in row.chunks_exact_mut(stride).zip(phase).enumerate() {
                let z = src[(nv - o.ny / 2 + j) % nv];
                let mut sum = Sum {
                    value: if T::SINGLE { parts[1] } else { dst[j].to() },
                    low: parts[0],
                };
                sum.add(z.re.to() * a.re - z.im.to() * a.im);
                parts[0] = sum.low;
                if T::SINGLE {
                    parts[1] = sum.value;
                } else {
                    dst[j] = T::of(sum.value);
                }
            }
        };
        if self.parallel {
            out.par_chunks_mut(o.ny)
                .zip(sums.par_chunks_mut(o.ny * stride))
                .enumerate()
                .for_each(run);
        } else {
            out.chunks_mut(o.ny)
                .zip(sums.chunks_mut(o.ny * stride))
                .enumerate()
                .for_each(run);
        }
    }
    pub(super) fn predict(&mut self, op: &planner::Trial, t: i64, sky: &[T]) {
        let o = op.options;
        self.phases(op, t);
        let (nu, nv) = (op.plan.nu, op.plan.nv);
        let phase = &self.phase;
        let run = |(r, row): (usize, &mut [Z<T>])| {
            let i = (r + o.nx / 2) % nu;
            if i >= o.nx {
                row[..o.ny / 2].fill(Z::zero());
                row[nv - o.ny / 2..].fill(Z::zero());
            } else {
                for j in 0..o.ny {
                    let bin = (nv - o.ny / 2 + j) % nv;
                    let k = i * o.ny + j;
                    let z = phase[k].conj() * (sky[k].to() * op.pixels[k].scale);
                    row[bin] = Z::new(T::of(z.re), T::of(z.im));
                }
            }
        };
        if self.parallel {
            self.grid.cells.par_chunks_mut(nv).enumerate().for_each(run);
        } else {
            self.grid.cells.chunks_mut(nv).enumerate().for_each(run);
        }
        self.columns(o.ny);
        self.rows(o.ny, true);
    }
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn avoid_rounding_before_turn_reduction() {
        // Exact dyadics. t*z = 4096 + 1/8 + 2^-38 + 2^-53,
        // so a plain product loses the last term before reduction.
        let t = 32769.;
        let z = 0.125 + 2_f64.powi(-53);
        let fractional = (0.125 + 2_f64.powi(-38)) + 2_f64.powi(-53);
        for sign in [-1., 1.] {
            let expected = cis(sign * fractional);
            assert_eq!(screen(sign * t, z, true), expected);
            assert_ne!(screen(sign * t, z, false), expected);
        }
    }
}
