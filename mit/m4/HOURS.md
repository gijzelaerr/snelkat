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
