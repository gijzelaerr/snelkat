# DD calibration against the other packages at matched cost (#396)

> **On hold, do not run (2026-12-27).** Moved to v0.9.0 by Gijs. Codex reviewed this plan and asked for fixes that have not been made. Still open:
>
> - Arm S gets two chances: the better of its two updates is picked after scoring. One update must be fixed beforehand.
> - Restore DD16's mixed-quality outcome, state the 3 % flux recovery against truth, and require convergence and matched flags, weighting and resolution. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
> - K's check is direction-independent only, so it cannot validate DD prediction; with K unavailable that comparison is undecided. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
>
> The plan below is unchanged. It needs an open amendment on these points and a second review before anything runs. It also needs DD16's M12 model, which must be rebuilt first and pass its check ([dd16-rebuild.md](dd16-rebuild.md)).

2026-12-27, cloud. **Plan, frozen by this commit before any reading.** Nothing here has run.

## 1. What cannot be answered in this release

#396 asks for a pipeline stage (`selfcal.dd`) with a direction finder, compared with DDFacet + killMS and with QuartiCal + WSClean.

- **There is no stage and no direction finder.** `solve_dd` and `snel.dd_facets` are a library that no command calls. Building both is large new code,
  with decisions on directions, facets and the loop. It does not fit beside the rest of v0.8.0.
- **The named pair does not run together.** killMS 3.3.0 calls a DDFacet function that DDFacet 1.0.0.0 removed
  ([ddfacet-feasibility.md](ddfacet-feasibility.md), section 1.1). Both were still the newest on PyPI on 2026-12-27. DDFacet 0.9.1 with killMS 3.3.0 is the pair
  that may work. It has not been tried, and neither is installed on nash.

What can be answered: **with the same model, directions and data, is `snel`'s DD solve and facet image as good as theirs, and
what does each cost?** Quality against QuartiCal + WSClean is known already: parity in DD16 (0.994 and 0.997). Cost is not: that run gave QuartiCal one
thread, on a busy Windows host.

## 2. Arms

All on nash, 16 cores of one node, DD16's data (64 channels, one hour), M12 model, four directions, flags, held-out baselines and 32 s solutions.

| Arm | Solve | Predict and image |
|---|---|---|
| **S** | `snel`, both updates (Jacobi, Gauss-Seidel); the better by section 4's rule counts | `snel` facets |
| **Q** | QuartiCal 0.2.7, 16 threads | WSClean 3.7 facets |
| **K** | killMS 3.3.0 (CohJones), 16 threads | DDFacet 0.9.1 |

- Q's threads and chunks are tuned first, for at most 1 h, on the solve alone. K gets the same time. The settings are recorded before the timed runs.
- Three interleaved rounds. Each arm is timed from the MS and model on disk to its residual image.

## 3. Measures

Residual rms in DD16's annuli around the off-axis directions (d1 and d2 decide; d3 is reported); the residual on the held-out baselines;
the flux of ten sources of 2 mJy, frozen seed, added before the solve and absent from the model; wall time, CPU time and
peak memory.

## 4. Reading (frozen)

- **Quality equal:** both rms ratios S/other in 0.95 to 1.05 and median injected flux within 0.03. **Better** or **worse** outside that.
- **Beats** another arm: quality equal or better, and wall and CPU both ≤ 0.8 of it, in the median and in every round.
- One of the two ≤ 0.8 is reported as that one alone. Anything else is no claim.
- **Kill rule for K:** no solve and image that pass its check (a DI solve on the same data reproduces DD16's DI residual rms within 5 %) after **8 h of work**: K is recorded as not runnable, with the error, and
  the comparison is read against Q alone.
- **Kill rule for the issue:** S is worse than Q or K in quality, or does not beat either: the "beats the state of the art" idea is refuted for this step.

## 5. Cost

| Step | Hold | Time | Disk |
|---|---|---:|---:|
| Copy `sub.ms`, its four-correlation copy, model and gains from glacier | - | 0.5 h | about 15 GB |
| Install DDFacet and killMS, tune Q and K | shared, 16 slots | up to 10 h, mostly K | 5 GB |
| Three rounds of S, Q, K | **exclusive** | 4 to 6 h | 40 GB, temporary |
| Scores | shared | 0.5 h | none |

These are estimates; K's times are guesses. Without K: about 2 h shared and 2 to 3 h exclusive. **To write:** the driver, and K's set-up. DD16's image scores can be reused.

## 6. Good enough for v0.8.0

The table for S against Q, and K's row or its recorded failure, read once by section 4. That is **half** of the issue. #396 cannot close as written.
Whether that half is enough for v0.8.0 is Gijs's decision, and so is where the rest goes.

**New work:** the stage, the direction finder, the loop with DD gains, and a second field.
