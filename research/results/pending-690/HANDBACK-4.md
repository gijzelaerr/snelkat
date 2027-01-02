**Hand-back — #690 step 2b, round 4**

- **Branch** `codex/690-step2b`, HEAD `bb234c81e`. Seven files uncommitted. Git denied `index.lock` creation and the approval request failed. No push.
- **Settings failure** — Round 3 already fixed the shared helper’s selfcal-only read. Changing `selfcal.output_column` changed only the selfcal hash. All 64 settings tests passed without exemptions.
- **Windows failure** — Reproduced deterministically under xdist. KCROSS rejected cached FLAG values because the child’s Asec apply had a live mark. K had completed. The child cleared its mark normally. The `MsWriter` warning did not reproduce.
- **Fix** — Preserve validated, prefilled FLAG values for the parent’s disjoint polarisation fields during concurrent solves. Other reads retain their guards. Added deterministic overlap and guard regression tests.
- **CLI** — Regenerated `docs/cli.md` per the explicit round 4 request, treating it as an exception to the freeze. Both CLI checks passed. Ruff requires the existing generator formatting.
- **Windows pytest** — Concurrency passed 21/21 serial and 21/21 with four workers. Related tests passed 172, with one existing POSIX-only skip.
- **Rust** — 642 passed, six ignored. Extension had zero tests. Both crates passed fmt and Clippy with warnings denied. Ruff and `git diff --check` passed.
- **Byte checks** — All 26 fixture arrays and 38 MAIN storage files matched the baseline.
- **Unchecked** — Live GitHub issue and CI access were blocked. No Linux run, full gates or nash jobs.

[Verification record](research/results/pending-690/README.md)