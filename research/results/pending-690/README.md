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

## Round 3 after review, 2027-01-02

Main at `d8a2a92c7` has no interrupted-apply guard. Round 2 at
`6e6502b7f` required the original stage record, configuration and inputs
for replay. Losing that record or correcting a setting left no way to
clear an interrupted attempt. Simply relaxing the check would leave
partly corrected rows outside a new selection.

`snel flagversions MS abandon` explicitly discards that attempt. It
requires the matching write-back journal beside the MS. It reads the
named backups in chunks and checks the rows, columns, shapes and types
before opening MAIN for writing. The journal records which weights were
saved, so a spectrum added by initweights can be reconstructed from the
row weights. The checks establish readability and completeness. There
is no checksum for a same-shape substitution of backup values.

Under the writer lock the core checks the attempt ID, column plan and
ordered row digest. It marks the same columns for abandon before any
restore. A killed reset can only restart the reset, since the old 1GC
row cursor may now point into DATA. The writer restores FLAG, FLAG_ROW
and the named weight version, fills all marked complex outputs from DATA
and syncs before removing only this attempt. With the original run
directory present (supply `--run-dir DIR` for a custom path), the command
also invalidates dependent stages and the discarded 1GC checkpoint before
publication. After discarding a 1GC copy, run apply again before selfcal.

### Checks on glacier, Windows

The round 2 environment and seeds above were reused with the rebuilt
extension. The local GitHub issue read was blocked. The supplied second
review and its `review2_probe.py` were the round 3 inputs. Set `TREE` to
the worktree and run the probe with `CASE target/r3-BEFORE-CASE`. Each
case uses a separate synthetic MS. The probe deletes its case directory.

- `target/r3-BEFORE.log` records all 14 cases at round 2. After put 3,
  newconfig, newconfig+restore, lost+restore and norundir refused the
  changed or missing run (exit 2). The recal, sigint, twice, force and
  chunk retries matched the probe controls. Runall finished readable.
  Calconfig refused, moved failed the journal path check and the run
  case passed unsupported `--stages apply` syntax (exit 2).
- `target/r3-AFTER.log` repeats the four blocked cases and upgrade. The
  probe itself never asks to abandon. The four still refuse and now name
  the command. In those same directories run abandon, then calibrate if
  the directory was lost, then apply with the probe's config.
  `target/r3-supplement.log` records byte equality to each `ctl/x.ms`
  for DATA, CORRECTED_DATA, FLAG, FLAG_ROW, WEIGHT and SIGMA.
- Upgrade differed in FLAG both times. Its `run` executes flag and image
  as well, while its control ends at apply. Running `run` on the control
  too matched all six columns. This checkout reports no installed package
  version, so the probe skipped the stale-code decision. The pytest case
  supplies versions 0.6.0 and 0.7.0 and checks the instruction to run
  `snel apply` first, then runs both stages in that order.
- The CASA test drops CAL and disables calwt after the kill. It compares
  seven columns including MY_CORRECTED and WEIGHT_SPECTRUM with the new
  uninterrupted control, also after losing the run directory. For each
  backup, removing its directory or truncating its tile file by one byte
  must leave every fixture file unchanged. Separate processes die during
  abandon of weighted apply and fused selfcal. A retry checks the saved
  inputs and every output row against DATA. The finish test stops after
  the last Python put, resumes that same attempt in the core test binary
  and kills it after sync just before the finish header rename.
- `target/r3-focus.log` initially had eight passes and one test error.
  A refused calibrate creates a lock and receipt. The test now checks
  for absent stage state, removes the directory again and verifies that
  abandon works without it. The expanded selection in
  `target/r3-final-focus.log` passed all 15 cases.
- The first 17-file run (`target/r3-related.log`, 344 passed, eight
  skipped) had already collected the old assertion. It also failed
  the stage settings audit. The shared recovery helper from round 2
  read `selfcal.output_column` inside its copy branch. The audit traced
  that read through both calibrate and apply (`target/r3-settings.log`).
  Selfcal now passes its own output name to the helper. No exception
  was added to the audit and no stage hash definition changed.
- The two passing runs cover 356 distinct tests in 17 files. In
  `target/r3-pending.log`, 130 passed and two skipped (ms_pending,
  selfcal_io, flagversions_cli_205 and lost_work_647). In
  `target/r3-final-related.log`, 229 passed and seven skipped (the
  remaining 13 files, selfcal_io, the three fused replay kills and the
  lost-directory case). The second run repeated those recovery paths
  after moving the setting read. Counting the 12 overlaps once gives
  348 passed and eight skipped (six POSIX, one MSv4, one installed
  distribution). All 20 kill-and-replay comparisons passed. Ruff lint
  and formatting passed on all five edited Python files.
- `python target/fixtures.py r3-fixtures` compared the same four
  uninterrupted fixtures with `target/base`. All 26 arrays matched.
  Comparing file names and contents under each MAIN also matched all 38
  `table.f*` files. Repeating with `r3-final-fixtures` after the settings
  change gave the same 26 array and 38 file matches. No reference changed.
- Cargo fmt checks and Clippy on all targets with warnings denied passed
  for core and core/py. Core passed 642 tests, six ignored. The extension
  had zero Rust tests (`target/r3-test-{core,py}.log`). The Python tests
  use `MODEL_TEST_BIN` set to the core unit-test executable for the
  publication boundaries.

## Round 4, 2027-01-02

Run 53288491331 tested round 2 (`6e6502b7f`). On local main
(`d8a2a92c7`) the field cache already checked pending columns on a hit,
but apply did not publish a mark and there was no `_recover_apply` yet.
The issue read was blocked here. The supplied CI report and round 3
(`bb234c81e`) were the inputs.

The settings audit followed the shared recovery helper into the 1GC
branch. Only selfcal can supply the source and cursor for that branch.
Round 3 moved the read to its caller. Changing just `selfcal.output_column`
to `ALT_OUTPUT` changed only the selfcal hash, with no differences in
`other_settings`. All 64 settings tests passed without an audit exception.

### Overlap during apply

On glacier the first `python -m pytest -n 4 -p xdist tests/test_cal_concurrent.py`
passed all 20 tests (`target/r4-before.log`). To force the overlap in
the unguarded module, the local probe `target/r4_pause.py` held the
spawned block after `WriteBack._start_apply` published, until the parent
entered `_Block.wait`. The parent started its solves after publication.
In `target/r4-barrier.log`, K had completed. The child marked
CORRECTED_DATA and FLAG for Asec on field 1. KCROSS on field 0 raised
in `FieldCache.get` at `source.check_fallback("FLAG")`, naming that same
attempt (`d7f7eb526b37484b90a6fc683c82d648`). The child completed. MAIN
then had revision 2, no pending keyword and two readable columns. The
cross-thread writer warning did not occur in this reproduction.

The parent had already flushed its writes and validated and cached its
disjoint fields before spawning. A newly opened reader saw the live mark
and rejected those saved bytes. The parent now pins the prefilled FLAG
fields for the duration of `known_rows`. Read-only requests wholly inside
that snapshot gather directly from the cache. All fills, other fields,
mixed requests, whole-column reads and writers keep the pending check.

The new overlap case in the serial comparison uses the same two events.
It failed at the same check before the change (`target/r4-reg-before.log`).
Both forced cases passed afterward (`target/r4-barrier-after.log`).
`test_only_prefilled_polarisation_flags_survive_a_concurrent_mark` checks
the snapshot bytes and refusals, including after leaving the scope.

### Checks on glacier, Windows

Python 3.13.16, pytest 9.2.0, xdist 3.9.0, Rust 1.100.1, the round 3
dev extension, four Cargo jobs, four Rayon and Rust test threads, one
OpenBLAS thread. The concurrency fixture uses seed 82. Logs in `target/`
have prefix `r4-`.

- `concurrent-serial.log` and `concurrent-xdist.log` each passed 21 tests,
  including the serial table and MS byte comparisons with and without
  the barrier.
- `related.log` ran stage_settings_707, ms_pending, selfcal_io and
  field_cache with four workers and `MODEL_TEST_BIN` from the core run.
  172 passed, one POSIX-only skip.
- `python docs/gen_cli.py` produced the same bytes as the round 3 preview.
  Only flagversions changed. Both CLI page tests passed (`docs.log`).
  Ruff 0.17.3 requires all three existing formatting edits in the
  generator. Lint and formatting passed for all 13 branch Python files.
- Both crates passed Cargo fmt and Clippy on all targets with warnings
  denied. Core passed 642 tests with six ignored, core/py had zero tests
  (`test-core.log`, `test-py.log`, round 2 test profile).
- `python target/fixtures.py r4-fixtures` repeated the four uninterrupted
  controls above. All 26 arrays and 38 MAIN `table.f*` files matched
  `target/base` by byte comparison (`fixtures.log`).

## Round 6, Windows run lock, 2027-01-02

The first snapshot in the missing FLAG case failed on
`x.ms.snel-run/lock` in Windows CI run 53293875195 at `1e8842263`.
Local main `d8a2a92c7` has the same run lock. The apply kill helper and
abandon test are on this branch.

On glacier, two reads of the empty file inside separate `RunDir.locked()`
contexts raised `PermissionError` (errno 13). After each context exited the
read returned empty bytes with the same `RunDir` still alive
(`target/r6-context-probe.log`). `hold_run_dir` locks the first byte with
`msvcrt` and releases it in a `finally` block.

The test killed the Windows virtual environment's launcher. In a probe
of `_apply_child(root, "casa", "between")`, `Popen.pid` was 56872 and
the interpreter reported PID 50192 and parent 56872. After `kill()`
and `wait()` returned for 56872, a zero-time wait on 50192 returned
`WAIT_TIMEOUT` and reading the lock raised errno 13. This was also true
after closing stdin and stdout. By the time the probe renamed the backup the
interpreter had exited and the snapshot read all 233 files
(`target/r6-lock-probe.log`). The first snapshot can race writer exit.

The writer now kills its own PID at the selected put. On Windows
`os.kill` with `SIGTERM` terminated the interpreter with exit code 15
without running the installed signal handler, `finally` or `atexit`
(`target/r6-kill-probe.log`). POSIX uses `SIGKILL`. The parent waits for
completion and requires both the marker and the expected return code.
The snapshot still reads every file, including the run lock.

### Checks on glacier, Windows

These runs used the round 4 environment with `MODEL_TEST_BIN` set. At
`1e8842263`, five runs of `python -m pytest -n 4 tests/test_ms_pending.py`
passed all 94 tests each (`target/r6-before-{1..5}.log`). The original
snapshot timing did not reproduce the CI failure.

To observe the race directly, run just
`test_abandon_requires_complete_backups_before_any_write` with four
workers. In a temporary pytest fixture wrap `_kill_apply`, compute the
run lock path before calling the original helper, then call
`lock.read_bytes()` once immediately on return, before reading the
journal. This raised errno 13 on all four workers, including missing
FLAG on gw0. After the change all four passed the immediate read and
the original test (`target/r6-observe-{before,after}.log`).

With the fix and without the probe, `tests/test_ms_pending.py` passed
all 94 tests in each of five four-worker runs and once serially
(`target/r6-after-{1..5}.log` and `target/r6-serial-1.log`).
`tests/test_cal_concurrent.py` passed all 22 tests with four workers
(`target/r6-cal-1.log`). Ruff lint and formatting passed for the 13
branch Python files outside the result archives.

## For the coordinator

Review before integration. Resolve the overlap with PR 769 after it
settles. Round 4 regenerated the CLI page on request. After the release
add the limits and changelog text below. Host cost, full checks, CI and
lock loss (#684) remain outside this local check.

Proposed limits text

> If apply or the fused 1GC copy stops, repeat the original command with
> its run directory, write-back journal and backups intact. The owning
> stage restores flags and any saved weights, then replays apply from
> DATA or finishes the 1GC copy from its checkpoint. If the settings must
> change or the run directory is lost, use `snel flagversions MS abandon`
> (add `--run-dir DIR` for a custom run). It requires the matching journal
> and complete backups, restores flags and saved weights and resets every
> marked output row to DATA. Repeat abandon if interrupted. After discarding
> a 1GC copy, run apply again before selfcal. A direct in-place retry is
> refused. Later selfcal applies without a copy and the separate
> `data.write_weights` step before apply are unmarked.

Proposed changelog text

> Interrupted applies and fused selfcal copies now block reads of partial
> columns. Repeat the original command to recover, or use
> `snel flagversions MS abandon` to restore the backups and reset marked
> outputs to DATA (#690).
