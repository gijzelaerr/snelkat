// SPDX-License-Identifier: MIT
use m4::*;

fn options() -> Options {
    Options {
        nx: 38,
        ny: 22,
        pixsize_x: 0.001,
        pixsize_y: 0.002,
        center_x: -0.01,
        center_y: 0.012,
        flip_v: true,
        flip_w: true,
        divide_by_n: true,
        epsilon: 1e-6,
        ..Default::default()
    }
}

#[test]
fn long_screen_keeps_the_reference_w_scale() {
    let o = Options {
        epsilon: 1e-12,
        sigma_min: 2.,
        sigma_max: 2.,
        ..options()
    };
    for sign in [-1., 1.] {
        let solve = |w| plan::<f64>(&o, &[0., 0., sign * w], &[C_LIGHT], None, None, None).unwrap();
        let short = solve(1.);
        let long = solve(1e8);
        let radius = (short.nm1max - short.nshift)
            .abs()
            .max((short.nm1min - short.nshift).abs());
        assert_eq!(short.dw, 0.25 / radius);
        assert_eq!(long.dw, 0.2 / radius);
        assert_eq!(short.supp, long.supp);
        assert_eq!(short.nu, long.nu);
    }
}

#[test]
fn budget_is_local_to_the_pass() {
    let o = options();
    let u = [4., -2., 0.];
    let f = [C_LIGHT];
    let z = [Z::new(1_f64, 0.)];
    let mut d = vec![9.; o.nx * o.ny];
    with_engine(Engine::Tiles, || {
        let expected = plan(&o, &u, &f, Some(&z), None, None).unwrap();
        with_budget(1, || {
            assert!(vis2dirty(&o, &u, &f, &z, None, None, &mut d)
                .unwrap_err()
                .contains("budget"));
            assert!(d.iter().all(|x| x.to_bits() == 9_f64.to_bits()));
        });
        assert_eq!(
            expected,
            vis2dirty(&o, &u, &f, &z, None, None, &mut d).unwrap()
        );
    });
}

#[test]
fn estimate_counts_wings_gaps_and_exclusions() {
    let o = options();
    let u = [0., 0., 1e7, 0., 0., -1e7, 0., 0., -1e7, 1., 1., 0.];
    let f = [C_LIGHT];
    let w = [1., 1., -1., 0.];
    let (p, e) = plan_with_budget::<f64>(&o, &u, &f, None, Some(&w), None, usize::MAX).unwrap();
    assert_eq!(p.nvis, 3);
    assert_eq!(e.occupied, 2 * p.supp);
    assert!(p.nplanes > e.occupied);
    assert_eq!(e.updates, 3 * p.supp.pow(3));
    assert!(e.bytes > 16 * p.nu * p.nv);
    assert_eq!(
        gridding_footprint::<f64>(&o, &u, &f, &w, 1).unwrap(),
        (p, e.bytes)
    );
    assert!(plan_with_budget::<f64>(&o, &u, &f, None, Some(&w), None, 1)
        .unwrap_err()
        .contains("memory"));
    let flat = Options {
        do_wgridding: false,
        ..o
    };
    let (p, e) = plan_with_budget::<f64>(&flat, &u, &f, None, Some(&w), None, usize::MAX).unwrap();
    assert_eq!((p.dw, e.occupied, e.updates), (0., 1, 3 * p.supp * p.supp));
    let z = [
        Z::new(0., 0.),
        Z::new(1., 0.),
        Z::new(1., 0.),
        Z::new(1., 0.),
    ];
    let p = plan(&o, &u, &f, Some(&z), Some(&w), Some(&[1, 0, 2, 1])).unwrap();
    assert_eq!((p.nvis, p.nplanes), (1, p.supp));
}

#[test]
fn automatic_and_explicit_choices() {
    let mut o = options();
    o.nx = 32;
    o.ny = 24;
    let u = [0., 0., -12.];
    let f = [C_LIGHT];
    let get = |o: &Options| plan::<f64>(o, &u, &f, None, None, None);
    for index in 2..kernel_count() {
        let k = kernel_row(index).unwrap();
        o.epsilon = k.epsilon;
        o.sigma_min = k.ofactor;
        o.sigma_max = k.ofactor;
        let p = get(&o).unwrap();
        assert_eq!(p.kernel_index, index);
        assert_eq!(p.ofactor, k.ofactor);
        let zmax = (p.nm1min - p.nshift).abs().max((p.nm1max - p.nshift).abs());
        assert!((p.dw * zmax - 0.5 / k.ofactor).abs() < 1e-15);
        let d = correction(&o, &p).unwrap();
        assert!(d.min_product > 0.01 && d.max_relative_change <= 1e-11);
        let forced = Options {
            kernel: Some(KernelChoice {
                index,
                nu: p.nu,
                nv: p.nv,
            }),
            ..o
        };
        assert_eq!(p, get(&forced).unwrap());
    }
    o.sigma_min = 1.1;
    o.sigma_max = 1.4;
    assert!(get(&o).is_err());
    o.sigma_max = 2.6;
    o.epsilon = 1e-14;
    assert!(get(&o).is_err());
    assert_eq!(
        plan::<f32>(&o, &u, &f, None, None, Some(&[0])).unwrap(),
        Plan::default()
    );
}

#[test]
fn active_density_changes_cost_minimum() {
    let o = Options {
        epsilon: 1e-4,
        ..options()
    };
    let few = plan::<f32>(&o, &[0.; 3], &[C_LIGHT], None, None, None).unwrap();
    let many = plan::<f32>(&o, &vec![0.; 3 * 4096], &[C_LIGHT], None, None, None).unwrap();
    assert!(few.supp > many.supp);
    assert!(few.nu < many.nu);
    let smaller = plan_with_budget::<f32>(
        &o,
        &vec![0.; 3 * 4096],
        &[C_LIGHT],
        None,
        None,
        None,
        usize::MAX,
    )
    .unwrap()
    .1
    .bytes;
    let (bounded, e) = plan_with_budget::<f32>(
        &o,
        &vec![0.; 3 * 4096],
        &[C_LIGHT],
        None,
        None,
        None,
        smaller - 1,
    )
    .unwrap();
    assert!(e.bytes < smaller && bounded.nu < many.nu);
}

macro_rules! check_products {
    ($t:ty,$eps:expr) => {{
        let mut o = options();
        o.epsilon = $eps;
        for (curved, forced) in [(true, false), (false, false), (true, true)] {
            o.do_wgridding = curved;
            o.kernel = forced.then_some(KernelChoice {
                index: 0,
                nu: 40,
                nv: 24,
            });
            // Repeated seam, interior tile edge, partial last tile and signed w.
            let u: Vec<_> = (0..47)
                .flat_map(|i| {
                    [
                        if i % 3 == 0 {
                            0.
                        } else {
                            (i - 23) as f64 * 29.25
                        },
                        (i % 8) as f64 * -67.1,
                        (i - 23) as f64 * 11.,
                    ]
                })
                .collect();
            let z: Vec<_> = (0..94)
                .map(|i| Z::new((i % 5) as $t - 2.5, (i % 7) as $t))
                .collect();
            let w: Vec<_> = (0..94).map(|i| (i % 7) as $t - 2.).collect();
            let mask: Vec<_> = (0..94).map(|i| (i % 4) as u8).collect();
            let f = [0.8 * C_LIGHT, C_LIGHT];
            let sky: Vec<_> = (0..o.nx * o.ny).map(|i| (i % 11) as $t - 3.).collect();
            let run = |engine| {
                with_engine(engine, || {
                    let mut d = vec![0 as $t; sky.len()];
                    let (mut psf, mut pair_d, mut pair_p) = (d.clone(), d.clone(), d.clone());
                    let mut v = vec![Z::default(); z.len()];
                    let p = vis2dirty(&o, &u, &f, &z, Some(&w), Some(&mask), &mut d).unwrap();
                    let unit = vec![Z::new(1 as $t, 0 as $t); z.len()];
                    vis2dirty(&o, &u, &f, &unit, Some(&w), Some(&mask), &mut psf).unwrap();
                    let pair = vis2dirty_multi(
                        &o,
                        &u,
                        &f,
                        <$t>::vis_data(&z),
                        <$t>::weights(&w),
                        Some(&mask),
                        Some(&mut pair_d),
                        Some(&mut pair_p),
                    )
                    .unwrap();
                    let pred = dirty2vis(&o, &u, &f, &sky, Some(&w), Some(&mask), &mut v).unwrap();
                    assert_eq!(p, pair);
                    assert_eq!(p, pred);
                    let mut bits = Vec::new();
                    for values in [&d, &psf, &pair_d, &pair_p] {
                        bits.extend(values.iter().map(|a| a.to_bits()));
                    }
                    bits.extend(v.iter().flat_map(|z| [z.re.to_bits(), z.im.to_bits()]));
                    (p.to_array().map(f64::to_bits), bits)
                })
            };
            let serial = run(Engine::PlaneOrder);
            for n in [1, 2, 4, 16] {
                let pool = rayon::ThreadPoolBuilder::new()
                    .num_threads(n)
                    .build()
                    .unwrap();
                pool.install(|| {
                    assert_eq!(rayon::current_num_threads(), n);
                    for mode in [Engine::Tiles, Engine::Simd] {
                        let threaded = run(mode);
                        assert_eq!(threaded.0, serial.0);
                        assert!(threaded.1 == serial.1, "{mode:?} {n} {curved} {forced}");
                    }
                });
            }
        }
    }};
}

#[test]
fn every_product_and_worker_count() {
    check_products!(f32, 1e-4);
    check_products!(f64, 1e-6);
}
