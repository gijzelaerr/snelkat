// SPDX-License-Identifier: MIT
//! Test-only adapter for the synthetic probes. Keep pointer conversion and
//! the Python bridge's input/output copies out of the calibration module.

use crate::cal::reference::{Mode, apply_refant, minblperant_ok};
use crate::fused::Model;
use crate::jones::C64;
use crate::solve::Problem;
use std::slice::{from_raw_parts, from_raw_parts_mut};

/// # Safety
/// The driver must pass contiguous, correctly sized and aligned arrays as
/// in cal_gain_minblperant. Output must be writable and disjoint from inputs.
#[unsafe(no_mangle)]
unsafe extern "C" fn baseline(
    rows: usize,
    channels: usize,
    times: usize,
    bins: usize,
    antennas: usize,
    data: *const f32,
    weights: *const f32,
    model: *const f32,
    flags: *const u8,
    bad_rows: *const u8,
    left: *const u32,
    right: *const u32,
    time: *const u32,
    freq: *const u32,
    cut: usize,
    out: *mut u8,
) {
    let cells = rows * channels;
    let problem = unsafe {
        Problem {
            nrow: rows,
            nchan: channels,
            ntime_bins: times,
            nfreq_bins: bins,
            nant: antennas,
            data: from_raw_parts(data, cells * 8),
            weights: from_raw_parts(weights, cells * 4),
            model: Model::Stored(from_raw_parts(model, cells * 8)),
            flag: from_raw_parts(flags, cells * 4),
            flag_row: from_raw_parts(bad_rows, rows),
            antenna1: from_raw_parts(left, rows),
            antenna2: from_raw_parts(right, rows),
            time_bin: from_raw_parts(time, rows),
            freq_bin: from_raw_parts(freq, channels),
        }
    };
    let mask = unsafe { from_raw_parts_mut(out, times * bins * antennas) };
    for (dst, good) in mask.iter_mut().zip(minblperant_ok(&problem, cut)) {
        *dst = u8::from(good);
    }
}

/// # Safety
/// As in cal_gain_apply_refant, with an extra reference count and a
/// writable 128-byte error buffer. All mutable buffers must be disjoint.
#[unsafe(no_mangle)]
unsafe extern "C" fn reference(
    times: usize,
    antennas: usize,
    hands: usize,
    channels: usize,
    pairs: *mut f64,
    flags: *mut u8,
    positions: *const f64,
    refs: *const usize,
    count: usize,
    strict: bool,
    used: *mut i32,
    message: *mut u8,
) -> i32 {
    let cells = times * antennas * hands * channels;
    let (pairs, flags, positions, refs, used) = unsafe {
        (
            from_raw_parts_mut(pairs, 2 * cells),
            from_raw_parts_mut(flags, cells),
            from_raw_parts(positions, 3 * antennas),
            from_raw_parts(refs, count),
            from_raw_parts_mut(used, times),
        )
    };
    let mut gains: Vec<_> = pairs
        .as_chunks::<2>()
        .0
        .iter()
        .map(|z| C64::new(z[0], z[1]))
        .collect();
    let mut bad: Vec<_> = flags.iter().map(|&b| b != 0).collect();
    let mode = if strict { Mode::Strict } else { Mode::Flex };
    match apply_refant(
        &mut gains, &mut bad, times, antennas, hands, channels, positions, refs, mode,
    ) {
        Ok(result) => {
            for (dst, z) in pairs.as_chunks_mut::<2>().0.iter_mut().zip(gains) {
                dst.copy_from_slice(&[z.re, z.im]);
            }
            for (dst, b) in flags.iter_mut().zip(bad) {
                *dst = u8::from(b);
            }
            used.copy_from_slice(&result.refant);
            i32::from(result.used_alternate)
        }
        Err(e) => {
            let buf = unsafe { from_raw_parts_mut(message, 128) };
            let n = e.0.len().min(buf.len() - 1);
            buf[..n].copy_from_slice(&e.0.as_bytes()[..n]);
            buf[n] = 0;
            -1
        }
    }
}
