// SPDX-License-Identifier: MIT
use m4::*;

fn field() -> Options {
    Options {
        nx: 36,
        ny: 20,
        pixsize_x: 0.002,
        pixsize_y: 0.003,
        center_x: -0.013,
        center_y: 0.019,
        flip_u: true,
        flip_v: true,
        flip_w: true,
        divide_by_n: true,
        epsilon: 1e-6,
        sigma_min: 2.5,
        sigma_max: 2.5,
        ..Options::default()
    }
}

#[test]
fn large_plans_without_planes() {
    let o = Options {
        nx: 9832,
        ny: 9832,
        pixsize_x: 2e-5,
        pixsize_y: 2e-5,
        epsilon: 1e-4,
        ..Default::default()
    };
    let budget = 8usize << 30;
    let (p, e) =
        plan_with_budget::<f32>(&o, &[0.; 3], &[C_LIGHT], None, None, None, budget).unwrap();
    assert!(e.bytes <= budget && p.nu >= 9832 && e.bytes >= 8 * p.nu * p.nv);
    println!("9832 {p:?} {e:?}");
    let (p, e) =
        plan_with_budget::<f64>(&o, &[0.; 3], &[C_LIGHT], None, None, None, budget).unwrap();
    assert!(e.bytes <= budget && p.nu >= 9832 && e.bytes >= 16 * p.nu * p.nv);
    println!("9832 f64 {p:?} {e:?}");
    let o = Options {
        nx: 128,
        ny: 128,
        ..o
    };
    let (p, e) =
        plan_with_budget::<f32>(&o, &[0.; 30000], &[C_LIGHT; 1000], None, None, None, budget)
            .unwrap();
    println!("10M {p:?} {e:?}");
    assert_eq!(p.nvis, 10_000_000);
    assert!(e.bytes <= budget);
}

#[test]
fn split_calls_keep_the_global_plan() {
    let o = field();
    let u: Vec<_> = (0..53)
        .flat_map(|i| [i as f64, -3., (i - 20) as f64 * 10.])
        .collect();
    let z = vec![Z::new(1., 2.); 53];
    let (p, e) = plan_with_budget::<f64>(&o, &u, &[C_LIGHT], None, None, None, usize::MAX).unwrap();
    let o = Options {
        kernel: Some(KernelChoice {
            index: p.kernel_index,
            nu: p.nu,
            nv: p.nv,
        }),
        ..o
    };
    let bytes = e.bytes - 2000;
    let (split, b) = plan_with_budget::<f64>(&o, &u, &[C_LIGHT], None, None, None, bytes).unwrap();
    assert_eq!(split, p);
    assert!(b.batch < p.nvis && b.bytes <= bytes);
    let run = |limit| {
        with_budget(limit, || {
            with_engine(Engine::Simd, || {
                let mut d = vec![0f64; 720];
                let mut v = vec![Z::default(); 53];
                assert_eq!(
                    vis2dirty(&o, &u, &[C_LIGHT], &z, None, None, &mut d).unwrap(),
                    p
                );
                assert_eq!(
                    dirty2vis(&o, &u, &[C_LIGHT], &[1.; 720], None, None, &mut v).unwrap(),
                    p
                );
                (d, v)
            })
        })
    };
    let (a, v) = run(e.bytes);
    let (b, w) = run(bytes);
    assert!(a.iter().zip(b).all(|(x, y)| (x - y).abs() < 1e-10));
    assert!(v.iter().zip(w).all(|(x, y)| (x - y).norm() < 1e-10));
}

#[test]
fn plan_guards() {
    let mut o = field();
    // Width six at 2.5 must never qualify below its measured floor.
    assert_eq!(kernel_row(2).unwrap().epsilon.to_bits(), 8e-5f64.to_bits());
    o.epsilon = 8e-5f64.next_down();
    let get = |o: &Options, w: f64| plan::<f64>(o, &[0., 0., w], &[C_LIGHT], None, None, None);
    assert_ne!(get(&o, 0.).unwrap().supp, 6);
    o.ny = 22;
    assert!(get(&o, 0.).is_err()); // 55 rounds to 56
    o.ny = 20;
    for sign in [-1., 1.] {
        assert_eq!(get(&o, sign * 1e19).unwrap_err(), "too many w planes");
    }
    // On a tiny image the padded local tiles dominate even the full
    // transform scratch allowance. A missing tile term cannot hide in it.
    o.nx = 4;
    o.ny = 4;
    let (p, e) =
        plan_with_budget::<f64>(&o, &[0.; 3], &[C_LIGHT], None, None, None, usize::MAX).unwrap();
    assert!(e.bytes >= 16 * (p.nu * p.nv + 16 * 48 * 48));
    extern "C" {
        fn m4_experiment(mode: u32, workers: usize) -> usize;
    }
    // SAFETY: standalone switch takes two integers and no pointers.
    assert_eq!(unsafe { m4_experiment(3, 0) }, 0);
}

#[test]
fn flipped_partial_tiles_match_two_independent_references() {
    for single in [false, true] {
        check_references(single);
    }
}
fn check_references(single: bool) {
    let o = Options {
        epsilon: if single { 1e-4 } else { 1e-6 },
        ..field()
    };
    let round = |x: f64| if single { x as f32 as f64 } else { x };
    // Support starts in the partial last tile, at a seam and across 32.
    let u: Vec<_> = [
        (0., 0.),
        (0.3, -0.7),
        (34.5, 33.2),
        (-2.1, -1.2),
        (32.2, 31.8),
        (89.7, 49.9),
        (1.5, 1.4),
        (0., 0.),
    ]
    .into_iter()
    .enumerate()
    .flat_map(|(i, (a, b))| {
        [
            -a / (90. * o.pixsize_x),
            -b / (50. * o.pixsize_y),
            (i as f64 - 4.) * 222.,
        ]
    })
    .collect();
    let z: Vec<_> = (0..8)
        .map(|i| Z::new(round((i as f64 + 0.1).cos()), round(i as f64 - 2.1)))
        .collect();
    let sky: Vec<_> = (0..720)
        .map(|i| round(((i * 17 % 53) as f64 - 25.) / 17.))
        .collect();
    let mut d = vec![0.; 720];
    let mut v = vec![Z::<f64>::default(); 8];
    for (i, x) in sky.iter().enumerate() {
        let l = o.center_x - (i / 20) as f64 * o.pixsize_x + 18. * o.pixsize_x;
        let m = o.center_y - (i % 20) as f64 * o.pixsize_y + 10. * o.pixsize_y;
        let r = l * l + m * m;
        let n = (1. - r).sqrt();
        for (j, q) in u.as_chunks::<3>().0.iter().enumerate() {
            let turns = q[0] * l + q[1] * m + q[2] * r / (1. + n);
            let a = Z::from_polar(1. / n, std::f64::consts::TAU * turns);
            d[i] += (z[j] * a).re;
            v[j] += a.conj() * x;
        }
    }
    let run = |o: &Options, mode| {
        with_engine(mode, || {
            if single {
                let mut d = [0f32; 720];
                let mut v = [Z::default(); 8];
                let z: Vec<_> = z.iter().map(|a| Z::new(a.re as f32, a.im as f32)).collect();
                let x: Vec<_> = sky.iter().map(|&a| a as f32).collect();
                let p = vis2dirty(o, &u, &[C_LIGHT], &z, None, None, &mut d).unwrap();
                assert_eq!(
                    p,
                    dirty2vis(o, &u, &[C_LIGHT], &x, None, None, &mut v).unwrap()
                );
                assert_eq!((p.nu, p.nv), (90, 50));
                assert!(p.nplanes > p.supp);
                return (
                    p,
                    d.into_iter().map(f64::from).collect::<Vec<_>>(),
                    v.into_iter()
                        .map(|a| Z::new(a.re as f64, a.im as f64))
                        .collect::<Vec<_>>(),
                );
            }
            let mut image = vec![0f64; 720];
            let mut pred = vec![Z::default(); 8];
            let p = vis2dirty(o, &u, &[C_LIGHT], &z, None, None, &mut image).unwrap();
            assert_eq!(
                dirty2vis(o, &u, &[C_LIGHT], &sky, None, None, &mut pred).unwrap(),
                p
            );
            assert_eq!((p.nu, p.nv), (90, 50));
            assert!(p.nplanes > p.supp);
            (p, image, pred)
        })
    };
    let (p, reference, vis) = run(&o, Engine::PlannedControl);
    let forced = Options {
        kernel: Some(KernelChoice {
            index: p.kernel_index,
            nu: p.nu,
            nv: p.nv,
        }),
        ..o
    };
    let (_, literal, literal_v) = run(&forced, Engine::Control);
    assert!(literal
        .iter()
        .zip(&reference)
        .all(|(a, b)| a.to_bits() == b.to_bits()));
    assert!(literal_v
        .iter()
        .zip(&vis)
        .all(|(a, b)| a.re.to_bits() == b.re.to_bits() && a.im.to_bits() == b.im.to_bits()));
    let check = |a: &[f64], b: &[f64]| {
        let norm = |v: &[f64]| v.iter().map(|x| x * x).sum::<f64>().sqrt();
        let diff: Vec<_> = a.iter().zip(b).map(|(x, y)| x - y).collect();
        assert!(norm(&diff) <= o.epsilon * norm(b));
        assert!(diff
            .iter()
            .all(|x| x.abs() <= 3. * o.epsilon * b.iter().map(|y| y.abs()).fold(0., f64::max)));
    };
    let flat = |a: &[Z<f64>]| a.iter().flat_map(|z| [z.re, z.im]).collect::<Vec<_>>();
    for mode in [Engine::PlaneOrder, Engine::Tiles, Engine::Simd] {
        let (_, a, b) = run(&o, mode);
        check(&a, &d);
        check(&a, &reference);
        check(&flat(&b), &flat(&v));
        check(&flat(&b), &flat(&vis));
    }
}

#[test]
fn odd_support_at_half_integer_edges() {
    for (width, epsilon) in [(5, 8e-4), (7, 8e-6), (9, 8e-8)] {
        let o = Options { epsilon, ..field() };
        let u: Vec<_> = [-1.5, -0.5, 0., 0.5, 1.5]
            .into_iter()
            .flat_map(|x| [x / (90. * o.pixsize_x), x / (50. * o.pixsize_y), x * 59.])
            .collect();
        let run = |mode| {
            with_engine(mode, || {
                let mut d = [0f64; 720];
                let p = vis2dirty(
                    &o,
                    &u,
                    &[C_LIGHT],
                    &[Z::new(1., -0.25); 5],
                    None,
                    None,
                    &mut d,
                )
                .unwrap();
                assert_eq!(p.supp, width);
                d
            })
        };
        let expected = run(Engine::PlannedControl);
        let simd = run(Engine::Simd);
        let scalar = run(Engine::PlaneOrder);
        assert_eq!(simd.map(f64::to_bits), scalar.map(f64::to_bits));
        for (a, b) in expected.into_iter().zip(simd) {
            assert!((a - b).abs() < epsilon);
        }
    }
}
