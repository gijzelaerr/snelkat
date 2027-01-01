# Current main against v0.7.0 on #430's R0s row (speed-main-vs-070)

Proposed 2026-12-25, before any timed run. **A speed measurement, with no science claim.** Step 2 block,
first item. Code: [results/speed-main-vs-070/speed.py](results/speed-main-vs-070/speed.py). Run root:
`nash:~/rang-data/outputs/20261225-chain/speed/`.

## Question

How do current main and the v0.7.0 release compare in wall time, CPU time and peak memory on R0s
(`snel selfcal`, `rang-selfcal-r0s.yaml`, as in [caracal-compare-430.md](caracal-compare-430.md) and
[cpu-attribution-430.md](cpu-attribution-430.md))? Are their outputs byte-identical? If they are not,
how large is the difference?

## Arms

| Arm | Commit | Build |
| --- | --- | --- |
| V | the `v0.7.0` tag, `3e354051` | its own `tools/wheel/build.py` on nash |
| M | main `fdd42285` (pinned 2026-12-25 before any timed run, on the coordinator's word, for this job and the -fast-subminor job alike; `main-at-start.json` records it and origin/main at build time) | its own `tools/wheel/build.py` on nash |

- **Same route for both.** Each wheel is built on nash from a detached tree of its commit, with that
  commit's `tools/wheel/build.py`, at the distributable baseline (`target-cpu=x86-64`, run-time
  dispatch), as the CI wheels are built. Neither the PyPI wheel nor a CI wheel is used, so that build
  provenance cannot differ between the arms.
- **Same Python environment.** Each venv uses uv's Python 3.12 with cpu-430's pins (numpy 2.5.5,
  astropy 8.0.3, scipy 1.18.1, python-casacore 3.8.1, pyyaml 6.0.5). Each venv's `BUILD` records the
  wheel and `.so` SHA-256, `simd_dispatch()` and `uv pip freeze`.

## Method

The method is amendment 14's fair cost rerun, as cpu-430 ran it.

- **Input.** `20261221-fair-430/K/target-flagged.ms` is copied with `cp -a` into the run root. Its tree
  SHA-256 must equal amendment 14's `input-check.json`. If it does not, nothing runs.
- **Staging, for every run.** Make a real copy, add the held-out flags (`heldout.py`) and `sync`. Read
  the MS and the arm's venv in full under the run's mask, then start the clock. One run MS exists at a
  time, and it is deleted after its run.
- **Cores.** nash, node 1's 16 cores (5, 7, … 35), `numactl --membind=1`, 16 threads (cpu-430's
  `r-cpu.sh` with N = 16), nice 19, ionice -c3.
- **Hold.** One exclusive `heavy_lock.py run --` hold per run.
- **Measurement.** cpu-430's `sampler.py`, pinned to core 0, gives wall, CPU (user + sys) and peak RSS.
- **Validity.** The mean neighbour load must be at most 4 cores. An invalid run is kept and repeated, at
  most three tries.
- **CPU (added 2026-12-25 before any timed run, at the coordinator's request).** The sampler's `cpu_s`
  is the process tree's user + sys, children included. It is quoted with wall and peak RSS. Per-stage
  CPU comes from cpu-430's `attrib.py` on the same samples (`stage_cpu_s`), with medians and M/V in
  `compare.json`. No trace variables are set, so attrib's split is the one available without them.
- **Rounds.** Three pairs, interleaved: V M / M V / V M (`V-r1 M-r1 M-r2 V-r2 V-r3 M-r3`).
- **Quoted figures.** Each arm's median and range of wall, CPU and peak RSS, and M/V of the medians and
  per round.
- **Outputs.** SHA-256 of every product under `selfcal/selfcal` except logs and JSON reports, which
  carry times and paths: all FITS of the three images and the gain stores.
  - The two arms are byte-identical if round 1's hash maps are equal. Each arm must also be identical
    to itself across its three rounds.
  - If any file differs, `speed.py compare` gives the size of each difference: whether the data
    differ, or only header keys; the maximum and rms of M − V; the maximum over V's peak; and the
    number of pixels that differ. For the final image it adds `imgdiff.py`'s restored-difference rms
    over the residual rms. These figures are reported as they are. No bound applies, and nothing
    passes or fails on them.
- **Watchdog (added 2026-12-25 before any timed run, after the coordinator's warning about PR 650's
  table-write hang in processes forked after rayon's pool started).** `watchdog.sh` runs beside every
  run. After 2,400 s, about 1.5 times R0s's 16-core wall, it checks once a minute. If the run's
  processes used under 0.1 core over the minute, it writes each thread's state and wait channel to
  `hang.txt` and stops the run. py-spy cannot attach on nash (`ptrace_scope` 1). A stopped run is
  reported as the suspected hang and is not repeated. The harness itself does not fork into snelkat:
  `sampler.py` starts the run with `subprocess.Popen` (fork and exec), and fair.py uses threads only
  for hashing.
- **Trial.** Before the timed runs, `smoke-V` and `smoke-M` run through the whole harness on #65's
  300 s cut (`fair.SMOKE`, copied), including hashing, comparison and the table. Nothing is read from
  the trial.

## What it decides

Nothing beyond the measurement. It is a timing on a fixed input. Any speed claim that follows names this
note, the host and the commits.

## Result (2026-12-25, nash, measured)

The runs went in order V-r1, M-r1, M-r2, V-r2, V-r3, M-r3, all exclusive and all valid. Neighbour load averaged
0.28-0.29 cores (p95 0.64-0.66).

- V: v0.7.0, `3e354051`
- M: main, `fdd42285`

Each run is UHF R0s at N=16 on node 1 (cores 5-35, membind 1).

| Measure | V (r1, r2, r3) | M (r1, r2, r3) | M/V of medians | M/V per round |
| --- | --- | --- | ---: | --- |
| Wall (s) | 1,504.8, 1,507.3, 1,510.4 | 1,305.3, 1,297.6, 1,303.6 | **0.865** | 0.867, 0.861, 0.863 |
| Process-tree CPU (s, user+sys, children) | 15,502.7, 15,534.3, 15,533.8 | 13,705.2, 13,699.9, 13,759.2 | **0.882** | 0.884, 0.882, 0.886 |
| Peak RSS (GB) | 29.66, 28.74, 28.67 | 29.17, 29.16, 29.21 | 1.015 | 0.984, 1.014, 1.019 |

CPU by stage (medians) comes from `attrib.py`. It is the stage split only: these runs had no trace
variables, so GeMClean's image is unsplit.

| Stage | V | M | M/V |
| --- | ---: | ---: | ---: |
| gemclean: image (unsplit) | 11,862.2 | 10,801.7 | 0.911 |
| selfcal: calibration (other) | 3,647.0 | 2,880.5 | 0.790 |
| selfcal: finish | 18.6 | 19.0 | 1.02 |
| selfcal: waits for gemclean | 3.7 | 3.6 | 0.97 |

- **Byte-identity:** all 144 hashed products (every non-log, non-JSON file under `selfcal/selfcal`) are
  byte-identical between the arms, and within each arm across its three rounds. There is no difference to size.
- **System CPU:** user CPU went from about 14,770 s to 13,155 s, and system CPU from about 758 s to 566 s.
- **Shared jobs in the gaps:** some shared jobs ran between timed runs, never during one, because heavy_lock
  drains shared holds before it grants the exclusive lock. They are listed with their times in
  `receipts/gap-jobs.txt`.
- **Run root:** `nash:~/rang-data/outputs/20261225-chain/speed` (40 G).
- **Receipts:** `results/speed-main-vs-070/receipts/` holds the six result.json files, compare.json and the input
  check.

## Amendment 1 (2026-12-27, before any run): main `72c1b796`, image bounds, and one L-band pair

**Progress figure on a development commit, not for the paper.** The harness writes this label in every
`score.json`, and it goes with the figure wherever that is quoted.

The result above is for main `fdd42285`. Since then the fast CLEAN loop became the default with an
automatic mask, and the reader change of #637 merged. The first changes the images, so equal hashes can
no longer be the test. Frozen image bounds take its place. No new limit is made here.

Code: [rerun72.py](results/speed-main-vs-070/rerun72.py) and
[chain72.sh](results/speed-main-vs-070/chain72.sh). They call `speed.py`,
[fsd.py](results/fast-subminor-depth/fsd.py) and [r3rf.py](results/fast-subminor-r3/r3rf.py) with other
run roots and builds. Run root: `nash:~/rang-data/outputs/20261228-speed/`.

### What stays and what changes

| | 25 December | This rerun |
| --- | --- | --- |
| V | v0.7.0, `3e354051` | the same |
| M | main `fdd42285` | main `72c1b796` |
| Configuration | the row's own, for both | the same: each version runs at its own defaults |
| UHF | R0s, three interleaved pairs, 16 cores of node 1 | the same cut, order, staging and validity rule |
| Images | equal hashes, no bound | the frozen bounds below |
| L band | none | R3's target, one pair |

The input is copied from the first of three stored copies that exists (`20261221-fair-430`,
`20261223-wsc38/q`, `20261226-r667`). Whichever it is, its tree hash must equal amendment 14's.

### Checked before anything runs

`rerun72.py preflight` lists every file from other run roots that the scoring and the L band read. Among
them are the images, logs and scores of WSClean 3.8's three R0s rounds (`20261223-wsc38/q`, `q38-1` to
`q38-3`) and of its R3 run (`20261224-r3rf`). If one is missing, or a `bounds.json` differs from the
frozen one (SHA-256 `d70f8520…7e26`), the chain stops there. Nothing has been built, copied or run then.

### Image bounds

Both sets are those of [fast-subminor-r3.md](fast-subminor-r3.md), on the final image against Q(3.8):

1. the five #430 bounds, read by `bounds.py` from the frozen `bounds.json`;
2. the six T2 bounds: the auto-mask reached in the same major cycle, major cycles within one, model flux
   within 1 %, difference rms at most 0.10 of WSClean's residual rms, residual rms and peak within 1 %.

UHF has three Q(3.8) rounds, and an image must meet every bound against each of them. This is how
[fast-subminor-depth.md](fast-subminor-depth.md) compared on this cut. Round 1 of each arm is scored. A
later round whose FITS files differ from round 1's in any byte is scored too. L band has one Q(3.8) run.

- **M meets all bounds on a band:** its speed ratio on that band counts, with the label.
- **M misses one:** no speed ratio is quoted for that band. The miss is reported and its cause looked for.
- **V misses one:** reported. It does not decide about M.
- M against V is reported without a limit.

The main code reports the end of the mask phase with one of two lines ("threshold reached" or "mask
construction ended"). `fsd.images` reads both, for both arms.

### L band

One pair, V then M, on R3's target (MeerKAT L band, 2,268,000 rows). It is **a single pair**: it has no
spread and no median, and is quoted as such. The target is hard-linked from `20261224-r3rf`, and its
fingerprint is checked before and after. Each arm works on its own real copy. The runs, the sampler, the
two trace variables and the scoring are `r3rf.py`'s, the same for both arms. The wheels are the UHF part's.

### Time and disk

The two parts are started apart, UHF first. The hours are estimates: V's from its measured runs, M's from
the fast loop's runs on `fdd42285` (UHF) and `9a7c0288` (L band). `72c1b796` has not been timed.

| Part | Exclusive | Shared, at most 16 slots | Room needed |
| --- | --- | --- | --- |
| UHF | about 2.3 h in six holds, and two short trials | about 1.5 h (builds, copy, scoring) | 60 GB |
| L band | about 2.3 h in two holds | about 2 h (scoring) | 275 GB |

`need()` checks the quota before each large step. The harness removes only what it made: a run's MS after
its result is written, a scoring MS after its scores, and the input copy after the UHF scores. Images,
gains, logs and other run roots stay.

### Commands

```
bash chain72.sh uhf     # preflight, builds, trials, six timed runs, scores
bash chain72.sh l       # needs the UHF part's builds and scores
```

The chain writes `DONE-uhf` and `DONE-l` with `CHAIN-DONE` or the step it stopped at. The results are
`compare.json` (times) and `score.json` (bounds), and `l/score.json` for both on L band.

### Checked without nash

`test_rerun72.py` runs the L-band scoring on the receipts of 24 December and gets the published values
back. It also tests the decision, the choice of rounds and the deletion on stand-ins. No part of the
chain has run on nash, and no measurement set was read.

## Result of amendment 1, UHF (2026-12-27, nash, measured)

**Progress figure on a development commit, not for the paper.** V is v0.7.0 `3e354051`, M is main `72c1b796`,
built on nash as above (`receipts-72/BUILD-{V,M}.json`). The command was `bash chain72.sh uhf` from
`3ed4af51`. It ran from 14:13 to 23:22 SAST, every step rc 0 (`receipts-72/chain-uhf.log`, `DONE-uhf`). The
input tree equals amendment 14's (63 files, `input-check.json`).

**What was timed:** `snel selfcal` with `rang-selfcal-r0s.yaml` on R0s's flagged, calibrated target, as on
25 December: self-calibration and its imaging only. Flagging, 1GC calibration and apply are not in it.

The runs went in order V-r1, M-r1, M-r2, V-r2, V-r3, M-r3, all exclusive and valid. The neighbour load
averaged 0.29-0.31 cores (p95 0.66-0.80).

| Measure | V (r1, r2, r3) | M (r1, r2, r3) | M/V of medians | M/V per round |
| --- | --- | --- | ---: | --- |
| Wall (s) | 1,496.6, 1,496.8, 1,499.6 | 907.6, 906.9, 909.2 | **0.606** | 0.606, 0.606, 0.606 |
| Process-tree CPU (s) | 15,551.7, 15,500.6, 15,517.4 | 9,306.1, 9,308.6, 9,309.1 | **0.600** | 0.598, 0.601, 0.600 |
| Peak RSS (GB) | 29.66, 29.63, 29.66 | 23.95, 23.71, 23.96 | **0.807** | 0.807, 0.800, 0.808 |

CPU by stage (medians, `attrib.py`, no trace variables, so GeMClean's image is unsplit):

| Stage | V | M | M/V |
| --- | ---: | ---: | ---: |
| gemclean: image (unsplit) | 11,846.4 | 6,494.4 | 0.548 |
| selfcal: calibration (other) | 3,648.3 | 2,791.9 | 0.765 |
| selfcal: finish | 18.6 | 18.8 | 1.01 |
| selfcal: waits for gemclean | 3.7 | 3.7 | 1.00 |

- **Bounds:** M and V each meet every bound against all three Q(3.8) rounds: the five #430 bounds and the six
  T2 bounds (`score.json`, `bounds_met` M and V true, `speed_figure_counts` true). Rounds scored: V-r1 and
  M-r1. Each arm is byte-identical to itself across its rounds.
- **M against V, no limit:**
  - flux (bdsf) 1.000004 and m1 0.99941;
  - q1_f 1.00044 and q2 1.0010;
  - final-image difference rms 0.058 of V's residual rms;
  - residual rms ratio 1.0009, model flux ratio 0.997.

  144 products differ in bytes between the arms, as the fast loop's default predicts.
- **Run root:** `nash:~/rang-data/outputs/20261228-speed/` (31 GB). **Receipts:**
  `results/speed-main-vs-070/receipts-72/` (the six result and provenance files, the BUILD records, compare.json,
  score.json, the image differences, the smoke's compare and the chain log).
- **L band** (`chain72.sh l`, about 2.3 h exclusive and 275 GB of room) has not run.

## Result of amendment 1, L band (2026-12-28, nash, measured)

One pair, V then M, on R3's target (`chain72.sh l`, exclusive, node 1's 16 cores). **V is v0.7.0 `3e354051`, M is main
`72c1b796`** (main of 27 December, not today's main), both built on nash by the same route (`wheel-V-3e354051`,
`wheel-M-72c1b796`). Run root `~/rang-data/outputs/20261228-speed/l` (V 10:17-11:36, M 11:36-12:33, scoring to 14:31).

| | V (0.7.0) | M (main `72c1b796`) | M/V |
| --- | ---: | ---: | ---: |
| wall | 4,219 s | 2,865 s | 0.679 |
| CPU | 32,584 s | 25,696 s | 0.789 |
| imaging CPU | 14,117 s | 12,579 s | 0.891 |
| deconvolution CPU | 2,445 s | 1,128 s | 0.461 |
| peak RSS | 67.3 GB | 66.9 GB | 0.993 |

Both arms are within all five #430 bounds against Q (M: flux_bdsf 1.0000036, flux_m1 1.0000786, imgdiff 0.0365, q1_f 0.99980,
q2 0.99986; V: 1.00010, 1.00015, 0.0418, 0.99956, 0.99966), and every T2 check passes for both (peak, model flux and sigma
within 1 %, major cycles within one, the same mask iteration). It is a single pair, as the amendment says: no interval, and
no speed claim beyond this one measurement on nash. Receipt: `results/speed-main-vs-070/receipts-72/l-score.json`.

## Amendment 2 (2026-12-30) — one L-band quality check for the 0.8.0 candidate

**Frozen by the reviewer, 2026-12-30, before any run. Unmeasured.** The reviewer's changes, all
operational: `prepare` runs during the tuned-CARACal paper scores (it waits for the paper hold's
`ended rounds` line); the `arm` hold is booked `--priority critical` (coordinator, 2026-12-30) and queues
right after §12 has queued its critical `rounds` hold, or after §12 has ended, pass or fail; each hold
runs under a time limit (prepare 2 h, arm 3 h, score 3 h) so a failure releases the lock and #605's rows
C, T and F still start.
**Post hoc, 2026-12-31 00:20 SAST, order only (coordinator).** The tuned chain stopped before its paper hold
(harness fault, [#605 note](caracal-rows-605.md)), so `prepare` no longer waits for `ended rounds`: the run starts
now under date 20261231 with a new smoke, because the runner changed. The 20261230 roots stopped while waiting and
are kept; their `DONE` reads `wait rc=0` because the EXIT trap ran on SIGTERM, not because the wait ended. **06:10 SAST:** the 20261231 run stopped in `prepare` (rc 1, no data touched): `l080.py` still required the `paper.json` marker that only the removed wait wrote. The smoke skips that check, so it passed. The check is removed; the runner changed again, so the 20261231 roots are kept as `20261231-l080-failed-start-1` and `20261231-l080-smoke-record-1`, and a new smoke and run start under the same date. **07:35 SAST:** the third start stopped in the arm's staging, before selfcal (`prep.py arm`: `SPECTRAL_WINDOW` has no row 0). Cause: the R3 target's `SPECTRAL_WINDOW/table.dat` (unchanged since 24 December) still records 0 rows, and casacore takes the real count (1) from the table's `table.lock` sync record. `prepare` links the data files but deliberately not the locks, so the staged copy read 0 rows. The 28 December pair shared the source locks, so it read 1. The smoke does not stage this target, so it passed. Fix: `prepare` gives each staged table a private copy of its source lock (never a link) and requires one SPW row. No data file changes. Root `20261231-l080-failed-start-3` is kept. A new smoke follows, then the run. The 28 December pair
tested `72c1b796`. [G7 §11](g7-nash.md) tested the release candidate on UHF.
Does that candidate also meet every image bound on the held-out R3 L-band
target against the existing Q(3.8)? This is one selfcal and one reading.
There is no V arm, new Q run, spread, median or speed claim.

### Candidate and command

Run **M only**, main `5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b`.
Reuse [§11 A](results/g7-nash/r0s-080/receipts/build.json), built on nash
with `tools/wheel/build.py --target-cpu x86-64` and run-time dispatch.
Under `~/rang-data/outputs/20261230-r0s-080/` the wheel is
`build/dist/snelkat-0.7.0-cp310-abi3-manylinux_2_35_x86_64.whl`,
SHA-256 `eeddb623242a4cb9f4f1dbf73f7992d38e597c4eb9863b4e7da988bc7675247b`.
Use its verified `venv-A` (Python 3.12). The declared version is still
0.7.0. Record the source SHA and wheel digest. Apply **all of G7 §11.1's
carry-over rule** to this command, its settings and the reference. Archive
the diff to v0.8.0 and the required per-file reasons before attributing the
result to the tag. Otherwise report the measured SHA alone.

Follow [amendment 1's L run](results/speed-main-vs-070/rerun72.py) and
[R3 amendment 1](fast-subminor-r3.md). Use block **1752217944**, ACJ0343M3917.
Hard-link the data files of `20261224-r3rf/R/target.ms` into the new root
with private lock files. Check the file hashes against the [24 December
archive](results/fast-subminor-r3/receipts/run-20261224-receipts.tar.gz).
Check the fingerprint before and after M, including on command failure,
and after scoring. Expect 2,268,000 rows and 5,822,865,568 flagged cells
of 9,289,728,000. Stop on a difference.

Use [r3rf.py](results/fast-subminor-r3/r3rf.py)'s staging and node 1
mask. Make a real `R/run.ms` with `prep.py arm` (hold out channel indices
modulo 8 in 3–6), sync and pre-read it and the environment on CPUs
5, 7, …, 35 with memory bound to node 1. Run [arm-r.sh](results/fast-subminor-r3/arm-r.sh)
once at 16 threads, with `SNEL_GEMCLEAN_TRACE=1` and `SNEL_WGRIDDER_TIMING=1`.
From `R/` the command amounts to

```sh
snel selfcal --run-dir selfcal selfcal.yaml run.ms
```

Keep [rang-selfcal-r3.yaml](results/caracal-compare-430/rang-selfcal-r3.yaml)
unchanged. Two Sd rounds of 240 integrations each, three 4096² joined
Högbom images, `single`, candidate defaults. The [cpu-430 sampler](results/cpu-430/sampler.py)
on core 0 follows `snelclean.log`, the candidate's name for `gemclean.log`.
Record command wall, process-group user + system CPU, peak summed RSS
(GB = 10⁹ bytes) and neighbour load for information only. None gates quality
or triggers a repeat.

### Scoring and decision

Use the existing QuartiCal + WSClean **3.8 (2026-11-10)** products under
`20261224-r3rf/score-q/Q/out`, checking the three image logs. Compare M's
final image with Q image 3. Use [post.sh](results/caracal-compare-430/post.sh)
`R3 … rq` with Q's saved catalogue, sources, Q1 F and gain mask, scoring
channels modulo 8 in 4–5. Keep December's CASA SIF for Q1 prediction.

- [bounds.py](results/caracal-compare-430/bounds.py) reads the [frozen
  #430 bounds](results/caracal-compare-430/R0s/post/bounds.json), SHA-256
  `d70f8520710cf473464188afe67ffd652a68f5cc331a77da39dd48adb8987e26`.
  Maximum absolute deviations from unity are 0.001 for Q1 F, 0.015 for
  Q2, 0.002 for M1 flux and 0.002 for PyBDSF flux. Restored difference
  rms must be at most 0.10 of Q's residual rms.
- [R3's six T2 checks](results/fast-subminor-r3/r3rf.py) require the same
  mask-finishing iteration, major counts within one, total model flux,
  residual rms and restored peak each within 1%, and restored difference
  rms ≤ 0.10 σ_Q within 0.95°. Read both forms of the mask log line.

**Pass** only if all eleven pass. Report every reading and miss. A missed
bound, failed command or non-finite quality result is a **failure**.
Missing evidence, changed inputs or a scorer error leave the comparison
**undecided**. A failed attempt occupies the one place. Never retry it.

### For the coordinator

After review and freeze, keep [chain080.sh](results/speed-main-vs-070/chain080.sh)
and [l080.py](results/speed-main-vs-070/l080.py) together outside the clean
candidate checkout. From that checkout on nash, outside any hold, use
the date of G7 §12's production root for both calls.

```sh
bash /path/to/chain080.sh smoke 20261230
# Only after smoke finishes successfully
bash /path/to/chain080.sh run 20261230
```

Each call claims a fresh root under `~/rang-data/outputs/`, respectively
`<date>-l080-smoke` and `<date>-l080`. Smoke is untimed. It checks the
inputs, archived hashes, §11 source, wheel, installed files and dependencies,
YAML, binding, scorer tools and all three lock bookings without selfcal.
For inputs without an archived digest (including the Q FITS and Q.npz),
record SHA-256 at smoke and require it again in production. Production
requires a successful matching smoke and waits **outside the lock** for
[§12](results/g7-nash/s12/driver.py)'s `<date>-g7s12/DONE`. Record its
exit code even on failure. Its imager result does not gate R3.

Use the main checkout's `heavy_lock.py`, nice 19 and ionice -c3. Shared
preparation and scoring each book 16 slots and 64 GB. M has one exclusive
hold. Allow **about 1 h exclusive and 1 h shared** plus preflight and
queueing. On 28 December M occupied 11:36–12:33 (2,864.68 s in the command)
and scoring both arms took 12:33–14:31, about 59 min per arm on average.
The [December receipt](results/speed-main-vs-070/receipts-72/l-score.json)
records 25,695.6 CPU s and 66.854 GB peak RSS for M. It gives no measured
disk peak. Budget **535 G** conservatively. December's 275 G allowance
assumed early removal. Keeping M's copy through scoring adds the scorer's
260 G allowance. Check quota before each large step against **9,700 G**
(owner, 2026-12-30, until #605 ends). Allow 535 G before staging, 390 G
after the estimated 145 G stage and 260 G at scoring.

[test_l080.py](results/speed-main-vs-070/test_l080.py) replays the two sets
of bounds from the 28 December M receipt. It recomputes the four image
ratios from their recorded components. The catalogue and held-out measures
are available only as recorded scalars in this receipt.

Only after saving `score.json`, remove this root's private `R/run.ms` and
`post/score-R.ms`. Keep the target links, images, gains, samples, logs
and checks. Archive `DONE`, `chain.log`, `g7-end.json`, smoke and input
receipts, fingerprints, command, result, measurement and scores with any
failed step. Add actual times to [tool-timings.md](tool-timings.md).

### Result, 1 January 2027 (L-band arm M on `5bd1022bd`)

Run root `nash:~/rang-data/outputs/20261231-l080/`, started by the
after-rows sequencer at 11:31 SAST; `DONE` 13:43:37 `CHAIN-END rc=0`.
Prepare 11:31–11:37 (shared, quota 9,085 G, allowance 535 G). §12 had
ended 0, so M booked critical and held nash exclusively 11:37–12:31.
Scoring 12:32–13:43 (allowance 260 G). Flag cells equal to the reference
(62.68 % flagged, 9,289,728,000 cells).

M: wall 2,918.34 s in the command, CPU 25,376.4 s, peak RSS 66.78 GB
(December: 2,864.68 s, 25,695.6 CPU s, 66.854 GB). **Every bound met**
against Q (`20261224-r3rf/score-q/Q/out`): q1_f deviation 0.00020 (bound
0.001), q2 0.00014 (0.015), flux_m1 7.9e-5 (0.002), flux_bdsf 3.6e-6
(0.002), imgdiff 0.0365 (0.10); all six t2 checks true (mask iteration 3,
5 major cycles in both). `score.json` records `declared_version` 0.7.0
beside `main_sha` 5bd1022bd: the wheel's version string, not the code.
The private `R/run.ms` and `post/score-R.ms` were removed after the score
was saved. Receipts: [receipts-080](results/speed-main-vs-070/receipts-080/).
