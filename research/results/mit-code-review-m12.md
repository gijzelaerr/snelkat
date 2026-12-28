# Code review M12: reference antenna and solve limits

28 December 2026. Reviewer: Claude, clean-room, review only. Code: `codex/mit-m12-code` at e0edb1aa9. Spec: `codex/mit-m12-spec2` at aa3b5f197.
Checks started 10:46 and ended 10:50 UTC. The text was written after 11:02 UTC.

## Verdict: fix first (small)

One rule in the spec is wrong, and the code follows it. It needs a spec amendment, one changed condition and a test. With that change I found no difference from 0.7.0 anywhere a solve can reach.

## P1

**W7: the weight test differs from 0.7.0.** The spec and `src/cal/reference.rs:14-15` require each parallel weight to be above zero. 0.7.0 accepts a cell when both weights are nonzero and their **sum** is above zero. So (-1, 5) is accepted and (-1, 1) is refused.

- The spec's probe only used 0, -1 and NaN, which can't tell the two rules apart.
- Users can reach it. With the new functions behind the 0.7.0 binding, `cal_gain.solve` and `cal_bandpass.solve` gave different results in 608 of 6,416 and 690 of 6,956 solves with some negative weights.
- With the sum rule: 0 differences in 200,000 weight pairs, about 107,000 random baseline graphs and 6,526 solves with negative weights.
- I don't know why 0.7.0 behaves this way. Whether negative weights should be accepted at all is a separate question. A rewrite should not change it silently.

Amended rule: *both parallel weights are nonzero and their sum is greater than zero.* Add tests for (-1, 5), (5, -1), (-1, 1), (0, 5) and (NaN, 1).

## P2

**Rows that are not grouped by time bin.** If the same bin comes back after another bin, the new code keeps only the last group, and 0.7.0 adds them up. The solves never do this: the bins were sorted in all of about 57,000 calls I recorded. Only a direct call to the binding can. Write the precondition down and check it in debug builds, or handle it.

## Open question W17: the code matches 0.7.0

About 274,000 random reference windows (whole hands missing, one good cell in the second hand, special gains, bad lists) gave no difference in value. About 4,600 differ only in the sign or payload of a NaN.

Amended rule: *the first hand must always have an unflagged channel. The second hand must have one only if any antenna and channel in the window has an unflagged second hand.*

## Rules marked "not testable standalone" (16)

The mark is fair for the unit alone, but most can be tested before joining. I put the new functions behind the 0.7.0 binding and ran the public G and B solves:

| Input | Solves | Differences |
|---|---|---|
| Ordinary, two seeds | 13,506 | 0 |
| Rows shuffled | 13,000 | 0 |
| Error cases | 2,594 | 0 |
| Negative weights, as coded | 13,372 | 1,298 (W7) |

Compared: flags, gains, signal to noise, solution IDs and the alternate antenna. This covers P2, P3, P8, P9, P10 and W37 to W47 through the solves.

**Still to check when joined:** the repository's own calibration tests, the gain hash gate (all rounds of #104), the CASA product check at 4e-6, and timing on nash.

## Tests run on Linux

- The unit's Rust tests: 11 of 11.
- `replay.py`: limits 48, reference 149 and solve 116 lines match a fresh 0.7.0 run. Of the reference lines, 18 differ from the saved Windows text, in both the wheel and the new code.
- `hypot` cases: 6,168 of 6,168. W17 sweep: 9,728 cases pass.
- 511 baseline calls and 10,198 reference calls are equal byte for byte.

## Code quality

Clear and short. It uses its own design, bit sets with a queue that removes weak antennas. I saw no name or structure that a writer working from the spec could not have come up with. `probe.rs` is for tests only and must stay out of the core. I took no timings, and nothing in the design looks slow.

## Audit hits: 8, all cleared

| Log line | What it is |
|---|---|
| 2263, 2264, 2462 | Reads or searches of `tests/test_cal_gain.py`, an MIT test the spec allows. The pattern caught the file name. |
| 2464 | A check whether `cal_gain.py` and `cal_bandpass.py` exist in the clean folder. It asked for names only and printed nothing. |
| 4130, 21966, 21970, 24166 | The run's own new `src/cal/reference.rs`. |

None is tainted. I searched the log for web access, clones, installs and the forbidden paths, and found none outside the prompt text. The log shows only what the run printed.

## Files opened

- `MIT-PLAN.md`, `mit-design-reviews/review-3-m12-m3-m6.md`, and folder and branch name listings.
- `mit/m12/`: `src/cal/reference.rs`, `src/lib.rs`, `src/probe.rs`, `stub/src/lib.rs`, `Cargo.toml`, `README.md`, `replay.py`, `tests/contract.rs` (all but the end), `HOURS.md`, `audit/hits.md`, `audit/mitm12c-audit.json`, `audit/mitm12c.prompt`, `audit/mitm12c.log.gz` (first 60 lines, the hits with nearby lines, the end, and searches).
- `research/mit-spec-m12.md` with amendments; `research/results/mit-spec-m12/` `limits.py` and `reference.py` (read), `solve.py`, `casa.py` and the saved outputs (run or compared, not read in full).
- The 0.7.0 wheel, called only.

**Seen without asking for it.** The log shows part of `core/src/fused.rs` (type definitions), which the spec names as an allowed MIT file. Project notes appeared in my context (`codex-queue.md`, `repo-workflow.md`, the memory index); I did not use them. The two clones that came with my environment were deleted unread.
