# GeMClean joined Stokes I memory: the end of the clean, and `-reorder` (#157)

On top of [iquv-streamed-32.md](iquv-streamed-32.md), first on main `72c1b796`, moved to `bd71a813`
and the temporary files of #735, 2026-12-27. Engineering change under
AGENTS.md "Claims": no frozen note; the gate is byte-identical images to main, with the peak
memory measured. Earlier step: [imaging-profile-157.md](imaging-profile-157.md) (f32 shape spectra).

## 1. What was held at the peak

Joined Stokes I on simulated MeerKAT data (`-size 2048 2048 -channels-out 8 -join-channels -mgain 0.9
-auto-mask 5 -auto-threshold 3 -niter 3000`, 181,440 rows × 8 channels, 4 threads, a 4-core
container) peaks at the end of the clean, 3.04 GB of heap. Of that:

- 1.07 GB: the beams' 2n PSF spectra. The resyncs read them, one channel at a time.
- 0.54 GB: the beams' f32 exteriors. The minor loop reads them.
- 0.27 GB: the `n²` PSF crops as f64. Only the writing at the end reads them.
- About 0.2 GB of growth when the clean returned its f32 images as f64, beside all of the above.

The beams and visibilities were held until the last image was written, though nothing read them after
the clean. The polarisation path already avoids all of this ([iquv-mem2.md](iquv-mem2.md),
[iquv-memory.md](iquv-memory.md)); the path of one polarisation had not followed.

## 2. The change (`core/src/gemclean/cli.rs`)

Always, for every run of one polarisation with several output channels:

- The PSF crops, dirty images, models and residuals are held in the smallest form that keeps their
  bits (`narrow::Image`), and widened one channel at a time to be written.

And for the joined Högbom clean:

- The beams, plans and visibilities are dropped when the clean ends, before the writing.
- **`-reorder` now acts there.** As with several polarisations, the visibilities, plans, PSF spectra
  and PSF crops wait in a temporary file while they are not used, the exteriors from their PSF build to
  the clean, and the dirty images stay in their spill file. One w-plane's grid is held
  at a time while the PSFs are gridded.

`-reorder` stays **off by default** with one polarisation: it trades memory for file reads and writes,
and that cost is not measured yet. The read itself stays in memory. With `-multiscale`, separate
channels, `-replay` or one image it is still ignored, with a warning.

## 3. Results

**Memory**, the run of section 1:

| | main `72c1b796` | this change | with `-reorder` |
| --- | ---: | ---: | ---: |
| peak resident memory | 3.13 GB | 2.83 GB (0.90 ×) | 1.24 GB (0.40 ×) |
| heap, PSFs and beams | 2.63 GB | 2.51 GB | 0.65 GB |
| heap, minor cycles | 2.90 GB | 2.72 GB | 1.18 GB |
| heap, end of the clean | 3.04 GB | 2.71 GB | 1.18 GB |
| heap, writing the images | 3.03 GB | 2.35 GB | 0.94 GB |

"This change" includes #32's.

**Small images.** The first form of this change needed more heap than main with `-reorder` on small images (review,
2026-12-28), because each read and write of the temporary files used a 4 MiB buffer whatever its size. The buffers are now
as large as the data, 4 MiB at most, and the dirty images are read back without one. Peak heap in MB, 4 channels,
automatic mask, two small simulated sets, against main `864b3b1a` on 2026-12-28 (largest of 3 runs for 64² and 128²):

| size | main | this change | with `-reorder` | `-reorder`, first form |
| --- | ---: | ---: | ---: | ---: |
| 48² | 2.00 | 1.96 | 1.22 | |
| 64² | 2.47 | 2.39 | 1.62 | 5.44 |
| 96² | 5.06 | 5.06 | 2.98 | |
| 128² | 7.72 | 7.34 | 4.57 | 7.58 |
| 200² | 17.86 | 17.22 | 9.87 | |
| 256² | 26.55 | 25.84 | 14.32 | 15.34 |

**Time** was not measured: the container was shared with other runs. Timing on nash, with and
without `-reorder`, is owed before anyone proposes it as a default.

**Disk with `-reorder`.** The earlier formula (12 B per row, channel and polarisation read, 8 B per weighted
visibility) left out everything the size of an image, and the gridder's plan. Largest sum of the temporary
files, polled every 5 ms, single precision, 64,512 values read; `n²` is one image's pixels:

| run | measured | per output channel |
| --- | ---: | ---: |
| Stokes I, 4 channels, 512² | 70.9 MB | 67.6 B × n² |
| Stokes I, 4 channels, 1024² | 285.9 MB | 68.2 B × n² |
| Stokes I, 4 channels, 2048² | 1,133 MB | 67.5 B × n² |
| IQUV, 4 channels, 1024² | 466.6 MB | 111.2 B × n² |

Per output channel that is 32 B for the beam's spectrum, 16 B for its exterior, 4 B for the PSF (one
polarisation only), and per polarisation 8 B for the dirty image and twice 4 B for the residuals, since two
cycles' files exist at once. That sums to 68 and 112. On data with 1.45 million visibilities, 2 and 8 output
channels, the rest was 24 B per weighted visibility (its value, weight, order and index) and 24 B per row and
channel. The help text now gives all of it.

**Identity.** Every FITS file and mask of main and of this change, compared by SHA-256, at 1024²
with 8 channels:

| Stokes I case, with and without `-reorder` | |
| --- | --- |
| no mask; automatic mask with a continued stage; `-fits-mask`; with `-fits-mask-after-auto`; a mask of every pixel | same |
| `-start-model`; the same with `-save-masks`; `-save-masks` | same |
| `-repeat-lost-cycles`, no mask and automatic mask | same |
| `-minor-to-threshold`; `-radler-residual`; `-no-fast-subminor`; `-eager-tiles` | same |
| `-fit-spectral-pol 2`; `-double`; `-no-plan-reuse`; `-no-wgridding`; `-niter 0` | same |
| separate channels and `-multiscale` (`-reorder` ignored) | same |

The table was made against `72c1b796`. After the move to `bd71a813` and an earlier form of #735's fix, 12 cases were run
again against `bd71a813`, Stokes I also with `-reorder`: no mask, automatic mask, `-fits-mask`,
`-start-model`, `-double`, `-save-masks`, `-radler-residual`, separate channels, `-multiscale`, and joined
IQUV without a mask, with the automatic mask and with `-no-reorder`. All are the same, and so are the eight
runs of `tests/test_lost_cycles_joined_32.py`. Two Stokes I jobs at once with one file name and one
`-temp-dir` gave the files of each alone in 8 of 8 pairs.

Joined IQUV, whose path did not change here, was compared without a mask and with the automatic mask: same.

## 4. What is left

With `-reorder` the peak is 1.18 GB of heap, level from the minor cycles to the end of the clean. The exteriors are its
largest known part, 0.54 GB. The rest was not broken down. Without `-reorder` the PSF spectra stay the largest part.

The issue's other ideas, f32 working maps and half exteriors, were left out. The working maps are gone from
this loop since #32. Half exteriors (the PSF is symmetric) could save at most 0.27 GB of the
0.54 GB, and only if the two halves have the same bits; not checked.

## 5. Tests

- `joined_stokes_i_reorder_keeps_the_bytes_and_lowers_the_peak_heap`: the same FITS files with and
  without `-reorder`, masks included, no temporary file left, and a bound on either peak.
- `joined_stokes_i_reorder_holds_no_more_on_small_images`: at 64² and 128² the peak heap with `-reorder` is no larger
  than without it.
- `reorder_and_temp_dir_warn_where_they_do_not_act`: where `-reorder` acts and where it warns, `-replay` and
  `-predict` included.

## 6. Review of v5 (2026-12-28)

Codex reviewed v5 (`0f9aaf75b`, `c6a2e6eab`) on glacier (Windows, `-j 2`, three repeats, peak heap):
- Both earlier failures are fixed, and all 64 standard cases pass.
- All 11,808 product comparisons over three matrices are byte-identical with `1ce04885e`.
- `-double` runs grow by a few bytes, reproducibly and with zero spread over five repeats. PSF entries go from
  24 to 56 bytes. Joined `-double -no-reorder` adds 64 bytes for two channels and 128 for four, and multiscale
  adds 48 to 120 bytes.

The strict no-regression rule would reject that. The coordinator's reading (2026-12-28) is that growth of 24 to
128 bytes isn't a regression that matters next to savings of megabytes: the rule is there for memory a user can
notice. The change goes ahead with these figures recorded.

Peak heap in MB, glacier, 200 iterations at size 512, before → after:

| Case | Before | After |
|---|---|---|
| I | 70.88 | 68.78 |
| I -reorder | 70.88 | 45.74 |
| IQUV | 111.03 | 111.03 |
| IQUV -reorder | 69.12 | 69.12 |

The full table is in the review's hand-back. No nash memory figures yet. A separate, older bug turned up in the
same review (`convolver_body.rs:95` panics on a parked spectrum that can't be read back): issue #745.

## Measured on nash, main 3e3cedac3 against 72c1b796 (2026-12-29)

Exclusive, -j 16, 3 rounds on dev-img-3k (research/results/pairs-32-157/README.md): Stokes I wall 0.985, RSS 0.980; IQUV wall 0.982, RSS 0.971; `-reorder` RSS 0.954 at wall 1.147. A cut, not a full-size claim.
