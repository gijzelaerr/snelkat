# Code review M4, rounds 5 and 6: fixes, fast inner loop, full-call split

2 January 2027, 10:05 to 10:56 UTC. Reviewer: Claude, clean-room, review only. Code: `codex/mit-m4-fast` at 2a827ca93 (round 5) and dc9325caa (round 6, measurement only). Nothing was run on nash or glacier and nothing was merged. Timings are from a shared 4-core cloud container (Xeon 2.1 GHz, Linux). They explain costs and are not speed claims.

## Verdict: fix first, two small points. Too slow to switch on

- **Both blockers from my last review are fixed.**
- **Two small fixes remain** before this can join as an opt-in trial: one single-precision kernel row (P1) and one missing test (P2).
- **It is still slower than 0.7.0 in every whole call I timed**, 1.3 to 3.3 times with many visibilities or 1,024 to 4,096 pixels, and up to 5 times at 9,832 pixels with few visibilities.
- **I agree with round 6's causes.** I had measured the same split on Linux before reading it.
- **My last estimate was too high.** I said 2 to 4 times 0.7.0 per visibility. That came from the inner loop, which turns out to be a small part of a whole call. Matching 0.7.0 is now the realistic aim. Nothing I measured supports "much faster" for whole calls.

## Is "much faster" still realistic?

**Not for whole calls, on present evidence.** The inner loop reached its goal: about 23 ns per visibility per plane here inside a full call, and 1.35 G cells/s in glacier's test 1. But at 1,024 pixels with one worker it is 165 of 1,270 ms. Making it free would save 13 %.

| Case, f32 at 1e-4, imaging / prediction, ns per visibility | Round 5 | 0.7.0 |
|---|---:|---:|
| 1,024 px, 1.0 M visibilities, 1 worker | 1,205 / 1,172 | 915 / 864 |
| 1,024 px, 1.0 M, 4 workers | 939 / 858 | 283 / 275 |
| 1,024 px, 4.1 M, 1 worker | 829 / 831 | 658 / 637 |
| 1,024 px, 4.1 M, 4 workers | 709 / 666 | 205 / 204 |
| 4,096 px, 1.0 M, 1 worker | 7,237 / 7,101 | 3,289 / 3,308 |
| 4,096 px, 1.0 M, 4 workers | 3,074 / 2,553 | 980 / 962 |
| 4,096 px, 4.1 M, 4 workers | 1,213 / 1,108 | 402 / 436 |

Four times as many visibilities per call does not change the picture. In double precision (1,024 px, 1e-6, 4 workers) it is 1,520 / 1,269 against 451 / 488.

## Where the time goes

Measured with timers in a scratch copy, imaging, f32 at 1e-4, 1.0 M visibilities, in ms:

| Part | 1,024 px, 1 worker | 1,024 px, 4 workers | 4,096 px, 1 worker | 4,096 px, 4 workers |
|---|---:|---:|---:|---:|
| Planning scans | 222 | 195 | 193 | 187 |
| Building records | 104 | 104 | 103 | 105 |
| Sorting | 155 | 121 | 132 | 94 |
| Copying tiles in and out | 42 | 49 | 41 | 43 |
| Clearing the grid | 36 | 29 | 454 | 415 |
| **Inner loop** | **165** | **204** | **190** | **172** |
| Row FFTs | 87 | 28 | 239 | 126 |
| Column FFTs with transposes | 211 | 60 | 2,911 | 780 |
| Phase | 103 | 28 | 1,687 | 423 |
| Adding to the image | 82 | 21 | 1,272 | 317 |
| Rest | 63 | 58 | 361 | 320 |
| **Total** | **1,270** | **897** | **7,583** | **2,983** |
| 0.7.0, about | 940 | 290 | 3,400 | 1,010 |

1. **Scaling.** Going from 1 to 4 workers speeds round 5 up 1.3 times at 1,024 pixels, and 0.7.0 3.2 times. Planning, records, much of the sort, tile copies and clearing run on one thread. Together they take longer than a whole 0.7.0 call.
2. **The inner loop does not scale at all**, and round 6 understates this. It hands out 16 tiles at a time and waits for all of them. With 512 tiles at a time, which changes one constant, the loop fell from 204 to 66 ms and the whole imaging call from 906 to 730 ns per visibility.
3. **Too many planes.** Round 5 uses 15 planes where 0.7.0 reports 9 to 10. The spacing is nearly the same at equal padding. The difference is that round 5 covers w from negative to positive. 0.7.0's plane count matches the range of the absolute value of w, as round 6 also found.
4. **Large images.** Columns are copied into strips and back on every plane. Phase and image are two separate passes over 16 million pixels in double precision. The grid is cleared on one thread.

**Measured together:** I turned negative w into positive outside the gridder (reverse u, v and w, conjugate the data) and used the 512-tile setting. At 4,096 pixels with 4 workers the calls went from 3,036 / 2,560 to 2,474 / 2,020 ns per visibility, with 11 planes. The image changed by 2.6e-6, relative rms, at a request of 1e-4. At 1,024 pixels folding gave nothing (769 against 730). The planner then picked a larger grid (2,560 instead of 2,048), which ate the gain.

## Order for round 7

Start with what cannot change the results, so the bytes can be compared directly.

1. **Hand out tiles in large batches** and copy them in and out on all threads. Keep the ordered commit. Count the extra buffers in the memory estimate. Gain measured above.
2. **Plan with one pass over the data, and build records on all threads.** Collect the plane masks for all spacings in that pass. Sort small keys, then place the 136-byte records once.
3. **Plane work.** Keep the transposed layout through the phase step so columns are not copied back. Do phase and image in one pass. Clear the grid on all threads, or only the rows that were used. For a centred image the phase needs one quarter of the pixels.
4. **Fold negative w**, as round 6 proposes. This changes the sums, so it needs a dated change to the specification (O71, O75) and a new ledger before code.
5. **Correct the planner's score.** It now undervalues padding and planes. At 4.1 M visibilities it chose a 2,560 grid with 17 planes where 0.7.0 chose 1,694 with 9. Fit the weights to the measured parts, then freeze them, so the plan stays independent of timing.

If only one size matters for 0.8.0 or 0.9.0, take 1 and 2 first for 1,024 pixels, and 3 and 4 first for 4,096.

**What to expect (inferred, not built):** at 4 workers, steps 1 to 5 could bring 1,024 pixels from 940 to about 350 to 450 ns (0.7.0: 283), and 4,096 from 3,070 to about 1,300 to 1,700 (0.7.0: 980). So round 7 may still not reach 0.7.0.

**Stop rule I suggest:** run steps 1 to 3, then time on nash at one and all workers. If whole calls are still slower than 0.7.0, decide then whether a correct MIT gridder that is somewhat slower is acceptable. That changes the goal, so it is for Gijs to decide. Before that run, take pixels and visibilities per call from a real imaging run, because the answer depends on them.

## Fixes

### P1. One single-precision kernel row is rated too accurate

Width 9 with padding 1.5 is allowed down to 1.2e-5. In single precision two of roughly 900 random calls went over the request at their worst pixel:

| Request | Pixels | Visibilities | Worst pixel | Slow version, same plan | 0.7.0 |
|---:|---|---:|---:|---:|---:|
| 1.3e-5 | 82 x 96 | 1 | 1.3e-5 (1.02 times) | 2.2e-6 | 4.2e-6 |
| 1.4e-5 | 28 x 70 | 4 | 2.1e-5 (1.51 times) | 1.1e-6 | 4.6e-6 |

Errors are divided by the sum of the absolute visibilities. The rms errors are fine (about 1e-6). The slow version uses the same plan in double precision, so the single-precision grid adds the error. I think the correction near the image corner amplifies it, because this row has the least padding. I did not prove that. Fix: a higher floor for this row in single precision, or double precision for it, with a worst-pixel test. Check the other rows with padding 1.5 in the same way.

The extra miss at 1e-7 that Codex reports has the same origin, working precision. In 416 random round trips at requests between 1e-7 and 1e-4, all rms errors were within the request (worst 0.29 of it, 0.7.0's worst 0.50). I suggest leaving Q02 and O63 to O64 open and refusing or switching to double precision below about 2e-7. That is a decision for the coordinator.

### P2. The correction cache is not tested against a changed plan

Round 5 keeps the last correction field. If the check for an unchanged plan is removed, two calls with the same options but different w ranges would use the wrong field, and no test notices. The code is right today. Add a test with two such calls in a row.

Smaller:

- The cached field stays in memory after the call, 24 bytes per pixel and per calling thread. That is 2.3 GB for 9,832 pixels. Add a way to drop it, and count it when the next call is different.
- Three other planted faults were missed: no phase restart, a plane mask that overflows, and too low a polynomial degree in double precision. A width-12 test at 1e-10 would catch the last one.

## What I checked

- **Blocker 1 is fixed, in real calls and not only on the plan.** 5,400 pixels, 9,832 pixels and 4.2 million visibilities all run. At 9,832 pixels it takes 7.2 GB and 19 s, against 2.6 GB and 4 s for 0.7.0 (100 rows, 4 channels, 4 workers).
- **Blocker 2 is fixed.** I planted 21 new faults, mostly in the new files. The tests caught 16. One of the five missed, the cache ignoring the precision, cannot change a result as far as I can see.
- **Same bytes.** In about 2,560 accepted random calls, the fast version gave the same bytes as the serial order at 1, 2, 3, 4, 7 and 16 workers. The scalar control did not change from round 2 in about 1,980 calls.
- **Double precision.** As before, misses only at requests of about 1.5e-11 or tighter, and the slow version has the same errors.
- **Checks on Linux:** formatting and Clippy clean, 30 Rust tests in debug and release, 37 Python tests with 65 subtests.
- **Round 6** changes no code of the gridder. I read its report and tables and did not rerun it.

## Log audit: cleared

| Run | Log lines | What it is |
|---|---:|---|
| Round 5 | 17476, 17477 | a variable named `r2` in the writer's own direct sum |
| Round 5 | 38856, 43476 | README text naming the writer's own `src/ffi_wgridder.rs` |
| Round 5 | 44166, 44167 | the writer's own score files `r2-*.txt` |
| Round 6 | none | no hits |

No hit is tainted. Both logs show no web access, no clone and no folder outside the clean one. The inner loop follows my own MIT experiment, as the code says. The hand-back still does not confirm that the opening text of `python/snel/core_wgridder.py` and the table test were removed. The log shows no read of either.

## Files opened

From the two commits: `audit/` (`hits.md`, `mitm4s2` and `mitm4t` logs, audits, hand-back and prompt of round 5), `src/` (`control.rs`, `lib.rs`, `execution.rs`, `control/{tiled,plane,planner,packets,counting,response}.rs`), `tests/round5.rs`, `bench/{full5.py,run.py,inner.py,matched5.txt,round6.md,tables6.md}`, `receipts/{precision5,faults5-final}.txt`, `RULES.md`. The 0.7.0 wheel was only called, never read.

Checks saved: `checks/m4_fold_check.py`. The others are unchanged from the last review.
