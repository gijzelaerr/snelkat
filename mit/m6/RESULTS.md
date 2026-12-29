# SPDX-License-Identifier: MIT

# M6 code writer, round 1

This is the historical first run. See [RULES.md](RULES.md) for the
amended rules, Rayon dependency, rerun and current integration gates.

2026-12-28 on glacier, Windows, 16 logical CPUs. The supplied main export
has no Git metadata. Its M6 declarations identify 864b3b1aa. The MIT bindings
require two units excluded by the licence split in #263. The replacement
uses the frozen M6 spec including review 3, the declaration bundle, the
exported MIT binding and public probe results. The original implementation
and issue tracker were outside this run. No commit was made.

## Integration

Use `src/weights.rs` as the Rust weights module and `core_weights.py` as
the Python module in snel. The Python module imports the existing relative
`core` module and calls `core.extension()`. No new runtime dependency,
CLI option or environment setting is required. The Rust module uses std.
The workspace, package initializer, stub, tests and probe drivers are for
standalone verification only. The stub links the unchanged exported
`core/src/ffi_weights.rs` by path and supplies a test-only caller of
`imaging_weights_tapered`. Its Python double checks buffer sizes and types
and uses this DLL in place of PyO3. No other removed module is needed.

Keep each grid's batches in input order. Finish once, rank filter once,
apply tapers once and look up factors for each batch. The statistical weight
of a supported sample may be zero. An end channel that loses support in
the cut can still alter every surviving Briggs factor through the earlier
density statistic. On the cutend fixture, the full and trimmed single
outputs were 8.524305760860443 and 6.00641718506813 at the same count
and statistical sum of 18. The line callers and their retry policy are unchanged.

## Reproduction

Run from the export root in PowerShell with the approved 0.7.0 interpreter
path in `$py`. The synthetic wheel probe creates its temporary MS and FITS
products under `mit/m6/target` and removes them on exit.

```powershell
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_TARGET_DIR = Join-Path (Get-Location) 'mit/m6/target'
Set-Location -LiteralPath .\mit\m6
cargo build --offline --release
cargo test --offline --workspace -- --test-threads=4
cargo test --offline --workspace --release -- --test-threads=4
cargo clippy --offline --workspace --all-targets -- -D warnings
rustfmt --edition 2024 --config skip_children=true --check src/lib.rs src/weights.rs tests/contract.rs stub/src/lib.rs stub/src/tests.rs
ruff check --no-cache __init__.py core_weights.py stub/core.py test_weights.py replay.py timing.py
ruff format --check --no-cache __init__.py core_weights.py stub/core.py test_weights.py replay.py timing.py
& $py -I -B -W ignore .\test_weights.py 2>$null
& $py -I -B -W ignore .\replay.py 2>$null
& $py -I -B -W ignore .\timing.py 2>$null
```

Both Cargo profiles passed 10 kernel tests and 3 ABI tests. Clippy with
warnings denied, rustfmt, Ruff lint and Ruff format passed. Five Python
tests passed by direct invocation. Neither the wheel environment nor the
default interpreter has pytest. No packages were installed.

## Comparisons

A and S refer to `array_probe.py` and `sky_probe.py` in
`research/results/mit-spec-m6/`. The three corresponding saved
`*-output-glacier-windows.txt` receipts are the references. W denotes
the 3.7 readback. Python used NumPy 2.5.5 with 52 explicit mantissa bits
for long double. The application version printed by A comes from the
probe's host environment.

* A ran with the wheel and then with the standalone API. Both matched all
  171 saved lines, including eight seed-7 shape, dtype and byte checks.
  The fresh pair matched on 1,273 arrays including packed sums. The replay
  also compared 240 additional cases, seed 263, with varied rectangular
  dimensions, robustness, super weights, selection, rank options and
  statistical zeros. All compared outputs matched byte for byte.
* S ran the fresh wheel CLI on all 46 synthetic jobs, seed 20261228,
  one imaging thread, in 23.457 s on the final full run. The candidate
  used the same synthetic MS inputs and job list with a test adapter for
  metre selection, grouping, CLI switches, header arithmetic and empty
  outputs. It calls M6 for Stokes I, grid construction, filters, tapers and
  factors. The wheel and adapter each matched all 50 saved lines. All 726
  successful non-MFS header triples matched byte for byte after FITS number
  serialization. There were 42 successes and four expected refusals
  (nomax 0, end 3, gap 1, fullcube 3). Five extra single-output nomax
  controls matched the wheel.
* W comparison used the saved numeric readback. Only logs were available
  in the supplied case directories. Checks covered the printed observations
  for 16 scans, 750 grids, 12 XX columns, 782 planes and 46 empty planes.
  This includes nonzero grid values where printed, scan increments to the
  printed eight places, the printed flagged factors, counts and sums.
  Header comparisons to W allow 1e-12 absolute per the spec. The 3.7
  rank headers use narrow products and its conflicting switches use the
  shared result. The 0.7.0 comparison uses wide products and explicit disable.
  No 3.7 binary or upstream code ran here.
* An early test adapter tried an unavailable table getter. Reading the
  frequency column with the public column getter fixed the fixture read.
  A subsequent last-digit difference came from comparing unformatted
  sums with FITS numbers. The wheel's WSCIMGWG cards show one leading
  digit and 15 fractional digits in exponential notation. The adapter now
  uses that format before readback and retains the unformatted sums for
  W01. No tolerance was added to the wheel comparison.

## Indicative timing on glacier

Windows, 16 logical CPUs, shared machine, Cargo jobs 4, Rayon limit 4,
OpenBLAS 1. The candidate kernel is serial. The release DLL uses the stub
binding and the wheel uses its public Python binding. Both calls include
output allocation. The same 4,096 rows by 128 channels were passed to
both implementations, seed 263. The default Briggs call returned its grid
and sums. The Stokes call used four correlations with 10% flag probability.
Each pair passed shape, dtype and byte comparisons before timing.

Wall time in milliseconds from `timing.py`, two warmups then twelve
alternating-order pairs. These are indicative samples only.

| Call | Implementation | Median ms | Repeats in measurement order, ms |
|---|---|---:|---|
| Briggs | M6 | 26.783 | 26.222, 26.444, 26.065, 26.063, 31.363, 25.991, 25.782, 30.007, 31.743, 31.610, 31.541, 27.121 |
| Briggs | 0.7.0 | 26.916 | 26.270, 28.038, 26.362, 27.343, 27.059, 24.437, 26.477, 27.197, 26.880, 27.328, 24.774, 26.953 |
| Stokes I | M6 | 4.035 | 4.057, 3.942, 4.021, 3.927, 4.083, 3.899, 3.912, 4.048, 4.241, 4.082, 4.181, 4.020 |
| Stokes I | 0.7.0 | 5.830 | 5.820, 5.751, 5.839, 5.922, 5.762, 5.737, 5.820, 5.806, 6.168, 6.036, 5.977, 6.251 |

## Rule ledger

A pass covers the standalone M6 behavior on this host. NS means the full
rule needs a caller, platform, data or build unavailable here. The notes
give the part exercised even on NS rows. Review 3 additions are tracked
separately below the original 94 IDs.

| ID | Result | Evidence or remaining dependency |
|---|---|---|
| P01 | Pass | Batch test and A zero-weight lookup separate q, factor and taper |
| P02 | Pass | Natural unit factors in A and Rust limit test |
| P03 | Pass | Rust and Python 1, 10, 100 cell example |
| P04 | Pass | Monotonic Briggs test from −5 to 5 |
| P05 | Pass | A B order, B total and S cutend |
| P06 | Pass | A B bits for six robustness values |
| P07 | Pass | A shape and rect above and below one |
| P08 | Pass | A rank and W rank cells |
| P09 | Pass | S gauss and gaussunit, equal angular FWHM and f32 words |
| P10 | Pass | S inner, outer, edgecos, overlap and rectangular Rust test |
| P11 | Pass | Separate, grouped and pooled grid results in S, Rust batch equivalence |
| P12 | NS | CLI supplies the default and disable policy. Adapter exercised sep, join, off |
| I01 | Pass | A constants |
| I02 | Pass | A four helper signatures |
| I03 | Pass | A Stokes and sums signatures |
| I04 | Pass | A positional and keyword imaging signature |
| I05 | Pass | A defaults, omitted grid, golden shape and dtype |
| I06 | Pass | Strided and array-like inputs, nonzero selection, A rect |
| I07 | Pass | Settings and classes compiled against the MIT binding |
| I08 | Pass | Rust shape test and C shape and cell output |
| I09 | Pass | Rust hand order, lengths and C output test |
| I10 | Pass | Rust batch and empty axes tests, MIT C binding |
| I11 | Pass | A mapping order and count type, C packed values |
| I12 | NS | Actual C status 0 and 1, null outputs and adapter lengths passed. Full PyO3 build unavailable. No panic induced for status 2 |
| I13 | Pass | Grid assembled from two batches, different lookup splits, reader flags independent |
| A01 | Pass | A pad sweep and Rust padding |
| A02 | Pass | A default cell and each independent axis default |
| A03 | Pass | A shape sweep, Rust rounding and zero dimension query |
| A04 | Pass | A scale hex witnesses |
| A05 | NS | 4,097 wheel divisions matched on Windows. Plain f64 ties here. Linux extended-precision check remains |
| A06 | Pass | A I shape, Python striding and mismatches |
| A07 | Pass | A I and Rust overflow, finite flagged hand and NaN cross hand |
| A08 | Pass | A NaN, negative and flagged candidates, Rust signed zero tie |
| A09 | Pass | A shapes, empty rows and channels, Rust invalid lengths |
| A10 | Pass | A invalid shape, scale, mode, width and rank errors |
| A11 | Pass | A C signed v and rect conjugates |
| A12 | Pass | A C shift and all three Y witnesses |
| A13 | Pass | A C borders, B exclusion, Rust unselected overwrite |
| A14 | Pass | A NaN and unphysical wavelengths, Rust infinite offsets |
| A15 | Pass | A order, channel order, B total and batch total |
| A16 | Pass | A C cancellation, signed and nonfinite cells in all modes |
| A17 | Pass | A B order, reversed input and outside samples |
| A18 | Pass | A B bits, exact f64 grid bytes |
| A19 | Pass | A C coincident zero q, rect and Rust batch lookup |
| A20 | Pass | A products, Rust subnormal, signed sums and rg wide versus narrow |
| A21 | Pass | A empty, mismatch, standalone NaN and native maximum |
| R01 | Pass | A rank and S r1, r3 |
| R02 | Pass | A levels, offsets and Rust inert cases |
| R03 | Pass | A both axes, odd and even offsets and corners |
| R04 | Pass | A two clips and R bits in both row orders |
| R05 | Pass | A R signed |
| R06 | Pass | A Briggs and natural rank jobs |
| R07 | NS | CLI parser and defaults unavailable. S r0, r1, r3, r4 and rs factors matched |
| T01 | NS | Caller selects rows. Adapter clip and rowbr passed with selection before density |
| T02 | NS | Caller computes metre lengths. Adapter mlo and mhi passed both inclusive endpoints |
| T03 | Pass | Rust clip then cut, S rc, bcut and cutend |
| T04 | Pass | S gauss, gausssub, edgesub and Rust unequal scales |
| T05 | Pass | S Gaussian anchor sums, hex words and full scan |
| T06 | Pass | S cuts at both hard boundaries |
| T07 | Pass | S inner and nomin |
| T08 | Pass | S outer through its zero boundary |
| T09 | NS | Grid leaves only origin on scan, five controls matched. Exit status belongs to CLI |
| T10 | Pass | S both and overlap |
| T11 | Pass | S edge and nonint, Rust unequal scales |
| T12 | Pass | S edgecos, onlyedgecos, edgesub and Rust corner |
| T13 | NS | Header writer unavailable. Rust rg and adapter reproduce wide and narrow words separately |
| T14 | Pass | Rust rg exact four f32 words, absent taper grid bits, hard limits and S both |
| M01 | Pass | S sep and pair per-group density grids |
| M02 | Pass | S mf, join and pairmf, shared grid and per-group counts |
| M03 | NS | CLI switch precedence. Adapter off, switch and last matched the wheel |
| M04 | Pass | S sub and joint over the selected slices |
| M05 | Pass | S br and bcut pooled normalizer |
| M06 | NS | Existing MIT line caller kept. Needs masked integration runs |
| M07 | NS | Existing MIT caller kept. Needs batch retries, ordering and MFS handling |
| M08 | NS | Existing MIT caller kept. Needs config and stage validation |
| M09 | NS | Existing MIT caller kept. Needs resume tests |
| E01 | NS | Raw CLI refusal unavailable. Adapter found end 3, gap 1 and the successful YY control |
| E02 | NS | Existing MIT caller kept. Needs interval retry and interior-hole tests |
| E03 | NS | Existing MIT caller kept. Needs restored FITS planes and headers |
| E04 | Pass | S fullone, trimone, fullcube, trimcube and W surviving sums |
| E05 | NS | Existing MIT caller kept. Retry policy requires integrated wrapper |
| G01 | NS | Missing original checkpoints, archived wavelengths and controls |
| G02 | NS | Missing original MS selections and branch extension |
| G03 | NS | No 19-job visibility, q and spectrum byte comparison possible |
| G04 | NS | Historical oracle and repeat controls unavailable |
| G05 | NS | G4 dirty and PSF planes and 3.7 references unavailable |
| G06 | NS | G4 headers and beam references unavailable |
| G07 | NS | Missing G2 and G3 files and reference manifests |
| G08 | NS | Full branch extension, campaign and line tests unavailable. Standalone golden keys passed |
| W01 | Pass | Rank and taper positions, separate f32 and f64 products against printed readback |
| W02 | NS | All 12 printed XX arrays and flagged factors matched. Real MS parallel-hand writeback unavailable |
| W03 | Pass | S and W edge products and omitted limits, five single-output controls |
| W04 | NS | W shared and S separate results reproduced. Actual switch handling needs CLI |
| W05 | NS | Grid evidence for lost and flagged ends matched. Actual retry and image policy needs wrapper |

**Totals** — 66 passed, 28 NS, 0 failed.

## Review 3 and coordinator hand-back

The batch declarations were implemented and tested. The added all-digit
probe gate passed at the standalone array and sky-adapter boundaries.
A real candidate CLI rerun and T0 through T6p dirty and PSF byte comparisons
remain integration gates. No image equivalence or speed claim follows from
this run. For A05, `replay.py wavelengths` runs the 4,097-point check alone
without comparing platform-specific Windows transcript lines. The Linux
test and the coordinator's no-regression gate on nash remain open.

T09/W03 establish the origin exception on the supplied scan and five
single-output controls. Is any further behavior required for an omitted
outer bound outside these cases? The code keeps the origin and suppresses
nonzero radii. No alternative outer radius was inferred.

No file required a clean-room stop. No installed source line was displayed.
The licence register and release files were outside the write scope.
