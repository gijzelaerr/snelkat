# A mask cube in GeMClean against WSClean 3.7 (issue #210)

Status: sections 1-4 **frozen 2026-12-27, before the first comparison run**.
Results go in section 5.

## 1. Question

CARACal's second cube pass gives WSClean SoFiA-2's 3-D mask as `-fits-mask`:
output channel k is cleaned inside plane k (radler's `ReadMask`). GeMClean's
`-fits-mask` now takes such a cube too, with `-channels-out` and separate
channels. Two questions, from the issue: is each channel the one-channel run
with its own plane, and does the cube agree with WSClean's as well as single
masked channels do?

## 2. Data

Simulated, no download: `research/results/mask-cube-210/sim210.py`. 64
MeerKAT dishes, 61 dumps 8 minutes apart (8 h), 8 channels of 26.123 kHz at
1.4204 GHz, XX and YY, images of 512 x 512 pixels of 2 arcsec. Continuum
already subtracted. Four line sources with Gaussian profiles in frequency:
two points (0.20 and 0.10 Jy) at different velocities, one circular Gaussian
source (0.40 Jy, FWHM 30 arcsec), and one point (0.05 Jy) that no mask plane
covers. Noise 0.5 mJy per channel image (natural weights).

The mask comes from the simulation's catalogue, never from an image: in each
channel, a disc of 6 pixels about a point, and of 2 FWHM about the Gaussian
source, where the profile exceeds 5 % of its peak. The last plane is empty.
The planes differ from channel to channel.

Two skies: dec -30 deg (seed 2101) and, with other positions and noise, dec
-50 deg (seed 2102). Both are gated.

## 3. Runs

Both imagers: `-size 512 512 -scale 2asec -weight briggs 0 -niter 100000
-gain 0.1 -mgain 0.8 -nmiter 20 -abs-threshold 0.0015 -data-column DATA`,
`-wgridder-accuracy 1e-6`; WSClean also `-gridder wgridder
-no-min-grid-resolution -pol I -no-update-model-required`. WSClean is v3.7
(4f395b28), built from source, GeMClean this branch. Two arms: H (Högbom) and
M (`-multiscale`). Per arm:

- cube: `-channels-out 8 -fits-mask cube.fits`, the same file for both;
- single: per channel `-channel-range k k+1` with a FITS file of plane k only,
  for both imagers. This is the gap X that the two imagers have without a cube.

## 4. Rule

Per channel, `σ` is 1.4826 MAD of WSClean's residual on the central 2/3, `Ω`
the restoring beam in pixels. Aperture noise `ε = 3 σ sqrt(N / Ω)`. Restored
images are compared with one beam: each model restored with WSClean's beam
plus its own residual.

1. **Each channel is its one-channel run**: the GeMClean cube's dirty, psf,
   model, residual and image arrays byte-identical to the single runs', and
   `snel line image --mask` with batches of 3 the same.
2. **Dirty and PSF** (G3 class B as used at gate L-1): the largest difference
   at most 3e-7 of WSClean's peak in the file.
3. **Confinement**: H, every nonzero model pixel of both imagers lies in the
   channel's own plane; M, every GeMClean component centre does. The empty
   plane gives a zero model in both.
4. **Clean** (G3 class D): with X the single runs' value, the cube's rms
   difference over σ is at most max(1.5 X, X + 0.1), and the largest
   difference at most max(1.5 X, X + 100 µJy).
5. **Flux**: in each masked aperture `|F_G - F_W| <= 0.02 |F_W| + sqrt(2) ε`.
6. **Outside the mask**: at the uncovered point the residuals agree within 3 σ.

**Teeth**: the same score with GeMClean's planes shifted by one channel must
fail 3 and 5.

**Pass**: 1-6 in both arms and skies. Anything else is a fail until its cause
is shown. Not shown by this check: SoFiA-2's own mask, real data, `-auto-mask`
with a cube, speed (no timing is claimed).

## 5. Results

**Run 2026-12-27**, cloud container (4 cores), WSClean 3.7 built with gcc
15.3 and conda-forge casacore 3.7.1. Scores: `results/mask-cube-210/score.json`.

**Frozen rule: fail**, on check 2 in one channel of each sky. Checks 1 and
3-6 pass in both arms and skies, and the shifted planes fail as they must.

| | sky 1, H | sky 1, M | sky 2, H | sky 2, M |
| --- | --- | --- | --- | --- |
| 1, cube against one-channel runs | identical | identical | identical | identical |
| 2, dirty, channels 0-6 (limit 3e-7) | 1.4e-7 | 1.4e-7 | 1.7e-7 | 1.7e-7 |
| 2, dirty, channel 7 (noise only) | **4.8e-7** | **4.8e-7** | **3.6e-7** | **3.6e-7** |
| 2, PSF | 6.0e-8 | 6.0e-8 | 8.9e-8 | 8.9e-8 |
| 4, clean, worst rms difference / σ | 0.0022 | 2.5e-7 | 0.0032 | 2.4e-7 |
| 4, clean, worst difference (µJy) | 40 | 0.007 | 60 | 0.006 |
| 5, worst flux difference | 1.3 % | 1.5e-7 | 1.4 % | 5e-8 |
| 6, uncovered point (σ) | 0.001 | 2e-7 | 0.003 | 3e-7 |

In check 4 the cube's values equal the single runs', X.

**Cause of the check 2 miss (shown).** It is in the dirty image, which no
mask touches. Channel 7 holds only noise, so its peak, the divisor, is 3 mJy
instead of up to 160; the difference itself, 1.5e-9 Jy, is no larger than in
the other channels (1.4e-9 to 1.5e-8). It is the gridding accuracy: the
largest difference is 1.1e-8, 1.5e-9 and 2.3e-10 Jy at
`-wgridder-accuracy` 1e-5, 1e-6 and 1e-7, and stays there at 1e-9, one unit
in the last place of a float32 (`floor.json`). At 1e-7 the channel is at
7.7e-8 and 6.3e-8, inside the limit.

**First run, fixed before the table above** (`score-first.json`, commit
870a8f9d with two repairs to the script: the `snel` command for the line
image run, and two threads per imager). Check 1 failed in arm M: channels
1-5 differed from their one-channel runs by up to 9e-8 Jy. Cause: GeMClean
set the multiscale scales of every channel from the smallest theoretic beam
of the run, where WSClean takes the smallest of one group deconvolved
together, so a channel cleaned alone takes its own (`runIndependentGroup`,
`minTheoreticalBeamSize`). With a mask cube each channel now takes its own.
All GeMClean and WSClean runs were then repeated.

An all-zero plane also stopped the other channels of a run at first, because
the component budget was set from the first plane (#570's rule); the existing
test `test_line_570.py` caught it before any comparison.

## 6. The same scales without a mask cube (decided 2026-12-27)

**Decision (owner, 2026-12-27):** each channel uses its own beam there too, as in WSClean. The text below
describes GeMClean before that change; the row "that channel alone" is now also the result of the 8-channel run.

Runs without a mask cube still take the run's smallest beam, so their results
do not change here. Over a line cube's band the effect is about 1e-7 of the
peak. Over a wide band it is not small. One 1 Jy Gaussian source of 30 arcsec,
8 separate channels at 0.9-1.6 GHz, `-multiscale`, no mask (`wide.py`):

| 0.9 GHz channel | scales (pixels) | model flux | largest image difference to WSClean |
| --- | --- | --- | --- |
| WSClean 3.7, 8 channels | 0 18 36 71 143 | 0.9595 Jy | - |
| GeMClean, 8 channels | 0 10 20 40 80 161 | 1.0052 Jy | 1.3 mJy (1.1 % of the peak) |
| GeMClean, that channel alone | 0 18 36 71 143 | 0.9595 Jy | 2e-8 Jy |

It concerns `-channels-out` with `-multiscale` and no `-join-channels`.
Joined channels, single-channel images and Hogbom are not affected. The
change is to use each channel's own beam there too. It alters results of such
runs, so it waits for the owner. (In this one case the present scales happen
to land nearer the true 1 Jy; that is one source, not evidence for them.)

## 7. Review of PR 706 (2026-12-27)

**Against the version before** (main 1887024e; `against_main.py`,
`against-main.json`, a small MS). Every FITS file is byte-identical for 14
gemclean runs: one channel, one broadcast plane, separate and joined
channels, Hogbom, `-multiscale`, `-auto-mask`, `-mf-weighting`. So is `line
image` without a mask. With a mask cube its pixels are identical and one
card differs: a channel file's `CDELT3` was 0, because a gemclean run on one
channel has no channel spacing to write, and is now the channel width. That
is the right value and the one `line image` writes without a mask, so it
stays. The assembled cube holds the same number, printed in another form.

**`-mf-weighting` made the images depend on the batch** (found by the
review). Cause: the option builds one weight grid from all channels of a
gemclean run. Before, masked channels always ran alone, so it had no effect
there. They ran alone again when it was given. Without a mask the option's
result depended on `--batch` before this change too. Both are settled in
#709: `line image` takes the option only when one run holds every channel,
which is WSClean's grid over all channels it images, and else refuses it.
Checked on section 2's first sky, channels 1-6, Briggs 0: the dirty images
agree with WSClean 3.7's `-mf-weighting` to 1.4e-7 of the peak, and differ
from weights per channel by 5e-4 to 9e-3. WSClean's manual advises against
the option when the channel images themselves are the result.

**Planes along another axis.** Plane k goes to output channel k, in ascending
frequency. A cube of Stokes planes with as many planes as channels was
accepted at first. A mask axis that is named otherwise than FREQ, or whose
frequency descends, is now refused; an unnamed one is taken by its order.
`CDELT` alone does not give the direction: a negative `PC3_3` or `CD3_3`, a
`CROTA3` or a coordinate table (`FREQ-TAB`) can reverse the axis, so gemclean
refuses those too. `line image` turns the planes round itself, now also by
`PC3_3` and `CD3_3`, and refuses what it cannot tell. The other non-linear
forms (`FREQ-LOG`, from wavelength) go the way of `CDELT`.

**With `-repeat-lost-cycles`** each channel repeats its own cycles inside its
own plane, equal to the run on that channel alone (test).
