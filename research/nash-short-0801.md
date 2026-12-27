<!-- SPDX-License-Identifier: MIT -->
# Four short v0.8.0 measurements on nash

Proposed 2026-12-27, unmeasured. [Run book and scripts](results/nash-short-0801/README.md).
These are engineering measurements on cuts and a warning count. No science,
release or default decision follows. Resolve the local origin/main once at
launch. Use that wheel throughout, with one historical control for #155.
Builds are **nash, shared**. All three timing experiments are **nash, exclusive**.
Keep failures, missing controls and unequal products in the record.

## #670 · How often is the fitted continuum noisier than a channel?

The [L-1 ESO 137 cut](results/l1-line-gate/README.md) used an unmasked
L12 fit. Make a real mask from its 94-plane dirty cube with `line_mask.make`
(default smooth+clip, 4σ, spatial 0/3/6, spectral 0/3/7/15, default linker).
Use the default cubic spline, 1,000 km/s segments, seed 0, no tolerance
cut or blanking. The jitter half-width is zero on this coarse grid.
Count finite masked pixels per channel, those with no fit, and those with
a fit whose noise exceeds `line_imcontsub.NOISE_LIMIT`. Report the union
of noisy spectra separately, as the CLI does. A spectrum may contribute
in many channels. An empty mask is inconclusive. This is a count only
(nash, shared). The coarse grid limits extrapolation to native line data.

## #221 · How much does fusing the line steps cost on the gate cut?

Use [L-1](results/l1-line-gate/run.sh) in/cut.ms (ESO 137 showcase B,
channels 296–391, both fields) on separate writable copies. Time the
`line.doppler.one_pass` implementation (L5 + L7 in L6) and CARACal's
route (MSUtils sumcols, then one CASA mstransform with douvcontsub).
Use CORRECTED_DATA minus MODEL_DATA, order 1, fit 0:0~36;46~95,
94 BARY channels from 1353.2783203125 MHz in 1.671875 MHz steps,
nearest, four threads. One observation per available route, **nash,
exclusive**. Include startup and MS writes. Record output sizes, rows
and grid as checks on the workload. Omit an unavailable control.
No substitute arithmetic, repeatability inference or parity claim.
L-1's two-field frame caveat applies. This measures the cost on the same
rows, outside the full CARACal workflow.

## #155 · How does multiscale wall time compare with the pre-#636 tree?

Use [dev-img-3k](../docs/agents/dev-fixtures.md), target scan 4, field 3,
CORRECTED_DATA, the [archived dev bench argv](results/weights-split-496/nash/bench/dev-img-3k/main-3/image-report.json)
at 3,072² and 3″, 8 joined channels, unit weights, Briggs 0.5, multiscale,
mask 5σ and stop 3σ.
A is d7a25dbf^1 (44ef721b), B is main. Run AB BA AB at 16 threads,
**nash, exclusive**. Report paired B/A wall and CPU ratios and their
medians. This comparison includes intervening merges. It cannot isolate
the effect of the peak search change.

## #134 · What does a second socket buy for GeMClean?

Use [R0s image 1](compact-subminor-633.md), UHF 1752418159, the checked
target with held-out B flagged. Replay the archived first image argv on
DATA with the [corrected depth](results/fast-subminor-depth/receipts/cfg-R.yaml)
(12) and main's fast sub-minor loop. One run each at 1, 4, 8, 16 and 32
threads, **nash, exclusive**. Bind the first 16 on node 1, then add 16
on node 0 and allow both memory nodes. Report wall, CPU and peak RSS,
speedup from one thread and wall(16)/wall(32). A step below 1.3× is
a reason to profile (#134 in [the backlog](improvement-backlog.md)).

For both image experiments, warm the input and wheel before sampling.
Compare relative file sets and SHA-256 of all FITS and mask products
across every run within each experiment. Keep time-bearing reports apart.
Missing outputs, a failed command, unequal products or mean neighbour
load over four cores preclude an equal-output timing conclusion.
No randomized orders, tuning or retries.

## For the coordinator

Check the sources and dry run in the run book. Archive the receipts,
record tool timings and any missing arms after the run. The separate
#406 schedule awaits installation by the coordinator.
