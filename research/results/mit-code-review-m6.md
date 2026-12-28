# Code review M6: imaging weights

28 December 2026. Reviewer: Claude, clean-room, review only. Code: `codex/mit-m6-code` at 1451a05fa. Spec: `codex/mit-m6-spec` at 708a16c9e.
Checks started 10:52 and ended 11:02 UTC. The text was written after that.

## Verdict: fix first

Two rules in the spec are wrong and the code follows them. The new code also runs on one thread, where 0.7.0 gains from several, so it may fail the "no slower" gate on nash.

## P1

**1. T08: an outer taper wider than the outer limit.** With `-maxuv-l b -taper-tukey d` and d larger than b, 0.7.0 applies the taper only beyond r = d - b and leaves the weight at 1 up to and including that radius. The spec and `src/weights.rs:322` apply it everywhere.

| b = 256, d = 500 | 0.7.0 | New |
|---|---|---|
| r = 0 | 1 | 0.519 |
| r = 128 | 1 | 0.153 |
| r = 224 | 1 | 0.010 |

- Users can reach it: 87 of 2,651 successful random runs of the 0.7.0 command differed, and every one I looked at had d larger than b.
- Amended rule: *for r at most b, apply F((b-r)/d) only where r > |b-d|, otherwise 1. Beyond b the weight stays 0.* For d no larger than b this is the present rule.
- With this rule 0 of 2,774 successful random runs differed, with d up to 1200. A separate check at the exact radius, for (b, d) = (256, 288), (256, 384) and (400, 464), shows that it must be `>` and not `>=`.
- The 0.7.0 result has a jump at that radius, so it looks unintended. The pattern would follow from comparing squared radii, but that is my guess. Reproduce it here, and decide separately whether to change it.

**2. A08: flagged or nonfinite YY.** When YY is flagged or its data are not finite, 0.7.0 always gives +0. The new code takes the smaller of XX and 0, so a negative or NaN weight on XX survives: -1 gives -4, and NaN gives NaN. A NaN can spoil a whole uniform or Briggs grid.

- The reverse case is already right: with XX flagged and a YY weight of -1, both give -4.
- With the YY case set to +0, about 58,900 random cases gave 0 differences.
- Amended rule: *if YY is flagged or its data are nonfinite, the result is +0. Otherwise compare the two hands as now.* The place is `src/weights.rs:406-408`.
- I don't know why 0.7.0 treats the hands differently.

**3. Speed: the new code uses one thread.** This is a small cloud machine and only an indication. nash decides. Briggs weights for 20,000 rows by 64 channels, new time divided by 0.7.0 time:

| Grid | Rank filter | 1 thread | 4 threads |
|---|---|---|---|
| 616 | none | 0.46 | 1.23 |
| 616 | 3, 16 | 0.44 | 1.42 |
| 616 | 3, 64 | 0.51 | 1.95 |
| 4916 | none | 0.98 | 1.76 |
| 4916 | 3, 16 | 0.78 | 1.75 |
| 4916 | 3, 64 | 0.56 | 1.68 |
| 9832 | none | 1.57 | 2.07 |
| 9832 | 3, 16 | 1.19 | 1.98 |
| 9832 | 3, 64 | 0.63 | 1.39 |

- 0.7.0 gets faster with threads and the new code does not. That explains most of the gap.
- At 9832 without a strong rank filter the new code is also slower on one thread. I don't know the cause.
- Repeats vary: a second run at 4 threads gave 1.06, 1.11, 1.38, 1.68, 1.64, 1.61, 2.14, 1.91 and 1.72, in the order of the table. Other checks ran beside its first part.
- The writer timed only the 616 grid. Codex should use threads while keeping every bit the same, find the cause at 9832, and time all three sizes. The conversion to Stokes I is faster than 0.7.0 (0.80).

## P2

- **A grid with zero width or height** (a tiny image with a large super-weight). 0.7.0 returns zeros or an empty grid, or an internal error. The new code gives a clean error. The spec puts this outside the gate, and I think the new behaviour is fine. Write it down.
- `finish()` returns a result that can never fail. Minor.

## Open question T09 and W03: the code matches 0.7.0

An outer Tukey taper without an outer limit keeps only the origin cell. In my first round, 266 runs succeeded and 503 were refused, with the same weights and the same refusals. In later rounds, with widths up to 1200, it was 584 and 1,007. No further change is needed.

## Rules marked "not testable standalone" (28)

- **Now closed:** A05 on Linux. All 4,097 values match; plain f64 arithmetic differs in 1.
- **Testable before joining,** by comparing with the 0.7.0 command as I did: T01, T02, T09, T13, E01, M03, W04.
- **Only when joined:** G01 to G08 (archived runs), M06 to M09, E02, E03 and E05 (existing callers), W02 (writing back to a real Measurement Set), and P12, R07 and the other command rules.

At joining, also run: both probes through the real command, a byte comparison of dirty and PSF images for T0 to T6p, the line imaging tests, the golden file, the ABI tests, and timing on nash. Add d larger than b to the taper gate.

## Tests run on Linux

- Rust: the 10 kernel tests pass. **Not run:** the 3 ABI tests and the golden file check, because they need files outside my limits.
- `test_weights.py`: 5 of 5.
- Array probe: 163 lines and 1,262 buffers equal, and 240 random cases pass.
- Sky probe: 50 lines and 726 header triples equal. The WSClean 3.7 receipt checks and the 5 controls pass.
- About 95,000 random array cases: no differences in weights, grids and sums, except the zero-size grids and A08.

## Code quality

Clear, with small functions and tidy error handling. The public names `UvTapers`, `GridOptions`, `grid_rows`, `lookup_rows` and `imaging_weights_tapered` come from the coordinator's declarations, according to `RESULTS.md`. I could not find those declarations (`research/results/mit-decl-m6/`) on the branches I looked at, so I can't confirm it. Please add them. I saw nothing else that a writer working from the spec could not have come up with.

## Audit hits: 15, all cleared

| Log line | What it is |
|---|---|
| 2173 | A read of `tests/test_core_weights.py`, an MIT test, and of a probe output. |
| 7748, 20056, 25004 to 25006, 25067, 25675 to 25677, 27809, 27811, 34041, 34042 | Checking, formatting, testing or reading the run's own new `core_weights.py` and `src/weights.rs`. |

None is tainted. I searched the log for web access, clones, installs and the forbidden paths, and found none outside the prompt text. The log shows only what the run printed.

## Files opened

- `MIT-PLAN.md`, `mit-design-reviews/review-3-m12-m3-m6.md`, and folder and branch name listings.
- `mit/m6/`: `src/weights.rs`, `src/lib.rs`, `core_weights.py`, `__init__.py`, `stub/core.py`, `stub/src/lib.rs`, `stub/src/tests.rs` (first 40 lines), `stub/Cargo.toml`, `Cargo.toml`, `RESULTS.md`, `replay.py`, `test_weights.py`, `timing.py`, `tests/contract.rs`, `HOURS.md`, `audit/hits.md`, the audit json (keys only) and the log (the hits with nearby lines, the end, and searches).
- `research/mit-spec-m6.md` with amendments (part of the middle through searches only); `research/results/mit-spec-m6/` `sky_probe.py` (nearly all), `array_probe.py` and three saved Windows outputs.
- The 0.7.0 wheel, called only, and its command's help text.

Not opened: `core/src/ffi_weights.rs`, `examples/w1_writeback.py`, `tests/data/core-backends-golden.npz`. I wrote my own stand-ins for the first two.

**Seen without asking for it.** One internal error of the 0.7.0 wheel printed `core/src/weights.rs:372:14: chunk_size must not be zero`: a path, a line number and a message, no source. I leave it out of the findings above. Project notes appeared in my context (`codex-queue.md`, `repo-workflow.md`, the memory index); I did not use them. The two clones that came with my environment were deleted unread.
