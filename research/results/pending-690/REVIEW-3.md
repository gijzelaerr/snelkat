# Third review of #690 step 2b (`codex/690-step2b` at 2e54ba9b1)

**No change is required before merging.** Two small suggestions are below. It must be rebased after PR 769 (conflicts in `applycal.py`, `core_tasks.py`, `research/README.md`).

## The FLAG values the parent keeps during concurrent solves: right, and the code guarantees it

The values can't go stale, for three reasons. Each is enforced, not assumed.

1. **The fields are disjoint.** `concurrent_plan` returns no plan if any field of the child's terms is also a field of a polarisation term. It compares resolved field numbers. I ran it with mixed roles: secondary (1, 2) with polarisation 2, and both on field 1, give no plan, so the terms run one after the other and nothing is kept. `test_the_plan_refuses_what_is_not_independent[overlap]` covers this.
2. **The kept fields are the plan's fields.** `_spawn_block` writes the held flags to the MS, then reads exactly `plan["fields"]`, before the child starts. The values are served only for reads whose rows all belong to those fields, only in the parent, and only inside `known_rows`. The child's whole run falls inside that.
3. **The parent writes no FLAG after that.** `extend` steps after the start make the plan refuse, and solver flags switch it off.

**One sentence in the code is not literally true.** The `pin_flags` docstring says the secondary block doesn't write these fields. It does: `applycal` writes FLAG per chunk of rows, other fields included, with the values it has just read. On a test MS, an apply to field 0 rewrote all 60 rows of field 1 and changed none of their cells. So the values hold, for the reason "rewritten unchanged" and not "never written".

## Small, can follow later

- Correct that docstring, and add a test that a field's apply leaves the FLAG cells of other fields as they were. The parent's snapshot now depends on it, and no test says so directly.
- The snapshot lives in a context variable, which new threads don't inherit. No solve reads the MS in a thread of its own today. If one does later, its read is refused, not wrong.

## `snel flagversions MS abandon`

It does what the second review asked for. Checked on Linux:

- After a kill, both blocked cases (corrected setting; lost run directory) are refused with a message that names the command and the stage to run.
- Abandon during a live apply from another process: refused, "table is locked by another process", and the apply finishes normally.
- It reads every backup to the end before the first write, and a killed abandon can only be repeated, not bypassed (by reading, and by its tests).

## Tests

`test_cal_concurrent.py`, `test_ms_pending.py`, `test_selfcal_io.py` and the field cache tests: 127 passed, 7 skipped. The skipped ones include those that need the Rust test binary (kills inside the model write and the finish), which I did not build. Not run again: the output-hash gate, the full suite, live Dask, the cost check on nash.
