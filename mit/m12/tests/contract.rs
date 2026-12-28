// SPDX-License-Identifier: MIT
use m12::cal::reference::{Mode, Reference, apply_refant, minblperant_ok};
use m12::fused::{Complex32, Model};
use m12::jones::C64;
use m12::solve::Problem;

fn bits(z: &C64) -> (u64, u64) {
    (z.re.to_bits(), z.im.to_bits())
}

#[test]
fn all_model_encodings_are_irrelevant() {
    // O1, O3, W1-5, W10-12: a triangle plus a tail, a loop and a reverse
    // edge. Removing its flagged edge leaves no 2-core in the second time.
    let mut p = Problem {
        nrow: 9,
        nchan: 2,
        ntime_bins: 3,
        nfreq_bins: 2,
        nant: 5,
        data: &[1.0; 144],
        weights: &[1.0; 72],
        model: Model::Stored(&[f32::NAN; 144]),
        flag: &[0; 72],
        flag_row: &[0, 0, 0, 0, 0, 0, 0, 0, 2],
        antenna1: &[0, 1, 2, 2, 3, 1, 0, 1, 2],
        antenna2: &[1, 2, 0, 3, 3, 0, 1, 2, 0],
        time_bin: &[0, 0, 0, 0, 0, 0, 2, 2, 2],
        freq_bin: &[1, 1],
    };
    for model in [
        p.model,
        Model::Scalar(&[0.0; 2]),
        Model::StokesI(&[Complex32 { re: 0.0, im: 0.0 }; 18]),
    ] {
        p.model = model;
        let mask: Vec<bool> = minblperant_ok(&p, 2);
        assert_eq!(
            mask,
            (0..30).map(|i| (5..8).contains(&i)).collect::<Vec<_>>()
        );
        assert_eq!(minblperant_ok(&p, 0), [true; 30]);
        assert_eq!(minblperant_ok(&p, 3), [false; 30]);
    }
}

#[test]
fn qualification_is_local_to_one_cell() {
    // W6-11: a single baseline. Both channels must be examined, but
    // evidence for the two hands cannot be pooled across channels.
    let check = |data: &[f32], weights: &[f32], flag: &[u8], bins: &[u32]| {
        let p = Problem {
            nrow: 1,
            nchan: 2,
            ntime_bins: 1,
            nfreq_bins: 2,
            nant: 2,
            data,
            weights,
            flag,
            model: Model::Scalar(&[0.0; 2]),
            flag_row: &[0],
            antenna1: &[0],
            antenna2: &[1],
            time_bin: &[0],
            freq_bin: bins,
        };
        minblperant_ok(&p, 1)
    };
    let mut d = [0.0; 16];
    d[1] = f32::from_bits(1);
    d[6] = f32::NAN;
    d[8] = f32::INFINITY;
    let mut w = [f32::INFINITY; 8];
    w[1] = f32::NAN;
    w[2] = -1.0;
    assert_eq!(check(&d, &w, &[0; 8], &[1, 0]), [false, false, true, true]);
    for i in 0..4 {
        let mut f = [0; 8];
        f[i] = 255;
        assert_eq!(check(&d, &w, &f, &[0, 0]), [false; 4]);
    }
    for i in [0, 3] {
        for invalid in [0.0, f32::NEG_INFINITY, f32::NAN] {
            let mut bad = w;
            bad[i] = invalid;
            assert_eq!(check(&d, &bad, &[0; 8], &[0, 0]), [false; 4]);
        }
    }
    d[1] = -0.0;
    assert_eq!(check(&d, &w, &[0; 8], &[0, 0]), [false; 4]);
    d[15] = 1.0;
    assert_eq!(check(&d, &w, &[0; 8], &[0, 0]), [true, true, false, false]);
}

#[test]
fn parallel_weights_must_be_nonzero_with_positive_sum() {
    // W7. The opposite hand can outweigh a negative weight, but never a zero.
    for (xx, yy, accepted) in [
        (-1.0, 5.0, true),
        (5.0, -1.0, true),
        (-1.0, 1.0, false),
        (-5.0, 1.0, false),
        (0.0, 5.0, false),
        (5.0, -0.0, false),
        (f32::NAN, 1.0, false),
        (-1.0, f32::INFINITY, true),
    ] {
        let p = Problem {
            nrow: 1,
            nchan: 1,
            ntime_bins: 1,
            nfreq_bins: 1,
            nant: 2,
            data: &[1.0; 8],
            weights: &[xx, 1.0, 1.0, yy],
            model: Model::Scalar(&[1.0]),
            flag: &[0; 4],
            flag_row: &[0],
            antenna1: &[0],
            antenna2: &[1],
            time_bin: &[0],
            freq_bin: &[0],
        };
        assert_eq!(minblperant_ok(&p, 1), [accepted; 2], "({xx}, {yy})");
    }
}

#[test]
fn interleaved_time_bins_collect_edges_before_peeling() {
    // Only bin 2 forms a triangle. Bin 0 has one reversed duplicate and
    // no third edge. No contiguous group alone survives a cut of two.
    let p = Problem {
        nrow: 6,
        nchan: 1,
        ntime_bins: 3,
        nfreq_bins: 1,
        nant: 3,
        data: &[1.0; 48],
        weights: &[1.0; 24],
        model: Model::Scalar(&[1.0]),
        flag: &[0; 24],
        flag_row: &[0; 6],
        antenna1: &[0, 0, 1, 1, 2, 1],
        antenna2: &[1, 1, 2, 2, 0, 0],
        time_bin: &[2, 0, 2, 0, 2, 0],
        freq_bin: &[0],
    };
    assert_eq!(
        minblperant_ok(&p, 2),
        [false, false, false, false, false, false, true, true, true]
    );
}

#[test]
fn four_neighbours_suffice_across_word_boundaries() {
    // P8, W12: two disconnected cliques plus a long path off the first.
    let mut edges = Vec::new();
    for ids in [[0, 1, 63, 64, 128], [2, 3, 65, 66, 129]] {
        for (i, a) in ids.iter().enumerate() {
            for b in &ids[..i] {
                edges.push((*a, *b));
            }
        }
    }
    edges.push((0, 4));
    edges.extend((4..62).map(|a| (a, a + 1)));
    let (a, b): (Vec<_>, Vec<_>) = edges.into_iter().unzip();
    let n = a.len();
    let p = Problem {
        nrow: n,
        nchan: 1,
        ntime_bins: 1,
        nfreq_bins: 1,
        nant: 130,
        data: &vec![1.0; 8 * n],
        weights: &vec![1.0; 4 * n],
        model: Model::Scalar(&[1.0]),
        flag: &vec![0; 4 * n],
        flag_row: &vec![0; n],
        antenna1: &a,
        antenna2: &b,
        time_bin: &vec![0; n],
        freq_bin: &[0],
    };
    for cut in 2..=4 {
        let alive: Vec<_> = minblperant_ok(&p, cut)
            .into_iter()
            .enumerate()
            .filter_map(|(a, yes)| yes.then_some(a))
            .collect();
        assert_eq!(alive, [0, 1, 2, 3, 63, 64, 65, 66, 128, 129]);
    }
    assert_eq!(minblperant_ok(&p, 5), [false; 130]);
}

#[test]
fn degree_four_in_pooled_and_per_channel_bins() {
    // P8, P10, W41-42 at the array boundary. On K5 losing just one
    // edge cascades at cut 4, but its second channel is still good.
    let mut flags = [0; 80];
    flags[1] = 2;
    let mut p = Problem {
        nrow: 10,
        nchan: 2,
        ntime_bins: 1,
        nfreq_bins: 1,
        nant: 5,
        data: &[1.0; 160],
        weights: &[1.0; 80],
        model: Model::Scalar(&[1.0; 2]),
        flag: &flags,
        flag_row: &[0; 10],
        antenna1: &[0, 0, 0, 0, 1, 1, 1, 2, 2, 3],
        antenna2: &[1, 2, 3, 4, 2, 3, 4, 3, 4, 4],
        time_bin: &[0; 10],
        freq_bin: &[0, 0],
    };
    assert_eq!(minblperant_ok(&p, 4), [true; 5]);
    p.nfreq_bins = 2;
    p.freq_bin = &[0, 1];
    let mask = minblperant_ok(&p, 4);
    assert_eq!(mask[..5], [false; 5]);
    assert_eq!(mask[5..], [true; 5]);
}

#[test]
fn errors_precede_mutation() {
    // O2, O4, W13, W15 and review 3. An invalid tail wins, even in strict mode.
    let input = [C64::new(-0.0, f64::NAN), C64::new(2.0, -3.0)];
    for (ng, nf, np, nt, h, c, ids, expected) in [
        (
            2,
            2,
            6,
            1,
            1,
            1,
            &[][..],
            "refant list empty or out of range",
        ),
        (
            2,
            2,
            6,
            1,
            3,
            0,
            &[0, 2],
            "refant list empty or out of range",
        ),
        (
            2,
            2,
            6,
            1,
            3,
            1,
            &[0],
            "npar must be 1 or 2 and nchan positive",
        ),
        (
            2,
            2,
            6,
            1,
            1,
            0,
            &[0],
            "npar must be 1 or 2 and nchan positive",
        ),
        (1, 2, 6, 1, 1, 1, &[0], ""),
        (2, 1, 6, 1, 1, 1, &[0], ""),
        (2, 2, 5, 1, 1, 1, &[0], ""),
        (2, 2, 7, 1, 1, 1, &[0], ""),
        (2, 2, 6, usize::MAX, 2, 1, &[0], ""),
    ] {
        let mut z = input;
        let mut f = [true, false];
        let msg: String = apply_refant(
            &mut z[..ng],
            &mut f[..nf],
            nt,
            2,
            h,
            c,
            &[0.0; 7][..np],
            ids,
            Mode::Strict,
        )
        .unwrap_err()
        .0;
        if !expected.is_empty() {
            assert_eq!(msg, expected);
        }
        assert_eq!(z.each_ref().map(bits), input.each_ref().map(bits));
        assert_eq!(f, [true, false]);
    }
    let out = apply_refant(&mut [], &mut [], 0, 2, 1, 1, &[0.0; 6], &[1], Mode::Flex).unwrap();
    assert_eq!(
        out,
        Reference {
            refant: vec![],
            used_alternate: false
        }
    );
}

#[test]
fn selection_history_survives_a_gap() {
    // P1, P4-7, W14, W19-24 and W27-30.
    let rows = ["1111", "1100", "1000", "0000", "0111", "1111", "0000"];
    let flags: Vec<_> = rows
        .iter()
        .flat_map(|r| r.bytes().map(|b| b == b'1'))
        .collect();
    for (mode, ids) in [
        (Mode::Flex, [-1, 3, 3, 3, 0, -1, 0]),
        (Mode::Strict, [-1, -1, -1, 0, 0, -1, 0]),
    ] {
        let mut f = flags.clone();
        let mut z = vec![C64::new(-0.0, 2.0); f.len()];
        let out = apply_refant(
            &mut z,
            &mut f,
            rows.len(),
            4,
            1,
            1,
            &[0.0; 12],
            &[0, 1, 1, 3],
            mode,
        )
        .unwrap();
        let chosen: Vec<i32> = out.refant;
        assert_eq!(chosen, ids);
        assert_eq!(out.used_alternate, mode == Mode::Flex);
        for (i, g) in z.iter().enumerate() {
            let failed = ids[i / 4] == -1;
            assert_eq!(f[i], failed || flags[i]);
            if failed {
                assert_eq!(bits(g), bits(&C64::new(-0.0, 2.0)));
            } else {
                assert_eq!((g.re, g.im), (2.0, 0.0));
            }
        }
    }
}

#[test]
fn fallback_compares_squared_distances() {
    // W25, W26. Taking the square root would give an incorrect tie.
    for (y, winner) in [(2f64.powi(-26), 2), (0.0, 1)] {
        let xyz = [0.0, 0.0, 0.0, 1.0, y, 0.0, 0.0, 0.0, -1.0, 10.0, 0.0, 0.0];
        let out = apply_refant(
            &mut [C64::default(); 4],
            &mut [true, false, false, true],
            1,
            4,
            1,
            1,
            &xyz,
            &[3, 0],
            Mode::Flex,
        )
        .unwrap();
        assert_eq!(out.refant, [winner]);
        assert!(out.used_alternate);
    }
}

#[test]
fn second_hand_presence_is_window_wide() {
    // Additional wheel witness for W17. A single good hand-1 cell at a
    // different time changes the test even for the first time.
    for mode in [Mode::Flex, Mode::Strict] {
        for (mut flags, expected) in [
            ([false, true, false, true], [0, 0]),
            ([false, true, false, false], [-1, 0]),
            ([false, false, false, true], [0, -1]),
            ([true, false, true, false], [-1, -1]),
        ] {
            let mut z = [C64::new(0.0, 1.0); 4];
            let result =
                apply_refant(&mut z, &mut flags, 2, 1, 2, 1, &[0.0; 3], &[0], mode).unwrap();
            assert_eq!(result.refant, expected);
        }
    }
}

#[test]
fn one_second_hand_channel_on_another_antenna_changes_the_whole_window() {
    // W17. At the second time antenna 1 has hand 0 on channel 0.
    // Unflagging hand 1 there on channel 1 also disqualifies antenna 0
    // at the first time, in both modes.
    for (mode, last) in [(Mode::Flex, 1), (Mode::Strict, -1)] {
        for (absent, ids) in [(true, [0, 0]), (false, [-1, last])] {
            let mut flags = [true; 16];
            flags[0] = false;
            flags[8] = false;
            flags[12] = false;
            flags[15] = absent;
            let mut gains = [C64::new(1.0, 0.0); 16];
            let out =
                apply_refant(&mut gains, &mut flags, 2, 2, 2, 2, &[0.0; 6], &[0], mode).unwrap();
            assert_eq!(out.refant, ids);
            assert_eq!(out.used_alternate, ids[1] == 1);
        }
    }
}

#[test]
fn first_success_and_continuation_have_different_zero_signs() {
    // W34-35, review 3. The flagged time does not establish an anchor.
    let reference = C64::new(-0.0, 1.0);
    let zero = C64::default();
    for mode in [Mode::Flex, Mode::Strict] {
        let mut z = [reference, zero, reference, zero, reference, zero];
        let mut flags = [true, true, false, false, false, false];
        let result = apply_refant(&mut z, &mut flags, 3, 2, 1, 1, &[0.0; 6], &[0], mode).unwrap();
        assert_eq!(result.refant, [-1, 0, 0]);
        assert_eq!(bits(&z[3]), bits(&C64::new(0.0, -0.0)));
        assert_eq!(bits(&z[5]), bits(&zero));
    }
}

#[test]
fn switching_carries_a_rotated_nonreference_across_failure() {
    // W21, W28, W30, W34. At t=0 antenna 1 acquires phase +90 degrees.
    // It supplies that phase at t=2, even for the flagged recipient.
    let i = C64::new(0.0, 1.0);
    let one = C64::new(1.0, 0.0);
    let neg = C64::new(-1.0, 0.0);
    let mut z = [i, neg, one, neg, i, one];
    let mut flags = [false, false, true, true, true, false];
    let result = apply_refant(&mut z, &mut flags, 3, 2, 1, 1, &[0.0; 6], &[0], Mode::Flex).unwrap();
    assert_eq!(result.refant, [0, -1, 1]);
    assert_eq!(z, [one, i, one, neg, neg, i]);
    assert!(flags[4]);
}

#[test]
fn per_hand_channel_factors_and_nonfinite_phases() {
    // W17-18, W30-36. The chosen antenna is usable on disjoint channels.
    let unit = C64::new(1.0, 0.0);
    let mut z = [unit; 16];
    z[0] = C64::new(0.0, 1e180);
    z[1] = C64::new(-1.0, 0.0);
    z[2] = C64::new(-1.0, 0.0);
    z[3] = C64::new(0.0, f64::from(f32::EPSILON));
    z[8] = C64::new(f64::NAN, 1.0);
    z[9] = C64::new(0.0, f64::from(f32::EPSILON).next_down());
    z[10] = C64::new(0.0, 1.0);
    let mut f = [false; 16];
    f[1] = true;
    f[2] = true;
    f[4] = true;
    let before = f;
    let out = apply_refant(&mut z, &mut f, 2, 2, 2, 2, &[0.0; 6], &[0], Mode::Flex).unwrap();
    assert_eq!(out.refant, [0, 0]);
    assert_eq!(before, f);
    let minus_i = C64::new(0.0, -1.0);
    assert_eq!(z[4..8], [minus_i, unit, unit, minus_i]);
    assert!(z[12].re.is_nan() && z[12].im.is_nan());
    assert_eq!(z[13..16], [unit, minus_i, unit]);
}
