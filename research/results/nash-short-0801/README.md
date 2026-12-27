<!-- SPDX-License-Identifier: MIT -->
# Short nash chain for v0.8.0

[Proposal, data and interpretation](../../nash-short-0801.md) ·
[planner](plan.py) · [offline tests](../../../tests/test_nash_short_0801.py)

Ready for the host coordinator to check. No nash results yet. Run from this
directory in a complete checkout. The preview works without nash data,
installed oracles, a compiler or a lock. In Git Bash on Windows set
`PYTHON=python` if there is no `python3`.

```bash
R=/home/gijs/rang-data/outputs/20261228-short
bash chain.sh --dry-run "$R"
# After checking the plan and the local origin/main on nash
nice -n 19 ionice -c3 bash chain.sh "$R"
```

Use a fresh physical directory name with exactly eight digits before
`-short`. Both modes reject other names. The run creates the directory
itself. Preview prints the commands, including conditional probes and
alternatives. `ORIGIN_MAIN_AT_START`, `WHEEL.whl` and `VERSION` stand for
the resolved SHA, built filename and installed image version. The real
commands and return codes go to `chain.log` after initialisation.
A failed item leaves its files in place. Later items run and the chain
returns nonzero at the end. A missing #221 control alone is a logged
omission. Check `221/result.json` even on exit zero.

## Inputs to check on nash

All archive paths below start at `/home/gijs/rang-data/`. These are the
recorded locations. Their current availability is unverified.

| Item | Source |
| --- | --- |
| #670 | `outputs/20261214-l1-oracle/work/l12/cube.fits` |
| #221 | `outputs/20261214-l1-oracle/in/cut.ms` |
| #155 | `dev-fixtures/dev-img-3k/dev-img-3k.ms` |
| #134 | `outputs/20261221-fair-430/K/target-flagged.ms` |

Use [L-1's cube and cut](../l1-line-gate/README.md). L-1 did not archive
an L9 mask. [count.py](count.py) makes one on the copied real cube and
keeps `670/mask.fits`. Only spectra intersecting the mask need solving.
The per-channel counts use the installed spline solver before its reduction
to the maximum over each spectrum. A different grid requiring jitter is
refused. Check the masked finite count alongside the warning count.

For #221 the [L-1 audit](../l1-line-gate/README.md) records a local
CASA 6.7.6.14 venv and CARACal's CASA 5.8 image. The chain checks for
Apptainer and [#430's MSUtils image](../caracal-compare-430/fixms.sh)
in `oracles/caracal-1.2.2/images`. It tries
[`stimela_casa_1.7.1.sif`](../caracal-compare-430/R3/precheck/chain.sh)
there first, then `outputs/20261214-l1-oracle/venv-casa/bin/python`,
then [#430's](../caracal-compare-430/common.sh)
`oracle-images/rang-o-casa_6.7.6.14.sif`. [line_cut.py](line_cut.py)
requires real sumcols subtraction and one mstransform with the uv fit
enabled. If no usable route is found, retain only the one-pass timing
and the reason. A launched arm that fails stays a failure. Check the
recorded CASA route, both grids and the arithmetic check on the changed
CORRECTED_DATA. The output byte counts are file sizes, not device traffic.

The imaging steps use separate output directories, a single staged MS per
item and `-no-update-model-required`. #134 verifies the original tree
against [amendment 14](../caracal-compare-430/R0s/fair/input-check.json)
before running [heldout.py](../caracal-compare-430/heldout.py) on its copy.
These inputs need physical copies. The #637 hard-linked R3 target is not
one of them. Links in the sources are refused.

## Cost to reserve

Planning estimates only, excluding queue waits. The allowances are extra
GiB checked before each copy, including products through the step. They
are deliberately larger than the expected writes.

| Order | Host and hold | Wall budget | Growth allowance |
| --- | --- | ---: | ---: |
| Build main and #155 parent, sequentially | nash, shared, 16 slots / 24 GB each | 7–15 min each | 32 GiB each |
| #670 mask and count, no benchmark | nash, shared, 4 slots / 32 GB | 5–25 min | 10 GiB |
| #221 one-pass and optional control | nash, exclusive | 8–25 min | 64 GiB |
| #155 six joined multiscale images | nash, exclusive | 60–110 min | 64 GiB |
| #134 five R0s first images | nash, exclusive | 50–100 min | 48 GiB |

Estimates use [prior wheel and fixture costs](../../tool-timings.md),
[L-1 stage receipts](../l1-line-gate/runs.tsv), [dev-img-3k timings](../weights-par/README.md)
and the [R0s fast arm](../fast-subminor-depth/receipts/RF-1.json).
The slowest point is likely the one-thread image. Allow roughly 2¼–5 h
total and 250 GiB if all step allowances accumulate. Each job runs through
the main checkout's heavy_lock at nice 19 and idle I/O priority.
`quota -s -w` and unrounded `quota -w` must both allow the growth up to
9,500 GiB. Only the specific staged cube and MS copies are removed after
the step's results are saved and accepted. The runs retain all products,
including the regridded MSs, the input manifests, builds and logs.

## Receipts

* `commits.json` pins the harness, the local `origin/main` at launch
  and `d7a25dbf^1`. The chain does no fetch. Check the local ref first.
  The parent is verified in its build so a missing parent cannot block
  the other three items. One main wheel serves all four items.
* [speed.build](../speed-main-vs-070/speed.py) creates a worktree outside
  the run. Here a private local clone per commit keeps checkout writes
  inside the root. Each uses its own `tools/wheel/build.py`, the same
  Python 3.12 venv recipe and speed pins. `venv-{main,parent}/BUILD`
  records wheel and extension hashes, SIMD dispatch and installed packages.
  The root holds the caches and temporary files. The installed toolchain,
  host lock and archive inputs stay at their usual paths.
* Each item writes `<issue>/result.json`. Timed commands also keep
  `command.log`, `timing.json` and [sampler](../cpu-430/sampler.py)
  `sample/measure.json` and traces in their arm directory. Sampling is
  every 0.5 s on CPU 0, with child resource usage retained. Interpret
  ratios only for a valid set. A is parent, B is main. The #155 ratio
  is B/A in all three pairs. Product comparisons include every FITS
  and mask JSON, excluding the timing report and logs.

## #406 nightly job, not installed

[Exact crontab line](nightly/crontab) · [entry point](nightly/run.sh) ·
[admission checks](nightly/guard.py)

At **02:00 nash local time** daily, following the
[#656 schedule](../../../docs/agents/dev-fixtures.md#nightly-history-on-nash-406),
build current origin/main (nash, shared, 4 slots / 8 GB) and run
`dev-smoke` at eight threads (nash, exclusive). Sunday adds `dev-cal`
and `dev-img-3k`. Allow 10–30 min on weekdays and roughly another
30–60 min on Sunday. The shared and exclusive limits are 2 h and 4 h,
respectively, including waits. The build checks 32 GiB and each fixture
checks 80 GiB before its copy.

This uses #656's `dev_bench.py` and `bench_history.py`. The separate
entry point adds per-copy checks and keeps the repository, caches, logs,
reports and `history.jsonl` under `/home/gijs/rang-data/outputs/bench-nightly`.
The script calls heavy_lock status before both holds. Any holder or queue
entry, an unreadable status or an overlapping nightly causes a logged
`SKIP` and exit 0. This covers timed shared jobs whose status has no
unique marker. A job arriving after the check still goes through the
normal lock queue. See `nightly.log` and the dated run directory.
The dev bench drops its temporary MS and flag copies after saving its
receipt. Stage products stay, so watch retained disk use. The report flags
hash changes, latest failures and stage median wall shifts over 15% across
two sets of three runs. Failures go to cron stderr.

## For the coordinator

Confirm the four source paths, the local main ref and the available
MSUtils/CASA interfaces. The nightly line assumes these scripts have
reached the main checkout and cron can read origin, the toolchain and
fixtures. Review the first run before treating its history as a baseline.
No schedule was installed and no data job was started.
