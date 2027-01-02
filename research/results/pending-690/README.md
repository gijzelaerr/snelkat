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

## Checks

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

## For the coordinator

Automatic recovery, changes to locking and other MAIN writers remain
outside this step. Restart interrupted applies and fused copies from a
clean MS. Rerun the Dask cluster test with loopback access and add the
limits and changelog text after the release.
