// SPDX-License-Identifier: MIT
pub mod scratch {
    /// # Safety
    /// All bit patterns must be valid and no bytes may be padding.
    pub unsafe trait Plain: Copy + Send + Sync + 'static {}
    unsafe impl Plain for f32 {}
    unsafe impl Plain for f64 {}
}
