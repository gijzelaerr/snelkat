<!-- SPDX-License-Identifier: MIT -->
# M2 · Reading Measurement Sets and calibration tables (#255)

2026-12-28 · Design for review · main export `cf8c58839` · No reader change or speed claim

**Measure full-size flagging and imaging, then trace calibration on dev-cal.** Eliminating
the read altogether would have saved about 1% on the single image. The largest known
component was allocating and clearing memory during flagging. We don't know whether it
survives on main. Test consecutive row lists first, without writing a parser. If moving
bytes is still expensive, start the new reader with one dense numeric column.

The licence work remains necessary even if every speed idea fails. The assignment and
[rewrite plan](mit-rewrite-plan.md) identify three M2 responsibilities, the Rust table reader
(the owner's current count is 4,244 lines for that file), Rust AipsIO and its Python counterpart.
The old combined size in the plan is stale. The export deliberately omits all three.
MIT callers and fixture tests still use these interfaces. The issue brief and revision came from
the coordinator. I could not check a live issue or a newer main in this export.
The present performance bottleneck and its cause are **unknown**.

## 1. What the measurements bound

These are **old nash runs**. If a stage of wall time `T` contains `R` elapsed seconds of
reads, deleting that entire interval could save at most `R/T` of the wall and give a ratio
of at most `T/(T−R)` for old time over new. This deliberately gives the reader credit even for
waiting on storage. It only bounds the work counted in that interval.

| Work and provenance | Wall and attributed seconds | Ceiling on that run |
|---|---|---|
| GeMClean GC, 0.7.0, 16 threads, [G7 §§8.1–8.2](g7-nash.md) | 174.1 wall, 2.2 read, 6.6 weights | 1.26%, 1.013× of whole-image wall. On the brief's 160 s denominator, 1.38%, 1.014×. Weights are separate. |
| Selfcal, 16 threads, earlier main, supplied #430 §9.2 figures | 1,568 wall, 56 solve reads, about 68 apply reads **and writes** | Solve reads alone 3.57%. Even counting all 124 s gives only 7.91%, 1.086×. Subtract writes (M1) and overlap. |
| Later selfcal threading comparison, supplied #667 figures | 1,264 then 1,207 wall | Observed difference 57 s (4.51% of 1,264). Neither the remaining read time nor another 57 s of headroom follows from this pair. |
| Full flag, 8 threads, 9 Dec, supplied profile | 8,644 wall, 2,363 read, about half allocation and clearing | 27.34%, 1.376× for all reads. Even eliminating the entire memory half gives only about 1,182 s, 13.7%, 1.158×. Some allocation is essential. |
| Full image, same profile | 4,724 wall, 714 read on one core | 15.11%, 1.178×. With eight workers and perfect scaling of **all** 714 s, at most 625 s (13.2%) saved. |

The two full-size profiles predate fixes. Do not transfer percentages between cuts, subtract
the 57 from 124 or infer storage time from a thread count. No separate caltable fraction was supplied.

G7's phase medians in §8.2 sum to 160.2 s, consistent with the brief's 160 s. Major cycles
(72.9 s), PSF (39.5 s) and initial dirty (19.1 s) dominate. For the whole run use the
measured wall median in §8.1. A sum of medians need not equal a median of totals. The
cause of the 13.9 s difference is unknown. Don't assign the difference to reading.

### Another clue from the release cuts

I read the [three new-arm receipts](results/release-timing/0.7.0.json) of the
[21 December comparison](results/release-timing/README.md), 36 threads, exclusive. The build
labelled 0.7.0 there was `2fea8783`, before the tag. For each `runs["0.7.0-i"].result` take
the named fixture's stage under `stages`, for i = 1, 2, 3 in order.

| Stage | Wall s | Read timer s | Stage profile `io.rchar` / `io.read_bytes` |
|---|---|---|---|
| dev-img-3k image | 425.1 / 430.5 / 433.8 | GeMClean 4.982 / 5.094 / 5.094 | about 16.56 GB each / 0 each |
| dev-cal calibrate | 212.4 / 217.2 / 218.4 | sum of 11 terms 87.842 / 88.873 / 85.790 | about 81.71 GB each / 16,384, 16,384, 20,480 bytes |

On dev-cal, K and Gpol have the two largest median read timers (34.076 and 20.241 s).
Start tracing there. The sum of `terms[].seconds.total` is 249.169 / 254.859 / 256.393 s,
more than wall in every run. The counters cannot tell us how much of those reads held up
the stage or how much was reading solutions versus visibilities. The reason for the excess
is unverified. Do **not** quote 88/217 as an available saving.

The profile counts bytes returned by calls and bytes charged to storage in different fields
([stage counters](../python/snel/core_stage_profile.py)). This is consistent with largely
cached reads in the measured scope. Other files, processes and mapping faults need separate
accounting. Even `io_wait_seconds` (9.9 / 9.2 / 11.0 s for calibrate) can include writes
and other tasks. The [release harness](../tools/release_timing.py) uses cgroup I/O pressure
or a blocked-state estimate. These counters do not isolate MS storage waits.

## 2. What to profile before building

Proposed measurements, all by the host coordinator. Pin the current build, fixtures and
configurations by digest. Keep the run receipts separate from the old figures above.

1. Record read requests at the **caller**. Include Python, direct native imaging, caltable
   loads, subtables and read portions of apply separately from writes. Use the existing stage
   profiles, calibrate terms and image reports. The [Python profiler](../python/snel/core_profile.py)
   times the outer operation and counts nested bytes. Trace a sample of complete calls too.
   Log open/close, table kind, manager, column, type, shape, range or list, duplicates, slice,
   output bytes, cache hits, worker count and timing, without data values. Reconcile against
   stage wall, including overlaps with solve, write and other readers.
2. Start on [dev-smoke, dev-cal and dev-img-3k](../docs/agents/dev-fixtures.md), plus one
   R0s solve/apply trace. At the next staged full D run capture flag and image again at their
   actual sizes, alongside 8-thread historical controls if affordable. Record working set,
   socket and process placement. A cut cannot settle whether the full working set fits in RAM.
3. Replay identical reads from immutable copies. One pass after proven cache residency,
   another on an independently staged cold input with physical reads verified. Record
   per-process and descendant user/system CPU, on/off-CPU samples, read counts and lengths,
   returned bytes, distinct requested file ranges, page faults, storage read/write counters,
   device bandwidth and queueing, peak RSS and memory traffic. Separate opens, indexing,
   allocation/first touch, copying, unpacking, swapping, gathering, handoff and worker waits
   as far as observable. Use aggregate counters and public call boundaries only. Mark residual
   time unknown. Compare with a sequential read of the same extents and a same-size RAM copy.
   Don't flush another job's cache. Label an unverified cold pass unknown.
4. Reconstruct the **union** of read spans holding up the caller. Charge simultaneous work
   once. Split exposed storage stalls from runnable CPU/memory work using blocked intervals
   corroborated by device events. Keep locks, writes and unexplained gaps separate. Neither
   summed worker seconds nor cold minus warm measures disk time directly. If attribution is
   weak, publish a range. Run the timing pairs without the diagnostic traces.

Let `R` now be that exposed read wall, `D` the exposed wait for unavoidable physical reads,
and `C` the exposed CPU/memory part. On fixed traffic without overlap changes the CPU-only
saving is bounded by `C ≤ R−D`. For an eligible subset costing `x` seconds, speeding it up
by `k` saves at most `x(1−1/k)` seconds, or that divided by `T` as a fraction of wall.
Use the measured fraction of **time**, never just the fraction of rows. Avoided duplicate
I/O can additionally save only the stalls on those requests. Overlap can hide only the
shorter of independent work and wait. Required physical bytes divided by sustainable peak
bandwidth give a lower bound on transfer time. No proposal makes the disk faster.

## 3. Evidence available without a build

I ran [probe.py](results/mit-design-m2/probe.py) on glacier, Windows, using the supplied
snelkat 0.7.0 PyPI wheel, from the export root. Only public `core_ms.open_table`,
`nrows`, `getcol` and `getcol_rows` and known fixture bytes are used. No timing, random
input, network or pipeline run. Run with `$wheelPython` set to the isolated wheel interpreter.

```powershell
$env:CARGO_BUILD_JOBS='4'
$env:RAYON_NUM_THREADS='4'
$env:OPENBLAS_NUM_THREADS='1'
& $wheelPython -I -B .\research\results\mit-design-m2\probe.py
```

| Input under `tests/data` | Observation on this wheel |
|---|---|
| [msv2-removed-cols](../tests/data/msv2-removed-cols/oracle.json), 11 cases, python-casacore 3.8.1 oracle | 72 whole columns, 72 ranges (rows 5 through 16), the same 72 as ordered lists and 72 gathers of rows 39, 0, 17, 0, 29 each matched the oracle. One W slice across a boundary also matched. |
| Those variable cells, [msv2-edge](../tests/data/msv2-edge/oracle.json) (arcae 0.5.9, pyarrow 26.0.1) and [strarray](../tests/data/strarray/oracle.json) | 525 individual defined cells matched in total, nine null entries raised `OSError` for absent arrays. The F32 slice of row 2, channels 1 through 2 in t05-tcellsm, matched too. |

All **815** positive comparisons checked shape, dtype and C-order array bytes, or each
string's UTF-8 bytes in order. The edge oracle stores Boolean values as uint8, checked
for 0 or 1 before conversion to Boolean. These are tests against the values expressible
in the JSON, with no coverage of arbitrary floating-point payloads or keyword equality.
The wheel's table descriptions on the sampled cases didn't expose a keyword map.

Two direct byte observations explain why the layout test matters. In `r0-base/table.f0`
the first seven 16-byte W rows start at offsets 597 through 693 in steps of 16. Row 7
starts at 1,109. A full-column copy starting at 597 would read unrelated bytes. In
`t05-tcellsm/table.f0_TSM0` the twelve little-endian float32 values of row 2 occur in
logical order at offsets 48, 52, 64, 56, 60, 72, 80, 84, 96, 88, 92, 104. Each searched
sequence was unique in its file. These examples disprove a general contiguity assumption.
They supply neither a format rule nor evidence that the current code makes such a mistake.

## 4. Parts to review and stop independently

The designs, budgets and screening thresholds are **own proposals**. Use a test harness selector with
the present backend as default. Compare each part alone with its parent, then the whole
candidate with the same main build. Record the actual routed calls and bytes. Every speed
option must be independently switchable. Route by declared capability **before** a read.
After a read starts, return its error. Never retry a failed read with the other backend.
In a complete replacement test force the new path for everything and fail on any old call.

**A is the smallest independent experiment.** At the public selection boundary, for one
fixed-shape numeric column and a nonempty valid list of consecutive increasing rows, compare
one range request with one list request for exactly the same rows. Include the cost of
proving every adjacent difference is one without overflow. Preserve selection checks, pending
writes, cache ordering and accounting. Start with all channels. Reject a gap, repeat, reverse,
out-of-bounds row or uncertain shape from this specialization. The two public forms already
allow a cost test without writing a parser. If the current path already costs the same or
lists are rare, stop A. This cannot accelerate a caller already using ranges.

**The first format test combines B and D on one verified layout.** Use the future frozen
format rules to open a read-only table, validate metadata and map a fixed, native-endian,
full-correlation, full-channel complex64 DATA request to physical runs. Start with one
tiled manager and tile shape actually frequent in the trace. Test a simple checked serial
copy first. Promote the direct fill only where both input and output advance together.
Prove checked sizes, complete coverage, defined cells and disjoint destinations before
publishing an owned array. A short read aborts the whole result. No uninitialised Python
object, borrowed file mapping or unchecked read into uninitialised memory. Keep this path
independent of the general row scheduler.

For the full Rust reader, separate the immutable typed table description from each request.
Resolve the logical row, channel and correlation selection to checked source extents and
destination indices. Let each manager supply its own extent mapping. A file view translates
logical offsets to physical runs, splitting at container boundaries. A scalar executor and
an optimized one consume the same validated plan. Keep the plan bounded by a row window.
Compare the scalar mapping independently with the external oracle before using it to test
an optimized executor. Share typed metadata rules with the Python interface so a caltable
keyword is checked just as strictly as an MS cell.

Each `x` below is to be measured in exposed seconds on eligible calls only, as in §2. For a
percentage of stage wall use `100 × saving/T`. Bounds overlap and must not be added.
Review hours are human time. Hours on nash are elapsed time for later cut checks and pairs.
Both are **estimates** excluding implementation, queuing, full-size profiling and release
repeats. If all parts run, counting F twice, the sum is 37–59 review hours and 10–20 hours
on nash. P and A together cost an estimated 3–5 review hours and 1.5–3 hours on nash.

| Part and switch | Potential saving, at most | Cheap stop test outside nash | Review h | nash h |
|---|---|---|---:|---:|
| P · caller trace and replay, diagnostics off | Zero by itself | Replay the tiny fixtures. Stop if order, output digest or byte counts disagree, or if enabling tracing perturbs the timing conclusions. | 2–3 | 1–2 |
| A · list to range | Excess list processing on exact runs, bounded by their `x`. Estimate the difference with paired public calls, including detection. | Replay lengths 1, 7, 128, 4096 on fixed cells, with one gap, duplicate and reversed controls. Kill if the scan consumes the difference. | 1–2 | 0.5–1 |
| B · checked metadata and keywords, one immutable description per open handle | Repeated open/parse work only. For `m` identical parses of equal cost `x/m` on that handle, ≤ `x(1−1/m)`. | Repeated descriptors, tiny G/B/K tables, nested keywords, reopen after edits. Kill reuse on any stale value or if there is only one parse. | 5–8 | 0.5–1 |
| C1 · StandardStMan, contiguous runs within a validated block | Eligible per-cell lookup and copy overhead, ≤ `x` less required transfer. | All removed-column cases, W rows 6–8, variable arrays, long strings, both byte orders. Stop batching if there are no long runs or sparse reads regress. | 4–6 | 0.5–1 |
| C2 · IncrementalStMan, expand equal runs once per requested interval | Repeated change-point lookups, ≤ `x` for lookup. Output stores remain. | t06 plus constant and alternating rows, cuts either side of changes. Kill if the constant case is flat or alternating rows regress. | 3–5 | 0.5–1 |
| D · dense fill, avoid redundant zeroing and intermediate copies | Verified extra memory passes only, ≤ their `x`. The old flag allocation half alone caps that component at about 13.7% of flag wall for all columns together. | Warm 32 MiB DATA with aligned and partial ends, poison output in test mode, inject short reads. Stop if passes are already absent or fewer bytes moved do not shorten the read. | 4–6 | 1–2 |
| E · group irregular rows and channel slices by physical extent, scatter by request index | Duplicate fetch/decode CPU plus exposed avoidable I/O wait. For `n` identical transfers costing `x/n`, retaining `u` distinct ones saves ≤ `x(1−u/n)` before scatter. | t05, interleaved tiles, repeated and shuffled rows, narrow slices, one row per tile and MultiFile boundaries. Kill if reads grow, no extents repeat or bookkeeping erases the saving. | 5–8 | 1–2 |
| F · separate packed-flag expansion and opposite-endian numeric conversion switches | For each kernel its own conversion `x`, ≤ `x(1−1/k)` at measured kernel ratio `k`. No benefit on unconverted data. | All 256 byte values at all starting bits, odd tails, and word swaps including signed zeros and NaNs. Compare each with scalar at short and long lengths. Drop a kernel with no measurable effect. | 2–3 each | 0.5–1 each |
| G · bounded parallel decode of independent spans | With perfect scaling from `p` to `q` equally busy workers, ≤ `x(1−p/q)` of that parallel work. Cap by memory bandwidth. | Compare 1, 2 and 4 workers, including an already parallel caller and tiny tables. Kill at saturation, increased contention, excess scratch or reordered errors. | 3–5 | 1–2 |
| H · complete coverage and combined switch, including Python metadata consumers | No extra credit for combining. Recompute §2 on the union. | Force new-only on all fixtures. Stop at the first missing manager, old call, mismatched refusal or byte. | 6–10 | 3–6 |

For E, cap scratch space per batch, including request indices, tiles and output staging.
Keep duplicates, scatter into caller order and surface the first failure in logical order.
For G, share the caller's worker budget and cap in-flight bytes. For B, never share a cached
description across a write, lock change or reopen. Compare against a fresh open after each.
MultiFile address translation, mixed-shape cells, undefined values and the remaining supported
layouts need checked scalar coverage regardless of which optimizations survive. Split these by
layout for review under H. A failed optimization leaves that scalar case in the MIT candidate,
with the present default unchanged. Do not expand the format support contract in a speed change.

## 5. Evidence required before any switch changes

**Zero tolerance.** No arithmetic, recalibration, averaging or change to downstream reduction
order belongs in M2. No default image is allowed to change. Compare old and candidate on the
same build settings, first with the switches off, then one at a time and together. Also
compare with independent python-casacore reads and known input bits. If the oracles disagree,
stop and retain the counterexample for the owner. Don't silently fix the default.

- Require identical row count, column names, types, shapes, axes, definedness, row order and
  multiplicity. Compare every returned byte or integer bit pattern, including NaN payloads,
  signed zeros, both complex components, bit-packed flags after expansion, correlations and
  string lengths and bytes. Preserve public buffer layout, ownership and lifetime. Check raw
  and exposed order separately with asymmetric shapes. No float comparisons or JSON round
  trips as evidence of exact floating-point bits.
- Compare table and column keywords recursively, including names, order as exposed, type and
  rank, scalar widths, arrays, records, units, measure references, table references and
  caltable information. Use typed, length-delimited byte snapshots at identical paths.
  Compare the keyword bytes before and after reading too. Cover `MSName`, `ParType`,
  `VisCal`, both CPARAM and FPARAM, FLAG, SNR, WEIGHT and spectral-window associations.
  Include calibration metadata accessed through Python as well as native arrays.
- Check refusal and error location, bounds, missing versus undefined, malformed lengths,
  truncated storage, removed/re-added columns, >2³¹ indices and sparse >4 GiB offsets.
  Check read locks and fresh state after a write. Preserve `SNEL_PENDING` and `SNEL_REV`
  semantics, including sliced, cached and fallback accesses. A damaged or pending weight
  spectrum must never turn into a successful read of row weights.
- Cover **every** MS and caltable in the test and dev fixtures on Linux and Windows.
  Start with the MIT caller tests under `tests/` for `test_core_ms{,_edge,_removed_cols,_strarray}`,
  `test_ms_pending`, `test_large_tables_270`, `test_correctness_audit`, `test_spectrum_columns_592`,
  `test_t1_casacure_oracle`, `test_dfio_formats` (caltables), `test_calgain_caltable_586`,
  `test_applycal_caltable_speed` and `test_selfcal_io`. Record skipped archives and unavailable
  oracles as gaps. Existing equality assertions alone do not certify bit patterns.
- Run both [gain](../tools/gain_hash_gate.py) and [output](../tools/output_hash_gate.py)
  gates unchanged. Include A1 small generate, flag, calibrate, apply, image, selfcal, Sd and
  lightcurve. Compare stage products independently, including flags, corrected columns,
  solutions, masks, FITS headers and pixels of dirty, PSF, model, residual, restored,
  per-channel and MFS images. Compare complete files on deterministic fixtures, including
  file sets. Never refresh references to make M2 pass.

### Early stops and the later decision on nash

For each speed arm, require a measured removable cost on current main before implementing
it. First check correctness. On glacier use deterministic tiny tables, then a 4,096 × 256 × 4
complex64 synthetic array (32 MiB), seed 255 for permutations. Run five alternating warm
pairs, time the whole request including validation and handoff, batch to at least 0.2 s per
arm and keep raw observations. Use four workers at most in a shared sandbox. These are
rejection tests only. Proposed stop if the target loses or ties in three pairs, if a control
slows by over 5% at the median, or on any unexplained result. Never infer a speed gain here.

For surviving arms preselect the most affected real caller trace and a stage cut from P.
On nash, exclusive, same CPU and memory placement, same binary options, fixed inputs and
thread count, alternate old/new, new/old, old/new. Use 16 threads for the primary cut and a
one-thread control. Record warm and verified storage-bound results separately. Preserve
commands, wheel and input digests, cache evidence, CPU, peak RSS, physical bytes, outputs,
pair ratios, medians, ranges, failures and rejected arms. Compare to both the parent and
unmodified current main, with repeated old/old pairs to establish noise.

For each switch and the complete replacement, require a faster target read workload on
nash in all three pairs, exceeding the largest absolute fractional old/old deviation. Require
no regression in affected end-to-end cuts, memory budget or other supported workloads.
A mixed or unresolved result keeps the old default. The plan's old 10% allowance is too loose for this
brief. A faster read alone doesn't establish a faster pipeline. The estimates in §4 assume
short replays and one affected stage cut per arm, sharing fixtures and control runs. Budget
full-size profiling and the release protocols below separately.

## 6. If included in 0.8.0

**I recommend leaving M2 out of the 0.8.0 measurement build.** The speed decision belongs
after release. If a switch ships off, check routing on a diagnostic run and hashes on
the exact release binary. No scientific comparison needs repeating solely for an inactive switch whose
outputs are verified unchanged. Use the shipping wheel for release timings. If an active
switch arrives after timing, repeat affected paired timings even when every byte agrees.
Old commit-specific results remain valid for those commits only.

Use the call log from P to narrow the following repeat set. Without coverage evidence assume
all MS-consuming stages are affected. Rebuild downstream inputs unless verified identical.

| Part activated | Where to check for affected release measurements |
|---|---|
| P | No timed run should carry the diagnostic instrumentation. Repeat any contaminated pair. |
| A | Look for consecutive lists in flag, calibrate, apply, selfcal and the #605 scoring calls. Exempt a range-only image path once verified. |
| B, C1, C2 | Check all table opens and the specific managers in MAIN and subtables, including small columns used by imagers. A change confined to solution tables affects calibration, application and scoring but spares a standalone image of a frozen MS. |
| D, E | Check dense and selected visibility reads respectively across the full chain, both standalone and selfcal images, plus corresponding solution arrays. |
| F | For unpacking check every flag consumer. For swapping check the on-disk byte order of each MS and caltable first. |
| G, H | Check every caller using parallel reads for G, all supported read paths for H. Include thread-scaling rows. |

### #607 release timings

The export's [harness](../tools/release_timing.py) and
[checklist](results/release-timing/README.md) still say #407. I could not verify #607's final
schedule. For full UHF D repeat the 0.7.0 and candidate pair from identical fresh copies through
flag, calibrate, apply, image and selfcal, with stage CPU, wall, RSS and read breakdowns. For the
cut protocol repeat dev-cal and dev-img-3k where affected. Label cuts separately. Preserve the
chosen pair count, pins and configuration. This harness does no product comparison.

### [Main against 0.7.0](speed-main-vs-070.md)

Repeat R0s V/M, M/V, V/M with the tag `3e354051` and the new head replacing `fdd42285`, same wheel
route, held-out flags, warm input and 16 cores on node 1. Repeat per-stage CPU, wall, RSS and all
product hashes (144 in the old receipt). Test M2 on/off at the same head separately from changes
since the tag.

### WSClean

For current claims repeat the affected [G7 §10.6](g7-nash.md) pilot triples GC/WM and GD/WN at 16
and 1 threads with the matched 3.8 and 3.7 controls and image scores. Repeat the R0s R/RF versus
Q-conv comparisons at the corrected settings, respecting [#674](fast-subminor-674.md) and
[R3](fast-subminor-r3.md) where quoted. Do not revive obsolete depths. For
[#156](multiscale-wsclean38-156.md) run the final build on P and joined E, three pairs per case and
the scheduled P single-thread control. Preserve tuning, thresholds, scales, dirty and restored
checks. No new search solely for a reader change with identical inputs.

### [CARACal #605](caracal-rows-605.md)

These are quality rows. S can re-read and rescore the saved R2 tables with the new caltable path.
The old R2 MS is gone. C reads D calibrators on equal flags, scores solutions and corrected
sources. T applies C's solutions, takes K's flags and images scan 7. F uses its own flags,
calibration, selfcal and image. Check the [scorer](results/caracal-rows-605/rows605.py) too. If
pending, run once on the final build. If already run and inputs, products and scores match byte for
byte, retain the scores. If only the scorer exercises the new path, re-read saved products first.
Missing evidence requires repeating affected R steps from the earliest unverified input, C before
T, with F's own chain. Retain the 50-antenna stop, S/F report-only and frozen K/Q bounds. Reuse
verified controls where available, otherwise regenerate missing intermediates. These are shared
runs with no speed decision.

### Other release rows and image checks

Repeat affected costs in [#221, #155 and #134](nash-short-0801.md) if reported for the new build.
The #670 count on an identical saved cube and an MS-free minor-loop replay don't exercise M2.
Verify [#596](major-single-596.md) A/B/C, including planted sources, and any gate images made from
changed inputs by hash. The set of permitted changed images is empty.

If **any** byte changes, stop promotion, identify the first divergent read and notify the
owner. An image tolerance from an external comparison cannot waive this requirement.
If the owner separately authorizes a changed result, invalidate every dependent product back
to that read. Repeat §5 and all affected image checks above, including WSClean comparisons,
R0s and R3, C-dependent T, F, single/dual and planted images, joined and separate channels,
polarisation, line cubes and any affected UHF, S-band and batch gates. Preserve the old
failures and limits. A saved-input check is reusable only with verified identical inputs.

## 7. For the coordinator

- Review this design before opening a fresh spec run. Freeze the independent M2 format
  contract for M1 as well. Use AIPS++ Note 229 and CASA's Measurement Set and calibration
  documentation for logical fields, public casacore table and data-manager notes for what
  they actually document, and known-content tables for physical rules. Record exact sources
  per rule and mark own choices. No external document was fetched here. Keep M1 writes and
  M3 schema work separate. A new code run needs the reviewed, committed spec.
- WSL returned `Wsl/Service/E_ACCESSDENIED` before CASA started. For the next step glacier
  should supply CASA 6.7.6 or python-casacore tables with typed readbacks, manager records
  and file digests. Start with a 7-row, 5-channel, 4-correlation complex64 DATA table with tiles
  spanning 3 rows, both a full-width and a split-channel layout, FLAG and WEIGHT_SPECTRUM,
  and a unique string keyword. Encode row/channel/hand separately in real and imaginary
  words. Then include both byte orders, standard and incremental scalars, unequal cell
  shapes, undefined cells, MultiFile, and tiny G, B and K tables with typed nested and
  column keywords. Include a truncated copy as a failure control. No new CASA bytes or
  calibration-table measurements are claimed here.
- Glacier owns the commit, index and audit entries outside this run's write scope. An index
  entry could read “M2 table reads (#255), 2026-12-28. Historical bounds, public fixture
  probes and a plan to separate CPU work from storage waits. Design only.”
  Record the probe in the licence audit when integrating. The 28 December owner direction
  supersedes the plan's expert-review assumption. Expert review is not a gate. Legal review
  at M29 remains advice. No change to the plan or release files here.
