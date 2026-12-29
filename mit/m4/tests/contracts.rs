// SPDX-License-Identifier: MIT
use m4::{ffi_wgridder::*, *};
use std::ptr::{null, null_mut};

fn example() -> Options {
    Options {
        nx: 8,
        ny: 6,
        pixsize_x: 0.01,
        pixsize_y: 0.02,
        epsilon: 1e-6,
        ..Default::default()
    }
}
fn as_c() -> WgridderOptions {
    WgridderOptions {
        nx: 8,
        ny: 6,
        pixsize_x: 0.01,
        pixsize_y: 0.02,
        epsilon: 1e-6,
        sigma_min: 1.1,
        sigma_max: 2.6,
        do_wgridding: -7,
        allow_nshift: 2,
        kernel_index: -2,
        nu: 3,
        nv: 3,
        ..Default::default()
    }
}

#[test]
fn negative_c_flips_are_true() {
    for (u, v, w) in [(-1, 0, 0), (0, -2, 0), (0, 0, i32::MIN)] {
        let opts = Options::from(WgridderOptions {
            flip_u: u,
            flip_v: v,
            flip_w: w,
            ..as_c()
        });
        assert_eq!(
            (opts.flip_u, opts.flip_v, opts.flip_w),
            (u != 0, v != 0, w != 0)
        );
    }
}

#[test]
fn options_and_strict_caller() {
    let mut o = example();
    assert_eq!(o, Options::from(as_c()));
    assert!(
        !o.divide_by_n && !o.flip_w && !o.flip_u && !o.flip_v && o.allow_nshift && o.do_wgridding
    );
    assert_eq!(o.kernel, None);
    for (nu, nv) in [(6, 6), (8, 4), (9, 8)] {
        o.kernel = Some(KernelChoice { index: 0, nu, nv });
        assert!(o.check_grid().is_err());
        let mut out = [1.0; 48];
        let p = vis2dirty(&o, &[], &[1.], &[], None, None, &mut out).unwrap();
        assert_eq!(p.nvis, 0);
        assert!(out.iter().all(|x| f64::to_bits(*x) == 0));
    }
    o.kernel = Some(KernelChoice {
        index: 0,
        nu: 8,
        nv: 6,
    });
    o.check_grid().unwrap();
    o.nx *= 2;
    o.ny *= 2;
    assert!(o.check_grid().is_err());
}

fn native<T: Real>() {
    let x = T::of(-2.);
    assert_eq!(x.to(), -2.);
    assert_eq!(x.to_f64(), Some(-2.));
    let z = [Z::new(x, x); 2];
    let w = [x, T::of(0.)];
    let mut d = [x; 48];
    let g = example();
    let p = vis2dirty(
        &g,
        &[0., 0., 2.],
        &[C_LIGHT, C_LIGHT],
        &z,
        Some(&w),
        Some(&[2, 1]),
        &mut d,
    )
    .unwrap();
    assert!((d[27].to() - 4.).abs() < 1e-6);
    assert_eq!(p.nvis, 1);
    let info = p.to_array();
    assert_eq!(info.len(), N_INFO);
    assert_eq!(&info[5..8], &[1., 2., 2.]);
    let mut v = z;
    dirty2vis(
        &g,
        &[0., 0., 2.],
        &[C_LIGHT, C_LIGHT],
        &d,
        Some(&w),
        None,
        &mut v,
    )
    .unwrap();
    assert_eq!(v[1].re.to().to_bits(), 0);
    assert_eq!(v[1].im.to().to_bits(), 0);
    assert!(vis2dirty(&g, &[0.; 3], &[1.], &z, None, None, &mut d).is_err());
    assert!(vis2dirty_multi::<T>(
        &g,
        &[0.; 3],
        &[1.],
        VisData::Unit,
        Weights::None,
        None,
        None,
        None
    )
    .is_err());
}
#[test]
fn typed_interfaces() {
    native::<f32>();
    native::<f64>()
}

#[test]
fn product_rounds_once() {
    let (a, b) = ([0.83_f32], [0.71_f32]);
    assert_ne!(
        ((a[0] * b[0]) as f64).to_bits(),
        (a[0] as f64 * b[0] as f64).to_bits()
    );
    let z = [Z::new(1., 0.)];
    let (mut paired, mut unit, mut direct) = ([0_f64; 48], [0_f64; 48], [0_f64; 48]);
    vis2dirty_multi(
        &example(),
        &[1.; 3],
        &[C_LIGHT],
        VisData::C64(&z),
        Weights::F32Product(&a, &b),
        None,
        Some(&mut paired),
        Some(&mut unit),
    )
    .unwrap();
    vis2dirty_multi(
        &example(),
        &[1.; 3],
        &[C_LIGHT],
        VisData::Unit,
        Weights::F32(&[a[0] * b[0]]),
        None,
        None,
        Some(&mut direct),
    )
    .unwrap();
    assert_eq!(paired.map(f64::to_bits), direct.map(f64::to_bits));
    assert_eq!(unit.map(f64::to_bits), direct.map(f64::to_bits));
}

#[test]
fn c_rejects_invalid_buffers() {
    let o = as_c();
    let mut info = [0.; 14];
    let mut d = [7.; 48];
    let mut out = [0.; 7];
    let mut scratch = [0u64; 128];
    let bad = scratch
        .as_mut_ptr()
        .cast::<u8>()
        .wrapping_add(1)
        .cast::<f64>();
    unsafe {
        assert_eq!(snelkat_core_wgridder_kernel_row(0, null_mut()), 1);
        assert_eq!(snelkat_core_wgridder_kernel_row(0, out.as_mut_ptr()), 0);
        assert_eq!(
            snelkat_core_wgridder_kernel_row(kernel_count(), out.as_mut_ptr()),
            1
        );
        let d = d.as_mut_ptr();
        let mut call = |n, vis, kind, wk, x, y| {
            snelkat_core_wgridder_vis2dirty_ex_f64(
                &o,
                n,
                1,
                [0.; 3].as_ptr(),
                [1.].as_ptr(),
                vis,
                kind,
                [1_f64].as_ptr().cast(),
                wk,
                null(),
                x,
                y,
                info.as_mut_ptr(),
            )
        };
        assert_eq!(call(1, null(), 0, 0, d, d), 1);
        assert_eq!(call(1, null(), 0, 0, d, d.add(3)), 1);
        assert_eq!(call(1, null(), 0, 0, bad, null_mut()), 1);
        assert_eq!(call(1, null(), 0, 0, null_mut(), null_mut()), 1);
        assert_eq!(call(1, null(), 0, 0, d, null_mut()), 0);
        assert_eq!(call(1, null(), 0, 0, null_mut(), d), 0);
        for (kind, wk) in [(1, 0), (2, 0), (0, 3), (0, -1), (3, 0), (0, 9)] {
            assert_eq!(call(1, null(), kind, wk, d, null_mut()), 1);
        }
        assert_eq!(call(usize::MAX, null(), 0, 0, d, null_mut()), 1);
        assert_eq!(call(1, d.cast(), 2, 0, d, null_mut()), 1);
    }
}

macro_rules! native_c {
    ($t:ty,$dirty:ident,$vis:ident) => {
        unsafe {
            let (mut out, mut v, mut info) = ([0 as $t; 48], [0 as $t; 2], [0_f64; 14]);
            let a = as_c();
            let u = [0., 0., 0.];
            let f = [1.];
            let z = [1.25 as $t, 0.5 as $t];
            assert_eq!(
                $dirty(
                    &a,
                    1,
                    1,
                    u.as_ptr(),
                    f.as_ptr(),
                    z.as_ptr(),
                    null(),
                    null(),
                    out.as_mut_ptr(),
                    info.as_mut_ptr()
                ),
                0
            );
            assert!(out.iter().all(|&x| (x - 1.25).abs() < 1e-6));
            assert_eq!(
                $vis(
                    &a,
                    1,
                    1,
                    u.as_ptr(),
                    f.as_ptr(),
                    out.as_ptr(),
                    null(),
                    null(),
                    v.as_mut_ptr(),
                    info.as_mut_ptr()
                ),
                0
            );
            assert!((v[0] - 60.).abs() < 1e-5 && v[1].abs() < 1e-5);
            assert_eq!(info[5], 1.);
        }
    };
}
#[test]
fn native_abi() {
    native_c!(
        f32,
        snelkat_core_wgridder_vis2dirty_f32,
        snelkat_core_wgridder_dirty2vis_f32
    );
    native_c!(
        f64,
        snelkat_core_wgridder_vis2dirty_f64,
        snelkat_core_wgridder_dirty2vis_f64
    );
}
