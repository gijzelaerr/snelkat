# SPDX-License-Identifier: MIT
# M4 scalar control, tiled trials and measurements

The frozen #259 brief in the supplied main export calls for a licence replacement.
The implementation and the old table are absent. Everything here is standalone.
No project default, application output, release hash or installer is changed.

## Round 7 · 2 January 2027

Keep the trial off. See the [rule ledger](RULES.md#round-7--standalone-ledger--2-january-2027),
[working-precision search](KERNEL-SEARCH.md) and [whole calls](bench/round7.md).
The earlier rounds below describe their own snapshots. The scalar control
is unchanged. The automatic trial now applies a 7e−5 single-precision
floor to width 9 at 1.5 padding. The cache test covers a changed plan
with unchanged options.

The pass estimate now counts 16–512 tile buffers and their task slices.
Workers read tiles concurrently and commit each strip in tile order.
The planner collects all four spacings in one pass over active cells,
with a bounded fallback when the distinct sparse tails exhaust their
allowance. Sort compact keys by tile, signed plane and original index,
then construct records in parallel. Column FFTs consume or produce
the image directly through transposed strips. Correction, phase and
sum storage use column order internally. Caller arrays retain O17 order.

Use the isolated Python invocation below from this directory. The
numerical replay needs the saved input, wheel and direct archives in
`target` and the frozen round 5 calibration under `target/final5`.
Start with an empty `target/final7` for each new build. A run resumes
any completed cases there. Audit compares every numerical field against
the round 5 ledger, including both plans, all five hashes and both dots.

```powershell
& $py -I -B -W ignore safe.py search/floor7.py
& $py -I -B -W ignore safe.py round7.py scalar
& $py -I -B -W ignore safe.py round7.py run
& $py -I -B -W ignore safe.py round7.py audit
& $py -I -B -W ignore safe.py round7.py threads
& $py -I -B -W ignore safe.py round7.py batches
```

## Round 5 standalone trial, 2 January 2027

The default still calls the factored scalar. Existing rows keep their
original footprint and numerical method. The only new case in the scalar
window and plane-bound calculation is the half-cell start for newly
introduced odd widths. See [the independent search](KERNEL-SEARCH.md),
[tests and disposition](RULES.md) and [both measurements](bench/README.md).
Leave the trial off.

The opt-in engine names below are unchanged. On x86-64 the SIMD path
now requires AVX2 **and** FMA. All other targets use scalar packet
arithmetic. PlaneOrder is the serial version of the same arithmetic.
PlannedControl uses the factored exponential reference at the selected
plan. All geometry, correction and phase formation use f64. Complex
plane storage, FFTs, polynomial coefficients, taps and local arithmetic
use the requested precision. Under the same plan both fast directions
apply the same phase sequence and footprint.

### Storage and scheduling

Set the per-caller trial budget in bytes with, for example,
`_core.experiment("simd", 4, budget=2 << 30)` or use Rust's
`with_budget`. The next experiment selection resets the limit to 8 GiB
unless specified. The budget is for the trial's working arrays. Exclude
the application arrays, interpreter, thread stacks and allocator overhead.
It is an estimate, not a process RSS cap. The independent factored
references remain research controls for tractable sizes.

* Validate the borrowed inputs and determine the global geometry and
  selection. The plan-only automatic search materialises neither the
  active array nor an image. The radial function is monotone, so the
  extreme corners and grid neighbours of the direction origin determine
  the q range. Use one active record per sample, with its input index,
  tile and local address, three fractions, first signed plane, phased
  input or final multiplier, and prediction sum. No per-sample tap arrays.
* A fixed set of contiguous stripes counts sparse (tile, first-plane)
  keys. Prefixes in stripe order give stable destinations independent
  of worker count. Apply the permutation by cycles. Walk only occupied
  planes. Take contiguous ranges of each tile's sorted records and
  accumulate them in the same order on every worker count.
* The plane is contiguous. Each local tile has a 32-cell interior,
  room for W halo cells and padding through the maximum W of 16.
  One footprint never crosses a local row. Copy periodic runs even
  when the padded plane is smaller than the support. Flush partial
  spread sums in tile order. Gather reads the same wrapped regions.
* The [memory estimate](src/control/tiled.rs) counts the grid, 16
  tile buffers, at most 16 strips and FFT workspaces, a twiddle
  allowance, the field, phases, compensated image sums, records and
  [sparse sort storage](src/control/counting.rs). The high part of
  the f64 sum lives in the caller's destination. A single-pass plan
  is preferred. If none fits, binary search the largest fitting sample
  count per plan and stream batches through the same signed coordinate
  system. The order of partial sums can change across **different**
  budgets. The split test uses 1e−10 absolute tolerance on both products.
  An infeasible plane plus one record fails explicitly.
* The w correction uses 18 Chebyshev coefficients in squared distance.
  Validate at 257 points against the 192-node integral, and check the
  two remaining axes at every retained coordinate. O13 reports the
  combined response discrepancy bound. A caller-local one-entry cache
  holds only scales, complex phase steps and diagnostics, keyed by all
  options, the complete plan and precision. Recompute selection and
  visibility-dependent values on every call.
* Transform the footprint rows and only the retained image columns.
  Tasks own disjoint column bands with a 16-column transposed strip.
  Phases advance by complex multiplication, restarting on signed
  multiples of 16, gaps, first use and every sensitive phase. Form the
  coordinate again at restarts. Sensitive products use the existing
  fused reduction. Both directions retain unnormalised rustfft signs.

### Round 5 replay

Use the build, environment and public input archives below. Use an empty
`target/final5` directory for a new build. The scripts resume from that
directory. For a fresh scalar replay run the following in this directory.

```powershell
foreach ($i in 0,1,2,3) { & $py -I -B -W ignore safe.py scalar_replay.py final5 $i 4 }
& $py -I -B -W ignore safe.py scalar_replay.py audit target/scalar5-0.txt target/scalar5-1.txt target/scalar5-2.txt target/scalar5-3.txt
foreach ($i in 0,1) { & $py -I -B -W ignore safe.py round5.py order $i 2 }
foreach ($i in 0,1) { & $py -I -B -W ignore safe.py round5.py fast $i 2 4 }
& $py -I -B -W ignore safe.py round5.py audit
foreach ($i in 1,2) {
    foreach ($n in 1..16) { & $py -I -B -W ignore safe.py thread_replay.py $n }
}
```

The serial calibration reruns each case twice. For its comparison with
PlannedControl, reuse the two-repeat archived result only if both complete
plans, the five archived hashes and all stable metadata match. Otherwise
recompute it. The final default scalar is replayed independently on all
settings. The switch is evaluated only after writing each setting's O75
record. Keep the H exception separate.

## Round 4 measurements

[Test 1 and curved call attribution](bench/README.md) use a separate
typed Rust binary and a disposable timer build respectively. The
round 3 full calls remain test 2. See [the rule ledger](RULES.md)
for the repeat of the complete scalar checks and the limits on these
measurements. The ordinary release library has no timer dependency.

## Round 3 standalone modes

The round 2 scalar transform remains the default. The selection loop is
shared, and the automatic curved f32 rejection threshold is now 8e−9
instead of 8e−7. Acceptance at that boundary does not guarantee that
rounding to f32 can satisfy a request finer than its precision.
See [the round 3 search and cost model](KERNEL-SEARCH.md#round-3-o1216-2027-01-02),
[ledger](RULES.md) and [inner-loop benchmark](bench/README.md).

Use `with_engine(Engine::Simd, || ...)` in Rust or call
`_core.experiment("simd", workers)` on the Python caller thread before
using the normal raw operators. Reset with `_core.experiment()`.
The Python switch constructs a local pool, returns its actual size
and leaves other callers alone. The Rust path uses the enclosing Rayon
pool. `backend()` identifies the arithmetic path and `_core.diagnostics()`
returns the last trial's work estimate, correction and tap dispatch.
Use `plan_with_budget` or scope Rust execution with `with_budget` to
limit the working-array estimate in bytes. All modes keep the same
14-value info layout. Table rows are build-local.

| Rust | Python | Arithmetic |
|---|---|---|
| Control | control | Original factored scalar, original row choice |
| PlannedControl | planned | Same factored scalar on the selected trial plan |
| PlaneOrder | order | Serial scalar spread and gather with signed plane sums |
| Tiles | tiles | Same sums with disjoint tile writers and parallel gather |
| Simd | simd | AVX2 on adjacent tap products if available, otherwise Tiles |

Each active sample has a unique original ordinal. Sort layer memberships
by signed layer then ordinal. Split footprints at every 32×32 tile edge
and periodic seam. Each tile receives pieces in stable sample order.
One task owns every write to a cell. Prediction reads immutable tiles,
keeping the tap reduction in row order and returning one contribution
per sample. Both directions stream one occupied plane at a time with
compensated additions in increasing signed order. No contribution is
discarded on magnitude. The library adapter calls the existing stock
rustfft dependency unchanged for the two whole-plane dimensions. There
is no FFT tuning, specialised PSF or cross-cycle path. The scalar uses
only the numeric traits and complex type from that dependency.

## Build and replay

Work from this directory in PowerShell. Supply the authorised black-box Python as
`$py`. The tests run with NumPy and the supplied public command environment.
`safe.py` catches top-level exceptions. `check.py` suppresses traceback rendering
in unittest. Keep these environment settings for each probe.

```powershell
$env:CARGO_BUILD_JOBS='4'
$env:RAYON_NUM_THREADS='4'
$env:CARGO_TARGET_DIR=Join-Path (Get-Location) 'target'
$env:PYTHONWARNINGS='ignore'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
cargo build --release --offline
cargo test --workspace --offline -- --test-threads=4
cargo test --workspace --release --offline -- --test-threads=4
cargo clippy --workspace --all-targets --offline -- -D warnings
cargo fmt --all -- --check
& $py -I -B -W ignore .\safe.py check.py
& $py -I -B -W ignore .\safe.py pytest test_contract.py test_gates.py
$probes='..\..\research\results\mit-spec-m4'
& $py -I -B -W ignore .\safe.py "$probes\interface.py" | Set-Content -Encoding utf8 target/interface-fresh.txt
& $py -I -B -W ignore .\safe.py "$probes\rounded.py" base shift unequal cancel divn widew large | Set-Content -Encoding utf8 target/rounded-fresh.txt
& $py -I -B -W ignore .\safe.py replay.py interface | Set-Content -Encoding utf8 target/interface-m4.txt
& $py -I -B -W ignore .\safe.py replay.py rounded base shift unequal cancel divn widew large | Set-Content -Encoding utf8 target/rounded-m4.txt
& $py -I -B -W ignore .\safe.py verify.py probes
& $py -I -B -W ignore .\safe.py boundaries.py
& $py -I -B -W ignore .\safe.py verify.py repeat
& $py -I -B -W ignore .\safe.py products.py T I L controls
& $py -I -B -W ignore .\safe.py score.py target/all.txt T I L controls
& $py -I -B -W ignore .\safe.py verify.py audit target/all.txt
& $py -I -B -W ignore .\safe.py repeat.py
```

Pytest is optional for these same test classes and was unavailable in this run.
The public wheel is used only in the test and probe modules. The scalar library
uses rustfft for numeric traits and the complex type only. The stub supplies
the two real implementations of the scratch marker. The crate root exports
the Rust operators. The C symbols are in `src/ffi_wgridder.rs`. Buffers must
remain allocated and contiguous for their stated counts, with no concurrent
writer. The ABI checks address arithmetic, alignment and output overlap.
`_core.py` supplies the extension signatures via ctypes.CDLL, which releases
the GIL for the native calls. Integration can instead bind the surviving
extension at the same names. The driver implements only the wgrid branch.
The separate wstack neighbour must supply the default path at integration.

## Scalar definition and independent settings

For each live sample the spread grid is the outer product of the three
vectors of real window taps multiplied by the sample and origin phasor.
Apply the finite DFT definition to each vector. Multiply the axis results
at each retained pixel, then sum sample contributions in input order.
This evaluates the sum of the spread grids by linearity. Each signed
w footprint is streamed separately, with the full integer support.
Horner evaluation multiplies by the one-layer screen. The leading factor
uses the signed first layer of that footprint. The inner-product transpose
conjugates this column and weights the final visibility. Both precisions
use binary64 geometry, compensated binary64 sums and rounding at the typed
input and output boundaries. The two-f32 weight product rounds before widening.

Grid addresses wrap in u and v. Each axis includes the left endpoint and
excludes the right endpoint on an exact tie. In the 14-value record,
`nshift` is q0, the midpoint of the actual q extrema when allowed and zero
otherwise. The coordinate is dw times (q minus q0). The signed zero layer
is at w=0, with no folding. `wmin` is the signed lowest supported layer
times dw. `nplanes` counts its inclusive span through the highest layer,
including any gaps. The two data bounds use absolute w. `ofactor` is the
smaller realised padding ratio. No active samples yield a zero record.
For the default report `m4-scalar-1` plus its row index. Row 0 has width 16
and row 1 width 10. The row numbers are local to this build. The nominal
epsilon in a row identifies its design target. It does not certify overrides.

The [O12 search](KERNEL-SEARCH.md) selected beta at 2.30 times width,
with exponent 1/2. It includes the round 1 value 2.35 as a rejected trial.
Scalar padding targets 2.5, rounded up to even lengths on each axis.
The retained Fourier coordinates then satisfy |X|, |Y| <= 0.2. Choose
dw = 0.2 / max |q - q0| over the retained field, or 1 for zero radius.
Flat fields omit the w response, phase, window and shift. The independent
choice puts all three axes in the same response test interval by default.
For live automatic requests require sigma_max >= 2 and epsilon >= 2e-14,
with the existing stricter single-precision limits. Clamp the target to
the allowed range above that padding floor. This keeps |X| and |Y| at
most 0.25. Explicit rows and grids bypass automatic feasibility checks.

The Rust sweep uses widths 6, 10 and 16, offsets j/64 for j from -64 to
64, even j for calibration and odd j for validation. For each frequency
i/500 from -0.2 through 0.2 it measures the complex residual of the
normalised discrete window against the fractional phasor. Width 6 was
rejected. The rows below are maxima, with no binary table input.

| Width | Calibration | Validation | Relative quadrature change, 64 to 96 |
|---|---:|---:|---:|
| 6 | 1.21892e-5 | 1.21002e-5 | 3.33e-16 |
| 10 | 1.29024e-9 | 1.28784e-9 | 2.22e-16 |
| 16 | 5.22277e-15 | 4.96786e-15 | 8.88e-16 |

Gauss–Legendre quadrature uses s = W sin(theta)/2 to remove the endpoint
square root. The scalar response uses order 96. The first 64-node check
under-resolved the unpadded Nyquist edge. At 32 by 24 the corner product
changed from 5.645788666999e-8 at 64 nodes to 5.645788711683e-8 at 96.
Verification uses 192 nodes, giving 5.645788711656e-8. The relative
change is 4.89e-12. The unchanged guards reject nonfinite products, magnitude
below 1e-10 or disagreement over 1e-11. The separate Rust `correction` result
reports the minimum raw product, largest inverse on the perimeter and its
pixel, field maximum, maximum extra division and convergence. On that forced
grid the largest inverse is 1.77123e7 at (0,0). Acceptance of such a forced
grid is a boundary test only. The large correction and aliasing preclude
inferring default accuracy there.

## Measurement protocol

Use seed 259 and the T, I, L, U recipes of the frozen spec. L uses rounded
inputs in the f32 settings. The 28 O104 controls per epsilon use the same
base. `products.py` predeclares a small dot before calling either operator
when the independent direct dot is below 1% of the larger norm product.
Excluded cells in the predeclaration are zeroed. The measured norm screen
uses the actual supplied arrays with excluded nonfinite samples zeroed.
The final check also requires that the measured dot qualifies. Dots are
formed at 60 decimal digits. An f32 norm screen alone never qualifies a path.

`reference.py` computes an independent compensated direct sum, including
inactive zeros, on the rounded arrays. In cancellation cases both absolute
metrics are recorded and the peak uses the declared summed-input bound.
The cancelling sky changes V only, so ordinary D is also measured in base.
O62's phasor estimate adds no tolerance. When the estimate reaches half
epsilon, the scorer uses the independent Rust two-component oracle for phase
formation through reduction and accumulation, with binary64 trig on the
reduced argument. Its change from the first direct reading is recorded.
For H, seed 7 selects 60 pixels plus all corners and 60 rows with four
channels. H always uses the prescribed 50-digit reduction on that subset
and full binary64 direct norms. The ordinary and H counts stay separate.

The saved probes in `receipts/` include the new and fresh public outputs.
In `gates.txt`, skip the SPDX line and read one JSON object per setting.
Ordered SHA-256 inputs are uvw, frequency, data, weights, mask, sky. Output
hash pairs are scalar then wheel. Each gate pair gives the verdict and the
largest fraction of its applicable limit. Errors, scalar-minus-wheel norms,
ratios, paired byte checks, inactive zeros, both plans and dot metrics are
retained. Only the complete T/I/L/control inventory passes the receipt
audit. Raw arrays stay in ignored `target/`. See RULES.md for outstanding work.

## Round 3 replay

Use the environment above and the public probes' saved raw inputs,
wheel outputs and references in target. If absent, first run products.py
as above. Start a new order run with an empty target/order directory.
The order and round3 scripts resume an interrupted run there. Do not
reuse this directory across builds without comparing the frozen inputs,
plans and reference hashes.

```powershell
& $py -I -B -W ignore safe.py search/planner.py
& $py -I -B -W ignore safe.py search/planner.py --guard
& $py -I -B -W ignore safe.py scalar_replay.py 0 1
& $py -I -B -W ignore safe.py scalar_replay.py audit target/scalar-0.txt
& $py -I -B -W ignore safe.py order.py planned 0 1
& $py -I -B -W ignore safe.py order.py order 0 1
& $py -I -B -W ignore safe.py round3.py 4
& $py -I -B -W ignore safe.py round3.py audit
& $py -I -B -W ignore safe.py recheck.py
foreach ($n in 1,2,4,16,1,2,4,16) {
    & $py -I -B -W ignore safe.py thread_replay.py $n
}
```

The two integer arguments to scalar_replay and order are the zero-based
shard and shard count. Use every shard file in the scalar audit. Each
setting has two scalar readings for each of the two orders. Where
standalone and paired selections coincide, D and P are repeated by the
paired call. Where they diverge, repeat both calls. Repeat V separately.
Compare repeat bytes before retaining one copy. Freeze the plan, O13
diagnostics, RMS, peak, worst location, hashes and measured maxima to
disk before evaluating the SIMD path. For the two different plans
compare fast against the default scalar with both relative RMS and
relative peak at most epsilon. At fixed trial plan require exact bytes
against the serial plane order and no excess over the measured O75
difference from the factored scalar. Run the independent direct and
adjoint gates as well. H retains its separate O70 status in every run.
