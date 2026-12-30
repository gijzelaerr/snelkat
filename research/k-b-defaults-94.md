# Defaults of `k_zero_start` and `bandpass_model_divided` (issue #94): protocol

2026-12-27, cloud. Frozen before the script is written; later changes are dated and labelled.

## 1. What is known

- **`calibrate.k_zero_start`** ([calchain-floor.md](calchain-floor.md) 12-15). The K solve starts
  from an FFT on the baselines to the reference antenna only. Where an interval keeps few cells
  there, the start can land on a sidelobe and the solve stays on it, unflagged. On E2-A that is one
  solution: 2,335 ns, against 0.11 ns in every other interval. The key also solves from zero and
  keeps, per interval, the run with the lower residual. On a real subset it moved that solution to
  0.121 ns and no other by more than 1e-3 ns. On nine DL4s blocks it changed nothing
  ([k-ambiguity.md](k-ambiguity.md)).
- **`calibrate.bandpass_model_divided`** ([e2a-3b-diag.md](e2a-3b-diag.md) 9-12). With
  `calibrate.average_time`, B averages the data and the model separately. If the pre-applied K or G
  varies inside the B interval, that is not the least-squares solve. The key divides by the model
  first, as CASA does. It does nothing without `average_time`, which is off by default.
- **Missing:** how either behaves over a range of noise, sparsity and delay. The full-chain E2-A
  arms (zs, zsd) were stopped and their run root is lost.

## 2. Simulations (arrays, no MS)

64 MeerKAT antennas are too slow for many draws, so: **32 antennas** (the first 32 of
`data/meerkat.itrf.txt` only name the count; the solves do not use positions), 856-1712 MHz, unit
point-source model on the parallel hands, unit weights, reference antenna 0.
Noise is complex Gaussian per cell, with S/N = amplitude over the rms of the complex noise.

**K cut.** 256 channels, 8 intervals of 8 dumps a seed, seeds 9401-9405. Kernel
`delay_and_offset`, `casa_rules` on, as calibrate runs it. Per antenna, hand and interval: delays
U(±D) ns and phases U(±180°). In odd intervals 3 non-reference antennas are sparse: they keep n
channel-dump cells on the reference baseline and 6 n on every other baseline, at random.

- D: 0.5 (K1, after a first pass) and 10 (K0).
- n: 2, 8 and 32. Even intervals are the full-data control.
- S/N per cell: 0.5, 3 and 100 (E2-A's 14 Jy calibrator is about 100).
- Arms: `zero_start` off and on.

**B cut.** 64 channels, one B interval of 48 dumps, seeds 9411-9415. True B: amplitude 1 ± 0.2 and
phase ±30° per antenna, channel and hand. True G: a phase random walk per antenna and hand whose
rms over the interval is 0, 5, 20 or 60°. G is pre-applied exactly, so only the averaging is
tested. S/N per cell 0.5, 3 and 100. Arms: averaged as now, averaged and divided, and unaveraged
(the reference solve).

## 3. Scores

- **K:** delay error against truth, relative to antenna 0. An **outlier** is an unflagged solution
  off by more than 1 ns. Reported: outliers per arm among sparse and other solutions, and the
  largest |error on| - |error off| over solutions that are not outliers in either arm.
- **B:** rms over antennas, channels and hands of |B_solved / B_true - 1|, after removing the
  common phase of each channel and hand (referenced to antenna 0).

## 4. Frozen rule

**`k_zero_start`: the evidence supports "on"** if, over every case of the K cut:
1. outliers with the key on are never more than with it off;
2. at D = 0.5 and S/N 100, sparse outliers fall by at least 90 % in total, and there are some to
   remove;
3. no solution that is right (not an outlier) with the key off is an outlier with it on.

**`bandpass_model_divided`: the evidence supports "on"** if, in every case, the divided arm's rms
error is at most 1.02 times the undivided arm's, and in at least one it is at most 0.90 times.

If a part misses, the evidence does not support the change, and the note says which part. Neither
outcome changes a default: that is the owner's decision.

## 5. Not covered

Real data, the full chain, A0's flags between the passes, `wt|M|^2` with a resolved model, and
speed. The key runs the K solve twice, and its cost has to be timed on nash.

## 6. Amendment 1 (2026-12-27, before any protocol case was run)

For cost only: the K cut has **2 dumps** an interval, not 8. One case took 35 s on 4 cores on a
timing seed outside the protocol (seed 1), of which no score was read. The sparse antennas keep the
same number of cells. Everything else stands.

## 7. Amendment 2 (2026-12-27, after the first K cut was scored, before its own cases were run)

**The first K cut fails part 2 of the rule** (section 8): the key changed nothing. The cause was
looked for post hoc on seed 1 (`diag94.py`): the key's second run starts every antenna of the
interval at zero phase and delay. The cut gave the antennas phases anywhere in ±180°, from which
that start sends many antennas with good data to the delay response's sidelobe (#535's cause), so
the interval's cost is higher and the FFT run is always kept. With phases within ±90° the same zero
start gives no wrong solution at all. The one real case (`calchain-floor.md` section 15) had G0
and B0 applied before K, so its phases were near zero. The first cut tested the key where it cannot
work; it stays reported.

Second K cut, same truth, scores and rule, with antenna phases uniform in **±30°** (K after a phase
solution is applied): D 0.5 and 10 ns, n 2 and 8, S/N 0.5, 3 and 100, fresh seeds **9421-9425**
(`sim94.py OUT k2 SEED`). If it passes, the evidence supports "on" only for a K solved after a
phase solution.

## 8. Result (2026-12-27, cloud container, simulation; `results/k-b-defaults-94/`)

**`bandpass_model_divided`: supported.** The divided arm's error is never above the undivided
arm's (ratio at most 1.000) and falls to 0.370 of it. It equals the solve without averaging to
six digits or better in the medians below, which is what an averaged solve should give. Medians of five seeds:

| Drift inside the B interval | S/N | Averaged (default) | Divided | Not averaged |
|---|---|---|---|---|
| 5° | 3 | 0.01076 | 0.01064 | 0.01064 |
| 20° | 3 | 0.01197 | 0.01066 | 0.01066 |
| 60° | 3 | 0.02491 | 0.01072 | 0.01072 |
| 60° | 100 | 0.000764 | 0.000319 | 0.000319 |

Without drift the two arms are the same. The key does nothing without `calibrate.average_time`,
which is off by default, so the change would reach only runs that set it.

**`k_zero_start`, first cut (phases in ±180°): not supported, part 2.** Sparse outliers 117 with
the key off and 117 with it on, of 120. The key changed no solution. The cause is in section 7.

**`k_zero_start`, second cut (amendment 2, phases in ±30°): supported, for a K solved after a phase
solution.** At D = 0.5 ns and S/N 100, sparse outliers fall from 117 to 0 of 120. Over the 0.5 ns
cases together they fall from 473 to 0 of 720. No right solution becomes wrong, and the largest
worsening of a right one is 0.0035 ns, at S/N 0.5. At D = 10 ns the key changes nothing: the zero
start cannot reach such delays, and the FFT run is kept.

What the key costs: a second K solve each time. That has to be timed on nash.

Post hoc, `diag94.py` (`diag94.txt`; one draw, two of four intervals sparse): the zero start alone
gives no wrong solution at phases of 0, ±30 and ±90°, and many at ±180°, mostly on antennas with
good data.

**Recommendation to the owner:**
- `bandpass_model_divided` on. It is what CASA does, and it changes only runs with `average_time`.
- `k_zero_start` on, once nash has timed it. On a K solved from raw phases it gives nothing for its
  cost; choosing the start per antenna, or starting the second run from an estimated phase (#535's
  fix for Sd), might cure that. Neither was tried here.

## 9. Owner's decision (Gijs, 2026-12-27)

**`bandpass_model_divided` on by default.** Built as `null`, which is on where `average_time` is, so
runs without it stay byte-identical. `false` restores the old average. The calibrate stage's hash
holds the average as it runs, so resuming with the other one is refused as an edit. Whether `k_zero_start`
becomes the default waits for its timing on nash.

## 10. Byte check against main (2026-12-27, cloud container; `bytes94.py`, `bytes94.json`)

The output-hash gate's chain on A1 small with `average_time: true`, main `b196bac5` with its own
extension against this branch:

- **`bandpass_model_divided: false` gives main's bytes in every stage** (335 items: calibrate,
  apply, image, both selfcal cases and the light curves). This includes the default Sd round.
- **The new default** changes B, then F and Gsec, which pre-apply it, and the products after them.
  K, G, the flags and every other calibrate item keep main's bytes.

## 11. Timing of `k_zero_start` on nash: plan (2026-12-27, frozen by its commit, before any run)

**Amended 2026-12-27, before any run,** after a review by Codex. The first version would have been
refused in the `full` chain (memory), checked the first `on` run only, had two outcomes that
overlapped, and could have reused runs of another commit. The text below is the amended plan.

**What is known about the cost.** The key runs every K solve twice, so the cost depends on how much of
the calibration is K. On the E2-A subset in 2026-11 two runs took 10 % and 13 % longer with the key
([calchain-floor.md](calchain-floor.md) section 13), with a tighter stop than the default and with
a second K solve. The solver has changed since. I expect less on an ordinary chain, and have not measured it.

**Runs.** Fixture `dev-cal` (UHF calibrator scans, 558,558 rows, 1,024 channels; the whole calibrate
chain, polarisation included), through `tools/dev_bench.py`, with 16 threads on node 1 and the machine
held. Two chains:
- `avg`: the fixture's own configuration, which has `average_time: true`;
- `full`: the same with `average_time: false`, so that K solves on every integration.

**Memory limit.** It is set for each chain, and is the same in its `off` and `on` runs. `avg` has
`data.memory_limit_gb: 8`, the default. `full` has 64: K solves a scan whole (`solint: inf`), and the
largest scan, 148,428 rows by 1,024 channels, needs 55.1 GiB by the solver's own estimate, so the
default refuses it. `solint` stays as in the fixture, because it would change the solutions. Node 1 of
nash has about 264 GB. The memory ratio of `full` therefore holds at a limit of 64 GiB only.

Per chain: off, on, on, off. If the two on/off wall ratios differ by more than 0.02, a third pair.

**Which build and settings.** Each run is stored with its commit, the hashes of its wheel, base
configuration, fixture manifest and `dev_bench.py`, its overrides, threads and binding. A finished run
is reused or scored only if all of these are the same; otherwise the script stops.

**Checks.**
1. Every `off` run must give the same bytes as the first `off` run, and every `on` run the same bytes
   as the first `on` run.
2. Every `on` run is compared with the first `off` run. Where the key kept no interval from its second
   run, it may differ from `off` in JSON reports only.
3. Where it kept some, the note lists each: interval, and the largest change of delay in it. No
   other interval's delay may change at all, and no interval may be missing or new.

**Rule**, on the worse of the two chains' median on/off ratios of the calibrate stage's wall time and of
its peak memory. The first line that applies is the outcome:
1. a run or a value is missing or not finite: **undecided**;
2. a check fails: **no recommendation**, find the cause;
3. the pairs of a chain still differ by more than 0.04 after the third: **undecided**;
4. wall above 1.15: **keep off**, whatever the memory;
5. wall above 1.05, or memory above 1.05: the numbers go to the owner **without a recommendation**;
6. otherwise (both at most 1.05): **recommend on**, to the owner.

The benefit is not measured again here: it rests on section 8's second cut and on the one bad delay
of E2-A. `dev-cal` solves K first, from raw phases, where section 8 found no benefit, so this run
can show the cost and that nothing else moves, not a gain.

**Cost on nash:** about 1.5 h alone on the machine (eight runs of about 10 minutes, copies and hashes
included; 2.3 h with both third pairs), 0.3 h to build in a shared hold, 60 GB of temporary disk,
about 5 GB of memory averaged and up to about 64 GB unaveraged (from the estimate, not measured). Script: `results/k-b-defaults-94/timing94.sh`.

## Result of the timing plan (2026-12-28, nash, measured)

Run root `~/rang-data/outputs/20261228-kzero94` (`timing94.sh`, exclusive, node 1, 16 threads), build main `864b3b1a`
(wheel `9b0319f4`). Reading by the frozen rule: **undecided: the pairs disagree.** `k_zero_start: true` over the default,
per pair:

| chain | wall | CPU | peak RSS |
| --- | --- | --- | --- |
| avg (`memory_limit_gb=8`) | 1.025, 1.011 | 1.013, 1.015 | 0.989, 1.020 |
| full (`average_time=false`, 64 GB) | 1.337, 1.364, 1.380 | 1.398, 1.391, 1.401 | 0.997, 0.999, 1.000 |

The averaged chain costs about 2 % more, the full chain 34-38 % more. Every on-run's checks pass (only `summary.json` differs,
one K solve uses the key, no non-finite value). Owner decision recorded by the coordinator (2026-12-29): the default stays as it
is; no code change. Receipt: `results/k-b-defaults-94/receipts/result.json`.
