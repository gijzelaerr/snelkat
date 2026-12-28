<!-- SPDX-License-Identifier: MIT -->
# M2 · Reading Measurement Sets and calibration tables (#255)

2026-12-28 · Revised design for review · main export `cf8c58839` · No reader change or speed claim

**Count repeated reads on dev-cal and flagging first. Start the shared AipsIO and
keyword work alongside that trace.** The old full-size read timers took 27.3% of flag
wall and 15.1% of image wall. On dev-cal the sum was about 40% of wall, with overlapping
or otherwise non-additive timers. These are historical measurements and ratios (§1).
The current bottleneck, the amount of duplicate traffic and the reason for the rate
difference are **unknown**. A parser change cannot eliminate redundant caller requests.

The [M2 brief in the plan](mit-rewrite-plan.md) and the coordinator assign the Rust
table reader and both Rust and Python AipsIO to M2. All three are absent by design
from the supplied main export. The scope and the unresolved format tests still apply
there. The live issue and a newer main are outside this run. The licence work continues
even if every speed experiment fails.

## Eight decisions

| Question | Answer |
|---|---|
| How much could reading save? | Bound it per workload (§1). The single-image and selfcal bounds miss the larger full-stage fractions. |
| What is CPU work, storage wait or repeated work? | Match requests to file ranges and time only exposed intervals (§2). |
| What should start first? | P and B together, with tiled experiments now. Then C1 and C2. Defer direct fill until a measured layout qualifies (§§3–4). |
| What can be reviewed separately? | Separate checked scalar coverage from independently selected optimizations (§4). A belongs to the caller. |
| What is each part worth and what will it cost? | Use the conditional bounds and review and host budgets in §4. |
| How can a weak idea be rejected cheaply? | Run the per-part controls and the small paired screen (§§4–5). |
| What permits replacement? | Exact outputs and no slowdown on nash. A speed switch must win every pair (§5). |
| Which comparisons would need repeating? | Trace which callers changed, then apply the release matrix (§6). |

**Number key throughout.** Measured means an observation from the named receipt, supplied
profile, manifest or probe, including arithmetic on those observations. Estimated means a
counterfactual bound, cost, proposed test size, setting or threshold. Dates, identifiers,
versions, mathematical constants and section references identify sources or definitions.
Published version ranges below are specifications. Only versions explicitly observed in
fixture bytes count as measured coverage.

## 1. What the measurements bound

The following are **historical nash measurements**. For a stage of wall time `T` with
`R` seconds of reads, deleting that entire interval could save at most `R/T` and give
an old/new time ratio of at most `T/(T−R)`. This gives credit even for storage waits.
It bounds only work counted in that interval. The last column gives **estimated ceilings**
unless explicitly labelled observed. “Supplied” means the coordinator's figures recorded
in the first design, without an independent rerun.

| Work and provenance | Measured wall and attributed seconds | Estimated ceiling on that run |
|---|---|---|
| GeMClean GC, 0.7.0, 16 threads, [G7 §§8.1–8.2](g7-nash.md) | 174.1 wall, 2.2 read, 6.6 weights | 1.26%, 1.013× of whole-image wall. On the brief's 160 s denominator, 1.38%, 1.014×. Weights are separate. |
| Selfcal, 16 threads, earlier main, supplied #430 §9.2 figures | 1,568 wall, 56 solve reads, approximately 68 apply reads **and writes** (estimate) | Solve reads alone 3.57%. Even counting all 124 s gives only 7.91%, 1.086×. Subtract writes (M1) and overlap. |
| Later selfcal threading comparison, supplied #667 figures | 1,264 then 1,207 wall | Observed difference 57 s (4.51% of 1,264). Remaining read time is unknown. |
| Full flag, 8 threads, 9 Dec, supplied profile | 8,644 wall, 2,363 read. Estimated half allocation and clearing | 27.34%, 1.376× for all reads. Removing the entire memory half would save about 1,182 s, 13.7%, 1.158×. Some allocation is essential. |
| Full image, same profile | 4,724 wall, 714 read on one core | 15.11%, 1.178×. With eight workers and perfect scaling of **all** 714 s, at most 625 s (13.2%) saved. |

The two full-size profiles predate fixes. Do not transfer percentages between cuts, subtract
the 57 from 124 or infer storage time from a thread count. No separate caltable fraction was supplied.

G7's phase medians in §8.2 sum to 160.2 s, consistent with the brief's 160 s. Major cycles
(72.9 s), PSF (39.5 s) and initial dirty (19.1 s) dominate. For the whole run use the
measured wall median in §8.1. A sum of medians need not equal a median of totals. The
cause of the 13.9 s difference is unknown. Don't assign the difference to reading.

### Another clue from the release cuts

**Measured on nash.** I rechecked the [three new-arm receipts](results/release-timing/0.7.0.json)
of the [21 December comparison](results/release-timing/README.md), 36 threads, exclusive.
The build labelled 0.7.0 there was `2fea8783`, before the tag. For each
`runs["0.7.0-i"].result` take the named fixture's stage under `stages`, for i = 1, 2, 3
in order. GB uses decimal units.

| Stage | Wall s | Read timer s | Stage profile `io.rchar` / `io.read_bytes` |
|---|---|---|---|
| dev-img-3k image | 425.1 / 430.5 / 433.8 | GeMClean 4.982 / 5.094 / 5.094 | about 16.56 GB each / 0 each |
| dev-cal calibrate | 212.4 / 217.2 / 218.4 | sum of 11 terms 87.842 / 88.873 / 85.790 | about 81.71 GB each / 16,384, 16,384, 20,480 bytes |

**Measured ratios from those receipts.** Dividing stage `profile.io.rchar` by the indicated
timers gives 0.930 / 0.919 / 0.952 GB/s for calibrate and 3.324 / 3.251 / 3.251 GB/s
for image. The calibrate read sums divided by stage wall are 41.36 / 40.92 / 39.28%.
K and Gpol have the largest median read timers (34.076 and 20.241 s). The sum of
`terms[].seconds.total` is 249.169 / 254.859 / 256.393 s, exceeding wall every time.
The excess may include overlap. Its cause is unverified. Stage traffic covers more than
the named timers, so these ratios measure neither parser throughput nor available savings.
The receipts lack a column-size inventory, unique ranges and attribution to solution
tables versus visibilities. They cannot establish repeated reads.

The profile counts bytes returned by calls and bytes charged to storage in different fields
([stage counters](../python/snel/core_stage_profile.py)). This is consistent with largely
cached reads in the measured scope. Other files, processes and mapping faults need separate
accounting. Even `io_wait_seconds` (9.9 / 9.2 / 11.0 s for calibrate) can include writes
and other tasks. The [release harness](../tools/release_timing.py) uses cgroup I/O pressure
or a blocked-state estimate. These counters do not isolate MS storage waits.

## 2. What to profile before building

**P, proposed for the host coordinator.** Freeze the current build, fixture digests and
configuration. Begin with dev-cal (K and Gpol first) and a flagging trace. Before timing
any parser work, inventory each input and intermediate by table, column, manager and
generation. Record populated shapes and types, packed payload sizes, allocated file sizes
and shared buckets or tiles. Attribute only the portions requested. Keep the evidence
separate from §1.

For each column and unchanged generation, sum requested logical bytes with multiplicity
and compare with the union of requested cells and slices. Separately sum returned file
bytes and union the corresponding byte intervals by stable file identity across handles
and processes. Split at writes or invalidations. Reconcile that total with stage `rchar`,
keeping unrelated files, metadata, read-ahead and mapped pages separate. Report sums,
unions, excess and sum/union where defined. Repeated selections, read amplification from
tiles, and physical reads are different quantities. Comparing 81.71 GB with the size of
a whole directory cannot distinguish them.

If identical requests dominate, replay with and without redundant caller requests on
immutable data. Verify the same outputs and time saved after retention and invalidation
costs. Send any caller fix to a separate issue. If distinct payload dominates, profile
the exposed read work below. Neither result blocks the licence work.

1. Record read requests at the **caller**. Include Python, direct native imaging, caltable
   loads, subtables and read portions of apply separately from writes. Use the existing stage
   profiles, calibrate terms and image reports. The [Python profiler](../python/snel/core_profile.py)
   times the outer operation and counts nested bytes. Trace a sample of complete calls too.
   Log open/close, table kind, manager, column, type, shape, range or list, duplicates, slice,
   output bytes, cache hits, worker count and timing, without data values. Reconcile against
   stage wall, including overlaps with solve, write and other readers.
2. Extend the [dev-cal trace to dev-smoke and dev-img-3k](../docs/agents/dev-fixtures.md)
   and one R0s solve/apply trace. At the next staged full D run capture flag and image at their
   actual sizes, alongside 8-thread historical controls if affordable. Record working set,
   socket and process placement. A cut cannot settle whether the full working set fits in RAM.
3. Replay identical reads from immutable copies. One pass after proven cache residency,
   another on an independently staged cold input with physical reads verified. Record
   per-process and descendant user/system CPU, on/off-CPU samples, read counts and lengths,
   returned bytes, distinct requested file ranges, page faults, storage read/write counters,
   device bandwidth and queueing, peak RSS and memory traffic. Separate opens, indexing,
   allocation/first touch, copying, unpacking, swapping, gathering, handoff and worker waits
   as far as observable. Use OS events, counters and public call boundaries. Mark residual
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

## 3. What the public descriptions and fixtures establish

### Format sources and coverage

I read the relevant sections on the original pages.
[AIPS++ Note 229, Kemball and Wieringa, eds. (2000)](https://casacore.github.io/casacore-notes/229.html)
defines MS v2.0. Use §§5–5.2 for MAIN and subtable keywords, §5.4 to follow
`DATA_DESC_ID`, and §§5.13 and 5.16 to check correlation and channel counts. Test DATA,
FLAG and spectral weights against that logical shape. The Python axis convention and the
file offsets need independent checks. A DATA column alone cannot establish MS semantics.

[Casacore Note 260, van Diepen (2017), *CTDS File Formats*](https://casacore.github.io/casacore-notes/260.html)
is the physical reference. The review's distinction holds. Several headings have no
format text. Even where fields are listed, validate the version and byte order on known
inputs. Section numbers in the table below refer to Note 260. **Measured** entries are
byte signatures or value checks from [probe.py](results/mit-design-m2/probe.py) below.
Everything requested in the last column beyond those checks is a **proposed experiment**.

| Layout | Public description | Measured example or experiment needed |
|---|---|---|
| AipsIO framing and primitive values | §2, field level | Check lengths, nesting, truncation, order and scalar widths against tagged records. |
| Array | §2.1, v1–3 | Vary rank, shape, legacy origin and empty dimensions. |
| IPosition | §2.2, v1–2 | Measured v1 on the tiled set. Obtain a wide v2 example. |
| Block and vector | §2.3, Block v1 | Vary counts, element types and zero length in known indices. |
| Ordered map | §2.4, SimpleOrderedMap v1 | Compare vacant spans before and after column deletion. |
| TableRecord and RecordDesc | §2.5, v1 and v1–2 respectively | Measured v1 and v2 markers. Test the typed trees in §5. |
| PlainTable, `table.dat` | §3.1, Table v1–2 | Measured v2. Check legacy keyword placement, large row counts and the order conflict below. |
| TableDesc and column descriptors | §3.1.1, TableDesc v1–2 | Measured v2. Vary direct, fixed and variable cells and column keywords. |
| ColumnSet and manager bindings | §3.1.2, implicit v1, explicit v2 and v3 fields | Measured v2 on the tiled set. Verify changes to manager numbering, later storage options and long counts. |
| `table.info` | §3.2, text | Compare type, subtype and extra lines on MS and solution tables. |
| `table.lock` | §3.3, sync v1–2 | Measured v1 marker. Test reopen, lock contention, change counters and large tables. |
| StandardStMan | §3.4.1, header v1–4, SSMIndex v1–2 | Measured v3 and index v1 in r0-base. Exercise bucket, heap and index changes in the removed-column set. |
| IncrementalStMan | §3.4.2, header v1–5, ISMIndex v1–2 | Measured v5 and index v1 in t06-ism. Vary runs and row widths. The endian field's version condition is garbled in the original. Verify it by version. |
| TiledColumnStMan | §3.4.3, overview only | Measured outer v1 and inner TiledStMan v2 markers. Test split, partial and full cells independently. See tcol below. |
| TiledShapeStMan | §3.4.3, overview only | Measured v1/v2 as above. See tshape. Change the order in which shapes recur and leave gaps. |
| TiledCellStMan | §3.4.3, overview only | Measured v1/v2 as above. See tcell and t05. Change individual cell shapes and definedness. |
| TiledDataStMan | §3.4.3, obsolete | If encountered, obtain a legacy table and record the public result or refusal. |
| AipsIOStMan | §3.4.4, heading only | Obtain a bound table with scalars and arrays if required. AipsIO framing alone is insufficient. |
| Indirect array file | §3.4.5, indirection only | Vary lengths, missing cells, shared values and offset widths independently in standard and incremental tables. Correlate changed references with changed payloads. |
| ForwardColumnEngine | §3.5.1, heading only | Compare a forwarded selection and its source, including refusal. |
| ScaledComplex | §3.5.2, heading only | Request known scaled values and record supported behavior or refusal. |
| VirtualTaQLColumn | §3.5.3, heading only | Capture the result or refusal of a known expression column. |
| RefTable | §1 overview, §4 heading | Save reordered and repeated selections, then compare against the parent. |
| ConcatTable | §1 overview, §5 heading | Cross the join between unequal row counts and check subtable references. |
| MultiFile v1 | §6.1.1, field level | Require a version-confirmed container with discontinuous blocks and header extension. |
| MultiFile v2 | §6.1.2, field level | Compare nested and flat containers, continuations, packed indices and checksum settings. |
| MultiHDF5 | §6 overview, §6.2 heading | Obtain a paired plain and container example or pin the refusal. |
| Calibration tables | Neither note defines the full calibration schema | Use typed G/B/K readbacks (§5) and keep schema decisions with M3. |

**Scope before freeze.** The measured versions are the minimum demonstrated inventory.
There is no production census in the export. Have P list, for each dev and user MS,
subtable and caltable, the producer, table kind, container version, manager binding, header
and index versions, storage order, shapes and current public success or refusal. Separate
producer version from format version. Require a matching known-content case for each
supported combination and a refusal test for unsupported ones. Unknown tags or mismatches
block sign-off for that layout. A listed public version is no commitment to add support.

### Measured on glacier, Windows

I ran the public snelkat 0.7.0 PyPI wheel on the supplied fixtures from the export root.
The probe uses `core_ms.open_table`, `nrows`, `colnames`, `description`, `getcol` and
`getcol_rows`, and reads table data files. No timing, random input or pipeline run.
Set `$wheelPython` to the isolated wheel interpreter.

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

The original **815** positive comparisons checked shape, dtype and C-order array bytes,
or each string's UTF-8 bytes in order. The edge oracle stores Boolean values as uint8,
checked for 0 or 1 before conversion. JSON values cannot certify arbitrary floating-point
payloads. The wheel's table descriptions on the sampled cases didn't expose a keyword map.

Two direct byte observations explain why the layout test matters. In `r0-base/table.f0`
the first seven 16-byte W rows start at offsets 597 through 693 in steps of 16. Row 7
starts at 1,109. A full-column copy starting at 597 would read unrelated bytes. In
`t05-tcellsm/table.f0_TSM0` the twelve little-endian float32 values of row 2 occur in
logical order at offsets 48, 52, 64, 56, 60, 72, 80, 84, 96, 88, 92, 104. Each searched
sequence was unique in its file. These examples disprove a general contiguity assumption.
They supply neither a format rule nor evidence that the current code makes such a mistake.

### Measured tiled cases and a failed contiguity assumption

The supplied [README](results/mit-design-m2/casacore-tiled/README.md) gives the values.
The [manifest](results/mit-design-m2/casacore-tiled/manifest.json) records python-casacore
3.8.1 on glacier under WSL, a successful writer readback for each table, Python cell
shapes and **requested** tiles. I checked the listed files and formula against the
wheel and tested candidate placements directly against the payloads. The following
numbers are measured on those files. Shapes in the cell column are in Python order.
The last shape column uses fastest file axis first, then the other cell axis, then
rows where present. It gives a matching `IPosition` signature and placement for these
files only. The probe uses explicit fixture hypotheses, without deriving a general
manager decoder.

| Table (.tab) | Rows and cell | Requested tile | Placement consistent with bytes | Payload file suffix and bytes |
|---|---|---|---|---|
| tcol-c8 | 12 × (4,16) | (4,8,5) | (4,4,5) | TSM0 7,680 |
| tcol-f4 | 12 × (4,16) | (2,16,3) | (2,4,3) | TSM0 3,072 |
| tcol-b | 12 × (4,16) | (4,16,4) | (4,4,4), low bit first fits | TSM0 96 |
| tcol-c16 | 9 × (2,7) | (2,7,4) | (2,2,4) | TSM0 3,072 |
| tshape-c8 | 10 cycling (4,8), (4,12), (4,16) | (4,8,4) | (4,4,4) by shape, original order within shape | TSM1 1,024 / TSM2 1,536 / TSM3 2,048 |
| tcell-f8 | 6 × (3,5) | (3,5) | (3,3) per cell | TSM0 864 |
| tshape-f4-fixed | 7 × (4,32) | (4,32,2) | (4,4,2) | TSM1 4,096 |

**Results.** All 68 single-cell and 6 fixed-shape whole-column checks passed. On tcol-c8
both 3-row ranges starting at rows 4 and 9, gather `[11,0,5,5,4]` and a slice of the first
Python cell axis passed too. That is 78 additional byte comparisons, 893 positive
comparisons in all, plus the 9 expected refusals. Separately, all 3,880 live payload
values matched the formula at the tested placements, including expanded Boolean bits.
The check covers file sizes and skips unused slots. Some formula values repeat, the
complex components are dependent and the Boolean pattern is periodic. Agreement does
not uniquely identify an encoding.

**Why a row copy fails.** On tcol-c8, `getcol` returns (12,4,16), the descriptor gives
(16,4), and `chans=slice(1,3)` on 3 rows returns (3,2,16). For zero-based Python
`(r,i,j)`, the measured placement is consistent with this byte offset into `table.f0_TSM0`.

```
8 * ((((r // 5) * 4 + j // 4) * 5 + r % 5) * 16 + i * 4 + j % 4)
```

A contiguous copy of row 0 failed byte comparison. Byte 32 starts (0,1,0), while
(0,0,4) starts at byte 640. Strips of 4 complex values advance together, then the file
continues on another cell axis. The final row group contains 2 live rows. The layout
explains the failed copy. It says nothing about current reader performance. No supplied
numeric example establishes a general full-width complex64 row fast path.

**Open order conflict.** On all 7 files the big-endian Table v2 header word after
the row count is 1. [Note 260 §3.1](https://casacore.github.io/casacore-notes/260.html)
labels that value big-endian. The wheel reports little-endian and the payloads of all
6 numeric tables match explicit little-endian words. The r0-base and t06-ism manager and
index markers match little-endian fields despite the general canonical description in
§2. Do not infer any universal flag mapping. The cause is unknown. Resolve by varying
only the writer's endian option and recording its public readback and the bytes of
each stream (§5).

Each `table.dat` contained one length-prefixed `NOTE` marker and one length-prefixed
`values: see README.md` string and stayed byte-identical across the reads. This checks
a sentinel and immutability only. Typed keyword access remains untested.

## 4. Parts to review and stop independently

These designs, budgets and screening thresholds are proposals. Use a test harness selector with
the present backend as default. Compare each part alone with its parent, then the whole
candidate with the same main build. Record the actual routed calls and bytes. Every speed
option must be independently switchable. Route by declared capability **before** a read.
After a read starts, return its error. Never retry a failed read with the other backend.
In a complete replacement test force the new path for everything and fail on any old call.

**Start P and B together.** P measures demand. B first opens a tiny read-only
PlainTable, validates AipsIO framing, `table.dat`, typed table and column keywords,
row counts and bindings, and checks them against independent snapshots. Include a
malformed record and a fresh open after change. Share the format contract with M1.
Proceed to checked StandardStMan (C1), then IncrementalStMan (C2). Keep the tiled
experiments running independently. No hot layout is established on current main.

**First tiled test, after B.** Use tcol-c8 for serial placement and scattering across
the boundaries in §3. Predict all live offsets from the proposed metadata rules before
comparing with the known values. Include a withheld geometry from a separate writer
run to disprove rules fitted to the manifest. The supplied tables contain only DATA
and a common NOTE. They lack a verified full-width complex64 control, a matching
multi-column MS, uniquely labelled coordinates, typed keyword readbacks, a matched
opposite-endian case and a truncation control. The additional fixtures are specified
in §5. Do not make tiled work the prerequisite for checking B.

**D is conditional.** After proving scalar placement, use P to pick an actual common
fixed native-endian full-channel, full-correlation layout. Test direct fill only on
runs where input and output advance together. Check sizes, coverage, defined cells and
disjoint destinations before publishing an owned array. A short read aborts the
whole result. No uninitialised Python object, borrowed mapping or unchecked read into
uninitialised memory. Keep this path independent of the general row scheduler.

For the full Rust reader, separate the immutable typed table description from each request.
Resolve the logical row, channel and correlation selection to checked source extents and
destination indices. Let each manager supply its own extent mapping. A file view translates
logical offsets to physical runs, splitting at container boundaries. A scalar executor and
an optimized one consume the same validated plan. Keep the plan bounded by a row window.
Compare the scalar mapping independently with the external oracle before using it to test
an optimized executor. Share typed metadata rules with the Python interface so a caltable
keyword is checked just as strictly as an MS cell.

Use §2 to measure each `x` in exposed seconds on eligible calls only. For a percentage
of stage wall use `100 × saving/T`. Bounds overlap and must not be added. All savings,
test settings and hours in this table are **estimates**. Review hours are human time.
Host hours are elapsed time for later checks and pairs on cuts. Excluding implementation,
queuing, full-size profiling, new fixture production and release repeats, the M2 subtotal
is **36–57 review hours and 9.5–19 hours on nash**, counting both F switches separately.
This includes P and excludes the independent caller proposal in §7.

| M2 part and optional optimization | Estimated upper bound | Cheap stop test outside nash | Review h | nash h |
|---|---|---|---:|---:|
| P · caller trace and replay, diagnostics off | Zero by itself | Replay the tiny fixtures. Stop if order, output digest or byte counts disagree, or if enabling tracing perturbs the timing conclusions. | 2–3 | 1–2 |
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

### Additional fixtures for the spec

**Proposed settings, all estimates.** Glacier supplies independent tables through the
public python-casacore or CASA interface. Preserve producer version, generation recipe,
manager and actual shape reports, file hashes, and typed readbacks for each. Record the
requested and observed geometry separately. Keep the expected bytes independent of both
snelkat paths. A missing oracle leaves a gap.

- **Geometry.** Write 7 rows × 5 channels × 4 correlations, 3 rows per tile, with
  full-width and split-channel variants. Request Python cells (5,4), then verify logical
  axes from the writer and on-disk order with asymmetric coordinates. Use both a
  single-column control and DATA, FLAG and WEIGHT_SPECTRUM together. For zero-based
  row `r`, channel `c` and hand `h`, use exactly representable complex64 components
  `1000*r+10*c+h+1` and `-(100*h+10*r+c+1)`. Vary one coordinate at a time. Include
  an odd flag tail, mixed and undefined cells, a held-out tile size, a cut crossing
  row and channel boundaries and a truncated copy.
- **Keywords.** Add distinct table and column labels, nested and empty records, a
  typed multidimensional array, units, measure and subtable references. Include tiny
  G, B and K tables with known solution metadata. Capture the writer's typed readback
  and an independent length-delimited reference tree. Compare old and candidate
  consumers with that tree and check the source bytes before and after. Exercise both
  Rust and Python interfaces. A key name found in a file cannot pass this test.
- **Order.** Recreate the same values explicitly big- and little-endian for standard,
  incremental and tiled managers. Include asymmetric integer and floating words.
  Vary only byte order within each pair. Verify the writer honored the request from
  payload bytes. Record the raw table word, manager and index fields and data separately.
  Require decoded native bytes to match the oracle for both orders. An unverified or
  ignored option leaves the case open.
- **Exact bits.** Populate binary32 and binary64 arrays by viewing unsigned words as
  floats. Include positive and negative zero, adjacent finite values, subnormals,
  infinities and quiet NaNs with distinct payloads. Set complex components independently.
  Save original words and compare writer readback, file words after the verified order
  conversion, and returned buffer bytes. If the writer canonicalizes a pattern, record
  the loss and require a preserving fixture before claiming coverage. Keep binary
  references outside JSON. Check packed bits across byte boundaries with a nonperiodic
  pattern.

### Correctness for both gates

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

For each optional speed arm require a measured removable cost on current main before
implementing it. The following screen and pair counts are **proposed settings
(estimates)**. First check correctness. On glacier (Windows, indicative only) use tiny
tables, then a 4,096 × 256 × 4 complex64 synthetic array (32 MiB), seed 255 for
permutations. Run five alternating warm pairs, time the whole request including
validation and handoff, batch to at least 0.2 s per arm and keep raw observations.
Use four workers at most in a shared sandbox. Stop that optimization if the target
loses or ties in three pairs, if a control slows by over 5% at the median, or on any
unexplained result. A tie here cannot reject the mandatory reader. No speed claim
follows from this screen.

For the full replacement and each surviving option, preselect the most affected
caller replays and stage cuts from P. Include dev-cal and a flag workload, the image
control, and affected caltable and selfcal paths. On nash, exclusive, match CPU and
memory placement, build options, inputs and thread count. Alternate old/new, new/old,
old/new. Use 16 threads for the primary cut and a one-thread control. Record warm
and verified storage-bound results separately. Preserve commands, wheel and input
digests, cache evidence, CPU, peak RSS, physical bytes, output hashes, pair ratios,
medians, ranges, failures and rejected arms. Run repeated old/old controls first to
measure noise. Compare options with their parent and report against current main too.

**Two gates, owner decision of 2026-12-21 as relayed by glacier.** The decision
supersedes both the plan's 10% allowance and the first design's faster-only replacement
rule. The following paired decision procedure is proposed for review before timing.

1. **Replace GPL with MIT when correct and no slower on nash.** Force the entire MIT
   path and compare the intended default with the unchanged GPL baseline. Include
   a control with every optimization off. Any enabled option must also pass gate 2.
   Require every correctness check above, no old calls, and no regression on any
   affected replay or stage cut. Use the median paired candidate/baseline wall ratio
   per workload and condition, at most 1, with no averaging away a loss. Equality
   passes. Faster is the aim. Repeat noisy or order-sensitive comparisons before
   deciding. An unresolved comparison stays open.
2. **Enable an optional speed switch only when correct and faster in every pair on
   nash.** Compare on against off on the same MIT parent. On its declared target each
   of the three fractional wall reductions must exceed the largest absolute fractional variation
   in the matched off/off controls. A tie or mixed result leaves it off. Require no
   regression on affected end-to-end cuts or controls, then retest the chosen combination.

For both gates preserve the memory budget and supported workloads. Failure of an
optional switch does not hold up a qualifying scalar replacement. A faster read alone
cannot establish a faster pipeline. The §4 budgets assume short replays and one
affected stage cut per optimization, with shared fixtures and controls. Budget
full-size profiling and release protocols separately.

## 6. If included in 0.8.0

**I recommend leaving M2 out of the 0.8.0 measurement build.** The speed decision belongs
after release. If a switch ships off, check routing on a diagnostic run and hashes on
the exact release binary. No scientific comparison needs repeating solely for an inactive switch whose
outputs are verified unchanged. Use the shipping wheel for release timings. If an active
switch arrives after timing, repeat affected paired timings even when every byte agrees.
Old commit-specific results remain valid for those commits only.

Use the call log from P to narrow the following repeat set. Without coverage evidence assume
all MS-consuming stages are affected. Rebuild downstream inputs unless verified identical.
The linked protocols supply the historical settings and measured counts. Proposed repeat
counts and settings are estimates pending confirmation of the release schedule.

| Part activated | Where to check for affected release measurements |
|---|---|
| P | No timed run should carry the diagnostic instrumentation. Repeat any contaminated pair. |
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

### Separate caller issue for glacier to file

**A, consecutive row lists.** This changes a caller and has no dependency in either
direction with M2. For one fixed-shape numeric column and all channels, compare a
nonempty consecutive increasing row list with the equivalent range at the public
boundary. Include validation and the overflow-safe adjacency scan. Preserve errors,
pending writes, cache order and accounting. Reject gaps, repeats, reversed lists,
out-of-bounds rows and uncertain shapes from the specialization.

**Estimates.** Try lengths 1, 7, 128 and 4,096 with the rejection controls. At most
the excess list processing on exact runs is removable. Stop if lists are rare, ranges
already used, or the scan consumes the difference. Allow 1–2 review hours and 0.5–1
hours on nash separately. If pursued, apply the optional gate and check consecutive
lists in flag, calibrate, apply, selfcal and #605 scoring. Exempt range-only imaging
only after tracing. Glacier owns issue filing. No issue action here.

### Clean-room evidence and remaining work

- **Audit still open.** The first run's exclusion list did not cover the writer.
  Neither its raw command log nor the review's earlier audit JSON is in the supplied
  M2 directory. This run's log is collected externally. I opened no reader or writer
  implementation. A declaration cannot clear the earlier run. Before using this
  material for the spec, glacier must rerun both raw log checks, retain the original
  exclusions and add the writer basenames in [review M2-2](results/mit-design-m2/REVIEW-1.md).
  Match case-insensitively on decoded commands and file accesses including bare names.
  This combined pattern covers both sets of basenames.

  ```text
  (?i)(?<![a-z0-9_.])(?:(?:ms|aipsio|ms_write|ism|multifile|tiled)[.]rs|_aipsio[.]py)(?![a-z0-9_.])
  ```

  Check expanded paths and bulk reads too. Retain the log digests, patterns, all hits
  and their dispositions. An actual open disqualifies that run for the affected layout.
  If the logs cannot establish clearance, withhold the affected evidence from the spec.
- **Forbidden sources.** Exclude the GPL reader and writer, implementation notes, all
  upstream source, radiomesh and `casa-formats-io` (LGPL, review M2-7), including its
  code, tests and derived format explanations. Keep the original clean-room exclusions
  in force. This revision used the two original publications, the supplied review and
  project evidence, fixture bytes and public wheel calls. No installed code inspection.
- **Next evidence.** The first run reported `Wsl/Service/E_ACCESSDENIED` before CASA
  started. This revision used the supplied tables without starting WSL. Glacier can
  supply the remaining §5 cases and the version inventory in §3. Freeze the shared
  format rules with source or experiment per rule after review, before an independent
  implementation run. Keep writes in M1 and schema work in M3.
- **Integration.** Glacier owns the commit and any missing index and licence-audit
  rows for the existing note and probe. The earlier owner direction of 28 December
  made expert review advisory. Legal review at M29 remains advice. No plan, release
  file, default or implementation changes here.

### Changes after review 1

I agree with all M2 findings. The public version ranges and a matching placement on
these examples do not establish production coverage.

| Finding | Action |
|---|---|
| M2-1 | Checked both original publications. Added the layout inventory, tiled measurements, missing controls and order conflict. Start B beside P. |
| M2-2 | Expanded the audit scope to the writer. Log verification remains with glacier and blocks use of uncleared evidence. |
| M2-3 | Led with full flag, full image and dev-cal and separated summed timers from exposed time. |
| M2-4 | Recomputed the traffic ratios. Count duplicate selections and repeated file ranges before attributing cost. |
| M2-5 | Moved A to its own caller proposal outside the M2 schedule, gates and subtotal. |
| M2-6 | Added raw placement and sentinel checks and specified typed keyword, paired-endian and binary payload fixtures. |
| M2-7 | Explicitly excluded the independent LGPL reader. |
| Owner decision | Replaced the single speed rule with separate replacement and optional gates in §5. |

### Revision log

Measured on glacier using the local system clock (Africa/Windhoek).
Started 2026-12-28 08:58:50 +02:00. Finished 2026-12-28 09:08:06 +02:00.
