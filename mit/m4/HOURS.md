# SPDX-License-Identifier: MIT
# M4 round 1

Start 2026-12-28 17:36:08 +02:00 on glacier.
End 2026-12-28 18:05:38 +02:00 on glacier.
Elapsed 00:29:30 (0.492 hours).

# M4 round 2

Start approximately 2026-12-29 18:04:30 +02:00 on glacier.
End approximately 2026-12-29 18:27:00 +02:00 on glacier.
Elapsed about 00:22:30 (0.375 hours).

The 178-setting synthetic replay ran from 18:07:01 to 18:24:32.
Scoring overlapped regeneration and the audit finished at 18:24:58.
The rebuild and 40-setting byte recheck finished at 18:25:58.

# M4 round 3

Start approximately 2027-01-02 10:19:20 +02:00 on glacier.
Clean-room code writer for #259. Standalone builds and synthetic
checks only. No production pipeline timing or shared-host job.

* 10:20–10:43, two scalar replay shards. Both reran all five products
  for each assigned setting against the existing target archives.
* 10:21 and 10:42, O12 sweeps in search/round3.txt and search/guard.txt.
* 10:26–10:50, overlapping matched-plan and serial plane-order measurements.
  The wide-w and large settings ran first, with separate workers for
  the other cases. Two shards also repeated large 1e−9 and one combined
  flip case. The first frozen order records are retained.
* 10:30–10:46, first full SIMD ledger, including the initial H miss.
  From 10:40 the phase amendment was checked separately on H and the
  other 177 SIMD settings were replayed against the frozen serial arrays.
  The ordinary replay finished at 10:49:37. Synthetic MS tests at 10:29,
  10:32–10:34 and 10:45–10:47 overlapped replay. Glacier is shared and
  every time is indicative. See bench/glacier.txt for all paired walls.
* The Windows linker could not replace the scalar DLL while the replay
  had it mapped. Trial builds used target/r3 and target/guard in this
  checkout. The regular target/release build succeeded after the scalar
  processes exited. The final loader uses target/release.

Final H calibration and replay completed by 10:52:46 +02:00. All
receipts and the final audit are in receipts/ and bench/.
End approximately 2027-01-02 10:53:10 +02:00 on glacier.
Elapsed about 00:33:50 (0.564 hours), including overlapping tests.

# M4 round 4

Start approximately 2027-01-02 10:55:10 +02:00 on glacier.
Clean-room code writer for #259, measurement only. All timings on
this shared Windows host are indicative. No observation or pipeline job.

* 10:56, froze the test 1 rule in bench/README.md. Four concurrent
  scalar replay shards started at 10:56:12 and finished at 11:00:47,
  11:06:10, 11:08:01 and 11:08:32. The audit at 11:08:38 reproduced
  the saved scalar ledger. See receipts/scalar-round4.txt.
* 10:59–11:03, pilot native loop and full-call attribution during the
  scalar replay. The first wheel plane-count check rejected a flat
  call. At 11:05 a processor-count assertion aborted before timing.
  See bench/round4-pilot.txt and the attempt notes in bench/README.md.
* 11:04–11:06, separated quadrature setup and pixel loops, verified
  native thread affinity directly, ran both Rust profiles, Clippy,
  formatting, Python tests and interface, boundary and repeat probes.
* 11:08:42–11:08:50, pinned test 1 on CPU 6. 11:08:50–11:09:06,
  individual wheel, timer and regular series. After timing drift,
  11:10:09–11:10:21, interleaved attribution control. See
  bench/round4-glacier.txt. Final lint and Python recheck at 11:11.
* Final reporting and receipt checks through approximately 11:12:50.

End approximately 2027-01-02 11:12:50 +02:00 on glacier.
Elapsed about 00:17:40 (0.294 hours), including overlapping checks.

# M4 round 5

Start approximately 2027-01-02 11:28:40 +02:00 on glacier.
Clean-room code writer for #259. Shared Windows host with four build
jobs and four Rayon threads. Indicative timings only. Synthetic calls
and saved probes only. No observations or pipeline jobs.

* 11:29:50–11:52:45, initial default scalar replay in two shards
  alongside implementation. See receipts/before5.txt.
* 11:30–11:36, P1a and P1b. Plane storage, batching, allocation and
  planning checks. Added independent seam and guard tests. First 13
  mutations caught individually, recorded in receipts/faults5.txt.
* 11:36–11:38, typed packet kernels and pinned test 1 at 11:37:50–
  11:38:00. See bench/inner5.txt.
* 11:38–11:42:56, cached response, counting sort, threaded transforms,
  phase steps and O12 odd widths. Both calibration intervals retained.
* 11:43:19–11:47:30, initial O75 calibration. An archived repeat of
  large at 1e−9 differed in elapsed time. Kept the input, plan, raw
  output and stable metadata checks. Repeated calibration below.
* 11:44:50–11:48:08, first test 2 in bench/full5-first.txt. Reduced
  planning passes and resident field and image sum storage. Final
  release DLL at 11:49:14. Digest in receipts/checks5.txt.
* 11:49:20–12:02:27, four final default shards. Audit at 12:02:34.
  See receipts/scalar5.txt. 11:49:25–11:57:15, O75 calibration.
  11:52:54–11:58:19, four-worker SIMD settings after their respective
  order records froze. Audit at 11:58:27 and recheck at 11:59:52.
  See receipts/order5.txt, fast5.txt and fast-audit5.txt.
* 11:49:40–11:53:18, automatic test 1 and paired test 2, followed
  by matched test 1 at 11:53:40–11:53:53. See bench/README.md.
* 11:51–11:52:33, second mutation set, including a corrected
  stale-tile selector. See receipts/faults5-final.txt.
* 11:53–11:55:42, both Rust profiles, Python test files, plan-only
  checks, public interface and boundaries. Additional f32 screen in
  receipts/precision5.txt. Extended repeat sweep at 11:58:56 to
  every count 1–16. See receipts/threads5.txt.
* 12:03:15, final Clippy, rustfmt and Ruff. Updated the ledger,
  instructions and time log.

End approximately 2027-01-02 12:04:00 +02:00 on glacier.
Elapsed about 00:35:20 (0.589 hours), including overlapping checks.

# M4 round 6

Start approximately 2027-01-02 12:05:00 +02:00 on glacier.
Clean-room code writer for #259, synthetic test 2 attribution only.
All timings indicative on shared Windows. No observations or pipeline
jobs. See [method and findings](bench/round6.md), [split tables](bench/tables6.md)
and [checks](receipts/checks6.txt). Times below overlap.

* 12:05–12:18:37, one scalar ledger replay in four disjoint shards.
  Shards 3, 0, 1 and 2 finished at 12:10:15, 12:15:54, 12:18:01
  and 12:18:37. Audit printed at completion and saved again from
  the same rows at 12:18:52 in receipts/scalar6.txt.
* 12:06:55–12:12:35 and 12:12:39–12:15:36, public sweeps at one
  and four workers. Additional check, empty, crop and positive-w
  calls 12:13:54–12:16:08 and 12:18:39–12:19:19. Support sweeps
  12:16:28–12:18:19 and 12:19:19–12:19:49.
* 12:08–12:10:58, disposable build and profiler. An ambiguous
  planning anchor failed before building. Narrowed it to the geometry
  initialiser. Pilot at 12:09:49–12:09:55 in target/pilot6.txt,
  before adding scan and batch load counters. The wheel control pilot
  at 12:13:45–12:13:49 is in target/aux6.txt. Neither enters the tables.
* 12:11:07–12:14:12 and 12:15:33–12:17:33, off and clock builds
  at one and four workers. Automatic positive-w comparison through
  12:18:24 changed the 1024 f32 plan. Post hoc fixed-row contrasts
  12:19:54–12:20:49 signed and 12:20:49–12:21:34 positive.
* 12:11:38–12:11:46, both Rust profiles and Python test files.
  Pytest unavailable, ran quiet unittest. 12:19:44 and 12:23:30,
  formatting and lint. First table rendering hit the console encoding
  on a minus sign. Explicit UTF-8 fixed the writer. Two final reductions
  matched byte for byte at 12:23:25. No measurement was repeated for
  this formatting error.

End approximately 2027-01-02 12:24:00 +02:00 on glacier.
Elapsed about 00:19:00 (0.317 hours), including overlapping checks.

# M4 round 7

Start approximately 2027-01-02 12:58:20 +02:00 on glacier. Clean-room
code writer for #259. Standalone export only. Times below overlap.

* 12:58–13:01:25, read the brief, review and frozen rules. Reproduced
  P1 with a forced-row sweep and a failing automatic case. Added the
  7e−5 f32 guard and a changed-w cache test. Both passed after the fix.
* 13:01:25–13:14:22, after-fixes scalar control, four disjoint shards
  with a snapshot of our own release library. Saved summary in
  target/audit-control7.txt. All 178 rows reproduced.
* 13:01:51–13:02:24 baseline. Step 1 ran 13:03:04–13:03:35, step 2
  13:05:29–13:05:54 and step 3 13:07:23–13:07:38. Implemented in
  order and kept all three. See bench/steps7.txt and bench/round7.md.
* 13:07–13:09, resolved Clippy slice and type warnings, rebuilt the
  library and started the synthetic size series. The first wheel
  warm-up at 13:08:59 stopped before writing a measurement because
  CPU model and process seconds shared a dictionary key. Renamed the
  former and restarted the series at 13:09:16.
* 13:10:18, started the full serial-order and fast replay. 13:11:04,
  P2 mutation failed as required. Added two tests of half-cell masks
  and ordered batch commits. 13:12:08–13:12:55, two worker sweeps and
  final floor-search replay. 13:13:11–13:13:42, two additional worker
  sweeps with 575 tiles, both precisions.
* 13:14:49–13:17:03, Rust tests in both profiles and Python tests.
  The release suite used target/tests7 to avoid replacing a loaded
  DLL on Windows. Pytest missing, ran check.py. The boundary probe
  already prints the licence header. Comparing like headers matched.
  13:15:49, started a second full scalar replay on the final DLL.
  13:17:25, Clippy, rustfmt and Ruff passed. See receipts/checks7.txt.

* 13:24:03–13:24:21, post hoc L-band O69 diagnostic. The same row in
  double precision and the same row in f32 with extra u,v padding each
  reduced the sampled peak. Saved all three arms in bench/corners7.txt.
  13:24:39, full serial-order and fast ledger finished. All 178 numerical
  rows reproduced, including all five O70 misses. 13:24:52 Ruff passed
  again with the additional diagnostic (40 files).
* 13:30:08, final DLL scalar replay completed on four shards, 178 rows
  equal to the originals. See receipts/scalar7.txt. The two control
  replays and the serial-order and fast replays all checked raw bytes.

* 13:09:16–13:36:09, 18 synthetic size settings, one warm pair and
  three alternating measurement pairs each. Cut until 13:12:00, L until
  13:21:02 and UHF until 13:36:09. Audited the 144 rows at 13:36:14.
  See bench/sizes7.txt and bench/round7.md. No exclusive timings or
  speed claim. The workspace contained no Git metadata.

End approximately 2027-01-02 13:37:00 +02:00 on glacier.
Elapsed about 00:38:40 (0.644 hours), including overlapping checks.
