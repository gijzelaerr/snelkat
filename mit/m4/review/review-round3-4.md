# Code review M4, rounds 3 and 4: planner, kernel search, fast version, inner-loop test

2 January 2027, 08:55 to 09:27 UTC. Reviewer: Claude, clean-room, review only. Code: `codex/mit-m4-fast` at 9379bed3b (round 3) and 64f13bcf4 (round 4). Nothing was run on nash or glacier and nothing was merged. Timings are from a shared 4-core cloud container (Xeon 2.1 GHz, Linux). They explain costs and are not speed claims.

## Verdict: fix first

- **The results are right.** The fast version gives the same bytes at every worker count and stays inside the requested accuracy, except for rounding at requests of 6e-12 or tighter, where the slow version misses too.
- **Blocker 1: ordinary large requests are refused.** The fixed 8 GiB limit rejects a 5,400-pixel image and a call with 4.2 million visibilities. 0.7.0 does both.
- **Blocker 2: the standing tests miss most planted faults in the fast version.**
- **It is far too slow, and the cause is the implementation.** It is not a limit of the method. A plain AVX2 loop of mine, with real tile copies and the kernel evaluation inside the clock, runs at 1.3 G cells/s where round 4's loop runs at 0.16 G on the same core and samples.

The scalar control is unchanged, so the verdict on round 2 (ready to join) still stands for that part. Keep the fast version off the integration branch until the blockers are fixed.

## Is "much faster" still realistic?

**Yes, for the work per visibility. Not shown for whole calls.** About 2 to 4 times 0.7.0 per visibility is a reasonable aim, provided the next round removes the costs below. Large images with few visibilities will gain only as much as the FFT and image steps gain.

### Measured: round 4's test and my loop

Same machine, same core, same 516,096 sorted samples as round 4's test 1. One plane, 2560 by 2560 grid. "G" is G cell updates per second.

| Case | 0.7.0 (round 4's outside estimate) | Round 4's loop | My loop |
|---|---:|---:|---:|
| f32 gather | 305 ns, 0.16 G | 222 ns, 0.16 G | **27 ns, 1.3 G** |
| f32 spread | 270 ns, 0.18 G | 221 ns, 0.16 G | **27 ns, 1.3 G** |
| f64 gather | 219 ns, 0.29 G | 320 ns, 0.20 G | **53 ns, 1.2 G** |
| f64 spread | 216 ns, 0.30 G | 331 ns, 0.19 G | **56 ns, 1.1 G** |

- Round 4's ratios repeat here: 1.0 and 0.9 in f32, 0.7 in f64. Its test is sound as a measurement of that loop.
- **That loop is not a fair test of the limit.** It has no AVX2 or FMA code, and it calls `exp` and `sqrt` for every kernel value.
- The 0.7.0 column includes its sorting, input checks and copies. My loop excludes sorting. The true gap is therefore smaller than the table suggests.
- My loop agrees with its own `exp` version to 1e-7 (f32) and 7e-11 (f64), relative rms. Its gather and spread are adjoint to 1e-9 (f32) and 1e-16 (f64).

### Measured: where the gap comes from

| Step, f32 gather, per visibility | Time |
|---|---:|
| Round 4's loop | 222 ns |
| My AVX2+FMA loop, still with `exp` per kernel value | 138 ns |
| The same loop with a polynomial kernel | 27 ns |
| The same loop with the kernel values read from memory | 25 ns |

So about 110 ns is kernel evaluation and about 85 ns is the plain loop. Tile copies, short rows and the arithmetic together take at most 25 ns. Review 4's 4.6 to 5.0 G was for data already in the fastest cache. With tile copies and a width of 6, about 1.3 to 1.4 G is what I reach on this machine.

**Density matters.** With fewer samples per tile, the tile copies take over:

| Samples per tile | f32 gather / spread | f64 gather / spread |
|---:|---:|---:|
| 111 | 1.3 / 1.3 G | 1.2 / 1.1 G |
| 19 | 0.85 / 0.72 G | 0.42 / 0.51 G |
| 7 | 0.42 / 0.32 G | 0.23 / 0.26 G |

### Inferred: what a full call could reach

0.7.0 takes 920 to 990 ns per visibility for the same samples with w planes at 1e-4 (width 6, measured on one core from outside, fixed costs removed). Six planes of my loop cost about 150 ns when tiles are full and 250 ns at 19 samples per tile. Add an assumed 50 to 100 ns for sorting and input handling. That gives about 3 to 4 times 0.7.0 per visibility. With very sparse tiles (7 samples) it falls to about 1.5 times. I have not built such a full call, so this is an estimate. nash has AVX2 and FMA too, but only a run there counts.

## Why round 3 is so slow (measured)

I timed the parts of the fast version in a scratch copy. On the benchmark's sizes it ran at 0.28 (1e-4) and 0.42 (1e-6) times 0.7.0 on one core, close to glacier's numbers. Round 4's own split agrees with mine.

| Share of an imaging call, one core | 64 px, 8,192 vis | 64 px, 320,000 vis | 1,024 px, 320,000 vis | 4,096 px, 400 vis (4 workers) |
|---|---:|---:|---:|---:|
| Correction field | 31 % | 1 % | 35 % | 47 % |
| Kernel values and sorting | 21 % | 38 % | 5 % | 0 % |
| Spreading, including binning | 23 % | 40 % | 10 % | 0 % |
| Choosing the plan | 7 % | 10 % | 2 % | 0 % |
| Phase per pixel per plane | 5 % | 0 % | 15 % | 29 % |
| Transposes | 3 % | 0 % | 14 % | 12 % |
| FFT | 3 % | 0 % | 12 % | 7 % |

There is no single cause:

1. **Correction field** (`field()` in `control.rs`). For every pixel, in every call, it evaluates the w response with a 96-node and a 192-node rule, on one thread. That is about 1.5 µs per pixel, or 25 s for a 4,096-pixel image.
2. **Kernel values.** Each one calls `exp` and `sqrt`. Each visibility also makes three small heap allocations.
3. **Sorting.** All visibility and plane pairs are sorted on one thread, and the tile bins are rebuilt for every plane on one thread.
4. **Arithmetic.** It is always double precision, even for a single-precision request. It uses AVX2 without FMA on one short row at a time, and gathering adds the products one by one.
5. **Image steps on one thread.** Both FFT directions, the transposes, the tile copies and a sine and cosine per pixel per plane.

**Large images are much worse than the benchmark shows.** One imaging call at 4,096 pixels with 400 visibilities took 49 s, against 0.7 s for 0.7.0, with 4 workers. Peak memory grew by 2.6 GB against 0.5 GB. The benchmark uses 64 pixels and never sees this. Removing the correction field alone would not be enough in any column.

## Blockers

### P1a. The memory limit refuses ordinary requests

`execution.rs` fixes the limit at 8 GiB, and the estimate in `planner.rs` counts 64 bytes per grid cell and at least 2,048 bytes per visibility.

| Request at 1e-4 | Round 3 | 0.7.0 |
|---|---|---|
| 5,000 pixels | works, +3.8 GB | works, +0.7 GB |
| 5,400 pixels | "grid exceeds memory budget" | works, +0.8 GB |
| 9,832 pixels | "grid exceeds memory budget" | works, +2.6 GB |
| 128 pixels, 1.0 million visibilities | works, +0.54 GB | works, +0.02 GB |
| 128 pixels, 4.2 million visibilities | "grid exceeds memory budget" | works, +0.08 GB |

At 1 million visibilities the estimate is about four times the memory used. Fix: lower the real use first (one contiguous plane in the request's precision, compact samples, no separate heap blocks). Then make the estimate match, let the caller set the limit from Python too, and split a large call into parts instead of refusing it. Add a 9,832-pixel plan test and one with 10 million visibilities. Both can test the plan only.

### P1b. Standing tests do not cover the fast version's results

`every_product_and_worker_count` compares the fast modes with the serial order, which uses the same code. I planted 23 faults. Two cannot change a result. Of the other 21, the Rust and Python tests caught 8 and missed 13:

- Spread and gather: tile not cleared between planes, no wrap at the grid edge, grid seam ignored, `flip_v` ignored, the image-shift phase dropped, predict columns not cleared, sample order within a plane dropped, planned control sent to the tile code.
- Planner and switch: kernel row with a too low accuracy floor, rounded padding above `sigma_max`, tile memory not counted, the w index limit, zero workers accepted.

I checked that four of them (not cleared, no wrap, `flip_v`, image shift) give plainly wrong results. The 890-product ledger probably catches most of these, but it is a separate long run and I did not test that. Fix: add one small test that compares the fast modes with the scalar control and with direct sums. Use grids that are not a multiple of 32, both flips, an off-centre image, several planes and samples at the edge.

## What is right

- **Both fixes from my last review are in:** the test for input overlapping an earlier-checked output, and the single-precision limit at 8e-9 with tests on both sides. With the planner, the limit moved from 8e-7 to 8e-9, and the single-precision results below support it.
- **Same bytes.** In about 1,800 random calls with round 2's scalar version, the scalar control did not change. In over 3,000 accepted random calls, the fast modes gave identical bytes at 1, 2, 3, 4, 7 and 16 workers.
- **Accuracy.** Against 80-bit direct sums, the worst single-precision error was 0.12 of the requested accuracy. In double precision, about 20 of 3,361 accepted calls went over, all with a request of 6e-12 or tighter, by up to about 40 times. The slow version with the same plan has the same errors. Where 0.7.0 accepted the call it missed too, with errors between 3.4 times smaller and 2.6 times larger. In all but 3 calls the error is below my estimate of the rounding of the phases themselves. I read this as rounding shared by both versions, not a planner fault. I did not trace those 3 calls further.
- **The kernel search is reproducible work** with held-out fields, a stated rule and margins of about 3 on the accuracy floors. All widths from 6 to 16 came up in my calls and held. Odd widths were left out. 0.7.0 chose widths 5 and 7 in several of these cases, so adding 5, 7 and 9 is the cheapest way to cut work: 125 cells against 216, and 343 against 512.
- **Checks on Linux:** formatting, Clippy, 22 Rust tests (round 4) and 36 Python tests with 65 subtests (round 3) pass.

## What the next round should try, in this order

1. **Inner loop.** AVX2 and FMA compiled for each width, a polynomial per kernel value (degree about width+3 in f32, width+6 in f64), values in the request's precision, and a local buffer of 32 plus width cells so no row is split. Gate: repeat round 4's test 1 on nash at 2 times 0.7.0. My loop is in `checks/m4_inner_ceiling.rs`, MIT, written from scratch for this review. Codex may use it.
2. **Correction field.** The w response is a smooth function of one variable. Fit it once per plan with a short Chebyshev series, check the fit against the 192-node rule, and evaluate it per pixel on all threads. Keep it between calls with the same plan.
3. **Sorting.** One counting sort by tile and first plane, in parallel, with compact samples and no heap block per visibility.
4. **Image steps.** Run FFT rows, transposes and phases on all threads. Update the phase from plane to plane with a multiplication, restarted often enough to hold the accuracy, and skip empty parts of the padded plane.
5. **Odd widths** in the kernel search.
6. **Benchmark.** Add 1,024 and 4,096 pixels, about 1 million visibilities per call, and a wide w range. Report nanoseconds per visibility next to cells per second, because cells per second penalises a narrower kernel.

Stop rule I suggest: if step 1 does not reach 2 times on nash, "much faster" is off. If it does, go on and judge the whole call after steps 2 to 4.

Smaller: `Grid::new` and the plane buffers stop the whole process if memory runs out, where the control returns an error. Use the same fallible allocation.

## Log audit: cleared

| Run | Log line | What it is |
|---|---:|---|
| Round 3 | 1736 | a text search in the writer's own `src/lib.rs` and `src/ffi_wgridder.rs` |
| Round 3 | 4152 | reading 57 lines of the writer's own `src/ffi_wgridder.rs` |
| Round 4 | 3715 | reading the writer's own `src/ffi_wgridder.rs` |

The pattern matches the end of `ffi_wgridder.rs`, a new MIT file in `mit/m4/src`. They are file reads, not cargo build commands as the hand-back says. No hit is tainted. The logs show no web access, no clone and no folder outside the clean one apart from the allowed 0.7.0 interpreter. In round 3 the writer also read parts of our table, imaging and test files in the clean folder to build the benchmark input, and the first 15 lines of `research/STATE.md`. I saw no gridder code or gridder design in what was printed.

My request to remove the opening text of `python/snel/core_wgridder.py` and the table test from the clean folder is not confirmed in the hand-back. The log shows no read of either file. Please confirm it before the next run.

## Not checked

- Anything on nash or with a real measurement set.
- The full kernel search and the 890-product ledger. I read the scripts and did not repeat the runs.
- My loop on AVX-512 or with several threads.

## Files opened

From the two commits: `audit/mitm4q-handback.md`, `mitm4q.prompt`, `mitm4q.log.gz`, `mitm4q-audit.json`, `mitm4r-handback.md`, `mitm4r.prompt`, `mitm4r.log.gz`, `mitm4r-audit.json`, `hits.md`, `src/` (`lib.rs`, `control.rs`, `execution.rs`, `control/{tiled,plane,planner}.rs`, `bin/inner.rs`), `Cargo.toml`, `README.md`, `RULES.md`, `HOURS.md`, `KERNEL-SEARCH.md`, `bench/{README.md,run.py,inner.py,split.py,glacier.txt}`, `search/{planner.py,sweep.py,round3.txt}`, `tests/round3.rs`, `test_contract.py`, `_core.py`, `core_wgridder.py`, `round3.py`, `order.py`, `safe.py`, `receipts/{fast-audit,threads,first-H}.txt`, `research/mit-spec-m4.md`. Also the speed section of `mit-design-reviews/review-4-m13-m4-m2.md`. The 0.7.0 wheel was only called, never read. Project memory notes on the old gridder were not opened.

Checks saved: `checks/m4_round3_check.py`, `checks/m4_inner_ceiling.rs`.
