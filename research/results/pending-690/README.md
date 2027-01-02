# Interrupted apply and fused selfcal writes

Step 2b of #682, issue #690. Tested on glacier, Windows, 2027-01-02.

The apply loops flushed chunks while only the sibling write-back journal
and the selfcal row cursor tracked progress. Opening MAIN after a kill
could return new rows beside old ones. A copy of the MS could lose both
records. An in-place second term could then correct the prefix twice.

The writer now publishes the step 2a mark before adding or filling a
column. It keeps a single attempt across the passes of an apply, including
effective calwt outputs. A fused selfcal copy includes solver flags and any
output it initializes or corrects. The writer drains deferred flags and
syncs the managers before clearing its attempt. Workers receive marked
inputs one chunk at a time. Only the writer merges preserved CASA rows.

## Round 1 checks at `2353dc908`

`tests/test_ms_pending.py` kills a subprocess before the first put, between
chunks and after the final flush for each of four paths. It also stops the
CLI chain between terms. All 13 copies without journals refused reads of
the marked columns at both ends of the table. Tests also cover a failed
second weight put, a failed finish, unrelated marks and deferred flags.

For the uninterrupted comparison, build the extension with Rust 1.100.1
in the dev profile, Python 3.13.16, NumPy 2.5.5, four Cargo jobs and four
Rayon threads. The controls in `target/base` came from the unmodified
branch base `f10879a58` (`origin/main`). The fixture runs use the default seeds of
`examples/w1_writeback.py` (20261106), `test_c4b_applycal` (20261109,
field ID plus one) and `test_c5_selfcal` (20261341, 20261342).

| MS | Fixture and settings | SHA-256 of concatenated column bytes |
| --- | --- | --- |
| c.ms | `test_c4b_applycal.make_ms`, initialize WEIGHT_SPECTRUM from WEIGHT, apply `two_field` with calwt, chunks of 13 | `b77c7a6428adb2463d54a9f43e51c3b573180bc68b48fc21e18e0bd5222b5ab2` |
| i.ms | Same MS builder, `test_apply_session_646._complex_store`, apply G (100, 8) from DATA then CORRECTED_DATA, chunks of 13 | `0d916430d6564faf57907ee64b8762110ef5bdf5768d8be19b690773c7bbd03c` |
| b.ms | `test_selfcal_io.two_copies`, apply Sa in place with CORRECTED_1GC copy, chunks of 11 | `4eda506ba848eb7e71f0cc5748f2b6767d1c04c7e7a6cbe880558b2c7d21f00f` |
| cli.ms | `test_w2_commands.make_ms` and `write_config`, chunk_rows 20, calibrate then apply | `0cd50127f446e75c8dc95bc4d8790d1831ef77308825e2f66b4d77fb12e8e82f` |

All 26 column arrays in `target/final` matched `target/base` by direct byte
comparison. Digest order is DATA, FLAG, FLAG_ROW,
CORRECTED_DATA, CORRECTED_1GC (b only), WEIGHT, WEIGHT_SPECTRUM (c only),
SIGMA. All 38 MAIN `table.f*` files also matched byte for byte. The publication
metadata in `table.dat` and `table.lock` changes by design. No output retained
`SNEL_PENDING`. The final `SNEL_REV` was 4 for the two standalone in-place
test calls and 2 in each other case.

The Windows pytest run (`target/pytest-final.log`) had 250 passes, two
skips (POSIX and the absent public fixture) and one failure. Dask's
LocalCluster could not start at the flag stage. A standalone asyncio loop
blocked creating its socket pair and a connection to its own loopback
listener returned Windows error 10013. A separate in-process check sent
20 serialized tasks through `core_dask.run_task` on the C4b fixture, with
read-only CASA results, field 1, calwt and an in-place G term. FLAG, WEIGHT,
WEIGHT_SPECTRUM, CORRECTED_DATA and DATA matched inline execution byte
for byte. The process pool and spool integration tests passed.

The local Cargo run (`target/cargo1.log`) passed 641 tests in `core`,
including both memory suites, with six ignored. The extension crate had
no Rust tests. Both crates passed formatting and Clippy with warnings
denied. Ruff lint and format checks passed on the seven Python files.

## Round 2 after review, 2027-01-02

Round 1 applied the reader guard to the owner as well. The journal did
not identify its MAIN attempt. The stage could neither save and restore
FLAG nor sample a pending weight for preflight. Selfcal still recorded
the copied prefix but could no longer read the untouched suffix. The
writer also marked at scope entry and added a missing output before the
first computation. The review probe reproduced the two apply failures on
glacier. The old selfcal test used a loop that predated the marks.

The write-back journal now records the attempt ID before publication.
An uninterrupted apply defers publication to the first add or put, and
defers adding a new output until its first chunk is ready. Workers need
no prior output for a fresh column. For recovery the run must match the
stage, named backups, configuration and recorded inputs. Preflight samples
the saved weights for a marked calwt write. The writer checks the attempt,
column descriptions and ordered row digest under lock. It saves the
displaced values, restores the inputs and syncs them, keeping the output
marked until replay completes. A named flag restore alone cannot unblock
the output. Retrying just an in-place term is refused. A mark from the
unreleased round 1 build lacks a matching journal ID. Recovery cannot
establish ownership for that mark or for an MS copied without the journal.

The fused copy records zero rows before starting, then the flushed prefix
before each correction. Its checkpoint names the flag version and the
completed apply. Recovery finishes the copy from the untouched suffix,
then the solve reads the complete 1GC column. The corrected output remains
blocked across the solve. The normal later selfcal applies without a copy
and the separate `data.write_weights` initialization before apply remain
unmarked, as do the post-apply flagger and reweight step.

### Reproduction and checks

Run the supplied `review1_probe.py` with `TREE` set to the worktree and
`PYTHONPATH` to its `python` directory. At round 1, `rerun` in
`target/r2-before-rerun` killed the child after put three (exit 9), the
same command failed (exit 1) and restoring the named flags failed.
`early` in `target/r2-before-early` made no puts but blocked both columns.
Moving publication only to the add still blocked them
(`target/r2-after-early`), because the fixture initially lacks
CORRECTED_DATA. Deferring the add too left it absent and FLAG readable.
The probe's additional `--force apply` argument to `snel apply` is invalid
syntax (exit 2) on both versions. The plain retry is the recovery test.
In `target/r2-final-rerun` the child exited 9, the repeat exited 0 and the
named flag restore succeeded. In `target/r2-final-early` no put or mark
was made. The `dcomplex` case in `target/r2-final-type` reported the
complex128 column as unsupported and left it readable.

`test_killed_apply_blocks_whole_columns_and_replays` runs each interrupted
command again with the same configuration, run directory and MS. It also
checks a copy without the nearby journal for blocked reads. The controls
run uninterrupted in each case's `control/` directory. The single and
two-term complex commands use W2 with chunks of 20, including kills in
the second term and between terms. The weighted CASA apply and calibrate
A step use `test_c2e_calibrate.calibrator_ms` (seed 7), chunks of 20.
The selfcal command uses C5 with noise 0.05, twice DATA as 1GC input,
chunks of 10, the C5 stand-in imager and two real solves. The comparison
covers every marked column plus DATA, FLAG_ROW, WEIGHT and SIGMA.
`test_an_interrupted_copy_is_finished_from_its_mark` also verifies the
first resumed write at row 30. `test_calwt_restores_both_weights_before_replay`
compares FLAG, WEIGHT and WEIGHT_SPECTRUM before the repeated apply can
reset them. Other tests reject a changed configuration, the wrong flag
backup and changed row identifiers, and interrupt a retry after restore.

The uninterrupted comparison above was repeated with Rust 1.100.1,
four Cargo jobs and four Rayon threads. All 26 column arrays and 38
MAIN `table.f*` files in both `target/r2-check` and `target/r2-final`
matched `target/base` byte for byte. No reference was updated.

Four live cluster tests failed at Dask event loop startup
(`target/r2-dask.log`, five passed, four skipped). A standalone local
listener again gave Windows error 10013 on connect. The sandbox would
not grant loopback access. A separate in-process check serialized
`apply-rows` tasks through the distributed protocol and
`core_dask.run_task`, making the returned output read-only. The first
run (`target/r2-dask-serial1`) failed because the writer filled unselected
rows in the returned buffer. Fresh chunks now start from DATA on the
worker. The repeat (`target/r2-dask-serial2`, 20 tasks, C4b field 1,
chunks of 13, G from DATA then in place) matched inline execution for
DATA, CORRECTED_DATA, FLAG, FLAG_ROW, WEIGHT and SIGMA by direct byte
comparison. The process-pool test now also uses read-only results.

The first pytest invocation could not create its default temporary
directory. Using `--basetemp` under this worktree's `target/` resolved
the setup errors. The Windows related suite in `target/r2-verify.log`
passed 506 tests with 23 skips. After the worker change, the overlapping
final run (`target/r2-final-tests.log`, `MODEL_TEST_BIN` set to the core
test executable) passed 179 tests with six skips for POSIX and missing
`outer_scans.zip`. All 19 process kills passed the blocked-read and
same-command byte checks. The separate pre-replay weight check passed
in `target/r2-calwt`.

The machine default Rust 1.99.1 raised `needless_range_loop` in the
unmodified `sumthreshold.rs` test. The repository's pinned 1.100.1
passed Clippy with warnings denied for all targets of both crates.
Cargo formatting, Ruff checks and Ruff formatting passed. The build
and Cargo tests in `target/r2-cargo-pin.log` used four Cargo jobs and
four Rayon threads, with test profile opt-level 2, debug symbols off
and four test threads. The core passed 641 tests including both memory
suites, with six ignored. The extension crate had no Rust tests.

## For the coordinator

Review before integration. Resolve the overlap with PR 769 after it
settles. Add the limits and changelog text after the release. Host cost,
full checks, CI and lock loss (#684) remain outside this local check.

Proposed limits text

> If apply or the fused 1GC copy stops, repeat the original command with
> its run directory, write-back journal and backups intact. The owning
> stage restores flags and any saved weights, then replays apply from
> DATA or finishes the 1GC copy from its checkpoint. A direct in-place
> retry is refused. Later selfcal applies without a copy and the separate
> `data.write_weights` step before apply are unmarked.

Proposed changelog text

> Interrupted applies and fused selfcal copies now block reads of partial
> columns until the owning command recovers them on rerun (#690).
