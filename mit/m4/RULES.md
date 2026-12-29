# SPDX-License-Identifier: MIT
# M4 round 1 rule ledger

The 143 numbered rules in the supplied 28 December 2026 specification are
counted once, including Q items. Review 4 and the adopted O71 take priority.
A pass covers the named standalone checks only. Missing integrations cannot
qualify any later candidate. The H measurement itself ran successfully.
I count O70 as failed to keep the numerical exception visible.

| Status | Count |
|---|---:|
| Passed | 87 |
| Not standalone | 9 |
| Failed | 2 |
| Waiting | 45 |

## Passed

| IDs | Evidence |
|---|---|
| P01–P02, O01–O05, B01–B05 | Independent dirty, unit PSF and prediction in reference.py, full-size 2N PSF test and the 32 I geometries. Signed weights, nonbinary mask and flipped offsets included. |
| B06–B08 | Aligned public comparison in I and seed 12, shift permission on and off, asymmetric curved PSF and flat symmetry controls. |
| P03–P05, O06–O11 | Scalar DFT of the rank-one spread, full signed support, endpoint test, phase-origin test, flat cases and conjugate transpose. |
| P06–P07, O12–O13, O16 | Independent response sweep, held-out fractions, rectangles, corners and correction diagnostics. See README.md for the rejected width, parameters, limits and quadrature correction. |
| O17–O20 | Rust typed interfaces and C conversions, exact 18-field vector, layout exercised at both precisions. |
| O21–O22 | 14 fields including reported w bounds in both probe runs. The sign and layer-count conventions are in README.md. |
| O23–O24, B09 | Rust generic methods including ToPrimitive, mixed, unit, single-rounded product and strided-pair checks. |
| O25 | Strict caller test before work, including empty rows and doubled extents. The public empty call remains permissive. |
| O26–O28, O30 | Typed scalar entry points, either output, both, prediction, missing-output rejection. |
| O42, O48, Q01 | Local row 0, indexed typed tuples, end-of-table and null rows. Use m4-scalar-1 beside the local index. |
| O43–O47 | Both native and mixed ABIs. Tests cover missing, overlapping and unaligned pointers, overflow, wrong kinds, error length, truncation, thread isolation and panic conversion. |
| O49–O51 | The standalone extension adapter checks counts, dtype, contiguity, alignment and writable outputs. ctypes.CDLL dispatches ex2 and ex with the GIL released. Error mapping and unknown keywords tested. |
| O52–O55 | Public keyword signatures, inferred dimensions, precision, borrowed arrays and paired outputs in test_contract.py and interface replay. |
| B10–B14, O56, Q02 | All named review-4 boundaries, #507 and #558, masked and active invalid samples, horizon, outside phase, zero rows, zero sky, empty overrides, automatic index and bad live overrides. See the separate B15 limitation below. |
| B16–B18, O57 | FITS transpose and division in working precision, raw zero centre and validity, driver output and all eight statistics in I. |
| O60–O62 | Modulus, validity, shape and type tests. Rounded compensated reference, O62 estimates, second readings on 32 settings and H. |
| O63–O66 | Ordinary, cancelling and zero controls. Exact threshold, failed threshold, inactive predictions and signed-zero mutations in test_gates.py. |
| O67–O68 | No real fallback needed. Tested metadata and direct-subset refusal, sign-aligned dispatch and the two fallback limits on synthetic controls. |
| O69 | Same inputs and references for both implementations. Receipts have both errors, ratios, deltas, phase estimates and second-reading differences. None of the five product errors exceeded twice the old value. Repeat evidence below is limited to the stated domains. |
| O71–O73 | 60-digit dots, predeclared scale, f32 screen, seed-8 check and metamorphic limits. Tests include mutations well above threshold. |
| O79 | The historical fixtures remain untouched. Seed 12 checks the historical comparator separately from the scalar direct test. |
| O103 | Seven T settings, I interface and geometry, 27 L settings including all seven rounded cases and H. Five raw products and matched dots in each ledger entry. |
| O104 | 28 controls at each of four accuracies, including the single-factor controls before combined flips. |
| O105 | Seeds 3, 8 with seed-1 sky plus the 2-unit point, 12, 21 and the metamorphic seeds. Shift, conjugation, PSF and deliberate sign, transpose, fold and centre faults tested. |
| Q06 | Preserved the two old cases, measured H and applied the adopted O71 rather than waiving any old miss. |

## Not standalone

| IDs | Reason |
|---|---|
| O15 | The scalar control streams one signed footprint at a time, checks size products and uses fallible storage for live samples, pixels and sums. No caller budget or occupied-plane scheduler exists in this round. |
| O58–O59 | Campaign, FITS header propagation, wstack, lightcurve and CLEAN callers are outside the standalone build. |
| O74–O76 | Same-order, order-envelope and byte comparison functions have positive and failing synthetic tests. No optimised order, held, prepared, cached or residual path is authorised. |
| O77 | Two fresh processes match on f32 and f64 I outputs, status and metadata. RAYON_NUM_THREADS was fixed to 4 by instruction. Actual scalar workers per call were one. The 1/4/16 sweep and Linux replay remain open. |
| O78 | File-set and content mutation checks ran on a temporary manifest. Neither the integrated default nor the Linux and Windows archive manifests are available here. |
| O106 | Both precisions, mixed weights, validity, FITS, changed inputs and five cold repeats tested. Plane groups, invalidation of cached plans and five reused majors require the deferred paths. |

## Failed and open

| ID | Observation |
|---|---|
| B15 | All frozen validation cases matched. Additional live probes at 32 by 24, epsilon 1e-9, found two differences. The wheel refuses sigma ranges [1.1, 1.2] and [3, 4]. The scalar control accepts both because it clamps the nominal padding into an ordered positive interval and has no kernel-feasibility planner. At 1e-4 the wheel accepts [1.1, 1.2]. See boundaries.py and receipts/boundaries.txt. Which automatic sigma and precision feasibility domain should the independent rows enforce before the planner exists? The rejection bounds in control.rs cover measured cases only. No legacy table was reconstructed. |
| O70 | At thousands of turns the binary64 phase limit remains. All five H RMS readings miss the 1e-12 gate. Peak readings pass the separate 3e-12 bound. The amended spec identifies double-precision phase rounding as the cause. No tolerance was changed. |

## Waiting

| IDs | Dependency |
|---|---|
| O14, O31–O32 | Planner, calibration and footprint estimates expressly deferred. |
| O29, O33–O41 | Held grids, prepared storage, residuals, scratch, dispatch and grouping deferred. |
| O80–O93, Q03 | Image controls and frozen measurements. |
| O94–O102, Q04–Q05 | Timing, optional switches, and sensitivity before any changed order. |
| O107–O110, Q07–Q08 | Later coverage, full receipts, integration and owner promotion. Review 4 cleared this start only. |

## Measured margins on glacier, Windows

The 178 settings cover 885 ordinary or cancellation products plus five H
products. The worst ordinary RMS error was 0.089787 epsilon (limit 1)
and peak was 0.159913 epsilon (limit 3). Every inactive prediction was
numerically zero. Separate and paired D and P matched by byte comparison
in all 178 cases for each implementation. This says nothing about equality
between implementations. The small-dot classification was frozen from the
direct result before either call, as described in README.md.

| Scalar adjoint gate | Cases | Worst | Limit |
|---|---:|---:|---:|
| f64 relative | 53 | 5.258e-16 | 1e-12 |
| f64 predeclared small, norm scale | 88 | 8.019e-18 | 1e-13 |
| f32 norm screen | 37 | 9.563e-10 | 1e-5 |

The largest f32 dot-relative value was 6.498e-7. All scalar metamorphic
checks passed. The wheel exceeded the small-dot limit at 1e-6 on shift,
unequal, divn and widew. Their respective normalised gaps were 4.427e-13,
7.009e-13, 2.086e-12 and 5.230e-13. The divn wheel reading also missed
the metamorphic bound. The cause of these additional old misses is unknown.

H values below are in units of 1e-12. P denotes a unit PSF. Paired D and
P give the same measured errors as the separate calls.

| Product | Scalar RMS / peak | Wheel RMS / peak | Scalar over wheel, RMS / peak |
|---|---:|---:|---:|
| D | 1.56172 / 1.15974 | 3.52109 / 3.32913 | 0.44353 / 0.34836 |
| P | 2.04752 / 0.17775 | 2.95840 / 0.17999 | 0.69210 / 0.98760 |
| V | 1.51990 / 1.42377 | 3.02095 / 3.22993 | 0.50312 / 0.44080 |

## For the coordinator

The two fresh probe transcripts reproduced the saved public outputs, including
the 73 I lines and 15 U lines after removing the run headings and repeated
version banners. The seven combined wheel D/P/V digest prefixes matched T.
The candidate digests are independent. See receipts/gates.txt for the full
arrays' digests and errors and receipts/repeat.txt for the fresh-process
comparison. The full ledger used the initial scalar build. After the
validation and quadrature-verification changes, repeat.py matched all five products byte for byte
on 32 I, seven T and one H settings (receipts/recheck.txt). The full ledger
was not repeated. Eleven Rust tests passed in debug and release. All 24
Python tests, Clippy, Ruff and formatting checks passed.

All work is under mit/m4 in the provided export. No Git metadata, commit,
merge, CI, host lock, archive jobs, timing study or downstream image work.
Pytest was absent from both interpreters and the offline tool could not
acquire its cache lock. The same test classes ran under unittest. A signature
search exposed introductory legacy implementation context in the surviving
python/snel/core_wgridder.py wrapper. I stopped consulting it. The historical
table assertion in tests/test_core_wgridder.py was excluded from the new
implementation. No installed source lines appeared.
