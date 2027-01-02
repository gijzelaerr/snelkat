**Hand-back — `codex/690-step2b` at `2353dc908`**  
Changes are uncommitted. Git denied creation of `index.lock`. No push, rebase or frozen-file edits.

**Root cause** — Round 1 blocked the owning writer alongside ordinary readers and published marks before computation succeeded.

1. Restored owner-only flag and weight recovery, followed by replay from DATA. Direct in-place retries remain refused. Verified by `test_only_the_original_stage_can_recover_an_apply` and `test_calwt_restores_both_weights_before_replay`.
2. Deferred publication and column creation until the first write. All four `test_first_compute_failure_leaves_no_mark` cases passed.
3. Restored fused selfcal checkpoint recovery. `test_an_interrupted_copy_is_finished_from_its_mark` resumed at row 30 using the current loop.
4. All 19 subprocess kill-and-rerun cases passed, including byte comparisons against uninterrupted controls.
5. Documented unmarked later selfcal applies and pre-apply weight initialization.

**Probe** — Child exit 9, identical command exit 0, named restore succeeded. Early failure made zero puts and left no marks. The probe’s extra `--force apply` syntax remains invalid.

**Checks** — Related pytest 506 passed, 23 skipped. Overlapping final run 179 passed, six skipped. Rust 641 passed, six ignored. Clippy `-D warnings`, Cargo fmt and Ruff passed. All 26 baseline column arrays and 38 storage files matched byte-for-byte.

**Outstanding** — Four live Dask tests failed at cluster startup. Sandbox loopback was denied and elevated access rejected. Twenty serialized tasks passed independently. GitHub issue access was blocked. No full gates, CI or host timings. Round 1 marks lacking journal IDs cannot establish ownership.

**Proposed limits.md** — Repeat the interrupted command with its run directory, journal and backups intact. The owning stage restores flags and weights, then replays apply from DATA or resumes the fused 1GC copy. Direct in-place retries are refused. Later selfcal applies and pre-apply `data.write_weights` remain unmarked.

**Proposed CHANGELOG** — Interrupted applies and fused selfcal copies now block reads of partial columns until the owning command recovers them on rerun (#690).

[Full verification record](research/results/pending-690/README.md)