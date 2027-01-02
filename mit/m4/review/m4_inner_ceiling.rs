// SPDX-License-Identifier: MIT
//! Reviewer's check, not product code: how fast can one core spread and gather
//! real sorted samples, with the tile copies and the kernel evaluation inside the clock?
//! usage: ceil f32|f64 W BETA_OVER_W N CELL < records (u,v,w,re,im as f64 LE, sorted by 32x32 tile)
use std::{arch::x86_64::*, hint::black_box, io::Read, time::Instant};
const S: usize = 32;
const P: usize = 48; // buffer side, S + up to 16
struct Smp { bu: usize, bv: usize, du: usize, dv: usize, fu: f64, fv: f64, re: f64, im: f64 }
fn es(beta: f64, w: usize, j: usize, f: f64) -> f64 { // tap j, f = ceil(x)-x in [0,1)
    let t = 2. * (j as f64 - (w / 2) as f64 + f) / w as f64;
    if t.abs() <= 1. { (beta * ((1. - t * t).sqrt() - 1.)).exp() } else { 0. }
}
// Chebyshev-node fit of each tap in y=2f-1, monomial coefficients, coef[d][j]
fn fit(beta: f64, w: usize, deg: usize) -> Vec<[f64; 8]> {
    let m = deg + 1;
    let y: Vec<f64> = (0..m).map(|i| (std::f64::consts::PI * (i as f64 + 0.5) / m as f64).cos()).collect();
    let mut out = vec![[0.; 8]; m];
    for j in 0..w {
        let mut a: Vec<Vec<f64>> = y.iter().map(|&x| { let mut r: Vec<f64> = (0..m).map(|d| x.powi(d as i32)).collect(); r.push(es(beta, w, j, (x + 1.) / 2.)); r }).collect();
        for c in 0..m {
            let p = (c..m).max_by(|&i, &k| a[i][c].abs().total_cmp(&a[k][c].abs())).unwrap(); a.swap(c, p);
            for r in 0..m { if r != c { let g = a[r][c] / a[c][c]; for k in c..=m { let v = a[c][k]; a[r][k] -= g * v; } } }
        }
        for d in 0..m { out[d][j] = a[d][m] / a[d][d]; }
    }
    out
}
macro_rules! arm { ($m:ident, $t:ty, $ld:ident, $st:ident, $set:ident, $fma:ident, $mul:ident, $zero:ident, $v:ty, $lanes:expr) => { mod $m { use super::*;
    pub const L: usize = $lanes; pub const TV: usize = 8 / L; pub const CV: usize = 16 / L;
    #[inline(always)] unsafe fn poly(c: &[[$t; 8]], f: f64) -> [$v; TV] {
        let y = $set((2. * f - 1.) as $t); let n = c.len() - 1;
        let mut r: [$v; TV] = std::array::from_fn(|k| unsafe { $ld(c[n].as_ptr().add(k * L)) });
        for d in (0..n).rev() { for k in 0..TV { r[k] = $fma(r[k], y, $ld(c[d].as_ptr().add(k * L))); } } r }
    #[inline(always)] unsafe fn taps<const MODE: u8>(c: &[[$t; 8]], beta: f64, w: usize, f: f64, out: &mut [$t; 8]) {
        if MODE == 0 { for j in 0..w { out[j] = es(beta, w, j, f) as $t } }
        else { let r = poly(c, f); for k in 0..TV { $st(out.as_mut_ptr().add(k * L), r[k]); } } }
    // MODE 0: exp per tap. 1: polynomial. 2: taps read from memory (the curved case, where one
    // evaluation serves W planes). BUF: via a local buffer, else straight on the plane.
    #[target_feature(enable = "avx2,fma")]
    pub unsafe fn sweep<const W: usize, const MODE: u8, const SPREAD: bool>(grid: &mut [$t], n: usize, s: &[Smp], c: &[[$t; 8]], beta: f64, store: &[[[$t; 8]; 2]], pred: &mut [[$t; 2]]) {
        let mut buf = [[0 as $t; 2 * P]; P]; let mut i0 = 0;
        while i0 < s.len() {
            let (bu, bv) = (s[i0].bu, s[i0].bv); let mut i1 = i0; while i1 < s.len() && s[i1].bu == bu && s[i1].bv == bv { i1 += 1 }
            if SPREAD { for r in buf.iter_mut().take(S + W) { r.fill(0.) } } else {
                for r in 0..S + W - 1 { let row = (bu * S + r) % n * n; let a = bv * S; let l = (S + W).min(n - a);
                    buf[r][..2 * l].copy_from_slice(&grid[2 * (row + a)..2 * (row + a + l)]);
                    buf[r][2 * l..2 * (S + W)].copy_from_slice(&grid[2 * row..2 * (row + S + W - l)]); } }
            for i in i0..i1 { let p = &s[i]; let mut local = [[0 as $t; 8]; 2];
                let t = if MODE == 2 { &store[i] } else { taps::<MODE>(c, beta, W, p.fu, &mut local[0]); taps::<MODE>(c, beta, W, p.fv, &mut local[1]); &local };
                // v taps doubled for interleaved re,im
                let mut vv = [0 as $t; 16]; for j in 0..8 { vv[2 * j] = t[1][j]; vv[2 * j + 1] = t[1][j]; }
                let need = (2 * W).div_ceil(L);
                if SPREAD { let (re, im) = (p.re as $t, p.im as $t); for j in 0..8 { vv[2 * j] *= re; vv[2 * j + 1] *= im; }
                    for a in 0..W { let u = $set(t[0][a]); let q = buf.as_mut_ptr().add(p.du + a).cast::<$t>().add(2 * p.dv);
                        for k in 0..need { let z = q.add(k * L); $st(z, $fma(u, $ld(vv.as_ptr().add(k * L)), $ld(z))); } }
                } else { let mut acc = [$zero(); CV];
                    for a in 0..W { let u = $set(t[0][a]); let q = buf.as_ptr().add(p.du + a).cast::<$t>().add(2 * p.dv);
                        for k in 0..need { acc[k] = $fma(u, $ld(q.add(k * L)), acc[k]); } }
                    let mut tot = $zero(); for k in 0..need { tot = $fma(acc[k], $ld(vv.as_ptr().add(k * L)), tot); }
                    let mut o = [0 as $t; L]; $st(o.as_mut_ptr(), tot); let mut z = [0 as $t; 2]; for k in 0..L { z[k % 2] += o[k] } pred[i] = z; }
            }
            if SPREAD { for r in 0..S + W - 1 { let row = (bu * S + r) % n * n; let a = bv * S; let l = (S + W).min(n - a);
                for (g, b) in grid[2 * (row + a)..2 * (row + a + l)].iter_mut().zip(&buf[r]) { *g += b }
                for (g, b) in grid[2 * row..2 * (row + S + W - l)].iter_mut().zip(&buf[r][2 * l..]) { *g += b } } }
            i0 = i1;
        } }
    pub fn run<const W: usize>(s: &[Smp], beta: f64, n: usize) {
        let deg = if L == 8 { W + 3 } else { W + 6 }; let c: Vec<[$t; 8]> = fit(beta, W, deg).iter().map(|r| r.map(|x| x as $t)).collect();
        let (mut worst, mut rough) = (0f64, 0f64); for i in 0..2000 { let f = i as f64 / 2000.; let (mut a, mut b) = ([0 as $t; 8], [0 as $t; 8]); unsafe { taps::<0>(&c, beta, W, f, &mut a); taps::<1>(&c, beta, W, f, &mut b); } for j in 0..W { worst = worst.max((a[j] as f64 - b[j] as f64).abs()); rough += 0. } } let _ = rough;
        let store: Vec<[[$t; 8]; 2]> = s.iter().map(|p| { let mut o = [[0 as $t; 8]; 2]; unsafe { taps::<1>(&c, beta, W, p.fu, &mut o[0]); taps::<1>(&c, beta, W, p.fv, &mut o[1]); } o }).collect();
        let sky: Vec<$t> = (0..2 * n * n).map(|i| ((i * 7919) % 1013) as $t / 1013. - 0.5).collect();
        let mut pred = vec![[0 as $t; 2]; s.len()]; let mut ref_p = vec![]; let mut ref_g: Vec<$t> = vec![];
        for mode in 0..3u8 {
            let (mut tg, mut ts) = (vec![], vec![]); let mut grid = sky.clone();
            for _ in 0..6 { let t = Instant::now(); unsafe { match mode { 0 => sweep::<W, 0, false>(&mut grid, n, s, &c, beta, &store, &mut pred), 1 => sweep::<W, 1, false>(&mut grid, n, s, &c, beta, &store, &mut pred), _ => sweep::<W, 2, false>(&mut grid, n, s, &c, beta, &store, &mut pred) } } black_box(&pred); tg.push(t.elapsed().as_secs_f64()); }
            for _ in 0..6 { grid.fill(0.); let t = Instant::now(); unsafe { match mode { 0 => sweep::<W, 0, true>(&mut grid, n, s, &c, beta, &store, &mut pred), 1 => sweep::<W, 1, true>(&mut grid, n, s, &c, beta, &store, &mut pred), _ => sweep::<W, 2, true>(&mut grid, n, s, &c, beta, &store, &mut pred) } } black_box(&grid); ts.push(t.elapsed().as_secs_f64()); }
            if mode == 0 { ref_p = pred.clone(); ref_g = grid.clone(); }
            let d = |a: &[$t], b: &[$t]| (a.iter().zip(b).map(|(x, y)| ((x - y) as f64).powi(2)).sum::<f64>() / b.iter().map(|y| (*y as f64).powi(2)).sum::<f64>()).sqrt();
            let med = |v: &mut Vec<f64>| { v.remove(0); v.sort_by(f64::total_cmp); v[v.len() / 2] / s.len() as f64 * 1e9 };
            let (g, sp) = (med(&mut tg), med(&mut ts)); let w2 = (W * W) as f64;
            let adj_l: f64 = s.iter().zip(&pred).map(|(a, p)| a.re * p[0] as f64 + a.im * p[1] as f64).sum(); let adj_r: f64 = grid.iter().zip(&sky).map(|(a, b)| *a as f64 * *b as f64).sum(); let scale: f64 = s.iter().zip(&pred).map(|(a, p)| (a.re * p[0] as f64 + a.im * p[1] as f64).abs()).sum();
            println!("{} W{} {:<11} gather {:6.1} ns {:.2} G | spread {:6.1} ns {:.2} G | rms vs exp {:.1e} {:.1e} adjoint {:.1e}  tap err {:.1e} deg {}", stringify!($t), W, ["exp taps", "poly taps", "stored taps"][mode as usize], g, w2 / g, sp, w2 / sp, d(pred.as_flattened(), ref_p.as_flattened()), d(&grid, &ref_g), (adj_l - adj_r).abs() / scale, worst, deg);
        } }
} } }
arm!(s32, f32, _mm256_loadu_ps, _mm256_storeu_ps, _mm256_set1_ps, _mm256_fmadd_ps, _mm256_mul_ps, _mm256_setzero_ps, __m256, 8);
arm!(s64, f64, _mm256_loadu_pd, _mm256_storeu_pd, _mm256_set1_pd, _mm256_fmadd_pd, _mm256_mul_pd, _mm256_setzero_pd, __m256d, 4);
fn main() {
    let a: Vec<String> = std::env::args().collect(); let (w, b, n, cell): (usize, f64, usize, f64) = (a[2].parse().unwrap(), a[3].parse().unwrap(), a[4].parse().unwrap(), a[5].parse().unwrap());
    let mut raw = vec![]; std::io::stdin().read_to_end(&mut raw).unwrap();
    let s: Vec<Smp> = raw.chunks_exact(40).map(|r| { let x = |i: usize| f64::from_le_bytes(r[8 * i..8 * i + 8].try_into().unwrap()); let (u, v) = (x(0) * cell * n as f64, x(1) * cell * n as f64);
        let st = |x: f64| (x.ceil() as i64 - (w / 2) as i64).rem_euclid(n as i64) as usize; let (p, q) = (st(u), st(v)); Smp { bu: p / S, bv: q / S, du: p % S, dv: q % S, fu: u.ceil() - u, fv: v.ceil() - v, re: x(3), im: x(4) } }).collect();
    let mut g = 1; for i in 1..s.len() { if (s[i].bu, s[i].bv) != (s[i - 1].bu, s[i - 1].bv) { g += 1 } } println!("{} samples, {} tiles, {:.0} per tile", s.len(), g, s.len() as f64 / g as f64);
    match (a[1].as_str(), w) { ("f32", 6) => s32::run::<6>(&s, b * w as f64, n), ("f32", 8) => s32::run::<8>(&s, b * w as f64, n), ("f64", 6) => s64::run::<6>(&s, b * w as f64, n), ("f64", 8) => s64::run::<8>(&s, b * w as f64, n), _ => panic!() }
}
