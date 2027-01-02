# SPDX-License-Identifier: MIT
# M4 rule ledger

## Round 4, measurement only, 2 January 2027

Clean-room code writer for #259 in the supplied main export. The
unmodified standalone release DLL was used for the four scalar shards.
SHA-256 before and after the builds was
`975ECCCAAFC7538E1A9506567804FB4BD0EFFF93A515E6EE980B2C6A5E660EA4`.

| Rule | Round 4 evidence |
|---|---|
| O60–O69, O103–O104 | [Fresh scalar audit](receipts/scalar-round4.txt). All 178 cases and 890 raw products compared bytewise with the saved arrays. The rescored rows equal [the original rows](receipts/gates.txt), including input, output and plan checks. All 885 ordinary products passed. No O69 trigger. |
| O70, Q06 | All five scalar high-turn RMS comparisons still miss. In epsilon units D and paired D were 1.56137, P and paired P 2.04719, V 1.51994. The documented double-phase limit remains. No threshold change. |
| O71–O73 | All 178 scalar adjoints and metamorphic checks passed. 53 regular f64, 88 predeclared small-dot and 37 f32 screens under the adopted 28 December rule. The retained wheel comparisons still have four adjoint and one metamorphic miss. |
| O77, O103, Q02 | Fresh interface (69 lines), boundaries (17) and repeat digests (2) matched saved text excluding headers. Linux and integrated checks remain open. |
| O94–O100, Q04 | [Frozen test 1 and separate test 2 attribution](bench/README.md). [Raw repetitions](bench/round4-glacier.txt) and [pilot](bench/round4-pilot.txt) on synthetic cuts, glacier Windows, indicative only. Fixed correction work and per-sample work both contribute. No speed or promotion decision. |

The scalar replay used `scalar_replay.py i 4` for i from 0 to 3,
then `scalar_replay.py audit target/scalar-0.txt target/scalar-1.txt
target/scalar-2.txt target/scalar-3.txt` via safe.py. Direct references,
small-dot declarations and wheel arrays came from the saved target
archives. The resulting scalar audit file has the same SHA-256 as
round 3. Both Rust profiles passed 22 tests each. All 36 Python
tests passed via check.py. Pytest was requested but the authorised
interpreter reported ModuleNotFoundError. Clippy with warnings denied,
cargo fmt, Ruff check and Ruff format check passed.

### For the coordinator

No branch or commit in this export. Add MIT rows for
`mit/m4/src/bin/inner.rs` and `mit/m4/bench/{inner,instrument,split}.py`
when the register is available. There is no release or CLI text.
No changes to the fast path, planner or historical test 2 code.
The measurements leave O70, O77–O78, Q03–Q04 and Q07–Q08 open.
No real MS run, Linux run, image comparison, integration or CI.
No installed Python source lines appeared. An initial compiler
diagnostic showed third-party Rust dependency declarations, which
were not used. Subsequent Rust diagnostics used short format.

## Round 3 scope, 2 January 2027

The round 2 counts below are historical. The round 3 brief authorises
the planner and first tiled spread and gather for standalone measurements.
There is no promotion, integration, release or speed claim.

| Rule | Evidence or remaining work |
|---|---|
| O46, B15 | An input aliasing the last double of the earlier info output is rejected before mutation. The previous suite only planted overlap in the other order. The curved f32 automatic threshold was too high. Tests use the two adjacent floats around 8e−9. |
| P06–07, O12–16, O31–32 | [Search and cost](KERNEL-SEARCH.md), 408 scans, 96 winner fields and 96 additional w-scale fields. Budget, gaps, density, all rows, forced plans and correction diagnostics tested. The pass estimate is for the single resident plane used here. |
| O42, Q01–02 | Two scalar rows followed by 16 trial rows. The standalone backend reports the selected implementation. The trial table is finite. It cannot cover every possible narrow sigma interval or precision of the wheel. Integration compatibility remains open. |
| O60–73, O103–04 | [Scalar rerun](receipts/scalar-round3.txt), [fast ledger](receipts/fast.txt), [first high-turn failure](receipts/first-H.txt). The supplied 178 raw reference and wheel archives were reused. All five original scalar outputs per case were recomputed and compared bytewise before rescoring. |
| O74–76, Q05 | [Order calibration](receipts/order.txt) contains original and proposed orders at matched trial plans, O13 diagnostics, both dots, maxima and worst locations. Each new schedule is checked against the plane-order scalar. The [ordinary recheck](receipts/recheck-round3.txt) repeats those byte checks after the phase amendment. |
| O77 | Rust to_bits checks on separate D/P, paired D/P, V and plan values, both precisions, flat, curved and forced grids. [Fresh-process digests](receipts/threads.txt) on four seed-8 settings, two runs each at 1, 2, 4 and 16 workers. Linux and downstream files remain open. |
| O94–100, Q04 | [Paired timing protocol and indicative failures](bench/README.md). The requested 2× screen is separate from the unmeasured release gates. The MS edge cases have no visibility table, so both smoke runs use generated MS data. No real observation, exclusive target measurement, baseline profile or claim. |
| O110 | Plan, options, inputs, hashes, product and dot errors, worker count, CPU and wall on the fast pass. The standalone ledger does not capture per-setting peak RSS. The separate timing harness measures worker peak RSS. |

The frozen O71 decision uses the actual predeclared small-dot branch of
the earlier harness. The O70 comparison is against its 50-digit subset.
All default-path statements concern only this standalone export.
O29, O33–41 resident and integration work, O78, Q03 and Q07–08 remain
outside this round. No historical hashes or default products were replaced.

## Round 2 status

The 143 numbered rules in the supplied 28 December 2026 specification are
counted once, including Q items. Review 4 and the adopted O71 take priority.
A pass covers the named standalone checks only. Missing integrations cannot
qualify any later candidate. O70 remains a measured exception outside the
ordinary pass count. The round 2 brief resolves B15 for the scalar rows.

| Status | Count |
|---|---:|
| Passed | 88 |
| Not standalone | 9 |
| Documented exception | 1 |
| Waiting | 45 |

## Passed

| IDs | Evidence |
|---|---|
| P01–P02, O01–O05, B01–B05 | Independent dirty, unit PSF and prediction in reference.py, full-size 2N PSF test and the 32 I geometries. Signed weights, nonbinary mask and flipped offsets included. |
| B06–B08 | Aligned public comparison in I and seed 12, shift permission on and off, asymmetric curved PSF and flat symmetry controls. |
| P03–P05, O06–O11 | Scalar DFT of the rank-one spread, full signed support, endpoint test, phase-origin test, flat cases and conjugate transpose. |
| P06–P07, O12–O13, O16 | [Independent search](KERNEL-SEARCH.md) over 51 settings, 24 field checks, order sweep and forced edge. Tests bracket the 1e-10 product floor at both signs with matching independent estimates. |
| O17–O20 | Rust typed interfaces and C conversions, exact 18-field vector, layout exercised at both precisions. Each negative flip is checked at the C and Python boundaries. |
| O21–O22 | 14 fields including reported w bounds in both probe runs. The sign and layer-count conventions are in README.md. Tested both signs at and on either side of the 2^52 plane bound. |
| O23–O24, B09 | Rust generic methods including ToPrimitive, mixed, unit, single-rounded product and strided-pair checks. A cancelling pair of f64 weights tests rounding to f32 for single images. Prediction is compared bytewise with explicit casts. |
| O25 | Strict caller test before work, including empty rows and doubled extents. The public empty call remains permissive. |
| O26–O28, O30 | Typed scalar entry points, either output, both, prediction, missing-output rejection. |
| O42, O48, Q01 | Local row 0, indexed typed tuples, end-of-table and null rows. Use m4-scalar-1 beside the local index. |
| O43–O47 | Both native and mixed ABIs. Tests cover missing, overlapping and unaligned pointers, overflow, wrong kinds, error length, truncation, thread isolation and panic conversion. A partial overlap with an earlier UVW input must fail before any write. |
| O49–O51 | The standalone extension adapter checks counts, dtype, contiguity, alignment and writable outputs. ctypes.CDLL dispatches ex2 and ex with the GIL released. Error mapping and unknown keywords tested. |
| O52–O55 | Public keyword signatures, inferred dimensions, precision, borrowed arrays and paired outputs in test_contract.py and interface replay. |
| B10–B15, O56, Q02 | Review-4 boundaries, #507 and #558, masked and active invalid samples, horizon, outside phase, zero rows, zero sky, empty overrides, automatic index and bad live overrides. See the round 2 decisions below. |
| B16–B18, O57 | FITS transpose and division in working precision, raw zero centre and validity, driver output and all eight statistics in I. An imaging weight of zero excludes a visibility weight of 100. A controlled raw centre of 0.25 and weight sum 6 require normalization 24. |
| O60–O62 | Modulus, validity, shape and type tests. Rounded compensated reference, O62 estimates, second readings on 32 settings and H. |
| O63–O66 | Ordinary, cancelling and zero controls. Exact threshold, failed threshold, inactive predictions and signed-zero mutations in test_gates.py. |
| O67–O68 | No real fallback needed. Tested metadata and direct-subset refusal, sign-aligned dispatch and the two fallback limits on synthetic controls. |
| O69 | Same inputs and references for both implementations. Receipts have both errors, ratios, deltas, phase estimates and second-reading differences. None of the five product errors exceeded twice the old value. Repeat evidence below is limited to the stated domains. |
| O71–O73 | 60-digit dots, predeclared scale, f32 screen, seed-8 check and metamorphic limits. Test both adjacent floats and equality for 1e-12 relative, 1e-13 norm-scaled and the strict 1% cutoff at declaration and measurement. |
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

## Round 2 decisions and exception

| ID | Observation |
|---|---|
| B15, Q02 (P1a) | Clamping 2.5 into ranges entirely below 2 let the field extend beyond the supported interval, causing aliasing. Live automatic requests now reject sigma_max < 2 with the existing infeasibility error and otherwise use at least 2. Both precisions and both geometries reject 1.05, 1.5 and 1.99. All five products are checked against direct sums at 2, 3.5 and [3, 4]. The scalar accepts [3, 4] where 0.7.0 refuses it at 1e-9. At 1e-4 the wheel accepts [1.1, 1.2] and the scalar refuses it. See [public comparisons](receipts/boundaries.txt), wheel then scalar. |
| B15, Q02 (P2.3) | Round 1 used different rejection limits for flat and curved double precision. Both now reject live automatic requests below 2e-14, including the flat 1e-14 call accepted by 0.7.0. This is a feasibility floor, with no universal accuracy guarantee. Stricter f32 limits stand. Empty selections and caller-forced rows and grids keep their prior positive-epsilon and override semantics. |
| B17–B18, O24 (P2.2) | The 0.7.0 driver rounds data and weights to single precision first. M4 keeps supplied f64 weights for double work and the driver sums, avoiding that input rounding. Review 1 reported differences up to 4e-8 of peak and agreement for f32 weights. Those comparison figures are from the review. The new driver test independently checks a 2^-25 increment against the exact weighted mean. |
| O70, Q06 | At thousands of turns plain double-precision phases lose accuracy. All five H RMS readings miss the 1e-12 gate. Report this documented exception separately, with the original limits and phase implementation unchanged. |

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
products. All 885 passed. The worst ordinary RMS error was 0.0897582
epsilon (limit 1) and peak was 0.159429 epsilon (limit 3), both on divn
at 1e-12. Every inactive prediction was
numerically zero. Separate and paired D and P matched by byte comparison
in all 178 cases for each implementation. This says nothing about equality
between implementations. The small-dot classification was frozen from the
direct result before either call, as described in README.md.

| Scalar adjoint gate | Cases | Worst | Limit |
|---|---:|---:|---:|
| f64 relative | 53 | 2.611e-16 | 1e-12 |
| f64 predeclared small, norm scale | 88 | 7.393e-18 | 1e-13 |
| f32 norm screen | 37 | 8.662e-10 | 1e-5 |

The largest f32 dot-relative value was 6.368e-7. All scalar metamorphic
checks passed. The wheel exceeded the small-dot limit at 1e-6 on shift,
unequal, divn and widew. Their respective normalised gaps were 4.427e-13,
7.009e-13, 2.086e-12 and 5.230e-13. The divn wheel reading also missed
the metamorphic bound. The cause of these additional old misses is unknown.

H values below are in units of 1e-12. P denotes a unit PSF. Paired D and
P give the same measured errors as the separate calls.

| Product | Scalar RMS / peak | Wheel RMS / peak | Scalar over wheel, RMS / peak |
|---|---:|---:|---:|
| D | 1.56137 / 1.15979 | 3.52109 / 3.32913 | 0.44343 / 0.34838 |
| P | 2.04719 / 0.17772 | 2.95840 / 0.17999 | 0.69199 / 0.98743 |
| V | 1.51994 / 1.42331 | 3.02095 / 3.22993 | 0.50313 / 0.44066 |

## For the coordinator

On 29 December 2026 all 178 synthetic settings were regenerated with the
round 2 scalar changes. The 178 distinct saved paths were checked against
the fresh files before the combined audit. The four `products.py` groups
were `large-1e-6 T I`, `large-1e-9 base cancel`, `large-1e-4 shift unequal
divn widew` and `controls`. The README replay gives the equivalent single
invocation. The three score files in `target/` were `r2-ti.txt` (T I),
`r2-l.txt` (L) and `r2-controls.txt` (controls), in audit order.

[Full ledger](receipts/gates.txt) includes 145 compensated references, 32
two-component readings and one H subset. All ordered input digest lists
and wheel product digests matched the supplied round 1 ledger. Changing
the kernel and quadrature changed 846 of 890 standalone M4 product hashes.
No integrated default or reference hash was updated.

The two fresh probe transcripts reproduced the saved public outputs,
73 I lines and 15 U lines after removing headings and repeated banners.
The seven combined wheel D/P/V digest prefixes matched T. See the
[fresh-process comparison](receipts/repeat.txt). A separate rebuild
matched all five products byte for byte on 32 I, seven T and one H settings
against the new arrays ([recheck](receipts/recheck.txt)).

Fourteen Rust tests passed in each of debug and release. All 33 Python
tests passed under unittest. The isolated interpreter lacks pytest.
Clippy with warnings denied, Ruff and formatting checks passed.
No Git metadata, CI, archive jobs, timing study or downstream image work.
Round 1 reported introductory implementation context in the surviving
Python wrapper and stopped reading it. Round 2 used the supplied spec, local M4 work,
project instructions, research index and status, probes and public calls.
No installed source lines appeared. The coordinator handles the new
`mit/m4/search/sweep.py` MIT register rows outside this export.

## For the coordinator, round 3

Working pin is the supplied clean-room main export, with no Git metadata.
Glacier Windows, rustc/cargo 1.99.1, rustfft 6.4.1, Rayon 1.12.0,
release DLL SHA-256
`975ECCCAAFC7538E1A9506567804FB4BD0EFFF93A515E6EE980B2C6A5E660EA4`.
The numerical ledger used the original round 2 reference arrays in
target, including 145 compensated, 32 two-component and one H setting.
The fresh default products and rescored rows matched receipts/gates.txt.
The final control rebuild repeated the 40 settings of receipts/recheck.txt.
The independent planner chose W/s of 8/1.5, 10/1.75, 12/2 and 14/2.5
on base at 1e−4, 1e−6, 1e−9 and 1e−12 respectively. Large at 1e−9
chose 14/1.75. H chose 16/2. Search and both rejected and retained
measurements are linked above. No pending CLI or release text.

The new MIT source paths for the coordinator's two licence-register
tables, relative to mit/m4, are
`src/control/{plane,planner,tiled}.rs`, `src/execution.rs`,
`tests/round3.rs`, `bench/run.py`, `search/planner.py`, `order.py`,
`recheck.py`, `round3.py`, `scalar_replay.py` and `thread_replay.py`.
The register is absent and outside this writer's permitted subtree.
The code needs the independent round 3 review. No integrated checks,
CI, data jobs or host-coordinator measurements were run. No installed
source lines appeared.

### Final results

[Final fast audit](receipts/fast-audit.txt) covers 178 settings and 890
products. The original scalar and the fast operator each passed 885/885
ordinary direct comparisons. Both missed all five H comparisons under
O70. Against the 50-digit subset, fast RMS in epsilon units was 1.48107
for D, 2.03422 for P and 1.47213 for V. Paired images matched D and P.
The wheel also missed H. The retained wheel failed four O71 checks
and one O73 check. No candidate metric triggered O69's factor-of-two
investigation. The measured absolute phases remain binary64.

With the phase amendment all 890 fast products met epsilon against the
original scalar, were within their frozen O75 envelope at matched plan
and matched the serial plane-order arrays byte for byte. Each of the
default scalar, planned scalar, serial plane order and fast paths passed
178/178 adjoints and metamorphic screens. Of those, 53 use the regular
f64 limit, 88 the predeclared small-dot limit and 37 the f32 screen.
The first trial had 887/890 scalar comparisons inside epsilon. Only H
required new order calibration. All 177 other settings were replayed
against the original plane-order bytes. For H the revised fast dirty
and prediction relative peaks against the default scalar were 5.52332e−13
and 4.81595e−13. Those figures measure agreement with the scalar only.

Both Rust profiles passed 21 tests each. Clippy with warnings denied,
cargo fmt, Ruff check and Ruff format check passed. All 36 Python tests
passed with the source-suppressing unittest runner. The authorised
interpreter lacks pytest. The final synthetic MS and edge-derived
benchmark series passed accuracy in 24/24 pairs and met the 2× rate
gate in 0/24. The cause of the total timing gap is not isolated by
this experiment. Keep the switch off.

## Round 5, 2 January 2027, #259

Status is standalone, opt-in code and synthetic measurements only.
[Replay procedure](README.md), [O12 parameter records](KERNEL-SEARCH.md),
[benchmarks](bench/README.md), [time log](HOURS.md).

### O12–16, O32, O40–42, Q01–02

The old fast path held tiled, row and column planes simultaneously in
binary64, allocated three tap vectors for each active visibility, and
expanded the selection into plane memberships. Its work model then charged
at least 2,048 bytes per sample and 64 bytes per padded cell against a
fixed default limit. Those charges explain both ordinary-call refusals.
This trial uses one typed plane and transposed strips. It counts retained
working arrays, sparse bucket overhead, a conservative FFT allowance and
a bounded sample batch. Automatic planning can stream selection without
allocating the field. In [plan-only tests](receipts/checks5.txt), 9,832²
at 1e−4 requests 7,222,662,960 bytes in f32 or 8,257,598,896 in f64.
Ten million active samples on 128² at 1e−4 request 964,834,624 bytes
in f32. All fit 8 GiB. These are array estimates, not measured RSS at
the two stress sizes. The split test uses a forced common plan and
compares D and V with the single-pass result. Its numerical tolerance
does not imply bit equality across different budgets.

Plan rows 18–29 extend the table without renumbering prior rows.
The factored control keeps the exponential and its old even-width path.
Only newly added odd widths need a different footprint start. The
correction cache holds geometry-only coefficients of the image operator
and no reusable visibility inputs. O13's largest reported relative change
across the trial ledger was 2.82e−14. The worst field inverse differed
from the factored calculation by at most 2.19e−14 relatively.
All serial and parallel diagnostics agreed apart from dispatch.

### O60–77, O103–106

The standing tests compared three schedules sharing the same spread and
gather, so scheduling agreement could hide a common numerical fault.
The new 90×50 padded-grid fixture compares both precisions with the
independent factored reference and direct sums. It covers signed w,
half tiles, both periodic seams, all flips, a nonzero centre and 1/n.
Separate assertions exercise routing, ordering, the row floor, padding,
tile storage, the signed index and worker bounds. [First mutations](receipts/faults5.txt)
and [final mutations](receipts/faults5-final.txt) each caught 13/13.
The first sample-order invocation used an invalid Cargo argument. The
first final stale-tile edit also matched the benchmark and did not build.
Both were corrected and rerun. Only test assertion failures count.

The [before](receipts/before5.txt) and [final](receipts/scalar5.txt)
default scalar replays independently compared all 890 products byte for
byte with the saved arrays. Both reproduced all 178 settings including
the input hashes and plans. Shard order changed only the printed order
of the four wheel adjoint misses in the summaries.

[Order calibration](receipts/order5.txt) retains two repeats of the
original and proposed orders at matched plans. Reused 175 archived
planned-control settings after checking both plans, all five output
hashes and stable metadata. The archived large 1e−9 second run differed
in elapsed time only. Recomputed w0, w1 and w-1 at 1e−6 where width 9
changed the plan. Repeated the new serial order in every case and
froze each record before SIMD. The [fast ledger](receipts/fast5.txt)
and [audit](receipts/fast-audit5.txt) cover 890 products at four workers.
All 890 were inside epsilon of the default scalar in both relative norms,
matched the serial plane order byte for byte and met the O75 envelope.
The largest fractions of epsilon against the default scalar were
0.366 RMS and 0.553 peak. O69 flagged no doubled errors relative to
0.7.0. All 178 trial adjoints and metamorphic checks passed, including
the 88 predeclared small-dot cases under the adopted O71 rule.
The wheel comparisons retain their four adjoint misses and one
metamorphic miss.

O63–66 passed on all 885 ordinary products. O70 remains a miss on all
five H products. Fast D, P and V RMS on the 50-digit subset were 1.481,
2.035 and 1.472 times 1e−12. Paired D and P repeated those misses.
The scalar and wheel miss too. Binary64 phase rounding at thousands of
turns remains the documented limit. No threshold changed.

[Worker receipts](receipts/threads5.txt) record identical JSON and
output digests for two fresh processes at every worker count from 1
through 16 on the four seed-8 flat/curved and f32/f64 fixtures. The
whole 178-setting replay compares serial and four-worker outputs.
The [build and test record](receipts/checks5.txt) includes 30 tests in
each Rust profile and 37 Python tests. Pytest was missing in the permitted
environment. Unittest ran both test files with traceback rendering
suppressed. The public interface and boundary replay lines matched the
earlier records. No installed source lines appeared.

### Additional precision limit, outside the 178 settings

[Seed-3 check](receipts/precision5.txt), reproduced by `precision5.py`,
uses the O105 rounded single inputs and compares D, P and V with direct
sums. The fast f32 path passed 1e−4, 1e−5 and 1e−6. At 1e−7, D and V
RMS errors of 1.172e−7 and 1.195e−7 miss. Repeating the same kernel
and plan in f64 with identical rounded inputs and rounding the outputs
to f32 reduced D RMS error to 2.516e−8. This isolates the added error
to working precision. The share from each f32 stage is unknown.
At 1e−8 the correctly rounded direct D alone has RMS error 2.509e−8.
Acceptance at the existing boundary is distinct from attaining that
precision. No silent precision change, rejection or wider tolerance
was added. Keep this open under Q02 and O63–64.

### For the coordinator

Keep the switch off. Test 2 missed the timing target in every synthetic
pair. The remaining time split is unknown. Q03–04 and O94–99 require
the coordinator's controls, exclusive timing and integration gates.
O78, Q07 and Q08 remain open. Neither real observations nor release
artifacts were used here. The licence register is absent in the export.
New MIT source paths relative to this directory for its two inventories
are `src/control/{counting,packets,response}.rs`, `tests/round5.rs`,
`bench/full5.py`, `precision5.py` and `round5.py`. The packet layout
adapts the reviewer's supplied MIT experiment. No release file changed.

## Round 7 · standalone ledger · 2 January 2027

The following covers the 143 frozen rules by range, with review 4 and
the 28 December O71 adoption taking precedence. Earlier test definitions
and named integration gaps still apply. Counts below are for measured
cases and products. No integration, licence or promotion decision.

| Rules | Scalar control | Fast trial |
|---|---|---|
| P01–P05, B01–B08, O01–O11 | Original signed operator and direct checks. | Same operator, signed support, flips, centring, division, adjoint and periodic halos. No folding. |
| P06–P07, O12–O16 | Original exponential and quadrature. No new scalar planner. | [Working precision search](KERNEL-SEARCH.md) and [receipts](receipts/floor7.txt). Frozen work score, new storage estimates, all-spacing masks, sparse and bounded planning, occupied-plane traversal. O13 compared with frozen records. |
| O17–O28, O30, B09–B15 | Existing option, layout, selection, zero, FFI and stricter grid tests. | Matched plans and active counts in the replay. Trial override and budget tests remain separate. |
| O31–O32 | Trial planning queries remain standalone. | Signed start masks against explicit unions, gaps, extremes, density, rectangular padding and pass estimates tested. O32 estimates the standalone pass. |
| O29, O33–O41 | No integrated resident state. | Partial only. O40 correction reuse tested on hits, changes of options and changed plans. O41 SIMD dispatch exercised. Held grids, grouped planes, prepared geometry, parking, residuals, release and caller reporting still open. |
| O42–O57, B16–B18, Q01–Q02 | Standalone Rust/C/ctypes/Python contract, public probe, boundaries, FITS and driver controls. | Same standalone bridge and build-local identifiers. Row 26's nominal epsilon remains the double target. Limited sigma and precision coverage remains open, including the separate round 5 f32 1e−7 miss. |
| O58–O59 | Caller integration outstanding. | Same. |
| O60–O66, O69, O103–O105 | [Scalar audit](receipts/scalar7.txt) against [the baseline](receipts/gates.txt). | [Fresh replay](receipts/fast7.txt), [audit](receipts/fast-audit7.txt). No changed numerical row or O69 trigger in the frozen inventory. See the separate L-band subset below. |
| O67–O68 | No fallback needed in the frozen inventory. | Same. The large synthetic timings use separate direct spot checks. They do not establish full-image accuracy. |
| O70, Q06 | Five high-turn misses persist. | Five high-turn misses persist. No adjusted tolerance. |
| O71–O73 | 178/178 adjoint and metamorphic checks. | 178/178 adjoint and metamorphic checks. |
| O74–O77, Q05 | Freshly compared against saved scalar arrays. | Frozen [two-order measurements](receipts/order5.txt) retained. Fresh serial and four-worker SIMD bytes checked. Two [worker sweeps](receipts/threads7.txt) and two [batch sweeps](receipts/batches7.txt) on Windows. Linux, held, prepared and downstream equivalence open. |
| O78–O79 | Historical fixtures retained. | No default switch or reference update. Integrated default manifest gate remains open. |
| O80–O93, Q03 | Downstream controls outstanding. | Same. No observational data or downstream images. |
| O94–O100, O107–O108, Q04 | No target baseline or spread. | [Whole-call comparisons](bench/round7.md) on shared glacier only. No exclusive target timing, full optional screen or qualifying switch. |
| O101–O102 | No shortcuts. | No real-input PSF shortcut or completed PSF reuse. |
| O106, O109–O110, Q07–Q08 | Mixed, invalid and cold controls rerun. | Additional cache and scheduling tests. The timing series records cumulative process peak RSS across both arms. Integrated reuse, full release fixtures, Linux, CI, remaining audits and owner promotion outstanding. |

### Review findings

P1 arose from applying a mathematical-window floor to single-precision
arithmetic. In 2,048 forced cases for width 9 at padding 1.5, 280
exceeded 1.2e−5 at a pixel relative to the visibility sum. The worst
case fell from 5.527e−5 to 1.377e−6 with the same rounded inputs and
plan in f64. The new automatic f32 floor is 7e−5. No other 1.5 row
exceeded its floor in the search. The automatic pixel test failed on the
prior build. It verifies both the f32 error and the retained f64 choice.

P2 was a coverage gap. The existing test changed an option, allowing an
options-only key to pass. The new test changes only the w range and
checks the scale and phase step of every cached pixel against a cold
build of the changed plan. Deleting the plan comparison in a disposable
copy made that test fail. [Test and mutation log](receipts/checks7.txt).
The single-entry cache still retains 24 bytes per pixel on the calling
thread. An explicit drop API and integrated lifetime accounting remain
open under O39–O40.

### Numerical receipts

Both ledgers cover 178 settings and five raw products per setting.
145 references use compensated binary64, 32 the two-component oracle
and one the H subset. The replay uses the saved rounded inputs,
references, predeclared low dots and wheel arrays. All 885 ordinary
products pass on each path. On H the scalar D/P/V RMS errors are
1.561/2.047/1.520 times 1e−12. Fast D/P/V are 1.481/2.035/1.472.
The paired images repeat the D/P misses. Binary64 phase rounding at
thousands of turns remains the documented limit. The saved wheel still
misses four adjoints and one metamorphic check. The adopted O71 uses
53 regular f64 and 88 predeclared small-dot f64 settings. O72 covers
37 f32 settings.

The fast replay reconstructs each frozen O75 envelope from both saved
orders, compares a fresh serial plane-order result bytewise with all
five archived arrays, then reruns the SIMD path. All 890 raw products
match the serial bytes and fit the frozen envelope. All are within
epsilon of the unplanned control in both relative norms. Worst fractions
of epsilon are 0.366 RMS and 0.553 peak. Every numerical field is
checked against [round 5](receipts/fast5.txt), including ordered inputs,
plans, dots, errors, output hashes and O13. The compact round 7 rows
store the current measurements, diagnostics, worker counts and hashes.
Only timings, byte estimates and their contribution to the cost changed.

O77 additionally used two fresh processes at each count 1 through 16
for each sweep. The seed-8 tests compare five products in both precisions
on flat and curved fields, for planned, serial, tiles and SIMD. The larger
case compares inversion and prediction on 575 occupied tiles in both
precisions against the serial order, including a partial second batch,
rectangular transforms and masked cells. The all-count sweeps use these
fixtures. The full 178-setting comparison uses serial and four workers.

Outside the frozen inventory, O69 flagged the six dirty pixels in the
L-band f32 timing case. Relative RMS / peak were 2.76 / 3.21 times
the wheel errors. [Post hoc diagnostic](bench/corners7.py) and
[raw deltas](bench/corners7.txt). The same-plan f32 rerun reproduced
the image hash. Widening those same rounded inputs and retaining the
plan reduced relative RMS from 2.474e−5 to 6.835e−6, below the wheel's
8.965e−6. Rounding back to f32 gave 6.816e−6. Keeping f32 and changing
only the forced u,v padding from 1.5 to 2 reduced it to 4.357e−6,
with the largest correction falling from 36.10 to 5.46. This isolates
the added error to working precision. The contribution of each stage
is unknown. Both arms met the sampled limits. No parameter was refit.

### For the coordinator

Use the [timing report](bench/round7.md) and [time log](HOURS.md).
The trial remains off. The four new numerical or timing scripts and the
ledger runner need MIT inventory entries on import, relative to this
directory, in both absent registers. They are `search/floor7.py`,
`bench/steps7.py`, `bench/sizes7.py`, `bench/corners7.py` and
`round7.py`. No release-file text is required. No branch or commit
exists in this export.
