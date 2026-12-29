// SPDX-License-Identifier: MIT
//! Minimal complex type for the standalone cal::bandpass boundary.
//! Only the constructor and the two components are required by the MIT caller.

#[derive(Clone, Copy, Debug)]
#[repr(C)]
pub struct Complex32 {
    pub re: f32,
    pub im: f32,
}

impl Complex32 {
    pub const fn new(re: f32, im: f32) -> Self {
        Self { re, im }
    }
}

#[cfg(test)]
mod tests {
    use super::Complex32;

    #[test]
    fn constructor_preserves_component_words() {
        let value = Complex32::new(-0.0, f32::from_bits(0xffc1_2567));
        assert_eq!(value.re.to_bits(), 0x8000_0000);
        assert_eq!(value.im.to_bits(), 0xffc1_2567);
    }
}
