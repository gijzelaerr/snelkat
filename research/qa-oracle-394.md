<!-- SPDX-License-Identifier: MIT -->
# `snel qa` against PyBDSF and aimfast (issue #394)

Status: **limits frozen 2026-12-27** before the held-out images were made;
**simulated part measured the same day: passes**, with the guard of amendments 1-3 (after three reviews) too. The real-image part ran on
ESO 137-006 the same day and could not judge the finder. **Amendment 4**
replaces its gates, and that check **passes on ESO 137-006 and E2-N**. Results go under "Measured result"; nothing above it changes except by a dated,
labelled amendment. A correctness check of a tool, not a scientific claim.

## 1. Question

Does `snel qa`, with its own source finder, report the same astrometric offset
and flux scale as PyBDSF 1.14.1 with aimfast 1.5.3's cross-match, the pair
CARACal's selfcal worker uses?

## 2. What development showed, and its cause

On three simulated images (`sim394.py`, seeds 1-3, truth +0.60", -0.40", flux
x 0.93) the offsets agreed to 0.006" but the fluxes did not:

| | median flux ratio | below 10 sigma |
| --- | --- | --- |
| PyBDSF | 0.931, 0.931, 0.931 | 1.15, 0.88, 1.08 |
| `snel qa` (0.7.0) | 0.915, 0.912, 0.907 | 0.66, 0.55, 0.60 |

**Cause.** `qa.find_sources` summed the pixels above 3 sigma and divided by the
beam area. The wings below 3 sigma were lost. For a Gaussian of peak P cut at
level t the part above the cut is exactly 1 - t/P, for any width or shape: 40 %
at 5 sigma, 70 % at 10, 97 % at 100. So every flux read low, the faint ones
most, and a perfect flux scale would have been reported as a low one.

**Fix.** Divide each island's flux by 1 - t/P. This is the inverse of the
cause, not a fitted correction. Its assumption: the island is one Gaussian. A
blend or an extended source is only roughly corrected (PyBDSF fits several
Gaussians there); `--sources` still takes a PyBDSF list.

## 3. Limits (frozen)

`score394.py`, own finder against PyBDSF's list, on each image:

| Gate | Limit |
| --- | --- |
| Q1 | median RA and Dec offsets within 0.05" of PyBDSF's |
| Q2 | median flux ratio within 0.01 |
| Q3 | median flux ratio of sources with a catalogue flux below 10 sigma within 0.05 |

- **Here:** simulated images with seeds 11, 12, 13, 14, not made before this
  note. All gates on all four, or the fix does not go in. aimfast's medians on
  PyBDSF's list are recorded beside `snel qa --sources`: they should agree to
  0.01" and 0.001, since both take the nearest source within 10".
- **Real images (host):** the restored images of ESO 137-006 and E2-N against
  RACS-low, same script. Q1 and Q3 as above. Q2 is 0.02 there: these fields
  hold extended emission, for which section 2's assumption fails, and that part
  is reported, not tuned away. #394 closes when this has run.

### Amendment 1 (2026-12-27, after a review by Codex, before its images were made)

**What the review found.** With both thresholds at 5 sigma, a source peaking at
5.01 sigma keeps one pixel, and the correction gave 27.6 times its flux.

**Cause.** 1 - t/P is exact for the integral above the cut, not for a sum over
pixels, and near the cut it multiplies every error by P / (P - t). Two errors
are known beforehand, relative to the flux:

- *pixels*: the edge falls between pixels, so about one pixel of value t is in
  or out of the sum: t / (B (P - t)), with B the beam area in pixels (a source
  of the beam's size, the worst case). For the review's case this gives 27.6.
- *noise* on the peak: rms t / (P (P - t)).

**Guard.** An island whose two errors, added in quadrature, exceed a third of
the flux has **no flux** (`null`, counted as `flux_not_measured`; the command
prints how many). A third is the usual 3 sigma for calling something measured.
It keeps its position and its match, and is left out of the flux ratio. The
peak is not used instead: it would read low for resolved sources, the kind of
bias this note removes. The rule uses P, t, the noise and the beam, never the
flux found, so it does not select high or low fluxes.

At the default thresholds with a beam of 3 pixels or more it hardly ever
applies: an island peaks above 5 sigma, where the expected error is at most
0.33. It applies when `--thresh-isl` is close to `--thresh-pix`, or the beam is
undersampled.

**Development.** 57,600 single Gaussians (`guard394.py` in commit 67548c5b; beams 2-6 pixels, 1-2 beams wide, any
sub-pixel centre, four threshold pairs, with and without noise), and seeds 1-3
again. Largest flux over truth without noise: 1,319 before the guard, 1.4 of
those that keep a flux; with noise 2.8 (`guard.txt` there).

**Limits (frozen).** New images, seeds 21-24, each at thresholds (3, 5), (4, 5)
and (5, 5), PyBDSF at the same ones. Q1 and Q2 as above at all three, Q3 at the
default (at the others the faint sources are partly without flux; reported).
Q4: no flux over 3 times the catalogue's for a source with no other catalogue
source within 16" (two beams). All must pass, or the correction does not go in.

### Amendment 2 (2026-12-27, after the second review, before its images were made)

*Its promise of a largest error is withdrawn by amendment 3.*

**What the review found.** Amendment 1's pixel term compared one edge pixel
with the integral of the continuous Gaussian, not with the sum the pixels give.
A centred source of the beam's size (FWHM 2.4 pixels, peak 8 sigma, both
thresholds at 5) keeps one pixel. The guard expected a 33 % error; the flux was
3.27 for 8. Amendment 1's pixel term is withdrawn. Its claim that the rule "does
not select high or low fluxes" is withdrawn too: the guard acts as a higher peak
limit, and as with any such limit, sources lifted over it by noise are kept more
often. With a 5 sigma island threshold and a round beam of 4 pixels, a flux
needs a peak of 7.9 sigma.

**Guard now.** Two conditions, each at a third of the flux:

- *pixels*: `qa.highest_edge` samples a source of the image's beam at 121
  sub-pixel positions, forms its island as the finder does, applies the
  correction, and finds the highest t/P up to which no position gives an error
  above a third. The island's sum changes only where a pixel joins, and between
  two such levels the flux is known in closed form, so the limit is solved for,
  not read from a grid. (A first version used a grid of 120 levels. The scan
  below found errors of 37 % between them.)
- *noise* on the peak: rms t / (P (P - t)), as before.

What it promises: for one noiseless Gaussian, at least as wide as the beam, no
reported flux is more than a third off. It promises nothing for blends.

At the default thresholds a round beam of 4 pixels or more loses no flux. With
fewer pixels the peak needed is above 5 sigma: 5.3 at 3.5 pixels, 6.3 at 3, 8.3
at 2.4, 6.8 at 2.

**Scan** (`scan394.py`, seeds 1-16, development): noiseless Gaussians, beams
1.5-14 pixels, axis ratio to 2, any angle, 1-4 beams wide, peaks 1.001-40 times
the threshold, any position with half on the symmetric ones, ten threshold
pairs. Of 603,571 islands, 328,230 got a flux; the largest error it met was 0.3328.

**Limits (frozen).** As amendment 1 (Q1, Q2, Q4 at three threshold pairs, Q3 at
the default), on new images, seeds 31-34.

### Amendment 3 (2026-12-27, after the third review)

**Withdrawn: the promise.** Amendment 2 said that no reported flux of a noiseless
Gaussian is more than a third off. The third review found cases that are, and
the scan was random: it had missed them. A third is an **estimate** of the
expected error at which a flux is refused, not a limit on the errors of the
fluxes given. This is a quality check, and the claim is what section "Measured
result" shows: better than the uncorrected sum, and in line with PyBDSF.

**No flux where the model does not apply** (new):

- an island with a pixel on the image's edge, or with a masked (NaN) pixel as one
  of a pixel's four direct neighbours, because the island itself is cut. Masked
  pixels further out, in the wings below the island's edge, are not looked for;
- any island when the beam's narrowest FWHM is under 2 pixels (less one
  part in a million, for rounding). Two pixels to a
  beam is the Nyquist criterion for imaging: below it the samples do not hold
  the image, so no sum over them gives the flux.

**The 121 positions stay.** The simpler rule, one edge pixel against the
island's sum, was tried on 19,324 noiseless islands (beams of 2-14 pixels).
Set to refuse as many (4 %), it lets through 8 errors over a third, the largest
0.47; the 121 positions let through none there.

**The review's cases** (rms 1, thresholds 3 and 5), now tests:

| Case | True | Uncorrected | Before | Now |
| --- | --- | --- | --- | --- |
| 4 x 2 px beam, PA 30, offset (0.15, -0.35), peak 5.5 | 5.5 | 3.27 | 7.43 | 7.43 |
| 2 px beam, source 2.4 px wide, offset (0.5, 0.5), peak 10.2 | 14.69 | 12.48 | 19.94 | 19.94 |
| 2.4 x 1.6 px beam, PA 30, offset (0, -0.15), peak 6.9 | 6.9 | | 4.59 | none |
| 4 px beam, peak 10, on the first image column | 10 | | 6.40 | none |
| the same source, half of it masked | 10 | | 6.40 | none |
| 0.8 px beam, offset (0.5, 0.5), peak 160,000 | 160,000 | | 101,213 | none |

**Blends** are outside the model. Two 4.9 sigma sources 4 pixels apart with a
4 pixel beam are found as one source, read up to 54 % high.

### Amendment 4 (2026-12-27, after the first real image, before the new check's numbers are read there)

**What was read.** Part C's script on ESO 137-006 (the 22 December run, 4,800 x
4,800 pixels) against RACS-low: Q1, Q2 and Q3 all fail
(`results/qa-394/score-eso137.json`).

| Finder | Sources | Matched | Median offset (RA, Dec) | Median flux ratio |
| --- | --- | --- | --- | --- |
| `snel qa` | 1,334 | 152 | 3.46", 2.41" | 0.160 |
| PyBDSF | 1,098 | 142 | 3.39", 2.26" | 0.130 |

**The fails stand as read. The gates could not judge the finder on this image**, for
two reasons that were there before the run and should have been seen:

1. *Q3 cannot be evaluated.* It needs catalogue sources below 10 sigma, 0.20 mJy
   at this image's 19.9 uJy/beam. RACS-low's faintest source in the field is 1.8 mJy. The
   simulated catalogues went down to 0.25 mJy in an image of 50 uJy/beam.
2. *Q2 compares two medians that do not measure the same sources in the same way.*
   The image is not corrected for the primary beam, so the ratios run from about
   0.05 to 0.5 across the field and a few sources that change place move the median. And
   RACS has a 25" beam where the image has one of 6.7" x 4.1": a RACS source that the
   image resolves into parts is one source or several, depending on the finder.

**Shown on simulated images** (`simeso394.py`, seeds 1-4: the real RACS positions
and fluxes, the nominal beam at 1,284 MHz, half of the RACS sources drawn as
doubles 6-20" apart). The half is an assumption, so this shows that the cause is
sufficient, not that it is the one at work in the real image:

| Seed | Median ratio against RACS, `snel qa` / PyBDSF | Q2, Q3 | Flux, `snel qa` over PyBDSF, same source: 10 sigma and up | 5-10 sigma |
| --- | --- | --- | --- | --- |
| 1 | 0.181 / 0.159 | fail | 1.008 | 1.011 |
| 2 | 0.162 / 0.147 | fail | 1.007 | 1.008 |
| 3 | 0.169 / 0.136 | fail | 1.009 | 1.014 |
| 4 | 0.181 / 0.133 | fail | 1.007 | 1.011 |

The two finders agree source by source to about 1 %, and the medians against
RACS still differ by 0.015 to 0.048. The real difference is 0.030.

**The low ratio itself** is what an uncorrected image gives: the nominal beam's
median over the RACS sources that this image can detect is 0.17.

**Not explained.** (a) The offset of about 4.2" that both finders see. It is in the
image or in RACS, not in a finder, and `snel qa` exists to show it; its cause is
unknown. (b) The finders' offsets differ by 0.07" and 0.15", more than Q1
allows and more than in the simulated images (0.04"). The new check measures this
directly.

**The new check** (`direct394.py`) compares the two finders source by source, with
no survey in the gates. Compared are PyBDSF's sources with one Gaussian (`S_Code`
S), with no other PyBDSF source within two major-axis beams, and a peak of at least 5 times
the image's rms. Each is matched to the nearest `snel qa` source within half a
beam.

| Gate | Limit |
| --- | --- |
| R1 | median RA and Dec differences within 0.05" |
| R2 | median flux ratio within 0.02 of 1, peaks of 10 sigma and up |
| R3 | median flux ratio within 0.05 of 1, peaks of 5 to 10 sigma |

The limits are section 3's for real images. A gate cannot be judged with fewer
than 30 sources, or when twice the median's bootstrap error exceeds its limit;
that is not a pass. Sources with several Gaussians or close neighbours are
reported, not gated: section 2's assumption fails there. With `--racs` the
script also reports, for the sources both finders matched, the flux ratios, the
nominal beam and the offsets by quadrant.

*Development*: the eleven simulated images still at hand and seeds 1 and 2 above. No gate
fails; R3 cannot be judged on three of the small ones. *Control*: 0.7.0's fluxes, without the correction, fail R2
(0.85) and R3 (0.57) on seeds 1 and 2. *Held out*: seeds 3 and 4, made after the limits:
all gates pass.

#394 closes when R1-R3 pass on ESO 137-006 and on E2-N. A fail there is a fail of
`snel qa` on real images and is explained first.

## Measured result

2026-12-27, cloud container; `results/qa-394/score.json` and `aimfast.txt`.
Every gate passes on all four held-out images.

| Seed | median flux ratio, `snel qa` / PyBDSF | below 10 sigma | largest offset difference |
| --- | --- | --- | --- |
| 11 | 0.933 / 0.931 | 1.00 / 1.01 | 0.006" |
| 12 | 0.931 / 0.931 | 1.06 / 1.07 | 0.002" |
| 13 | 0.932 / 0.931 | 1.05 / 1.08 | 0.003" |
| 14 | 0.934 / 0.931 | 1.03 / 1.01 | 0.001" |

The truth is 0.930. Both tools read the faint sources high there, as expected:
a source near 5 sigma is found more often when noise lifts it. aimfast's
medians on PyBDSF's list equal `snel qa --sources`' to 0.001" and 0.001, with
the same number of matches.

### With amendment 1's guard

2026-12-27, same container; `score-guard-*.json`. Every gate passes on seeds
21-24 at all three threshold pairs. Median flux ratio, `snel qa` / PyBDSF, with
the number of matches left without a flux:

| Seed | (3, 5) | (4, 5) | (5, 5) | below 10 sigma, (3, 5) |
| --- | --- | --- | --- | --- |
| 21 | 0.932 / 0.930, 0 | 0.932 / 0.930, 5 | 0.931 / 0.930, 14 | 0.98 / 0.97 |
| 22 | 0.933 / 0.932, 0 | 0.933 / 0.931, 9 | 0.932 / 0.931, 22 | 1.10 / 1.06 |
| 23 | 0.932 / 0.931, 0 | 0.932 / 0.931, 4 | 0.932 / 0.930, 15 | 1.00 / 0.97 |
| 24 | 0.933 / 0.931, 0 | 0.933 / 0.931, 7 | 0.933 / 0.931, 13 | 0.98 / 0.97 |

The largest unblended ratio is 2.33 (PyBDSF's 2.27, the same image). On seeds
11-14 the guard removes nothing at the default thresholds, and every number in
the table above is unchanged to the last digit.

### With amendment 2's guard

2026-12-27, same container; `score-guard2-*.json`. Every gate passes on seeds
31-34 at all three threshold pairs. Median flux ratio, `snel qa` / PyBDSF, with
the number of matches left without a flux:

| Seed | (3, 5) | (4, 5) | (5, 5) | below 10 sigma, (3, 5) |
| --- | --- | --- | --- | --- |
| 31 | 0.931 / 0.930, 0 | 0.931 / 0.931, 10 | 0.932 / 0.931, 25 | 1.02 / 1.02 |
| 32 | 0.933 / 0.931, 0 | 0.932 / 0.931, 18 | 0.931 / 0.931, 30 | 1.21 / 1.18 |
| 33 | 0.932 / 0.931, 0 | 0.932 / 0.931, 19 | 0.931 / 0.931, 29 | 1.03 / 1.06 |
| 34 | 0.933 / 0.931, 0 | 0.932 / 0.931, 12 | 0.931 / 0.930, 25 | 1.07 / 1.06 |

The earlier held-out images, run again at the default thresholds, still pass:
seeds 11-14 give the same numbers, and on seeds 21-24 one source (seed 24) loses
its flux. Over all twelve the median is within 0.003 of PyBDSF's and the faint
median within 0.04.

### Against the uncorrected sum (amendment 3)

How often is 0.7.0's bare island sum closer to the truth?

*Noiseless scan* (`scan394.py`, seeds 1-16, beams of 2-14 pixels, `scan.txt`):
339,495 fluxes. Largest corrected error 0.37 (3 over a third); the uncorrected
sum's largest is 0.82, and its median 0.15 against 0.003. The
uncorrected sum is closer in 681 (0.2 %), by at most 0.19 of the flux.

*Images with noise* (`plain394.py`, `plain.txt`): unblended sources of the
twelve images at the default thresholds, error as a part of the true flux.

| Peak, sigma | Sources | Median: corrected, uncorrected, PyBDSF | 95th percentile | Largest | Uncorrected closer |
| --- | --- | --- | --- | --- | --- |
| below 7 | 185 | 0.173, 0.464, 0.181 | 0.904, 0.652, 0.835 | 1.44, 0.71, 1.89 | 22.7%, by at most 1.37 |
| 7-10 | 233 | 0.144, 0.310, 0.135 | 0.618, 0.507, 0.618 | 1.52, 0.58, 1.49 | 30.9%, by at most 1.00 |
| 10-30 | 616 | 0.070, 0.144, 0.068 | 0.292, 0.343, 0.273 | 0.61, 0.44, 0.62 | 30.0%, by at most 0.45 |
| above 30 | 2292 | 0.007, 0.011, 0.005 | 0.072, 0.096, 0.054 | 1.08, 1.07, 0.33 | 34.5%, by at most 0.11 |
| all | 3326 | 0.015, 0.025, 0.012 | 0.271, 0.422, 0.247 | 1.52, 1.07, 1.89 | 32.8%, by at most 1.37 |

So the correction is not better for every source. In about a third of them the
noise happened to lift the flux and the low bias of the uncorrected sum cancels
it, at worst by 1.37 of the flux for one source below 7 sigma. PyBDSF shows the
same: the uncorrected sum is closer than PyBDSF for about a quarter, by up to
1.68. Below 10 sigma the largest errors are therefore larger than before, and
about as large as PyBDSF's. The typical error is 1.6 to 2.7 times smaller and the
low bias is gone, which is what a median flux ratio needs. (Above 30 sigma one
source is 1.08 off, 1.07 uncorrected, where PyBDSF's largest is 0.33. Its cause
was not looked at.)

**A small high bias is left** (observation, after the measurement). 768
unresolved sources in correlated noise, thresholds (3, 5), read 8 % high at 8
sigma, 4 % at 12, 2 % at 30 and 0.7 % at 100. A likely explanation, from the
review and not measured here: a threshold keeps edge pixels that noise lifted
and drops those it lowered, so islands grow. The leading term is about
sigma^2 / (t (P - t)): 6.7 % at 8 sigma, 3.7 % at 12 and 0.34 % at 100 for t = 3
sigma. Sub-pixel sampling adds to it, because the brightest pixel lies below the
true peak. How the bias divides between the two has not been measured. PyBDSF's
faint fluxes read high on these images as well.

**Found on the way.** `qa.read_catalogue` failed on a VizieR export of a whole
catalogue (the form of the repository's own `racs-low.tsv`), which holds the
sources and then their Gaussian components: the second table's header was read
as a row. It now takes the first table and others with the same columns,
each read in its own units (the review found that they were all read in the
first one's).

### Real images (amendment 4's check)

2026-12-27, nash, at `5ea227a5`; `results/qa-394/direct-eso137.json` and
`direct-e2n.json`. **R1, R2 and R3 pass on both images.** `snel qa` against
PyBDSF, source by source, medians:

| | ESO 137-006 | E2-N | Limit |
| --- | --- | --- | --- |
| R1, RA and Dec | -0.025", -0.016" | -0.012", -0.012" | 0.05" |
| R2, flux ratio, 10 sigma and up | 1.010 (315 sources) | 1.011 (471) | 0.02 from 1 |
| R3, flux ratio, 5-10 sigma | 0.995 (395) | 1.009 (232) | 0.05 from 1 |
| Single, isolated PyBDSF sources found | 710 of 730 | 704 of 797 | none |
| Several Gaussians or a close neighbour, flux ratio | 1.02, 84th percentile 2.04 | 1.03, 1.99 | none |
| All sources, `snel qa` / PyBDSF | 1,334 / 1,098 | 3,890 / 1,206 | none |

**Reported, not gated:**

- `snel qa` lists 3.2 times as many sources as PyBDSF on E2-N, and has no counterpart
  within half a beam for 12 % of the compared ones there (3 % on ESO). The cause was not
  looked for. One difference that could do it: `snel qa` uses one rms for the whole
  image, PyBDSF by default a map of it, so noise or artefacts above the average
  count as sources in `snel qa`. Do not read its source count as a number of real sources.
- Sources in parts or close together can differ by a factor of two in flux, as section 2 expects.

**The offset from RACS on ESO 137-006 is in the image or in RACS, not in a finder.** PyBDSF's sources lie at +3.39" in RA and
+2.24" in Dec (medians of 141, with a scatter of about 1.5" and 1.2"). By quadrant the
medians are 2.9" to 3.8" and 2.0" to 2.5", the same within that scatter, so the whole field is shifted. Glacier's
reading of the data, not repeated here: the calibrator J1939-6342's PHASE_DIR in
the MS accounts for about 2.0" in Dec but only 0.16" in RA. **Most of the RA shift has no
shown cause.** It gets an issue of its own for v0.9.0.

**Correction to amendment 4:** this image's rms as `snel qa` measures it is 22.1 uJy/beam, not
19.9, so 10 sigma is 0.22 mJy, not 0.20. Its argument does not change.

**Not shown.** Images corrected for the primary beam, and an absolute flux scale against a
survey on real data.
