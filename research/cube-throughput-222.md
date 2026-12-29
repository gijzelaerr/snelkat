# Line-cube throughput against WSClean 3.8 (#222)

Plan, written 2026-12-27 before any run on nash. Candidate S2 of
[spectral-line-scope.md](spectral-line-scope.md) section 7. It runs after #157 is settled. Runner:
[results/cube-222/cube222.py](results/cube-222/cube222.py). This is a measurement: no code and no default changes.

## 1. Question

How many line channels per core-hour, and how much peak memory, do snelkat's `line image` and
WSClean 3.8 need for the same cube at equal per-channel rms?

**What to expect: snelkat is slower in job C.** Gate L-1's row L8 (nash, 94 channels, 2048 x 2048, dirty and
PSF, `-j 8`, shared host, so not a timing claim) took snelkat 480 and 634 s and 7-8 GB, and WSClean 252 to
260 s and 0.35 GB. Main has changed since then: a dirty run
no longer makes a double-size PSF ([dirty-psf-222.md](dirty-psf-222.md)), which changes job D most.

## 2. Input

The MS of that gate (its row L8), `l6n-rang.ms`, is gone from nash, so `setup` makes it again with the recipe
of 14 December ([run.sh](results/l1-line-gate/run.sh), [rerun.sh](results/l1-line-gate/rerun.sh)), all with
`snel line`:

1. `regrid` to 96 channels from 1351.6064453125 MHz in the MS's own frame, which picks channels 296-391;
2. `subtract` (CORRECTED_DATA - MODEL_DATA) and `uvcontsub --fitspw 0:0~36;46~95 --fitorder 1`;
3. `regrid` to 94 barycentric channels of 1.671875 MHz from 1353.2783203125 MHz, nearest.

CASA's `mstransform` made step 1 then. The gate also ran a version of 14 December, so the new MS need not be equal
in every bit. Both tools read the same file, so the comparison does not depend on that.

**Source**: `~/rang-data/outputs/dev-img-eso-src/eso137-lband-B.ms` (73 GB), the gate's own source: the ESO 137-006
field after self-calibration, scans 9-11, 512 channels, with CORRECTED_DATA and MODEL_DATA. It is only read.

The cut needs about 13 GB until `setup` ends and the input stays at about 7 GB (from 1.05 million rows, 96 or 94
channels and 4 correlations). December's steps took 9 min together.

**If it is gone**, `SOURCE222` may name any self-calibrated MS with those columns, with the grid given in
`CUT222`, `CUTSTART222`, `WIDTH222`, `START222` and `FITSPW222`. A simulated cube is the last choice: it settles time and
memory for its number of rows, but not the CLEAN work on real residuals, so job C would then be reported apart.

The channels are 64 times wider than a 32k line mode's. Time per channel follows rows and image size, not channel
width, so this is fair for the comparison. It is about an hour's data: on a full track gridding weighs more.

## 3. Jobs, tools and settings

Both jobs: 1800 x 1800 pixels of 2 arcsec, Briggs 0, Stokes I, every channel alone.

| Job | What | Both tools | WSClean also |
| --- | --- | --- | --- |
| D | dirty cube and PSFs | `-niter 0 -wgridder-accuracy 1e-6` | `-no-min-grid-resolution -make-psf` |
| C | cleaned cube, the pipeline's `line.cube` defaults (CARACal 1.2.2's) | `-niter 1000000 -gain 0.1 -mgain 1 -auto-mask 10 -auto-threshold 0.5`, default accuracy | - |

- **snelkat**: the CI wheel of main at the time (commit and SHA-256 recorded), in a venv in the run root.
- **WSClean**: 3.8, the native nash build of [g7-nash.md](g7-nash.md) 10.3, `-gridder wgridder`.
- **Both are tuned**, because section 10.1 of g7-nash found that an untuned WSClean is not a fair one. At `-j 16`
  each setting runs once per job:
  - WSClean: default (T0), temporary files in memory (T4), T4 with `-in-memory` (T4m), `-no-reorder` (T3),
    `-parallel-reordering 16` (T1), `-parallel-gridding 4` (T2).
  - snelkat: 16 channels per process (the default), 4, 47 and 94.
- A tool's fastest setting is used if it is at least 2 % faster than its default and its products equal the
  default's by section 4. Otherwise the default is used. Every setting's time and memory is reported.

## 4. Equal products

- Every channel's plane must be there from both tools, and finite. Otherwise the job is undecided.
- **A plane is matched by its frequency**, not by its number: the header's CRVAL3 must be the input's own CHAN_FREQ for its place, within
  1 % of a channel, in every file of both tools. Otherwise the job is undecided.
- **A channel without data** is one whose PSF is zero. December's cube has one. WSClean fills its other planes with NaN there and snelkat
  with zeros; such a channel is left out if both tools have it empty, and `score.json` lists it. If only one has, the
  products are not equal.
- **D:** every channel's dirty image and PSF differ by at most 3e-7 of their peak (gate L-1's L8 rule).
- **C:** in every channel the rms of snelkat's residual (root mean square, so an offset counts) is within 2 % of WSClean's, and
  the same channels are empty. If all are empty in both, there is nothing to compare and the job is undecided.
  The rms of the difference of the restored images, over the residual rms, is reported and not gated.
- If a job fails its rule, its times are reported, and its verdict is undecided.

The first pair of each job and `-j` is scored.

## 5. Runs and reading

- After the search: `-j 16`, three pairs of D and three of C; then `-j 1`, three pairs of C and three of D. The two tools
  alternate, and the order turns round each pair.
- g7-nash's method: one exclusive hold, 16 cores of node 1 (or one) with that node's memory, input and program
  read in full before each run, nice 19. A run counts when it ends with rc 0, makes 94 planes and has at most
  4 neighbour cores on average. A run on a busy host is repeated at most twice; a failed run is not.
- Measures: channels per core-hour = planes x 3600 / (wall x j); wall; CPU of all processes; peak memory, summed
  over the processes, with WSClean's files in `/dev/shm` added.
- Per job and `-j`: the median and range of the ratios per pair. "Faster" only when the two ranges of wall time do
  not overlap over three pairs, otherwise "level".
- **"Undecided"**, never "faster" or "level": a job at one `-j` with fewer than three valid pairs, with products that are
  missing, not finite or not equal, or with a measure that is missing or not finite; and every job if the input's hashes changed
  or were not recorded. Such a job stays in the table. One undecided job leaves S2 undecided.
- **What follows.** S2 may be claimed as a gain only if snelkat is faster in both jobs at both `-j` with
  equal products. If not, the result is recorded as a limit, and section 7's lead is the next step.

## 6. Needs on nash

- 16 cores of node 1, the whole host held (exclusive).
- Memory: up to about 60 GB for the 94-channel setting (from 8 GB for 16 channels); the others under 10 GB.
- Disk: 60 GB at the peak (estimate: the input 7 GB and its cut 13 GB, later the search's kept planes, about 50 GB). The runner checks
  the quota first and deletes its own planes as it goes; the receipts are a few MB.
- Time: an estimate from the gate's 250-630 s at `-j 8`: search 1.5 h, `-j 16` pairs 1 h, `-j 1` pairs 4 to 8 h.
  **About 7 to 11 h exclusive**, plus about 25 min shared for `setup` and `smoke`.

```
export ROOT222=~/rang-data/outputs/<date>-cube-222     # venv/ with the wheel goes in here
heavy_lock.py run --slots 4 --mem 16 -- $ROOT222/venv/bin/python cube222.py setup
heavy_lock.py run --slots 16 --mem 64 -- $ROOT222/venv/bin/python cube222.py smoke   # must end SMOKE OK
heavy_lock.py run -- nice -n 19 ionice -c3 $ROOT222/venv/bin/python cube222.py all
```

At `-j 1` neither tool may start more threads, so WSClean's `-parallel-gridding` and `-parallel-reordering` are taken out
there if the search chose them.

`table.md`, `choice.json`, `score.json`, `input.json` and every `result.json` and `cmd.txt` are the receipts.

## 7. Before freezing: the test in the cloud container

The whole runner ran there on a simulated MS (6 channels, 1024 x 1024, 181,440 rows, 4 shared cores,
WSClean 3.7, so no `-in-memory`). Equal products: D to 1.8e-7, C's rms ratio 0.993-0.995 (the bound of
section 4 was 1 % before this and was set to 2 % after it). The times are no claim, but snelkat used 2.1 to 2.7
times WSClean's CPU and 5 to 8 times its memory, the direction section 1 expects.

In those runs snelkat still made the double-size PSF in job D. [dirty-psf-222.md](dirty-psf-222.md) has the change
that followed. `setup` was run on a simulated MS with the same steps.

## 8. Why small dirty images differ more: aliases of sources outside the image

Added 2026-12-28, before the run on nash. The limits of section 4 are unchanged. A test in the cloud container with an emptied channel, at
512 x 512, missed D's limit: 7.5e-7 of the peak against 3e-7. The 1024 x 1024 test gave 1.8e-7.

**Cause: the error of both gridders at the accuracy asked for (1e-6), on bright sources outside the small image.** It is not a fault of
one tool. A gridder works on a grid somewhat larger than the image, `N` pixels wide. A source outside the image comes back
faintly, `N` pixels from its true place. The kernel damps that alias to about the accuracy times the source's flux. The limit is
set against the peak *inside* the image, so it is missed when a source outside is much brighter than that peak. The evidence, one
channel of the simulated field ([`alias.py`](results/cube-222/alias.py), [record](results/cube-222/alias.json)):

- **Place.** At 512 pixels the largest errors lie on the column or row of two sources outside the image, 0.60 and 0.47 Jy, where the
  image's own peak is 0.059 Jy. Both give the same `N`: 900 for snelkat. WSClean's is 924. The tools choose different grids, so
  their aliases fall in different places and do not cancel.
- **Size.** A 1 Jy source alone at the first place gives 7.0e-8 Jy (snelkat) and 3.9e-8 Jy (WSClean). Times 0.60 that is what the
  whole field shows, 4.1e-8 and 2.2e-8 Jy.
- **Without the outside sources**, taken from the visibilities, both errors fall to 1.2e-7 of the peak, about the rounding of the FITS
  file's `f32`.
- **Accuracy.** Both tools go to the same image: at 1e-7 their errors are at most 1.1e-7 of the peak at 512, 768 and 1024 pixels.
- **Reference.** Direct sums over the visibilities at eight pixels agree with the 1e-10 run to 2e-8 of the peak.
- **Why not at 1024 pixels:** the grid is larger, and the aliases of all this field's sources fall outside the image.

Ruled out: the weights and the padding (the same in both tools, which agree at 1e-7), single precision (snelkat grids in double at
1e-6), and the emptied channel (the unflagged data give the same).

**For job D on nash** this is not expected to matter, but it is not excluded. At 1800 pixels a test source 1500 pixels out had its alias
about 2353 pixels away in both tools, at 7.3e-8 of its flux. Only sources more than about 0.8 degree from the centre can alias into that image, and to
use up the limit alone one must appear about four times brighter than the image's peak. The primary beam and the
continuum subtraction make that unlikely; December's cube of the same data gave 2.4e-7. If D does miss its limit, look first whether the largest
difference is one compact spot, `N` pixels from a bright source.

## 9. Result (2026-12-28/29, nash, measured)

Run root `~/rang-data/outputs/20261229-cube222` (kept), build main `864b3b1a` (`wheel-222-864b3b1a`), WSClean 3.8 native.
Full table: `results/cube-222/receipts/table.md`; scores `score.json`, the batch choice `choice.json`. **S2: undecided.**

| job | -j | reading | wall snelkat/WSClean, per pair |
| --- | --- | --- | --- |
| D (dirty cube) | 16 | snelkat faster | 0.991 [0.985-0.994]; CPU 1.094, memory 7.9x |
| D | 1 | WSClean faster | 1.126 [1.120-1.126]; memory 7.2x |
| C (cleaned cube) | 16 | undecided: products not equal | 1.582; CPU 4.2x, memory 17x |
| C | 1 | undecided: products not equal | 4.330; memory 16x |

Job C's products are not equal under section 4: snelkat's residual RMS is 0.64-0.87 of WSClean's in every channel with data
(median 0.75; channel 40 empty in both). On channel 0, rerun alone, the two tools agree in the first major iteration (sigma
1.2688 mJy, stop 634 µJy) and part in the second: snelkat stops at 397 µJy, WSClean at 486 µJy. Recorded as: **snelkat cleans
deeper in the second major iteration; cause under investigation** (commands and logs: `results/cube-222/diag-c/` on branch
`claude/222-diag-c`). The 130 extra components on that channel do not by themselves explain the 4x CPU; that stays open too.
Job C is run again only once the cause is known, with no change to limits or products.
