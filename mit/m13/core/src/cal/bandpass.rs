// SPDX-License-Identifier: MIT
//! Interpolate bounded gaps in a channelized B solution.

pub use m13_stub::Complex32;

use std::f64::consts::{PI, TAU};

/// Round the difference before choosing the shorter arc. In particular,
/// the nearest binary32 value to pi lies just outside the positive bound.
fn arc(delta: f32) -> f32 {
    let angle = f64::from(delta);
    if angle > PI {
        (angle - TAU) as f32
    } else if angle < -PI {
        (angle + TAU) as f32
    } else {
        delta
    }
}

/// Only the two original endpoints contribute. Keep each product rounded
/// separately from its addition, including when the gap is a single cell.
fn interpolate(values: &mut [Complex32], flags: &mut [bool], stride: usize) {
    let left = values[0];
    let right = values[values.len() - 1];
    // IEEE arithmetic does not select a unique payload when both operands
    // are NaNs. The reference gives priority to the upper endpoint, then
    // to the real part within an endpoint. Quiet only the computed words.
    if let Some(nan) = [right.re, right.im, left.re, left.im]
        .into_iter()
        .find(|x| x.is_nan())
    {
        let quiet = f32::from_bits(nan.to_bits() | 0x0040_0000);
        for i in (stride..values.len() - 1).step_by(stride) {
            values[i] = Complex32::new(quiet, quiet);
            flags[i] = false;
        }
        return;
    }
    let radius = left.re.hypot(left.im);
    let phase = left.im.atan2(left.re);
    let dr = right.re.hypot(right.im) - radius;
    let dp = arc(right.im.atan2(right.re) - phase);
    let span = (values.len() - 1) / stride;
    for offset in 1..span {
        let t = offset as f32 / span as f32;
        let a = radius + dr * t;
        let p = phase + dp * t;
        values[offset * stride] = Complex32::new(a * p.cos(), a * p.sin());
        flags[offset * stride] = false;
    }
}

/// Repair runs of at most `maxgap` flagged channels, independently within
/// each row and parameter. Adjacent parameters occupy adjacent cells.
/// A flag at either edge has no bracketing pair and remains unchanged.
pub fn fill_gaps(
    sol: &mut [Complex32],
    flag: &mut [bool],
    nrow: usize,
    nchan: usize,
    npar: usize,
    maxgap: usize,
) -> Result<(), String> {
    let cells = nrow
        .checked_mul(nchan)
        .and_then(|v| v.checked_mul(npar))
        .ok_or("bandpass dimensions overflow")?;
    if sol.len() != cells || flag.len() != cells {
        return Err(format!(
            "expected {cells} cells, got {} solutions and {} flags",
            sol.len(),
            flag.len()
        ));
    }
    if cells == 0 || maxgap == 0 || nchan < 3 {
        return Ok(());
    }

    let width = nchan * npar;
    for (values, mask) in sol
        .chunks_exact_mut(width)
        .zip(flag.chunks_exact_mut(width))
    {
        for hand in 0..npar {
            let mut previous = None;
            for hi in (hand..width).step_by(npar) {
                if mask[hi] {
                    continue;
                }
                if let Some(lo) = previous {
                    let missing = (hi - lo) / npar - 1;
                    if (1..=maxgap).contains(&missing) {
                        interpolate(&mut values[lo..=hi], &mut mask[lo..=hi], npar);
                    }
                }
                previous = Some(hi);
            }
        }
    }
    Ok(())
}
