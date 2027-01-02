# Second review of #690 step 2b (`codex/690-step2b` at 6e6502b7f)

**All five findings of the first review are handled. One change is still needed before merging:** there must be a way out when the original command can't be repeated.

## The five findings

| Finding | Now |
| --- | --- |
| 1. A killed `snel apply` couldn't be repeated | Fixed. Same command: exit 0, bytes equal to an uninterrupted run. Also after Ctrl-C, with `--force`, with another `chunk_rows`, and after seven kills in a row at puts 1 to 6 |
| 2. A failure before the first write locked the MS | Fixed. The mark is published at the first write; its four tests pass on Linux |
| 3. The fused selfcal copy couldn't resume | Fixed, by its own tests (run on Linux) and by reading |
| 4. No test reran the command | 19 cases do, with a byte comparison. All pass on Linux |
| 5. Unmarked applies not recorded | Recorded |

## To change

**Medium to high. No way out if the run directory is lost or the configuration was wrong** (ran it). After a kill:

| Then | main | this branch |
| --- | --- | --- |
| correct a setting of `apply` and run it again (people press Ctrl-C because a setting was wrong) | works, bytes right | refused |
| the same after `restore_flags` | works | refused |
| run directory lost, `restore_flags`, then calibrate and apply | works, bytes right | **refused for good**: calibrate can't read FLAG, apply has no record |

DATA and the flag backup are intact in all three. With the old configuration at hand there is a detour: run the old command to the end, then the new one. Without the run directory there is none.

The strict check has a good reason. A new configuration may select fewer rows, and the rows that only the old one wrote would keep half-made values. So simply accepting a new configuration is wrong. Proposal: one explicit way to abandon the attempt, for example in `restore_flags`. It restores FLAG, and the weights if they were marked, from the backups named in the journal. Then it sets the marked output columns to DATA for all rows, and then removes the mark. After that any configuration may run. The refusal should name this command. If the 1GC copy was marked, it must also say that selfcal starts from a new apply.

## Small

- After an upgrade that makes calibrate stale, `snel calibrate` is refused until `snel apply` has run once more with the old tables. That works, but the message should name the stage to run ("run `snel apply` first").
- No test kills during the finish itself, between the sync and the removal of the mark. Reading says it is safe: the mark stays and the replay runs again.

## Checked on Linux

- Live Dask cluster: 12 passed, 1 skipped (no Slurm). These are the tests that Codex couldn't start.
- 83 passed in `test_ms_pending.py` and `test_selfcal_io.py`; 1,513 passed in the other files that touch apply, write-back, flag and weight versions.
- Output-hash gate: pass.
- The limit Codex names, round 1 marks without a journal ID, doesn't matter: no release wrote them.
- Still open from #690's own list: the cost check on nash, and CI.
- It still conflicts with PR 769 in `applycal.py`, `core_tasks.py` and `research/README.md`. Main alone merges cleanly.

Probe: `690-step2b-review-2-probe.py` (set `TREE`; cases `newconfig`, `newconfig+restore`, `lost+restore` show the finding).
