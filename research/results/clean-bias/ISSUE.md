<!-- Issue draft, not a page to merge. Milestone: v0.9.0. Labels: area: imaging, kind: correctness -->

# CLEAN without a mask makes every source too faint on snapshots with few channels, often without a warning

`gemclean -auto-threshold 3` without a mask takes a roughly constant amount of flux from every source, about 3 to 4 times the image noise, when the data are one integration and one channel. A source at S/N 25 then comes out about 15 % too faint, and one at S/N 13 about 30 %. The run ends with exit status 0.

This is the known "CLEAN bias" of snapshot surveys ([FIRST](https://iopscience.iop.org/article/10.1088/0004-637X/801/1/26) corrects every peak by a constant 0.25 mJy for it). WSClean 3.7 does the same on the same data. It is not a difference from WSClean, and it is not the w-term error of #678.

## Cause

The threshold is 3 times the robust noise of the residual, and that noise is measured again in every major cycle. With one integration and one channel the PSF has high sidelobes, so CLEAN can fit noise peaks with components. The residual noise falls, the threshold falls with it, and CLEAN goes on: the residual ends at 0.03 to 0.2 times the true noise. The components on noise take flux from the real sources through the sidelobes.

Three controls support this. With `-mgain 0.9 -auto-mask 5` the residual stays at 1.0 times the noise and bright sources come out right. With a lower limit on the threshold of 3 times the Stokes Q noise, the loss falls to about 2 times the noise. Full-band data, whose PSF is much better, lose little.

## Measurements

Simulated MeerKAT L band, 2° field, half of the baselines flagged, channels of 0.84 MHz. The build is `20500d55` (main `b196bac5` plus the #678 series, `-repeat-lost-cycles` off), so with the fast CLEAN default. The ratio is each source's flux over the same source in the masked image of the same data. The loss is in units of the thermal noise. Values are means; 5 to 6 noise realizations per channel for the first four rows, one or two for the rest.

| Data | S/N of the sources | Flux ratio | Loss / noise |
| --- | --- | --- | --- |
| 4 s, 1 channel at 963 MHz | 36, 30, 16, 13 | 0.91, 0.91, 0.78, 0.68 | 2.8 to 4.1 |
| 4 s, 1 channel at 1177 MHz | 27, 23, 12 | 0.86, 0.82, 0.72 | 3.4 to 4.1 |
| 4 s, 1 channel at 1391 MHz | 24, 14 | 0.85, 0.70 | 3.7 to 4.1 |
| 4 s, 1 channel at 1605 MHz | 21 | 0.82 | 3.8 |
| 60 s, 1 channel | 94, 53, 36, 10 | 0.93, 0.89, 0.84, 0.48 | 5.3 to 7.0 |
| 240 s, 1 channel | 188, 106, 71, 20, 17 | 0.97, 0.93, 0.93, 0.79, 0.75 | 4.2 to 7.1 |
| 4 s, 32 channels (27 MHz) | 136, 75, 51, 14, 12 | 0.94, 0.92, 0.91, 0.71, 0.63 | 4.1 to 8.5 |
| 4 s, 128 channels (107 MHz) | 266, 134, 96, 23, 21 | 0.99, 0.97, 0.98, 0.92, 0.90 | 1.8 to 4.1 |
| 4 s, full band | 820, 579, 344, 131, 97 | 0.99, 0.98, 0.98, 1.00, 0.98 | 0.3 to 14 |

**It is a bias, not scatter.** Between noise realizations the ratio of a source above S/N 20 varies by 0.01 to 0.02, against a loss of 0.09 to 0.18.

**WSClean 3.7** on four of the 4 s single-channel sets, against the true flux: 1.6 to 3.3 times the noise lost at S/N 20 to 50 without a mask, and at most 1.2 with one. GeMClean: 2.1 to 3.6, and at most 0.9.

## Where it matters

- One or a few channels, from 4 s to 4 min (the longest tested). A longer track in one channel was not tested without a mask for this.
- At 107 MHz and 4 s only sources near S/N 20 are more than 5 % low.
- A full band is safe for bright sources. At 2 min the unmasked image is 2 to 4 % below the masked one in the median at S/N 10 to 200. Both imagers, masked too, are 6 to 13 % below the true flux there. The cause of that is not known. It may be the simulation, because WSClean and GeMClean agree.
- Not reached by the ordinary routes: `snel lightcurve` measures dirty images and visibilities, the line cube uses a mask, and `snel image` on a full band is the safe case. `snel image` with defaults on one channel of a snapshot is reached (`auto_threshold: 3.0`, no mask).

## The warning of #678 does not cover it

| 4 s, 1 channel, no mask | Images with a source above S/N 10 more than 5 % low | Warned |
| --- | --- | --- |
| defaults | 23 of 23 | 23 |
| `-mgain 0.3 -no-fast-subminor -nmiter 200` | 14 of 14 | 5 |

At the defaults the warning fires because the first cycle is too deep for the w-term, which is a second fault on the same data. A user who follows its advice and lowers `-mgain` gets nearly the same flux loss, and in 9 of 14 cases no warning. The 107 MHz case is silent at the defaults. The flux loss itself causes no gap between the predicted and the measured misfit, so the lost share cannot show it.

## What to do

1. Describe it in `docs/limits.md` and in the imaging how-to: on narrow snapshots use `-auto-mask 5`, or an absolute threshold from the Stokes V or Q noise.
2. Look for a direct sign to warn on. A candidate is the residual noise falling well below the noise of the first Stokes V or Q image, or below the thermal noise from the weights. It needs its own test on good images.

A change of the default is not proposed here. It would be an owner decision, because it changes images.

## Limits of these numbers

Everything is simulated. Sources and noise are both about three times as strong as in the real snapshots of #678, at about the same S/N. There is one sky per channel. The wider and longer rows have one or two realizations. No real snapshot was measured against a known flux.

Scripts and per-image results: `research/results/clean-bias/` on the branch that carries this draft.
