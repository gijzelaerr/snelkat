// SPDX-License-Identifier: MIT
use WeightClass::{Briggs, Natural, Uniform};
use m6::weights::*;

fn settings(class: WeightClass) -> WeightSettings {
    WeightSettings {
        class,
        width: 32,
        height: 16,
        scale_x: 1.0 / 32.0,
        scale_y: 1.0 / 16.0,
        super_weight: 1.0,
        rank_filter_level: 0.0,
        rank_filter_size: 0,
    }
}

fn new_grid(class: WeightClass) -> WeightGrid {
    WeightGrid::new(class, 32, 16, 1.0 / 32.0, 1.0 / 16.0, 1.0).unwrap()
}

fn words(grid: &WeightGrid) -> Vec<u64> {
    grid.cells().iter().map(|x| x.to_bits()).collect()
}

#[test]
fn shape_and_padding() {
    assert_eq!(padded_size(512, 1.2), 616);
    assert_eq!(padded_size(512, 0.9), 464);
    assert_eq!(padded_size(4, 1.01), 8);
    assert_eq!(WeightGrid::shape(1, 616, 3.0), (0, 206));
    assert_eq!(WeightGrid::shape(616, 11, 0.75), (822, 16));
    assert_eq!(WeightGrid::shape(5, 7, 2.0), (4, 4));
    assert!(WeightGrid::new(Natural, 1, 1, 1.0, 1.0, 3.0).is_err());
    assert!(WeightGrid::new(Natural, 8, 8, 0.0, 1.0, 1.0).is_err());
    assert!(WeightGrid::new(Natural, 8, 8, 1.0, 1.0, f64::NAN).is_err());
}

#[test]
fn batch_equivalence_and_reader_independence() {
    let mut cfg = settings(Briggs(0.125));
    let options = GridOptions {
        super_weight: 1.0,
        rank_filter_level: 1.01,
        rank_filter_size: 5,
    };
    cfg.rank_filter_level = options.rank_filter_level;
    cfg.rank_filter_size = options.rank_filter_size;
    let t = UvTapers {
        gaussian_beam: 0.03,
        max_uv_l: 6.0,
        tukey: 2.0,
        ..Default::default()
    };
    let uvw = [
        3., 1., -99., -3., -1., 999., 4., 2., 0., 10., 0., 1., 0., 1., 0.,
    ];
    let wave = [1., 2.];
    let q = [0., 1., 3., 2., 0.5, 1., 0.25, 4., 5., 1.];
    let selected = [true, true, true, true, false];
    let (once, reference) = imaging_weights_tapered(&cfg, &t, &uvw, &wave, &q, &selected).unwrap();

    let mut grid = new_grid(cfg.class);
    assert_eq!(
        (grid.width(), grid.height(), grid.cells().len()),
        (32, 16, 256)
    );
    grid.grid_rows(&uvw[..6], &wave, &q[..4], &selected[..2])
        .unwrap();
    grid.grid_rows(&uvw[6..], &wave, &q[4..], &selected[2..])
        .unwrap();
    assert_eq!(grid.total().to_bits(), 11.75_f64.to_bits());
    grid.finish().unwrap();
    grid.rank_filter(options.rank_filter_level, options.rank_filter_size);
    grid.apply_tapers(&t);
    assert_eq!(words(&grid), words(&reference));
    let mut factors = [f32::NAN; 10];
    grid.lookup_rows(&uvw[..3], &wave, &selected[..1], &mut factors[..2])
        .unwrap();
    grid.lookup_rows(&uvw[3..], &wave, &selected[1..], &mut factors[2..])
        .unwrap();
    assert_eq!(
        factors.map(f32::to_bits).as_slice(),
        once.iter().map(|x| x.to_bits()).collect::<Vec<_>>()
    );
    assert!(factors[0] > 0.0);
    assert_eq!(factors[0].to_bits(), factors[2].to_bits());
    assert_eq!(factors[8..], [0., 0.]);
    let mut reader = q;
    reader[..2].fill(0.);
    assert_ne!(
        weight_sums(&reader, &factors).unwrap().count,
        weight_sums(&q, &factors).unwrap().count
    );
    assert_eq!(grid.total().to_bits(), 11.75_f64.to_bits());
}

#[test]
fn shape_errors_are_atomic_and_empty_axes_are_valid() {
    let mut g = new_grid(Uniform);
    assert!(g.grid_rows(&[0.; 5], &[1.], &[2., 3.], &[true; 2]).is_err());
    assert!(g.grid_rows(&[0.; 6], &[1.], &[2.], &[true; 2]).is_err());
    assert_eq!(g.total(), 0.);
    let mut out = [17.; 2];
    assert!(g.lookup_rows(&[0.; 3], &[1.], &[true], &mut out).is_err());
    assert_eq!(out, [17.; 2]);
    assert!(weight_sums(&[1.], &[]).is_err());
    assert!(stokes_i_from_linear(&[0.; 7], &[0.; 4], &[0; 4], 1).is_err());
    assert!(stokes_i_from_linear(&[0.; 8], &[0.; 3], &[0; 4], 1).is_err());
    assert!(stokes_i_from_linear(&[0.; 8], &[0.; 4], &[0; 3], 1).is_err());
    assert!(stokes_i_from_linear(&[], &[], &[], usize::MAX).is_err());
    for class in [Briggs(0.5), Uniform, Natural] {
        let (out, grid) = imaging_weights(&settings(class), &[0.; 3], &[], &[], &[true]).unwrap();
        assert!(out.is_empty());
        assert!(grid.cells().iter().all(|v| v.to_bits() == 0));
        assert!(
            imaging_weights(&settings(class), &[], &[1.], &[], &[])
                .unwrap()
                .0
                .is_empty()
        );
    }
}

#[test]
fn stokes_complex_and_hand_order() {
    let z = [2., 3., f32::NAN, 0., 0., f32::INFINITY, 4., -2.];
    let (vis, q) = stokes_i_from_linear(&z, &[1., 2., 3., 0.5], &[0, 1, 1, 0], 1).unwrap();
    assert_eq!(vis, [3., 0.5]);
    assert_eq!(q, [2.]);
    let (vis, q) = stokes_i_from_linear(&z, &[1., 2., 3., -1.], &[2, 0, 0, 0], 1).unwrap();
    assert_eq!(vis, [3., 0.5]);
    assert_eq!(q, [-4.]);
    let (_, q) = stokes_i_from_linear(&z, &[-0., 0., 0., 0.], &[0; 4], 1).unwrap();
    assert_eq!(q[0].to_bits(), (-0.0_f32).to_bits());
    let (vis, q) = stokes_i_from_linear(&[f32::MAX; 8], &[2.; 4], &[0; 4], 1).unwrap();
    assert_eq!(vis, [0., 0.]);
    assert_eq!(q, [8.]);
}

#[test]
fn grid_bounds_fold_and_exceptional_coordinates() {
    let mut g = new_grid(Uniform);
    for (u, v, q) in [
        (-16., 0., 2.),
        (16., 0., 30.),
        (1., -8., 40.),
        (1.2, -0., 3.),
        (1.2, -0.1, 5.),
        (f64::INFINITY, 0., 9.),
        (0., f64::INFINITY, 10.),
    ] {
        g.grid_sample(u, v, q);
    }
    assert_eq!(g.total(), 10.);
    g.finish().unwrap();
    assert_eq!(g.sample(f64::NAN, 0.), 0.5);
    assert_eq!(g.sample(1.2, f64::NAN), 1. / 3.);
    assert_eq!(g.sample(-1.2, 0.1), 0.2);
    assert_eq!(g.sample(1.2, -0.), 1. / 3.);
    assert_eq!(g.sample(-16.0001, 0.), 0.);
    assert_eq!(g.sample(16., 0.), 0.);
}

#[test]
fn natural_uniform_and_briggs_limits() {
    let pair = |class| {
        let mut g = new_grid(class);
        for (u, q) in [(0., 1.), (0., 10.), (1., 100.)] {
            g.grid_sample(u, 0., q);
        }
        g.finish().unwrap();
        [g.sample(0., 0.), g.sample(1., 0.)]
    };
    assert_eq!(pair(Natural), [1., 1.]);
    assert_eq!(pair(Uniform), [1. / 11., 1. / 100.]);
    let mut prior = [0.; 2];
    for robust in [-5., -0.43, 0., 0.125, 0.5, 1., 5.] {
        let current = pair(Briggs(robust));
        assert!(current[0] > prior[0] && current[1] > prior[1]);
        assert!(current[0] > current[1] && current[0] < 1.);
        prior = current;
    }
}

#[test]
fn filter_snapshot_then_cut() {
    let mut g = new_grid(Uniform);
    for (x, q) in [1., 10., 20., 10.].into_iter().enumerate() {
        g.grid_sample(x as f64, 2., q);
    }
    g.finish().unwrap();
    let mut clipped = g.clone();
    clipped.rank_filter(1., 16);
    assert_eq!(
        clipped.sample(0., 2.).to_bits(),
        0.31250000000000006_f64.to_bits()
    );
    clipped.apply_tapers(&UvTapers {
        max_uv_l: 3.,
        ..Default::default()
    });
    assert_eq!(clipped.sample(3., 2.), 0.);
    assert_eq!(
        clipped.sample(0., 2.).to_bits(),
        0.31250000000000006_f64.to_bits()
    );
    for (limit, n) in [(0.999, 16), (1., 1), (3., 0)] {
        let mut inert = g.clone();
        inert.rank_filter(limit, n);
        assert_eq!(words(&inert), words(&g));
    }
    let mut empty = g.clone();
    empty.apply_tapers(&UvTapers::default());
    assert_eq!(words(&empty), words(&g));
}

#[test]
fn rg_rounds_once_after_the_gaussian() {
    let cfg = WeightSettings {
        width: 64,
        height: 64,
        scale_x: 1. / 2048.,
        scale_y: 1. / 2048.,
        rank_filter_level: 1.,
        rank_filter_size: 16,
        ..settings(Uniform)
    };
    let t = UvTapers {
        gaussian_beam: 1500. * std::f64::consts::PI / 648000.,
        ..Default::default()
    };
    let uvw = [1., 17., 0., 9., 17., 0., 17., 17., 0., 25., 17., 0.];
    let q = [1., 10., 20., 10.];
    let (factors, _) = imaging_weights_tapered(&cfg, &t, &uvw, &[0.25], &q, &[true; 4]).unwrap();
    // W01 rg. Narrowing before tapering changes words 1 and 2 by one ulp.
    assert_eq!(
        factors.iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
        [0x3e14009d, 0x3d1c3a53, 0x3c2f3cd8, 0x3c05ad41]
    );
    let header: f64 = factors
        .iter()
        .zip(q)
        .map(|(&f, w)| f64::from(f) * f64::from(w))
        .sum();
    assert_eq!(header.to_bits(), 0.8214521873742342_f64.to_bits());
    assert_eq!(
        weight_sums(&q, &factors).unwrap().total_weight.to_bits(),
        0.8214521929621696_f64.to_bits()
    );
}

#[test]
fn rectangular_taper_coordinates_use_both_scales() {
    // Super weighting gives a 32 x 16 grid with intervals 2 and 3.
    let mut g = WeightGrid::new(Natural, 64, 32, 1. / 64., 1. / 48., 2.).unwrap();
    for (u, v) in [(28., 18.), (-28., 18.), (28., 0.), (30., 0.), (0., 21.)] {
        g.grid_sample(u, v, 1.);
    }
    g.finish().unwrap();
    let mut hard = g.clone();
    hard.apply_tapers(&UvTapers {
        edge: 4.,
        ..Default::default()
    });
    assert_eq!(hard.sample(28., 18.), 1.);
    assert_eq!(hard.sample(30., 0.), 0.);
    assert_eq!(hard.sample(0., 21.), 0.);
    let t = UvTapers {
        edge_tukey: 8.,
        ..Default::default()
    };
    assert!(t.any());
    g.apply_tapers(&t);
    assert_eq!(
        (g.sample(28., 18.) as f32).to_bits(),
        0.4267767_f32.to_bits()
    );
    assert_eq!(g.sample(28., 18.).to_bits(), g.sample(-28., 18.).to_bits());
    assert_eq!((g.sample(28., 0.) as f32).to_bits(), 0.5_f32.to_bits());
}

#[test]
fn signed_sums_and_subnormal_product() {
    assert_eq!(
        weight_sums(&[1e-39], &[1e-10]).unwrap(),
        WeightSums::default()
    );
    let sums = weight_sums(&[0., 2., 4.], &[3., 0., -1.]).unwrap();
    assert_eq!(
        sums,
        WeightSums {
            visibility_weight_sum: 4.,
            total_weight: -4.,
            max_gridded_weight: 0.,
            count: 1
        }
    );
    let nan = weight_sums(&[f32::NAN], &[1.]).unwrap();
    assert_eq!(nan.count, 1);
    assert_eq!(nan.max_gridded_weight, 0.);
    assert!(nan.total_weight.is_nan());
    assert_eq!(
        weight_sums(&[1., -1.], &[0., 0.])
            .unwrap()
            .max_gridded_weight
            .to_bits(),
        (-0.0_f64).to_bits()
    );
}
