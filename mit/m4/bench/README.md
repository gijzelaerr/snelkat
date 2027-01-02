# SPDX-License-Identifier: MIT
# M4 round 4, test 1 frozen 2027-01-02 before timing

On nash only, require **at least 2.0 times the 0.7.0 f32 cell-update
rate** in both prediction and gridding, one pinned core. Below that
threshold a much faster gridder is unlikely. Compare the median rates
over five warm repeats per direction. Run prediction first. Report f64
separately. A nonpositive wheel slope, a changed plan or a failed check
invalidates a comparison. No glacier measurement qualifies. This
is a diagnostic screen, independent of the O94–O99 release gates.

Use a single plane, 1024 square image, f32 at 1e-4 and f64 at 1e-6.
Use the active MS coordinates when supplied, otherwise seed 259 synthetic
baselines. Sort by tile then w. Time only native tile traffic, tap
evaluation and a whole support square per visibility. Count W² cells per
sample using each arm's own reported support. Round 3 uses double tiles
even for single inputs. The separate typed microbenchmark measures the
requested grid precision and is not a timing of that full operator.

For the wheel subtract a distributed 1/8 subset from the full public
flat call at fixed full-call kernel and grid dimensions, alternating
order. Divide by the difference in active counts. The subtraction assumes
equal fixed costs including FFT, fixed planning, image correction and
grid setup, comparable locality and approximately linear sample work.
Selection, input checks, per-row copies, sorting and any internal
allocation that scale with count remain in the slope. Check linearity
with a half sample. Treat this as an external estimate, never an
internal timer.

## Reproduction

Run from mit/m4 with the environment and release build in
[the standalone instructions](../README.md). Use an available logical
CPU number for the allocation. The benchmark process pins itself and
sets Rayon to one before loading either arm. Its single-threaded Rust
child sets and checks thread affinity on Windows and verifies the
inherited mask on Linux. Normal builds and tests keep the four-worker
budget. All commands use the authorised Python and suppress tracebacks.

```powershell
cargo build --release --locked --offline --bin inner
& $py -I -B -W ignore safe.py bench/inner.py --cpu 6
```

For a supplied MS add `--ms $ms --start $start --stop $stop --field
$field --dd $dd --column DATA --tile-rows $rows --block $channels` and
set `--cell` in radians. The existing test 2 reader supplies Stokes I.
Keep live nonzero visibilities common to both directions. Select an
interval that fits memory, since the active row/channel pairs are
materialised together. Flatten to wavelengths with a one-channel
frequency of 299792458 Hz, unit weights and the same rounded complex
values for both arms. No MS was supplied for this round.

The synthetic cut has 64 stations, 44 within 500 m and 20 within
4 km, radii uniform in area. Project 2,016 cross baselines at latitude
−30.7°, declination −40° over 32 hour angles from −4 to +4 hours and
eight frequencies from 0.9 to 1.2 GHz. Use NumPy default_rng(259),
normal complex samples, 2e−5 rad pixels and 516,096 samples. The payload
digest covers the ordered u, v, w, real and imaginary values as five
little-endian doubles per record.

Use the ordinary M4 flat plan for that precision outside the clock.
Sort both arms by the 32×32 tile of the first periodic support cell,
then signed w. Precompute group boundaries, wrapped starts and the union
of touched tiles per group. In the clock, copy those one to four tiles
from the backing plane into a working buffer, evaluate both vectors of
window taps at each fractional coordinate, then reduce the full square
to one complex number or add it to the buffered cells. Write every
touched tile back on spread. Shared tiles are reloaded on the next
group. Grid initialisation and clearing, sorting, planning, process I/O
and the final real-dot check are outside the timer. The native plane
has a nonconstant pattern for prediction. The wheel uses a seeded
nonzero sky to produce its own plane. These timings compare work,
not equality of the two planes. The binary has a separate direct
cell-by-cell test of edge, overlap and periodic cases at both widths.

The public 0.7.0 O49/O50 extension uses preallocated aligned outputs.
With w disabled, it reports zero w planes and still performs a 2D
operation. Freeze its automatic full-call kernel index and dimensions
per direction. Require the forced full output to match automatic bytes,
then check width, dimensions, index, plane count and active counts.
Alternate strides 8, 2, 1 and 1, 2, 8 over the same ordered input.
The endpoint slope is (full ns − eighth ns) / 451584 on this cut.
The two shorter slopes diagnose departures from linearity. Fixed
extension dispatch approximately cancels. Any internal reordering,
changing working sets or sample-dependent planning can bias the
comparison. In particular the slope need not isolate arithmetic.

### Profiling the curved calls of test 2

```powershell
& $py -I -B -W ignore safe.py bench/instrument.py
cargo build --release --offline --locked --lib --manifest-path target/r4-timers/Cargo.toml --target-dir target/r4-timers/target
& $py -I -B -W ignore safe.py bench/split.py --cpu 6 interleaved
```

`instrument.py` generates a disposable copy under the ignored target
directory. Only timing statements and a counter reader are added to
the copy. The original library and planner are unchanged. Stage clocks
span whole loops or calls, including the wait for workers. Counters
are drained after the public timer stops. Selection and planning exclude
the nested field computation. The residual includes Python, ABI, pool
handoff, untimed traversal, deallocation and timer overhead. The
instrumented wall is an attribution control. Use the separate regular
build for uninstrumented walls. Each of six passes including warm-up
must reproduce the ordered test 2 input and output digests for the
corresponding build and fixture in glacier.txt.

On the wheel, repeat each automatic call with its reported kernel and
grid, then vary only the weights. Require forced and automatic results
to agree bytewise. For the sparse call keep every eighth active sample
and signed and absolute w extrema. Require every plan field except
nvis to stay fixed. Also time the all-zero selection on the same shapes.
Reverse probe order on alternate passes. With F the forced wall, S the
sparse wall and N and M the corresponding active counts, estimate the
full sample-dependent part as (F − S) N / (N − M). This assumes linear
active work and unchanged occupied-plane work. The zero call measures
the empty-selection path including output handling. F less these two
terms estimates live fixed work. Automatic minus forced estimates the
increment due to automatic choice, including noise. It cannot isolate
all planning. The interface does not individually expose the wheel's
bins, tile traffic, taps, arithmetic, FFTs, corrections or copies.

## Round 4 readings, glacier Windows, 2027-01-02, all indicative

One logical CPU (6) on a shared 16-thread host. No real observation,
exclusive run or qualification. [Raw repetitions](round4-glacier.txt)
are JSON lines after skipping comments, including the native warm-up
and the full-call warm-ups at index zero. Times are integer ns unless
normalised per visibility. [Pilot series](round4-pilot.txt) are separate.

### Test 1

| Precision | Direction | W M4 / wheel | M4 ns/vis | Wheel estimated ns/vis | M4 Gcell/s | Wheel estimated Gcell/s | Rate ratio |
|---|---|---|---:|---:|---:|---:|---:|
| f32 1e−4 | Gather | 6 / 7 | 120.65 | 167.81 | 0.298 | 0.292 | 1.022 |
| f32 1e−4 | Spread | 6 / 7 | 133.47 | 171.90 | 0.270 | 0.285 | 0.946 |
| f64 1e−6 | Gather | 8 / 8 | 155.48 | 98.01 | 0.412 | 0.653 | 0.630 |
| f64 1e−6 | Spread | 8 / 8 | 162.54 | 111.32 | 0.394 | 0.575 | 0.685 |

Both f32 rate ratios are below the 2× line here. A smaller footprint
can mean fewer ns/vis without a higher cell rate. M4 used 2560² in
both rows. The wheel used 1440² and 1750² respectively. These are the
arms' own choices for 1024². At f32, 4,660 groups loaded 13,054 tiles
per pass, about 102 MiB of staged reads. At f64, 4,653 groups loaded
14,057 tiles, about 220 MiB. Spread also wrote these tiles. These are
logical transfers, not hardware miss-counter measurements. The two
native dot discrepancies divided by the sum of absolute per-sample
real dot contributions were 1.07e−10 and 8.55e−17.

Wheel median slopes from eighth to half and from half to full were
162.6 and 170.1 ns/vis for f32 gather, 162.0 and 175.7 for spread.
For f64 they were 116.2 and 81.1 for gather, 148.5 and 88.5 for spread.
The f64 endpoint estimate is especially sensitive to density or timing
noise. Native f32 spread also varied from 64.4 to 89.8 ms over five
warm passes. Keep all repeats. No speed claim.

### Test 2 attribution

Round 3's original full-call pairs and rules are below. This one-core
diagnostic replays those workloads. Each D spreads the visibilities
and each V gathers from its arm's D. The size fixture has 120,592
active samples in each direction across 16 blocks, each with a 64²
image. The edge-derived fixture has 27 across four blocks with 32²
images. The tables give ms for all blocks together. Sum within a pass
before taking the median of five warm passes, independently per column.
Consequently rounded component medians need not add to wall medians.

| Cut | Precision | Wheel wall | M4 wall | M4 timer wall | Plan | Sort + bins | Tile transfer | Taps | Spread + gather | FFTs | Corrections | Copies + buffers | Other |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Size | f32 | 82.83 | 282.72 | 285.53 | 18.63 | 34.08 | 1.45 | 57.75 | 46.56 | 11.40 | 96.52 | 5.89 | 14.26 |
| Size | f64 | 126.99 | 346.09 | 343.43 | 12.47 | 45.62 | 1.91 | 63.90 | 81.80 | 14.34 | 103.69 | 5.73 | 13.76 |
| Edge | f32 | 2.88 | 11.98 | 11.88 | 0.10 | 0.02 | 0.04 | 0.02 | 0.06 | 0.28 | 10.61 | 0.10 | 0.66 |
| Edge | f64 | 4.84 | 13.05 | 13.56 | 0.09 | 0.02 | 0.07 | 0.03 | 0.09 | 0.64 | 11.66 | 0.17 | 0.81 |

| Size | Plan | Sort + bins | Tile transfer | Taps | Apply | FFTs | Corrections | Copies + buffers | Other | Timer wall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| f32 D | 9.13 | 21.69 | 0.76 | 28.71 | 17.78 | 5.73 | 48.47 | 3.03 | 7.48 | 141.69 |
| f32 V | 9.38 | 12.39 | 0.71 | 29.04 | 28.78 | 5.66 | 48.19 | 2.86 | 6.77 | 143.84 |
| f64 D | 6.15 | 28.25 | 0.98 | 31.81 | 31.75 | 7.16 | 51.95 | 3.22 | 6.98 | 167.93 |
| f64 V | 6.42 | 17.39 | 0.92 | 32.19 | 50.06 | 7.16 | 51.74 | 2.42 | 6.79 | 175.39 |

* Plan sums selection/choice (`prepare`) and FFT plan and scratch
  creation (`fft_setup`). Sort includes constructing and sorting
  plane memberships. Only spread builds the additional tile bins.
* Tile transfer measures the explicit tiled plane ↔ contiguous plane
  copies (`Grid::read/write`). Round 3 reads or updates working tiles
  directly. Cache fills within the arithmetic, spread tile zeroing and
  compensated gather reductions are included in apply. Copies + buffers
  combines transposes with grid, bin and accumulator allocation.
* Taps include all three window allocations, evaluation and the origin
  phasor. Corrections combine node construction, field, plane screens
  and input/output scaling (`nodes + field + screens + finish`).

| Wheel, D + V | Automatic − forced | Empty path | Estimated fixed live work | Estimated sample work | Sparse / active per direction |
|---|---:|---:|---:|---:|---:|
| Size f32 | 0.29 | 1.38 | 29.30 | 50.08 | 15,125 / 120,592 |
| Size f64 | 1.10 | 1.84 | 46.79 | 76.04 | 15,125 / 120,592 |
| Edge f32 | 0.04 | 0.20 | 2.59 | 0.04 | 12 / 27 |
| Edge f64 | 0.05 | 0.27 | 4.51 | 0.05 | 12 / 27 |

**Main causes on these cuts.** M4 rebuilds the correction field for
each block in each direction. On size, that is 32 constructions per
round trip. The 96- and 192-node rules use symmetry but still require
48 + 96 cosine terms per curved pixel for the w response alone.
In f32, node construction took 12.99 ms and the axes and pixel loop
75.31 ms. The combined 88.30 ms exceeded the whole 82.83 ms wheel
call series. The f64 combined figure was 92.84 ms. The same setup
accounted for 9.83 and 10.53 ms on edge, where little sample work
exists. This isolates a substantial fixed cost.

On size the sample work also matters. M4 builds three tap vectors
once per active sample per call, sorts W signed plane memberships and
applies W³ cells. The respective widths were 6 versus 5 in f32 and
8 versus 7 in f64. That is 216 versus 125 and 512 versus 343 nominal
cell visits per visibility. The measured M4 taps, sorting, bins and
apply together took 137.44 and 191.56 ms versus the estimated 50.08
and 76.04 ms of wheel sample work. Gather alone took 28.78 and
50.06 ms. The measured FFT and tile transfers are much smaller.
The wheel's internal division of costs and the exact contributions to
the gap are unknown. Test 1's typed square cannot measure this repeated
curved work or the f64 arithmetic in the round 3 f32 path.

### Attempts and attribution limits

The first probe rejected the wheel's zero flat w-plane count before
comparison. The completed pilot used parent affinity only. A subsequent
child processor-count assertion returned 16 and aborted before timing.
That count does not identify the running CPU. Use the final directly
pinned thread run above. The pilot also overlapped scalar replay and
combined node and field times in one counter. All completed pilot
repeats are retained separately.

After scalar replay, the first sequential series on size measured
302.0 ms uninstrumented and 422.0 ms instrumented in f32. The f64
timer walls shifted from 500.4 to 345.0 ms within one warm series.
The cause of that drift is unknown. **Post hoc on 2027-01-02**, add
an interleaved series to reduce separation between the controls.
Alternate wheel, regular, timed with the reverse order by whole pass,
starting with that forward order for warm-up. The tables use all five
warm passes of this new series, labelled `interleaved` in the archive.
The previous separate-arm series is also retained and can be run by
substituting `wheel`, `timers`, `simd` in turn. The interleaved size
medians for the two M4 builds differ by about 1% in each precision.
No test 1 criterion or result was changed by the attribution rerun.

## Test 2, round 3 full-call gate frozen 2027-01-02

The coordinator's acceptance run requires a real MS on nash. At 1 and all
available threads, for each of single 1e-4 and double 1e-6, alternate
0.7.0 then M4 at least three times (ABABAB). Require at least **2.0 times**
the wheel's visibility rate **in every pair**, with M4 inside epsilon on
both raw dirty and returned visibilities. For each tile and product require
rms(error)/rms(scalar) and max(abs(error))/max(abs(scalar)) <= epsilon,
exact zeros if the denominator vanishes. Log both arms and keep misses.
An incomplete, nonfinite, empty or mismatched workload cannot qualify.
Glacier and synthetic results are indicative only. This full-call test
includes FFTs and can miss 2.0× even if test 1 passes. It is independent
of the release gates O94–O99.

Each arm is a fresh process with a matching Rayon budget set before import,
one warm pass, then one timed pass. Same rounded data in both arms. Measure
wall seconds around each public inversion and prediction, including planning
and transforms. Each arm predicts its own dirty image. Use one channel block
per call. Charge active visibilities once per direction, kernel cells by
the reported active count times support cubed (curved calls). Select by
visibility rate, never by the number of cells a method chooses to update.
Peak RSS is the process high water including imports and warm-up. Loading
and scoring are outside the clock. Time scalar control separately, once per
tile and precision. Keep the wheel's error alongside M4's.

### Running

Run from mit/m4 with its release library and the authorised 0.7.0
interpreter in `$py`. Set the environment in ../README.md first.
Use the imager's row tile size and channel block size for the supplied
MS and match the field, data description and data column. Row stop is
exclusive. The wheel's public table metadata identifies the storage
manager but does not report the imager's chosen row batch. Consequently
the row tile size is an explicit input. The default for the second
thread count is the process CPU count. Supply the coordinator's actual
CPU allocation via --threads if the process sees a different count.

```powershell
& $py -I -B -W ignore safe.py bench/run.py $ms $start $stop --tile-rows $rows --block $channels --pixels $n --cell $radians --field $field --dd $dd --column $column
```

Use a data description with four linear correlations. Read DATA
(or the requested column), UVW, WEIGHT_SPECTRUM (WEIGHT if absent),
FLAG, FLAG_ROW and selection columns with public core_ms.open_table
and getcol, including channel slices and the final partial tiles.
Resolve the data description into spectral window and polarization.
Select rows with matching data description before decoding array columns
of mixed shape. Use the wheel's public Stokes I conversion. Keep cross-correlations of
the selected field and data description. Set weights of excluded and
nonfinite-coordinate rows to zero. Stable-sort channels by frequency
within each block. Use natural weights and flip v and w. No deconvolution,
normalisation, PSF or cross-cycle work. The scalar and both contestants
receive exactly the same anonymous input arrays for each block. The
preparation process stages them and its scalar products in a temporary
directory under target for reuse by both workers. Budget disk and scalar
time accordingly, especially at large pixel counts. The scalar work is
proportional to active samples times image area times support.

Each JSON line contains one pair, including per-tile hashes, plans,
seconds, error norms, peaks, aggregate rates and RSS in bytes. Each arm
runs with its requested RAYON_NUM_THREADS in an isolated process. M4
also verifies the actual pool size. The wheel only exposes the requested
budget here. Only a full series with every meets_pair true on a real
target workload can meet the gate. No local command promotes the switch.
The indicative flag on the output is deliberate. The coordinator owns
qualification, affinity and host load.

### Glacier, Windows, indicative only, 2027-01-02

The supplied msv2-edge directory contains storage-manager edge tables.
There is no MAIN visibility table or spectral window. The --edge smoke
test reads all four variable-shape F32 cells of t05-tcellsm through the
public reader, cycles their values to form coordinates and complex samples,
takes magnitudes for weights and flags values below −1. Both smoke tests
create a temporary tiled MS with the public wheel writer and exercise
the real MS reader above. No observations were used. The size test uses
seed 259, 16,384 rows, eight channels, 4% independent flags, normal data,
uniform baselines ±500 m, weights 0.2 to 1 and 0.9 to 1.2 GHz.

```powershell
& $py -I -B -W ignore safe.py bench/run.py ../../tests/data/msv2-edge 0 4 --edge --tile-rows 2 --block 4 --threads 16 --pixels 32
& $py -I -B -W ignore safe.py bench/run.py synthetic 0 16384 --synthetic --tile-rows 1024 --block 8 --threads 16 --pixels 64
```

[Compact receipts](glacier.txt) include each pair, input and output
digests, support, RSS, rates, max differences and arm totals. An initial
edge setup failed before timing because the last cell has only one
float. Pairing real and imaginary components requires even length.
The first completed series expanded samples and broadcast that cell
over three coordinates. The second made the coordinate expansion
explicit. The final runs (edge-r3, size-r3) also traverse staged tiles in
numeric order, handle mixed data descriptions and identify the backend.
The compact receipts preserve all five completed series, 60 pairs in
total. All figures below are from the final runs and are indicative
on shared glacier with concurrent ledger replays, including the
single-thread readings. The gate was missed in every pair. The timings
include planning and transforms, so they cannot identify a spread or
gather bottleneck in isolation.

| Input | Threads | Epsilon | Median wheel s | Median M4 s | Three M4/wheel visibility rates | Worst M4 relative error |
|---|---:|---:|---:|---:|---|---:|
| Edge-derived |1|1e-4|0.002944|0.011359|0.259, 0.284, 0.248|8.16e-6|
| Edge-derived |16|1e-4|0.004430|0.016715|0.269, 0.261, 0.274|8.16e-6|
| Edge-derived |1|1e-6|0.004485|0.012940|0.402, 0.347, 0.365|4.03e-8|
| Edge-derived |16|1e-6|0.007346|0.018176|0.443, 0.404, 0.389|4.03e-8|
| Size |1|1e-4|0.103942|0.490275|0.249, 0.226, 0.191|8.56e-6|
| Size |16|1e-4|0.068234|0.361009|0.191, 0.191, 0.170|8.56e-6|
| Size |1|1e-6|0.138778|0.476922|0.273, 0.317, 0.299|8.25e-8|
| Size |16|1e-6|0.080524|0.363123|0.220, 0.213, 0.226|8.25e-8|

## Round 5 on glacier, 2027-01-02

All readings here are indicative, shared Windows host. The runs overlap
other synthetic replays. There was no exclusive timing slot. The deciding
test remains the one-core inner loop. The coordinator still has to run it
on nash. These runs make no performance claim.

### Test 1

Run the same command as above with `--cpu 6 --round4` for the matched
test, or omit `--round4` for automatic planning. The switch fixes M4's
widths at 6 and 8 and both grids at 2560². The two input hashes including
sample order match [round 4](round4-glacier.txt). All runs use 516,096
synthetic samples, warm-up then five readings. Both inner directions use
the operator's packet routine and real periodic halo copies. One load now
denotes one staged tile including its halo. Preparation, sorting, fitting
the coefficients and FFTs are outside the clock. The five wheel differences
still measure the slope of a whole call, including variable validation and
sorting costs. They do not isolate the wheel's inner loop.

| Matched direction | Round 4 ns/vis | Round 4 Gcell/s | Round 5 ns/vis | Round 5 Gcell/s | 0.7.0 slope ns/vis | 0.7.0 Gcell/s |
|---|---:|---:|---:|---:|---:|---:|
| f32 gather |120.65|0.298|26.69|1.349|243.72|0.201|
| f32 spread |133.47|0.270|27.11|1.328|249.21|0.197|
| f64 gather |155.48|0.412|43.83|1.460|161.12|0.397|
| f64 spread |162.54|0.394|53.70|1.192|160.87|0.398|

[Matched run](matched5.txt) dot discrepancies on the sum of absolute dot
terms were 1.35e−10 and 6.81e−17. [Step 3](inner5.txt), before the new
planner rows, measured 24.66/27.14 and 43.97/55.33 ns/vis. The final
[automatic run](auto5.txt) measured 24.00/24.63 ns/vis at width 7 in f32
(2.042/1.989 Gcell/s), and 54.63/61.14 ns/vis at width 8 in f64
(1.172/1.047 Gcell/s). Width 7 changes the sort keys, so the f32 automatic
input digest differs. The variation in both M4 and wheel readings is
material. Do not use a ratio across series as a speed estimate.

### Test 2

[Final paired runs](full5.txt) and [first attempt](full5-first.txt) use
`bench/full5.py`. Run through `safe.py` with arguments `1024 1e-4 3`,
`1024 1e-6 3`, `4096 1e-4 3` and `4096 1e-6 3` in that order.
Set the Rayon budget to four. The synthetic extension of the round 3
test uses the test 1 array, seed 259 with 64 hour angles and eight
frequencies converted to 1,032,192 wavelength samples at unit scale.
The signed w interval is [−20,817.74, 20,747.45], the field is 0.02048
radians across and both v and w are flipped. Every weight is one. Each
fresh process warms once and times one inversion and prediction of its
own dirty image, including planning and all copies in the public calls.
Three wheel/M4 pairs per setting. All measured output hashes agree
with warm-up and across repeats within each arm. Medians below count
a visibility once per direction. The combined column takes the median
of each pair of direction times divided by twice the sample count.

| Size | Precision | Arm | Width | Planes | D ns/vis | D Gcell/s | V ns/vis | V Gcell/s | Combined ns/vis |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
|1024|f32|0.7.0|6|9|264|0.818|279|0.773|272|
|1024|f32|M4|7|15|725|0.473|798|0.430|762|
|1024|f64|0.7.0|8|11|454|1.128|426|1.202|449|
|1024|f64|M4|8|19|1365|0.375|1155|0.443|1234|
|4096|f32|0.7.0|7|10|1579|0.217|1505|0.228|1564|
|4096|f32|M4|8|15|3085|0.166|2888|0.177|2950|
|4096|f64|0.7.0|11|13|1714|0.777|1567|0.849|1647|
|4096|f64|M4|10|17|4566|0.219|4077|0.245|4345|

The first attempt preceded reuse of the short-span counts and the
reduction in field and sum storage. M4 combined medians were 1354, 1385,
2976 and 4087 ns/vis in table order. The corresponding wheel medians were
228, 337, 846 and 1436. Both series miss the full-call timing target in
every pair. M4 performs more transforms on these plans. The exact share
of the remaining gap due to each stage is unknown.

The large synthetic calls have no affordable full scalar round trip
(1.08e12 to 1.73e13 visibility-pixel pairs per direction). Independently
sum all samples at the four corners, centre and one interior pixel and
all sky pixels at four baselines including both w extrema. Check each
arm's actual D and its own D-to-V round trip. The largest M4 relative
RMS on those subsets was 6.00e−5 for f32 and 1.34e−7 for f64.
The peak ratios were at most 4.85e−5 and 9.94e−8 respectively.
These small checks do not qualify the full-array gate. The frozen
measurement-set test, CPU allocation and acceptance rule remain with
the coordinator.

## Round 6 on glacier, 2027-01-02

[Full-call attribution and protocol](round6.md) and [split tables](tables6.md)
cover the final round 5 library at one and four workers. The new clocks
and worker profiler exist only in a separate opt-in measurement build.
The wheel comparison uses public input sweeps. All numbers are indicative
on this shared Windows host. The trial stays off.
