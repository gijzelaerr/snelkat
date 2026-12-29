// SPDX-License-Identifier: MIT
//! Standalone module tree and test adapter. The checkout supplies its own binding.

#[path = "core/src/cal/mod.rs"]
pub mod cal;

use cal::bandpass::{Complex32, fill_gaps};

/// Exercise the same scalar buffers as the Python extension in isolation.
///
/// # Safety
/// The caller must supply non-overlapping writable arrays for the given
/// dimensions, in float32 pairs and uint8 respectively.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn m13_fill(
    rows: usize,
    channels: usize,
    hands: usize,
    limit: usize,
    pairs: *mut f32,
    flags: *mut u8,
) -> bool {
    let Some(n) = rows
        .checked_mul(channels)
        .and_then(|v| v.checked_mul(hands))
    else {
        return false;
    };
    if n == 0 {
        return true;
    }
    if n > isize::MAX as usize / size_of::<Complex32>() {
        return false;
    }
    // SAFETY: the Python adapter checks alignment, lengths and writability.
    let data = unsafe { std::slice::from_raw_parts_mut(pairs, 2 * n) };
    let mask = unsafe { std::slice::from_raw_parts_mut(flags, n) };
    let mut z: Vec<_> = data
        .as_chunks::<2>()
        .0
        .iter()
        .map(|p| Complex32::new(p[0], p[1]))
        .collect();
    let mut bad: Vec<_> = mask.iter().map(|&v| v != 0).collect();
    if fill_gaps(&mut z, &mut bad, rows, channels, hands, limit).is_err() {
        return false;
    }
    for (p, value) in data.as_chunks_mut::<2>().0.iter_mut().zip(z) {
        *p = [value.re, value.im];
    }
    for (dst, value) in mask.iter_mut().zip(bad) {
        *dst = u8::from(value);
    }
    true
}
