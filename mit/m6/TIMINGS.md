# M6 grid timings on glacier

2026-12-28, Windows, 16 logical CPUs, shared sandbox. Indicative wall
times only. There was concurrent work on this machine and no host lock.
These are synthetic array calls. The coordinator's timing gate on nash
is still open. The cloud review did not supply the exact inputs or
benchmark driver, so these are separate measurements.

## Round 3 · WeightGrid::new at 9832

On 2026-12-28 at 18:16:15 and 18:17:21 local time on glacier, I ran
the same [stage diagnostic](tests/contract.rs) before and after the
parallel fill. Windows, four Rayon workers, four Cargo jobs, release
build. The first interval times only the constructor, including both
the 48,334,112 f64 cells and the touched-cell index. The rank setting
labels the later filter stage and does not enter the constructor.
As in round 2, run 0 is a warm-up for each group. Times are in ms.

| Fill | Later rank size | Run 0 | Run 1 | Run 2 | Run 3 | Median of runs 1–3 |
|---|---:|---:|---:|---:|---:|---:|
| Serial | off | 68.943 | 46.691 | 42.589 | 44.104 | 44.104 |
| Serial | 16 | 40.026 | 41.431 | 36.214 | 34.907 | 36.214 |
| Parallel | off | 27.344 | 23.824 | 26.994 | 30.507 | 26.994 |
| Parallel | 16 | 24.487 | 30.822 | 23.911 | 29.201 | 29.201 |

Across the six measured calls per build the medians were **42.01 ms
before** and **28.10 ms after**. These shared-host measurements are
indicative only. The review's roughly 170 ms was not reproduced here.
No speed claim or decision on the timing gate follows from this run.

Run from `mit/m6` with the [standalone environment](RESULTS.md).

```powershell
cargo test --offline --locked --release --test contract profile_grid_stages -- --ignored --nocapture --test-threads=1
```

## Matched calls

[The script](timing.py) uses NumPy seed 263. All 20,000 rows are selected,
each with 64 channels. UVW coordinates are uniform in [−2500,2500) m,
wavelengths run from 0.18 to 0.35 m and f32 statistical weights are
uniform in [0.1,1). The calls use Briggs 0.5, 8 arcsec pixels, super-weight
1, square grids and rank filtering off or at level 3 and size 16 or 64.
M6 uses the release DLL, ctypes test host and existing C binding. The
wheel uses its public Python binding. Calls include output allocation
and copying returned arrays. Output destruction occurs outside the timer.

Each row passed an untimed shape, dtype and byte comparison of the factors,
packed sums and, where returned, the entire f64 half grid. One warm-up
pair followed. The next three pairs alternated order, starting with the
wheel. Medians and individual measurements are in milliseconds. Each
thread count started in a fresh process with RAYON_NUM_THREADS set
before import. OPENBLAS_NUM_THREADS was 1. The main table ran from
13:24:25 to 13:27:19 local time.

| Threads | Side | Rank size | Return grid | M6 ms | 0.7.0 ms | M6 repeats | 0.7.0 repeats |
|---:|---:|---:|---|---:|---:|---|---|
| 1 | 616 | off | True | 18.625 | 35.001 | 22.798, 15.667, 18.625 | 35.001, 36.022, 28.645 |
| 1 | 616 | 16 | True | 52.744 | 75.780 | 52.744, 51.706, 56.179 | 94.764, 72.086, 75.780 |
| 1 | 616 | 64 | True | 423.986 | 755.174 | 438.781, 423.986, 423.474 | 766.880, 747.941, 755.174 |
| 1 | 4916 | off | True | 160.441 | 164.646 | 169.935, 160.441, 135.746 | 164.646, 153.596, 166.800 |
| 1 | 4916 | 16 | True | 352.154 | 844.940 | 299.884, 352.154, 362.693 | 844.940, 835.836, 856.061 |
| 1 | 4916 | 64 | True | 3091.354 | 8034.359 | 3100.200, 3071.946, 3091.354 | 8086.937, 8034.359, 8030.939 |
| 1 | 9832 | off | True | 289.697 | 338.625 | 303.068, 289.697, 242.806 | 367.755, 338.625, 328.115 |
| 1 | 9832 | 16 | True | 489.078 | 901.417 | 500.659, 483.446, 489.078 | 891.035, 901.417, 924.109 |
| 1 | 9832 | 64 | True | 3390.179 | 6493.476 | 3354.390, 3418.205, 3390.179 | 6213.651, 6782.810, 6493.476 |
| 4 | 616 | off | True | 13.257 | 16.925 | 12.944, 13.308, 13.257 | 16.925, 16.592, 17.297 |
| 4 | 616 | 16 | True | 20.263 | 31.055 | 20.263, 20.834, 20.248 | 31.055, 30.253, 31.597 |
| 4 | 616 | 64 | True | 126.996 | 201.105 | 123.229, 128.484, 126.996 | 209.491, 201.105, 198.515 |
| 4 | 4916 | off | True | 54.143 | 74.625 | 54.143, 53.238, 55.853 | 75.359, 74.625, 73.220 |
| 4 | 4916 | 16 | True | 112.428 | 281.227 | 104.320, 114.292, 112.428 | 289.110, 281.227, 260.915 |
| 4 | 4916 | 64 | True | 891.990 | 2186.895 | 891.544, 891.990, 895.756 | 2257.292, 2186.895, 2164.912 |
| 4 | 9832 | off | True | 150.136 | 200.713 | 160.075, 135.101, 150.136 | 216.084, 200.713, 199.333 |
| 4 | 9832 | 16 | True | 212.904 | 402.390 | 212.904, 206.353, 222.827 | 408.471, 399.390, 402.390 |
| 4 | 9832 | 64 | True | 1049.620 | 2018.667 | 1097.581, 1021.685, 1049.620 | 2000.098, 2064.293, 2018.667 |

## One thread at 9832

**The cause of the cloud review's relative slowdown is unknown.** The
original kernel on these inputs did not reproduce the reported 1.57
ratio with rank off or 1.19 with size 16. A second layout with all UVW
scaled by 0.04 concentrated the occupied cells near the centre. With
size 16 and grid return there, the original medians were 273.823 and
272.009 ms, with overlapping repeats. Both layouts were also measured
without returning the grid to separate the extra ABI copy from the
required internal dense representation.

The round-one implementation did have identifiable costs. At 9832 the
half grid contains 48,334,112 doubles. It visited all cells twice during
Briggs finalization even though at most 1,280,000 could be occupied here.
The active rank filter also cloned the entire grid before processing it.
M6 now records touched cells in one bit per cell, walks them in grid
order for the sum of squares and processes independent blocks for the
transform. Rank filtering records changed indices and values while
reading the same grid, applying the changes only after all windows finish.
The dense result still has to be allocated and the ABI still copies it
when requested.

### Original kernel, ordinary layout

| Threads | Side | Rank size | Return grid | M6 ms | 0.7.0 ms | M6 repeats | 0.7.0 repeats |
|---:|---:|---:|---|---:|---:|---|---|
| 1 | 9832 | off | False | 262.455 | 278.659 | 226.599, 262.455, 270.728 | 278.659, 274.386, 286.365 |
| 1 | 9832 | off | True | 283.232 | 353.477 | 283.232, 297.969, 271.898 | 319.667, 366.712, 353.477 |
| 1 | 9832 | 16 | False | 558.121 | 899.395 | 569.646, 558.121, 548.666 | 868.109, 899.395, 902.658 |
| 1 | 9832 | 16 | True | 599.835 | 909.087 | 599.835, 563.104, 606.800 | 870.973, 943.447, 909.087 |

### Original kernel, compact layout

| Threads | Side | Rank size | Return grid | M6 ms | 0.7.0 ms | M6 repeats | 0.7.0 repeats |
|---:|---:|---:|---|---:|---:|---|---|
| 1 | 9832 | off | False | 122.882 | 130.906 | 125.580, 121.276, 122.882 | 122.492, 130.906, 131.294 |
| 1 | 9832 | off | True | 162.481 | 194.271 | 163.644, 162.481, 150.928 | 194.271, 209.456, 185.007 |
| 1 | 9832 | 16 | False | 236.685 | 243.603 | 235.429, 236.685, 239.659 | 225.490, 243.603, 244.406 |
| 1 | 9832 | 16 | True | 273.823 | 272.009 | 263.972, 286.614, 273.823 | 272.009, 252.267, 280.095 |

### Round 2 diagnostic rerun, ordinary layout

| Threads | Side | Rank size | Return grid | M6 ms | 0.7.0 ms | M6 repeats | 0.7.0 repeats |
|---:|---:|---:|---|---:|---:|---|---|
| 1 | 9832 | off | False | 258.592 | 288.142 | 276.706, 258.592, 179.663 | 288.142, 293.303, 260.733 |
| 1 | 9832 | off | True | 308.465 | 339.238 | 316.329, 292.886, 308.465 | 339.238, 324.787, 351.915 |
| 1 | 9832 | 16 | False | 534.762 | 1175.804 | 519.811, 569.144, 534.762 | 946.388, 1395.405, 1175.804 |
| 1 | 9832 | 16 | True | 527.151 | 996.114 | 512.676, 542.950, 527.151 | 1079.922, 920.591, 996.114 |

### Round 2 diagnostic rerun, compact layout

| Threads | Side | Rank size | Return grid | M6 ms | 0.7.0 ms | M6 repeats | 0.7.0 repeats |
|---:|---:|---:|---|---:|---:|---|---|
| 1 | 9832 | off | False | 66.470 | 125.441 | 66.470, 66.097, 69.715 | 150.950, 124.704, 125.441 |
| 1 | 9832 | off | True | 117.104 | 178.117 | 118.036, 117.104, 112.177 | 177.600, 178.117, 198.956 |
| 1 | 9832 | 16 | False | 69.588 | 239.912 | 69.305, 82.328, 69.588 | 271.585, 230.271, 239.912 |
| 1 | 9832 | 16 | True | 127.221 | 292.082 | 119.791, 127.221, 135.620 | 285.497, 292.743, 292.082 |

### Stage checks

The separate Rust diagnostic in [contract.rs](tests/contract.rs) uses
a deterministic generator starting at 263, the same dimensions and
distributions, and different samples from NumPy. It measures the kernel
without Python, ABI copies, weight summaries or grid destruction. Entries
are per-stage medians of runs 1–3 after run 0, in ms. These separate
wall-time measurements include contention. In particular allocation,
accumulation and lookup varied substantially even with rank off.

| Kernel | Threads | Rank | Allocate | Accumulate | Finish | Filter | Lookup |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 1 | off | 32.782 | 59.610 | 55.279 | 0.000 | 56.359 |
| Original | 1 | 16 | 32.014 | 58.314 | 53.729 | 447.487 | 60.459 |
| Round 2 | 1 | off | 46.735 | 93.311 | 35.003 | 0.000 | 74.170 |
| Round 2 | 1 | 16 | 40.546 | 88.598 | 37.300 | 256.066 | 85.859 |
| Round 2 | 4 | off | 38.411 | 21.159 | 23.071 | 0.000 | 22.142 |
| Round 2 | 4 | 16 | 34.259 | 17.177 | 19.785 | 70.668 | 21.677 |

A rejected trial used a zero-filled vector directly instead of fallible
reservation and explicit initialization. In the one-thread unfiltered
probe allocation then took 0.736–0.797 ms and accumulation took
142.304–172.429 ms over runs 1–3. The first writes were expensive and
the direct constructor lost the existing allocation error path. Round 2
keeps the fallible constructor.

### Round-one calls repeated on the round-two DLL

Four threads, 4,096 rows × 128 channels, seed 263, two warm-ups and 12
interleaved repeats. Both calls passed the byte checks before timing.

```text
Briggs default outputs matched, milliseconds
M6 median 12.765 repeats [12.225, 12.806, 13.256, 12.725, 12.908, 12.555, 12.632, 12.824, 12.694, 12.812, 12.671, 13.749]
0.7.0 median 25.495 repeats [27.285, 23.553, 25.747, 25.412, 26.431, 26.811, 25.578, 24.794, 24.656, 23.897, 25.73, 24.712]
Stokes I outputs matched, milliseconds
M6 median 4.377 repeats [4.368, 5.456, 4.663, 4.237, 4.242, 4.006, 4.017, 4.348, 4.542, 4.387, 4.469, 4.398]
0.7.0 median 6.273 repeats [6.387, 6.599, 6.393, 6.463, 6.054, 6.091, 5.931, 5.917, 6.16, 6.159, 6.966, 6.401]
```

## Reproduction

Use the [round-one setup](RESULTS.md) and build in `mit/m6`. Keep
PYTHONWARNINGS=ignore. The original measurements preceded edits to the
kernel. The commands below measure the current build.

```powershell
foreach ($t in @(1,4)) {
    $env:RAYON_NUM_THREADS = "$t"
    & $py -I -B -W ignore .\timing.py grids 2>$null
}
& $py -I -B -W ignore .\timing.py 2>$null
foreach ($t in @(1,4)) {
    $env:RAYON_NUM_THREADS = "$t"
    cargo test --offline --release --test contract profile_grid_stages -- --ignored --nocapture --test-threads=1
}
$env:RAYON_NUM_THREADS = '1'
& $py -I -B -W ignore .\timing.py diagnose 2>$null
& $py -I -B -W ignore .\timing.py compact 2>$null
$env:RAYON_NUM_THREADS = '4'
```
