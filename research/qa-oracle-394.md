<!-- SPDX-License-Identifier: MIT -->
# `snel qa` against PyBDSF and aimfast (issue #394)

Status: **limits frozen 2026-12-27** before the held-out images were made;
**simulated part measured the same day: passes**, with amendment 1 (a guard, after a review) too. The real-image part has not
run. Results go under "Measured result"; nothing above it changes except by a dated,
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

**Development.** 57,600 single Gaussians (`guard394.py`; beams 2-6 pixels, 1-2 beams wide, any
sub-pixel centre, four threshold pairs, with and without noise), and seeds 1-3
again. Largest flux over truth without noise: 1,319 before the guard, 1.4 of
those that keep a flux; with noise 2.8 (`guard.txt`).

**Limits (frozen).** New images, seeds 21-24, each at thresholds (3, 5), (4, 5)
and (5, 5), PyBDSF at the same ones. Q1 and Q2 as above at all three, Q3 at the
default (at the others the faint sources are partly without flux; reported).
Q4: no flux over 3 times the catalogue's for a source with no other catalogue
source within 16" (two beams). All must pass, or the correction does not go in.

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

**A small high bias is left** (observation, after the measurement). 768
unresolved sources in correlated noise, thresholds (3, 5), read 8 % high at 8
sigma, 4 % at 12, 2 % at 30 and 0.7 % at 100. Part of it is the peak: the
brightest pixel lies below a source's true peak when the source is not on a
pixel's centre, so the correction is slightly too large. The rest was not traced.
PyBDSF's faint fluxes read high as well, 0 to 4 % less so on these images.

**Found on the way.** `qa.read_catalogue` failed on a VizieR export of a whole
catalogue (the form of the repository's own `racs-low.tsv`), which holds the
sources and then their Gaussian components: the second table's header was read
as a row. It now takes the first table and others with the same columns,
each read in its own units (the review found that they were all read in the
first one's).

**Not shown.** Real images: artefacts, extended emission, position-dependent
beams. That run is part C of [real-data-checks.md](real-data-checks.md).
