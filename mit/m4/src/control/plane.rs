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

// Input column, grid column, width, FFT workspace, phase, high and low parts.
type InversionBand<'a, T> = (
    usize,
    usize,
    usize,
    &'a mut Work<T>,
    &'a mut [Z<f64>],
    &'a mut [T],
    &'a mut [f64],
);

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

// Disjoint column bands, in image order. Never split one across the
// periodic seam. Only prediction needs an exclusive strided grid view.
fn bands(ny: usize, nv: usize, count: usize) -> impl Iterator<Item = (usize, usize, usize)> {
    let half = ny / 2;
    let band = half.div_ceil(count / 2);
    [0, half].into_iter().flat_map(move |base| {
        (0..half).step_by(band).map(move |offset| {
            let col = if base == 0 {
                nv - half + offset
            } else {
                offset
            };
            (base + offset, col, band.min(half - offset))
        })
    })
}

struct Columns<'a, T> {
    base: *mut Z<T>,
    pitch: usize,
    width: usize,
    borrow: std::marker::PhantomData<&'a mut [Z<T>]>,
}
// SAFETY: each view owns disjoint columns of every row for its lifetime.
// Each is sent to one worker and never shared or cloned.
unsafe impl<T: Send> Send for Columns<'_, T> {}
impl<'a, T: Real> Columns<'a, T> {
    fn split(cells: &'a mut [Z<T>], pitch: usize, ny: usize, count: usize) -> Vec<(usize, Self)> {
        let ptr = cells.as_mut_ptr();
        bands(ny, pitch, count)
            .map(|(j, col, width)| {
                (
                    j,
                    Self {
                        base: ptr.wrapping_add(col),
                        pitch,
                        width,
                        borrow: std::marker::PhantomData,
                    },
                )
            })
            .collect()
    }

    // The transformed strip is column-major. This is the only write to
    // the retained part of these rows before the row FFT.
    fn write(&mut self, offset: usize, strip: &[Z<T>], active: &[bool]) {
        let height = active.len();
        let width = strip.len() / height;
        assert!(offset + width <= self.width);
        for (i, &used) in active.iter().enumerate() {
            if used {
                // SAFETY: split assigns disjoint intervals inside pitch.
                // active has one entry per grid row. Only this worker
                // holds this interval until all bands have completed.
                let row = unsafe {
                    std::slice::from_raw_parts_mut(self.base.add(i * self.pitch + offset), width)
                };
                for (j, x) in row.iter_mut().enumerate() {
                    *x = strip[j * height + i];
                }
            }
        }
    }
}

#[derive(Clone, Copy)]
struct Phase {
    t: i64,
    advance: bool,
    sensitive: bool,
}
impl Phase {
    #[inline]
    fn update(self, op: &planner::Trial, i: usize, j: usize, a: &mut Z<f64>) -> Z<f64> {
        if self.advance {
            *a *= op.pixels[j * op.options.nx + i].step;
        } else {
            let z = op.plan.dw * (direction(op.options, i, j).0 - op.plan.nshift);
            *a = screen(self.t as f64, z, self.sensitive);
        }
        *a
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
    fn phase_rule(&mut self, op: &planner::Trial, t: i64) -> Phase {
        let sensitive = planner::sensitive(op.options, &op.plan);
        // Restart at absolute multiples, at every gap and for long products.
        let advance = !sensitive && self.previous == Some(t - 1) && t.rem_euclid(16) != 0;
        self.previous = Some(t);
        Phase {
            t,
            advance,
            sensitive,
        }
    }

    pub(super) fn invert(&mut self, op: &planner::Trial, t: i64, out: &mut [T], sums: &mut [f64]) {
        let o = op.options;
        self.rows(o.ny, false);
        let phase = self.phase_rule(op, t);
        let (nu, nv) = (op.plan.nu, op.plan.nv);
        let stride = sum_width::<T>();
        let mut angles = &mut self.phase[..];
        let (mut high, mut parts) = (out, sums);
        let mut jobs = Vec::with_capacity(self.work.len());
        for ((j, col, n), work) in bands(o.ny, nv, self.work.len()).zip(&mut self.work) {
            let len = n * o.nx;
            jobs.push((
                j,
                col,
                n,
                work,
                angles.split_off_mut(..len).unwrap(),
                high.split_off_mut(..len).unwrap(),
                parts.split_off_mut(..len * stride).unwrap(),
            ));
        }
        let cells = &self.grid.cells;
        let fft = &self.u;
        let run = |(base, col, n, work, angles, high, parts): InversionBand<'_, T>| {
            for start in (0..n).step_by(STRIP) {
                let width = STRIP.min(n - start);
                let strip = &mut work.strip[..nu * width];
                for (i, row) in cells.chunks_exact(nv).enumerate() {
                    for (j, &x) in row[col + start..col + start + width].iter().enumerate() {
                        strip[j * nu + i] = x;
                    }
                }
                fft.process_with_scratch(strip, &mut work.scratch);
                for (d, column) in strip.chunks_exact(nu).enumerate() {
                    let j = start + d;
                    let off = j * o.nx;
                    let angles = &mut angles[off..off + o.nx];
                    let high = &mut high[off..off + o.nx];
                    let parts = &mut parts[off * stride..(off + o.nx) * stride];
                    let half = o.nx / 2;
                    let crop = column[nu - half..].iter().chain(&column[..half]);
                    for (i, ((&z, a), pair)) in crop
                        .zip(angles)
                        .zip(parts.chunks_exact_mut(stride))
                        .enumerate()
                    {
                        let a = phase.update(op, i, base + j, a);
                        let mut sum = Sum {
                            value: if T::SINGLE { pair[1] } else { high[i].to() },
                            low: pair[0],
                        };
                        sum.add(z.re.to() * a.re - z.im.to() * a.im);
                        pair[0] = sum.low;
                        if T::SINGLE {
                            pair[1] = sum.value;
                        } else {
                            high[i] = T::of(sum.value);
                        }
                    }
                }
            }
        };
        if self.parallel {
            jobs.into_par_iter().for_each(run);
        } else {
            jobs.into_iter().for_each(run);
        }
    }

    pub(super) fn predict(&mut self, op: &planner::Trial, t: i64, sky: &[f64]) {
        let o = op.options;
        let phase = self.phase_rule(op, t);
        let (nu, nv) = (op.plan.nu, op.plan.nv);
        let mut angles = &mut self.phase[..];
        let mut jobs = Vec::with_capacity(self.work.len());
        for ((base, band), work) in Columns::split(&mut self.grid.cells, nv, o.ny, self.work.len())
            .into_iter()
            .zip(&mut self.work)
        {
            let n = band.width * o.nx;
            jobs.push((base, band, work, angles.split_off_mut(..n).unwrap()));
        }
        let fft = &self.u;
        let active = &self.active;
        let run = |(base, mut band, work, angles): (
            usize,
            Columns<'_, T>,
            &mut Work<T>,
            &mut [Z<f64>],
        )| {
            for start in (0..band.width).step_by(STRIP) {
                let width = STRIP.min(band.width - start);
                let strip = &mut work.strip[..nu * width];
                for (d, column) in strip.chunks_exact_mut(nu).enumerate() {
                    let j = start + d;
                    let off = j * o.nx;
                    let a = &mut angles[off..off + o.nx];
                    let src = &sky[(base + j) * o.nx..][..o.nx];
                    let half = o.nx / 2;
                    let (lo, rest) = column.split_at_mut(half);
                    let (middle, hi) = rest.split_at_mut(nu - o.nx);
                    middle.fill(Z::zero());
                    for (i, ((dst, angle), &x)) in
                        hi.iter_mut().chain(lo).zip(a).zip(src).enumerate()
                    {
                        let z = phase.update(op, i, base + j, angle).conj() * x;
                        *dst = Z::new(T::of(z.re), T::of(z.im));
                    }
                }
                fft.process_with_scratch(strip, &mut work.scratch);
                band.write(start, strip, active);
            }
        };
        if self.parallel {
            jobs.into_par_iter().for_each(run);
        } else {
            jobs.into_iter().for_each(run);
        }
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
