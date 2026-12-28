# M4 · An MIT gridder for snelkat (#259)

28 December 2026 · Design for review on the supplied main export `cf8c58839`.
**Profile first, then write the spec in a fresh session. Defer
implementation until the owner chooses a release.** Keep the full-width PSF.
There is enough work in both directions of the transform to justify an
independent implementation. There is no evidence yet for a particular speedup.

The first experiment is to count identical **unit-visibility PSF** requests.
If there are hits, reuse can pay before any arithmetic is replaced. It buys
nothing on a one-off image. The first self-contained numerical replacement
I would try is a centred, single-precision, full-size PSF. It exercises the
costly wide field, needs only real coefficients before the Fourier transform,
and has an independent point-source test. For the whole chain I would fund
the spread **and** gather loops before an FFT-only project.

## 1. What is expensive

Measured on nash at 16 threads unless stated otherwise. Times below are wall
seconds except where labelled CPU. Historical jobs have different inputs,
stopping rules and builds. Keep their denominators separate.

| Evidence | What it measures | What it leaves open |
| --- | --- | --- |
| Owner's M4 brief, single image, 0.7.0 | 132 of 160 s including 39.5 s on the double-width point spread function (PSF) | This charges whole major cycles to M4. |
| [G7 §§3, 5, 8](g7-nash.md), [median receipt](results/g7-nash/receipts/summary.md), GC, ESO 137-006 pilot | External wall **174.1** s, internal wall 173.04. PSF 39.46 + dirty 19.08 + majors 72.90 = **131.44** s. Resync alone 14.07 s. | 174.1 − 14.07 ≈ 160, but the reason for the brief's denominator is unknown. Use 174.1 for this whole job. Sums of phase medians approximate attribution. |
| Owner's brief, UHF R0s, three images, `ef26764b`, before fast sub-minors | 502 of 1,568 s, ≥21 s of PSF work in image one | [P-M receipt](results/cpu-430/receipts/attrib-P-M.json) gives 1,567.76 s. Sampled grid + predict + solve-model prediction = 228.2 + 111.7 + 139.1 = 479.0 s. Adding the **non-gridder** PSF/beam row of 22.6 gives 501.6. Use the narrower call timers below for design. |
| [R0s image one, #633 step 1, F](compact-subminor-633.md), [example receipt](results/compact-subminor-633/receipts/attrib-full-F1.json) | 190.6 s median with the fast loop and old mask depth. 21 inversions took 73.7 s, 15 predictions 35.3 s. Their FFTs took about 25.8 and 4.3 s respectively. | A cut. Three PSFs among 21 calls need their own timers. Allocating by count assumes equal cost. |
| [#674 and amendment](fast-subminor-674.md), [stage CPU](results/fast-subminor-674/receipts/score.json) | At `c5f9e261` the full-PSF RF chain took 1,005.9 s. Grid, degrid and solve-model prediction consumed (2,904.3 + 1,235.0 + 897.8) / 9,366.9 ≈ **54% of CPU** from medians. | The merged `9a7c0288` check pair lacks this split. #674 found slower grid and degrid CPU in RF for unknown reasons. Neither 54% nor 502/1,005.9 estimates the current wall share. |

**Cause known at the workload level.** Wide-field inversion and prediction
repeatedly interpolate irregular samples and transform planes. At fixed cell
size a double-width image has four times the pixels and a larger range of
`n−1`, where `n = sqrt(1−l²−m²)`. At small angles that range grows roughly as
radius squared. More w samples may therefore be needed as well. Counting
pixels alone misses that cost. The brief reports 1.63× WSClean 3.7's inversion
CPU on one thread and 251 vs 324 s wall on 16. The cause of this difference
is **unknown**. These are separate inversion figures, distinct from G7's
end-to-end jobs. Nothing here establishes poor SIMD, memory stalls, lock
contention or a bad FFT choice on current main.

### Three counterfactuals, no speed claim

Let `T` be total time, `G` the affected time including PSF time `P`, `s` the
factor by which that work gets faster, and `r` the fraction removed from the
PSF. With fixed cycle counts and no added overhead the new time is
`T − G + (G − rP)/s`. Thus combined savings are `G(1−1/s) + rP/s`.
The speedup from deleting all of G is `T/(T−G)`. Any other part
taking `x` seconds can save at most `x/T` of the job.

**Scenario assumptions from the brief.** Take `s = 2` and for the separate
owner decision take PSF width from 2N to 1.5N. On simulated data on glacier
the three PSFs consumed 46% of inversion CPU on one thread and 54% on 16.
The narrower PSFs used 58% less PSF CPU on 16. That implies 0.54 × 0.58 =
**31.32% of that inversion CPU** at unchanged other cost. If the whole
inversion could also run twice as fast, the same arithmetic gives 50%
for speed alone and 50% + 31.32%/2 = 65.66% for both. Applying `r = 0.58`
to *wall* on nash is a sensitivity calculation only. No one-thread reduction
was supplied. Here are fractions of total wall saved under those assumptions.

| Baseline (T, G, P in s) | Gridder alone, 2× | Width alone | Both | Entire G free |
| --- | ---: | ---: | ---: | ---: |
| Brief image (160, 132, 39.5) | 41.25% | 14.32% | 48.41% | 5.71× |
| G7 GC (174.1, 131.44, 39.46) | 37.75% | 13.15% | 44.32% | 4.08× |
| Brief R0s (1,568, 502, P) | 16.01% | 0.78–5.20% | 16.40–18.61% | 1.47× |
| P-M calls (1,567.76, 478.3, P) | 15.25% | 0.78–5.20% | 15.64–17.85% | 1.44× |

For the last two rows vary P from the brief's first-image floor of 21 s
to an intentionally generous ceiling, the sum of **all** P-M
`info.*.report_seconds.psf_and_beams` (46.868 + 46.976 + 46.708 ≈ 140.55 s).
These endpoints describe the assumed P. Actual savings could be zero or
negative. The upper endpoint even counts beam work. A smaller PSF changes
which offsets CLEAN can use, can change the model and number of majors, and
needs its own science decision. Test the four combinations separately if
authorised. Never credit a width change to M4.

### What to profile next

Have the host coordinator pin one current release wheel and the same input
hashes and commands as G7 GC/GD, R0s image one **and** the complete R0s
chain with the current mask depth and fast loop. Include the joined
multiscale `dev-img-3k` cut. Separate warm uninstrumented wall runs from
instrumented attribution, compare products in both. Record CPU, wall and
peak RSS at one and 16 threads on one socket, and the [#134 scaling
series](nash-short-0801.md) if making a scaling claim.

Group calls by image, channel, major, PSF size, initial dirty, residual,
image predict and solve predict. Count true repeats by equal inputs. Record
active rows/cells, precision, requested error, grid extent, w range, occupied
planes, support, fill, overlap and peak temporary bytes. Split preparation
and value packing, spreading, gathering, FFT by axis and transpose, clear,
screen and correction, reduction, allocation, I/O and wait. Sample bandwidth,
cache misses, vector utilisation and worker imbalance where available.
Reconcile mutually exclusive wall intervals on the critical path, charging
overlap once. Keep CPU totals separate. Match precision, field, weights,
cycles and output quality before comparing tools. The older
[main vs 0.7.0 run](speed-main-vs-070.md) leaves the image unsplit.

## 2. A sequence of experiments

**Derived ceilings.** Summing the four `info.*.parts_wall_s` maps in
[P-M](results/cpu-430/receipts/attrib-P-M.json) gives 113.2 + 113.2 +
113.1 + 138.8 = 478.3 s. The last term is prediction for the solver,
including 63.96 s of gathering. These are useful priorities even if
self-calibration outside M4 gets cheaper.

| Region | Seconds on P-M | Maximum fraction of old chain saved |
| --- | ---: | ---: |
| Spread / gather | 103.38 / 124.94 | 6.59% / 7.97% |
| Inverse / forward FFT | 77.83 / 35.09 | 4.96% / 2.24% |
| Setup, layout, scan and values, both ways | 51.06 + 42.08 + 3.38 + 5.32 | 6.50% |
| Screens, phases, zero and corrections | 35.22 | 2.25% |

Even free FFTs save only **7.20%** here. Spread and gather together cap at
**14.56%**. Halving M4's own time would require saving 478.3/2 = 239.15 s.
Even removing all 228.32 s of interpolation would fall short. This is why
the planner must price both interpolation and plane work.
On the [#633 F cut](compact-subminor-633.md) the corresponding
caps are (25.8 + 4.3)/190.6 ≈ 15.8% and (33.2 + 19.9)/190.6 ≈ 27.9%.
These are upper bounds for deleting measured work with everything else fixed.
Changing the kernel changes several rows. Never add that saving to the rows.

### First part and numerical design

**A. Exact PSF reuse, conditional.** Count matches before writing a cache.
At the public unit-input boundary, keep one completed *unnormalised* full
PSF with its immutable input identity for the lifetime of a job. Compare
ordered UVW and frequency bytes, selection, flags, both weight factors,
shape, cells, offsets, signs, options, precision, plan selection, backend
and numerical environment. A fingerprint may find candidates, but verify
equality. Require matching validated inputs, status and metadata. Exclude
data-dependent activity and coupled dirty/PSF calls. Never substitute a PSF
between builds or backends. If calls live in separate processes with no
cheap job-owned handoff, or ownership cannot guarantee immutability, drop A.
Include storage, comparison and transfer time. This is the smallest
independently useful change and does not discharge the MIT rewrite.

**K. Independent reference and parameter choice.** The public starting
points named in [plan §5, M4](mit-rewrite-plan.md) are Arras et al. (2021,
A&A 646 A58) for w-gridding, Barnett, Magland & af Klinteberg (2019,
SIAM J. Sci. Comput. 41 C479) for the exponential of a semicircle kernel,
and Ye et al. (2022, MNRAS 510, 4110) for wide-field accuracy. These are
reading assignments for the fresh spec run. The following choices are our
proposals. No library source, precomputed kernel rows or FINUFFT used.

Start with the direct Fourier operator in §3. Approximate the irregular
Fourier samples by spreading onto regular u, v and w coordinates with a
compact separable real window. Transform each occupied uv plane, multiply
by its complex w phase, sum the real image and divide out the window's
Fourier response on the retained field. Reverse the operations with conjugate
phases for prediction. Use the same geometry and correction for the adjoint.
Stream planes within a memory cap. Reject near-zero correction denominators.

As a first candidate use `exp(β(sqrt(1−t²)−1))` on `|t| ≤ 1`, zero outside.
Scale t by half the support. Independently optimise support, β, padding and
w spacing over subcell offsets and the whole retained field, including
corners. Compute the response by converged Gauss–Legendre quadrature.
Hold out different offsets, w signs, shifts and aspect ratios for direct
checks. Save the generation rule, search bounds, errors and rejected choices.
Among feasible plans minimise measured cost at fixed memory, starting from
`active cells × support volume` versus `planes × padded area × log(area)`.
Freeze a reproducible selection per geometry, independent of thread count
and instantaneous timing. A wider kernel may buy fewer FFTs or vice versa.
The ceiling for changing all choices together is the entire G in §1.

**P. First numerical slice.** Run only centred square f32 unit-input
inversions with real weights, full 2N extent and no extra complex phase on
input. Keep K's complex transform as a control. Each plane's gridded input
is real, so its Fourier transform at opposite spatial frequencies is a
conjugate pair. Use a real-input FFT, recover both members, then apply each
pixel's w phase *before* taking its real part. Handle DC and Nyquist lines
once. A complex phase on input disqualifies the shortcut. Even for a centred
field, `Re(z exp(iφ))` and `Re(conj(z) exp(iφ))` can differ. Mirroring the
finished PSF fails §3. Keep the full spatial support. Extend P separately
to ordinary complex data using K, then to the paired public call.

**S and V. Spread and gather.** Start from the scalar K control. For S,
assign disjoint uv tiles to workers. Bin contributions in stable sample
order and split footprints at tile edges with one writer per cell. Measure
the extra index traffic and halo reads. Vectorise across adjacent cells,
keeping each cell's addition order fixed. For V, give each visibility to
one worker, gather from read-only tiles and sum in fixed plane order.
Batch neighbours for locality, scatter back to original order. Use the
real inner-product adjoint test at every step. SIMD across independent
samples avoids changing horizontal sums. Test both uniform and concentrated
coverage. No atomics with schedule-dependent floating sums.

**R and F. Amortise repeated work.** R keeps an immutable geometry plan
across major cycles only while its coordinate, activity and option keys
match. Recompute data-dependent values. Budget index bytes per sample and
fall back to streaming when the budget is exhausted. F batches independent
axis transforms with a blocked transpose and writes only the retained image
through the phase and correction step. First hold the FFT arithmetic fixed,
then try skipping provably empty input lines or unwanted output lines of
the final axis. Reverse the restriction under the adjoint. Never drop a
small nonzero contribution. Test a changed FFT factorisation separately
under the numerical gate.

### Switches, cuts and effort

All identifiers below are proposed experiment selectors, private to the
test driver initially. They do not reserve CLI flags. Build K in small
reviews for window, scalar inversion and adjoint. Then compare one selector
at a time with it disabled and enabled on the same parent, and compare
the resulting complete path against the shipping backend. P can precede
the general inverse and predictor. S, V, R and F can be assessed separately
once their scalar direction exists. A runs against either complete backend.
Log actual coverage and every fallback. A mixed backend cannot pass the
final MIT gate.

**Own proposed cheap screen on glacier**, synthetic, no observations.
Start with the §3 probe. Then use the same generator at 512² and 1024²,
16,384 rows and 8 channels, seed 259. Try random UVW, a dense central
cluster, signed long w and zero w, empty and partially masked bands.
Keep the sky inside the unit disc and the uv range sampled. Use a warm-up
and three alternating pairs on a fixed small worker budget. Check arithmetic
first. Stop an optimisation if it loses correctness, exceeds the control's
memory budget or fails to reduce median inclusive time on its intended
case. Record failures. A small Windows result can kill a design, never
promote one.

| Switch | Upper saving with other work fixed | Cheap way to reject it | Review h | nash h |
| --- | --- | --- | ---: | ---: |
| Profile only | None | Reject a split that double counts calls, loses the parent predictor or moves the output | 2–3 | 1–2 |
| A · repeat PSF | Sum of avoidable repeat PSF calls. Zero on G7, below the 140.55 s R0s envelope | Replay repeated requests, change one weight, mask bit or centre. Require misses on changes. Drop if the call census shows no net reusable time. | 2–4 | 0.5–1 |
| K · reference and planner | Reference alone saves nothing. Planner at most G | Reject on direct point or adjoint error, unstable correction, or no feasible plan. Time candidate plans against the scalar default. | 6–10 | 0.5–1 |
| P · real PSF | Whole PSF ≤39.46/174.1 = 22.67% of GC. Halving just PSF FFT work saves ≤11.33% | Compare full complex and real planes with large w, including boundaries. Time packing, both sides and screen. | 4–6 | 1–2 |
| S · tiled spread | 6.59% of P-M | Push samples onto tile seams and one hot tile. Include binning and reduction. Reject unstable bytes or skew that erases the win. | 4–6 | 1–2 |
| V · gathered prediction | 7.97% of P-M | Compare centre, corner and dense skies, random row order and held-out cells. Charge permutation and solve-model calls. | 4–6 | 1–2 |
| R · prepared geometry | ≤6.50% of P-M including even non-reusable packing | Repeat five majors as on the F cut, then change active cells. Require cold and warm correctness and net saving over all calls. | 2–4 | 0.5–1 |
| F · FFT layout, then screen fusion | ≤7.20% FFT plus at most 2.25% other plane work on P-M | Dense and sparse inputs, padded rectangles and awkward lengths. Reject if the transpose, copies or scratch cancel the saving. | 4–6 | 1–2 |
| Complete opt-in backend | G, shared by all rows | Require forced coverage, no legacy calls, all §3 gates and paired timings | 4–6 | 3–5 |
| Smaller PSF, separate science option | At most P, see §1 | Plant an edge source and its opposite sidelobe. Compare full residuals, flux, mask and stopping. Any new failure stops this arm. | 2–4 | 1–2 |

**Estimates, my judgement**, excluding implementation, queue time and the
release repeats in §4. Review assumes one interface and one results pass
per row. Host budgets use three pairs costing roughly 0.32 h at 190.6 s
per image or 1.68 h at 1,005.9 s per chain, plus staging and profiling.
A and R need a chain check at integration even if screened more cheaply.
Reserve the one-thread full comparisons for the release window.

**Promotion proposal.** After owner scheduling, the coordinator alone runs
nash timings, exclusive, on pinned identical builds except for the selector,
warm input, same node and memory policy. Use AB, BA, AB at 16 threads,
retain all failed runs and record wall, process-tree CPU, peak RSS, quality,
call counts and hashes. Require lower wall in every valid pair on the target
and no median regression on the other affected workloads, plus repeatable
products. Overlap or noise that obscures the result leaves it off. Require
a faster complete path against today's default too. No change to default
bytes without an explicit owner decision. The oracle remains available
until the whole replacement passes.

## 3. Accuracy before optimisation

### Measured here, synthetic only

The MIT [Python interface](../python/snel/core_wgridder.py) gives the
conventions. On this centred case, at pixel (i,j) use
`l = (i−nx/2) dx`, `m = (j−ny/2) dy`, phase
`φ = 2π (ν/c) [u l + v m + w (n−1)]` with baselines in metres.
Prediction of a unit pixel is `weight × mask × exp(−iφ)`. Inversion takes
the real part with the opposite sign. Use the real inner product on complex
visibilities. For this convention set `do_wgridding=True` and
`divide_by_n=False` on both APIs, `flip_w=False` on snelkat and
`flip_w=True` on ducc0. Forgetting the flip gave about 1.98 relative
prediction error against the analytic point in all three cases.

[Probe and full settings](results/mit-design-m4/probe.py), glacier, Windows,
supplied PyPI wheels snelkat 0.7.0, ducc0 0.42.0, NumPy 2.5.5. Seed 259,
512 rows × 4 frequencies, both signs of w, random weights and mask,
128² pixels of 0.0002 radians, unit source at (7,18). Public calls only.
Reproduce in the export with PowerShell.

```powershell
$env:CARGO_BUILD_JOBS='4'
$env:RAYON_NUM_THREADS='4'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
& 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe' -I -B .\research\results\mit-design-m4\probe.py
```

D, P and V below are max absolute wheel minus aligned ducc0 differences
divided by the corresponding ducc0 peak modulus, for dirty, PSF and
prediction. Point uses the analytic visibility as reference. Adjoint is
the difference of the two scalar products divided by the larger magnitude.

| Precision, ε | D | P | V | Point, wheel / ducc0 | Adjoint, wheel |
| --- | ---: | ---: | ---: | ---: | ---: |
| f32, 1e−4 | 1.21e−6 | 2.54e−7 | 5.38e−7 | 1.92e−5 / 1.93e−5 | 5.94e−8 |
| f64, 1e−6 | 3.72e−7 | 2.40e−8 | 4.71e−7 | 4.07e−7 / 1.66e−7 | 5.91e−16 |
| f64, 1e−10 | 2.05e−13 | 3.53e−14 | 8.19e−15 | 1.45e−11 / 1.45e−11 | 1.77e−15 |

All three wheel cases passed a second in-process raw byte comparison of D, P
and V. Two fresh processes printed identical results. SHA-256 prefixes of
the concatenated arrays in table order were
`0521d6798219`, `b00f141dccea`, `f4dd7d63318d`. Reversing the data sign
changed the paired dirty bytes and preserved paired PSF bytes. Flipping one
mask bit changed standalone PSF bytes every time. This does not establish
real hit rates or thread independence. At f64, ε = 1e−6, reversing both
axes about the phase centre on the common domain changed the PSF by
**0.108 of peak**, versus 5.69e−16 with w zeroed. The w phase is unchanged
under (l,m) → (−l,−m) while the u,v phase reverses, explaining the failure.

The aligned f64 difference at 1e−6 exceeds 1e−12 on this additional case.
The two independent point errors are both below ε. The cause of the
remaining inter-tool difference is unknown. It is unsafe to assume equal
ε implies the same approximation. This probe neither reproduces nor
supersedes the original validation fixtures.

### Proposed limits to settle in the frozen spec

1. **Exact route.** Off must keep all default products byte for byte.
   Require the same for A against its caller, R against cold computation,
   order-preserving S, V and pure scheduling against the corresponding
   scalar arithmetic. Check floating bits including signed zeros and file
   bytes explicitly. Also require per-platform identical SHA-256 across
   repeated runs and worker counts 1, 4 and 16 for each new backend with
   fixed SIMD and arithmetic. Separate volatile reports. Reject any
   unexplained difference, missing or extra product, status change, new
   non-finite value or changed invalid-cell handling.
2. **Operator.** Retain the [M4 plan](mit-rewrite-plan.md) gates on their
   original fixtures, same-ε ducc0 peak agreement at the specified
   1e−12 to 1e−14, adjoint error ≤1e−12 and thread-independent hashes.
   Before coding, obtain the exact per-case gate excerpts and run both
   reference binaries, including a pinned current build. If a gate
   conflicts with independent coefficients, stop for a decision. Do not
   silently weaken it, choose a favourable ε or copy a table. For **new**
   synthetic cases propose max absolute error ≤ε times the direct DFT
   peak for each of dirty, PSF and predicted visibilities, exact zeros on
   empty input. Test weighted dense and point skies, centres and corners,
   both w signs, a flat plane, shifts, flips, division by n, unequal
   extents, masks, zero weights, active zeros and cancellation. For the
   extra adjoint stress suite use the absolute dot discrepancy divided
   by the larger product of operand norms, zero discrepancy when both
   vanish, ≤1e−12 f64 and ≤1e−5 f32. The f32 allowance is for rounding
   in the single-precision reductions. Keep stricter existing fixtures.
3. **Image impact, own conservative proposal.** Independent quadrature
   and interpolation change truncation error. Real FFTs and a new
   factorisation can change rounding. Isolate each against a direct small
   transform and the K control. Those causes can justify a numerical
   comparison only after attribution. Before seeing an alternative, freeze
   each reference image's field, exclusion mask, beam and off-source
   residual noise σ (1.4826 × median absolute deviation about the median,
   the Gaussian MAD conversion). Use the smaller of this and any existing
   frozen noise. For each channel, Stokes and MFS image require difference
   rms ≤0.01σ and maximum ≤0.05σ on finite pixels for dirty, residual and
   common-beam restored products. Apply the same limits to unit-peak PSF
   differences multiplied by the reference sum of absolute model fluxes,
   and model differences restored through the same beam. Reimage prediction
   differences with fixed reference weights and operator. Require the same
   limits there too. A missing reliable σ or zero model scale calls for an
   exact check or a separately frozen physical reference before proceeding.
   For example, [G7 pilot σ = 0.9594 mJy](results/g7-nash/receipts/scores/compare.md)
   gives 9.594 and 47.97 µJy. These are extra same-code replacement limits,
   independent of looser comparisons between imagers.
4. **Propagation.** Check fixed inputs and a fixed major count first,
   then each full chain at its true stop. Preserve all existing gates for
   masks, source positions, flux, beams, models, gains, flags, held-out
   data and convergence. A changed stop or discrete choice needs explicit
   review. [Dev fixture rules](../docs/agents/dev-fixtures.md) report a
   restored change up to 1.75σ after a 7.6e−7 perturbation. Keep exact-only
   cases exact, particularly smoke-sky at its own stop. Passing a dirty
   image or a fixed-depth comparison does not clear self-calibration.

**Would default images change?** No default is changed here. A and pure
reordering of independent work qualify only on tested equality. K, P,
changed FFTs and any altered sum can change bytes if selected. CLEAN can
amplify them. A passing tolerance is evidence for the owner, never authority
to move a default or replace a hash.

## 4. What a 0.8.0 landing would invalidate

Use the release candidate's actual call log and product manifest. A design
or spec alone invalidates nothing. With a dormant selector, prove off-path
equality, normal CI and release-build provenance. Check dispatch overhead
on a cut. Do not replace old receipts. If an enabled path affects time,
repeat each affected timing for a release claim **even with equal bytes**.
Rerun unmeasured rows on the final build once. If products differ, stop
default promotion and repeat every dependent quality check before any
owner-approved rebaseline. An old comparison still describes its old commit.

| Part enabled | Earliest output to compare | Reach |
| --- | --- | --- |
| A | Full PSF and metadata on each hit | Repeated-image jobs only if dispatch is free on misses. A differing hit fails. |
| P | Full and cropped PSF, normalisation and fitted beam | Eligible f32 images, CLEAN and every later prediction and solve using them. No direct change to a prediction-only call with fixed sky. |
| S | PSF and dirty or major residual | Every inversion using it, including the inputs to deconvolution, and descendants |
| V | Predicted cells, model columns and residuals | Major cycles, predict-only, solved gains and later images. A fixed-input inversion without prediction is a control. |
| K, R, F or complete engine | Both directions that use the changed plan or transforms | Union of the preceding rows. Check cold, reused and streamed paths. |
| Width | PSF support and all downstream CLEAN decisions | Separate owner-approved imaging arm, never fold into the release baseline by default |

### Measurement ledger

- **Release timing (#607 in the brief).** The local [checklist](results/release-timing/README.md)
  and [harness](../tools/release_timing.py) carry predecessor #407. I could
  not verify #607's live text. Rebuild the final candidate and pair with
  actual v0.7.0. On `--set uhf-d` repeat image and selfcal including
  prediction. For a full-chain headline rerun the paired flag → calibrate →
  apply → image → selfcal sequence from clean copies. On `--set cuts`
  repeat `dev-img-3k` and keep `dev-cal` as the paired frozen-model control.
  Record wall, CPU, RSS, profiles, report phases and new JSON/table/timing
  rows. The harness does no product comparison. Do not reuse its pre-tag
  0.7.0 vs 0.6.0 receipt as the new control.
- **[Main vs 0.7.0](speed-main-vs-070.md).** Replace M (`fdd42285`) with
  the final pin, rebuild both arms including V (`3e354051`) the same way.
  Repeat the R0s smoke, three interleaved pairs and stage attribution under
  the original flags, affinity and load rules. Check all three images and
  gain stores within and between arms. The historical 144-product comparison
  is evidence only for those builds. Retain header/pixel and gain differences.
  Add a same-commit old/new pair to isolate M4.
- **WSClean.** Repeat the affected [G7](g7-nash.md) GC/WM and GD/WN
  settings, 1 and 16 threads, including the §10.6 tuned 3.7/3.8 comparisons
  used in the paper. Repeat the brief's inversion comparison separately
  once its exact commands are pinned. Recheck precision, cycle counts,
  memory, exact dirty block, score, common-beam rms and maximum, Q and
  flux. Preserve the existing class B misses and the one-run caveat.
  For multiscale run [#156](multiscale-wsclean38-156.md) P and E against
  3.8 under its own masks and depth. Refresh [#134 and #155](nash-short-0801.md),
  joined I and IQUV memory (#157, #32 per [roadmap](roadmap.md)), and
  any current image claims from [the 3.8 rebaseline](wsclean38-rebaseline.md).
  An unchanged external-only comparison needs no new science score.
- **Self-calibration and CARACal.** Repeat affected R0s single/dual and
  Q-converged comparisons including [#674](fast-subminor-674.md), held-out
  [R3](fast-subminor-r3.md) and [#596](major-single-596.md) A, planted
  sources B and L-band C if cited as current. Keep the #430 held-out
  split, stop, flag and product rules. For [#605 §§2–6](caracal-rows-605.md)
  **S** is saved R2 tables only. **C** compares solutions and corrected
  calibrators, reusable if its model and calibration inputs and results
  are unchanged. **T** needs R from the same scan 7 handoff through
  selfcal and final image, re-score all five measures against K and Q.
  **F** needs the own-flags chain's image and comparison, report only.
  Retain the flag comparison if identical. Preserve the pre-R bounds.
  Reuse controls for quality only with exact input and version receipts.
  If the handoff was deleted or differs, regenerate its prerequisites.
  Rerun paired controls for new cost ratios. Do not reopen the historical
  threaded CARACal cost or infer a new ratio from it.
- **Other release gates.** For each candidate with changed bytes trace
  from the earliest difference through every consumer. Include [L-1](l1-line-gate.md)
  cubes, masks and derived products, [MSv4](msv4-image.md), [DD16](dd16-real.md),
  [UHF](uhf-gate.md), [S band](sband-gate.md) and the [batch set](roadmap.md)
  wherever the release uses that path. Recompute #670 if its input cube
  changes. A fixed-input #221 pre-imaging comparison is independent. A
  replay with frozen inputs bypasses gridding, so keep that control and
  also regenerate the dump to test the new chain.

These jobs dwarf an isolated cut. For scheduling only, the source notes
estimate **10–13 h** for #156, **5.5 h** for #596 and **7–8 h** for #605
T plus **4–5 h** for F if fully repeated with prerequisites ready.
They are separate from the engineering estimates, with shared inputs and
possible reuse. No estimate here authorises a job.

### Byte and image checks to inventory before opening M4

- The brief updates the single removed Rust unit to **6,277 lines**.
  Keep [C options and caller](../core/src/ffi_wgridder.rs),
  [Python bindings](../core/py/src/lib.rs), [Python API](../python/snel/core_wgridder.py),
  [image metadata](../python/snel/core_imaging.py) and the
  [multi-input caller](../core/src/gridder_gram.rs) in the interface
  inventory. Cover f32/f64, mixed input precision, unit and paired PSFs,
  product weights, masks, invalid inputs, overrides, information fields,
  errors, dispatch, normalisation and FITS orientation. The public indexed
  kernel override and row query need an explicit compatibility decision.
  An old numeric index must never silently select an unrelated new kernel.
  Plan §4 retires the table-identity assertion. Replace it with independently
  generated accuracy and coverage tests, retain the old fixtures as controls
  and agree on compatibility before removing anything.
- Based on filenames in this export, have the coordinator enumerate the
  assertions and archives for `test_core_wgridder`, `test_wgridder_nan_558`,
  `test_df2b_wgrid`, `test_df2c_campaign_gridder`, `test_df_exact_418`,
  `test_p2_gridder`, Rust operator/adjoint and memory tests. Then the
  DF5-O, G6 model, G7 defaults, G8 wheel/identity and GeMClean suites
  (FITS, report determinism, multi-MS, replay, start model, memory),
  #383 stability, #210 mask cube, #156, selfcal hashes #637, line,
  polarisation, mosaic, DD and lightcurve consumers. Verify actual calls
  before excluding any. This is an inventory for the coordinator, no
  unit test bodies read.
- Run [the output-hash gate](../tools/output_hash_gate.py) in both CI
  environments with their runtime references. Compare A1 small through
  `image`, Sp, Sd including solver flags, and `lightcurve` snapshots,
  spectra and time series. Keep the gain gate and preceding stage hashes.
  Compare relative file sets, raw bytes and canonical data separately.
  Cover MODEL_DATA, flags, masks, beams, per-channel and MFS dirty, PSF,
  model, residual and restored FITS, gain arrays and stable reports. Include
  all [dev-smoke variants, dev-img-3k and replay](../docs/agents/dev-fixtures.md),
  #406 history, documentation fixture and full local archive checks. An
  image hash difference is never fixed by just regenerating references.
  Keep the old manifest and require a disposition for every changed file.

## For the coordinator

This is a design only, based on the owner's brief, local documentation,
permitted interfaces, timing receipts and the linked synthetic probe.
The export has no Git history or live issue view. The receipt dates and
pins above identify historical evidence. No current-main profile, build,
pipeline, external fetch, similarity review or nash work here.

Claude review is pending. On import, index this note and register the MIT
probe in the audit inventories. The owner clarified on 28 December that
expert review is not a gate. Correct plan §9 separately and retain the
advice about M29. Next, a fresh spec session needs the exact validation
excerpt, current black box, compatibility decision and per-fixture noise
references. Freeze those before code. Stop after the spec for the owner's
release choice. Keep M7/M8 rebaselining downstream of M4.
