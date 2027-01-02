// SPDX-License-Identifier: MIT
//! Test 1. Round 4's independent exact-tap sweep remains a test control.
#[cfg(test)]
use m4::KernelRow;
use m4::{kernel_row, Real, Z};
use std::{env, hint::black_box, io::Read, time::Instant};

#[cfg(test)]
const SIDE: usize = 32;
#[cfg(test)]
const AREA: usize = SIDE * SIDE;
#[cfg(test)]
const MAX: usize = 16;
#[cfg(test)]
type Tile<T> = [Z<T>; AREA];

struct Sample<T> {
    // Unwrapped grid coordinates and periodic support starts.
    center: [f64; 2],
    #[cfg(test)]
    start: [usize; 2],
    value: Z<T>,
}

fn sample<T: Real>(center: [f64; 2], value: Z<T>, n: usize, width: usize) -> Sample<T> {
    #[cfg(not(test))]
    let _ = (n, width);
    #[cfg(test)]
    let start =
        center.map(|x| (x.ceil() as i64 - (width / 2) as i64).rem_euclid(n as i64) as usize);
    Sample {
        center,
        #[cfg(test)]
        start,
        value,
    }
}

// Same sampled function and half-open footprint as control::Window.
// The private control stores Vec<f64>. Here the working taps are typed.
#[cfg(test)]
fn taps<T: Real>(k: KernelRow, x: f64) -> [T; MAX] {
    let mut result = [T::zero(); MAX];
    let first = x.ceil() as i64 - (k.w / 2) as i64;
    for (j, dst) in result[..k.w].iter_mut().enumerate() {
        let s = (first + j as i64) as f64 - x;
        let t = 2. * s / k.w as f64;
        if t.abs() <= 1. {
            *dst = T::of((k.beta * ((1. - t * t).sqrt() - 1.)).exp());
        }
    }
    result
}

#[cfg(test)]
struct Group {
    begin: usize,
    end: usize,
    // At most four tiles, including wraps. Only stage those actually touched.
    tiles: [Option<usize>; 4],
}

// Binning is outside the clock, with no grid reads or kernel evaluations.
#[cfg(test)]
fn groups<T>(samples: &[Sample<T>], n: usize, w: usize) -> Vec<Group> {
    assert!(n.is_multiple_of(SIDE) && n >= 2 * SIDE && w <= MAX);
    let pitch = n / SIDE;
    let key = |a: &Sample<T>| a.start.map(|i| i / SIDE);
    let mut groups = Vec::new();
    let mut begin = 0;
    for chunk in samples.chunk_by(|a, b| key(a) == key(b)) {
        let [u, v] = key(&chunk[0]);
        let mut tiles = [None; 4];
        for a in chunk {
            let [du, dv] = a.start.map(|i| usize::from(i % SIDE + w > SIDE));
            for i in 0..=du {
                for j in 0..=dv {
                    tiles[2 * i + j] = Some((u + i) % pitch * pitch + (v + j) % pitch);
                }
            }
        }
        groups.push(Group {
            begin,
            end: begin + chunk.len(),
            tiles,
        });
        begin += chunk.len();
    }
    groups
}

#[cfg(test)]
fn sweep<T: Real + Default, const SPREAD: bool>(
    grid: &mut [Tile<T>],
    work: &mut [Tile<T>; 4],
    k: KernelRow,
    batches: &[Group],
    samples: &[Sample<T>],
    pred: &mut [Z<T>],
) {
    for g in batches {
        for (buf, index) in work.iter_mut().zip(g.tiles) {
            if let Some(i) = index {
                buf.copy_from_slice(&grid[i]);
            }
        }
        for (s, dst) in samples[g.begin..g.end]
            .iter()
            .zip(&mut pred[g.begin..g.end])
        {
            let [a, b] = s.center.map(|x| taps::<T>(k, x));
            let [u, v] = s.start.map(|x| x % SIDE);
            let mut sum = Z::<T>::default();
            for (i, &wu) in a[..k.w].iter().enumerate() {
                let mut row = Z::<T>::default();
                let base = s.value * wu;
                let offset = (u + i) % SIDE * SIDE;
                let mut j = 0;
                while j < k.w {
                    let tile = &mut work[2 * ((u + i) / SIDE) + (v + j) / SIDE];
                    let col = (v + j) % SIDE;
                    let len = (k.w - j).min(SIDE - col);
                    let cells = &mut tile[offset + col..offset + col + len];
                    for (z, &wv) in cells.iter_mut().zip(&b[j..j + len]) {
                        if SPREAD {
                            *z = *z + base * wv;
                        } else {
                            row = row + *z * wv;
                        }
                    }
                    j += len;
                }
                if !SPREAD {
                    sum = sum + row * wu;
                }
            }
            if !SPREAD {
                *dst = sum;
            }
        }
        if SPREAD {
            for (buf, index) in work.iter().zip(g.tiles) {
                if let Some(i) = index {
                    grid[i].copy_from_slice(buf);
                }
            }
        }
    }
}

fn dot<T: Real>(x: Z<T>, y: Z<T>) -> f64 {
    x.re.to() * y.re.to() + x.im.to() * y.im.to()
}

// Check the running CPU directly. A count of available processors does
// not identify which logical processor executed the measurement.
#[cfg(windows)]
fn pin(cpu: usize) {
    #[link(name = "kernel32")]
    extern "system" {
        fn GetCurrentThread() -> *mut std::ffi::c_void;
        fn SetThreadAffinityMask(thread: *mut std::ffi::c_void, mask: usize) -> usize;
        fn GetCurrentProcessorNumber() -> u32;
    }
    assert!(cpu < usize::BITS as usize);
    // SAFETY: pseudo-handle of this thread, valid for this call. A zero
    // return means the requested CPU is unavailable in the process mask.
    unsafe {
        assert_ne!(SetThreadAffinityMask(GetCurrentThread(), 1 << cpu), 0);
        assert_eq!(GetCurrentProcessorNumber() as usize, cpu);
    }
}

#[cfg(target_os = "linux")]
fn pin(cpu: usize) {
    extern "C" {
        fn sched_getaffinity(pid: i32, size: usize, mask: *mut usize) -> i32;
    }
    // The driver sets a one-bit mask before exec. Verify the inherited mask.
    let mut mask = [0usize; 128];
    let bits = usize::BITS as usize;
    // SAFETY: pid zero means the caller and the full buffer is writable.
    let status = unsafe { sched_getaffinity(0, std::mem::size_of_val(&mask), mask.as_mut_ptr()) };
    assert_eq!(status, 0);
    assert_eq!(mask.iter().map(|v| v.count_ones()).sum::<u32>(), 1);
    assert_eq!(mask[cpu / bits], 1 << (cpu % bits));
}

#[cfg(not(any(windows, target_os = "linux")))]
fn pin(_: usize) {
    panic!("CPU affinity verification requires Windows or Linux");
}

fn run<T: Real + Default>(index: usize, n: usize, cell: f64, cpu: usize) {
    let k = kernel_row(index).unwrap();
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    // Five little-endian doubles per row: u,v,w in wavelengths, real, imag.
    let (records, rest) = input.as_chunks::<40>();
    assert!(rest.is_empty() && !records.is_empty());
    let samples: Vec<_> = records
        .iter()
        .map(|row| {
            let [u, v, _, re, im] = row
                .as_chunks::<8>()
                .0
                .first_chunk::<5>()
                .unwrap()
                .map(f64::from_le_bytes);
            sample(
                [u * cell * n as f64, v * cell * n as f64],
                Z::new(T::of(re), T::of(im)),
                n,
                k.w,
            )
        })
        .collect();
    drop(input);
    let mut loop1 = m4::Inner::new(index, n, samples.iter().map(|s| (s.center, s.value)));
    let loads = loop1.groups();
    let mut grid = vec![Z::default(); n * n];
    let mut pred = vec![Z::default(); samples.len()];
    // Nonconstant plane. A full-size read also warms the allocated pages.
    let origin = |i: usize| Z::new(T::of((i % 37) as f64 / 37.), T::of((i % 53) as f64 / 53.));
    for (i, z) in grid.iter_mut().enumerate() {
        *z = origin(i);
    }
    let mut gather = Vec::new();
    let mut spread = Vec::new();
    for _ in 0..6 {
        let start = Instant::now();
        loop1.run::<false>(&mut grid, &mut pred);
        black_box(&pred);
        gather.push(start.elapsed().as_nanos());
    }
    let left: f64 = samples
        .iter()
        .zip(&pred)
        .map(|(s, &p)| dot(s.value, p))
        .sum();
    for _ in 0..6 {
        grid.fill(Z::default());
        let start = Instant::now();
        loop1.run::<true>(&mut grid, &mut pred);
        black_box(&grid);
        spread.push(start.elapsed().as_nanos());
    }
    let right: f64 = grid
        .iter()
        .enumerate()
        .map(|(i, &z)| dot(origin(i), z))
        .sum();
    let scale: f64 = samples
        .iter()
        .zip(&pred)
        .map(|(s, &p)| dot(s.value, p).abs())
        .sum();
    let err = (left - right).abs() / scale;
    assert!(scale > 0. && err <= if T::SINGLE { 1e-5 } else { 1e-12 });
    println!(
        r#"{{"cpu":{},"samples":{},"support":{},"groups":{},"loads":{},"dot_error":{},"gather":{:?},"spread":{:?}}}"#,
        cpu,
        samples.len(),
        k.w,
        loads,
        loads,
        err,
        gather,
        spread
    );
}

fn main() {
    let args: Vec<_> = env::args().collect();
    let cpu = args[5].parse().unwrap();
    pin(cpu);
    let k = args[2].parse().unwrap();
    let n = args[3].parse().unwrap();
    let cell = args[4].parse().unwrap();
    match args[1].as_str() {
        "f32" => run::<f32>(k, n, cell, cpu),
        "f64" => run::<f64>(k, n, cell, cpu),
        _ => panic!("expected f32 or f64"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn edges_wrap_and_shared_tiles() {
        check_sweep::<f32>(2, 1e-4);
        check_sweep::<f64>(6, 1e-12);
    }

    fn check_sweep<T: Real + Default>(index: usize, tolerance: f64) {
        let k = kernel_row(index).unwrap();
        let half = k.w as i64 / 2;
        let widen = |z: Z<T>| Z::new(z.re.to(), z.im.to());
        let n = 96;
        let samples = [
            [0., 0.],
            [-0.1, -1.5],
            [32.5, 33.],
            [35., 33.],
            [35., 37.],
            [49.1, 3.2],
        ]
        .map(|xy| sample(xy, Z::new(T::of(2.), T::of(-3.)), n, k.w));
        let batches = groups(&samples, n, k.w);
        assert!(batches[0].tiles.iter().all(Option::is_some));
        let mut work = [[Z::default(); AREA]; 4];
        let mut grid = vec![[Z::default(); AREA]; 9];
        for (j, z) in grid.iter_mut().flatten().enumerate() {
            *z = Z::new(T::of((j % 7) as f64), T::of((j % 13) as f64));
        }
        let mut pred = vec![Z::default(); samples.len()];
        sweep::<_, false>(&mut grid, &mut work, k, &batches, &samples, &mut pred);
        // Compare the shared packet loop on the same physical plane
        // with the independent exp/sqrt calculation below.
        let mut packet = m4::Inner::new(index, n, samples.iter().map(|s| (s.center, s.value)));
        let address = |i: usize| {
            let (u, v) = (i / n, i % n);
            (u / SIDE * 3 + v / SIDE, u % SIDE * SIDE + v % SIDE)
        };
        let mut plane: Vec<_> = (0..n * n)
            .map(|i| {
                let (t, j) = address(i);
                grid[t][j]
            })
            .collect();
        let mut gathered = vec![Z::default(); samples.len()];
        packet.run::<false>(&mut plane, &mut gathered);
        packet.run::<true>(&mut plane, &mut gathered);
        let mut expected: Vec<_> = grid.iter().map(|tile| tile.map(widen)).collect();
        for ((s, y), actual) in samples.iter().zip(&pred).zip(gathered) {
            let mut sum = Z::default();
            for i in 0..k.w {
                for j in 0..k.w {
                    let [u, v] = std::array::from_fn(|axis| {
                        let x = s.center[axis];
                        (x.ceil() as i64 - half + [i, j][axis] as i64).rem_euclid(n as i64) as usize
                    });
                    let t = u / SIDE * 3 + v / SIDE;
                    let p = u % SIDE * SIDE + v % SIDE;
                    let weight = |x: f64, d: usize| {
                        let r = (x.ceil() - half as f64 + d as f64 - x) / half as f64;
                        (k.beta * ((1. - r * r).sqrt() - 1.)).exp()
                    };
                    let w = weight(s.center[0], i) * weight(s.center[1], j);
                    expected[t][p] += widen(s.value) * w;
                    sum += widen(grid[t][p]) * w;
                }
            }
            assert!((widen(*y) - sum).norm() < tolerance);
            assert!((widen(actual) - sum).norm() < k.epsilon);
        }
        sweep::<_, true>(&mut grid, &mut work, k, &batches, &samples, &mut pred);
        for (i, value) in plane.into_iter().enumerate() {
            let (t, j) = address(i);
            assert!((widen(value) - expected[t][j]).norm() < k.epsilon);
        }
        for (z, e) in grid.iter().flatten().zip(expected.iter().flatten()) {
            assert!((widen(*z) - *e).norm() < tolerance);
        }
    }
}
