// SPDX-License-Identifier: MIT
//! Only the types required by the exported MIT callers and M12 tests.

pub mod jones {
    #[derive(Clone, Copy, Debug, Default, PartialEq)]
    pub struct C64 {
        pub re: f64,
        pub im: f64,
    }

    impl C64 {
        pub fn new(re: f64, im: f64) -> Self {
            Self { re, im }
        }
    }
}

pub mod fused {
    // Stand-in for the pair of f32s used by the Stokes I encoding.
    #[derive(Clone, Copy)]
    pub struct Complex32 {
        pub re: f32,
        pub im: f32,
    }

    #[derive(Clone, Copy)]
    pub enum Model<'a> {
        Stored(&'a [f32]),
        Scalar(&'a [f64]),
        StokesI(&'a [Complex32]),
    }
}

pub mod solve {
    use super::fused::Model;

    pub struct Problem<'a> {
        pub nrow: usize,
        pub nchan: usize,
        pub ntime_bins: usize,
        pub nfreq_bins: usize,
        pub nant: usize,
        pub data: &'a [f32],
        pub weights: &'a [f32],
        pub model: Model<'a>,
        pub flag: &'a [u8],
        pub flag_row: &'a [u8],
        pub antenna1: &'a [u32],
        pub antenna2: &'a [u32],
        pub time_bin: &'a [u32],
        pub freq_bin: &'a [u32],
    }
}
