<!-- SPDX-License-Identifier: MIT -->
# `snel qa` against PyBDSF and aimfast (issue #394)

Status: **limits frozen 2026-12-27** before the held-out images were made;
**simulated part measured the same day: passes.** The real-image part has not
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

**Found on the way.** `qa.read_catalogue` failed on a VizieR export of a whole
catalogue (the form of the repository's own `racs-low.tsv`), which holds the
sources and then their Gaussian components: the second table's header was read
as a row. It now takes the first table and others with the same columns.

**Not shown.** Real images: artefacts, extended emission, position-dependent
beams. That run is part C of [real-data-checks.md](real-data-checks.md).
