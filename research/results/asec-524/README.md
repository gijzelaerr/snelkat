<!-- SPDX-License-Identifier: MIT -->
# asec-524: apply chunks behind the A step's flagger

2026-12-27, cloud thread, branch from main 1887024e. Issue #524, leads (b)
and (d) of `research/results/asec-521/README.md` section 4. Lead (b) is an
engineering change that must not alter results.

Status: **written and byte-identical in the tests; not timed.** Lead (d) is
**null**: there is no set-up time worth removing. No speed is claimed until the
nash runs below.

## Lead (b): the order of the chunks

**Cause of the wait.** Under the memory limit the A step holds one scan in the
flagger. `applycal` walked the MS from the first row to the last, so with the
secondary's scans next to each other it reached the next scan at once and
waited in `FlagAhead.tap` (75 s of dev-cal's 150 s Asec), with the other fields'
rows still to do after the last scan and those before the first scan done with
nothing in the flagger.

**Change** (Python only: `cal_chain.FlagAhead.order`, `applycal(order=)`). The
chunks with rows of a flag group keep their order. The other chunks are shared
out evenly behind each group's last chunk. A chunk is cut where one group ends
and the next begins, because in one piece it would wait for the flagger before
the rows behind the cut are written. Groups whose rows alternate are not cut.
The order follows from the MS alone, so two runs write in the same order.
`SNEL_FLAG_AHEAD=0` gives the plain order as before.

**Why the bytes stay.** Each output cell depends on its own row only, and every
row is written once: `applycal` refuses an order that leaves out or repeats a
row before it writes anything. The files stay equal too as long as writing a
cell does not place it. In an existing CORRECTED_DATA without cells it does
(StandardStMan allocates each array when it is first written), so there the
rows are written in ascending order as before, without the gain. Codex found
that case in review: the first version gave the same cells in other bytes. A new CORRECTED_DATA is written with `init="deferred"` and
stays marked as unfinished until every row is written, so an interrupted run is
initialised again as before. The flag backup is saved before the first write, in
the session's own chunk size.

**Checked here** (`tests/test_asec_521.py`, 34 passed; 593 passed and 19 skipped
in every test file that uses `applycal` or `cal_chain`): the A step against
main's `flag_corrected` for eleven chunk sizes, selections and memory limits,
and for alternating scans, with every column, every file of the MS and its flag
versions equal. One test shows that the other field's rows are written while
the flagger runs. One expectation changed: the count of FLAG writes is higher by
the three cuts (the pipeline only asks whether there was any write).

### What to time on nash

Decision rule, written before any run:

- **Identity (required).** `tools/dev_bench.py dev-cal`, main twice and the
  branch once against main-1: `differences: []`. And over the six timing runs,
  `check524.py compare` must print `IDENTICAL`. It needs, for every run, a clean
  exit of `snel calibrate` (its `rc` file), a complete `check524.py hash` record,
  the same calibration tables, the same cells in every column (a column that
  cannot be read stops the hash, unless not one of its rows has a cell), the same
  list of MS files, and the same bytes in every MS file that is equal in the
  three main runs. Files that differ between main's own runs are printed, not
  dropped silently. Anything else: not merged.
- **Timing.** `snel calibrate` alone on a fresh dev-cal copy, 3 runs per arm
  in the order main, branch, branch, main, main, branch. Each run takes the
  **exclusive** heavy lock (`heavy_lock.py run -- ...`, no `--slots`), nice 19,
  ionice -c3, `RAYON_NUM_THREADS=8`. The time is `Elapsed (wall clock)` of
  `/usr/bin/time -v` started inside the lock, so waiting for the lock is not
  in it. The copy of the MS and the hashes are outside the timed command. Same
  wheel in both arms with the branch's `python/snel/*.py` over it (no Rust
  changes). A run with a non-zero exit is void and is said so, not replaced
  silently.
- **Faster**: mean wall at least 2 % lower and the ranges apart: merge.
  **Slower**: at least 2 % higher with the ranges apart: not merged.
  **Null**: anything else. Then it is not worth the extra code either.
- Report beside it: Asec's `seconds` and `io` from `summary.json`, user and
  system CPU, and peak RSS, which should not rise (the chunks are the same size
  or smaller).

**Expected**: Asec shorter by at most about 30 s. From asec-521's profile: the
apply without its waits is 63 s, of which about 13 s are the secondary's rows,
and the other 50 s would all fit beside four 25 s flag calls. That model leaves
out that the apply's kernel and the flagger share the same 8 threads, and Asec
has changed since (glibc malloc, #523), so the older estimate of up to 15 s may
be nearer. Asec cannot shorten calibrate by more than the gap to the parent
lane (68 s then).

After each run, in its directory `D` (with the exit code in `D/rc`):

```
check524.py hash D/dev-cal.ms D/run/calibrate D/hash.json
check524.py compare main-1 branch-1 branch-2 main-2 main-3 branch-3
```

The MS copy may go once its `hash.json` is written. `asec-521/nash.sh` still
carries the old names (`rang-core`, `python/rang`), a shared lock and a `wall`
with the lock wait in it: do not reuse its `time` phase as it is.

## Lead (d): the apply kernel's set-up

**Null.** The lead gave 2.7 s of Asec as the bound, but that is the whole
kernel. `setup_share.py` runs the kernel with the same tables and the same
(antenna, time) pairs once with every baseline (15,930 rows of 1,024 channels,
60 antennas, K, G and B) and once with 270 rows, which needs the whole set-up:

| threads | all rows | 270 rows | upper bound of the set-up's share |
| ---: | ---: | ---: | ---: |
| 1 | 871 ms | 41 ms | 4.7 % |
| 4 | 406 ms | 29 ms | 7.2 % |

At that share the set-up is at most about 0.2 s of the 2.7 s. The compact
term tables of #476 already took out the large part. The offsets `Vec` per
row is one small allocation for 1,024 channels of work. Only the ratio is meant
to be read: a cloud container with 4 cores that also ran a test suite, so the
times are not timings. Not coded.

Lead (e), unit weights without an array of ones, was not part of this task and
stays open. Lead (c) was settled on 2026-12-15 (the column stays).

### Measured (2026-12-27, nash; read 2026-12-29): timing passes, identity DIFFERENT, no verdict yet

Run root `~/rang-data/outputs/20261227-r524`. All six runs exited 0.
- **Identity, as the frozen rule gives it: DIFFERENT.** `dev_bench` reports `differences: []` against main-1 (211 stage, 66 MS and
  12 normalised flag-version hashes equal). But `check524.py compare` prints `DIFFERENT` (exit 1) for 50 files, every one a
  flag-version path named with its timestamp (`flagversions/flags.snel_calibrate_<UTC time>/...`, `FLAG_VERSION_LIST`,
  `snel-writeback.json`) or `tables/summary.json`, and these differ **between main's own runs too**. So the comparer could not have
  passed any run, main against main included. No column and no calibration table differs. The result is not accepted on the
  dev_bench hashes after the fact: settling it needs a dated, reviewed amendment to the comparer (written after this result was
  seen) that passes main against main and fails a planted change, run on these outputs.
- **Timing: passes the rule.** Mean wall 270.02 s (main, 268.04-272.19) against 259.36 s (branch, 257.70-260.25): -3.95 %,
  ranges apart. User/system CPU 1135.2/194.6 s against 1132.3/195.8 s. **Peak RSS rose** 4.71 to 4.96 GiB, where the plan expected
  no rise. Light load (1-minute averages 1.5-2.0 before each stage), 8 threads, exclusive lock.
- The branch is already on main (bd71a813, #725); this does not undo that.

### Amendment 1 (2026-12-29, written after the first result was seen)

**Post hoc, for review.** The original `compare` still gives the first reading.
It pairs files by path. Each new save time makes five files disappear and
five appear against main-1, even for main-2 and main-3. Conversely, once a
file at a fixed path varies between mains, the old check can miss *any*
change to that file, including a change to a result in the summary.

`compare2` changes only the identity check on the timing runs. First require
the three mains to agree, then all six runs. Keep the exit-code, row, column
and MS file checks. Only for the MS itself can a file present in every run
vary in bytes when it varies between mains, and its name is still printed.
All calibration tables and flag versions must agree even between mains.
As before, `table.lock` records table users and is outside the file hashes.

- **Version order and contents.** On these fresh copies the exact
  `FLAG_VERSION_LIST` must be `snel_original` followed by
  `snel_calibrate_YYYYMMDDTHHMMSSZ`. Check its original SHA-256 with the
  summary's name and the two writer comments. Reject a missing, extra or
  reordered save. Replace only the UTC suffix of the second name by
  `<time>` in the directory, list, table description and references below.
  It records when the backup was made. Compare the saved **FLAG cells by
  version order** using the original whole-file hashes of the packed tiles
  (`table.f0_TSM1`), with `table.f0`, `table.f1` (FLAG_ROW) and `table.info`
  also byte-checked for each version. Keep the original `snel_original`
  `table.dat` hash. No substitutions in any cell data.
- **Write-back metadata.** For the second `table.dat` (the name occurs in
  the description and comment) and `snel-writeback.json`, use the normalised
  hashes already recorded by `tools/dev_bench.py` in
  `stages.calibrate.flagversions_sha256`. In this journal, `host` and `pid`
  identify the writer, `started` and `finished` date its session. These four
  fields are omitted. The run directory in `ms` becomes `<out>` and the save
  time in `flag_backup` becomes `<time>`. Keep the MS name, backup kind,
  `stage`, `state`, `initialising`, `written` and `written_before_put`.
  Require the two inventories to match after renaming, including agreement
  with the raw payload hashes and the normalised list. The bench report
  alone cannot pass the check. This relies on the metadata hashes taken by
  dev_bench at stage exit. The later raw digests of those two files cannot
  distinguish a timestamp from another edit between the two snapshots.
- **`tables/summary.json`.** Verify the original file against `hash.json`
  before reading it as JSON. Normalise the save time in `flag_version` and
  `models_written.flag_version` (the names must agree). Replace only the run
  directory prefix (the parent of `bench.json`'s `config`) by `<out>` in
  `tables[].path`, `steps[].path`, `steps[].append_table`,
  `steps[].filled_mask`, `steps[].strategy`, `steps[].applied.ms`,
  `models_written.receipt.ms` and `models_written.polcal[].receipt.ms`.
  Each run used its own output directory. Keep the remaining paths and
  strategy hashes. Omit only `steps[].seconds` and `steps[].io` from the
  summary. These profile elapsed time and I/O work, which can change with
  chunk order and splitting. Report Asec's profile as planned. Compare the
  rest as sorted-key JSON, retaining array order, solution values, flag
  counts and fractions, with no numerical tolerance.

**Evidence on glacier.** In `D:\rang\tmp\reads-1229\20261227-r524` all
six `bench.json` files have the SHA-256 of the normalised list above and
of the sorted journal with `ms` equal to `<out>/dev-cal.ms`, `flag_backup`
equal to `snel_calibrate_<time>`, `stage` equal to `calibrate`, `state`
equal to `closed`, `initialising` empty, `written` equal to `["FLAG"]` and
`written_before_put` true. This copy lacks `rc`, `hash.json` and the raw
summaries. The three-main control stops at missing `rc`.

#### For the coordinator

Run `python -m pytest -q tests/test_check524.py` for the control and planted
changes on small saved flag tables. Use the amended script from the reviewed
checkout. From its root on nash, run the control first and retain both outputs.

```sh
check="$PWD/research/results/asec-524/check524.py"
cd ~/rang-data/outputs/20261227-r524
python3 "$check" compare2 main-1 main-2 main-3
python3 "$check" compare2 main-1 branch-1 branch-2 main-2 main-3 branch-3
```

Each command reads only `D/rc`, `D/hash.json`, `D/bench.json` and
`D/run/calibrate/summary.json` for each named directory `D`. The run log
`record.txt` reports removal of all six MS copies. No MS, flag table or new
hash run is needed. Missing evidence fails the check. The original timing
rule, separate dev_bench gate and first reading stand. No amended reading
of the six runs yet.


#### Amended reading (2026-12-30, nash)

`compare2` (the reviewed check524.py of f1d3dce9f, sha256 5f17e6426eb6…) on the outputs still on nash, `~/rang-data/outputs/20261227-r524`:
- control, `compare2 main-1 main-2 main-3`: **IDENTICAL**, exit 0;
- all six, `compare2 main-1 branch-1 branch-2 main-2 main-3 branch-3`: **IDENTICAL**, exit 0.

Outputs: [`nash-20261227/compare2-mains.txt`](nash-20261227/compare2-mains.txt), [`compare2-all.txt`](nash-20261227/compare2-all.txt), and the first reading as [`compare-original.txt`](nash-20261227/compare-original.txt). With the timing rule passing (-3.95 %, ranges apart), the plan's outcome under Amendment 1 is **faster**; the change is already on main (bd71a813). Post hoc: the amendment was written after the first result was seen and reviewed by a non-writer (the coordinator on glacier; its 12 tests pass). Peak RSS rose 4.71 to 4.96 GiB, where the plan expected none; not explained.
