# M4 round 7 · whole calls on glacier

2 January 2027. Windows, shared machine, indicative only. Synthetic
inputs throughout. No observations or pipeline jobs. The missing
exclusive baseline and spread under Q04 and O94–99 preclude a speed
or promotion decision. Retain the default scalar control.

## Attribution in the requested order

[Timed calls](steps7.txt) from [steps7.py](steps7.py). One warm-up then
three measured D → V round trips in each release build. Same synthetic
array as round 5, 64 hour angles, eight channels flattened to 1,032,192
samples, seed 259, 0.02048 rad field, f32 at 1e−4, four workers.
Times are separate medians in ms, gridding / prediction. Recorded after
each cumulative change, sequentially. Other work including the scalar
shards ran concurrently. These are descriptive observations on this
host. Single-digit percentage differences in particular may be noise.

| Release snapshot | 1024² | 4096² |
|---|---:|---:|
| After the two review fixes | 895 / 837 | 3059 / 3057 |
| 1. Tile batches and transfers | 784 / 776 | 2910 / 2923 |
| 2. Planner, sorting and records | 389 / 363 | 2619 / 2435 |
| 3. Column FFT, phase and clearing | 300 / 257 | 1770 / 1027 |

Every warm and measured output SHA-256 and plan matched the corresponding
starting case. The whole-call medians supported keeping each step on
the trial path. Step 3 predates lint-only changes to slice spelling
and a type alias. The size series and final ledger use the later build.
The raw receipts pin each DLL. The scalar source stayed unchanged.

1. A 16-tile barrier and serial grid transfers restricted concurrency.
   Give a batch up to 512 tiles. Prediction reads the grid concurrently.
   For inversion, partition the output into disjoint eight-row strips.
   Each strip consumes tiles in increasing order and the wrapped high
   halo last. Tiny grids retain the literal serial transfer. The pass
   estimate includes the buffers and task slices. In the 1024 call the
   estimate went from 333,169,600 to 342,324,160 bytes.
2. Repeated activity scans rebuilt centres for different spacings.
   A single scan now collects all spacings, extrema and activity, using
   fixed row partitions and deterministic reduction. See the
   [mask representation and rare sparse budget fallback](../KERNEL-SEARCH.md).
   The earlier serial record construction and permutation moved full
   records around. Sort 24-byte (tile, signed start, index) keys and build
   full records in final order on workers. The original index breaks ties.
   Sparse selection still compacts its live keys serially. The new pass
   estimate for 1024 was 227,111,872 bytes. No score weights were refit.
3. Each column transform previously copied back through the grid, with
   a separate phase traversal and a serial clear. Keep screens, phase and
   compensated sums in column order. Inversion consumes each transformed
   strip immediately. Prediction fills each strip from the corrected
   transposed sky and writes FFT outputs only to active rows. Update
   phases in the same pass, preserving restarts, sensitive reductions
   and all signed planes. Clear the inversion grid in parallel. Transpose
   between image and workspace once per call. No negative-w folding.

For each stage save the local `_core.py` and `target/release/m4.dll`
at the same relative paths under `target/step7-N` after the offline
release build. Run `safe.py bench/steps7.py N` with N from 0 to 3 in
order. Keep the step-0 JSON in target for reference. The compact
[receipts](steps7.txt) include the library hashes, timing vectors
(wall D, wall V, process CPU D+V in seconds, warm first), peak process
RSS, diagnostics, plans and output digests.

## Test 2 at imaging dimensions

[Driver](sizes7.py) and [raw ABABAB records](sizes7.txt).
Run `safe.py bench/sizes7.py cut,L,UHF 4 1 16` followed by
`safe.py bench/sizes7.py audit`, using the isolated invocation in
the parent README. Each setting uses a fresh process. Warm up A and
B, then alternate the public wheel (A, 0.7.0) and M4 SIMD (B) three
times. One public call each for D and V, with the arm's own D as the
prediction input, as in earlier test 2 runs. Include Python, planning,
workspaces, FFTs and output creation. The last correction field is
reusable. No setup, direct checking, hashing or input generation inside
the timers. Report median times by direction. Peak RSS is cumulative
within a setting and includes the other arm and any preceding checks.
The timed child requests the specified Rayon budget before import.
M4 verifies its pool size. The public wheel exposes only the request.

These are sizing tests. Each uses **4,194,304 live visibilities**,
one unflagged synthetic channel block, 3 arcsec pixels, flip v and w,
both w signs, no shifts of the field centre and no weights. Seed 259.
Use the test-1 synthetic array, and scale w to 2.18 maximum absolute
corner turns in every field so the largest transform remains tractable.
The data sizes supplied for this task do not specify projected baselines,
time coverage, frequencies, selections or the cell sizes for L and the
cut. All such inputs here are controlled choices. Times do not extrapolate
to the plane counts or visibility density of the observations.

| Case | Pixels | Synthetic rows × channels | GHz | Approximate original visibilities/call |
|---|---:|---:|---:|---:|
| UHF imaging | 6144² | 32,768 × 128 | 0.75–0.80 | up to 100 M |
| UHF cut | 2048² | 4,096 × 1,024 | 0.60–1.00 | 20–64 M |
| L imaging | 4096² | 65,536 × 64 | 1.30–1.36 | about 64 M before flags |

Keep the full image sizes, round the cut to a representative 2048
within its 1944–2800 range and scale rows for memory and time. At
100 M samples the 88-byte records plus 24-byte keys alone need 11.2 GB,
above the 8 GiB trial budget before the grid. At 64 M they need 7.17 GB.
Using the same smaller count also bounds the cost of the single-worker
pairs and avoids conflating multiple streamed transforms with one pass.
No benchmark produced here is a release gate.

### Sampled accuracy and remaining cost

The four-worker warm-ups include an untimed direct check of D at the
four corners, centre and one interior point and of V at four samples,
including both w extremes. Use the actual rounded inputs and each arm's
own D for V. Each full product would require up to 1.58 × 10¹⁴
pixel-sample pairs. No full-image accuracy inference follows from
these samples. Both arms passed the subset RMS and peak screens.
The L-band f32 D exception to the O69 ratio screen is discussed in
[the ledger](../RULES.md), with a [post hoc same-plan comparison](corners7.txt).
Reproduce it with `safe.py bench/corners7.py L` after the series.

| Case | Precision | Padded side M4 / wheel | Planes M4 / wheel | D RMS / ε M4 / wheel | V RMS / ε M4 / wheel |
|---|---|---:|---:|---:|---:|
| UHF | f32 | 9216 / 9240 | 15 / 10 | 0.2334 / 0.1185 | 0.0097 / 0.0300 |
| UHF | f64 | 10752 / 8000 | 17 / 13 | 0.0218 / 0.2550 | 0.0073 / 0.0547 |
| Cut | f32 | 4096 / 3388 | 15 / 9 | 0.0151 / 0.3095 | 0.0439 / 0.3505 |
| Cut | f64 | 5120 / 3600 | 19 / 11 | 0.1635 / 0.5702 | 0.1177 / 0.4666 |
| L | f32 | 6144 / 6160 | 15 / 10 | 0.2474 / 0.0897 | 0.0360 / 0.0942 |
| L | f64 | 8192 / 7200 | 17 / 11 | 0.0375 / 0.3135 | 0.0234 / 0.3708 |

The signed plane span and selected padded areas still leave more
transform work in these M4 plans. The exact contribution of each to
the wall gap is unknown. Changing signed-w order would require a
dated O71/O75 decision and new calibration. Refitting the cost
coefficients was also excluded from this round.

### Whole-call results for the coordinator

Indicative glacier Windows observations, gridding / prediction in ns per
visibility. Single requests 1e−4, double requests 1e−6. Last column is
the median of the three paired (D+V) wall ratios M4 / 0.7.0. Individual
direction medians can come from different pairs. Each direction's wall
in seconds equals its ns/visibility times 0.004194304. Raw receipts include
all warm-ups, pair timings and hashes. Every M4 D and V hash and plan
agreed across the four repetitions and all three worker budgets for the
corresponding case. None of these tests used a data archive.

| Case | Precision | Workers | M4 | 0.7.0 | Paired ratio |
|---|---|---:|---:|---:|---:|
| UHF | f32 | 1 | 4053.4 / 2263.7 | 2474.3 / 2244.5 | 1.34 |
| UHF | f32 | 4 | 1866.0 / 1101.9 | 989.4 / 911.4 | 1.47 |
| UHF | f32 | 16 | 972.4 / 606.8 | 393.3 / 358.0 | 2.09 |
| UHF | f64 | 1 | 6935.3 / 3289.2 | 4001.1 / 3870.8 | 1.32 |
| UHF | f64 | 4 | 3059.3 / 1744.7 | 1450.6 / 1281.1 | 1.73 |
| UHF | f64 | 16 | 1902.1 / 1266.8 | 717.0 / 626.9 | 2.35 |
| Cut | f32 | 1 | 458.0 / 401.1 | 452.1 / 449.3 | 0.96 |
| Cut | f32 | 4 | 227.6 / 172.1 | 150.9 / 142.9 | 1.36 |
| Cut | f32 | 16 | 167.8 / 131.9 | 65.2 / 60.3 | 2.39 |
| Cut | f64 | 1 | 1225.5 / 837.4 | 768.9 / 801.5 | 1.14 |
| Cut | f64 | 4 | 531.5 / 364.6 | 244.5 / 238.5 | 1.84 |
| Cut | f64 | 16 | 371.1 / 230.8 | 111.5 / 113.3 | 2.71 |
| L | f32 | 1 | 1580.0 / 1150.1 | 1260.3 / 1221.4 | 1.08 |
| L | f32 | 4 | 534.7 / 394.8 | 365.0 / 339.3 | 1.31 |
| L | f32 | 16 | 428.9 / 311.2 | 195.9 / 172.2 | 2.00 |
| L | f64 | 1 | 5189.2 / 3861.7 | 3140.8 / 2171.3 | 1.81 |
| L | f64 | 4 | 1938.3 / 1002.2 | 807.7 / 742.1 | 1.91 |
| L | f64 | 16 | 1864.7 / 1324.1 | 766.4 / 674.4 | 2.21 |

**Keep the trial off.** The M4 round trip took longer in 52 of 54
measured pairs and in 17 of 18 paired medians. Only the one-worker
f32 cut had a paired median below one. Every 16-worker median was
between 2.00 and 2.71. Independent ledger replays, tests and other
users shared the machine. Neither these observations nor the earlier
step differences clear the target-host rule.
