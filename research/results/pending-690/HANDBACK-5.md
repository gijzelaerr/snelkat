**#690 step 2b, round 5 hand-back**
- **Branch** `codex/690-step2b`, HEAD `2e54ba9b1`. Changes uncommitted because Git denied `index.lock` creation and escalation failed. No push.
- **Root cause** — `applycal` rewrites mixed-field chunks, preserving unselected FLAG values. The docstring incorrectly claimed those rows were never written.
- **Changes** — Corrected `pin_flags` and added a regression test verifying actual writes against read bytes and stored values. No runtime changes.
- **Tests** — 22 passed serially, 22 passed with `-n 4`. Ruff lint, format and `git diff --check` passed.
- **Unchecked** — Live GitHub issue access was blocked. No full suite or CI run.