<!-- SPDX-License-Identifier: MIT -->
# M4 round 6 · where test 2 spends its time

**All measurements, models and comparisons are indicative on glacier, a shared
Windows host with 16 logical processors.** Diagnostic synthetic calls only.
[Split tables](tables6.md) include each direction at both worker counts.
The trial stays off. There is no proposed result change or speed claim.

## Findings and changes worth testing

The full-call loss has two different causes at four workers. On the
smaller image, repeated passes over the samples and serial staging keep
the other workers idle. On the larger image, every extra plane repeats
large strided copies and whole-field phase and image passes. The wheel's
individual internal stages remain unknown. The attribution below pairs
M4 spans with the wheel's measured sensitivity to sample and plane counts.
All numbers here and below are indicative, shared glacier, Windows.

The following comparison uses **uninstrumented** M4 means and wheel
automatic medians in ns/visibility, D then V. In contrast, the last two
columns use instrumented M4 minus fitted wheel terms. They exclude
the residual. The [full tables](tables6.md) include all directions,
residuals, repeat ranges and checks on these estimates.

| Size / bits / workers | M4 off D / V | Wheel D / V | Count excess D / V | Plane excess D / V |
|---|---:|---:|---:|---:|
|1024 / 32 / 1|807 / 802|668 / 654|71 / 78|150 / 231|
|1024 / 64 / 1|1391 / 1339|1016 / 958|136 / −53|334 / 284|
|4096 / 32 / 1|4730 / 4585|2844 / 2690|−79 / 75|2626 / 2539|
|4096 / 64 / 1|7393 / 7145|4659 / 4353|−123 / −427|3938 / 2730|
|1024 / 32 / 4|596 / 550|256 / 252|290 / 236|67 / 57|
|1024 / 64 / 4|920 / 851|382 / 350|332 / 317|172 / 159|
|4096 / 32 / 4|2135 / 2015|932 / 884|198 / 170|967 / 1041|
|4096 / 64 / 4|3557 / 3423|1559 / 1462|226 / 180|1547 / 1919|

**1024, four workers.** In f32, planning alone takes 155 / 130 ns
per visibility. Record construction adds 71 / 65, sorting and binning
100 / 96. Together they exceed the entire wheel's count slope of
156 / 158. Only 28 / 30 goes into the M4 packets in worker equivalents.
In f64 the same preparation takes 262 / 273, and serial tile staging
including D flushes takes another 138 / 108. The count excess shrinks
markedly or reverses at one worker. The whole-call idle estimate is
42–54% on M4 at four workers here, against 10–20% on the wheel.
The sorted one-plane test omits the main preparation costs and the
joins between batches.

* [Planning](../src/control/planner.rs) scans all live samples once
  for geometry and again for each distinct spacing. The counters show
  four spacing scans for f32 and three for f64, taking 78–129 ns/vis
  at 1024. Fixing the returned row needs one scan at 23–24 ns/vis.
  Test computing the exact occupancy masks for all feasible spacings
  in one partitioned pass, combining masks by bitwise OR. Keep the
  original scoring and tie order. Check plan equality, including
  masks and sparse gaps. Fixing a row for users would bypass selection.
* [Record creation](../src/control/tiled.rs) runs serially. In the
  [sort](../src/control/counting.rs) the serial permutation alone costs
  57–66 ns/vis at 1024. Test filling records in parallel by input stripes,
  then a stable scatter into disjoint prefix ranges. Account for the extra
  buffer under the memory budget. Also test scattering compact indices
  followed by contiguous construction if a second record array cannot fit.
* Tile staging and flush are serial around each batch of up to 16
  groups. There are 1,920 and 3,353 such joins at 1024. Only 45–48%
  of sampled worker slots inside dispatch were in packets. The largest
  tile in each batch alone limits uniform-work occupancy to 77–84%.
  That bound does not explain the entire gap. Test a deeper work queue,
  parallel read-only V staging and buffered D contributions with ordered
  commits for overlapping halos. Keep the sample order within each tile.

**4096, both worker counts.** At four workers M4's row, column, phase
and image spans alone take 1532 / 1599 in f32 and 2470 / 2759 in f64.
They exceed the entire public wheel calls. In one-worker f32, transpose
alone takes 1916 / 1948 against 597 / 608 for FFT work. At four workers
the corresponding costs are 544 / 532 and 148 / 143. In f64 the
four-worker costs are 891 / 896 and 399 / 395. These are direct
M4 observations even if the external fit is discarded.

* M4 assigns support on **signed** w. Changing w alone to its absolute
  value at fixed row and grid reduces the 4096 counts from 15 to 11 and
  17 to 13. The corresponding plane spans fall by 353 / 380 and
  457 / 482 ns/vis in the diagnostic. Wheel plans stay at 10 and 13
  under that sign change. Thus signed coverage explains part of the
  difference. The external calls cannot establish the wheel's algorithm.
  Even the positive f64 M4 plan retains a 7168 side versus 5346 at
  equal plane count. Test conjugate symmetry for real skies by reversing
  all three coordinates for negative w, conjugating data and reversing
  that mapping on predicted samples. Validate shifts, flips, selection,
  odd footprints, adjoint and changed summation order (O71, O75).
  Separately test tighter validated padding and spacing under O12–13.
  Neither proposal was implemented or validated here.
* [Column transforms](../src/control/plane.rs) move each retained
  column through a 16-column strip twice, even for sparse rows.
  For 4096 f64 those passes touch 17 × 7168 × 4096 complex elements
  in each direction. Loading the strips alone costs 574 ns/vis for
  both D and V. The column workers are occupied 89% of the time.
  Test a cache-blocked transpose with the second layout retained
  through phase application, removing the return copy for D and
  its reverse for V. Check transform sign, periodic indices, bytes
  and working storage. The exact hardware cache-miss share is unknown.
* The phase array is written then reread on every plane. At four
  workers f64 phase costs 461 / 455 and accumulation or embedding
  423 / 541 ns/vis. Two full restarts account for 148 / 146 within
  phase. Test fusing recurrence with the pixel pass, preserving restart
  points and compensated sums. Check for eliminating separate full-grid
  clears by proving every later read is initialised. D clears cost 308
  in f64. Merely retaining the allocation would leave these passes.
* The fixed row ranges are unevenly active. At 4096, 17,445 of
  92,160 possible f32 row transforms and 24,783 of 121,856 f64 ones
  actually run. Only 45–47% of row worker slots are sampled doing
  transforms or padding. Test partitioning by active-row count with
  disjoint scratch. The measured row gaps include scheduling.

**Limits and nulls.** Pool setup took 80–172 µs at four workers, outside
the wall. The cold D correction build took 20–22 ms at 1024 and
276–279 ms at 4096. Every measured D and V hit in about 1–2 µs.
Neither explains the warm gap. The automatic 1024 f32 positive control
also changed width and grid and V did not improve. The fixed-row pair
isolates that confound. There was no stable standalone wheel planning
or startup delta. For example the four-worker 1024 f64 D forced outlier
of 631 ns/vis gives a negative mean search estimate. Keep it.
The cubic model misses the one-worker f32 4096 V count slope by 235
ns/vis. For one-worker f64 4096 V the plane estimate ranges from 2593
to 4869 and the residual is −671. That split is unreliable. No negative
fit term represents negative work. Shared load, changing occupancy
and nonlinear costs cannot be disentangled here. Even the off walls
differ from round 5 on these same inputs. Use no cross-run time ratio
as a speed claim.

## What was measured

Same test 2 as [round 5](README.md), using the saved [input and output
digests and plans](full5.txt). Seed 259, 64 hour angles, 1,032,192 live
wavelength triples, one unit-scale channel, contiguous inputs, unit weights,
v and w flipped, field width 0.02048 rad, signed w in [−20817.7444, 20747.4504].
D is gridding. V predicts from **that call's own D**. The round trip includes
the public wrappers, options, validation, allocations, the native work and
returned arrays and information. All ratios use the same denominator of
1,032,192 even for shorter or longer diagnostic arms. f32 uses 1e−4 and f64
1e−6 except for explicit accuracy sweeps. All walls use monotonic clocks.
Hashing, checking, input generation, worker selection and profile reduction
are outside the call.

| pixels | bits | M4 width / side / planes | 0.7.0 width / side / planes |
|---:|---:|---:|---:|
|1024|32|7 / 2048 / 15|6 / 1694 / 9|
|1024|64|8 / 2560 / 19|8 / 1800 / 11|
|4096|32|8 / 6144 / 15|7 / 6160 / 10|
|4096|64|10 / 7168 / 17|11 / 5346 / 13|

### M4 clocks and worker profiler

[Generator](instrument6.py) requires `--timers` to make a local copy in
ignored `target/observe6`. No edits to the Rust crate, planner, scalar,
Python wrappers or their defaults. [Monitor](monitor6.rs) records elapsed
ns, calls and maximum ns per region and per worker. Wall and worker
tags are separate. The [runner](profile6.py) samples those tags from a
separate thread with a seeded 0.55–1.35 ms sleep between samples. It
samples M4 only. This estimates occupancy independently of integrating the
clocks. It cannot distinguish preemption inside a task from computation.
Tags are read independently so a sample may straddle a transition.

Each setting starts with a new pool per build and an untimed-for-comparison
D,V warm-up per build. The ordinary build runs first, then the timed build.
Reverse that order on odd repeats. Average two measured calls per direction
at one worker and three at four workers. Keep warm-up, ranges and both walls.
The off build has no sampling symbol. Compare plans and SHA-256 against
round 5 and compare dtype, shape and **every output byte** of both builds
against the off warm-up, including cold versus hit and all repeats. This
covers the benchmark fixtures. See [one](m4-6-1.txt) and [four](m4-6-4.txt).
It does not exercise application manifests (O78).

The first table adds to the instrumented wall up to rounding. The other
tables show overlapping detail. All times are ns per baseline visibility
unless the heading gives a different unit.

* **in** spans Python entry through the extension boundary including
  array checks and NumPy output reservation, plus Rust's finite-row scan.
  Contiguous typed arrays are borrowed. **plan** includes the remaining
  geometry and selection pass and the plan search. **scans** times the
  separate narrow-span occupancy loops inside the search.
* **cache** is the hit on measured calls, smaller than table resolution.
  **cold-ms** is the response lookup on the warm-up call. D builds the field
  including **field-zero-ms** and V immediately hits it. **hit-µs** is the
  warm lookup. **pool-µs** times experiment selection once per pool,
  repeated in the D and V rows for reference. Worker creation can overlap
  first use. Pool submission and final return outside the tagged regions
  fall in **rest**.
* **make** forms the active records including phase factors. **sort**
  covers the complete stable sort, including histograms, prefix, assignment,
  in-place permutation (**cycles**) and teardown. **bin** forms plane groups
  and marks active rows. **stage** includes serial tile assembly, local D
  clears, halo reads or D flushes. **tile** counts the spread or gather
  packet work. **dispatch** includes the join around that work.
* **FFT** combines transform planning with active-row and retained-column
  FFTs. **turn** sums both transposes into and out of each column strip.
  **phase** separates direct restarts (**reset**) and recurrence (**step**).
  **image** is compensated accumulation for D or scaling and embedding
  each plane for V. The nested **image** wall also includes padding and
  gaps. **finish** includes D's final scale or V's multiplier and scatter,
  plus return to Python (**return-µs**). Both write the caller's buffer,
  with no further full-array copy in this path.
* **alloc** includes schedule construction and its small coefficient fit,
  plane, workspace, phase and sum allocation and initialisation, and final
  buffer drop (**release**). **zero** covers explicit grid and output clears
  (**clears**) plus V row and embedding padding. First touch can charge
  pages to a later user. Local tile clears, sort temporaries and cold field
  storage are counted in their parent stages.
* For packets, rows, columns, phase and image, divide summed task time by
  workers. **gap** is the sum of parent elapsed time less these worker
  equivalents. This includes imbalance, joins, scheduling, untagged work
  and profiler overhead. No gap is added twice. **tile%, rows%, cols%,
  phase%, image%** are the fractions of worker slots sampled inside the
  corresponding leaves during each parent. **tile-cap%** assumes uniform
  cost per record. For each batch take the larger of the largest group and
  ceil(total/workers). Sum these lower bounds on critical work and divide
  total visits by workers times that sum. **idle%** across a whole
  uninstrumented call is 100 × (1 − process CPU / (workers × elapsed)).
  This counts serial underuse too. OS accounting is coarse, spin can count
  as busy and the process can use auxiliary threads. Preserve signed noise.

### What can be inferred about 0.7.0

The [public probe](probe6.py) uses only returned arrays, plans and
elapsed and process CPU clocks around the calls. A fresh process per
worker count requests one or four Rayon workers. This is an external
setting, with effective use checked by CPU time. No internal timers,
profiler or source access. See the [one](wheel6-1.txt) and
[four](wheel6-4.txt) sweeps and [one](control6-1.txt) and
[four](control6-4.txt) controls.

* Warm once per configuration. Bracket each sweep with automatic calls.
  **auto** is the median of the brackets. Two sweeps at one worker and
  three at four workers, reversing variant order on alternating sweeps.
  The public override fixes the returned kernel and both padded sizes.
  At full inputs assert the same plan and output hashes as automatic.
  **auto−forced** subtracts mean forced time. Only a stable difference
  would estimate avoidable search, assuming identical remaining work.
  Selection and geometry may still run in both.
* Fit ordinary least squares lines with free intercepts separately by
  direction, configuration and repeat. For **count**, x is live count
  divided by baseline count. Use every eighth row plus both absolute w
  extrema in input order, all rows, and two consecutive copies. Require
  constant returned plane count. The slope assumes approximately linear
  cost for checks, record handling, binning, tile visits and any output
  scatter. Changes in occupancy or cache locality can bias it.
* For **planes**, x is returned planes divided by baseline planes. Scale
  w alone by 0.01, 1 or 2.5. This assumes roughly equal incremental
  cost per plane at fixed support, grid and sample count. It bundles
  transforms, transposes, phase work, image combination, clearing and
  any plane-dependent tile overhead. A changed distribution across
  planes or a difference between occupied and reported planes breaks
  this approximation. Report mean slopes, repeat ranges and pooled
  within-line RMSE. **rest** is auto minus the two slopes, including
  fixed costs, nonlinearities, drift and model error. Preserve negative
  values. These are sensitivities, not identifiable internal clocks.
* **crop** halves the image side at fixed cell size and forced grid.
  For **half-slope** repeat the w experiment there at 0.01, 4 and 10,
  normalising by the original full-image plane count. **increment**
  subtracts the half slope from the full slope. This estimates the
  image-size-dependent portion only if plane work is locally linear.
  Changing retained size also changes field and potentially transform
  pruning. **ε-only** changes automatic accuracy alone to 1e−5 in f32
  or 1e−4 in f64. Its returned plan can change several dimensions.
* **uvw** times the public coordinate check (median after first of six).
  This is a proxy for equivalent validation only. **empty** times zero
  rows, including D output construction without live work. Neither is
  subtracted. **first−auto** is the first pair's excess over auto. Only
  the first D in each process can include initial pool start. Correction,
  first touch, startup and drift cannot be distinguished by this delta.
  **idle%** uses the same CPU proxy as M4 over automatic brackets.
* [Support sweep](support6.py) at 1024² holds dtype fixed and varies
  accuracy, first selecting the automatic plan then repeating the
  same count experiment twice at each returned plan. f32 uses 1e−3,
  1e−5, 1e−6 and f64 uses 1e−4, 1e−7, 1e−9. Fit the resulting slopes
  to a constant plus a coefficient times width cubed. **cubic** projects
  the latter onto the target width. **error** is the independent main
  count slope less the two predicted terms. Reading cubic as tile work
  requires constant cost per cell and width-independent preparation
  across plans. Padding, vector width, locality and sorting can violate
  both assumptions. Use this as sensitivity only. See [one](support6-1.txt)
  and [four](support6-4.txt).
* For the attribution comparison, M-count includes entry, planning,
  records, sort, bins, staging and entire dispatch. M-plane includes row,
  column, phase and image parent walls. Remaining costs include separate
  clears, setup, cache, finalisation and teardown. The analogous wheel
  slopes may include some of these. The deltas locate broad costs,
  without assigning individual 0.7.0 internals. A transpose, an FFT and
  a phase update can all have the same dependence on the varied inputs.
  No unique finer split follows from these observables.
* **positive** changes w alone to |w| for both implementations, leaving
  u, v and data fixed. Keep automatic planning. [M4](positive6-4.txt)
  uses a warm-up and one measured pair per build at four workers.
  The wheel has two readings per setting. This is a different sky
  experiment that tests plane sensitivity. It is not a valid substitute
  for the signed operator or a validation of conjugate folding.
* The automatic positive f32 1024 plan changed width and padding. A
  follow-up holds the original returned M4 row and dimensions in both
  the [signed](fixed6-4.txt) and [positive](fixed-positive6-4.txt)
  runs, including the other settings for comparison. One warm-up then
  one observation per build, four workers. The same absolute extrema
  and spacing are required. The signed arm must still reproduce the
  automatic plan and output digests. Compare **plane** and **plane+**
  within this pair. The last columns compare scan cost on automatic
  versus fixed signed calls. These are diagnostics of work removed,
  with no change to automatic selection.

## Reproduction

From `mit/m4`, set `CARGO_BUILD_JOBS=4`, `RAYON_NUM_THREADS=4` and
`CARGO_TARGET_DIR` to the absolute path of its `target` directory.
Set `PYTHONWARNINGS=ignore`, `PYTHONDONTWRITEBYTECODE=1` and
`OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=OMP_NUM_THREADS=1` (three
variables). Use only the designated 0.7.0 interpreter. Every Python
line below lists the arguments **after** `-I -B -W ignore safe.py`.
See [HOURS](../HOURS.md) for overlapping intervals. The ordinary
round 5 DLL was already built. Its digest matched the round 5 receipt.
For a fresh ordinary build use `cargo build --release --offline`.

```text
bench/instrument6.py --timers
cargo fmt --manifest-path target/observe6/Cargo.toml --all
cargo build --offline --release --manifest-path target/observe6/Cargo.toml --target-dir target/observe6/target
bench/profile6.py --timers --workers 1 --repeats 2 > bench/m4-6-1.txt
bench/profile6.py --timers --workers 4 --repeats 3 > bench/m4-6-4.txt
bench/profile6.py --timers --workers 4 --positive > bench/positive6-4.txt
bench/profile6.py --timers --workers 4 --fixed > bench/fixed6-4.txt
bench/profile6.py --timers --workers 4 --fixed --positive > bench/fixed-positive6-4.txt
```

Only for the following wheel benchmarks, set the child process's
`RAYON_NUM_THREADS` to T in {1,4}. Substitute T and use R=2 for
T=1 or R=3 for T=4. The final reducer reads the local text receipts.

```text
bench/probe6.py 0 4 R > bench/wheel6-T.txt
bench/probe6.py 0 4 2 --controls > bench/control6-T.txt
bench/support6.py 2 > bench/support6-T.txt
bench/tables6.py > bench/tables6.md
```

The JSON lines store plans and ordered digests, one D,V pair per
wheel line or one call per M4 line. M4 rep 0 is warm-up. In the
timer build, wall and worker entries hold [nanoseconds, calls,
longest nanoseconds]. Sample records hold [samples, histogram of
busy slots, histogram of labels]. Load holds [total visits, sum of
batch maxima, sum of lower bounds]. The off build includes no
worker profiler. Early baseline records omit the later optional
`positive` and `fixed` flags, meaning false. Scripts and receipts are
local to this unit.

## For the coordinator

[Checks](../receipts/checks6.txt) cover both 30-test Rust profiles,
Clippy with warnings denied and formatting for the library and timer
copy, and Ruff on the 35 Python files. The isolated interpreter lacked
pytest. The supplied quiet unittest runner executed all 37 tests in
the two Python test files. [Scalar ledger](../receipts/scalar6.txt)
used four disjoint shards of `scalar_replay.py i 4` and the audit of
`target/scalar-0.txt` through `target/scalar-3.txt`. All 178 rows
match the saved ledger by setting. All five products per setting were
compared byte for byte with the saved scalar arrays. 885 ordinary
passes, five existing H failures under O70, no scalar paired byte,
adopted O71 or metamorphic failures. The four old-wheel adjoint misses
print in a different order because the shard order differs from round 5.
No new order was introduced. This run did not repeat the SIMD accuracy
ledger or reclassify any earlier precision limit.

Next decisions are whether to test the preparation changes at 1024 and
the plane layout and signed coverage at 4096. Keep O12–13 and O75 ahead
of any changed plan or sum order, and the existing Q02 / O63–64 limits.
Q03–04, Q07–08, O78 and O94–100 remain with the coordinator and owner.
There was no application, real-data, Linux or release run. The export
has no licence inventories. New MIT source paths for both inventories
under `mit/m4/bench` are `instrument6.py`, `monitor6.rs`, `profile6.py`,
`probe6.py`, `support6.py` and `tables6.py`.
