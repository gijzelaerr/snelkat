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

Not run yet.
