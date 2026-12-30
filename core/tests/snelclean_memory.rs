// SPDX-License-Identifier: MIT
//! The memory regression test of SnelClean's joined polarisations
//! (`research/gemclean-memory.md`, issue #32): a small `-pol IQUV
//! -join-polarizations -channels-out 4 -join-channels -auto-mask 5` run of
//! the `snelclean` binary, whose allocator counts the heap bytes asked for on
//! every platform, must stay under a frozen bound on its peak heap. The
//! count is that of the allocations, not of resident pages, so it does not
//! depend on the host's load; `-j 2` fixes the per-thread buffers.
//!
//! Copyright (C) 2026 Gijs Molenaar. Licensed under the MIT License;
//! see `LICENSES/MIT.txt`.

use snelkat_core::snelclean::input::{MsArrays, write_ms};
use snelkat_core::snelclean::sim::{antennas, baseline_uvw, enu};
use std::path::Path;
use std::process::Command;

/// The case: 24 MeerKAT antennas, 40 dumps over 4 h, 64 channels, four
/// linear correlations; 70 % of the cells at zero weight in all four
/// correlations (as after E2-B's P flag spread, 76 % on J1833−2103); a 1 Jy
/// source in XX and YY 20 pixels from the centre, plus noise.
const NANT: usize = 24;
const DUMPS: usize = 40;
const NCHAN: usize = 64;
const SIDE: usize = 256;

/// The frozen bound on the peak heap, bytes: 1.2 × the 101,622,308 bytes
/// measured after the fix on 2026-11-15 (research/gemclean-memory.md,
/// section 5). Before the fix this case peaked at 149,499,552 bytes.
const BOUND_BYTES: u64 = 122_000_000;

fn write_case(path: &Path, nant: usize, dumps: usize, nchan: usize) {
    let itrf: Vec<[f64; 3]> = antennas().into_iter().take(nant).collect();
    let (positions, lat) = enu(&itrf);
    let dec = (-30.0f64).to_radians();
    let freq: Vec<f64> = (0..nchan).map(|c| 1.3e9 + 2.0e6 * c as f64).collect();
    let (mut uvw, mut ant1, mut ant2, mut time) = (Vec::new(), Vec::new(), Vec::new(), Vec::new());
    for t in 0..dumps {
        let h = ((t as f64 + 0.5) / dumps as f64 - 0.5) * 4.0 * std::f64::consts::PI / 12.0;
        for p in 0..nant {
            for q in p + 1..nant {
                let d = [
                    positions[p][0] - positions[q][0],
                    positions[p][1] - positions[q][1],
                    positions[p][2] - positions[q][2],
                ];
                uvw.extend_from_slice(&baseline_uvw(d, lat, h, dec));
                ant1.push(p as i32);
                ant2.push(q as i32);
                time.push(5.0e9 + 360.0 * t as f64);
            }
        }
    }
    let nrow = ant1.len();
    let mut state = 0x2026_1115_0032_0001u64;
    let mut next = || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        (state >> 11) as f64 / (1u64 << 53) as f64
    };
    // The source at (l, m) = 20 pixels of 2″ east: phase 2π (u l) / λ.
    let l = (20.0 * 2.0 / 3600.0f64).to_radians();
    let mut data = vec![0.0f32; 2 * nrow * nchan * 4];
    let mut weight = vec![0.0f32; nrow * nchan * 4];
    for row in 0..nrow {
        for (c, f) in freq.iter().enumerate() {
            let cell = (row * nchan + c) * 4;
            let phase = 2.0 * std::f64::consts::PI * uvw[3 * row] * f / 299_792_458.0 * l;
            let on = next() >= 0.7;
            for corr in 0..4 {
                let (mut re, mut im) = (0.05 * (next() - 0.5), 0.05 * (next() - 0.5));
                if corr == 0 || corr == 3 {
                    re += phase.cos();
                    im += phase.sin();
                }
                data[2 * (cell + corr)] = re as f32;
                data[2 * (cell + corr) + 1] = im as f32;
                weight[cell + corr] = if on { 1.0 } else { 0.0 };
            }
        }
    }
    write_ms(
        path,
        &MsArrays {
            uvw: &uvw,
            antenna1: &ant1,
            antenna2: &ant2,
            time: &time,
            interval: 360.0,
            freq: &freq,
            data: &data,
            weight_spectrum: &weight,
            antennas: &itrf,
            dish_diameter: 13.5,
            phase_dir: (0.0, dec),
        },
    )
    .unwrap();
}

/// The peak heap of the report's phases, and the report's peak RSS.
fn peaks(report: &str) -> (u64, Option<u64>) {
    let number = |key: &str, from: usize| -> Option<(u64, usize)> {
        let i = report[from..].find(key)? + from + key.len();
        let digits: String = report[i..]
            .chars()
            .skip_while(|c| !c.is_ascii_digit() && *c != 'n')
            .take_while(|c| c.is_ascii_digit())
            .collect();
        Some((digits.parse().ok()?, i))
    };
    let mut peak = 0;
    let mut from = 0;
    while let Some((v, i)) = number("\"heap_peak_bytes\":", from) {
        peak = peak.max(v);
        from = i;
    }
    (peak, number("\"peak_memory_bytes\":", 0).map(|x| x.0))
}

/// An empty temp directory for this process. Process ids are reused, on Windows
/// within days, so one with our own id is what an earlier run left (#611).
fn fresh_dir(name: &str) -> std::path::PathBuf {
    let dir = std::env::temp_dir().join(format!("{name}-{}", std::process::id()));
    if dir.exists() {
        std::fs::remove_dir_all(&dir).unwrap();
    }
    std::fs::create_dir_all(&dir).unwrap();
    dir
}

#[test]
fn joined_iquv_peak_heap_stays_under_the_frozen_bound() {
    let dir = fresh_dir("snelclean-memory");
    let ms = dir.join("case.ms");
    write_case(&ms, NANT, DUMPS, NCHAN);
    let name = dir.join("g");
    let out = Command::new(env!("CARGO_BIN_EXE_snelclean"))
        .args(["-name", name.to_str().unwrap()])
        .args([
            "-size",
            &SIDE.to_string(),
            &SIDE.to_string(),
            "-scale",
            "2asec",
        ])
        .args([
            "-weight", "briggs", "0", "-niter", "100000", "-mgain", "0.9",
        ])
        .args([
            "-auto-threshold",
            "3",
            "-auto-mask",
            "5",
            "-wgridder-accuracy",
            "1e-4",
        ])
        .args(["-pol", "IQUV", "-join-polarizations"])
        .args(["-channels-out", "4", "-join-channels"])
        .args(["-data-column", "DATA", "-no-update-model-required"])
        // The in-memory path, as measured in phase 1 (-reorder is the default with
        // joined polarisations since research/gemclean-memory3.md).
        .args([
            "-memory-report",
            "-j",
            "2",
            "-no-reorder",
            ms.to_str().unwrap(),
        ])
        .output()
        .unwrap();
    let stdout = String::from_utf8_lossy(&out.stdout);
    assert!(
        out.status.success(),
        "{stdout}{}",
        String::from_utf8_lossy(&out.stderr)
    );
    let report = std::fs::read_to_string(dir.join("g-report.json")).unwrap();
    let (heap, rss) = peaks(&report);
    println!("peak heap {heap} bytes, peak resident {rss:?} bytes");
    assert!(heap > 0, "the binary's allocator does not count");
    assert!(
        heap <= BOUND_BYTES,
        "peak heap {heap} bytes over the frozen bound {BOUND_BYTES} \
         (research/gemclean-memory.md)\n{stdout}"
    );
    std::fs::remove_dir_all(&dir).unwrap();
}

/// The `-reorder` case (research/gemclean-memory2.md): visibilities
/// dominate (24 antennas, 120 dumps, 128 channels, 30 % of the cells
/// weighted, against 128² images), so the band read and the in-memory
/// visibilities that `-reorder` moves to temporary files set the peak.
const REORDER_DUMPS: usize = 120;
const REORDER_NCHAN: usize = 128;
const REORDER_SIDE: usize = 128;

/// The frozen bound on `-reorder`'s peak heap, bytes: 1.2 × the value
/// measured on each platform on 2026-11-16 (research/gemclean-memory2.md,
/// section 6). Windows (`CountingAlloc`, `42ad6c6`): 232,370,794 with
/// `-reorder`, 351,758,344 without. Linux (`HugePageAlloc`, the `tests`
/// workflow's run 43966049067): 282,702,156 with, 402,089,822 without; the
/// Linux bound was added after that run (post hoc). The run without
/// `-reorder` must exceed the bound.
///
/// Post hoc, 2026-12-09 (#439): the tiled reader allocates a read's output
/// once instead of growing it, which lowered both Linux peaks by 93 MB (nash,
/// `HugePageAlloc`: 189,324,422 with `-reorder`, 307,410,591 without, against
/// main's 282,696,742 and 400,782,911), so the run without `-reorder` fell
/// under the old 339,000,000. The Linux bound is now 1.2 × the new value with
/// `-reorder`; Windows passes unchanged.
///
/// Post hoc, 2026-12-10 (#464, research/results/gemclean-mem-464/): the run
/// without `-reorder` rose from 307 to 404-413 MB with #453's read-worker
/// floor, which at `-j 2` reads this case's two chunks (20,000 and 13,120
/// rows) at once instead of one after the other (by design: the floor trades
/// memory for read speed; at head with the floor at 1 the peak is
/// 306,440,135 on nash). With `-reorder` the peak rose from 189 to 220.5 MB
/// with #440 and fell to 121 MB with #447. #464 reads DATA and
/// WEIGHT_SPECTRUM's bytes as `f32` in place of a converted copy. Peaks, main
/// `564d0cc0` -> #464, without / with `-reorder`: nash (`HugePageAlloc`)
/// 404,006,478-410,724,685 / 121,022,041-121,023,044 (two runs; the two
/// chunks overlap differently) -> 353,966,788 / 99,083,931; Windows
/// (`CountingAlloc`) 410,723,750 / 121,022,513 -> 356,063,002 / 110,940,801.
/// Bounds unchanged; the run without `-reorder` still exceeds them.
///
/// Post hoc, 2026-12-11 (#489, research/results/gemclean-floor-489/): the
/// floor's workers read ranges of one chunk instead of a chunk each, so the
/// run without `-reorder` fell to 270,400,942 on Windows (3 of 3 runs),
/// under the old 279,000,000. The Windows bound is now 1.2 × the Windows
/// peak with `-reorder` (58,139,311, #465's one-pass read), as #439 did for
/// Linux; the Linux bound is unchanged (nash peaks in the results note).
const REORDER_BOUND_BYTES: u64 = if cfg!(target_os = "linux") {
    227_000_000
} else {
    70_000_000
};

/// The peak heap of the clean (the phases from the first minor cycle on),
/// from the report's phase list.
fn peak_of_clean(report: &str) -> u64 {
    let from = report
        .find("\"label\": \"cycle 1: minor\"")
        .expect("a first minor cycle");
    peaks(&report[from..]).0
}

/// The heap held at the end of each PSF build phase (`entry N: psf and
/// beam`), in order, from the report's phase list.
fn held_after_builds(report: &str) -> Vec<u64> {
    let mut out = Vec::new();
    let mut from = 0;
    while let Some(i) = report[from..].find("\"label\": \"entry ") {
        let at = from + i;
        let line_end = report[at..].find('}').map_or(report.len(), |j| at + j);
        let phase = &report[at..line_end];
        from = line_end;
        if !phase.contains(": psf and beam\"") {
            continue;
        }
        let key = "\"heap_end_bytes\":";
        let k = phase.find(key).expect("heap_end_bytes") + key.len();
        let digits: String = phase[k..]
            .chars()
            .skip_while(|c| !c.is_ascii_digit())
            .take_while(|c| c.is_ascii_digit())
            .collect();
        out.push(digits.parse().unwrap());
    }
    out
}

/// Run the `-reorder` case: the FITS files' bytes by name, the peak heap and
/// the peak heap of the clean.
fn run_reorder_case(
    dir: &Path,
    ms: &Path,
    tag: &str,
    extra: &[&str],
) -> (Vec<(String, Vec<u8>)>, u64, u64, String) {
    let out_dir = dir.join(tag);
    std::fs::create_dir_all(&out_dir).unwrap();
    let side = REORDER_SIDE.to_string();
    let out = Command::new(env!("CARGO_BIN_EXE_snelclean"))
        .args(["-name", out_dir.join("g").to_str().unwrap()])
        .args(["-size", &side, &side, "-scale", "4asec"])
        .args([
            "-weight", "briggs", "0", "-niter", "100000", "-mgain", "0.9",
        ])
        .args([
            "-auto-threshold",
            "3",
            "-auto-mask",
            "5",
            "-wgridder-accuracy",
            "1e-4",
        ])
        .args(["-pol", "IQUV", "-join-polarizations"])
        .args(["-channels-out", "4", "-join-channels"])
        .args(["-data-column", "DATA", "-no-update-model-required"])
        .args(["-memory-report", "-j", "2"])
        .args(extra)
        .arg(ms)
        .output()
        .unwrap();
    let stdout = String::from_utf8_lossy(&out.stdout);
    assert!(
        out.status.success(),
        "{stdout}{}",
        String::from_utf8_lossy(&out.stderr)
    );
    let report = std::fs::read_to_string(out_dir.join("g-report.json")).unwrap();
    let (heap, _) = peaks(&report);
    let mut files: Vec<(String, Vec<u8>)> = std::fs::read_dir(&out_dir)
        .unwrap()
        .map(|e| e.unwrap().path())
        .filter(|p| p.extension().is_some_and(|x| x == "fits"))
        .map(|p| {
            (
                p.file_name().unwrap().to_string_lossy().into_owned(),
                std::fs::read(&p).unwrap(),
            )
        })
        .collect();
    files.sort();
    let clean = peak_of_clean(&report);
    (files, heap, clean, report)
}

/// The bytes of the report's buffer whose label starts with `label`.
fn buffer(report: &str, label: &str) -> u64 {
    let at = report
        .find(&format!("\"label\": \"{label}"))
        .unwrap_or_else(|| panic!("no buffer {label}"));
    let rest = &report[at..];
    let b = rest.find("\"bytes\": ").expect("bytes") + 9;
    rest[b..]
        .chars()
        .take_while(|c| c.is_ascii_digit())
        .collect::<String>()
        .parse()
        .unwrap()
}

#[test]
fn reorder_keeps_the_bytes_and_lowers_the_peak_heap() {
    let dir = fresh_dir("snelclean-reorder");
    let ms = dir.join("case.ms");
    write_case(&ms, NANT, REORDER_DUMPS, REORDER_NCHAN);
    let tmp = dir.join("tmp");
    std::fs::create_dir_all(&tmp).unwrap();
    let (plain, heap_plain, clean_plain, report_plain) =
        run_reorder_case(&dir, &ms, "plain", &["-no-reorder"]);
    let (reorder, heap_reorder, clean_reorder, report_reorder) = run_reorder_case(
        &dir,
        &ms,
        "reorder",
        &["-reorder", "-temp-dir", tmp.to_str().unwrap()],
    );
    println!(
        "peak heap {heap_plain} bytes without -reorder, {heap_reorder} with;          in the clean {clean_plain} and {clean_reorder}"
    );
    assert!(!plain.is_empty());
    assert!(
        plain == reorder,
        "-reorder changed the FITS files (research/gemclean-memory2.md)"
    );
    let left: Vec<_> = std::fs::read_dir(&tmp).unwrap().collect();
    assert!(left.is_empty(), "-reorder left temporary files: {left:?}");
    assert!(heap_reorder > 0, "the binary's allocator does not count");
    assert!(
        heap_reorder <= REORDER_BOUND_BYTES,
        "-reorder peak heap {heap_reorder} bytes over the frozen bound {REORDER_BOUND_BYTES}"
    );
    assert!(
        heap_plain > REORDER_BOUND_BYTES,
        "the case no longer separates: {heap_plain} bytes without -reorder"
    );
    // With -reorder the whole peak sits in the read's chunk buffers, so the
    // clean (from the first minor cycle on) is checked on its own (post hoc,
    // 2026-11-17): at most 0.75 of the run without -reorder, which in-memory
    // visibilities coming back would exceed.
    assert!(
        clean_reorder * 4 <= clean_plain * 3,
        "-reorder's clean peaks at {clean_reorder} bytes, over 0.75 × {clean_plain}"
    );
    // With the plans parked between residuals (research/iquv-mem.md) the
    // clean holds less again: on Windows 2026-12-04 the -reorder clean peaked
    // at 29,649,148 bytes, against 60,007,282 with main's binary at 850df5c7
    // and 98,148,981 without -reorder, so at most 0.45 of the latter
    // separates the two (0.30 and 0.61).
    assert!(
        clean_reorder * 20 <= clean_plain * 9,
        "-reorder's clean peaks at {clean_reorder} bytes, over 0.45 × {clean_plain}: are the plans parked?"
    );
    // With -reorder the plans' sorted index and the sorted weights wait in
    // the file between residuals (research/iquv-mem.md); without it they are
    // held.
    for label in [
        "measurement: weights (",
        "gridder: sorted visibility index (",
    ] {
        assert_eq!(
            buffer(&report_reorder, label),
            0,
            "{label} held with -reorder"
        );
        assert!(
            buffer(&report_plain, label) > 0,
            "{label} not held without -reorder"
        );
    }
    assert!(buffer(&report_reorder, "gridder: parked in the temporary file") > 0);
    // With -reorder the resyncs read each beam's spectrum from the file
    // (research/iquv-mem2.md); without it the beam holds it.
    assert_eq!(buffer(&report_reorder, "beam: spectrum ("), 0);
    assert!(buffer(&report_reorder, "beam: spectrum in the temporary file") > 0);
    assert!(buffer(&report_plain, "beam: spectrum (") > 0);
    assert_eq!(
        buffer(&report_plain, "beam: spectrum in the temporary file"),
        0
    );
    // Single-precision PSFs: the exteriors are held as f32 either way,
    // (2n − 1)² × 4 bytes per beam.
    let key = "\"label\": \"beam: exterior (";
    let at = report_reorder.find(key).expect("the exteriors' buffer") + key.len();
    let beams: u64 = report_reorder[at..]
        .chars()
        .take_while(|c| c.is_ascii_digit())
        .collect::<String>()
        .parse()
        .unwrap();
    let one = ((2 * REORDER_SIDE - 1) * (2 * REORDER_SIDE - 1) * 4) as u64;
    for report in [&report_reorder, &report_plain] {
        assert_eq!(
            buffer(report, "beam: exterior ("),
            beams * one,
            "the {beams} beam exteriors are not held as f32"
        );
    }
    // With -reorder each beam's exterior waits in the file from its PSF
    // build to the clean (research/iquv-memory.md), so the heap held after
    // the last build has grown by less than the later beams' exteriors since
    // the first. The overall peak above cannot see this: it is the read's
    // chunk buffers (232,364,245 bytes on Windows 2026-12-09, as on
    // 2026-11-16), and at 128² the exteriors are 4 × 260,100 bytes. On
    // Windows 2026-12-09 the growth was 308,352 bytes parked and 1,088,652
    // with the parking reverted, against (4 − 1) × 260,100 = 780,300
    // (post hoc). Counted bytes asked for, so the same on every platform.
    let held = held_after_builds(&report_reorder);
    let growth = held.last().unwrap().saturating_sub(*held.first().unwrap());
    assert!(
        growth < (beams - 1) * one,
        "-reorder: the heap after the PSF builds grew by {growth} bytes, over \
         {} later exteriors of {one}: are the exteriors parked? ({held:?})",
        beams - 1
    );
    // SNELCLEAN_MEMORY_KEEP keeps the case's MS for the identity sweeps
    // (research/gemclean-memory3.md).
    if memory_variable("KEEP").is_some() {
        println!("kept {}", ms.display());
    } else {
        std::fs::remove_dir_all(&dir).unwrap();
    }
}

/// The image-dominated case (research/gemclean-memory3.md): phase 1's
/// visibilities at 512², so the clean's image-sized buffers (models,
/// residuals, working maps, beams and the convolver's row spectra) set its
/// peak. Arms A (one row-spectra buffer for every beam) and B (sparse
/// models) lower it.
const IMAGE_SIDE: usize = 512;

/// The frozen bound on the clean's peak heap (the phases from the first
/// minor cycle on), in n² `f64` images of this case's side, so that it does
/// not depend on the platform's allocator: set between the value with main's
/// joined loop (`7be8c95`'s binary) and the value with arms A and B
/// (research/gemclean-memory3.md, section 6). Measured on Windows
/// (`CountingAlloc`) on 2026-11-17: 105.86 images before (222,012,486 bytes),
/// 84.35 after (176,898,150); a return of the per-beam row spectra alone (3 × 2 images) or
/// of the dense models (16 images) exceeds it. With `-reorder`, so the dirty
/// images do not come back beside the beams at the end.
///
/// Lowered from 89 on 2026-12-05 (research/iquv-mem2.md): with the beam
/// exteriors and residuals held as `f32`, the beam spectra read from the
/// temporary file and the models returned at their touched pixels, the case
/// peaks at 46.20 images (Linux, `HugePageAlloc`, 96,893,522 bytes). The
/// spectra coming back (4 images per beam) or the exteriors as `f64`
/// (2 per beam) exceed 55. Lowered again the same day to 44: with the
/// residuals in a file of their own the case peaks at 38.27 images
/// (80,248,959 bytes); the residuals coming back to the heap (8 images as
/// `f32`) exceed 44.
///
/// Lowered again on 2026-12-27 to 34 (research/iquv-streamed-32.md): the
/// fast sub-minor loop, the default here, holds no working maps, and the case
/// peaks at 29.48 images (Linux, `HugePageAlloc`, 61,820,112 bytes; main
/// `1887024e` 36.76). The maps coming back (16 images) exceed 34.
const IMAGE_BOUND_IMAGES: f64 = 34.0;

/// The snelclean binary under test: this build's, or `SNELCLEAN_MEMORY_BIN`
/// (to measure another build on the same case).
fn snelclean_binary() -> String {
    memory_variable("BIN").unwrap_or_else(|| env!("CARGO_BIN_EXE_snelclean").into())
}

/// `SNELCLEAN_MEMORY_<what>`, else the same under the imager's old name.
fn memory_variable(what: &str) -> Option<String> {
    ["SNELCLEAN", "GEMCLEAN"]
        .iter()
        .find_map(|name| std::env::var(format!("{name}_MEMORY_{what}")).ok())
}

#[test]
fn joined_clean_images_stay_under_the_frozen_bound() {
    let dir = fresh_dir("snelclean-images");
    let ms = dir.join("case.ms");
    write_case(&ms, NANT, DUMPS, NCHAN);
    let side = IMAGE_SIDE.to_string();
    let out = Command::new(snelclean_binary())
        .args(["-name", dir.join("g").to_str().unwrap()])
        .args(["-size", &side, &side, "-scale", "2asec"])
        .args([
            "-weight", "briggs", "0", "-niter", "100000", "-mgain", "0.9",
        ])
        .args([
            "-auto-threshold",
            "3",
            "-auto-mask",
            "5",
            "-wgridder-accuracy",
            "1e-4",
        ])
        .args(["-pol", "IQUV", "-join-polarizations"])
        .args(["-channels-out", "4", "-join-channels"])
        .args(["-data-column", "DATA", "-no-update-model-required"])
        .args([
            "-memory-report",
            "-j",
            "2",
            "-reorder",
            ms.to_str().unwrap(),
        ])
        .output()
        .unwrap();
    let stdout = String::from_utf8_lossy(&out.stdout);
    assert!(
        out.status.success(),
        "{stdout}{}",
        String::from_utf8_lossy(&out.stderr)
    );
    let report = std::fs::read_to_string(dir.join("g-report.json")).unwrap();
    let clean = peak_of_clean(&report);
    let images = clean as f64 / (IMAGE_SIDE * IMAGE_SIDE * 8) as f64;
    println!("clean peak heap {clean} bytes, {images:.2} images of {IMAGE_SIDE}²");
    assert!(clean > 0, "the binary's allocator does not count");
    assert!(
        images <= IMAGE_BOUND_IMAGES,
        "the clean's peak heap is {images:.2} images, over the frozen bound \
         {IMAGE_BOUND_IMAGES} (research/iquv-streamed-32.md)\n{stdout}"
    );
    std::fs::remove_dir_all(&dir).unwrap();
}

/// The bytes of the report buffer `label`.
fn buffer_bytes(report: &str, label: &str) -> u64 {
    let key = format!("\"label\": \"{label}\", \"bytes\": ");
    let i = report
        .find(&key)
        .unwrap_or_else(|| panic!("no buffer {label}"))
        + key.len();
    report[i..]
        .chars()
        .take_while(|c| c.is_ascii_digit())
        .collect::<String>()
        .parse()
        .unwrap()
}

/// A single-image Stokes I run (the self-calibration images, issue #34,
/// research/selfcal-mem-34.md) keeps only the active visibilities and
/// weights through its clean: on the `-reorder` case (30 % of the cells
/// weighted) the measurement's visibilities are at most 0.4 of the read's
/// dense Stokes I visibilities, and its weights at most 0.4 of the dense
/// gridding weights (both 1.0 before, whatever the weights' precision).
#[test]
fn single_image_keeps_only_the_active_visibilities() {
    let dir = fresh_dir("snelclean-single");
    let ms = dir.join("case.ms");
    write_case(&ms, NANT, REORDER_DUMPS, REORDER_NCHAN);
    let side = REORDER_SIDE.to_string();
    let out = Command::new(snelclean_binary())
        .args(["-name", dir.join("g").to_str().unwrap()])
        .args(["-size", &side, &side, "-scale", "4asec"])
        .args([
            "-weight",
            "briggs",
            "0",
            "-niter",
            "100000",
            "-mgain",
            "0.9",
            "-auto-threshold",
            "3",
        ])
        .args(["-data-column", "DATA", "-no-update-model-required"])
        .args(["-memory-report", "-j", "2", ms.to_str().unwrap()])
        .output()
        .unwrap();
    let stdout = String::from_utf8_lossy(&out.stdout);
    assert!(
        out.status.success(),
        "{stdout}{}",
        String::from_utf8_lossy(&out.stderr)
    );
    let report = std::fs::read_to_string(dir.join("g-report.json")).unwrap();
    assert!(
        report.contains("\"buffers\""),
        "the binary's allocator does not count"
    );
    let vis = buffer_bytes(&report, "measurement: visibilities");
    let dense_vis = buffer_bytes(&report, "read: Stokes I visibilities");
    let wgt = buffer_bytes(&report, "measurement: weights");
    let dense_wgt = buffer_bytes(&report, "weights: gridding weights");
    println!("visibilities {vis} of {dense_vis} bytes, weights {wgt} of {dense_wgt}");
    assert!(
        vis * 5 <= dense_vis * 2,
        "the single-image measurement holds {vis} bytes of visibilities, over 0.4 × {dense_vis}"
    );
    assert!(
        wgt * 5 <= dense_wgt * 2,
        "the single-image measurement holds {wgt} bytes of weights, over 0.4 × {dense_wgt}"
    );
    std::fs::remove_dir_all(&dir).unwrap();
}

/// Issue #465: `-reorder` reads every polarisation in one pass. Without
/// joined polarisations and with joined channels, one imaging-weight grid
/// is filled from all four polarisations (WSClean's MF weighting); the pass
/// fills it from the first and the others from the temporary file. The
/// FITS files equal those without `-reorder`.
#[test]
fn reorder_with_a_grid_of_every_polarisation_keeps_the_bytes() {
    let dir = fresh_dir("snelclean-reorder-mf");
    let ms = dir.join("case.ms");
    write_case(&ms, 8, 20, 16);
    let run = |tag: &str, extra: &[&str]| -> Vec<(String, Vec<u8>)> {
        let out_dir = dir.join(tag);
        std::fs::create_dir_all(&out_dir).unwrap();
        let out = Command::new(env!("CARGO_BIN_EXE_snelclean"))
            .args(["-name", out_dir.join("g").to_str().unwrap()])
            .args(["-size", "64", "64", "-scale", "4asec"])
            .args(["-weight", "briggs", "0", "-niter", "200", "-mgain", "0.9"])
            .args(["-pol", "IQUV", "-channels-out", "2", "-join-channels"])
            .args(["-data-column", "DATA", "-no-update-model-required"])
            .args(["-j", "2"])
            .args(extra)
            .arg(&ms)
            .output()
            .unwrap();
        assert!(
            out.status.success(),
            "{}{}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
        let mut files: Vec<(String, Vec<u8>)> = std::fs::read_dir(&out_dir)
            .unwrap()
            .map(|e| e.unwrap().path())
            .filter(|p| p.extension().is_some_and(|x| x == "fits"))
            .map(|p| {
                (
                    p.file_name().unwrap().to_string_lossy().into_owned(),
                    std::fs::read(&p).unwrap(),
                )
            })
            .collect();
        files.sort();
        files
    };
    let tmp = dir.join("tmp");
    std::fs::create_dir_all(&tmp).unwrap();
    let plain = run("plain", &["-no-reorder"]);
    let reorder = run("reorder", &["-reorder", "-temp-dir", tmp.to_str().unwrap()]);
    assert!(plain.len() >= 8, "{} FITS files", plain.len());
    let names = |f: &[(String, Vec<u8>)]| f.iter().map(|x| x.0.clone()).collect::<Vec<_>>();
    assert_eq!(names(&plain), names(&reorder));
    for ((name, a), (_, b)) in plain.iter().zip(&reorder) {
        assert!(a == b, "-reorder changed {name}");
    }
    std::fs::remove_dir_all(&dir).unwrap();
}

/// The frozen bounds on joined Stokes I's peak heap, in n² `f64` images of
/// [`IMAGE_SIDE`]: without and with `-reorder` (research/joined-memory-157.md).
/// Measured on Linux (`HugePageAlloc`) on 2026-12-27: 50.37 and 26.08; main
/// `72c1b796`, which ignored `-reorder` here, 52.37 for both.
const STOKES_I_BOUND_IMAGES: [f64; 2] = [51.4, 30.0];

/// Issue #157: with one polarisation and joined channels, `-reorder` parks the
/// visibilities, plans, beam spectra and PSFs in a temporary file. The FITS files
/// are those without it, no file is left, and either peak stays under its bound.
#[test]
fn joined_stokes_i_reorder_keeps_the_bytes_and_lowers_the_peak_heap() {
    let dir = fresh_dir("snelclean-stokes-i");
    let ms = dir.join("case.ms");
    write_case(&ms, NANT, DUMPS, NCHAN);
    let tmp = dir.join("tmp");
    std::fs::create_dir_all(&tmp).unwrap();
    let side = IMAGE_SIDE.to_string();
    let run = |tag: &str, extra: &[&str]| -> (Vec<(String, Vec<u8>)>, f64) {
        let out_dir = dir.join(tag);
        std::fs::create_dir_all(&out_dir).unwrap();
        let out = Command::new(snelclean_binary())
            .args(["-name", out_dir.join("g").to_str().unwrap()])
            .args(["-size", &side, &side, "-scale", "2asec"])
            .args(["-weight", "briggs", "0", "-niter", "20000", "-mgain", "0.9"])
            .args(["-auto-threshold", "3", "-auto-mask", "5", "-save-masks"])
            .args(["-channels-out", "4", "-join-channels"])
            .args(["-data-column", "DATA", "-no-update-model-required"])
            .args(["-memory-report", "-j", "2"])
            .args(extra)
            .arg(&ms)
            .output()
            .unwrap();
        assert!(
            out.status.success(),
            "{}{}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
        let report = std::fs::read_to_string(out_dir.join("g-report.json")).unwrap();
        let mut files: Vec<(String, Vec<u8>)> = std::fs::read_dir(&out_dir)
            .unwrap()
            .map(|e| e.unwrap().path())
            .filter(|p| p.extension().is_some_and(|x| x == "fits"))
            .map(|p| {
                (
                    p.file_name().unwrap().to_string_lossy().into_owned(),
                    std::fs::read(&p).unwrap(),
                )
            })
            .collect();
        files.sort();
        let images = peak_of_clean(&report) as f64 / (IMAGE_SIDE * IMAGE_SIDE * 8) as f64;
        (files, images)
    };
    let (plain, held) = run("plain", &[]);
    let (reorder, parked) = run("reorder", &["-reorder", "-temp-dir", tmp.to_str().unwrap()]);
    println!("clean peak heap {held:.2} images of {IMAGE_SIDE}², {parked:.2} with -reorder");
    assert!(plain.len() >= 25, "{} FITS files", plain.len());
    let names = |f: &[(String, Vec<u8>)]| f.iter().map(|x| x.0.clone()).collect::<Vec<_>>();
    assert_eq!(names(&plain), names(&reorder));
    for ((name, a), (_, b)) in plain.iter().zip(&reorder) {
        assert!(a == b, "-reorder changed {name}");
    }
    let left: Vec<_> = std::fs::read_dir(&tmp).unwrap().collect();
    assert!(left.is_empty(), "-reorder left temporary files: {left:?}");
    for (images, bound) in [held, parked].into_iter().zip(STOKES_I_BOUND_IMAGES) {
        assert!(images > 0.0, "the binary's allocator does not count");
        assert!(
            images <= bound,
            "the clean's peak heap is {images:.2} images, over the frozen bound {bound}"
        );
    }
    std::fs::remove_dir_all(&dir).unwrap();
}

/// The most `-reorder` may add to a small run's peak heap: the peak moves by
/// about 1 % from run to run with the order the threads work in.
const SMALL_SLACK: f64 = 1.02;

/// On small images and few visibilities `-reorder` holds no more than the run
/// without it: its buffers are no larger than what they read or write. With
/// buffers of 4 MiB the first case needed more than twice the heap.
#[test]
fn joined_stokes_i_reorder_holds_no_more_on_small_images() {
    let dir = fresh_dir("snelclean-small");
    let ms = dir.join("case.ms");
    write_case(&ms, 10, 10, 16);
    for side in ["64", "128"] {
        let peak = |tag: &str| {
            let name = dir.join(format!("{tag}-{side}"));
            let out = Command::new(snelclean_binary())
                .args(["-name", name.to_str().unwrap()])
                .args(["-size", side, side, "-scale", "8asec"])
                .args(["-weight", "briggs", "0", "-niter", "2000", "-mgain", "0.9"])
                .args(["-auto-threshold", "3", "-auto-mask", "5"])
                .args(["-channels-out", "4", "-join-channels"])
                .args(["-data-column", "DATA", "-no-update-model-required"])
                .args(["-memory-report", "-j", "2", tag])
                .arg(&ms)
                .output()
                .unwrap();
            let said = String::from_utf8_lossy(&out.stderr);
            assert!(out.status.success(), "{said}");
            let report = format!("{}-report.json", name.display());
            peaks(&std::fs::read_to_string(report).unwrap()).0
        };
        let (plain, reorder) = (peak("-no-reorder"), peak("-reorder"));
        println!("{side}²: peak heap {plain} bytes, {reorder} with -reorder");
        assert!(plain > 0, "the binary's allocator does not count");
        assert!(
            reorder as f64 <= SMALL_SLACK * plain as f64,
            "{side}²: {reorder} bytes with -reorder, {plain} without"
        );
    }
    std::fs::remove_dir_all(&dir).unwrap();
}

/// Two jobs that clean at the same moment with one file name in `-name` and
/// one `-temp-dir` write what each writes alone. Before, the dirty images and
/// each cycle's residuals went to files named after `-name` only: one job
/// stopped with an error, and the other could finish with the wrong models.
#[test]
fn two_jobs_share_a_temp_dir_without_sharing_files() {
    let dir = fresh_dir("snelclean-two-jobs");
    let ms = dir.join("case.ms");
    write_case(&ms, NANT, DUMPS, NCHAN);
    let side = SIDE.to_string();
    let start = |out: &str, robust: &str, tmp: &str, extra: &[&str]| {
        let (out, tmp) = (dir.join(out), dir.join(tmp));
        std::fs::create_dir_all(&out).unwrap();
        std::fs::create_dir_all(&tmp).unwrap();
        Command::new(env!("CARGO_BIN_EXE_snelclean"))
            .args(["-name", out.join("g").to_str().unwrap()])
            .args(["-size", &side, &side, "-scale", "4asec"])
            .args(["-weight", "briggs", robust, "-niter", "2000"])
            .args(["-mgain", "0.8", "-auto-threshold", "3"])
            .args(["-pol", "IQUV", "-join-polarizations"])
            .args(["-channels-out", "2", "-join-channels"])
            .args(["-data-column", "DATA", "-no-update-model-required"])
            .args(["-j", "2", "-temp-dir", tmp.to_str().unwrap()])
            .args(extra)
            .arg(&ms)
            .stdout(std::process::Stdio::piped())
            .stderr(std::process::Stdio::piped())
            .spawn()
            .unwrap()
    };
    let finish = |job: std::process::Child, out: &str| -> Vec<(String, Vec<u8>)> {
        let done = job.wait_with_output().unwrap();
        assert!(
            done.status.success(),
            "{out}: {}{}",
            String::from_utf8_lossy(&done.stdout),
            String::from_utf8_lossy(&done.stderr)
        );
        let mut files: Vec<(String, Vec<u8>)> = std::fs::read_dir(dir.join(out))
            .unwrap()
            .map(|e| e.unwrap().path())
            .filter(|p| p.extension().is_some_and(|x| x == "fits"))
            .map(|p| {
                (
                    p.file_name().unwrap().to_string_lossy().into_owned(),
                    std::fs::read(&p).unwrap(),
                )
            })
            .collect();
        files.sort();
        files
    };
    for (mode, extra) in [
        ("reorder", &["-reorder"][..]),
        ("memory", &["-no-reorder"][..]),
    ] {
        let name = |job: &str| format!("{mode}-{job}");
        let alone = [("a0", "0"), ("b0", "1")]
            .map(|(job, robust)| finish(start(&name(job), robust, &name(job), extra), &name(job)));
        assert!(alone[0].len() >= 40, "{} FITS files", alone[0].len());
        let shared = name("tmp");
        let a = start(&name("a"), "0", &shared, extra);
        let b = start(&name("b"), "1", &shared, extra);
        for (job, out, want) in [(a, name("a"), &alone[0]), (b, name("b"), &alone[1])] {
            let got = finish(job, &out);
            assert_eq!(got.len(), want.len(), "{out}");
            for ((n, x), (m, y)) in got.iter().zip(want) {
                assert_eq!(n, m);
                assert!(x == y, "{out}: {n} is not what the job writes alone");
            }
        }
        let left: Vec<_> = std::fs::read_dir(dir.join(&shared)).unwrap().collect();
        assert!(left.is_empty(), "{mode} left temporary files: {left:?}");
    }
    std::fs::remove_dir_all(&dir).unwrap();
}

/// Files as a version of the fix for issue #735 named them; it reused such
/// names, and truncated what had them.
const NOT_OURS: [&str; 3] = ["snel-0-0.tmp", "snel-0-1.tmp", "snel-0-2.spill"];

/// A small joined IQUV job in `<dir>`, with `-temp-dir <dir>/tmp`, runs to
/// its end while `others` keeps what it returns, and leaves the files that
/// were in `tmp` as they were.
fn runs_beside<T>(dir: &std::path::Path, others: impl Fn(&std::path::Path) -> T) {
    let ms = dir.join("case.ms");
    write_case(&ms, NANT, DUMPS, NCHAN);
    let tmp = dir.join("tmp");
    std::fs::create_dir_all(&tmp).unwrap();
    let held = others(&tmp);
    let there = |tmp: &std::path::Path| {
        let mut files: Vec<_> = std::fs::read_dir(tmp)
            .unwrap()
            .map(|e| e.unwrap().path())
            // A file in removal can't be read.
            .map(|p| (std::fs::read(&p).unwrap_or_default(), p))
            .collect();
        files.sort();
        files
    };
    let before = there(&tmp);
    let done = Command::new(env!("CARGO_BIN_EXE_snelclean"))
        .args(["-name", dir.join("g").to_str().unwrap()])
        .args(["-size", "64", "64", "-scale", "4asec", "-niter", "100"])
        .args(["-mgain", "0.8", "-pol", "IQUV", "-join-polarizations"])
        .args(["-data-column", "DATA", "-no-update-model-required"])
        .args(["-j", "2", "-temp-dir", tmp.to_str().unwrap()])
        .arg(&ms)
        .output()
        .unwrap();
    let said = String::from_utf8_lossy(&done.stderr);
    assert!(done.status.success(), "{said}");
    assert_eq!(there(&tmp), before);
    drop(held);
    std::fs::remove_dir_all(dir).unwrap();
}

/// Files in `-temp-dir` that are not the job's stay as they were.
#[test]
fn a_job_leaves_files_it_did_not_make_alone() {
    runs_beside(&fresh_dir("snelclean-not-ours"), |tmp| {
        for name in NOT_OURS {
            std::fs::write(tmp.join(name), name).unwrap();
        }
    });
}

/// Also while a reader keeps them open without sharing their removal, as
/// after a job whose files could not be removed.
#[cfg(windows)]
#[test]
fn a_job_runs_beside_files_a_reader_holds() {
    use std::os::windows::fs::OpenOptionsExt;
    runs_beside(&fresh_dir("snelclean-held"), |tmp| {
        NOT_OURS.map(|name| {
            std::fs::write(tmp.join(name), name).unwrap();
            let mut open = std::fs::OpenOptions::new();
            open.read(true).share_mode(1).open(tmp.join(name)).unwrap()
        })
    });
}

/// And while the lock file of another job, in that version, is being removed:
/// Windows then refuses its name with "access denied".
#[cfg(windows)]
#[test]
fn a_job_starts_while_another_ones_file_is_removed() {
    runs_beside(&fresh_dir("snelclean-going"), |tmp| {
        in_removal(&tmp.join("snel-0.lock"))
    });
}

/// The name of `file` in removal until `file` is closed, as while Windows
/// deletes it: `FileDispositionInfo` with `DeleteFile` set.
#[cfg(windows)]
fn in_removal(path: &std::path::Path) -> std::fs::File {
    use std::os::windows::{fs::OpenOptionsExt, io::AsRawHandle};
    unsafe extern "system" {
        fn SetFileInformationByHandle(
            file: *mut std::ffi::c_void,
            class: i32,
            info: *const std::ffi::c_void,
            size: u32,
        ) -> i32;
    }
    std::fs::write(path, b"x").unwrap();
    const DELETE: u32 = 0x0001_0000;
    let mut open = std::fs::OpenOptions::new();
    let file = open.access_mode(DELETE).open(path).unwrap();
    let on = 1u8;
    // SAFETY: an open handle, and one byte of the size given.
    let done =
        unsafe { SetFileInformationByHandle(file.as_raw_handle(), 4, (&raw const on).cast(), 1) };
    assert_ne!(done, 0, "{}", std::io::Error::last_os_error());
    file
}
