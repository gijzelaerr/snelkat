# Why snelkat cleans deeper than WSClean in job C of #222

2026-12-29, cloud. Follows [cube-throughput-222.md](cube-throughput-222.md), whose limits and verdict are untouched. Nothing in
snelkat is changed here. **Read this as an explanation found after the result, not as a frozen test.**

## Outcome

- **Cause: `-mgain 1` means different things in the two tools.** WSClean then grids the data once and never goes back to it. Its manual
  says so ([Basic cleaning](https://wsclean.readthedocs.io/en/latest/basic_cleaning.html)): "When -mgain is not given, or when it is set
  to 1, WSClean will never go back to the visibilities", which "limits the accuracy of the image". Its log still counts two major
  iterations. snelkat predicts the model and grids the residual again in each.
- **The noise estimate and the threshold rule are the same.** They are applied to different residual images. With `-mgain 0.99999`, WSClean goes
  back to the data, and its second sigma is then within 1.3 % of snelkat's in all eight simulated fields.
- **snelkat's result is closer to the truth** in all eight: the error of the restored image is 0.26 to 0.99 of WSClean's at `-mgain 1`,
  and equal to WSClean's at 0.99999 within 1.5 %.
- **The CPU has a second cause, which is larger:** the PSF snelkat makes at twice the image size.
- **Not shown on real data yet.** Section 6 has the run that would confirm or refute it on the ESO cube.

## 1. How it was measured

WSClean 3.8 (tag `v3.8`, `-gridder wgridder`) as a black box: its manual, its options and its logs. Its source was built but not read
for this. The older note [g4-masks.md](g4-masks.md) describes WSClean 3.7's mask stages from its source; it was seen during this work
and nothing here rests on it. snelkat is main 3e3cedac3. Both ran job C's options: 1800 x 1800 pixels of 2 arcsec, Briggs 0, `-niter 1000000
-gain 0.1 -mgain 1 -auto-mask 10 -auto-threshold 0.5`.

The data are simulated: 64 MeerKAT antennas, one hour, one 1.67 MHz channel at 1.3 GHz, 227,808 rows, 1,500 off-pixel points (4.2 Jy)
in the image, plus what the table says. Scripts and full output: [`results/mgain1-222/`](results/mgain1-222/).

## 2. The second sigma, field by field

Sigma of the second major iteration, and the rms of (restored image - true sky convolved with the same beam), in mJy:

| Field | WSClean, mgain 1 | WSClean, 0.99999 | snelkat, mgain 1 | error: WSClean 1 | WSClean 0.99999 | snelkat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E: points and 3 Jy of tailed galaxies | 1.730 | 0.699 | 0.704 | 1.860 | 0.764 | 0.768 |
| E2: the same, another sky | 1.360 | 0.611 | 0.611 | 1.444 | 0.672 | 0.672 |
| P: points only | 1.610 | 0.429 | 0.430 | 1.753 | 0.449 | 0.450 |
| F: E without a w-term | 1.490 | 0.710 | 0.703 | 1.718 | 0.774 | 0.769 |
| C: E with 3 % gain errors | 1.740 | 0.720 | 0.720 | 1.868 | 0.783 | 0.783 |
| O: P with 0.5 Jy outside the image | 1.750 | 0.783 | 0.792 | 1.869 | 0.790 | 0.801 |
| M: fainter sky, 5x the noise | 0.776 | 0.702 | 0.702 | 0.777 | 0.700 | 0.700 |
| L: almost only noise | 0.278 | 0.276 | 0.276 | 0.277 | 0.275 | 0.275 |

The first sigma is the same in both tools everywhere. The gap grows with the ratio of source flux to noise. This is why the container test of section 7
of the plan saw only 0.993-0.995, and it is in keeping with 0.64-0.87 on the ESO field. The 30 brightest points come back at 0.99 to 1.02 of their
flux in every run; at `-mgain 1` WSClean's scatter is about twice snelkat's (field E: 4.8 % against 2.8 %).

## 3. What is wrong with a residual that never went back to the data

Two separate errors, each shown alone (second sigma, or the MAD sigma of the inner 1800 pixels where a 3600 pixel image was made):

| | WSClean, mgain 1 | snelkat |
| --- | ---: | ---: |
| no w-term, 3600 pixel image, inner 1800 (the PSF reaches every offset) | 0.622 | 0.622 |
| no w-term, 1800 pixel image (**the PSF stops at the image's size**) | 1.490 | 0.703 |
| **with the w-term**, 3600 pixel image, inner 1800 | 1.241 | 0.610 |

- WSClean's PSF is as large as the image, so a source near one edge keeps its sidelobes near the other.
- With a w-term the PSF changes over the field, and one PSF subtracted everywhere leaves an error.

Without both, the two tools agree to three digits. So the components do not explain the difference: WSClean's residual still holds sidelobes of
sources that it has already put in the model. The second threshold, 0.5 sigma, is then higher, and it stops earlier.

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

- **Only `-mgain 1` separates them.** Cubes, joined channels and multiscale are all touched at 1.
- **Below 1, with an automatic mask, continuum imaging and self-calibration are not touched.** The CARACal-style settings use 0.9.
- In snelkat, `line.cube.mgain` is 1.0 by default (CARACal's value), so line cubes are where users meet it.
- **A separate difference, not this one:** without a mask, snelkat measures sigma again and cleans on until it settles, at any `-mgain`
  (30,550 components against 12,791 at 0.9 and 3 sigma; image error 0.151 against 0.208 mJy here). That is a different rule. It uses 6 times the CPU, and its
  clean bias is the known risk.

## 5. Where the CPU goes

Eight channels, 453,600 rows, `-j 1`, three alternating runs. Container timings: they show where the time goes and are **no speed claim**.

| | wall, s (range) | CPU, s | against WSClean, mgain 1 |
| --- | ---: | ---: | ---: |
| WSClean, mgain 1 | 15.8-17.0 | 15.9-17.2 | 1 |
| WSClean, mgain 0.99999 | 28.7-30.7 | 28.9-30.9 | 1.8 |
| snelkat | 54.2-54.6 | 54.0-54.4 | 3.3 |

nash had 4.33. Of the 38 s between snelkat and WSClean in the first round:

- **21 s, over half: the PSF.** snelkat 25.0 s, WSClean 3.7 s. snelkat grids it at twice the image size, 3600 x 3600, with the w-term, so that its
  minor loop subtracts sidelobes at every offset.
- **About 13 s, a third: going back to the data.** That is what the two extra predictions and griddings cost WSClean itself.
- **The rest, about 4 s, is not taken apart further.** Writing files takes 4.1 s in snelkat.

The extra components cost almost nothing: the minor loop is 0.07 s of 8.6 s in a one-channel run. So glacier's doubt was right: 130 more
components are not the reason. The PSF's share does not depend on `-mgain`, so continuum runs pay it too, once per output channel.

## 6. Check on nash (a prediction, written before it is run)

1. The existing WSClean log of job C: its "Job timings" table lists 94 `invert` jobs (one per channel) and no `predict`. No run needed.
2. WSClean on channel 0 with job C's options and `-mgain 0.99999` (about ten seconds). Predicted: second sigma 0.794 mJy within 2 %, and
   a residual rms within 2 % of snelkat's channel 0.

If (2) fails, this note's cause is not the whole cause on real data.

## 7. Proposal (for Gijs; nothing is changed)

1. **Keep snelkat's behaviour.** It is closer to the truth in every field. Say in the docs that `-mgain 1` goes back to the data in snelkat
   and not in WSClean.
2. **Leave #222's verdict as it is:** the products are not equal and job C is undecided. A fair second comparison would be a new job with its own frozen
   plan, with WSClean at `-mgain 0.99999`. It would give both tools the same work.
3. **Look at the PSF for the CPU**, as its own issue. `-beam-no-w` already exists: it made the PSF 6 times cheaper (0.47 s against 2.95 s)
   and left the image error the same (0.759 against 0.760 mJy) on one field. That is one narrow case. #678 showed that the w-term can make
   deep cleaning diverge, so it would need a frozen test on wide and short observations before any default changes.

Not run: real data, nash, full polarisation, more than eight channels, and the test suite (no code is changed).
