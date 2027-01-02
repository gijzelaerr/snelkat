# Review of #690 step 2b (`codex/690-step2b` at 2353dc908, base f10879a58)

**Request changes.** The marks do what the design asks: no reader gets mixed rows, and the finished columns are the same. But they also take away the recovery that main has, and they can lock a Measurement Set that was never written to.

## Findings

1. **Blocking. An interrupted `snel apply` can no longer be repeated** (ran it). Kill `snel apply` after the third put, then give the same command again.
   - main: exit 0. It restores the flags and weights and applies from DATA. CORRECTED_DATA, FLAG, WEIGHT and DATA are byte-identical to a run that was never interrupted.
   - 2b: exit 1, and again on each try. `core_writeback.restore_flags` is refused too, because FLAG itself is marked. The error asks for a clean copy of the MS, although the flag backup beside the MS is intact.
   - Cause: `Apply::prepare` calls `check_fallback` on every output, and `restore_before` goes through the same guard. A model write may replace its own attempt (`ModelMarks::prepare`); an apply may not.
   - By reading only: the A step in `snel calibrate` writes through the same `applycal`, so it loses its rerun as well.
   - Wanted: the step that owns the attempt may restore FLAG and the weights from the named backup under the mark, and a whole apply that starts from DATA may then replace the attempt. A direct in-place retry must stay refused.

2. **High. An apply that fails before its first write locks the MS** (ran it). A `MemoryError` in the first chunk's computation, no put made: on main everything stays readable. On 2b CORRECTED_DATA and FLAG are refused, and the advice is again a clean copy. A full disk or Ctrl-C at that point does the same by reading. `WriteBack.applying` always calls `end_apply(False)`. When nothing was added, filled or put, withdraw the mark (publish `finish`). A kill at that point still leaves it, as the design accepts.

3. **Medium. An interrupted fused selfcal copy can no longer resume** (by reading and from the changed test). `stage_selfcal` still writes `copied_rows` and `resume_from`, but the marked columns now refuse the reads. `test_an_interrupted_copy_is_finished_from_its_mark` was pointed at the old loop, so nothing tests what a user's rerun does now. Keep the resume for the owner (the prefix is proven, the suffix untouched), or remove the dead path and say so in the docs.

4. **Medium. No test reruns the command after a kill.** All 13 kill tests check that reads are refused, and the in-place one that a retry is refused. The gate in the addendum asks for restore, replay from DATA and a byte comparison with an uninterrupted run. That test would have shown finding 1.

5. **Low. Still unmarked, and not in the record's list:** selfcal's applies after the first round (`copy_to` is None), and `data.write_weights` before the apply. The record should name them.

## Compared with #682 and #690

- One mark per column, no verification reread, no lock rework and no opt-out: as decided there.
- #690 asks for a nash cost check like `research/pending-682-2a-nash.md`. Not done. It matters here: `end_apply` syncs whole output columns. Step 2a failed its time limit on the first try.
- The step 3 in #690 is about hints, not recovery, so finding 1 can't wait for it.

## Checked

- Linux build. 1,309 tests that touch apply, write-back, selfcal I/O, spool and Dask pass, with 37 skipped.
- **The live Dask cluster tests pass on Linux:** 12 passed, one skipped for want of a Slurm cluster. So the Windows failure looks like that machine's loopback block.
- The output-hash gate passes.
- Writer access is tied to the exact attempt. Workers get copies and no access. Memory stays within the submission window in the spool, pool and Dask routes. An output column of another type is still refused before anything is marked, but with a less clear message.
- It conflicts with PR 769 in `applycal.py`, `core_tasks.py` and `research/README.md`. Both change how FLAG is read per chunk, so the second to merge needs a careful hand merge.

Not checked: CI, nash, kills during the finish itself (between the sync and the rename), and POSIX lock loss (#684).

Probe: `690-step2b-review-probe.py` beside this file (cases `rerun` and `early`; set `TREE` to the checkout).
