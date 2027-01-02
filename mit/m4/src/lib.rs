// SPDX-License-Identifier: MIT
#![allow(clippy::too_many_arguments)]
pub use stub::scratch;
mod control;
mod execution;
pub use control::planner::{gridding_footprint, plan, plan_with_budget, Estimate};
pub use execution::{with_budget, with_engine, Engine};
pub mod ffi_wgridder;
pub use control::{correction, Diagnostics};
pub use rustfft::num_complex::Complex as Z;
use rustfft::FftNum;

pub const C_LIGHT: f64 = 299792458.;
pub const N_INFO: usize = 14;
pub const IMPLEMENTATION: &str = "m4-scalar-1";
type Result<T> = std::result::Result<T, String>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct KernelChoice {
    pub index: usize,
    pub nu: usize,
    pub nv: usize,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Options {
    pub nx: usize,
    pub ny: usize,
    pub pixsize_x: f64,
    pub pixsize_y: f64,
    pub epsilon: f64,
    pub center_x: f64,
    pub center_y: f64,
    pub sigma_min: f64,
    pub sigma_max: f64,
    pub do_wgridding: bool,
    pub divide_by_n: bool,
    pub flip_u: bool,
    pub flip_v: bool,
    pub flip_w: bool,
    pub allow_nshift: bool,
    pub kernel: Option<KernelChoice>,
}
impl Default for Options {
    fn default() -> Self {
        Self {
            nx: 0,
            ny: 0,
            pixsize_x: 0.,
            pixsize_y: 0.,
            epsilon: 0.,
            center_x: 0.,
            center_y: 0.,
            sigma_min: 1.1,
            sigma_max: 2.6,
            do_wgridding: true,
            divide_by_n: false,
            flip_u: false,
            flip_v: false,
            flip_w: false,
            allow_nshift: true,
            kernel: None,
        }
    }
}
impl Options {
    pub fn check_grid(&self) -> Result<()> {
        if let Some(k) = self.kernel {
            if k.nu < self.nx || k.nv < self.ny {
                return Err("grid too small".into());
            }
            if (k.nu | k.nv) & 1 != 0 {
                return Err(EVEN.into());
            }
        }
        Ok(())
    }
    fn check(&self, f: &[f64]) -> Result<usize> {
        if self.nx == 0 || self.ny == 0 || (self.nx | self.ny) & 1 != 0 {
            return Err(EVEN.into());
        }
        if !(self.pixsize_x > 0. && self.pixsize_y > 0.) {
            return Err("pixel sizes must be positive".into());
        }
        if self.epsilon <= 0. || self.epsilon.is_nan() {
            return Err("epsilon must be positive".into());
        }
        if f.is_empty() {
            return Err("uvw must have three values per row".into());
        }
        if f.iter().any(|&v| v <= 0.) {
            return Err("channel frequencies must be positive".into());
        }
        if f.windows(2).any(|v| v[0] > v[1]) {
            return Err("channel frequencies must be sorted in ascending order".into());
        }
        if f.iter().any(|v| v.is_infinite()) {
            return Err("too many w planes".into());
        }
        size(self.nx, self.ny)
    }
}
const EVEN: &str = "image and grid sizes must be even";
const INFEASIBLE: &str = "no appropriate kernel for this epsilon, sigma range and precision";
fn size(x: usize, y: usize) -> Result<usize> {
    x.checked_mul(y).ok_or("size overflow".into())
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Plan {
    pub kernel_index: usize,
    pub supp: usize,
    pub nu: usize,
    pub nv: usize,
    pub nplanes: usize,
    pub nvis: usize,
    pub wmin_d: f64,
    pub wmax_d: f64,
    pub nm1min: f64,
    pub nm1max: f64,
    pub nshift: f64,
    pub dw: f64,
    pub wmin: f64,
    pub ofactor: f64,
}
impl Plan {
    pub fn to_array(&self) -> [f64; N_INFO] {
        [
            self.kernel_index as f64,
            self.supp as f64,
            self.nu as f64,
            self.nv as f64,
            self.nplanes as f64,
            self.nvis as f64,
            self.wmin_d,
            self.wmax_d,
            self.nm1min,
            self.nm1max,
            self.nshift,
            self.dw,
            self.wmin,
            self.ofactor,
        ]
    }
}
#[derive(Clone, Copy, Debug)]
pub struct KernelRow {
    pub w: usize,
    pub ofactor: f64,
    pub epsilon: f64,
    pub beta: f64,
    pub e0: f64,
    pub ndim: usize,
    pub singleprec: bool,
}
pub fn kernel_count() -> usize {
    2 + control::planner::ROWS.len()
}
// Common minimax choice on the automatic field (KERNEL-SEARCH.md).
const BETA_PER_CELL: f64 = 2.30;
pub fn kernel_row(index: usize) -> Option<KernelRow> {
    let (w, epsilon) = match index {
        0 => (16, 1e-12),
        1 => (10, 1e-6),
        _ => return control::planner::row(index),
    };
    Some(KernelRow {
        w,
        ofactor: 2.5,
        epsilon,
        beta: BETA_PER_CELL * w as f64,
        e0: 0.5,
        ndim: 3,
        singleprec: index == 1,
    })
}

pub trait Real: FftNum + rustfft::num_traits::ToPrimitive + scratch::Plain {
    const SINGLE: bool;
    fn of(x: f64) -> Self;
    fn to(self) -> f64;
    fn weights(x: &[Self]) -> Weights<'_>;
    fn vis_data(x: &[Z<Self>]) -> VisData<'_>;
}
macro_rules! real {
    ($t:ty,$single:expr,$v:ident,$w:ident) => {
        impl Real for $t {
            const SINGLE: bool = $single;
            fn of(x: f64) -> Self {
                x as Self
            }
            fn to(self) -> f64 {
                self as f64
            }
            fn weights(x: &[Self]) -> Weights<'_> {
                Weights::$w(x)
            }
            fn vis_data(x: &[Z<Self>]) -> VisData<'_> {
                VisData::$v(x)
            }
        }
    };
}
real!(f32, true, C64, F32);
real!(f64, false, C128, F64);

#[derive(Clone, Copy)]
pub enum VisData<'a> {
    Unit,
    C64(&'a [Z<f32>]),
    C128(&'a [Z<f64>]),
}
#[derive(Clone, Copy)]
pub enum Weights<'a> {
    None,
    F32(&'a [f32]),
    F64(&'a [f64]),
    F32Product(&'a [f32], &'a [f32]),
}
impl VisData<'_> {
    fn fits(self, n: usize) -> bool {
        match self {
            Self::Unit => true,
            Self::C64(x) => x.len() == n,
            Self::C128(x) => x.len() == n,
        }
    }
    fn get<T: Real>(self, k: usize) -> Z<f64> {
        match self {
            Self::Unit => Z::new(1., 0.),
            Self::C64(x) => Z::new(x[k].re as f64, x[k].im as f64),
            Self::C128(x) => Z::new(T::of(x[k].re).to(), T::of(x[k].im).to()),
        }
    }
}
impl Weights<'_> {
    fn fits(self, n: usize) -> bool {
        match self {
            Self::None => true,
            Self::F32(x) => x.len() == n,
            Self::F64(x) => x.len() == n,
            Self::F32Product(a, b) => a.len() == n && b.len() == n,
        }
    }
    fn active(self, k: usize) -> bool {
        match self {
            Self::None => true,
            Self::F32(x) => x[k] != 0.,
            Self::F64(x) => x[k] != 0.,
            Self::F32Product(a, b) => a[k] != 0. && b[k] != 0.,
        }
    }
    fn get<T: Real>(self, k: usize) -> f64 {
        match self {
            Self::None => 1.,
            Self::F32(x) => x[k] as f64,
            Self::F64(x) => T::of(x[k]).to(),
            Self::F32Product(a, b) => (a[k] * b[k]) as f64,
        }
    }
}

pub fn vis2dirty<T: Real>(
    o: &Options,
    u: &[f64],
    f: &[f64],
    z: &[Z<T>],
    w: Option<&[T]>,
    mask: Option<&[u8]>,
    out: &mut [T],
) -> Result<Plan> {
    vis2dirty_multi(
        o,
        u,
        f,
        T::vis_data(z),
        w.map_or(Weights::None, T::weights),
        mask,
        Some(out),
        None,
    )
}
pub fn dirty2vis<T: Real>(
    o: &Options,
    u: &[f64],
    f: &[f64],
    sky: &[T],
    w: Option<&[T]>,
    mask: Option<&[u8]>,
    out: &mut [Z<T>],
) -> Result<Plan> {
    dirty2vis_multi(o, u, f, sky, w.map_or(Weights::None, T::weights), mask, out)
}
pub fn vis2dirty_multi<T: Real>(
    o: &Options,
    u: &[f64],
    f: &[f64],
    z: VisData,
    w: Weights,
    mask: Option<&[u8]>,
    dirty: Option<&mut [T]>,
    psf: Option<&mut [T]>,
) -> Result<Plan> {
    if dirty.is_none() && psf.is_none() {
        return Err("at least one output required".into());
    }
    let j = o.check(f)?;
    if dirty.as_ref().is_some_and(|d| d.len() != j) || psf.as_ref().is_some_and(|p| p.len() != j) {
        return Err("image size mismatch".into());
    }
    let engine = execution::current();
    if engine != Engine::Control {
        let op =
            control::planner::prepare::<T>(o, u, f, z, w, mask, psf.is_none(), engine.budget())?;
        if let Some(out) = dirty {
            control::tiled::invert(&op, engine, z, out)?;
        }
        if let Some(out) = psf {
            control::tiled::invert(&op, engine, VisData::Unit, out)?;
        }
        return Ok(op.plan);
    }
    let op = control::Operator::new::<T>(o, u, f, z, w, mask, psf.is_none())?;
    if let Some(out) = dirty {
        op.invert(z, out)?
    }
    if let Some(out) = psf {
        op.invert(VisData::Unit, out)?
    }
    Ok(op.plan)
}
pub fn dirty2vis_multi<T: Real>(
    o: &Options,
    u: &[f64],
    f: &[f64],
    sky: &[T],
    w: Weights,
    mask: Option<&[u8]>,
    out: &mut [Z<T>],
) -> Result<Plan> {
    if o.check(f)? != sky.len() || out.len() != size(u.len() / 3, f.len())? {
        return Err("array size mismatch".into());
    }
    let engine = execution::current();
    if engine != Engine::Control {
        let op = control::planner::prepare::<T>(
            o,
            u,
            f,
            VisData::Unit,
            w,
            mask,
            false,
            engine.budget(),
        )?;
        control::tiled::predict(&op, engine, sky, out)?;
        return Ok(op.plan);
    }
    let op = control::Operator::new::<T>(o, u, f, VisData::Unit, w, mask, false)?;
    op.predict(sky, out);
    Ok(op.plan)
}

#[doc(hidden)]
pub use control::tiled::Inner;
