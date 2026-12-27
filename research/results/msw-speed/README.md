<!-- SPDX-License-Identifier: MIT -->
# Serial MS writes during L-band selfcal

27 December 2026, engineering cut on glacier, Windows. Branch
`codex/msw-speed`, base `0a8ab995` including #682 step 2a.

**Do not merge this prototype.** The 181.5 s ceiling clears the 40 s
screen. The final change cut Windows writes by 57%, but the median
paired wall time increased 3.81% over six shared pairs. There is no
demonstrated wall saving. No full-size run was made.

## What the profile measures

The supplied 20 Hz py-spy profile of `fc0e33ea` covers
`nash:~/rang-data/outputs/20261227-lprof/RF-prof/`. Local evidence is in
`C:\Users\gijsm\Github\rang\outputs\review\lprof\` in `attribution.md`,
`buckets.json.txt` and `buckets.py`. Of 3,468 s wall, **181.5 s (5.23%)**
matched `ms_write` on the main thread after imaging, pool waits and read
matches were taken out. That includes any matching checks, placement,
flushes and sync waits. Work on other threads and some waits on them fall
outside it. The aggregate has no split by function, column or syscall.
The 2,441 system seconds and 638.8 M minor faults cover the entire run.

### Reconstructed traffic

Use the [R3 target](../../fast-subminor-r3.md) and the
[two-round recipe](../caracal-compare-430/rang-selfcal-r3.yaml) with RF's
imaging switch. Assume the full single target, fresh output column,
one process and no chunk cap. With DATA input there is no 1GC copy.
The solve predicts in memory. Both rounds write CORRECTED_DATA and FLAG.
These counts are derived from the code, not traced.

`core_chunks.Budget.rows("apply")` gives
`(110 * 2**30 - 640 * 2**20 - 160 * 2268000) // (64 * 1024 * 4) = 446615`.
`stage_selfcal` calls `cal_selfcal.apply` once per round. Each issues five
full chunks and 34,925 rows at the end. Each chunk makes two separate
`WriteBack._put` calls, each flushed before returning.

| Column | Bytes per row on disk | Bytes per full put | Bytes per tail put | Puts, both rounds | Logical bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| CORRECTED_DATA | 32,768 | 14,634,680,320 | 1,144,422,400 | 12 | 148,635,648,000 |
| FLAG, packed | 512 | 228,666,880 | 17,881,600 | 12 | 2,322,432,000 |

- `cal_apply.apply_jones` fills a fresh complex64 output. When every row is
  selected the caller passes that same buffer to the writer. It converts
  bool input flags to uint8 for the kernel, casts the kernel flags back
  to bool, then ORs them with the input into another array. These operations
  precede the put. A full FLAG source is 1,829,335,040 bytes.
  `core_ms_write.Table.putcol` uses contiguous native arrays and reverses the
  shape metadata only. The C-order (row, channel, hand) bytes already have
  the required hand-fastest order. PyO3 borrows a uint8 view. A noncontiguous
  or mistyped input needs a copy and a foreign-endian numeric column needs
  a swapped buffer. Neither is expected for native R3 corrected data.
- At 4 KiB per page, the two rounds of corrected output span 36,288,000
  pages and the unpacked flag outputs 4,536,000, before alignment. The
  kernel and OR touch those pages before the writer receives them.
  `pwrite` still copies to the file cache, potentially allocating or dirtying
  pages. Even the separate resident-buffer control in the supplied
  `outputs/review/first-touch/prediction.md` saw nearly a million minor
  faults per 4 GiB on nash. Neither the fraction due to first touch nor the
  time waiting on storage is known.
- For the new TiledShapeStMan, `ensure_column` selects (4,1024,32), i.e.
  1 MiB tiles. The old `TsmW::put_tiles` builds runs via `place` for every
  row and validates sorted tile jobs, then writes straight from the array,
  with no tile read or staging copy. One positional write per touched tile
  run gives 70,875 tiles plus five split boundaries per round, **141,760
  writes** in all, barring short writes and retries. Only one file is
  written at a time on this path. The five full puts touch 13,957 or 13,958
  tiles each and the tail touches 1,092.
- FLAG is 4,096 input bytes per row. The old large tiled put packs bits in
  Rayon buffers and writes once per tile, reading partial tiles first.
  For tile height H and K tiles per cell, this is K times
  `ceil((start+n)/H) - floor(start/H)` tiles for a regular grid. The supplied
  profile lacks the input FLAG tile shape. Smaller puts below 1 MiB use
  the cached path with tile reads and seek/write on flush.
- Extra writes include `_or_flags` before each apply (normally up to 16,384
  rows, 8 MiB packed per block, bridging gaps up to 1,024 rows). The
  solver's touched rows determine the actual count. Each fresh flag version
  stores another 1,161,216,000 logical FLAG bytes plus FLAG_ROW, two chunks
  of 1,190,975 and 1,077,025 rows each for an uncapped save. The stage
  version is shared by the rounds and the original is saved if absent.
  Each changed ordinary flush also reads, updates and syncs the lock
  record. Headers, journal and any edge amplification are extra.

### Ceiling and choice

Perfectly hiding the entire bucket would save **at most 181.5 s** and
leave 3,286.5 s. This passes the 40 s screen. The two apply payloads alone
imply 0.832 GB/s if charged all 181.5 s. In a serial model transferring each
byte once at B GB/s, the optimistic saving is
`max(0, 181.5 - 150.95808 / B)` seconds, e.g. 30.5 at 1 GB/s or 106.0 at
2 GB/s. It takes 1.067 GB/s to clear 40 s in that model. Disk bandwidth
is unknown and buffered writes need not reach disk during the sampled call.

I targeted the largest payload, removing per-row planning and individual
tile submissions for an already contiguous byte range. The
cost of the payload copy remains. Async dispatch alone gives little scope
for overlap since the next operation is a flushed FLAG write, then reads
on the same thread-bound writer. Hiding a whole chunk would need pipelining
the apply itself, retaining up to another 14.6 GB of corrected data and
changing how the caller schedules reads and handles failures. The
[prior smaller-block trial](../serial-637/README.md) changed lock bytes.
Keep the caller's chunk, thread and flush boundaries.

## Change

In `core/src/ms_write.rs`, recognise a single column with whole cells and
an identity row map. Check through the end of the last tile, including
padding. Submit adjacent numeric bytes directly in 8 MiB blocks or one
tile if larger (17,724 corrected writes in the R3 model). For byte-aligned
FLAG rows pack disjoint ranges of up to one tile's worth of input starting
at the first requested row. No edge reads are needed. Scratch per worker
stays within the old one-tile bound. The Rayon
call joins and checks all results before returning. Other layouts, earlier
buffered puts, short files, MultiFile and fork handling keep the old paths.
No changes to preflight, locks, pending marks, publication, flush or final
sync. The #682 model protocol is separate from the ordinary apply puts.

## Cut and reproduction

**glacier, shared, indicative only.** Windows, 16 hardware threads. The
requested 8-slot / 16 GB booking set `RAYON_NUM_THREADS=8`. One thread
submits corrected writes. The host was shared with other jobs.
CPython 3.14.11, NumPy 2.5.4, psutil 7.2.2, rustc 1.99.1. Use the main
checkout's `.venv\Scripts\python.exe` and `tools\heavy_lock.py`.
TEMP and TMP are `D:\rang\tmp\codex-msw`. The worktree's existing Cargo
target junctions lead to `D:\rang\build\msw-speed`.

Build the release extension on the base, save the DLL as `%TEMP%\base.pyd`,
then build the changed tree and copy the DLL to `python/snel/_core.pyd`.
Use the same interpreter as `PYO3_PYTHON`, four Cargo jobs, offline,
`PYTHONPATH` pointing to the worktree's `python`. Commands below follow
`heavy_lock.py run --slots 4 --mem 8 --` for builds and
`heavy_lock.py run --slots 8 --mem 16 --` for tests and timing.

```text
cargo build --release --locked --manifest-path core/py/Cargo.toml
cargo test --release --manifest-path core/Cargo.toml ms_
python -m pytest -q -rs tests/test_ms_write_contiguous.py tests/test_core_ms_write.py tests/test_ms_pending.py tests/test_put_tiles_637.py tests/test_mswriter_short_reads.py tests/test_w1_writeback.py
python research/results/msw-speed/bench.py %TEMP%\base.pyd python/snel/_core.pyd
```

[bench.py](bench.py) makes one W1 MS (seed 20261106, 64 antennas,
16,384 rows × 1,024 channels × 4 correlations, tiled FLAG). Each arm
copies it to a temporary tree in a new process. Seed 20261227 supplies
resident complex64 and bool arrays for two rounds, a new corrected
column then an overwrite. Chunks are 5 × 3,227 rows plus 249 to exercise
split tiles and a short final FLAG put. Time `w.write` and `w.write_flags`
including journal marks and flushes, excluding setup, column creation,
backup, close and hashing. The process counters bracket the same loop.
They include metadata I/O. Windows counts both hard and soft page faults.
Report each arm's median and the median of 100 × (A − B) / A per pair.
The fixture does not measure the solve, solver flags or the whole apply.

### Rejected pilot

With a fixed 2 MiB FLAG input block (256 KiB packed), six matching runs
took 31.28 s including setup. The Windows write count per round fell from
792 to 119. Faults per two rounds rose from a median 66 to 2,780 and
paired CPU increased 13.64% even though both CPU medians were 0.328125 s.
Larger temporary allocations were the suspect. Retest with smaller
scratch on the fixture and avoid subdividing large FLAG tiles.

| Order | Wall A / B (s) | Corrected A / B (s) | FLAG A / B (s) | CPU A / B (s) | Faults A / B |
| --- | --- | --- | --- | --- | --- |
| AB | .383369 / .361313 | .332213 / .314912 | .051157 / .046401 | .328125 / .265625 | 56 / 2780 |
| BA | .381384 / .380698 | .330669 / .333896 | .050715 / .046802 | .265625 / .328125 | 66 / 2849 |
| AB | .441198 / .413630 | .357276 / .339074 | .083922 / .074556 | .343750 / .390625 | 87 / 2587 |
| Median | .383369 / .380698 | .332213 / .333896 | .051157 / .046802 | .328125 / .328125 | 66 / 2780 |

Median paired wall saved 5.75%. Ratio of the separate wall medians
saved only 0.70%. No speed conclusion from the pilot.

### Second trial, rejected on faults

Set the packing block to 64 KiB of output on small tiles (32 KiB on
this MS before the change), down from 256 KiB in the pilot.
The same six runs took 28.06 s with 792 / 214 Windows writes per round.
Median paired savings were 7.67% wall and 10.53% CPU. The last pair was
0.35% slower. The drop in B's faults is consistent with repeated allocation
of larger buffers in the pilot, though the counters do not locate the
faults. Every B still incurred more faults than its A. Return to at most
one tile of FLAG scratch and also avoid splitting numeric tiles above
8 MiB into more calls.

| Order | Wall A / B (s) | Corrected A / B (s) | FLAG A / B (s) | CPU A / B (s) | Faults A / B |
| --- | --- | --- | --- | --- | --- |
| AB | .389455 / .352934 | .316812 / .294168 | .072643 / .058767 | .296875 / .265625 | 56 / 119 |
| BA | .373538 / .344882 | .291236 / .279074 | .082303 / .065808 | .421875 / .187500 | 76 / 154 |
| AB | .374550 / .375859 | .295081 / .298667 | .079469 / .077192 | .234375 / .296875 | 90 / 145 |
| Median | .374550 / .352934 | .295081 / .294168 | .079469 / .065808 | .296875 / .265625 | 76 / 145 |

### Final prototype, one tile of FLAG scratch

**glacier, shared, indicative only.** After the first AB BA AB gave
paired savings from −9.03% to +6.86%, repeat AB BA AB once with the same
code and inputs. This repeat and the combined summary are post hoc.
Both sets are shown in full. No pairs dropped. Times are in seconds.

| Order | Wall A / B | Saved | Corrected A / B | FLAG A / B | CPU A / B | Faults A / B |
| --- | --- | ---: | --- | --- | --- | --- |
| AB | .314928 / .343375 | −9.03% | .263830 / .290836 | .051097 / .052540 | .187500 / .250000 | 70 / 84 |
| BA | .420277 / .418401 | +0.45% | .344220 / .336898 | .076058 / .081503 | .343750 / .296875 | 77 / 59 |
| AB | .413388 / .385033 | +6.86% | .325700 / .312853 | .087688 / .072180 | .265625 / .234375 | 69 / 57 |
| AB | .356760 / .391012 | −9.60% | .282793 / .314543 | .073967 / .076469 | .250000 / .281250 | 75 / 46 |
| BA | .329332 / .355886 | −8.06% | .281338 / .305075 | .047995 / .050811 | .281250 / .328125 | 106 / 56 |
| AB | .391384 / .378476 | +3.30% | .315148 / .303208 | .076236 / .075268 | .265625 / .265625 | 50 / 43 |
| Median | .374072 / .381754 | −3.81% | .298970 / .308964 | .075012 / .073724 | .265625 / .273438 | 72.5 / 56.5 |

The first set took 27.92 s including setup, wall medians .413388 / .385033,
median paired saving +0.45%. The repeat took 26.98 s, medians .356760 /
.378476, paired −8.06%. Over all six the ratio of wall medians is 1.021.
Paired CPU rose 6.25%. The counters show **792 → 339 writes per round**
in every pair. That includes the 517 → 66 corrected calls, 261 → 259
FLAG calls and 14 other writes. Windows counted about 545.425 / 545.265 MB
per round. Skipping the FLAG edge reads and rewrites hardly changes the
total payload. Three of six pairs ran faster. The exact cause of the
timing differences is unknown. The data do not establish a speed-up.

## Checks

- [Fixture tests](../../../tests/test_ms_write_contiguous.py) directly
  compared the relative file sets and every file's bytes against cached
  sub-MiB puts with the same flush boundaries. Covered 1,024 and 1,023
  channels, arbitrary complex bit patterns, partly covered tiles, pending
  earlier values, padding truncation and read-only payloads. The Rust test
  also covered an offset above 4 GiB and a repeated row map.
- The benchmark compared all 65 MS files including subtables and
  `table.lock` after each round against A by SHA-256. All arms in all
  trials matched. The timestamped journal and backup siblings are outside
  the MS. Round 1 and 2 tree hashes in order were
  `3d744fab30ebe3cbd1a4b0f513cd7104d5d7fa9753e5830a9908d78dc299172c`
  and `33e6a6e08bf1738b526c5e0d5619afc3fa089435aafe8bee5a32a674a10c64db`.
  Release extension SHA-256 prefixes were `dd5b514d2c38` (A), `e067f43da5e3`
  (pilot), `6d3699d5654c` (second trial) and `5f51b140efd3` (final B).
- Each build passed 35 Rust tests and 97 focused Python tests. There were
  15 skips each time, nine for absent archives or E3 oracle and six for
  Unix-only checks. Set `MODEL_TEST_BIN` to the release test binary
  `core/target/release/deps/snelkat_core-e00489d5b054eab6.exe` on this host.
  All #682 kill and retry tests ran. Pytest took 54.33, 44.87 and 46.22 s.
- Ruff check and format on both Python files, core Cargo fmt, core
  Clippy with `-D warnings` and `git diff --check` passed. The requested
  focused checks exclude check_all, output-hash gates, CI and archive runs.

## For an issue

An extra Clippy `--all-targets -- -D warnings` run flagged
`needless_range_loop` in `core/src/sumthreshold.rs:3265` on rustc 1.99.1.
That file was unchanged from local main `b196bac5`.

## For the coordinator

The 40 s ceiling test survives. **Kill the coalescing proposal for merge
on this evidence.** The unchanged payload copy dominates the byte count
and fewer writes did not yield a repeatable wall win on the cut. Whether
the nash path could save 40 s remains undecided. Before further tuning,
separate time in corrected payload writes, FLAG, placement and lock syncs
on the actual R3 layout. Leave #682 unchanged. No commit or push.
