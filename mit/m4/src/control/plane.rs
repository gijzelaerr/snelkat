// SPDX-License-Identifier: MIT
//! Plain unnormalised whole-plane transforms using the existing rustfft
//! dependency. Same library calls and buffer layout in all plane-order modes.
use super::tiled::Grid;
use super::*;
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

pub(super) struct Plane {
    nu: usize,
    nv: usize,
    u: Arc<dyn Fft<f64>>,
    v: Arc<dyn Fft<f64>>,
    rows: Vec<Z<f64>>,
    columns: Vec<Z<f64>>,
    scratch: Vec<Z<f64>>,
}
impl Plane {
    pub(super) fn new(p: Plan, forward: bool) -> Self {
        let mut planner = FftPlanner::new();
        let direction = if forward {
            FftDirection::Forward
        } else {
            FftDirection::Inverse
        };
        let (nu, nv) = (p.nu, p.nv);
        let u = planner.plan_fft(nu, direction);
        let v = planner.plan_fft(nv, direction);
        let scratch =
            vec![Z::default(); u.get_inplace_scratch_len().max(v.get_inplace_scratch_len())];
        Self {
            nu,
            nv,
            u,
            v,
            rows: vec![Z::default(); nu * nv],
            columns: vec![Z::default(); nu * nv],
            scratch,
        }
    }
    fn index(&self, o: &Options, i: usize, j: usize) -> usize {
        let a = (self.nu - o.nx / 2 + i) % self.nu;
        let b = (self.nv - o.ny / 2 + j) % self.nv;
        a * self.nv + b
    }
    fn transpose(&mut self, to_columns: bool) {
        for (i, row) in self.rows.chunks_exact_mut(self.nv).enumerate() {
            for (j, value) in row.iter_mut().enumerate() {
                let column = &mut self.columns[j * self.nu + i];
                if to_columns {
                    *column = *value;
                } else {
                    *value = *column;
                }
            }
        }
    }
    pub(super) fn invert(&mut self, op: &Operator, grid: &Grid, t: i64, sums: &mut [Sum]) {
        grid.read(&mut self.rows);
        self.v
            .process_with_scratch(&mut self.rows, &mut self.scratch);
        self.transpose(true);
        self.u
            .process_with_scratch(&mut self.columns, &mut self.scratch);
        let o = op.options;
        let sensitive = planner::sensitive(o, &op.plan);
        for (idx, (sum, p)) in sums.iter_mut().zip(&op.pixels).enumerate() {
            let bin = self.index(o, idx / o.ny, idx % o.ny);
            let value = self.columns[bin % self.nv * self.nu + bin / self.nv];
            sum.add((value * screen(t as f64, p.z, sensitive)).re);
        }
    }
    pub(super) fn predict<T: Real>(&mut self, op: &Operator, grid: &mut Grid, t: i64, sky: &[T]) {
        self.columns.fill(Z::default());
        let o = op.options;
        let sensitive = planner::sensitive(o, &op.plan);
        for (idx, (&value, p)) in sky.iter().zip(&op.pixels).enumerate() {
            let bin = self.index(o, idx / o.ny, idx % o.ny);
            self.columns[bin % self.nv * self.nu + bin / self.nv] =
                screen(t as f64, p.z, sensitive).conj() * (value.to() * p.scale);
        }
        self.u
            .process_with_scratch(&mut self.columns, &mut self.scratch);
        self.transpose(false);
        self.v
            .process_with_scratch(&mut self.rows, &mut self.scratch);
        grid.write(&self.rows);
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
