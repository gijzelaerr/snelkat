# Does PR 667's parallel reader pay on R0s? (reader-667-nash, #637)

Written 2026-12-26, before any timed run. It times an engineering change and makes no science claim. It decides whether PR 667 merges. The coordinator asked for it, as the first item of the speed timings after the L-band row (fast-subminor-r3, amendment 3).

## Question

PR 667 reads tiled columns of 8 MiB or more on up to four threads. In the cloud container it cut those reads' wall time by about 2.6× and raised their CPU by 30–76 %. Does main + 667 run #430's R0s selfcal faster than main on nash, with identical outputs and no real rise in total CPU?

## Arms

| Arm | Build | Commit |
| --- | --- | --- |
| **V** | main | `fc0e33ea` |
| **M** | main + 667 | `ed2e6777` |

M is PR 667's branch brought up to `fc0e33ea` by a merge with no conflicts. Both arms are built on nash with speed-main-vs-070's `speed.build`, in the run root `nash:~/rang-data/outputs/20261226-r667/`.

## Method

The method is [speed-main-vs-070](speed-main-vs-070.md)'s, unchanged:
- input check and staging;
- node 1's 16 cores, `numactl --membind=1`, 16 threads, nice 19, ionice -c3;
- one exclusive hold per run;
- `sampler.py` and `attrib.py`;
- the neighbour-load rule;
- the watchdog;
- the smoke trial;
- the three interleaved pairs `V-r1 M-r1 M-r2 V-r2 V-r3 M-r3`;
- the hash comparison of every product.

The harness is `speed.py`. Its wrapper `results/reader-667-nash/r667.py` replaces only the run root and the pinned main. The `I/O` and `read` rows of `attrib.py` are reported per stage.

## Merge rule (frozen)

PR 667 merges on this evidence only if all three hold:

1. **Identical outputs.** Round 1's hash maps of V and M are equal, and each arm is identical to itself across its three rounds.
2. **Faster.** Let w₁, w₂, w₃ be the per-pair M/V wall ratios and w̃ their median. The rule is 1 − w̃ > max(w) − min(w): the median gain must exceed the spread of the pairs. All three wᵢ must also be below 1.
3. **No real CPU cost.** The M/V ratio of the median total CPU (user + sys, the process tree) is at most 1.010.

Failures:
- If rule 1 fails, the PR does not merge, and the differences go to its thread.
- If rule 2 or 3 fails, the PR does not merge on this evidence, and the measures are recorded here.
- A run that fails, or that is invalid three times, means "not decided".

## Indicative, not run (coordinator, 2026-12-26)

PRs 652 (#620, `f75a360a`) and 658 (#654, `aae93f51`) are merged and byte-identical, so they get no reverted arms. Their shares are read from the per-stage times that already exist and written below as **indicative**:
- 652: 0.7.0 `3e354051` against `fdd42285` (speed-main-vs-070);
- 658: `fdd42285` against `9a7c0288` (fast-subminor-674's R arm, which has the same method and input).

### PRs 652 and 658, read from existing runs (2026-12-26, indicative)

Neither PR's share can be separated from the runs that already exist:
- **652** (sparse predict, `f75a360a`). speed-main-vs-070's M/V of 0.790 on "selfcal: calibration (other)" spans 0.7.0 `3e354051` to `fdd42285`. That interval holds 652 and many other merges. `attrib.py` without trace variables has no row for prediction alone.
- **658** (zeroing new work grids on all threads, `aae93f51`). The only runs that contain it are fast-subminor-674's at `c5f9e261` and `9a7c0288`. They use R0s with `-auto-mask-nmiter 12`, which speed-main-vs-070's `fdd42285` runs do not, and 66 other commits lie between them. Their gridder rows (grid+FFT 2,741 s, degrid 1,130 s CPU, R arm) therefore can't be set against `fdd42285`'s.

So both are recorded as **not separately timed**, with no figure. Their effect is part of main's total in the later main against 0.7.0 run on R0s (item 3 of the coordinator's list), which includes both. Nothing more is owed for them.

## Result (nash, 2026-12-27): all three rules hold, PR 667 merges

Run root `nash:~/rang-data/outputs/20261226-r667/`, harness `115af9f1`; prep 22:37 SAST, last run 01:22. Six valid runs, none invalid. Summary in [results/reader-667-nash/compare.json](results/reader-667-nash/compare.json).

| Measure | V (`fc0e33ea`) | M (`ed2e6777`) | M/V |
| --- | --- | --- | --- |
| Wall, s (r1, r2, r3) | 1,253.4, 1,268.1, 1,263.9 | 1,205.1, 1,207.3, 1,208.2 | 0.961, 0.952, 0.956 |
| Wall median, s | 1,263.9 | 1,207.3 | 0.955 |
| CPU median, s | 13,703.2 | 13,719.2 | 1.0012 |
| Peak RSS median, GB | 29.21 | 29.21 | 1.000 |

1. **Identical outputs: holds.** 144 files, none differ between arms, and each arm is identical to itself across its rounds.
2. **Faster: holds.** w̃ = 0.956, so 1 − w̃ = 0.044 against a spread of 0.961 − 0.952 = 0.0095; all three wᵢ are below 1.
3. **No real CPU cost: holds.** 1.0012 ≤ 1.010. By stage, gemclean's CPU is 1.002 and selfcal's calibration 0.996.

The saving is 57 s of 1,264 s (4.5 %), near the 3–5 % the reader README estimated. In batch 69, PR 667 meets main's #682 step 1 (`SNEL_PENDING` checks) for the first time. The only conflict was the `use` lines of `core/src/ms.rs`. The pending checks are in the public read calls, before the tiled reader that 667 splits across threads.
