# Why snelkat cleans deeper than WSClean in job C of #222

2026-12-29, cloud. Follows [cube-throughput-222.md](cube-throughput-222.md), whose limits and verdict are untouched. Nothing in
snelkat is changed here. **Read this as an explanation found after the result, not as a frozen test.** Corrected the same day after
Codex's review; section 8 lists what changed.

## Outcome

- **Cause: `-mgain 1` means different things in the two tools.** WSClean then grids the data once and never goes back to it. Its manual
  says so ([Basic cleaning](https://wsclean.readthedocs.io/en/latest/basic_cleaning.html)): "When -mgain is not given, or when it is set
  to 1, WSClean will never go back to the visibilities", which "limits the accuracy of the image". Its log still counts two major
  iterations. snelkat predicts the model and grids the residual again in each.
- **The noise estimate and the threshold rule are not what differs.** They are applied to different residual images. With `-mgain 0.99999`,
  WSClean goes back to the data, and its second sigma is then within 1.3 % of snelkat's in all eight simulated fields.
- **It holds on the real data, on the one channel tried** (channel 0 of the ESO cube, nash): with that one option changed, the residual rms
  of the two tools agrees to 0.11 %, as predicted before the run (section 6). The other 93 channels were not run this way.
- **snelkat's image is closer to the truth** in all eight simulated fields: the rms error is 0.26 to 0.99 of WSClean's at `-mgain 1`, and
  within 1.4 % of WSClean's at 0.99999.
- **The extra time at one thread has two parts** (simulated cube): more than half is the stage that makes the PSFs and beams, where
  snelkat's PSF has twice the image size, and over a third is the CLEAN itself, which goes back to the data. This split was not measured on nash.

## 1. How it was measured

WSClean 3.8 (tag `v3.8`, `-gridder wgridder`) as a black box: its manual, its options and its logs. Its source was built but not read
for this. The older note [g4-masks.md](g4-masks.md) describes WSClean 3.7's mask stages from its source; it was seen during this work
and nothing here rests on it. snelkat is main 3e3cedac3. Both ran job C's options: 1800 x 1800 pixels of 2 arcsec, Briggs 0, `-niter 1000000
-gain 0.1 -mgain 1 -auto-mask 10 -auto-threshold 0.5`.

The data are simulated: 64 MeerKAT antennas, one hour, one 1.67 MHz channel at 1.3 GHz, 227,808 rows, 1,500 off-pixel points
in the image, plus what the table says. The two draws of the sky hold 4.205 Jy (seed 1) and 3.731 Jy (seed 2) in points. Scripts and full output: [`results/mgain1-222/`](results/mgain1-222/).

## 2. The second sigma, field by field

Sigma of the second major iteration, and the rms (an offset counts) of restored image - true sky, in mJy. The true sky is convolved with
each image's own restoring beam; the two tools' beams agree in every pair to the digits WSClean logs (11.96 x 6.43 arcsec).

| Field | WSClean, mgain 1 | WSClean, 0.99999 | snelkat, mgain 1 | error: WSClean 1 | WSClean 0.99999 | snelkat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E: points and 3.25 Jy of tailed galaxies | 1.730 | 0.699 | 0.704 | 1.861 | 0.765 | 0.769 |
| E2: the same, another sky (seed 2) | 1.360 | 0.611 | 0.611 | 1.445 | 0.673 | 0.673 |
| P: points only | 1.610 | 0.429 | 0.430 | 1.753 | 0.449 | 0.450 |
| F: E without a w-term | 1.490 | 0.710 | 0.703 | 1.719 | 0.775 | 0.769 |
| C: E with 3 % gain errors | 1.740 | 0.720 | 0.720 | 1.868 | 0.783 | 0.784 |
| O: P with 0.5 Jy outside the image | 1.750 | 0.783 | 0.792 | 1.869 | 0.791 | 0.801 |
| M: a fifth of the points, 0.54 Jy extended, 5x the noise | 0.776 | 0.702 | 0.702 | 0.777 | 0.700 | 0.700 |
| L: almost only noise (0.19 Jy in all, 2x the noise) | 0.278 | 0.276 | 0.276 | 0.277 | 0.275 | 0.275 |

The first sigmas agree to the three digits WSClean logs, within 0.2 %. The gap shrinks as the sky gets fainter against the noise. This is why
the container test of section 7 of the plan saw only 0.993-0.995, and it is in keeping with 0.64-0.87 on the ESO field.

For the 30 brightest points inside the image, the median ratio of the restored to the true convolved sky, at the nearest pixel, is 0.99 to
1.02 in every run. Its scatter at `-mgain 1` is 1.03 (field L) to 3.27 (field P) times as large in WSClean as in snelkat.

## 3. What is wrong with a residual that never went back to the data

The direct test keeps the components, the weights and the mask the same: take WSClean's own model from its `-mgain 1` run, predict it, subtract
it from the data and grid again. The difference from the residual WSClean wrote is the error of that residual. In mJy; the 3600 pixel
images are read on their inner 1800 pixels, where the PSF reaches from every source to every pixel:

| Field, image | rms as written | rms gridded again | rms of the difference |
| --- | ---: | ---: | ---: |
| F (no w-term), 3600 pixels | 0.8190 | 0.8190 | 0.0008 |
| F (no w-term), 1800 pixels | 1.7992 | 0.9412 | 1.5288 |
| E (w-term), 3600 pixels | 1.4235 | 0.8087 | 1.1548 |
| E (w-term), 1800 pixels | 1.9331 | 0.9280 | 1.6834 |

- **Without a w-term and with a PSF that reaches everywhere, the error vanishes.** So these two things make it, and each does so alone:
- **The PSF stops at the image's size** (F at 1800): a source near one edge keeps its sidelobes near the other.
- **The PSF changes over the field with the w-term** (E at 3600): one PSF subtracted everywhere leaves an error.

So WSClean's residual still holds sidelobes of sources that are already in its model. The second threshold, 0.5 sigma, is then higher, and it
stops earlier. Rows of different image size are not to be compared with each other: the size also changes the Briggs weights and the mask.

## 4. Which option does it, and what else it touches

One option changed at a time on field E, second sigma WSClean / snelkat in mJy:

| Change | WSClean | snelkat |
| --- | ---: | ---: |
| `-mgain 0.95` | 0.731 | 0.732 |
| `-mgain 0.8` (five iterations; the last) | 0.446 | 0.446 |
| `-auto-mask 5` | 1.660 | 0.501 |
| `-auto-threshold 1.5`, `3` | 1.730, 1.720 | 0.705, 0.710 |
| `-auto-mask-nmiter 1`, `4` | 1.730 | 0.704 |
| `-major-iteration-mode single` | 1.710 | 0.777 |
| self-calibration: `-mgain 0.9 -auto-mask 5 -auto-threshold 3` (the last) | 0.362 | 0.362 |
| `-multiscale`, mgain 1 / 0.9 (the last) | 1.320 / 0.284 | 0.484 / 0.286 |
| two joined channels, mgain 1 / 0.9 (the last) | 1.550 / 0.447 | 0.620 / 0.447 |

- **At `-mgain 1` every setting in the table differs**: single channels, two joined channels and multiscale.
- **At the values below 1 that were tried (0.99999, 0.95, 0.9, 0.8), with an automatic mask, the sigmas agree** within 1.3 % at every
  iteration. That includes one set of self-calibration options in CARACal's style (0.9). Other settings were not tried.
- The multiscale runs of snelkat ended on their cycle budget (`-auto-mask-nmiter`), not on the threshold.
- In snelkat, `line.cube.mgain` is 1.0 by default (CARACal's value), so line cubes are where users meet it.
- **A separate difference, not this one:** without a mask, snelkat measures sigma again and cleans on until it settles (tried at `-mgain` 1 and 0.9)
  (30,550 components against about 12,800 at 0.9 and 3 sigma; image error 0.151 against 0.208 mJy here, for 6 times the CPU). That is a different
  rule, with clean bias as its known risk. At `-mgain 1` the unmasked snelkat run stopped at its limit of 20 major cycles, not at the threshold.

## 5. Where the time goes at one thread

Eight channels, 453,600 rows, `-j 1`, three alternating runs on a shared container. It shows where the time goes and is **no speed claim**. At
one thread CPU and wall time are within 2 % of each other, and both tools' stage timers are wall time.

| Seconds, mean of three | WSClean, mgain 1 | WSClean, 0.99999 | snelkat |
| --- | ---: | ---: | ---: |
| whole run, wall (range) | 17.5 (17.1-17.9) | 33.4 (33.0-33.7) | 51.5 (50.5-52.9) |
| whole run, CPU | 17.6 | 33.6 | 51.3 |
| CLEAN: first image, minor loops, predicting and gridding | 9.7 | 25.7 | 22.3 |
| PSFs (snelkat: also plans, beams and compaction) | 4.6 | 4.5 | 23.2 |
| the rest | 3.2 | 3.2 | 6.0 |

WSClean's CLEAN is its `invert`, `predict` and `deconvolution` jobs; snelkat's is the sum of the channels' `run.seconds`.

snelkat takes 34 s more than WSClean at `-mgain 1` here (2.9 times; nash had 4.33 on the real cube):

- **18.6 s, 55 %: the stage of the PSFs and beams.** It holds more than WSClean's PSF timer does. The PSF alone was timed in a one-channel run of the
  same data: 2.51 s, of a stage that takes 2.9 s per channel in the cube. So **about 20 s of the 23 s is the PSF itself (an estimate)**. snelkat grids it at
  twice the image size, 3600 x 3600, with the w-term, so that its minor loop subtracts sidelobes at every offset.
- **12.6 s, 37 %: the CLEAN.** WSClean's own CLEAN grows by 16.0 s when it goes back to the data, and is then no faster than snelkat's.
- **2.8 s, 8 %: the rest**, not taken apart further. Writing takes 3.9 s in snelkat.

The extra components cost almost nothing: the minor loops of all eight channels take 0.5 s. So 130 more components are not the reason. This is
one image size and row count; on nash neither the split nor the share of the PSF was measured.

## 6. Check on the real data

Written before the run, on channel 0 of the ESO cube with job C's options and WSClean at `-mgain 0.99999`: the second sigma would be 0.794 mJy
within 2 %, and the residual rms within 2 % of snelkat's.

**Both held** (nash, 2026-12-29, run by glacier; `diag-mg/compare.txt` in the run root of job C):

| | WSClean, 0.99999 | snelkat, mgain 1 | ratio |
| --- | ---: | ---: | ---: |
| sigma, second major iteration | 0.79234 mJy | 0.794 mJy | 0.998 |
| rms of the residual | 0.942518 mJy | 0.943577 mJy | 0.9989 |

WSClean predicted twice in that run, as in the simulations. Not checked there: the other 93 channels, and which result is closer to the truth, which real data cannot tell.

## 7. Proposal (for Gijs; nothing is changed)

1. **Keep snelkat's behaviour.** It was closer to the truth in every simulated field. Say in the docs that `-mgain 1` goes back to the data in
   snelkat and not in WSClean.
2. **Leave #222's verdict as it is:** the products are not equal and job C is undecided. A fair second comparison would be a new job with its own frozen
   plan, with WSClean at `-mgain 0.99999`. Both tools would then do the same work.
3. **Look at the PSF for the CPU**, as its own issue. `-beam-no-w` already exists: it made the PSF 6 times cheaper (0.41 s against 2.60 s)
   and left the image error the same (0.760 against 0.761 mJy) on one field. That is one narrow case. #678 showed that the w-term can make
   deep cleaning diverge, so it would need a frozen test on wide and short observations before any default changes.

Not run: all channels on nash with 0.99999, full polarisation, more than eight channels, and the test suite (no code is changed).

## 8. Corrected after review (2026-12-29)

The cause and the proposal stand. Changed: the scores were standard deviations and are now rms (0.001 mJy at most); the time split compared unlike timers and
now uses the CLEAN's own; section 3 used two image sizes, which also changes weights and mask, and now compares residuals of one
model; the scatter was called "about twice" and is given as a range; the tailed galaxies hold 3.25 Jy, not 3; the conclusions name the settings tried; the scripts need a new directory;
and all runs were made again.

## 9. One arm does not repeat exactly: WSClean with several threads (added 2026-12-29)

glacier ran `run.sh` again on nash. All results were the same except one line, WSClean without a mask at `-mgain 0.9` on field E: the largest error 2.7
instead of 2.8 mJy, the median ratio 1.0004 instead of 1.0003, its scatter 0.0078 instead of 0.0081.

**Cause: WSClean gives a slightly different image each time it runs with more than one thread.** Nothing in snelkat, the data or the
scoring changes. Repeats of the same command in the container ([`repeat.sh`](results/mgain1-222/repeat.sh),
[output](results/mgain1-222/repeat.txt)):

| Runs of that arm | distinct images | largest error, mJy | median ratio | scatter | components |
| --- | ---: | ---: | ---: | ---: | ---: |
| WSClean, 1 thread, 3 runs | 1 | 2.7 | 1.0005 | 0.0084 | 12,783 |
| WSClean, 4 threads, 40 runs | 40 | 2.7-2.8 | 1.0001-1.0004 | 0.0076-0.0090 | 12,761-12,809 |
| nash, 4 threads, 1 run | - | 2.7 | 1.0004 | 0.0078 | - |
| snelkat, 1, 2 and 4 threads, 3 runs each | 1 | 2.6 | 0.9984 | 0.0045 | 30,550 |

- **It starts in WSClean's gridding.** The dirty image, made before any cleaning, already differs by up to 3e-7 of its peak, which is the size of single
  precision rounding. The order in which threads add their parts would do that; this is the likely mechanism, not one seen in its code. With the cleaning
  held to one thread the runs still differ. Whether threaded cleaning adds to it was not shown.
- **Deep cleaning makes it larger.** After some 12,800 components without a mask, pixels of the restored image differ by up to 0.2 mJy. In the two
  masked arms repeated here (731 and 919 components, six runs each) they differ by at most 0.0002 mJy, and no printed number changes.
- **The host's processor is not needed to explain nash's line**, which lies inside the container's own spread. Whether it adds anything was not tested.

**Nothing in this note rests on the numbers that moved.** From this arm section 4 uses the image error, 0.208 mJy in all 40 runs, the component count, now rounded, and
the CPU ratio. "0.99 to 1.02" in section 2 holds in every run. When `run.sh` is repeated, expect this line to vary within the ranges of the table; the
residual rms can read 0.225 or 0.226. The table is what 40 runs gave, not a guaranteed bound.
