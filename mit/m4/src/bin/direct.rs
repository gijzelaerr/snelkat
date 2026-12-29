// SPDX-License-Identifier: MIT
//! Test oracle only. Two-component arithmetic for phase formation, modulo
//! reduction and accumulation. A binary64 sine/cosine follows reduction.
//! Input/output layout is private to reference.py, all fields little endian.
use std::io::{self, Read, Write};
use std::ops::{Add, Div, Mul, Neg, Sub};

#[derive(Copy, Clone, Debug, Default)]
struct Pair(f64, f64);

fn real(x: f64) -> Pair {
    Pair(x, 0.)
}

fn split_sum(x: f64, y: f64) -> Pair {
    let hi = x + y;
    let part = hi - x;
    Pair(hi, (x - (hi - part)) + (y - part))
}

impl Add for Pair {
    type Output = Self;
    fn add(self, rhs: Self) -> Self {
        let Pair(hi, tail) = split_sum(self.0, rhs.0);
        split_sum(hi, tail + (self.1 + rhs.1))
    }
}
impl Neg for Pair {
    type Output = Self;
    fn neg(self) -> Self {
        Pair(-self.0, -self.1)
    }
}
impl Sub for Pair {
    type Output = Self;
    fn sub(self, rhs: Self) -> Self {
        self + (-rhs)
    }
}
impl Mul for Pair {
    type Output = Self;
    fn mul(self, rhs: Self) -> Self {
        let hi = self.0 * rhs.0;
        let residual = self.0.mul_add(rhs.0, -hi);
        split_sum(hi, residual + (self.0 * rhs.1 + self.1 * rhs.0))
    }
}
impl Div for Pair {
    type Output = Self;
    fn div(self, rhs: Self) -> Self {
        let estimate = real(self.0 / rhs.0);
        let error = self - estimate * rhs;
        estimate + real(error.0 / rhs.0)
    }
}
impl Pair {
    fn sqrt(self) -> Self {
        let s = real(self.0.sqrt());
        s + (self - s * s) / (real(2.) * s)
    }
    fn phase(self) -> (Pair, Pair) {
        let turns = self - real(self.0.round());
        let (s, c) = (std::f64::consts::TAU * turns.0).sin_cos();
        (real(s), real(c))
    }
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut read = || -> io::Result<Pair> {
        let mut bytes = [0; 8];
        input.read_exact(&mut bytes)?;
        Ok(real(f64::from_le_bytes(bytes)))
    };
    let mut emit = |x: Pair| output.write_all(&x.0.to_le_bytes());
    let (nx, ny, count) = (read()?.0 as usize, read()?.0 as usize, read()?.0 as usize);
    let (dx, dy, cx, cy) = (read()?, read()?, read()?, read()?);
    let (wide, divide, ws) = (read()?.0 != 0., read()?.0 != 0., read()?);
    let mut samples = Vec::new();
    for _ in 0..count {
        let (u, v, w, f, a, zr, zi) = (
            read()?,
            read()?,
            read()?,
            read()?,
            read()?,
            read()?,
            read()?,
        );
        let scale = f / real(299792458.);
        samples.push((u * scale, v * scale, w * scale * ws, a, zr, zi));
    }
    let mut predicted = vec![(Pair::default(), Pair::default()); count];
    for i in 0..nx {
        for j in 0..ny {
            let l = cx + dx * real(i as f64 - (nx / 2) as f64);
            let m = cy + dy * real(j as f64 - (ny / 2) as f64);
            let r2 = l * l + m * m;
            let n = if wide {
                (real(1.) - r2).sqrt()
            } else {
                real(1.)
            };
            let q = if wide { -r2 / (real(1.) + n) } else { real(0.) };
            let b = if divide { real(1.) / n } else { real(1.) };
            let sky = read()? * b;
            let mut dirty = real(0.);
            let mut psf = real(0.);
            for (k, &(u, v, w, a, zr, zi)) in samples.iter().enumerate() {
                let (s, c) = (u * l + v * m + w * q).phase();
                dirty = dirty + a * (zr * c - zi * s);
                psf = psf + a * c;
                if sky.0 != 0. {
                    predicted[k].0 = predicted[k].0 + sky * c;
                    predicted[k].1 = predicted[k].1 - sky * s;
                }
            }
            emit(dirty * b)?;
            emit(psf * b)?;
        }
    }
    for ((re, im), sample) in predicted.into_iter().zip(samples) {
        emit(re * sample.3)?;
        emit(im * sample.3)?;
    }
    output.flush()
}
#[test]
fn reduction_retains_small_fraction() {
    let large = real(2f64.powi(50));
    let fraction = real(1.) / real(16.);
    assert_eq!(
        ((large + fraction) - large).0.to_bits(),
        fraction.0.to_bits()
    );
    assert_eq!(
        (large + fraction).phase().0 .0.to_bits(),
        fraction.phase().0 .0.to_bits()
    );
    let s = real(2.).sqrt();
    assert!((s * s - real(2.)).0.abs() < 1e-30);
}
