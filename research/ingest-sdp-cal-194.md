<!-- SPDX-License-Identifier: MIT -->
# `snel ingest --pols --applycal` against katdal's `mvftoms` (issue #194)

Status: **rule frozen 2026-12-27** before the options were run; **synthetic
comparison passes** the same day. That is the only part done here: a real 32k
block has not been read. Results go under "Measured result"; nothing above it changes except by a
dated, labelled amendment. A correctness check, not a scientific claim.

## 1. Question

Does `snel ingest --channels A:B --pols HH,VV --applycal l1` write the
Measurement Set that katdal 0.24's `mvftoms.py -C A,B-1 -p HH,VV --applycal l1`
writes?

## 2. What is added

- `--pols`: any of HH, HV, VH, VV. Without it all four are written, as before
  (`mvftoms.py` without `-f` or `-p` writes HH,VV; that default is not copied).
- `--applycal`: katdal's own names (`l1`, `K,B,G`, `l1.G`, `default`, `all`),
  passed to `katdal.open`. Without it nothing is applied, as before. katdal does
  the calibration in both programs, so the comparison does not test katdal's
  solutions; it tests that snelkat hands on katdal's calibrated visibilities,
  weights and flags with the right channels and products.
- Refused, where `mvftoms.py` writes an uncalibrated MS and prints a line:
  `--applycal` when the archive has none of the products asked for.
- Always flagged with `--applycal`, whatever `--flags` or `--native-flags` say:
  samples without a valid solution (katdal's `postproc` bit). katdal leaves such
  a sample uncalibrated with weight 0, so an unflagged one would mix scales.
  With the default `--flags all` this is what `mvftoms.py` writes; with a
  shorter list it differs, by design.

## 3. Rule (frozen)

Archive: `meerkat.write_synthetic_mvf`, 4 antennas, 12 dumps, 24 channels, with
an `sdp.cal` stream: K, a bandpass in two parts on 12 channels (coarser than the
data) that changes once, G at three times with a measured flux. One bandpass
input has no solution in its first channels, and one G input none at one time,
so katdal's invalid-solution flag is exercised. A second archive lacks HV and VH.

Each case runs both programs. Rows are matched by (TIME, ANTENNA1, ANTENNA2).
**Pass:** every MAIN column and subtable column of `tests/test_ingest_262.py` is
exactly equal, NaN equal to NaN, in all of these cases:

| Case | `snel ingest` | `mvftoms.py` |
| --- | --- | --- |
| P1 | `--pols HH,VV` | `-p HH,VV` |
| P2 | `--pols VV` | `-p VV` |
| P3 | `--pols VV,HV,HH` (not in order) | the same |
| A1 | `--applycal l1` | `-f --applycal l1` |
| A2 | `--applycal K,B` | `-f --applycal K,B` |
| C1 | `--channels 5:19 --pols HH,VV --applycal l1` | `-C 5,18 -p HH,VV --applycal l1` |
| C2 | C1 with `--no-auto` | C1 with `--no-auto` |
| M1 | archive without HV, VH: `--pols HH,VV` | `-p HH,VV` |

**Planted checks**, so that a pass means something: in A1 and C1 DATA differs
from the uncalibrated ingest, and some cells are flagged that are not flagged
there; the same comparison must fail when the channel range is shifted by one.

**Also required:** `--pols HV` on the archive without HV is refused, as are an
unknown product name, an unknown calibration name and an archive without
solutions; averaging (`--chanbin`, `--timebin`) with these options equals an
unaveraged ingest followed by `snel split`; without the new options the MS is
what main writes.

## 4. What this cannot show

- That a real 32k archive opens, streams and fits in memory and time: the
  synthetic archive has 24 channels.
- That real `sdp.cal` streams hold nothing the synthetic one lacks. Issue #395
  compared snelkat's tables with katdal's `applycal` on one real UHF block, not
  this route.
- The L2 (self-calibration) products of SDP.

#194's closing test, a cut of a real MVF, stays open.

## 5. Measured result

2026-12-27, in a cloud container (Linux, Python 3.12, katdal 0.24, python-casacore
3.8.1), `tests/test_ingest_products_194.py`:

- **All eight cases pass:** every MAIN and subtable column is exactly equal.
- **Planted checks pass:** calibration changes DATA in A1 and C1 and flags samples
  that the uncalibrated ingest does not; those samples have weight 0 and
  uncalibrated DATA, as section 2 says. A channel range shifted by one is caught.
- **The other requirements pass:** seven refusals, averaging against `snel split`,
  and the existing `tests/test_ingest_262.py`, whose comparison with
  `mvftoms.py -f` runs without the new options.

Limit found while writing this: snelkat flags and images an MS with two
correlations, but its `calibrate`, `apply` and `selfcal` need all four
(`core_pipeline`), so a line cut that will be self-calibrated needs `--pols` left
out.
