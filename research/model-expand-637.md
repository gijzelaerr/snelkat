# Expanding cached Stokes I in selfcal (#637)

Engineering proposal and frozen nash rule, 2026-12-26, before implementation.
Code baseline `f0d0b3ca`. The cost estimates come from the RF arms of
`~/rang-data/outputs/20261226-r3m/{uhf,l/arms}` at `9a7c0288`.

## Hypothesis and scope

`ModelRows._load` caches one complex64 Stokes I per row and channel.
Even a cache hit pays for two serial, strided NumPy assignments into a
zeroed four-correlation array. A single pass copying I to both parallel
hands and writing positive complex zero to both cross hands could save
enough wall time to matter on L band. Gaps between predictions include
other work. The estimate of 3 s per full block falling to 1.2 s, or
1.84% UHF and 3.49% L whole-command wall saved, is a forecast.

Use complete channels, distinct valid hands and consecutive source and
destination rows only. Split once on a row boundary, serial in a one-thread
pool or forked child. Keep the zeroed destination, the other layouts'
assignments, block sizes, cache budget, visit order and imaging loops.
No extra block or change to the solve.

## Identity before timing

The oracle is the two assignments on the same zeroed output. Compare every
real and imaginary bit, including signed zeros, NaN payloads and subnormals.
Exercise hand permutations, short tails, missing rows, masks, repeated and
reordered indices, partial channels, single I, and warm replay with exact
and one-byte-short budgets at 1 and 16 threads. Require byte equality for
cells, gains, delays, flags, corrected data, FITS and masks where produced
on C5 and the output-hash fixtures. Any mismatch kills the change.

On glacier (Windows), time just expansion of a cached synthetic
131,072 × 1,024 block including allocation and first touch of the 4 GiB
output, at 1 and 16 threads. This indicative cut cannot decide the rule.

## For the coordinator

On nash, pin A (then-current main) and B (A plus only this change) and
both builds. Use identical wheel flags, pristine staged inputs and RF
`selfcal.yaml` from the runs above. Follow [R0s amendment 1](fast-subminor-674.md)
and [R3 amendment 3](fast-subminor-r3.md) for the respective RF settings.

| Band | Field | Observation | Memory |
| --- | --- | --- | --- |
| UHF, R0s | ILTJ153010 | 1752418159 | 48 GiB |
| L, R3 | ACJ0343M3917 | 1752217944 | 110 GiB |

Two Sd solves, three joined 4096² images, three bands, single major mode,
`-fast-subminor`, UHF `-auto-mask-nmiter 12`. Keep the same sampler,
tracing, input and executable prereads, and CPU and memory binding to
node 1 (16 cores) under exclusive lock. Run three pairs per band in order
AB, BA, AB. Retain every attempt. Replace a pair only for mean neighbour
load above four cores or infrastructure loss.

Kill on any candidate failure, changed stop or work, memory limit violation,
unequal product set or unequal bytes against A. Compare gains and MS columns
as arrays and FITS and masks as files. With fewer than three valid pairs in
either band the timing decision stays open.

For each band compute median paired B/A for whole-command wall, CPU and
peak RSS from `result.json`, excluding staging. Require **≤0.970** on
wall or CPU in at least one band, **≤1.000** on all four wall and CPU
medians and **≤1.01** on both RSS medians. Report ranges and per-block
times. Otherwise kill. **Not decided** pending measurement.

## Result on the glacier cut (2026-12-26, post hoc), and the stop

The coordinator's stop rule for this item was set on 2026-12-26 before the cut: if the cut shows that less than half of the expansion's cost can go, stop, record the null and take the profile's top item instead.

On glacier (Windows), one 131,072-row × 1,024-channel block, median wall per block over six paired measurements, in two runs:

| Threads | NumPy (today) | Rust | Saved |
|---|---:|---:|---:|
| 1 | 0.808, 0.798 s | 0.615, 0.585 s | 24 %, 27 % |
| 16 | 0.811, 0.882 s | 0.419, 0.392 s | 48 %, 56 % |

The outputs are byte-identical: full-block hashes, 442 fixture items, four model arrays and 48 FITS and mask files.

**Verdict: null, stopped before any nash run.** The run is split on the rule: one run saved 48 % and the other 56 %. Either way, the expansion itself is far smaller than the plan assumed. The plan priced it at about 3 s per full block, from the gaps between prediction calls on nash. The cut gives 0.8 s. At 16 threads the saving is about 0.4 s per block, so about 26 s over L's 65 full blocks (0.8 % of wall) and about 4 s on UHF. That is well below the 3 % bar. The rest of those 3 s gaps is something else, which the parent profile (`20261227-lprof`) should name.

The code stays on this branch, unmerged.

## Amendment 1 · 2026-12-27 · frozen before new code

Reopen the null above. On nash, `20261227-lprof/RF-prof` (L R3, `fc0e33ea`,
before #667, py-spy native at 20 Hz), lines 450–451 took 178.4 + 42.2 =
220.6 s of 3,468 s wall (6.4%, 3.39 s/block over 65 blocks). NumPy strides
through the output twice on the main thread. The first store also touches
fresh pages. The old glacier cut cannot price this on nash. In `20261227-ft`
the two-thread fresh/warm medians were 3.248/2.409 s, but even resident
pages faulted (NUMA balancing on, THP off). The penalty alone is unresolved.

For whole-band Sd with hands 0 and 3, pass one complex64 I per cell through
`_Field.prepare`, delay trace/solve, replay, errors and the final flag fold.
Keep one independent scalar array per visit through the callback, including
all blocks and zeros for missing rows. No buffer reuse or budget change.
Reconstruct both hands and zero cross hands on read. Expand for per-hand
nonfinite masking. Retain four correlations for the public callable, other
layouts, phase starts, Sp/Sa, averaging, pass caches, streaming, pre-apply,
division, polarisation and column writes. See `outputs/review/first-touch/reuse-hazards.md`.

On glacier (Windows, 16 threads, exclusive), time cached 131,072 × 1,024
complex64 cells, seed 637, hands 0 and 3. A uses two NumPy assignments to
four correlations (4 GiB), B assembles the scalar chunk (1 GiB). Also time
the previous Rust expansion. Five alternating rounds, median seconds/block
for fresh zeros per call including allocation, and for resident outputs.
Check faults and bytes. Exclude prediction, hashing and free. Stop if B
does not save fresh wall time. This cut is indicative only.

### For the coordinator

This replaces the earlier timing rule. Require byte-identical fixtures
and passing gain and output hashes including Sd. On nash run the L RF
protocol above only, A main and B with this change, three interleaved
pairs AB BA AB. Require identical products and work, median paired
whole-command wall B/A ≤ 0.980 (≥2% saved) and every ratio < 1.
Kill on a mismatch or timing miss. Missing gates or pairs leave it open.

**Glacier result, 2026-12-27.** [Five rounds](results/model-expand-637/glacier.json),
indicative median fresh/warm seconds per block at 16 threads. NumPy took
0.824/0.482, the Rust expansion 0.385/0.212 and compact I 0.111/0.050.
The compact copy saved 0.713 s between fresh medians. Fresh median faults
fell from 1,050,629 to 262,658. All warm writes had zero faults.
All 442 A1 stage items, four model arrays, 48 FITS and mask files and
335 Windows output hashes matched ([checks](tool-timings.md)).
**Not decided.** The cut survives. The coordinator still needs the archived
gain gate (inputs unavailable here) and the three nash L-band pairs.

## Result on nash (2026-12-27): faster as frozen; the identity check needed one post-hoc correction

Run root `nash:~/rang-data/outputs/20261227-e637/` (harness 7fa5f52e), L-band R3 RF self-calibration, A = main b196bac5 against B = 7fa5f52e, pairs A-1 B-1, B-2 A-2, A-3 B-3, 04:42–10:17 SAST, all rc 0, the staged target's fingerprint the same before and after. Scores: [results/model-expand-637/nash/score.json](results/model-expand-637/nash/score.json).

| Run | A-1 | B-1 | B-2 | A-2 | A-3 | B-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wall, s | 3069.5 | 2882.2 | 2871.0 | 3077.9 | 3020.2 | 2803.2 |
| CPU, s | 26220 | 25511 | 25485 | 26193 | 26151 | 25505 |
| Peak RSS, GB | 73.18 | 66.17 | 66.73 | 73.18 | 73.18 | 66.73 |

- **Wall: holds.** Paired B/A 0.939, 0.933, 0.928, median 0.933 against the frozen ≤ 0.980, and every ratio < 1. About 190 s (6.7 %) saved per run.
- CPU B/A median 0.973. Peak RSS B/A median 0.912 (about 6.5 GB less).
- **Identical work: holds.**
- **Identical products: the harness said false. Corrected post hoc (2026-12-27): holds.** The harness compared the hash of every output file, including `image-report.json`. That file differs between any two runs, A-1 against A-2 included. All 23 fields that differ are timings, memory, `argv` and the MS path (checked field by field on nash), and no image, model, mask, solution or other report field differs. With `image-report.json` left out, every other output of all six runs is byte-identical. The harness's verdict was "Fail" only because of this. The rule itself is unchanged, and the run is not repeated.

So under the frozen rule, read with the report's timing fields left out of "products", #637 step 2 passes on nash: 6.7 % less wall, 2.7 % less CPU, 6.5 GB less memory, identical results.
