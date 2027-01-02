// SPDX-License-Identifier: MIT
//! Per-tap polynomial and matching scalar / AVX2 reductions. The interleaved
//! packet layout follows the MIT experiment in review/m4_inner_ceiling.rs.
use super::*;
const ROWS: usize = MAX + 7;
pub(super) struct Fit<T> {
    pub width: usize,
    degree: usize,
    coefficients: [[T; MAX]; ROWS],
    vector: bool,
}
impl<T: Real> Fit<T> {
    pub fn new(k: KernelRow, vector: bool) -> Self {
        let degree = k.w + if T::SINGLE { 3 } else { 6 };
        let n = (degree + 1) as f64;
        let mut coefficients = [[T::zero(); MAX]; ROWS];
        // Interpolate at roots of T_(degree+1). Convert the Chebyshev
        // basis to powers of y in [-1,1] once, outside the sample loop.
        let mut basis = [[0.; ROWS]; ROWS];
        basis[0][0] = 1.;
        basis[1][1] = 1.;
        for d in 2..=degree {
            for j in 0..=d {
                basis[d][j] = if j == 0 { 0. } else { 2. * basis[d - 1][j - 1] } - basis[d - 2][j];
            }
        }
        for j in 0..k.w {
            let mut powers = [0.; ROWS];
            for (d, poly) in basis.iter().enumerate().take(degree + 1) {
                let mut c = Sum::default();
                for i in 0..=degree {
                    let angle = std::f64::consts::PI * (i as f64 + 0.5) / n;
                    let x = j as f64 - k.w as f64 / 2. + 0.5 * (1. + angle.cos());
                    c.add(kernel(k, x) * (d as f64 * angle).cos());
                }
                let weight = c.total() * (if d == 0 { 1. } else { 2. }) / n;
                for (a, &b) in powers.iter_mut().zip(poly) {
                    *a += weight * b;
                }
            }
            for (a, c) in coefficients.iter_mut().zip(powers) {
                a[j] = T::of(c);
            }
        }
        Self {
            width: k.w,
            degree,
            coefficients,
            vector: vector && available(),
        }
    }
    #[inline]
    fn tap(&self, f: f64, j: usize) -> T {
        let y = T::of(2. * f - 1.);
        let mut v = self.coefficients[self.degree][j];
        for c in self.coefficients[..self.degree].iter().rev() {
            v = fma(v, y, c[j]);
        }
        v
    }
    pub fn sweep<const SPREAD: bool>(
        &self,
        buf: &mut [Z<T>],
        records: &mut [Record],
        t: i64,
        curved: bool,
    ) {
        #[cfg(target_arch = "x86_64")]
        if self.vector {
            use std::any::TypeId;
            // SAFETY: the private constructor checks both CPU features. The
            // exact type check covers the buffer and Fit. Record.local is
            // made from offsets <32, W and the rounded packet width <=16.
            // The padded 48x48 block is exclusive throughout this call.
            assert_eq!(buf.len(), AREA);
            debug_assert!(records
                .iter()
                .all(|s| s.local / PITCH < SIDE && s.local % PITCH < SIDE));
            macro_rules! invoke {
                ($ty:ty,$arm:ident,$w:literal) => {{
                    let fit = &*(self as *const Self).cast::<Fit<$ty>>();
                    let ptr = buf.as_mut_ptr().cast::<$ty>();
                    $arm::sweep::<$w, SPREAD>(fit, ptr, records, t, curved)
                }};
            }
            macro_rules! dispatch{($ty:ty,$arm:ident,$($w:literal),*)=>{
                if TypeId::of::<T>()==TypeId::of::<$ty>(){
                    return unsafe{match self.width{$($w=>invoke!($ty,$arm,$w),)* _=>unreachable!()}};
                }
            }}
            dispatch!(f32, single, 5, 6, 7, 8, 9, 10, 12, 14, 16);
            dispatch!(f64, double, 5, 6, 7, 8, 9, 10, 12, 14, 16);
        }
        let lanes = if T::SINGLE { 4 } else { 2 };
        for s in records {
            let w = if curved {
                self.tap(s.frac[2], (t - s.start) as usize)
            } else {
                T::one()
            };
            let mut v = [T::zero(); MAX];
            for (j, b) in v[..self.width].iter_mut().enumerate() {
                *b = self.tap(s.frac[1], j);
            }
            let mut sums = [Z::<T>::zero(); MAX];
            let re = T::of(s.value.re) * w;
            let im = T::of(s.value.im) * w;
            for i in 0..self.width {
                let a = self.tap(s.frac[0], i);
                let base = s.local + i * PITCH;
                for j in 0..self.width {
                    let b = &mut buf[base + j];
                    if SPREAD {
                        b.re = fma(a, re * v[j], b.re);
                        b.im = fma(a, im * v[j], b.im);
                    } else {
                        sums[j].re = fma(a, b.re, sums[j].re);
                        sums[j].im = fma(a, b.im, sums[j].im);
                    }
                }
            }
            if !SPREAD {
                let mut partial = [Z::<T>::zero(); 4];
                for j in 0..self.width {
                    let y = &mut partial[j % lanes];
                    y.re = fma(sums[j].re, v[j], y.re);
                    y.im = fma(sums[j].im, v[j], y.im);
                }
                let y = partial.into_iter().fold(Z::<T>::zero(), |a, b| a + b);
                s.sum += Z::new(y.re.to(), y.im.to()) * w.to();
            }
        }
    }
}
#[inline(always)]
fn fma<T: Real>(a: T, b: T, c: T) -> T {
    if T::SINGLE {
        T::of((a.to() as f32).mul_add(b.to() as f32, c.to() as f32) as f64)
    } else {
        T::of(a.to().mul_add(b.to(), c.to()))
    }
}

#[cfg(target_arch = "x86_64")]
macro_rules! arm {
    ($name:ident,$ty:ty,$v:ty,$lanes:literal,$load:ident,$store:ident,$splat:ident,$fmadd:ident,$zero:ident) => {
        mod $name {
            use super::*;
            use std::arch::x86_64::*;
            const L: usize = $lanes;
            #[target_feature(enable = "avx2,fma")]
            pub(super) unsafe fn sweep<const W: usize, const SPREAD: bool>(
                fit: &Fit<$ty>,
                buf: *mut $ty,
                samples: &mut [Record],
                t: i64,
                curved: bool,
            ) {
                let c = &fit.coefficients;
                let degree = W + if L == 8 { 3 } else { 6 };
                let blocks = W.div_ceil(L);
                let packets = (2 * W).div_ceil(L);
                for s in samples {
                    let mut u = [0. as $ty; MAX];
                    let mut v = [0. as $ty; MAX];
                    let x = $splat((2. * s.frac[0] - 1.) as $ty);
                    let y = $splat((2. * s.frac[1] - 1.) as $ty);
                    for j in 0..blocks {
                        let mut a = $load(c[degree].as_ptr().add(j * L));
                        let mut b = a;
                        for row in c[..degree].iter().rev() {
                            let coef = $load(row.as_ptr().add(j * L));
                            a = $fmadd(x, a, coef);
                            b = $fmadd(y, b, coef);
                        }
                        $store(u.as_mut_ptr().add(j * L), a);
                        $store(v.as_mut_ptr().add(j * L), b);
                    }
                    let w = if curved {
                        fit.tap(s.frac[2], (t - s.start) as usize)
                    } else {
                        1.
                    };
                    let re = s.value.re as $ty * w;
                    let im = s.value.im as $ty * w;
                    let mut taps = [0. as $ty; 2 * MAX];
                    for j in 0..W {
                        taps[2 * j] = if SPREAD { re * v[j] } else { v[j] };
                        taps[2 * j + 1] = if SPREAD { im * v[j] } else { v[j] };
                    }
                    let mut acc: [$v; 2 * MAX / L] = [$zero(); 2 * MAX / L];
                    for (i, &a) in u[..W].iter().enumerate() {
                        let f = $splat(a);
                        let row = buf.add(2 * (s.local + i * PITCH));
                        for k in 0..packets {
                            let dst = row.add(k * L);
                            if SPREAD {
                                let b = $load(taps.as_ptr().add(k * L));
                                $store(dst, $fmadd(f, b, $load(dst)));
                            } else {
                                acc[k] = $fmadd(f, $load(dst), acc[k]);
                            }
                        }
                    }
                    if !SPREAD {
                        let mut total = $zero();
                        for k in 0..packets {
                            total = $fmadd(acc[k], $load(taps.as_ptr().add(k * L)), total);
                        }
                        let mut result = [0. as $ty; L];
                        $store(result.as_mut_ptr(), total);
                        let mut sum = [0. as $ty; 2];
                        for j in 0..L {
                            sum[j % 2] += result[j];
                        }
                        s.sum += Z::new(sum[0] as f64, sum[1] as f64) * (w as f64);
                    }
                }
            }
        }
    };
}
#[cfg(target_arch = "x86_64")]
arm!(
    single,
    f32,
    __m256,
    8,
    _mm256_loadu_ps,
    _mm256_storeu_ps,
    _mm256_set1_ps,
    _mm256_fmadd_ps,
    _mm256_setzero_ps
);
#[cfg(target_arch = "x86_64")]
arm!(
    double,
    f64,
    __m256d,
    4,
    _mm256_loadu_pd,
    _mm256_storeu_pd,
    _mm256_set1_pd,
    _mm256_fmadd_pd,
    _mm256_setzero_pd
);
