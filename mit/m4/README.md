# SPDX-License-Identifier: MIT
# M4 scalar control, round 2

The frozen #259 brief in the supplied main export calls for a licence replacement.
The implementation and the old table are absent. Everything here is standalone.
No project default, application output, release hash or installer is changed.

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
Report the identifier as `m4-scalar-1` plus its row index. Row 0 has width 16
and row 1 width 10. The row numbers are local to this build. The nominal
epsilon in a row identifies its design target. It does not certify overrides.

The [O12 search](KERNEL-SEARCH.md) selected beta at 2.30 times width,
with exponent 1/2. It includes the round 1 value 2.35 as a rejected trial.
Default padding targets 2.5, rounded up to even lengths on each axis.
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
