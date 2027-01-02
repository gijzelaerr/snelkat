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
