**Hand-back — #690 step 2b, round 3**

**Branch** `codex/690-step2b`, HEAD `6e6502b7f`. Changes uncommitted. Git denied `index.lock` creation and the approval request failed. No push or rebase.

**Root cause** — Recovery required the original configuration and run record. Losing either left no safe way to clear an interrupted attempt.

**New command** `snel flagversions MS abandon` checks every named backup before writing, restores flags and weights, resets all marked output rows to DATA, then clears the attempt. Interrupted abandon remains marked and repeatable. Refusals name the command.

**Verification on glacier**
- Corrected settings with fewer selected rows and lost run directory — both passed byte comparisons.
- Missing and truncated flag and weight backups — all four refused without changing any fixture file.
- Killed abandon during weighted apply and fused selfcal — both retries passed byte comparisons.
- Stale calibration guidance and kill between sync and mark removal — passed.
- Review probe — all 14 cases rerun. Four previously blocked cases recovered with explicit abandon. Upgrade matched with equivalent control stages.
- Pytest — 348 distinct passes, eight skips across 17 files. Rust — 642 passed, six ignored. Clippy, Cargo fmt, Ruff and formatting passed.
- Default fixtures — all 26 column arrays and 38 storage files matched byte-for-byte.

**Proposed limits.md** — Repeat the original command to recover, or use `snel flagversions MS abandon` with the matching journal and complete backups. Repeat abandon if interrupted. After discarding a 1GC copy, run apply again before selfcal. Later selfcal applies and pre-apply weight initialization remain unmarked.

**Proposed CHANGELOG** — Interrupted applies and fused selfcal copies block partial reads. Repeat the original command to recover, or use `snel flagversions MS abandon` to restore backups and reset marked outputs to DATA (#690).

**Outstanding** — Frozen files untouched. Generated CLI preview at `target/r3-cli.md`. GitHub issue access was blocked. No full gates, CI, live Dask or host timings. [Verification record](research/results/pending-690/README.md).