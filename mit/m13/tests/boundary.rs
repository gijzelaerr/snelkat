// SPDX-License-Identifier: MIT
//! Native checks that the Python binding cannot exercise directly.

use snelkat_core::cal::bandpass::{Complex32, fill_gaps};

#[test]
fn p50_competing_nan_payloads() {
    let a = Complex32::new(f32::from_bits(0x7fc1_2345), -0.);
    let b = Complex32::new(1., f32::from_bits(0xffc1_2567));
    for (left, right, word) in [(a, b, 0xffc1_2567), (b, a, 0x7fc1_2345)] {
        let mut z = [left, a, b, right];
        let mut mask = [false, true, true, false];
        fill_gaps(&mut z, &mut mask, 1, 4, 1, 2).unwrap();
        assert_eq!(words(&z[1..3]), [(word, word); 2]);
        assert_eq!(words(&[z[0], z[3]]), words(&[left, right]));
        assert_eq!(mask, [false; 4]);
    }
}

fn words(gains: &[Complex32]) -> Vec<(u32, u32)> {
    gains
        .iter()
        .map(|z| (z.re.to_bits(), z.im.to_bits()))
        .collect()
}

#[test]
fn o01_to_o03_caller_contract() {
    let mut gains = [
        Complex32::new(1., 0.),
        Complex32::new(f32::NAN, -0.),
        Complex32::new(3., 0.),
    ];
    let mut mask = [false, true, false];
    let result: Result<(), String> = fill_gaps(&mut gains, &mut mask, 1, 3, 1, 1);
    result.unwrap();
    assert_eq!(
        words(&gains),
        [(0x3f80_0000, 0), (0x4000_0000, 0), (0x4040_0000, 0)]
    );
    assert_eq!(mask, [false; 3]);
}

#[test]
fn o04_reject_before_writing() {
    let original = [
        Complex32::new(1., 0.),
        Complex32::new(f32::from_bits(0xffc1_2567), -0.),
        Complex32::new(2., 0.),
        Complex32::new(-0., -0.),
    ];
    let flags = [false, true, false, true];
    for limit in [0, 1, usize::MAX] {
        for (ng, nf) in [(2, 3), (3, 2), (4, 3), (3, 4), (4, 4)] {
            let mut values = original;
            let mut mask = flags;
            assert!(fill_gaps(&mut values[..ng], &mut mask[..nf], 1, 3, 1, limit).is_err());
            assert_eq!(words(&values), words(&original));
            assert_eq!(mask, flags);
        }
        for (rows, channels, hands) in [(usize::MAX, 2, 1), (1, usize::MAX, 2), (usize::MAX, 2, 0)]
        {
            assert!(fill_gaps(&mut [], &mut [], rows, channels, hands, limit).is_err());
        }
    }
}

#[test]
fn empty_buffers() {
    for (rows, channels, hands) in [(0, 3, 2), (1, 0, 2), (1, 3, 0)] {
        fill_gaps(&mut [], &mut [], rows, channels, hands, 1).unwrap();
    }
}

#[test]
fn p19_p23_p24_half_turns() {
    for (start, end, real, imag) in [
        (1., -1., 0x33a2_2169, 0xbf80_0000),
        (-1., 1., 0x324c_de2e, 0xbf80_0000),
    ] {
        for sign in [0, 0x8000_0000] {
            let zero = f32::from_bits(sign);
            let mut gains = [
                Complex32::new(start, zero),
                Complex32::new(f32::NAN, -77.),
                Complex32::new(end, zero),
            ];
            let mut flags = [false, true, false];
            fill_gaps(&mut gains, &mut flags, 1, 3, 1, 1).unwrap();
            assert_eq!(words(&gains)[1], (real, imag ^ sign));
            assert_eq!(flags, [false; 3]);
        }
    }
}

#[test]
fn d04_p11_to_p16_width_per_hand() {
    let mut z = [Complex32::new(1., 0.); 12];
    let mut flags = [
        true, false, false, true, true, true, true, true, false, false, true, false,
    ];
    let placeholder = Complex32::new(-0., f32::from_bits(0x7fc1_2345));
    for (i, &flag) in flags.iter().enumerate() {
        if flag {
            z[i] = placeholder;
        }
    }
    let before = words(&z);
    fill_gaps(&mut z, &mut flags, 1, 6, 2, 2).unwrap();
    assert_eq!(
        flags,
        [
            true, false, false, true, false, true, false, true, false, false, true, false
        ]
    );
    for (index, pair) in words(&z).into_iter().enumerate() {
        let expected = if index == 4 || index == 6 {
            (0x3f80_0000, 0)
        } else {
            before[index]
        };
        assert_eq!(pair, expected);
    }
}
