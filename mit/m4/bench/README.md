# SPDX-License-Identifier: MIT
# M4 round 3, inner-loop gate frozen 2027-01-02 before timing

The coordinator's acceptance run requires a real MS on nash. At 1 and all
available threads, for each of single 1e-4 and double 1e-6, alternate
0.7.0 then M4 at least three times (ABABAB). Require at least **2.0 times**
the wheel's visibility rate **in every pair**, with M4 inside epsilon on
both raw dirty and returned visibilities. For each tile and product require
rms(error)/rms(scalar) and max(abs(error))/max(abs(scalar)) <= epsilon,
exact zeros if the denominator vanishes. Log both arms and keep misses.
An incomplete, nonfinite, empty or mismatched workload cannot qualify.
Glacier and synthetic results are indicative only. This is an inner-loop
screen, independent of the release gates O94–O99.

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

## Running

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

## Glacier, Windows, indicative only, 2027-01-02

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
