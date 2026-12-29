# M6 imaging weights, code rounds 2 and 3

2026-12-28, issue #263. Code writer only. The supplied main export has no
Git metadata. The coordinator identifies the round-one code as 1451a05fa
and the declaration source as 864b3b1aa. The issue brief, frozen
[spec](../../research/mit-spec-m6.md) including both amendment sets and
[review](../../research/results/mit-code-review-m6.md) define round 2.
The original [results](RESULTS.md) describe round one only.

## Round 3 · Constructor and rank filter helper

Code review 2 identified a serial fill in `WeightGrid::new`. After
`try_reserve_exact`, `Vec::resize` wrote all 386,672,896 cell bytes on
the calling thread at side 9832. Rayon now collects exactly `size`
positive zeros into the reserved vector, with a minimum split size of
4,096 cells. This keeps the fallible reservation and initializes the
cells before accumulation. The touched-cell index is unchanged.
The R01 helper and its caller now use `mean_nonzero_factor_in_window`.
The arithmetic is unchanged.

On glacier, Windows, 2026-12-28, I used the [standalone commands](RESULTS.md)
with four Cargo jobs, four Rayon workers and the locked offline build.
The [constructor timings](TIMINGS.md) use the existing release diagnostic.

* Debug and release each passed 13 kernel and 3 ABI tests. The existing
  byte comparison passed for 1, 2, 4 and 8 workers. The timing test ran
  separately. Clippy with warnings denied, rustfmt and both Ruff checks passed.
* For a direct comparison between builds I compiled the thread test from
  stdin with an extra check around its one-worker reference. I saved the
  original bytes under `target/` and compared them to the new reference.
  All 8,778,352 bytes matched. On each build I also checked all 48,334,112
  fresh cells at side 9832 with `to_bits() == 0` and verified that a
  2³² by 2³⁰ grid at super-weight 1 returned `cannot allocate weight grid`
  on capacity overflow. No test files changed.
* The approved interpreter lacked pytest. All eight tests in
  `test_weights.py` passed directly against the release DLL.
* The full [replay](replay.py) ran from 18:17:39 to 18:18:17 local time.
  Both array transcripts matched 171 lines and all 1,273 buffer pairs
  matched byte for byte. The 4,097 wavelengths, 30 hand pairs, 100 sum
  comparisons and 252 seeded array cases passed.
* Both sky transcripts matched 50 lines. All 726 header triples matched
  in bytes. The synthetic wheel probe took 28.843 s. Five T09 controls,
  six T08 scans of 16 planes and the saved 3.7 receipt checks passed.
  The standalone scope and outstanding integration gates below still apply.

## Round 2 · Findings and decisions

* **T08.** Round one evaluated the outer cosine throughout the allowed
  radius when d exceeded b. For an enabled limit, r > b is always outside.
  Within the limit the transition applies only when d > 0 and
  r > |b − d|. Equality stays on the plateau, even at r = b if d ≥ 2b.
  The Rust test covers every integer radius from 0 through 401 for
  (256,288), (256,384), (400,464), (256,500), (256,512) and (256,640).
  The added wheel gate uses the same six pairs at radii 0,32,…,448 λ
  and a controls-only plane. Four in-cut anchors keep all 16 planes
  readable. It checks all three header values per plane and unit
  increments at the requested exact boundaries. T09/W03 remains unchanged.
* **A08.** Treating unusable YY as a zero candidate let negative, negative
  zero and NaN XX win the comparison. A flagged YY or either nonfinite
  component now forces +0 directly. Usable YY retains the ordered
  comparison with XX. The visibility average remains independent of flags.
  The wheel's reason for this asymmetry is unknown. Both A08 and T08
  regression tests failed against the original round-one kernel before
  passing with the amendments.
* **A21.** The new large comparison first failed at case 240 on the
  standalone visibility sum (hex words 41221e557b6c4994 versus
  41221e557b6c4995) and total. Grids, factors and native sums matched.
  On 100 seed-263 cases, converting during the NumPy reduction matched
  45 visibility sums and 37 totals. Materializing f64 inputs before
  summation matched 100 of each. The two NumPy paths group the additions
  differently. The wrapper now widens the selected q and the full array
  of already-rounded f32 products before reducing. The native A20 path
  and the 0.7.0 reference are unchanged.
* **Threads.** Round one used serial loops. Rayon 1.12 is already a core
  dependency. Its current pool honors a caller's pool or the environment.
  Large batches are partitioned into disjoint cell bands. Workers consume
  ordered blocks within each band while the total traverses admitted
  weights in sample order. Small batches and a one-thread pool use direct
  accumulation. The Briggs sum visits marked cells in increasing grid
  order. Transform, window evaluation, taper and lookup use independent
  work units. Rank changes are applied after all reads, so windows see
  the same original grid. [Timings and diagnosis](TIMINGS.md) give the
  shared-host measurements and the limits of the one-thread finding.
* **Zero dimension (P2).** Shape queries can return zero in either
  dimension, for example width 1 at super-weight 3. Construction then
  returns `Err("empty weight grid")`, the C call returns 1 and Python
  raises RuntimeError with code 1. The wheel can return zeros, an empty
  grid or an internal error. This intentional invalid-size difference
  is outside the gate. Zero rows or zero channels on a valid grid remain
  valid.
* **Batch API (P2).** The supplied [declarations](DECLARATIONS.md)
  require `finish(&mut self) -> Result<(), &'static str>`. It retains
  that type and returns success for valid constructed grids, including
  grids with no admitted samples. Removing the Result would break
  declared callers. No new failure case was introduced.

## Standalone evidence

A denotes the array probe. S denotes the wheel sky probe and the M6
adapter on the same synthetic inputs. W denotes the saved 3.7 numeric
readback. A pass applies to the checks in the evidence column. NS means
not testable standalone. The seven command comparisons identified in
review 1 use the live reference CLI, with M6 behind the test adapter.
That adapter supplies selection, grouping, switch handling, refusal
reporting and header serialization. It cannot verify the joined
candidate executable. Linux A05 is credited to the review's separate run.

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
| I13 | Pass | Two batches, different lookup splits and independent reader flags. Batch declarations in DECLARATIONS.md |
| A01 | Pass | A pad sweep and Rust padding |
| A02 | Pass | A default cell and each independent axis default |
| A03 | Pass | A shape sweep, Rust rounding and zero dimension query |
| A04 | Pass | A scale hex witnesses |
| A05 | Pass | 4,097 comparisons here on Windows. Linux 4,097/4,097 from code review 1, not rerun here |
| A06 | Pass | A I shape, Python striding and mismatches |
| A07 | Pass | A I and Rust overflow, finite flagged hand and NaN cross hand |
| A08 | Pass | A plus 30 hand pairs against the wheel, Rust bit tests and Python density test for unusable YY |
| A09 | Pass | A shapes, empty rows and channels, Rust invalid lengths |
| A10 | Pass | A invalid shape, scale, mode, width and rank errors |
| A11 | Pass | A C signed v and rect conjugates |
| A12 | Pass | A C shift and all three Y witnesses |
| A13 | Pass | A C borders, B exclusion, Rust unselected overwrite |
| A14 | Pass | A NaN and unphysical wavelengths, Rust infinite offsets |
| A15 | Pass | A order, channel order, B total, split batch and thread-count tests |
| A16 | Pass | A C cancellation, signed and nonfinite cells in all modes |
| A17 | Pass | A B order, reversed input, outside samples and threaded grid byte comparisons |
| A18 | Pass | A B bits, exact f64 grid bytes |
| A19 | Pass | A C coincident zero q, rect and Rust batch lookup |
| A20 | Pass | A products, Rust subnormal, signed sums and rg wide versus narrow |
| A21 | Pass | A empty, mismatch and maxima. Large array and 100 standalone comparisons with separate widening |
| R01 | Pass | A rank and S r1, r3 |
| R02 | Pass | A levels, offsets and Rust inert cases |
| R03 | Pass | A both axes, odd and even offsets and corners |
| R04 | Pass | A two clips and R bits in both row orders |
| R05 | Pass | A R signed |
| R06 | Pass | A Briggs and natural rank jobs |
| R07 | NS | CLI parser and defaults unavailable. S r0, r1, r3, r4 and rs factors matched |
| T01 | Pass | S clip and rowbr against the wheel CLI, selection before density in the adapter |
| T02 | Pass | S mlo and mhi against the wheel CLI, inclusive endpoints, counts and sums |
| T03 | Pass | Rust clip then cut, S rc, bcut and cutend |
| T04 | Pass | S gauss, gausssub, edgesub and Rust unequal scales |
| T05 | Pass | S Gaussian anchor sums, hex words and full scan |
| T06 | Pass | S cuts at both hard boundaries |
| T07 | Pass | S inner and nomin |
| T08 | Pass | S outer plus six wider-than-limit wheel scans and exact-radius grid words, including d ≥ 2b |
| T09 | Pass | S nomax refusal at 0 and all five single-output wheel controls, origin survives |
| T10 | Pass | S both and overlap |
| T11 | Pass | S edge and nonint, Rust unequal scales |
| T12 | Pass | S edgecos, onlyedgecos, edgesub and Rust corner |
| T13 | Pass | S rg header matched the wheel at full precision. Rust distinguishes wide and narrow words |
| T14 | Pass | Rust rg exact four f32 words, absent taper grid bits, hard limits and S both |
| M01 | Pass | S sep and pair per-group density grids |
| M02 | Pass | S mf, join and pairmf, shared grid and per-group counts |
| M03 | Pass | S off, switch and last. Adapter and wheel CLI agreed for both orders tested |
| M04 | Pass | S sub and joint over the selected slices |
| M05 | Pass | S br and bcut pooled normalizer |
| M06 | NS | Existing MIT line caller kept. Needs masked integration runs |
| M07 | NS | Existing MIT caller kept. Needs batch retries, ordering and MFS handling |
| M08 | NS | Existing MIT caller kept. Needs config and stage validation |
| M09 | NS | Existing MIT caller kept. Needs resume tests |
| E01 | Pass | S wheel CLI and adapter agreed on refusals at end 3, gap 1 and fullcube 3 and successful yy |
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
| W04 | Pass | Shared W last and separate S last reproduced from 3.7 receipt and live 0.7.0 CLI |
| W05 | NS | Grid evidence for lost and flagged ends matched. Actual retry and image policy needs wrapper |

**74 passed, 20 not testable standalone, 0 failed** across the 94 IDs.
The review additions below are separate from this count.

## Round 2 · Rerun on glacier

Use the setup and commands in [RESULTS.md](RESULTS.md) from the supplied
export, with the approved wheel interpreter. The isolated, warning-suppressed
scripts catch failures and print only their type and message. No new
runtime setting or CLI change is needed. The workspace now resolves
Rayon offline. Additional timing commands are in [TIMINGS.md](TIMINGS.md).

* Debug and release each passed 13 kernel and 3 C ABI tests. The ignored
  stage measurement ran separately in release mode at one and four threads.
  The thread test compared serialized native bytes for each density grid,
  total, filtered grid, tapered grid, factor buffer and all four sum fields
  in 1, 2, 4 and 8 worker pools. It includes natural, uniform and two
  Briggs settings, large and cancelling weights and unselected rows.
* The release build, Clippy with warnings denied, rustfmt, Ruff lint and
  Ruff format checks passed. Neither interpreter had pytest. All eight
  standalone Python tests ran directly against the release stub.
* A matched 171 saved Windows lines for each API and 1,273 fresh buffer
  pairs, including packed sums. The eight seed-7 golden keys passed.
  Further comparisons passed for 4,097 wavelengths, 30 hand pairs,
  100 standalone sums and 252 seed-263 array cases. The last 12 cross
  tile boundaries with 39, 2,048 or 4,097 channels.
* S used seed 20261228, one imaging thread and temporary fixtures in
  `mit/m6/target`. In the final replay (13:27:33–13:28:12 local), the
  46-job wheel probe took 29.963 s. Both transcripts matched all 50
  saved lines. All 726 non-MFS header triples matched in bytes after
  the same FITS serialization. The 42 successes and four expected
  refusals agreed. Five T09 controls and 96 extra T08 header triples
  passed. The earlier post-fix S run took 27.860 s.
* The W receipt checks passed for 16 scans, 750 grids, 12 printed XX
  columns, 782 planes and 46 empty planes. These use the saved readback
  and the spec's printed precision. They do not rerun 3.7 or compare
  unavailable binary image products.

## For the coordinator

Keep the MIT line callers as supplied. Integrate the two candidate
modules with the existing Rayon dependency. Rerun both frozen probes
through the real build and compare all digits. Require dirty and PSF
bytes against 0.7.0 from T0 through T6p and include d > b in the taper
gate, using the six cases in `replay.py` as boundary controls.
The joined executable, real writeback, full extension, masked and unmasked
line tests, archived G01–G08 comparisons and the nash timing gate remain
open. No image equivalence, throughput improvement or release decision
is implied by these checks.
