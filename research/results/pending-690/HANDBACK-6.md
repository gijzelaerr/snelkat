**Branch** `codex/690-step2b`, HEAD `1e8842263`. Fix uncommitted because Git index access was denied and escalation failed. No push.
- **Root cause** — Windows killed the venv launcher while its interpreter still held the run lock. No production lock leak.
- **Evidence** — Five baseline runs passed, but reading the lock immediately after `_kill_apply()` reproduced errno 13 in all four cases.
- **Fix** — The writer terminates itself. The parent verifies its interruption marker and exit status. Snapshot unchanged, including `lock`.
- **Verification** — Immediate-read probe 4/4 passed. `test_ms_pending.py` passed 94 serial and 94 each across five `-n 4` runs. Calibration concurrency passed 22/22.
- Ruff lint, formatting and `git diff --check` passed. Evidence recorded in `research/results/pending-690/README.md`.
- **Unchecked** — Linux, remote CI and full-suite gates. GitHub issue access was blocked.