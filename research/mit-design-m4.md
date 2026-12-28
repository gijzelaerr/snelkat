# M4 · An MIT gridder for snelkat (#259)

28 December 2026 · Revised after [review 1](results/mit-design-m4/REVIEW-1.md)
on the supplied main export `cf8c58839`. Design only. A fresh session writes
the spec. Implementation waits for the owner's release choice.

**Profile first, then K** (window, scalar inversion and adjoint). Keep the
full-width point spread function (PSF). The owner approved replacement on
21 December 2026 when the MIT path is **correct and no slower on nash**
within repeat spread. Faster is the aim. Only optional speed switches need
to win every pair. There is no evidence yet for a particular speedup.

**Reading the numbers.** Measurements name their source, including readings
reported by the brief, review or coordinator. Sums, ratios and ceilings
derived from those readings are estimates. All scenarios, budgets and
proposed test settings are estimates for planning. Gate constants are
decision rules. Dates, versions, IDs, mathematical constants and exact
input settings identify the evidence or protocol.

Section 1 estimates where time goes and what faster gridding or a
narrower PSF could save.
Section 2 orders the experiments and gives each a rejection test and
budget. Section 3 sets the numerical tests and explains which images
could change. Section 4 lists affected release comparisons and the byte
and image checks to repeat.

## 1. What is expensive

On the fast-loop F cut the gridder calls account for an estimated
**57.2%** of wall. Halving them would save **28.6%** of that
image. On the older complete self-calibration the estimates are **30.5%**
and **15.25%**. Neither row measures today's main. Historical measurements
below are nash wall seconds at 16 threads unless labelled otherwise.
Different builds, inputs and stopping rules require separate denominators.

| Source and measured workload | Measured times and settings | Estimated attribution or limitation |
| --- | --- | --- |
| [R0s image one, #633 step 1, F](compact-subminor-633.md), [commands](results/compact-subminor-633/receipts/step1.json), [example](results/compact-subminor-633/receipts/attrib-full-F1.json) | Wall 190.6 median, fast loop, old mask depth, ε = 1e−4. 21 inversions 73.7, 15 predictions 35.3 | (73.7 + 35.3)/190.6. About 25.8 and 4.3 in FFTs. Three PSFs among the inversions need separate timers. |
| [Older UHF R0s P-M](cpu-attribution-430.md), [receipt](results/cpu-430/receipts/attrib-P-M.json), `ef26764b`, before fast sub-minors | Wall 1,567.76, three images and solve prediction. R0s image setting f32, ε = 1e−4 (sources below) | Call timers sum to 478.3 (§2). Sampled grid + predict + solve-model prediction give 228.2 + 111.7 + 139.1 = 479.0. Adding 22.6 outside the calls for PSF/beam setup explains the brief's rounded 502 of 1,568. Brief gives ≥21 of PSF work on image one. |
| [#674 and amendment](fast-subminor-674.md), [stage CPU](results/fast-subminor-674/receipts/score.json) | At `c5f9e261` the full-PSF RF chain took 1,005.9. R0s image settings assumed, verify per call | Grid, degrid and solve-model prediction (2,904.3 + 1,235.0 + 897.8) / 9,366.9 ≈ **54% of CPU** from medians. The merged `9a7c0288` pair lacks this split. The reason for higher RF gridding CPU is unknown. CPU share cannot stand in for wall. |
| [G7 sections 3, 5 and 8](g7-nash.md), [median receipt](results/g7-nash/receipts/summary.md), GC, ESO 137-006 pilot, 0.7.0 | f32, ε = 1e−4. External wall **174.1**, internal 173.04. PSF 39.46, dirty 19.08, majors 72.90, resync 14.07 | **131.44** sums phase medians including whole major cycles. This overstates the work a gridder can save. |
| Owner's M4 brief, single image, 0.7.0 | 132 of 160 including 39.5 on the double-width PSF, ε unspecified in brief | 174.1 − 14.07 ≈ 160. The reason for that denominator is unknown. Use the measured 174.1 for GC. |

**Production accuracy.** The supplied 0.7.0 `gemclean -help` reports
ε = 1e−4 by default and single precision for ε ≥ 1e−5. The G7 receipt
shows GC at that default and GD at f64, ε = 1e−6. [R0s logs reported in
#430](caracal-compare-430.md) give single precision and ε = 1e−4 for
R imaging, and Q used WSClean's 1e−4 default. [P-M's
driver](results/cpu-430/cpu430.py) uses the R0s recipe. These establish the
imaging baseline. The individual settings for solve prediction, RF and
the brief's simulated width experiment remain unverified. Record them in
the profile and compare rates at matched accuracy and precision.

**Cause known at the workload level.** Wide-field inversion and prediction
repeatedly interpolate irregular samples and transform planes. At fixed cell
size a double-width image has four times the pixels and a larger range of
`n−1`, where `n = sqrt(1−l²−m²)`. At small angles that range grows roughly as
radius squared. More w samples may therefore be needed as well. Counting
pixels alone misses that cost. The cause of the **per-core** gap remains unknown.

[CPU attribution §9.2 and §9.4](cpu-attribution-430.md) measures on the
older R0s chain **251 s for snelkat R and 324 s for WSClean 3.7 Q-conv**
at 16 threads for inversion, including PSF/beam setup on R. On one thread
the corresponding CPU totals were 2,850 and 1,753 s (estimated ratio
**1.63**). G7 measured separate whole jobs. The wide PSFs could
explain much of that CPU gap. If the simulated one-thread PSF share below
transferred, the rest would cost (1 − 0.46) × 1.63 ≈ **0.88** of Q's
*total* inversion CPU. This estimate mixes jobs and includes Q's PSFs in
the denominator. It cannot establish a gap in ordinary inversion, poor SIMD
or a memory bottleneck.

### Three counterfactuals, no speed claim

Let `T` be total time, `G` the affected time including PSF time `P`, `s` the
factor by which that work gets faster, and `r` the fraction removed from the
PSF. With fixed cycle counts and no added overhead the new time is
`T − G + (G − rP)/s`. Thus combined savings are `G(1−1/s) + rP/s`.
The speedup from deleting all of G is `T/(T−G)`. Any other part
taking `x` seconds can save at most `x/T` of the job.

**Scenario estimates.** Assume `s = 2`. For the separate owner decision,
take PSF width from 2N to 1.5N. On simulated data on glacier the brief
reports measured shares for the three PSFs of 46% of inversion CPU on one
thread and 54% on 16. The narrower PSFs used 58% less PSF CPU on 16.
Estimated saving at unchanged other cost is 0.54 × 0.58 = **31.32% of
that inversion CPU**. Halving the whole inversion cost instead gives 50%,
and doing both gives 50% + 31.32%/2 = 65.66%. Applying `r = 0.58` to
*wall* on nash is speculative. No one-thread reduction was supplied.
The table estimates total wall savings. The last column gives a speed
ceiling. F lacks a PSF split, so leave its width effect as a formula.

| Baseline (T, G, P in s) | Gridder alone, 2× | Width alone | Both | Entire G free |
| --- | ---: | ---: | ---: | ---: |
| F calls (190.6, 109.0, P) | 28.6% | x = 0.58 P / 190.6 | 28.6% + x/2 | 2.34× |
| G7 GC, broad upper estimate (174.1, 131.44, 39.46) | 37.75% | 13.15% | 44.32% | 4.08× |
| Brief image (160, 132, 39.5) | 41.25% | 14.32% | 48.41% | 5.71× |
| P-M calls (1,567.76, 478.3, P) | 15.25% | 0.78–5.20% | 15.64–17.85% | 1.44× |
| Brief R0s (1,568, 502, P) | 16.01% | 0.78–5.20% | 16.40–18.61% | 1.47× |

For the last two rows vary P from the brief's first-image floor of 21 s
to an intentionally generous ceiling, the sum of **all** P-M
`info.*.report_seconds.psf_and_beams` (46.868 + 46.976 + 46.708 ≈ 140.55 s).
These endpoints describe the assumed P. Actual savings could be zero or
negative. The upper endpoint even counts beam work. A smaller PSF changes
which offsets CLEAN can use, can change the model and number of majors, and
needs its own science decision. Test the four combinations separately if
authorised. Never credit a width change to M4.

### What to profile next

**First measurement, before any implementation.** Have the host coordinator
pin the public 0.7.0 wheel. At f32 ε = 1e−4 and f64 ε = 1e−6, on one and
16 threads, time the same ordinary inversions **without any PSF**, the
double-width unit PSFs alone, and the combined job. Include prediction
separately. Match UVW, channel selection, weights, cell size and cycles.
For a comparison with Q, separate its PSFs too or report the missing
split. Count exact repeat PSF requests, including the cost of comparing and
handing off the result. A cannot help a single request.

Use the same input hashes and commands as G7 GC/GD, R0s image one **and**
the complete R0s chain at current mask depth with the fast loop. Include
the joined multiscale `dev-img-3k` cut. Keep a pinned current release
control alongside 0.7.0. Separate warm uninstrumented wall runs from
instrumented attribution, compare products in both. Record CPU, wall and
peak RSS on one socket, and the [#134 scaling series](nash-short-0801.md)
if making a scaling claim.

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

**Funding test for S and V, proposed before coding.** For spread and gather
separately, get the number of actual kernel-cell updates (sum of active
footprint cells over samples and planes) and divide by the corresponding
core-seconds. Use the one-core receipts where they contain both counts and
time. Whole inversion wall or a visibility count alone cannot supply this
rate. Request missing aggregate counts from the coordinator. Compare with a
measured one-core practical ceiling on nash for the same operation,
precision, weights, footprint and memory-resident working set, including
loads and stores. Use matched coverage and report clustered and diffuse
cases separately. Count neither masked samples nor FFT work in that rate.

Fund the corresponding speed experiment only if the direction materially
contributes to ordinary inversion or prediction and achieves **at most
half** that practical rate on its target. Above half, even reaching the
ceiling would give less than 2× for that loop. Missing counts or a noisy
comparison leave funding undecided. Passing is evidence of room to try,
never a forecast. **K proceeds for the licence regardless.**

## 2. A sequence of experiments

**Estimated ceilings from measured timers.** Summing the four
`info.*.parts_wall_s` maps in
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

Together R and F can remove at most an estimated **15.9%** on P-M even
if all setup, packing, FFT and other plane work became free
((101.84 + 112.92 + 35.22)/1,567.76). P overlaps F's FFT budget. If
the fraction of GC PSF time spent in FFTs were the F cut's fraction for
*all* inversions, halving those FFTs would save only an estimated
`(39.46/174.1) × (25.8/73.7) / 2 ≈ 4.0%` of GC. The true double-width
fraction is unmeasured. The 11.33% bound below assumes it is all FFT.

### Which work might go beyond the published method?

[Review 1 sections 2 and 4](results/mit-design-m4/REVIEW-1.md) reports the
Arras et al. abstract and the Barnett et al. window. This classification
is provisional pending reading the original papers. It makes no novelty
claim and infers nothing about a particular binary's implementation.

| Part | Published baseline or proposed difference |
| --- | --- |
| K | W-gridding, compact windows and automatic choice of kernel, support and oversampling are published. Independent coefficients and planning serve the licence. |
| S | Cache-friendly ordering and explicit vectorisation are published. Stable ownership is our way to test reproducibility. |
| V | Likewise for gather. The proposed batching and summation order must earn their cost. |
| R | Reusing geometry across major cycles could save repeated setup beyond the baseline. |
| F | Less transform work and fewer full-array passes are possibilities to measure against the baseline. |
| P | Specialising a real-input full PSF transform may remove work beyond general inversion. |
| A | Reusing a completed PSF avoids whole calls at the application level, conditional on repeats. |
| Width | A separate imaging choice that changes PSF support, outside the MIT replacement. |

### First part and numerical design

Start with K in both directions. Then try qualifying S and V, followed
by R, F and P. A is independent and conditional on the census.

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

**P. Real-input PSF, after K.** P needs K's window, planes, correction
and validated general inversion. Start with centred square f32 unit-input
inversions with real weights, full 2N extent and no extra complex phase on
input. Keep K's complex transform as a control. Each plane's gridded input
is real, so its Fourier transform at opposite spatial frequencies is a
conjugate pair. Use a real-input FFT, recover both members, then apply each
pixel's w phase *before* taking its real part. Handle DC and Nyquist lines
once. A complex phase on input disqualifies the shortcut. Even for a centred
field, `Re(z exp(iφ))` and `Re(conj(z) exp(iφ))` can differ. Mirroring the
finished PSF fails §3. Keep the full spatial support. For paired
calls use K for the ordinary complex data and test P's eligibility and
results separately on the unit-input side.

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

### Switches, cuts and effort

All identifiers below are proposed experiment selectors, private to the
test driver initially. They do not reserve CLI flags. Build K in small
reviews for window, scalar inversion and adjoint. Then compare one selector
at a time with it disabled and enabled on the same parent, and compare
the complete path against the shipping backend. S and V require the
headroom test in §1. P depends on K. R and F need separate cold and warm
controls. A runs only if there are matches on a complete backend.
Log actual coverage and every fallback. A mixed backend cannot pass the
final MIT gate.

**Proposed small screen on glacier**, synthetic, no observations.
Start with the §3 probe. Then use the same generator at 512² and 1024²,
16,384 rows and 8 channels, seed 259. Try random UVW, a dense central
cluster, signed long w and zero w, empty and partially masked bands.
Keep the sky inside the unit disc and the uv range sampled. Use a warm-up
and three alternating pairs on a fixed small worker budget. Check arithmetic
first. Stop an optimisation if it loses correctness, exceeds the control's
memory budget or fails to reduce median inclusive time on its intended
case. Record failures. A small Windows result can reject an optional speed
switch. Only nash can qualify one. K remains necessary for the licence.

| Switch | Upper saving with other work fixed | Cheap way to reject it | Review h | nash h |
| --- | --- | --- | ---: | ---: |
| Profile only | None | Reject a split that double counts calls, loses the parent predictor or moves the output | 2–3 | 1–2 |
| K · reference and planner | Reference alone saves nothing. Planner at most G | Reject on direct point or adjoint error, unstable correction, or no feasible plan. Time candidate plans against the scalar default. | 6–10 | 0.5–1 |
| S · tiled spread | 6.59% of P-M | Push samples onto tile seams and one hot tile. Include binning and reduction. Reject unstable bytes or skew that erases the win. | 4–6 | 1–2 |
| V · gathered prediction | 7.97% of P-M | Compare centre, corner and dense skies, random row order and held-out cells. Charge permutation and solve-model calls. | 4–6 | 1–2 |
| R · prepared geometry | ≤6.50% of P-M including even non-reusable packing | Repeat five majors as on the F cut, then change active cells. Require cold and warm correctness and net saving over all calls. | 2–4 | 0.5–1 |
| F · FFT layout, then screen fusion | ≤7.20% FFT plus at most 2.25% other plane work on P-M | Dense and sparse inputs, padded rectangles and awkward lengths. Reject if the transpose, copies or scratch cancel the saving. | 4–6 | 1–2 |
| P · real PSF | Whole PSF ≤39.46/174.1 = 22.67% of GC. Halving PSF FFT work saves ≤11.33%, about 4.0% at F's FFT fraction | Compare full complex and real planes with large w, including boundaries. Time packing, both sides and screen. | 4–6 | 1–2 |
| A · repeat PSF | Sum of avoidable repeat PSF calls. Zero for a single request, below the 140.55 s R0s envelope | Replay repeated requests, change one weight, mask bit or centre. Require misses on changes. Drop if the call census shows no net reusable time. | 2–4 | 0.5–1 |
| Complete opt-in backend | G, shared by all rows | Require forced coverage, no legacy calls, all §3 gates and paired timings | 4–6 | 3–5 |
| Smaller PSF, separate science option | At most P, see §1 | Plant an edge source and its opposite sidelobe. Compare full residuals, flux, mask and stopping. Any new failure stops this arm. | 2–4 | 1–2 |

**Estimates, my judgement**, excluding implementation, queue time and the
release repeats in §4. Review assumes one interface and one results pass
per row. Host budgets use three pairs costing roughly 0.32 h at 190.6 s
per image or 1.68 h at 1,005.9 s per chain, plus staging and profiling.
A and R need a chain check at integration even if screened more cheaply.
Reserve the one-thread full comparisons for the release window.

### Two gates on nash

The owner set the replacement rule on 21 December 2026. The coordinator
specified repeat spread as the speed margin (28 December 2026). Freeze
this proposed measurement convention before code. After owner scheduling,
the host coordinator alone runs exclusive, warm, pinned comparisons at
16 threads with identical affinity, memory policy, inputs, requested ε,
precision and products. Use three interleaved pairs (AB, BA, AB) for each
predeclared workload. Retain every run, order and rejection reason. Record
wall, process-tree CPU, peak RSS, quality, stop, call counts and hashes.
Measure both matched work and the complete jobs at their normal stops.

1. **MIT replacement.** Require complete coverage without the legacy path
   and §3 correctness. Against **snelkat 0.7.0**, require no slowdown beyond
   repeat spread on each affected nash workload. For each workload, freeze
   `δ = (max B − min B)/median B` from three valid warm 0.7.0 baseline
   walls B before testing the candidate. Require
   `median(paired MIT wall / 0.7.0 wall) ≤ 1 + δ`. Publish the baseline
   repeats and δ. Recheck the baseline in the pairs. If drift or unstable
   load invalidates it, resolve that and repeat the series without widening
   the margin. A tie qualifies. Include a same-build old/new control for
   attribution, and report any difference against current main separately.
2. **Optional speed switch.** Against the same parent with just that
   switch off, require correctness, lower wall in **every valid pair** on
   its target and no median regression on other affected workloads.
   Ambiguous results leave it off. Passing a switch comparison cannot
   substitute for the whole replacement comparison.

Keep the original reference available until both the operator and its
downstream consumers are cleared. Default changes remain the owner's call.

## 3. Accuracy before optimisation

### Direct reference and synthetic probe

Use the [Python interface](../python/snel/core_wgridder.py) conventions.
For the centred case, at pixel p = (i,j) take `l = (i−nx/2) dx`,
`m = (j−ny/2) dy`, `r² = l² + m²`, `n = sqrt(1−r²)` and **always**
`n−1 = −r²/(1+n)`. Evaluate shifts and flips in the requested coordinates
before forming the phase. For sample k in metres at frequency ν use
`φₖₚ = 2π (ν/c) [u l + v m + w (n−1)]`. Omit the last term for flat
gridding. With real mask times weight aₖ and bₚ equal to 1 or 1/n as
requested, compute directly on the actual rounded inputs

- prediction `Vₖ = aₖ Σₚ bₚ Iₚ exp(−iφₖₚ)`,
- dirty `Dₚ = bₚ Re Σₖ aₖ vₖ exp(+iφₖₚ)`,
- PSF as dirty with unit vₖ, before normalisation.

Use the real inner product on complex visibilities. The probe uses
`do_wgridding=True` and `divide_by_n=False` on both APIs,
`flip_w=False` on snelkat and `flip_w=True` on ducc0. Omitting the
flip gave a measured point error of about 1.98 of peak across the probe.

[Probe and full settings](results/mit-design-m4/probe.py), glacier, Windows,
supplied PyPI wheels snelkat 0.7.0, ducc0 0.42.0, NumPy 2.5.5. Seed 259,
512 rows × 4 frequencies, both signs of w, random weights and mask,
128² pixels of 0.0002 radians, unit source at (7,18). The second geometry
multiplies only w by 32. Maximum measured active absolute w phase at this
pixel rose from **0.856 to 27.38 turns**. Public calls only. One revision
run, measured **2.24 s** process wall on glacier (indicative, including
imports, four Rayon workers, no speed comparison). Reproduce in the export.

```powershell
$env:CARGO_BUILD_JOBS='4'
$env:RAYON_NUM_THREADS='4'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
& 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe' -I -B .\research\results\mit-design-m4\probe.py
```

**Measured in that run.** D, P and V are largest absolute differences
between the wheel and sign-aligned ducc0 divided by the corresponding
ducc0 peak modulus. Point columns compare prediction to the direct unit
source (wheel / ducc0), using the two norms defined below. Adjoint is the
wheel's relative dot discrepancy. SHA is the prefix of SHA-256 over the
wheel's concatenated D, P and V bytes.

| w scale | Type | ε | D | P | V | Point max/peak | Point rms/rms | Adjoint | SHA |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | f32 | 1e−4 | 1.21e−6 | 2.54e−7 | 5.38e−7 | 1.92e−5 / 1.93e−5 | 8.08e−6 / 8.07e−6 | 5.94e−8 | `0521d6798219` |
| 1 | f64 | 1e−6 | 3.72e−7 | 2.40e−8 | 4.71e−7 | 4.07e−7 / 1.66e−7 | 2.60e−7 / 1.01e−7 | 5.91e−16 | `b00f141dccea` |
| 1 | f64 | 1e−10 | 2.05e−13 | 3.53e−14 | 8.19e−15 | 1.38e−11 / 1.38e−11 | 8.45e−12 / 8.45e−12 | 1.77e−15 | `f4dd7d63318d` |
| 1 | f64 | 1e−12 | 3.87e−15 | 4.00e−16 | 1.60e−15 | 3.75e−13 / 3.75e−13 | 2.37e−13 / 2.37e−13 | 7.38e−16 | `d69f79c4f26d` |
| 32 | f32 | 1e−4 | 1.25e−6 | 1.29e−7 | 5.38e−7 | 1.82e−5 / 1.83e−5 | 8.09e−6 / 8.09e−6 | 5.53e−7 | `5fad57eecad9` |
| 32 | f64 | 1e−6 | 3.45e−9 | 2.26e−10 | 3.09e−13 | 6.68e−8 / 6.68e−8 | 5.62e−8 / 5.62e−8 | 8.45e−14 | `3ce96f8fea0d` |
| 32 | f64 | 1e−10 | 9.75e−13 | 5.31e−14 | 2.57e−14 | 2.38e−12 / 2.37e−12 | 1.35e−12 / 1.35e−12 | 1.75e−14 | `c0b985e0640f` |

All seven point predictions from each tool met the direct limits below.
Only the point prediction has a direct reference in this probe. All five
f64 dot discrepancies were below 1e−12. Both f32 values exceed 1e−12
and are reported separately from the double-precision test. Every
wheel D, P and V passed an in-process raw byte repeat. The first design
run also reported matching output from two processes for the original
three settings. No new cross-process or thread sweep here. Reversing data
sign changed the paired dirty bytes and preserved paired PSF bytes.
Flipping one mask bit changed standalone PSF bytes every time. These
checks do not measure cache hits in production.

At f64, ε = 1e−6, reversing both image axes about the phase centre on
the common domain changed the PSF by **0.108 of peak** (wide case 0.100),
versus 5.69e−16 with w zeroed. The w phase is unchanged under
(l,m) → (−l,−m) while the u,v phase reverses, explaining the failure.

**Reference rounding.** Subtracting one from the square root loses
significant digits near the centre. [Review 1, M4-8](results/mit-design-m4/REVIEW-1.md)
measured a spurious 3.3e−12 point error at ε = 1e−12, then 3.8e−13
with the stable form. The revised Windows probe measures 3.75e−13.
For a unit phasor estimate the binary64 rounding scale as
`16 u (1 + 2π T)` with `u = 2⁻⁵³` and T the largest sum of absolute
phase terms in turns. The factor 16 estimates the number of rounded
operations. The probe estimates **4.63e−13** and **7.22e−13** for the
two geometries. This is an order-of-magnitude floor, neither a bound on
trigonometric library error nor extra tolerance. For sums use compensated
accumulation and check convergence against higher precision, including
phase formation. If reference uncertainty can decide a pass, increase
precision or leave the case unresolved.

### Why f64 at ε = 1e−6 differed

Measured on the original geometry with the same wheel versions.
[Review 1 §1](results/mit-design-m4/REVIEW-1.md) supplies Linux results.
The glacier coordinator supplied explicit Windows thread tests with public
verbosity on 28 December 2026.

| Host | ducc0 threads | Wheel vs ducc0 dirty max/peak | Reported plan comparison |
| --- | ---: | ---: | --- |
| Linux | 1 | 1.78e−14 | Different from Linux at 4 |
| Linux | 4 and 16 | 3.72e−7 | Same difference as Windows |
| glacier, Windows | 1 and 4 | 3.72e−7 at both | Same plan at both counts |

The choice of approximation in ducc0 depends on machine as well as
thread count. The Linux plan change reproduced the discrepancy. Both
tools passed the direct point check. Why the machines choose differently
is unknown. Do not infer the selection logic or pass any plan values
to the spec or code writers. Same ε does not fix a unique numerical target.

### Operator gate

The coordinator's limits of 28 December 2026 replace the old same-ε
library agreement and single peak cutoff. Independent windows, padding
and plane spacing spend the error budget differently. Even two valid
approximations can differ by the sum of their errors.

**Reference and norms.** ε is the requested accuracy. On each product
use `rms(x) = sqrt(Σ |xᵢ|² / N)` over N entries (no mean subtraction),
`peak(x) = max |xᵢ|`, complex modulus for visibilities and the same
valid domain on both sides. Compare the output Y with the direct sum X
using E = Y − X. For predeclared cancellation cases, let L be the
summed absolute input including the weights, mask and geometric factors
of the sum. For dirty use `maxₚ |bₚ| Σₖ |aₖ vₖ|`, for the PSF put
vₖ = 1, and for prediction use `maxₖ |aₖ| Σₚ |bₚ Iₚ|`. Record L even
when the direct result is numerically zero.

| Case | RMS limit | Largest absolute error limit |
| --- | --- | --- |
| Direct sum feasible | rms(E) ≤ ε rms(X) | peak(E) ≤ 3 ε peak(X) |
| Deliberately cancelling input | Report rms and absolute error, avoid dividing by a vanishing result | peak(E) ≤ 3 ε L |
| Only when the full sum is too big, use aligned ducc0 as X | rms(E) ≤ 2 ε rms(X) | peak(E) ≤ 6 ε peak(X) |

Keep cancellation fixtures small enough for the direct test. Require
exact zero for empty input. Record the size and reason for every fallback
to ducc0, its version, machine, precision, flags, ε and thread count.
Retain direct checks on sampled rows or pixels where affordable. The
doubled limits budget for two approximations. A close match to ducc0
cannot override a failed direct check.

On identical inputs, report **new vs 0.7.0** as well. For each product
tabulate old and new errors against the same reference, their ratio where
defined, and the direct new-minus-old rms and maximum. Explain any clear
loss beyond reference and repeat uncertainty even inside the limits.
Keep failed cases and the explanation with the candidate. Include the
original fixtures, weighted dense and point skies, centres and corners,
both w signs and wide w, a flat plane, shifts, flips, division by n,
unequal axes, masks, zero weights, active zeros and cancellation.

**Adjoint and internal controls.** With real image I and complex data v,
form `s = ⟨I,D(v)⟩` and `t = Re ⟨V(I),v⟩` in high precision.
Use `|s−t| / max(|s|,|t|)`, zero discrepancy when both vanish.
Keep the **1e−12** adjoint test in double precision and all stricter
existing fixture checks. Keep **1e−12** for optimised vs scalar versions
of our own operator at fixed plan (relative rms and max/peak on nonzero
controls). Check zero controls directly. Report the relative dot error
for f32 too, alongside its existing strict fixtures. A supplementary
f32 stress diagnostic divides the absolute discrepancy by
`max(‖I‖₂ ‖D(v)‖₂, ‖V(I)‖₂ ‖v‖₂)`, with a 1e−5 screen. That denominator can dwarf a
noise-like dot product. Passing this screen alone never qualifies a path.

**Exact controls.** Keep default products byte-identical with options off.
Test A against its caller, R against cold computation, order-preserving
S and V, and pure scheduling against the same scalar arithmetic by floating
bits (including signed zeros) and file bytes. For each new backend and
fixed platform, SIMD and arithmetic, require identical SHA-256 on reruns
and across **every tested thread count**, including 1, 4 and 16. Separate
volatile reports. Check file sets, status, non-finite values, invalid
cells and metadata. An unexplained change fails.

**Glacier baseline pending.** The coordinator is measuring both public
wheels. Fill each row per precision, ε, seed, shape, offset, pixel scale,
w range, thread count and product, with the reference and receipt path.
Report both errors as fractions of the same scale and keep misses. No
result for these rows follows from the point probe.

| Case | 0.7.0 rms, largest | ducc0 0.42.0 rms, largest | Reference, settings and receipt |
| --- | --- | --- | --- |
| Large images | pending | pending | pending |
| Shifted centre | pending | pending | pending |
| Unequal axes | pending | pending | pending |
| Divide by n | pending | pending | pending |

### Freeze image limits on the old wheel before new code

The old fixed σ rule had no measured basis for each image. The
[dev fixture record](../docs/agents/dev-fixtures.md) reports a restored
change of up to **1.75σ** from a **7.6e−7** perturbation. CLEAN can
change a component, a mask or its stop. Use the following black-box
measurement on glacier to separate interpolation sensitivity from those
decisions. These are proposed settings, with no measured image limits yet.

1. **Pin each case.** Save the 0.7.0 wheel and executable versions, input
   hashes, selection, flags, weights, initial sky, geometry, full PSF,
   mask, restoring beam, thread count, environment, command and seed.
   Include each affected fixture and downstream image, each channel,
   Stokes plane and MFS product. Fix source apertures, positions, matching
   radius and off-source region from the old control before comparisons.
   Use separate fresh output names and identical input copies for each arm.
2. **Change only ε.** Run the public `gemclean` command twice per setting
   to measure repeat variation. Pair `-single -wgridder-accuracy 1e-4`
   with `-single -wgridder-accuracy 1e-5` for the production default.
   Pair `-double -wgridder-accuracy 1e-6` with
   `-double -wgridder-accuracy 1e-7` for GD. Else use ε and ε/10 at the
   same explicit precision where supported. Verify the reported accuracy
   and precision. A precision change confounds the test. Record any
   unsupported pair and settle its control before judging a replacement.
3. **Fix the work.** Start at `-niter 0` for dirty and PSF. For joined
   data retain the full PSF via `-replay-dump` on each real inversion.
   Replaying a single dump bypasses the effect being measured. Compare
   predictions of the same frozen sky and reimage their difference with
   fixed weights and one reference operator. Then freeze the mask and
   common beam and use identical `-nmiter` and `-niter` caps with adaptive
   stopping disabled where supported. Verify actual major and component
   counts from the reports. A cap alone does not ensure equal depth.
   If either arm stops early, choose a common attainable depth on the old
   pair and repeat, or record the case as unmatched. Also retain a run at
   each arm's normal stop.
4. **Measure and freeze by image.** On the same finite pixels, measure
   rms and maximum absolute differences of normal minus tightened output
   for dirty, full unit-peak PSF, residual, model convolved with the common
   beam, restored image and reimaged prediction difference. Keep PSF
   normalisation and beam parameters separately. Record physical units
   and, where meaningful, fractions of the original off-source residual
   σ (1.4826 times the median absolute deviation about its median).
   Reject changed validity masks. For each fixed-depth image and metric,
   propose as its limit the largest reproducible paired shift measured
   with the old wheel. Record repeats and freeze the table, commands,
   product hashes and paths before implementation. If the shift is zero,
   dominated by repeat noise or unresolved in the stored precision, obtain
   a better-resolved control or agree a physical limit in advance. Do not
   silently impose bit equality on a new kernel or tune from its output.
5. **Judge like against like.** Compare MIT at ε to 0.7.0 at ε at the same
   verified depths against those frozen limits. Both the operator and
   fixed-depth images must pass. For free-running CLEAN, including
   smoke-sky, judge integrated and peak flux in the fixed apertures,
   off-source noise and matched source positions. Freeze per-image bounds
   for these measures from the old normal-stop pair in the same way,
   retaining independent science requirements. Report pixel differences,
   missed or extra sources, mask changes, depth and stop decisions.
   Investigate changes instead of applying fixed-depth pixel limits to
   different solutions. Propagate the test through the full chain, keeping
   the applicable beam, model, gain, flag, held-out and convergence gates.
   A dirty-image pass cannot clear self-calibration.

| Glacier image ledger, one row per case, product and depth | Old ε / tighter ε, precision | Repeat scatter and measured shifts | Frozen limits and units | Receipt |
| --- | --- | --- | --- | --- |
| Fixed inputs and fixed-depth pixels | pending | pending | pending | pending |
| Normal-stop flux, noise and positions | pending | pending | pending | pending |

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

- The owner's brief reports **6,277 lines** for the removed Rust unit.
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

## Changes after review 1

I agree with the M4 findings. The coordinator supplied the numerical limits
and Windows measurements. The owner's rule resolves the promotion question.

| Finding | Revision |
| --- | --- |
| M4-1 | Direct Fourier reference, two-error allowance for oversized cases, old/new comparison, independent adjoint and scalar checks. Recorded the machine and thread effect at ε = 1e−6. |
| M4-2 | Calibrate each image on 0.7.0 before code. Separate fixed depth from free CLEAN. Reserve exact comparisons for unchanged arithmetic and off paths. |
| M4-3 | Classified each part against the published baseline. Gate S and V on measured room for improvement. Keep K for the licence. |
| M4-4 | Moved P behind K and estimated its FFT-only effect using the F cut. |
| M4-5 | Led with F and P-M call timers. Labelled the broader G7 scenario as an upper estimate. |
| M4-6 | Identified both inversion times, separated the PSF hypothesis from evidence and requested the ordinary-only profile. |
| M4-7 | Added signed wide w at three accuracies and measured active phase turns. |
| M4-8 | Rationalised n−1, estimated the rounding floor and added the ε = 1e−12 point check. |
| M4-9 | Defined rms, modulus peak and summed absolute input for cancellation. |
| M4-10 | Kept the f32 norm-product diagnostic subordinate to the strict adjoint checks. |
| M4-11 | Recorded production precision and ε, evidence and gaps by workload. |
| M4-12 | Added the missing M5 audit patterns below. The command-log rerun remains open. |

## For the coordinator

**Audit action for M4-12.** The earlier pattern set missed related GPL
files. Add the following case-insensitive basename check to the existing
log checks for **both** design runs, covering commands, paths and fetches.
Search the logs only. Keep the hits and their dispositions with the audit.

`(?i)\b(?:grid\.rs|core_grid\.py|shader\.rs)\b`

Distinguish text quoting this review or pattern from an actual access.
If any related source was accessed, quarantine the affected design input
before the spec. The supplied M4 results directory contained the probe and
review only. The pattern matched all three basenames in the review when
tested here. Neither run's command log was available for an access check.
No audit pass is claimed.

The supplied export has no Git history or live issue view. The gate conflicts
were present in the exported note. This revision used the supplied brief,
review, local evidence, public help and the small synthetic probe. No build,
pipeline, external fetch, similarity review or nash work. No additional
note describing the present implementation was encountered.

On import, check the index and MIT probe inventories. Carry the two gates
into the plan separately. The owner clarified on 28 December that expert
review is advisory. Correct plan §9 separately and retain the advice about
M29. Hand the validation excerpt, measured reference rows, indexed-kernel
compatibility decision and image limits to a fresh spec session. Freeze
them before code. Stop after the spec for the owner's release choice.
Keep M7/M8 rebaselining downstream of M4.

**Revision log** · Measured on the glacier local clock (UTC+02:00),
28 December 2026. Started 08:49:21 and finished 08:57:34.
