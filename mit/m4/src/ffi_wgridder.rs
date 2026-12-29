// SPDX-License-Identifier: MIT
//! C ABI. Callers own live contiguous buffers for the entire call. As in
//! section 3, counts are implicit in the options, nrow and nchan. Address
//! checks cannot establish allocation size or protect against concurrent writes.
use super::*;
use std::{cell::RefCell, ffi::c_void, mem::size_of, ptr, slice};

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct WgridderOptions {
    pub nx: usize,
    pub ny: usize,
    pub pixsize_x: f64,
    pub pixsize_y: f64,
    pub epsilon: f64,
    pub center_x: f64,
    pub center_y: f64,
    pub sigma_min: f64,
    pub sigma_max: f64,
    pub do_wgridding: i32,
    pub divide_by_n: i32,
    pub flip_u: i32,
    pub flip_v: i32,
    pub flip_w: i32,
    pub allow_nshift: i32,
    pub kernel_index: i64,
    pub nu: usize,
    pub nv: usize,
}
impl From<WgridderOptions> for Options {
    fn from(c: WgridderOptions) -> Self {
        Self {
            nx: c.nx,
            ny: c.ny,
            pixsize_x: c.pixsize_x,
            pixsize_y: c.pixsize_y,
            epsilon: c.epsilon,
            center_x: c.center_x,
            center_y: c.center_y,
            sigma_min: c.sigma_min,
            sigma_max: c.sigma_max,
            do_wgridding: c.do_wgridding != 0,
            divide_by_n: c.divide_by_n != 0,
            flip_u: c.flip_u != 0,
            flip_v: c.flip_v != 0,
            flip_w: c.flip_w != 0,
            allow_nshift: c.allow_nshift != 0,
            kernel: (c.kernel_index >= 0).then_some(KernelChoice {
                index: c.kernel_index as usize,
                nu: c.nu,
                nv: c.nv,
            }),
        }
    }
}
pub const WGRIDDER_VIS_UNIT: i32 = 0;
pub const WGRIDDER_VIS_C64: i32 = 1;
pub const WGRIDDER_VIS_C128: i32 = 2;
pub const WGRIDDER_WGT_NONE: i32 = 0;
pub const WGRIDDER_WGT_F32: i32 = 1;
pub const WGRIDDER_WGT_F64: i32 = 2;
pub const WGRIDDER_WGT_F32_PRODUCT: i32 = 3;
thread_local! { static ERROR: RefCell<String>=const {RefCell::new(String::new())}; }
fn status(f: impl FnOnce() -> Result<()> + std::panic::UnwindSafe) -> i32 {
    let (code, msg) = match std::panic::catch_unwind(f) {
        Ok(Ok(())) => (0, String::new()),
        Ok(Err(e)) => (1, e),
        Err(_) => (2, "panic in scalar wgridder".into()),
    };
    ERROR.with(|e| *e.borrow_mut() = msg);
    code
}
/// # Safety
/// buf must be null or writable for len bytes.
#[no_mangle]
pub unsafe extern "C" fn snelkat_core_wgridder_last_error(buf: *mut u8, len: usize) -> usize {
    ERROR.with(|e| {
        let s = e.borrow();
        if !buf.is_null() {
            ptr::copy_nonoverlapping(s.as_ptr(), buf, len.min(s.len()))
        }
        s.len()
    })
}
/// # Safety
/// out must be writable for seven doubles.
#[no_mangle]
pub unsafe extern "C" fn snelkat_core_wgridder_kernel_row(index: usize, out: *mut f64) -> i32 {
    status(|| {
        let k = kernel_row(index).ok_or("kernel index out of range")?;
        Buffers::default().check(out, 7, true)?;
        let row = [
            k.w as f64,
            k.ofactor,
            k.epsilon,
            k.beta,
            k.e0,
            k.ndim as f64,
            u8::from(k.singleprec) as f64,
        ];
        ptr::copy_nonoverlapping(row.as_ptr(), out, 7);
        Ok(())
    })
}

#[derive(Default)]
struct Buffers(Vec<(usize, usize, bool)>);
impl Buffers {
    fn check<T>(&mut self, p: *const T, n: usize, write: bool) -> Result<()> {
        if p.is_null() || !p.is_aligned() {
            return Err("missing or unaligned array".into());
        }
        let bytes = size(n, size_of::<T>())?;
        let start = p as usize;
        let end = start
            .checked_add(bytes)
            .filter(|_| bytes <= isize::MAX as usize)
            .ok_or("array too large")?;
        if n > 0 {
            if self
                .0
                .iter()
                .any(|&(a, b, w)| (write || w) && start < b && a < end)
            {
                return Err("overlapping buffers".into());
            }
            self.0.push((start, end, write));
        }
        Ok(())
    }
    unsafe fn read<'a, T>(&mut self, p: *const T, n: usize) -> Result<&'a [T]> {
        self.check(p, n, false)?;
        Ok(slice::from_raw_parts(p, n))
    }
    unsafe fn weights<'a>(
        &mut self,
        a: *const c_void,
        b: *const c_void,
        k: i32,
        n: usize,
    ) -> Result<Weights<'a>> {
        Ok(match k {
            0 => Weights::None,
            1 => Weights::F32(self.read(a.cast(), n)?),
            2 => Weights::F64(self.read(a.cast(), n)?),
            3 => Weights::F32Product(self.read(a.cast(), n)?, self.read(b.cast(), n)?),
            _ => return Err("unknown weight kind".into()),
        })
    }
}
// Only used after checking *all* address ranges. C outputs may be uninitialised.
unsafe fn output<'a, T>(p: *mut T, n: usize) -> &'a mut [T] {
    ptr::write_bytes(p, 0, n);
    slice::from_raw_parts_mut(p, n)
}
enum Direction<T> {
    Invert {
        vis: *const c_void,
        kind: i32,
        dirty: *mut T,
        psf: *mut T,
    },
    Predict {
        sky: *const T,
        vis: *mut T,
    },
}
unsafe fn run<T: Real + std::panic::RefUnwindSafe>(
    opts: *const WgridderOptions,
    nrow: usize,
    nchan: usize,
    uvw: *const f64,
    freq: *const f64,
    wgt: *const c_void,
    wgt2: *const c_void,
    wgt_kind: i32,
    mask: *const u8,
    info: *mut f64,
    direction: Direction<T>,
) -> i32 {
    status(|| {
        let mut b = Buffers::default();
        let o = Options::from(b.read(opts, 1)?[0]);
        let n = size(nrow, nchan)?;
        let j = size(o.nx, o.ny)?;
        let u = b.read(uvw, size(nrow, 3)?)?;
        let f = b.read(freq, nchan)?;
        let m = if mask.is_null() {
            None
        } else {
            Some(b.read(mask, n)?)
        };
        let w = b.weights(wgt, wgt2, wgt_kind, n)?;
        b.check(info, N_INFO, true)?;
        let plan = match direction {
            Direction::Invert {
                vis,
                kind,
                dirty,
                psf,
            } => {
                let z = match kind {
                    0 => VisData::Unit,
                    1 => VisData::C64(b.read(vis.cast(), n)?),
                    2 => VisData::C128(b.read(vis.cast(), n)?),
                    _ => return Err("unknown visibility kind".into()),
                };
                if !dirty.is_null() {
                    b.check(dirty, j, true)?
                }
                if !psf.is_null() {
                    b.check(psf, j, true)?
                }
                vis2dirty_multi(
                    &o,
                    u,
                    f,
                    z,
                    w,
                    m,
                    (!dirty.is_null()).then(|| output(dirty, j)),
                    (!psf.is_null()).then(|| output(psf, j)),
                )?
            }
            Direction::Predict { sky, vis } => {
                let x = b.read(sky, j)?;
                b.check(vis, size(n, 2)?, true)?;
                dirty2vis_multi(&o, u, f, x, w, m, output(vis.cast(), n))?
            }
        };
        ptr::copy_nonoverlapping(plan.to_array().as_ptr(), info, N_INFO);
        Ok(())
    })
}
macro_rules! abi {
    ($t:ty,$kind:literal,$d:ident,$v:ident,$de:ident,$de2:ident,$ve:ident) => {
        /// # Safety
        /// Provide live arrays of the sizes documented in section 3, with disjoint outputs.
        #[no_mangle]
        pub unsafe extern "C" fn $d(
            opts: *const WgridderOptions,
            nrow: usize,
            nchan: usize,
            uvw: *const f64,
            freq: *const f64,
            vis: *const $t,
            wgt: *const $t,
            mask: *const u8,
            dirty: *mut $t,
            info: *mut f64,
        ) -> i32 {
            $de(
                opts,
                nrow,
                nchan,
                uvw,
                freq,
                vis.cast(),
                $kind,
                wgt.cast(),
                if wgt.is_null() { 0 } else { $kind },
                mask,
                dirty,
                ptr::null_mut(),
                info,
            )
        }
        /// # Safety
        /// Provide live arrays of the sizes documented in section 3, with disjoint outputs.
        #[no_mangle]
        pub unsafe extern "C" fn $v(
            opts: *const WgridderOptions,
            nrow: usize,
            nchan: usize,
            uvw: *const f64,
            freq: *const f64,
            dirty: *const $t,
            wgt: *const $t,
            mask: *const u8,
            vis: *mut $t,
            info: *mut f64,
        ) -> i32 {
            $ve(
                opts,
                nrow,
                nchan,
                uvw,
                freq,
                dirty,
                wgt.cast(),
                if wgt.is_null() { 0 } else { $kind },
                mask,
                vis,
                info,
            )
        }
        /// # Safety
        /// Provide live arrays of the sizes and types documented in section 3, with disjoint outputs.
        #[no_mangle]
        pub unsafe extern "C" fn $de(
            opts: *const WgridderOptions,
            nrow: usize,
            nchan: usize,
            uvw: *const f64,
            freq: *const f64,
            vis: *const c_void,
            vis_kind: i32,
            wgt: *const c_void,
            wgt_kind: i32,
            mask: *const u8,
            dirty: *mut $t,
            psf: *mut $t,
            info: *mut f64,
        ) -> i32 {
            $de2(
                opts,
                nrow,
                nchan,
                uvw,
                freq,
                vis,
                vis_kind,
                wgt,
                ptr::null(),
                wgt_kind,
                mask,
                dirty,
                psf,
                info,
            )
        }
        /// # Safety
        /// Provide live arrays of the sizes and types documented in section 3, with disjoint outputs.
        #[no_mangle]
        pub unsafe extern "C" fn $de2(
            opts: *const WgridderOptions,
            nrow: usize,
            nchan: usize,
            uvw: *const f64,
            freq: *const f64,
            vis: *const c_void,
            vis_kind: i32,
            wgt: *const c_void,
            wgt2: *const c_void,
            wgt_kind: i32,
            mask: *const u8,
            dirty: *mut $t,
            psf: *mut $t,
            info: *mut f64,
        ) -> i32 {
            run(
                opts,
                nrow,
                nchan,
                uvw,
                freq,
                wgt,
                wgt2,
                wgt_kind,
                mask,
                info,
                Direction::Invert {
                    vis,
                    kind: vis_kind,
                    dirty,
                    psf,
                },
            )
        }
        /// # Safety
        /// Provide live arrays of the sizes and types documented in section 3, with disjoint outputs.
        #[no_mangle]
        pub unsafe extern "C" fn $ve(
            opts: *const WgridderOptions,
            nrow: usize,
            nchan: usize,
            uvw: *const f64,
            freq: *const f64,
            dirty: *const $t,
            wgt: *const c_void,
            wgt_kind: i32,
            mask: *const u8,
            vis: *mut $t,
            info: *mut f64,
        ) -> i32 {
            run(
                opts,
                nrow,
                nchan,
                uvw,
                freq,
                wgt,
                ptr::null(),
                wgt_kind,
                mask,
                info,
                Direction::Predict { sky: dirty, vis },
            )
        }
    };
}
abi!(
    f32,
    1,
    snelkat_core_wgridder_vis2dirty_f32,
    snelkat_core_wgridder_dirty2vis_f32,
    snelkat_core_wgridder_vis2dirty_ex_f32,
    snelkat_core_wgridder_vis2dirty_ex2_f32,
    snelkat_core_wgridder_dirty2vis_ex_f32
);
abi!(
    f64,
    2,
    snelkat_core_wgridder_vis2dirty_f64,
    snelkat_core_wgridder_dirty2vis_f64,
    snelkat_core_wgridder_vis2dirty_ex_f64,
    snelkat_core_wgridder_vis2dirty_ex2_f64,
    snelkat_core_wgridder_dirty2vis_ex_f64
);

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn panic_and_thread_errors() {
        assert_eq!(status(|| panic!("intentional ABI test")), 2);
        assert_eq!(status(|| Err("tracking".into())), 1);
        std::thread::spawn(|| unsafe {
            assert_eq!(snelkat_core_wgridder_last_error(ptr::null_mut(), 0), 0);
            assert_eq!(status(|| Err("other".into())), 1);
        })
        .join()
        .unwrap();
        let mut b = [b'_'; 4];
        unsafe {
            assert_eq!(snelkat_core_wgridder_last_error(b.as_mut_ptr(), 3), 8);
            assert_eq!(snelkat_core_wgridder_last_error(ptr::null_mut(), 10), 8);
        }
        assert_eq!(&b, b"tra_");
    }
}
