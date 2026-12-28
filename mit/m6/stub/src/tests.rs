// SPDX-License-Identifier: MIT
use super::ffi_weights::*;
use std::ptr::{null, null_mut};

#[test]
fn dimensions_and_null_shape() {
    let mut shape = [99; 2];
    // SAFETY: null is a documented error and shape holds two usize values.
    unsafe {
        assert_eq!(snelkat_core_weight_grid_shape(64, 32, 2., null_mut()), 1);
        assert_eq!(
            snelkat_core_weight_grid_shape(64, 32, 0., shape.as_mut_ptr()),
            1
        );
        assert_eq!(shape, [99; 2]);
        assert_eq!(
            snelkat_core_weight_grid_shape(64, 32, 2., shape.as_mut_ptr()),
            0
        );
    }
    assert_eq!(shape, [32, 16]);
    assert_eq!(snelkat_core_padded_size(512, 1.2), 616);
}

#[test]
fn stokes_requires_both_outputs() {
    let data = [2., 3., 0., 0., 0., 0., 4., -2.];
    let q = [0.5; 4];
    let flags = [0; 4];
    let inputs = StokesIInputs {
        ncell: 1,
        data: data.as_ptr(),
        weights: q.as_ptr(),
        flags: flags.as_ptr(),
    };
    let mut vis = [31.; 2];
    let mut weight = 7.;
    let mut outputs = StokesIOutputs {
        vis: vis.as_mut_ptr(),
        weight: null_mut(),
    };
    // SAFETY: all non-null pointers refer to independent buffers of the required length.
    unsafe {
        assert_eq!(snelkat_core_stokes_i(&inputs, &mut outputs), 1);
        assert_eq!(vis, [31.; 2]);
        outputs.vis = null_mut();
        outputs.weight = &mut weight;
        assert_eq!(snelkat_core_stokes_i(&inputs, &mut outputs), 1);
        assert_eq!(weight, 7.);
        outputs.vis = vis.as_mut_ptr();
        assert_eq!(snelkat_core_stokes_i(&inputs, &mut outputs), 0);
    }
    assert_eq!(vis, [3., 0.5]);
    assert_eq!(weight, 2.);
}

#[test]
fn nullable_grid_and_sums() {
    let uvw = [0.; 6];
    let wave = [1.];
    let q = [2., 3.];
    let selected = [2, 1];
    let mut input = ImagingWeightInputs {
        nrow: 2,
        nchan: 1,
        uvw: uvw.as_ptr(),
        wavelength: wave.as_ptr(),
        weights: q.as_ptr(),
        row_selected: selected.as_ptr(),
        class: 1,
        robust: 0.,
        width: 8,
        height: 8,
        pixel_scale_x: 0.125,
        pixel_scale_y: 0.125,
        super_weight: 1.,
        rank_filter_level: 0.,
        rank_filter_size: 0,
    };
    let mut out = [17.; 2];
    let mut sums = [13.; 4];
    let mut grid = [9.; 32];
    let mut output = ImagingWeightOutputs {
        weights: null_mut(),
        grid: null_mut(),
        sums: null_mut(),
    };
    // SAFETY: non-null pointers cover two samples, 32 half-grid cells and four sums.
    unsafe {
        assert_eq!(snelkat_core_imaging_weights(&input, &mut output), 1);
        output.weights = out.as_mut_ptr();
        assert_eq!(snelkat_core_imaging_weights(null(), &mut output), 1);
        input.class = 77;
        assert_eq!(snelkat_core_imaging_weights(&input, &mut output), 1);
        assert_eq!(out, [17.; 2]);
        input.class = 1;
        assert_eq!(snelkat_core_imaging_weights(&input, &mut output), 0);
        assert_eq!(out.map(f32::to_bits), [0.2_f32.to_bits(); 2]);
        output.grid = grid.as_mut_ptr();
        assert_eq!(snelkat_core_imaging_weights(&input, &mut output), 0);
        assert_eq!(grid[4].to_bits(), 0.2_f64.to_bits());
        output.grid = null_mut();
        output.sums = sums.as_mut_ptr();
        assert_eq!(snelkat_core_imaging_weights(&input, &mut output), 0);
    }
    assert_eq!(sums, [5., 1.0000000298023224, 0.6000000238418579, 2.]);
}
