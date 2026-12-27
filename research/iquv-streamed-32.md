# GeMClean joined memory: the fast sub-minor loop holds no working maps (#32)

From origin/main `1887024e`, 2026-12-27. Engineering change under AGENTS.md "Claims": no frozen
note; the gate is byte-identical images to main, with the peak memory measured. Earlier passes:
[iquv-mem2.md](iquv-mem2.md), [iquv-memory.md](iquv-memory.md) (the accounting; its section 4 left
the f64 working maps as the largest part no byte-identical change was known for).

## 1. What was dead

The joined minor loop held one `n²` f64 working map per entry (output channel × polarisation), and
updated all of them and the joined map around every component. The lazy loop needs that: it picks
from the joined map and reads the entries' maps at the pick. The fast sub-minor loop
(`-fast-subminor`, since #541 the default for Högbom with `-mgain` or `-minor-to-threshold`) copies
the candidate pixels of every entry at its start, and picks from and subtracts on that copy, with
the whole PSF. From then to the next resync nothing read the maps.

Shown first on main's code: with the maps and the joined map set to NaN once the copy was made, and
no subtraction on them, all 154 outputs of a joined IQUV run were those of main.

Two kinds of resync were dead in that loop too: the one every `-resync-every` components, and the
one before a stop at the threshold. Both refresh the maps, and the copy is not refreshed from them.

## 2. The change

In the joined fast loop (`core/src/gemclean/joined.rs`, `streamed`):

- The candidate pixels are read from the residuals, one image at a time.
- A component is subtracted from the copy only.
- A resync runs only where its result is read: when a stage continues inside the automatic mask, and
  at the end of the cycle. It is a function of the residuals and the components, not of earlier
  resyncs, so leaving out the others changes no bit. It makes each entry's map two rows at a time,
  adds them to the joined map, and keeps the values at the pixels of the automatic mask, where the
  next candidates are.

Unchanged: `-no-fast-subminor`, runs without `-mgain` or `-minor-to-threshold`, multiscale, and
**`-radler-residual`, which does read the maps** (it rebuilds the continued stage's start from
them), so it keeps them. The single-image fast loop, one channel and one polarisation, still
subtracts on its one map; not looked at here.

A mask so dense that its pixels and their indices would take more than whole maps (more than
kc/(kc + 1) of the image, with kc entries) gets whole maps for the continued stage's start, freed
once the candidates are copied. Below that the values are thinned to the candidates in place.

**Counts in `-report.json`.** For these runs `work.pixels_subtracted` is now 0 and `resyncs` counts
0, in the log line too. With `-eager-tiles`, `work.pixels_rescanned` and `work.tile_rescans` are 0
as well, since a step touches no tile. `work.full_scans` drops by the resyncs left out; it stays the
same where the resync at the end of a cycle or stage takes the place of one before a stop at the
threshold. Nothing in
snelkat, its tests or its gates compares them. Research scripts read `resyncs` and `full_scans`
(`compact-subminor-633/step1.py`, `fast-subminor-r3/r3rf.py`, `cpu-430/attrib.py`,
`gemclean-joined-487/glacier/run.py`, `g1_beam_band_analyse.py`): compare these counts only between
runs of the same version.

**`-memory-limit`** has no estimate for joined Högbom runs, with one or several polarisations, so
there was none to lower. The multiscale and single-image estimates describe loops that did not change.

## 3. Tests

- `subminor_loop_reads_no_working_map`: in test builds the joined map is NaN from the first
  component to the next resync and the entries' maps are empty, so code that starts to read either
  fails. The run is compared bit for bit with one that keeps the maps: no mask, a FITS mask, the
  automatic mask, both, a stage that continues before the first component, and cycles taken back
  (`-repeat-lost-cycles`) with and without the automatic mask.
- `tests/test_lost_cycles_joined_32.py`: the simulated case of section 4, with and without `-reorder`.
- `resync_matches_separate_passes`: also the resync that keeps some pixels only.
- `joined_clean_images_stay_under_the_frozen_bound`: 36.76 images on main, 29.48 now; the bound
  goes from 44 to 34.

## 4. Results

**Memory.** Simulated MeerKAT data (`-size 2048 2048 -pol IQUV -join-polarizations -channels-out 8
-join-channels -mgain 0.9 -auto-mask 5 -auto-threshold 3 -niter 20000`, 181,440 rows × 8 channels,
50 point sources, 4 threads, a 4-core container):

| | main `1887024e` | this change |
| --- | ---: | ---: |
| peak resident memory | 2.22 GB | 1.66 GB (0.75 ×) |
| heap, minor cycles | 2.16 GB | 1.31 GB |
| heap, end of the clean | 1.60 GB | 1.60 GB |
| heap, writing the images | 1.58 GB | 1.58 GB |

Joined Stokes I on the same data does not peak lower: 3.13 GB resident before and after. Without
`-reorder`, which is off by default for one polarisation, the end of the clean (3.04 GB of heap)
was already above the minor cycles (2.90 GB). There the change only saves the work.

The peak is no longer in the minor cycles: the end of the clean and the writing set it, so further
cuts have to be made there. #32's reference, WSClean 3.7's 1.40 GB on nash, is of other data and
WSClean does not run in this container, so no ratio to it is given.

**Dense masks.** `-fits-mask` with `-fits-mask-after-auto`, joined Stokes I on the same data
(`-niter 3000`), peak heap in the minor cycles: a mask of every pixel 2.899 GB (main 2.904), one
of 80 % 2.879 GB (main 2.904). Images identical.

**Time** was not measured: the host was shared with test runs. Timing on nash is owed.

**Identity.** Every FITS file and the mask of main and of this change, compared by SHA-256, at
1024² with 8 joined channels:

| Case | Stokes I | joined IQUV |
| --- | --- | --- |
| no mask | same | same |
| automatic mask, continued stage | same | same |
| `-fits-mask`; with `-fits-mask-after-auto` | same | refused by gemclean |
| a mask of every pixel, with `-fits-mask-after-auto` | same | refused by gemclean |
| `-eager-tiles` | same | not run |
| `-start-model` | same | refused by gemclean |
| `-minor-to-threshold` | same | same |
| `-repeat-lost-cycles`, no mask, cycles taken back | same (4) | same (4) |
| `-repeat-lost-cycles`, automatic mask (no cycle was taken back) | same | same |
| `-reorder` the other way from the default | same | same |
| `-no-fast-subminor` | same | same |
| `-radler-residual` | same | same |
| `-multiscale` | same | refused by gemclean |

None of these data sets made `-repeat-lost-cycles` take back a cycle of an auto-masked run. A small
simulation far from the phase centre does (`tests/test_lost_cycles_joined_32.py`: three polarised
sources, 128², two output channels, `-mgain 0.95 -nmiter 100`). Run as a script it compares two
builds. Main `bd71a813` against this change with #157's on top, with and without `-reorder`:

| cycles taken back | Stokes I | IQUV |
| --- | ---: | ---: |
| no mask | 5 of 35 | 3 of 26 |
| `-abs-auto-mask 0.1` | 8 of 98 | 7 of 63 |

FITS files, masks (saved for Stokes I), kept and rejected cycles are the same in all eight pairs.
