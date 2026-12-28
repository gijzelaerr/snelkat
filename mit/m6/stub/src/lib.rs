// SPDX-License-Identifier: MIT
//! Test host for the unchanged MIT C ABI and a synthetic caller of the
//! Rust-only taper entry point. The kernel itself only depends on std.
use m6::weights;
use weights::{UvTapers, WeightClass, WeightSettings, imaging_weights_tapered};

#[path = "../../../../core/src/ffi_weights.rs"]
pub mod ffi_weights;
use ffi_weights::{ImagingWeightInputs, ImagingWeightOutputs};

#[cfg(test)]
mod tests;

/// Test bridge for a single group of sky-probe channels.
///
/// # Safety
/// The input and output buffers must follow the C ABI lengths, with a
/// non-null grid. The taper pointer names seven doubles in declaration order.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn m6_tapered(
    input: &ImagingWeightInputs,
    output: &mut ImagingWeightOutputs,
    taper: &[f64; 7],
) -> i32 {
    let settings = WeightSettings {
        class: match input.class {
            0 => WeightClass::Natural,
            1 => WeightClass::Uniform,
            2 => WeightClass::Briggs(input.robust),
            _ => return 1,
        },
        width: input.width,
        height: input.height,
        scale_x: input.pixel_scale_x,
        scale_y: input.pixel_scale_y,
        super_weight: input.super_weight,
        rank_filter_level: input.rank_filter_level,
        rank_filter_size: input.rank_filter_size,
    };
    let [
        gaussian_beam,
        min_uv_l,
        max_uv_l,
        tukey,
        inner_tukey,
        edge,
        edge_tukey,
    ] = *taper;
    let tapers = UvTapers {
        gaussian_beam,
        min_uv_l,
        max_uv_l,
        tukey,
        inner_tukey,
        edge,
        edge_tukey,
    };
    let (n, c) = (input.nrow, input.nchan);
    // SAFETY: the test adapter checks the array lengths before entry.
    unsafe {
        use std::slice::from_raw_parts;
        let selected: Vec<_> = from_raw_parts(input.row_selected, n)
            .iter()
            .map(|&b| b != 0)
            .collect();
        let Ok((values, grid)) = imaging_weights_tapered(
            &settings,
            &tapers,
            from_raw_parts(input.uvw, n * 3),
            from_raw_parts(input.wavelength, c),
            from_raw_parts(input.weights, n * c),
            &selected,
        ) else {
            return 1;
        };
        output
            .weights
            .copy_from_nonoverlapping(values.as_ptr(), values.len());
        output
            .grid
            .copy_from_nonoverlapping(grid.cells().as_ptr(), grid.cells().len());
    }
    0
}
