# SPDX-License-Identifier: MIT
# M13 · B solution gaps · code writer · round 2

2026-12-29, glacier, Windows, issue #277. The supplied main export still
declares `cal::bandpass`, calls its kernel from `cal_delay_offset.rs` and
registers the binding in `lib.rs`. The reason for replacement is the licence
boundary. The compatibility target is snelkat 0.7.0. The coordinator supplied
the #104 merge confirmation (batch 81, e4c76e853) and the revised O08.
This export has no Git metadata. No commit, review, merge or publication.

**80 passed, 2 not testable standalone, 0 failed** of the 82 numbered
rules in [the supplied note](../../research/mit-spec-m13.md). The export
ends with “For the coordinator” and has no separate “Amendments from
review 4” section. The results below cover the numbered rules, the revised
O08 and V4, and no unseen text.

## What ran

The release DLL in `target/release` contains the new Rust implementation.
`lib.rs` and `stub/native.py` expose the same buffer interface for testing.
The production binding is outside this build. The Python candidate calls
public gain, table, averaging and flagging services from the isolated
wheel. Only the reference side uses the wheel's B API. The two private
gain interfaces in `stub/gain.py` are local doubles declared in
`stub/gain.pyi`. They use public operations on synthetic fixtures.
The split test reads real slices and assembles their prepared cells in
memory for a single global fit. It checks outputs across boundaries. It
does not measure production replay memory or scheduling.

In the ledger, letters are the note's probe names. `test_probes.py`
runs I/U/E/Sx/N/R, A/H/P/D32, B/T/M/W and CASA vector replay through
`probes.py`, and compares arrays through `compare.py`. It also runs V4
and the non-CASA controls. `test_field.py` covers the field boundary.
Native tests are in `tests/boundary.rs` and `stub/lib.rs`.

| Rule | Status | Evidence |
| --- | --- | --- |
| D01 | Passed | E and R, antenna-specific B spectra |
| D02 | Passed | E, only flagged cells eligible |
| D03 | Passed | I, E, B and V4, zero limit and defaults |
| D04 | Passed | E, C01 and native width test, inclusive limit |
| D05 | Not standalone | CASA normalization default and unity target need CASA. P38 checks the absence of this option on B. |
| D06 | Not standalone | No normalization operation in the public B API. C04 tests previously normalized inputs only. |
| D07 | Passed | B, W and C05, input correlation selection and separate solution hands |
| O01 | Passed | Native import from snelkat_core::cal::bandpass |
| O02 | Passed | Constructor and public components checked by to_bits |
| O03 | Passed | Caller test with mutable slices, Result and in-place midpoint |
| O04 | Passed | Overflow, empty, short and long slices checked before mutation |
| O05 | Passed | Direct per-channel public gain fit, settings, references and diagnostics |
| O06 | Passed | Eight whole and split solves vs fresh split wheel tables and diagnostics, including a gap across slices |
| O07 | Passed | Eight selection and interval cases. One pack call per split solve counted in the double. K/G tables checked in V4. |
| O08 | Passed | V4 all 91 lines, six stored hashes and 49 fresh logical tables. Public four-buffer division counted before optional averaging. |
| O09 | Passed | Both writes added 119 cells in identical rows and masks, one re-solve each, matched separate updated-flag fits |
| P01 | Passed | I, function signatures, dataclass order, mutability and independent defaults |
| P02 | Passed | E and R, packed pairs, flags, order and return value |
| P03 | Passed | E, canonical nonzero flag bytes even at zero |
| P04 | Passed | E and native tests, both invalid lengths |
| P05 | Passed | I, lists, rank and shape validation at zero |
| P06 | Passed | I and E, types, empty dimensions and truth before narrowing |
| P07 | Passed | I, fractional and negative limits, Python and NumPy scalars |
| P08 | Passed | I, conversion errors and unsigned overflow |
| P09 | Passed | I and R, strides, nonsharing and packed native comparison |
| P10 | Passed | I, singleton, packed and ordinary layouts and mask isolation |
| P11 | Passed | E and R, independent rows and hands |
| P12 | Passed | E and Sx, whole runs between nearest valid neighbours |
| P13 | Passed | E and C01, edges through limit 99 |
| P14 | Passed | E, zero or one valid sample |
| P15 | Passed | E, no partial repair of over-limit runs |
| P16 | Passed | E, R and N, untouched bytes including NaN and signed zero |
| P17 | Passed | A, three offsets with 4,096 trials each |
| P18 | Passed | H and Sx, rounded hypot and extreme scales |
| P19 | Passed | Sx, P, D32 and native sign tests |
| P20 | Passed | A and Sx, separate product rounding and ties |
| P21 | Passed | D32, single-precision phase subtraction |
| P22 | Passed | P, double-precision turn correction |
| P23 | Passed | D32, Sx and native half-turn tests in both directions |
| P24 | Passed | P and Sx, unreduced phase reconstruction |
| P25 | Passed | D32, separately rounded sine and cosine factors |
| P26 | Passed | Sx, NaN placeholders between valid endpoints |
| P27 | Passed | Sx, signed and unsigned zero endpoints |
| P28 | Passed | Sx and N, NaN propagation with flag clearing |
| P29 | Passed | Sx and N, infinite endpoints in either direction |
| P30 | Passed | B, four correlations and rejected shorter inputs |
| P31 | Passed | B, reference lists, bounds and missing positions |
| P32 | Passed | B and W, post-solve fill. Non-CASA exception below. |
| P33 | Passed | B, exact 50-cell flag difference and edge sentinels |
| P34 | Passed | B, original diagnostics and reference arrays |
| P35 | Passed | I and B, seven arrays checked for shape, dtype and bytes |
| P36 | Passed | B, settings, iterations, alternate reference and fraction |
| P37 | Passed | B and M, validation and conversion. Non-CASA exception below. |
| P38 | Passed | B and M reject solnorm, Sx preserves endpoints |
| P39 | Passed | M and V4, weights, fallback, no weights and settings |
| P40 | Passed | M and field tests, rows, bins, frequencies, named reference and scan |
| P41 | Passed | T, M and V4, interval-major cells, four solution columns, WEIGHT |
| P42 | Passed | T, M and V4, reference, times, spans, scans and row IDs |
| P43 | Passed | T and V4, keywords and subtable bytes |
| P44 | Passed | T, readback, SNR and missing antenna defaults |
| P45 | Passed | I and U, partial spectra including edges, all-bad hands ignored |
| P46 | Passed | I and U, union, truth, broadcasting and shape errors |
| P47 | Passed | U, adapter rank, types, strides and writability |
| P48 | Passed | U, native integer conversion independent of wrapper |
| P49 | Passed | U, read-only packed and ordinary inputs at zero and one |
| P50 | Passed | N, all 144 endpoint pairs and native competing-payload test |
| P51 | Passed | B, missing reference, strict and flex selection |
| P52 | Passed | B, all-bad sentinels and failed convergence |
| P53 | Passed | T, reversed rows, sorted times, small antenna count |
| P54 | Passed | T, duplicate rows and last reference per interval |
| P55 | Passed | M, 22 low-SNR fills and 24 zero-model fills |
| P56 | Passed | M, raw, repaired and augmented channel indicators |
| P57 | Passed | M, missing scan and unknown antenna name |
| P58 | Passed | W, solution widths after correlation selection |
| P59 | Passed | W, zero and NaN cases each retain both lost hands and clear 12 cells |
| C01 | Passed | Saved normal pairs clear 14, 38, 74, 122, 122 cells |
| C02 | Passed | Replay of signed wraps and unequal radii at wheel precision |
| C03 | Passed | All nine masks and retained CPARAM bytes, saved SNR and PARAMERR checks |
| C04 | Passed | Normalized g0 replay clears 74, keeps original endpoints |
| C05 | Passed | Correlation-dependent mask clears 73 vs 74 |
| C06 | Passed | Zero fixture retains tiny valid endpoint and reproduces channel 3 words |
| C07 | Passed | NaN fixture retains the two-channel run for all antennas |

## Results and discrepancies

* The saved and fresh wheel outputs matched the candidate on 130 gaps,
  23 precision, 89 solve and 45 CASA replay lines. The additional 536
  event comparisons include array words omitted from the text. The R
  trial count was 84, seed 27713 per shape. All four digests matched.
  N compared component NaN masks first, dropping only the sign bit of
  computed NaNs for word comparisons. Both digests matched, including
  151 such components at limit 1. Precision seeds were 1301–1303.
* The first P50 run differed on the two orderings of distinct NaN
  payloads. Arithmetic alone propagated the left payload on this build.
  Public probes with both orderings, both components, signaling and quiet
  inputs showed the upper endpoint has priority, real before imaginary.
  Interpolation now selects and quiets that payload explicitly. No retained
  word is changed. The underlying implementation of the wheel is unknown.
* The first P32 comparison matched stdout but differed in 50 cells for
  `casa_rules=False`. Additional public calls showed that 0.7.0 skips
  repair and positive-limit validation there. The integer setting remains
  even for True and 1.5. B and MS controls confirmed this distinction.
  The candidate follows the observed behaviour. The reason for the
  original API distinction is unknown.
* On W1 seed 27713, six antennas, 16 channels, scan 1, field 0, two
  integrations, K then G at infinite interval, the effective model is
  no longer unity. O08 divides by this model after prior application.
  The quotient and weight rounding already matter before averaging.
  This explains the round 1 observation. With averaging off and no
  holes, 148/192 gains changed, maximum absolute change
  2.6973982585332124e-6. PARAMERR changed in 84 cells and SNR in 88.
  All 24 pairs and the averaging control matched fresh complete logical
  tables by bytes, including keywords and subtables. Each of the six
  stored SHA-256 values for one, holes and fill2 matched separately.
  Without priors, zeros at 3–4 changed the converged fraction from
  0.125 to 0.0. With K/G, the same zeros changed 129 gains before filling
  and 141 after limit 2.
* For `solint=int`, an initial test expected every hand at 4–5 to clear.
  In the second bin antenna 0 also lost channel 6, making the run too
  wide. Whole, split and wheel results agreed on 12 then 10 repairs per
  channel. The test now checks those masks. The selection control uses
  scans 5/7/9 on fields 0/1/0 with two integrations each.
* C01–C07 used the 14 saved run 2 tables, never a new CASA run.
  Across nine pairs, all 2,592 flags and 2,059 retained cells matched
  the saved CASA vectors. Of 533 fills, 16 component words differed
  from CASA, with maximum complex error 2⁻²⁴. This reproduces the
  wheel discrepancy. Its cause is unknown. Run 1 had no comparison
  vectors because fixture setup failed.

## Reproduction

From the supplied export root. Set `$py` to the authorized isolated
0.7.0 executable. NumPy was 2.5.5. The probe inputs and expected
receipts live in `research/results/mit-spec-m13/`. The fixture builder
uses temporary directories under `mit/m13/target` and removes them.

```powershell
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:CARGO_TARGET_DIR = "$PWD\mit\m13\target"
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONWARNINGS = 'ignore'
$m = 'mit/m13/Cargo.toml'
cargo fmt --manifest-path $m --all -- --check
cargo clippy --manifest-path $m --workspace --all-targets --offline -- -D warnings
cargo test --manifest-path $m --workspace --offline
cargo test --manifest-path $m --workspace --offline --release
cargo build --manifest-path $m --release --offline
& $py -I -B -W ignore mit/m13/test_probes.py
& $py -I -B -W ignore mit/m13/test_field.py
& $py -I -B -W ignore mit/m13/bench.py
```

Debug and release each passed seven tests, including the stub constructor.
Rustfmt, Clippy with warnings denied, Ruff check and Ruff format check
on nine named Python and stub files passed. The isolated interpreter has
no pytest. The five Python test functions ran via the two scripts.

## Indicative timings

Glacier, Windows, 16 logical threads, four-thread Rayon limit, shared
host, seed 27713. Median milliseconds per call and range over 11
alternating blocks, two warm-up calls. The paired driver compares the
output arrays and checks input bytes. The candidate includes the
standalone DLL adapter. These timings support no speed conclusion.

| Case | Calls/block | 0.7.0 | M13 |
| --- | ---: | ---: | ---: |
| Complex64 (2,4096,64,2), 12% flags, limit 3 | 3 | 27.0335 (23.2909–52.9424) | 25.7302 (22.8705–30.2015) |
| Array solve (30,16,4), two bins, limit 2 | 15 | 6.5296 (1.9465–32.8004) | 8.9179 (3.0774–23.1938) |

Round 1 was reference-only. Its medians were 22.3973 and 0.5401 ms.
It stopped on the #104 dependency and the former O08 wording. The old
round's repeated wheel checks and timings are separate from these
candidate comparisons.

## For the coordinator

* Confirm whether the absent review 4 section adds anything to these
  82 rules. P32/P37 should explicitly say whether to limit their
  positive-fill requirement to CASA mode. The code preserves 0.7.0.
  No unresolved question on the revised O08.
* For integration, point the Complex32 re-export at the compatible
  type, the native import at the existing extension, and the two private
  imports at the gain neighbour. Verify that setting the field's
  model_divided flag enables preparation once before optional averaging
  and that production packing and replay meet O06–08. Re-run with
  actual neighbours. The local doubles are test scaffolding.
* Pending in the full checkout are the real binding and writer, pytest
  suites named in the note, command/apply checks, the existing 4e−6
  product comparison, archived gain hashes, CI and coordinator timings.
* The round 1 log records a stop at the historical preparation helper
  in `tests/test_calib_prepack.py`. In round 2 an interface search
  surfaced a historical sigma reference in `tests/test_cal_gain.py`.
  Reading stopped there. The double uses the public sigma_weights call.
  No installed source line was shown.
