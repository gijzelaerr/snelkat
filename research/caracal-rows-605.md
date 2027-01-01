# What #430 left open against CARACal: which rows still need a run (#605)

Status 2026-12-27: **stock-take done, plan frozen, nothing run.** Issue
[#605](https://github.com/gijzelaerr/snelkat/issues/605) lists what
[caracal-compare-430.md](caracal-compare-430.md) left open at 0.7.0. This note says what later results already
answer, and plans the rest as four rows that can be dropped one by one. Harness:
[results/caracal-rows-605/](results/caracal-rows-605/).

Arms, as in #430: **K** is CARACal 1.2.2 as shipped (CASA, AOFlagger, WSClean 3.6, CubiCal), **Q** is WSClean 3.7
in `single` mode with QuartiCal 0.2.7, **R** is snelkat, here the commit given to `chain.sh`.

## 1. Stock-take

| Item of #605 | State | What is left |
|---|---|---|
| Cost against a CubiCal with threads (#599) | **Answered** 2026-12-22 (amendment 15): CARACal 7,864 s, snelkat 0.7.0 1,517 s for the same self-calibration on nash | nothing |
| Planted sources in `single` | **Planned** in [major-single-596.md](major-single-596.md), part B, in both modes | that run |
| R0s with the default `dual` | **Planned** there too, part A | that run and the owner's decision on the default |
| R2 | **Answered as far as it can be.** CARACal as shipped lost 42 of 62 antennas. The cause is known: its reference antenna m000 loses its short baselines to the L-band mask and AOFlagger, then to tfcrop's growth. The owner made the row report-only (amendment 9) | its calibration solutions, saved but never compared: **row S** |
| Calibrator solutions against CARACal | **Partly.** The UHF gate compared corrected calibrators on block D with an older CARACal (8f7bb363): J1609+2641 within 0.9 % in five bins, 3C 286 within 2 % in four of five. Each arm had its own flags, and no solutions were compared | the same with CARACal 1.2.2, equal flags, and the solutions: **row C** |
| R1, the full chain | **Open.** No row takes CARACal's own calibration on a full array to an image | **row T** |
| R-F, flags | **Half answered.** On block D snelkat's flags equal Tricolour's in all 5,887,623,168 cells (UHF gate, 3a), so no Tricolour run is needed. CARACal's shipped flagger is AOFlagger, with other flags | snelkat's own flags against CARACal's, and the image they give: **row F** |
| CARACal in R3 | **Not worth a run.** The pre-check predicts that CARACal loses 46 of 63 antennas, for R2's reason. It would measure that fault again. Another reference antenna would be a tuned CARACal, not the shipped one. R3 has also been read several times since | nothing, unless the owner wants the tuned arm |

**For a paper about v0.8.0**, C and T matter most. Without them every comparison with CARACal is about
self-calibration and imaging, started from CARACal's own calibrated data. S costs minutes. F says what a user
gets who lets snelkat do its own flagging.

## 2. Data

- **Row S**: R2's saved tables, `20261216-caracal-compare-R2/runs/{K/output/caltables,R/run/calibrate}`. Both arms
  solved on CARACal's flags. R is build 59f73c17, not v0.8.0. R2's Measurement Sets and flags are gone, so
  v0.8.0 can't be run on it.
- **Rows C, T, F**: UHF block D, `~/rang-data/uhf-s/ms/1752418159.ms` (1,437,408 rows, 4,096 channels, 63 antennas),
  read only. Nothing is fetched.
  - The MS is read in two cuts (`cut.py`, #430's): the calibrator scans, and target **scan 7** with one
    integration of every other scan, because CARACal looks up all fields.
  - Scan 7 is not the scan of R0s (scan 4). One scan of the two halves the time and the disk.
  - D is development data: snelkat's defaults were partly chosen on it. These rows test agreement with CARACal,
    not performance on unseen data.
- **CARACal keeps its antennas here, probably.** The L-band mask is off on UHF, and it starts the loss on R2 and
  R3. Whether AOFlagger alone does the same is not known. Row C measures it before the expensive part (section 4).

## 3. Rows

**S. Solutions of R2 (report only).** Every CARACal table against snelkat's, and the two chains that are applied.

**C. Calibration of D.** CARACal from raw calibrators to its solutions (`k.sh`, stopped after crosscal). snelkat
gets CARACal's final calibrator flags and runs the same terms (`rang-r1.yaml`, frozen 2026-12-14). CARACal needs
one extra `clearcal` on UHF, known since smoke X0. Compared: the solutions, and the corrected J1939-6342 and
J1609+2641. 3C 286 has no part: this CARACal configuration does not correct it.

**T. Scan 7 to the final image.** #430's R1 on one scan, with its scripts: CARACal splits, averages 4:1, flags and
self-calibrates. Q starts from CARACal's split. R applies its **own** solutions of row C, then takes CARACal's
target flags. The five image measures of #430.

**F. snelkat's own flags (report only).** The same data with snelkat's flag stage and the `firstpass_UHF.yaml` of
the installed CARACal, then its own calibration, self-calibration and image. Compared: the flags cell by cell,
and the image with CARACal's.

Settings that are not in the frozen files take the measured build's defaults, so the rows describe v0.8.0. Two
matter. `rang-r1.yaml` averages in time, so the bandpass solve divides by the model if the build has PR 700; CASA
does not. The fast Högbom loop is on. `-major-iteration-mode single` is set, as in R0s, R2 and R3, because
CARACal's WSClean 3.6 behaves that way.

## 4. Limits (frozen before any reading)

- **Solutions**, on the products that are applied: K2·G2·B2 for the flux calibrator, B2·Ks2·F for the gain
  calibrator and the target. For each antenna, channel, hand and interval with a solution in both arms, after
  fixing the phase to antenna 0:
  - median |amplitude ratio − 1| at most **0.005**;
  - median |phase difference| at most **0.5°**;
  - the array's visibility amplitude scale within **1 %**, the UHF gate's limit for the gain calibrator.

  Channels without a bandpass solution are counted, not compared, since both tools fill them by interpolation.
  95th percentiles and single terms are reported. *How the limits were chosen:* 0.5° on 63 antennas limits an
  image to about 7,000:1 before self-calibration, which then removes it. The authors had seen that snelkat and
  CASA 6.7 differ on D by a median of 0.003 to 0.006 per baseline (UHF gate, 3b), so 0.005 is within reach
  but not certain. No CARACal 1.2.2 solution on D has been read.
- **Corrected calibrators**: Stokes I in five 100 MHz bins, over the cells that both arms keep, within **2 %** (the
  UHF gate's words for CARACal). A bin counts when at least 10 % of its cells are left in both.
- **Images (T)**: #430's rule. Each bound is the K-Q difference on this row, but at least R0s's bound (Q1 0.001,
  Q2 0.015, M1 0.002 and against Q only, PyBDSF 0.002, image 0.10σ). The chain freezes them before snelkat
  self-calibrates, and logs their hash.
- **Stop rule**: if CARACal keeps fewer than **50 of 63** antennas on either calibrator, T and F are not run. They
  would repeat R2.
- S and F have no pass or fail.

## 5. Reading

`rows605.py score` writes the sentence for each row:

- **C**: solutions and corrected calibrators within the limits: "calibration agrees with CARACal". Fluxes only: say
  so and find the cause. Neither: does not agree; find the cause.
- **T**: comparable with CARACal when all four measures gated against K are within their bounds. If it is
  comparable with Q only, the difference lies between CARACal and Q.
- A miss is reported as a miss. No limit moves after the first reading, and no setting changes without a dated
  amendment that states the cause.
- **No speed claim** comes from these rows. All holds are shared. R0s has the timed comparison.

Together they would allow: "from raw data to image, snelkat agrees with CARACal 1.2.2 on one UHF scan". They
would not support "replaces CARACal": that needs an unread block (section 7).

## 6. Cost on nash

| Row | Needs | Time | Peak disk | Memory | Of which CARACal |
|---|---|---:|---:|---:|---:|
| S | – | 0.2 h | under 1 GB | 8 GB | 0 (saved tables) |
| C | – | 10 to 20 h | 450 GB | 160 GB | 8 to 17 h |
| T | C | 7 to 8 h | 350 GB | 160 GB | 4 h |
| F | T | 4 to 5 h | 320 GB | 140 GB | 0 (reuses C and T) |
| `smoke` | – | 1 to 3 h | 100 GB | 160 GB | most of it |

- All are estimates. T's come from R0s's run of one scan (CARACal's self-calibration 14,122 s, Q 2,783 s, R
  1,514 s). C's range is wide because CARACal predicts 7,830 model components per row. That scales smoke X0 to
  about 16 h, while the older CARACal took 6.1 h for the same step with more memory.
- The peaks do not add up: each row removes its own Measurement Sets before the next. Each row checks
  the quota first and stops when it would pass 9,500 GB, so **C can start at 9,050 GB used or less**.
- What stays is CARACal's and snelkat's tables, images, saved flags and JSON, about 15 GB.
- **Can saved CARACal runs replace C or T?** No. X0's run root was deleted on 2026-12-16. The UHF gate's CARACal
  arm on D was deleted on 2026-12-01, and was another version. R0s's CARACal started from snelkat-calibrated data.
- **Order if time is short**: S, then C, then T, then F. C stands alone. T without F is complete.

```sh
B=research/results/caracal-rows-605/chain.sh
setsid nohup nice -n 19 ionice -c3 bash $B COMMIT smoke < /dev/null > /dev/null 2>&1 &     # first
setsid nohup nice -n 19 ionice -c3 bash $B COMMIT S C T F < /dev/null > /dev/null 2>&1 &   # any choice of rows
```

Run root `20261229-rows605` (`-smoke` for the smoke): `DONE` marks the end, `result.json` holds the readings. A
second call goes on where the first stopped, so rows can be added later.

**Tested before nash**, on snelkat's simulated Measurement Set in a cloud container: snelkat's side of C and F ran
with R1's frozen terms. Equal tables read as equal. Applying tables to the target in a second MS gives the
same `CORRECTED_DATA`, bit for bit, as one run on one MS. CARACal, CASA and the image steps could not
run there. The chain itself ran with every heavy step replaced by a stand-in: all four rows, the stop for too
few antennas and the smoke go through in order, and no Measurement Set is left behind. The smoke covers CARACal's change of input between its phases, which is new here; self-calibration
and the image measures are #430's own scripts, used before.

## 7. What would need an archive download

None of the rows above. One thing does, and it is the owner's choice: **the full chain against CARACal on a block
that nobody has read.** That is the evidence for a claim to replace CARACal.

- Known candidate: L band `1743335366` (WD40, 59 antennas, 131 GB). Its restaging was requested on 2026-12-14 and
  was expected to take about a month.
- Risk: CARACal lost most antennas on R2 and was predicted to on R3, both L band with this reference
  antenna. R3's pre-check (4 minutes, flags only) must come before any run on it.
- A UHF block avoids the L-band mask, but none has been chosen.
- **Recommendation: wait for row C.** If CARACal keeps its antennas on UHF, a UHF block is the better choice.

## Amendment: tuned CARACal (plan, frozen 2026-12-30, before any tuned run)

Can CARACal do the same self-calibration faster on nash? The paper compares **(a) K**, CARACal
as shipped with #430's recorded data and memory deviations, and **(c) U**, CARACal + #1717,
threaded, with native WSClean 3.6. Only R0s measures comparative speed. One settings search
on R0s also supplies U for row T. The runner and all new measurements are still to come.

### Which runs can serve both purposes?

[R0s is a cut of UHF block D itself](selfcal-caracal-65.md), observation **1752418159**.
Both target scans are ILTJ153010 on this development block ([scan map](uhf-s-fetch.md)).
Neither tests a new field.

| Run | Input and question | What can be shared |
|---|---|---|
| Paper, R0s | `dev-img-3k`, MS scan **4** (katdal 17), already 1GC-corrected by snelkat and channel-averaged 4:1, 439,425 rows, 225 × 7.99 s, 1,024 channels. How much does selfcal including imaging cost on the same input? | Search once here. Carry the settings, pinned builds and recipes to T. |
| #605 C | D's raw calibrator scans through flagging and crosscal. Do the applied solutions and corrected calibrators agree on common flags? R0s takes the correction as given. | One C for K and U. Crosscal stays at R1 throughout. |
| #605 T | D's **other** target scan, MS **7** (katdal 33), through CARACal's transfer of C's solutions, split, 4:1 average, flagging and selfcal. Does agreement extend from raw data to an image? | One split and flagging pass, two CARACal selfcals. Run Q and R once each. |
| #605 F | Repeat with snelkat's own flags, calibration and image. What changes when it chooses the flags? | One F against both T products, report only. |

C, T and F run in **shared holds**. Discard their times for comparisons. No scan 7 product
can fill a scan 4 slot, and no scan 4 run supplies the calibration or image required by C
or T. Search and paper timings each need fresh copies in **exclusive holds**.

### Fixed settings and the antenna stop

- **K** uses CARACal 1.2.2 (`3838e747`), Stimela 1.8.4 and the shipped SIFs. Save the installed
  `meerkat-continuum-defaults.yml` hash and each `run.yml.diff`. Keep the UHF and memory
  deviations in [R0s and R1](results/caracal-compare-430/rows.json), including 120 integrations per chunk and one chunk per tile
  ([K diff](results/caracal-compare-430/R0/K/run.yml.diff)). State this beside “as shipped”.
  Both 120/1 and the distribution's 240/4 give one single-threaded solver on this cut.
- **U** changes only selfcal. CARACal 1.2.2 forwards neither `dist-nthread` nor `dist-nworker`
  ([#1716](https://github.com/caracal-pipeline/caracal/issues/1716)). Its CubiCal 1.6.3 image lacks
  TBB, required by numba's safe threading layer ([CubiCal#485](https://github.com/ratt-ru/CubiCal/issues/485)).
  Use [#1717](https://github.com/caracal-pipeline/caracal/pull/1717) at `c2e268b3` (1.2.3 base,
  1.2.2 dependency freeze) to forward `cal_cubical.dist_nthread`, and [rebuild the CubiCal SIF](results/caracal-compare-430/R0s/kt/build.sh)
  with `tbb==2021.6.0`. Verify the freeze, image hash and numba's `tbb` layer.
- **Native WSClean is fixed in U**, even if every optional setting loses. As with the paper's
  QuartiCal arm, use a CPU-native image. Rebuild the 3.6 cab for nash (`-O3 -march=native`,
  same revision, dependencies and Stimela entry point). Archive source, compiler, flags and
  both image hashes. Check every invocation. If this build cannot be verified, stop U.
  K keeps stock 3.6. Neither arm changes imagers or solvers.
- Keep R1's roles, uniform weights, all 7,830 UHF crystalball sources, `clearcal(addmodel=True)`
  on all fields before crosscal (otherwise secondary rows lack MODEL_DATA), both solve orders
  and the 4:1 average. Keep the L-band SPW cuts and calibrator mask off on UHF, reference
  `obsconf.refant: '0'`, AOFlagger 2.13 `firstpass_QUV.rfis` and both CASA tfcrop steps with growth.
  On L-band R2 the mask and SPW cuts raised the flag load, AOFlagger took m000's core baselines
  above 80% flagged at every integration and tfcrop's frequency extension erased the rest.
  The delay solve lost 42 antennas ([#1718](https://github.com/caracal-pipeline/caracal/issues/1718)).
  R3's loss is a prediction.
- **C must retain at least 50 of 63 antennas on each calibrator.** Record the resolved reference,
  flags by step, delay solutions and counts. Below 50 on either, report C and **stop the chain**.
  Skip both T arms and F. Changing the reference antenna (including `auto`) is a science decision
  requiring the owner's approval and a dated amendment. No rescue by changing flags or growth.
- Keep two whole-band Fslope rounds, 120 integrations per solution, MadMax, three 4,096²
  images at 2″, three joined channels, shipped gridder, weighting, padding, CLEAN depth,
  masks, plots and flag saves. Record the stop reasons and MadMax flags, which can change
  with the chunk boundaries.

### Where the time went

Use the three-run medians on record in [#430, tier 1 and amendments 11, 12 and 15](caracal-compare-430.md).
Shares below use the wall in the same row. Medians are taken independently.

| Historical nash run | Wall and span | Two CubiCal solves | Three WSClean images |
|---|---:|---:|---:|
| [K, tier 1](results/caracal-compare-430/R0s/tier1/seg.json), cores 20–35, 120/1 | 13,354 s including preparation | 11,042 s (82.7%) | 1,912 s (14.3%) |
| [#1717 + TBB, 15 threads](results/caracal-compare-430/R0s/kt-fair/runs.json), node 1, 240/4 | 7,864 s phase D only | 6,030 s (76.7%) | 1,811 s (23.0%) |

Tier 1's phase D alone took about 13,000 s. Its split is inferred from RSS and includes
the flag saves with imaging. Phase C took 271 s (2.0% of total). In amendment 11,
[one tile](results/caracal-compare-430/R0s/k-threaded/tile-extract.txt)
took 2,184 s with one solver thread and 1,401 s with 15. Amendment 12 specified the threaded
build and 240/4. Its first run stopped during solve 1. Amendment 15 supplied the completed
[cab timings](results/caracal-compare-430/R0s/kt-fair/receipts/r1/evidence.json) and used the
[amendment 12 scorer](results/caracal-compare-430/R0s/kt/post.sh) on round 3. The old totals differ in
cores, chunks and timed span. They cannot isolate a threading gain.

Even threaded, CubiCal averaged 2.57–2.86 busy cores per solve, reaching 15 at p95.
Two workers could overlap serial work on the two intervals. Test that first, with a
serial split to isolate the cost of smaller chunks. WSClean averaged 3.7–3.9 cores on
three joined channels. Test parallel grids and a lower thread count there. These two
stages account for nearly the whole timed span.

### One search on scan 4

Use five configurations including the control, six only if T4 is available. In table order,
change one setting or worker layout at a time from **U0**. Every row uses #1717, TBB
and native 3.6. At `selfcal.ncpu: 16` the solver columns are `cal_timeslots_chunk` and
`cal_cubical`'s `dist_max_chunks` and `dist_nthread`. Workers are observed, with one
additional I/O worker expected. There is no selfcal `dist_nworker` key. Imaging uses
`selfcal.image`'s `ncpu_img`, `nr_parallel_grid` and `absmem` (100 GB throughout).
Verify each key against the pinned schema, worker and actual cab command.

| Candidate | Chunk / max chunks | Solvers × threads | WSClean `-j` / `-parallel-gridding` | Scratch |
|---|---:|---:|---:|---|
| U0, threaded control | 240 / 4 | 1 × 15 | 16 / 1 | disk |
| B2, concurrent | 120 / 2 | 2 × 7 | 16 / 1 | disk |
| B1, serial | 120 / 1 | 1 × 15 | 16 / 1 | disk |
| W3, one grid per channel | 240 / 4 | 1 × 15 | 16 / 3 | disk |
| W8, fewer imaging threads | 240 / 4 | 1 × 15 | 8 / 1 | disk |
| T4, conditional | 240 / 4 | 1 × 15 | 16 / 1 | tmpfs |

**T4 is unavailable on the recorded interface.** The documented selfcal image keys expose no
`-temp-dir` and the [recorded commands](results/caracal-compare-430/R0s/kt-fair/receipts/r2/evidence.json)
do not pass it. Budget disk by default. Admit T4 only if the pinned schema, worker and
Stimela cab already forward it without any further code change. Require the actual
`-temp-dir` argument, a private empty `/dev/shm` bind and evidence of files there in
the smoke. Otherwise record the missing link and skip T4. No wrapper, command injection
or `TMPDIR` substitute. Keep the MS and ordinary scratch on the same quota filesystem.

**Paper setup if the check confirms no pass-through.** “The QuartiCal arm put WSClean's temporary files in
`/dev/shm` on all three images, while CARACal used disk because its pinned selfcal
pipeline could not forward `-temp-dir` without a code change.”

**Settings omitted from the search**

X denotes crystalball (CPUs, memory fraction).

| Setting | Reason |
|---|---|
| X (0, 0.3) control | Keep R1's setting in C. Crystalball takes zero time in R0s, so there is no separate prediction trial. |
| X (16, 0.3) | Pinning CPUs would test only the untimed crosscal step. |
| X (8, 0.3) | Fewer predictor threads cannot affect either solve or any image on the corrected input. |
| X (16, 0.2) | A smaller predictor chunk budget affects only C. |
| X (16, 0.5) | More predictor memory would raise C's booking without addressing either timed stage. |
| Stock 3.6 against native | Native is fixed for U as in the QuartiCal comparison. Stock remains in K. |
| WSClean 64 GB | The recorded threaded runs peaked near 3 GB in the imaging cabs, far below either limit. |
| T4 via a patch | The comparison allows no further code changes to CARACal or Stimela. |
| Combined imaging options | Keep at most one imaging change. Spend the joint check on its interaction with the solver. |
| Stock CubiCal 120/2, two single-thread solvers | B2 tests concurrency while retaining the solver threads supported by the tile result. |

**Selection and joint check.** Use the exclusive protocol below. For each candidate run
CARACal's own Stimela jobs on a fresh copy of the same held-out scan 4 input. Keep all
225 integrations (120 + 105). Measure **image 1 through solve 1** in one pass, including
prediction into MODEL_DATA, startup, correction, flags, plots and writes. Each solve reads
that candidate's prediction. Save both cab walls and the elapsed wall across the pair.
Make image 2 on each corrected MS with U0 imaging settings outside the clock.

1. Require the [#430 §14.4](caracal-compare-430.md) image check against U0 for images 1
   and 2. On MFS and each channel the restored difference rms must be ≤ 0.10 × control
   residual rms, summed model flux and restored peak each within 1% of control. Report
   gain masks, phase, delay and flag differences. Missing or non-finite readings fail.
2. A single change qualifies if valid, within those bounds and no slower over the
   pair than U0. Its changed cab must take ≤ 0.98 × U0's corresponding cab wall
   ([G7 §10.2](g7-nash.md), 2% rule). Rank by elapsed pair wall, breaking ties in
   table order. Take the fastest qualifying B and
   fastest qualifying W (including T4), retaining the control setting for an empty group.
   The fastest qualifying single overall is the fallback, or U0 if none qualifies.
3. Before any paper round, run the selected settings **together once** from a fresh copy,
   with the same span and checks, even if only the fallback remains. Keep a combination
   only if valid, within bounds and **wall ≤ the best single's measured pair wall**.
   Otherwise record the failure or slowdown and use the already qualified fallback.
   If the check merely repeats the fallback and that configuration fails validation,
   stop U. No further combinations or retries. Freeze the configuration and hashes for
   both T and R0s. Use the chosen W settings on all three images and B settings on both
   solves. No search time enters the paper rounds.

### #605 after the search

Keep section 6's order and [cuts](results/caracal-rows-605/chain.sh). Run S once on saved
tables and smoke the new harness before C. No new R2 or R3 pipeline run.

- **C once.** Run raw D calibrators through CARACal 1.2.2 crosscal. Use R1's automatic
  crystalball CPU count and memory fraction 0.3. Compare snelkat's solutions on CARACal's
  final calibrator flags and the corrected bins under section 4. Apply the antenna stop.
- **T once with two selfcals.** Use C's CARACal tables on scan 7, keeping one integration
  of the other scans for field lookup. Preserve a clean split and its flag versions
  before phase D. Run K and U on independent copies before releasing the raw cut. Q is
  section 3's QuartiCal + WSClean 3.7 `single` on that split. R applies its own C tables
  and adopts CARACal's target flags. Freeze and hash the K–Q bounds **before** R selfcal.
  Use T's source list and K–Q gain mask throughout. Score U against K on all five R0s
  limits below. Score R against K and U with T's original limits, gating M1 against Q
  only. Never widen the bounds with U. Report any miss and withhold equivalence.
- **F once.** Run snelkat's `firstpass_UHF.yaml` chain. Compare flags cell by cell with
  the saved CARACal flags before tfcrop on calibrators and after `flag__2` on the target.
  Compare the image with both T images. The unopened block and #596 stay separate.

### Paper rounds after G7 §11

The [post hoc amendment below](#post-hoc-amendment-2026-12-30-before-the-paper-hold)
supersedes this order and budget after the three Q failures.

[G7 §11 at `b89daa279`](https://github.com/gijzelaerr/snelkat/blob/b89daa27960c6ff30a4202c0026286dc5a4bdd4f/research/g7-nash.md#11-amendment-3-2026-12-30-430-r0s-on-wsclean-38-for-the-080-release-plan-written-before-any-run)
on `claude/r0s-080` is frozen and queued without CARACal. Leave its nine slots, scores
and gates untouched. Its QuartiCal arm uses native WSClean 3.8 and T4 on all three images.
**After §11**, take **one new exclusive hold** on nash for seven fresh runs in this order.

| As shipped (a) | Pair 1 | Pair 2 | Pair 3 |
|---|---|---|---|
| K once | U A | A U | U A |

**A** is §11's snelkat 0.8.0 candidate at main
`5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b`. Use that commit for #605 too. Verify A's
wheel digest, installed files, dependency pins and unedited [R0s YAML](results/caracal-compare-430/rang-selfcal-r0s.yaml)
against §11. Record `main_sha` and `declared_version` on every receipt and apply §11.1's
tag rule. None of §11's times substitutes for these three A runs.

- Use the main checkout's `heavy_lock.py run --`, nice 19, ionice -c3, node 1's 16 odd
  CPUs 5–35 and the same quota filesystem for all seven slots. Use the same protocol
  for each exclusive search trial. Bind A memory to node 1. Use `--preferred=1` for
  both CARACal arms because the threaded solve exceeded node 1's 258 GB. Record both
  nodes every 10 s and mean, p95 and busy-core fractions per cab as in #430 §15.4.
- For K and U follow [amendment 15](results/caracal-compare-430/R0s/kt-fair/). Stage a
  real copy of `20261205-selfcal-caracal-65/base.ms`, shape it, run `flag__2` in place
  for flag versions and snapshot the input. A copies `20261221-fair-430/K/target-flagged.ms`.
  Check all against [the common input](results/caracal-compare-430/R0s/fair/input-check.json)
  by hash for UVW, data, weights, sigma and row metadata, by hash or cell for FLAG and
  FLAG_ROW. Reject input symlinks and mismatches. Flag channels 3–6 mod 8, score 4 and 5.
- Sync and pre-read the MS, environment and images under the same mask. Use one sampler
  for all arms. Time only `snel selfcal` or the entire CARACal phase D (second `k.sh`
  call, including startup, JIT, flag saves and plots). Report preparation separately.
  Verify all three WSClean and both CubiCal commands and logs, including worker counts.
  Expect one thread per solver for K. Require the chosen thread count and no TBB fallback
  for U. Report actual use even if low.
- Require rc 0, complete evidence and mean neighbour load ≤ 4 cores. Retain every attempt.
  Reject any silent fallback, wrong allocation or resource overrun.
  Stop on failed U0, input mismatch or loss of provenance. Only load-invalid A or U slots
  may repeat, at most twice in place. Keep K a single observation even if invalid.
  Stop the rounds on other operational failures. No retry for quality and no retuning.

**Read after the hold.** Use [amendment 12's scorer](results/caracal-compare-430/R0s/kt/post.sh),
frozen sources, K–Q gain mask and [R0s bounds](results/caracal-compare-430/R0s/post/bounds.json).
Check the saved R0 K reference exists before booking. Score fresh K and every U against
that reference, and every U directly against fresh K. Require absolute ratio departures
≤ 0.001 Q1 F, 0.015 Q2, 0.002 each M1 and PyBDSF, and restored difference rms ≤ 0.10
times reference residual rms. For each paired A–U and each A against fresh K, gate the
other four and report M1 because the imagers differ (#430 amendment 2). Report Q1 N,
gains, flags and every miss. Missing scores never pass.

Give wall, CPU (user + system) and peak memory for each slot, median and range for each
repeated arm, paired U/A and ratio of medians with min U/max A to max U/min A. Call an
arm faster only with three valid pairs, all applicable product checks passed and disjoint
wall ranges. Give K's single cost and descriptive ratios separately. It cannot establish
spread or a repeated speed result. Keep the historical times above out of all new ratios.

### For the coordinator

Planning allowances on nash, including staging. These exclude the already queued §11,
queueing and load retries. Use at most 16 slots in shared holds. Work serially and check
live lock capacity before booking. The two columns in the totals allow for the conditional
T4 trial, even if it loses.

| Work | Hold | Hours | Working disk G | RAM GB |
|---|---|---:|---:|---:|
| References, builds and S0-kt smoke | shared | 1.50 | 60 | 64 |
| S and #605 smoke | shared | 0.20 + 1–3 | 1, 100 | 8, 160 |
| Prepare R0s search input | exclusive | 0.25 | 160 | 64 |
| Singles including U0 | exclusive | 5 × 1.35, plus 1.35 if T4 | 180 | 352 |
| Joint check | exclusive | 1.35 | 180 | 352 |
| Image 2 and search scores, one MS at a time | shared | (6 or 7) × 0.30 | 180 | 160 |
| C once | shared | 10–20 | 450 | 160 |
| T with Q, R and both CARACal selfcals | shared | 7–8 + 3–4 | 420 total | 160 K, 352 U |
| F once with both comparisons | shared | 4–5.5 | 320 | 140 |
| Fresh K (a), same hold as U and A | exclusive | **4.00** | 140 | 160 |
| U and A, three pairs | exclusive | 3 × (2.40 + 0.35) = 8.25 | 140 U, 120 A | 352 U, 48 A |
| Paper scores, one product at a time | shared | 7 × 0.35 = 2.45 | 80 | 64 |

| Hours for completed plan | Disk scratch only | With T4 trial |
|---|---:|---:|
| Search including joint, exclusive | 8.35 | 9.70 |
| Paper hold, exclusive | 12.25 | 12.25 |
| **Total exclusive** | **20.60** | **21.95** |
| C through F, shared | 24–37.5 | 24–37.5 |
| **Total shared including preparation and scoring** | **30.95–46.45** | **31.25–46.75** |

Amendment 15's first image and solve took about 681 + 3,023 s (1.03 h). Allow 1.35 h
per trial with copies and margin. Budget U from the historical threaded arm's 8,235 s
including preparation (2.29 h), without assuming a gain. K uses tier 1's 12,995–13,751 s
including preparation (3.61–3.82 h).
A uses [December 27's development timing](speed-main-vs-070.md) of about 908 s. All are
estimates for scheduling, never time limits.

- **Disk.** Peak working reservation **450 G** at C, **180 G** in the search. Before each
  copy or step check used plus outstanding space ≤ 9,500 G. Stop on unknown quota.
  At 8,990 G used that leaves 510 G, just 60 G beyond C. Start C at ≤ 9,050 G used.
  T starts with 154 G from C and needs 266 G more including the preserved split, replacing
  the [old 200 G check](results/caracal-rows-605/rows605.py). Release working MS copies
  after each trial's checks. For the paper hold keep the snapshots and products for later
  scoring, removing only each slot's disposable MS before the next. Allow 30 G retained
  per completed slot (amendment 15 kept 27 G for r3), up to 6 × 30 + 140 = **320 G**
  across the hold and 7 × 30 + 80 = **290 G** while scoring. Count actual retained files,
  including #605's tables and images, in each new quota reading. Never clear old campaigns.
- **Memory.** Amendment 15 saw 261.3 GB summed RSS and about 300 GB anonymous plus shared.
  [CubiCal estimates](results/caracal-compare-430/R0s/k-threaded/extract.txt) 211.61 GiB
  for one large solver or 2 × 113.07 GiB for two small ones. Allow **352 GB** for U,
  including I/O and shared arrays. Check room for CubiCal's roughly 37 GB of shared arrays.
  T4 needs 48 GB free on tmpfs. Cap it there and remove its private files before the solve,
  so the peaks do not add. Sample scratch use and give peak RSS, tmpfs and their sum
  alongside node counters. Stop on overrun.

Before scheduling, review the runner for candidate and joint checks, split reuse, quota
and memory guards and the seven-slot hold. Use
`~/rang-data/outputs/20261230-caracal-tuned/<SHA>/{search,rows605,r0s}/` with separate
directories per arm, round and attempt. Reject stale markers or mixed commits. Save harness,
wheel and extension hashes, freezes, SIF digests, inputs, configuration deltas, argv, mounts,
binding, step walls, samples, peaks, return codes, scores, failures and rejection reasons.
Archive compact receipts here and add actual tool timings after the runs.

## Amendment, 2026-12-30, before row T runs (coordinator)

The owner asked for a minimal comparison with current tools. The paper pairs
QuartiCal with WSClean 3.8 throughout, so **T has just one Q arm**, replacing
3.7 with the native 3.8 of [G7 §§10.3 and 11 at b89daa279](https://github.com/gijzelaerr/snelkat/blob/b89daa27960c6ff30a4202c0026286dc5a4bdd4f/research/g7-nash.md).
Use its SIF (SHA-256 `37924c2608873120824c7a7e74403d76ab5caa7608eaea4b19f045182fee7877`),
QuartiCal 0.2.7 (2 × 8, warm cache) and [Q-conv](results/caracal-compare-430/R0s/fair/q-fair.sh).
All three images get wgridder, 16 threads, three parallel grids, 100 GB,
`single` and T4 (a private tmpfs bind passed as `-temp-dir`). Keep auto-mask
10/6/6 and auto-threshold 0.5. Only image 3 gets `-auto-mask-nmiter 12` and
`-no-update-model-required`. Record its stopping point. No 3.7 repeat, timing
claim on T or change to G7's nine slots.

**The bounds still answer the same question.** How far apart are the two
independent references on this split? Q's models, gains, rejected cells and
final image can change with the build, gridding and final cleaning depth.
T4 changes where temporary files live. G7 §10.6 found the two Q-conv
versions within all five R0s limits on scan 4. That supports keeping the
precision targets and says nothing yet about the actual differences on scan 7.
The input split, holdout, K source list, scoring path and rule for the common
K–Q mask stay fixed. Derive the mask from these runs, including the new Q.

Keep the [frozen floors](results/caracal-compare-430/R0s/post/bounds.json)
and [amendment 2 exception](results/caracal-compare-430/bounds.py). For Q1 F,
Q2 and PyBDSF take the larger of |Q/K − 1| and 0.001, 0.015 and 0.002
respectively. For restored difference rms in units of K residual rms the
floor is 0.10. M1 stays **0.002** regardless of K–Q, gated for R only
against Q because model flux depends on the imager. There are no previous
T values to carry over. Freeze the resulting numbers once and log their
SHA-256 before R selfcal. Neither U nor R can reset them. Compare U with
K on all five fixed R0s limits. Keep F descriptive.

**Where the versions come from.** [CARACal 1.2.2 and its images](native-oracles.md#8-caracal-122-and-cubical-as-shipped-task-cubical-oracle-2026-12-09)
use Stimela 1.8.4, which selects the last tag listed for each cab. The
WSClean cab (`cab/wsclean`) resolves to `quay.io/stimela/wsclean:1.8.0`,
installed as `stimela_wsclean_1.8.0.sif`. Its [run log](results/caracal-compare-430/R0s/kt-fair/receipts/r1/phase-D.log.gz)
reports WSClean 3.6 (2025-02-07). CARACal's
[`selfcal_schema.yml`](results/caracal-compare-430/caracal-map.md) exposes
image settings such as `ncpu_img`, `nr_parallel_grid` and `absmem`.
The cab image selects the binary version. There is no selfcal setting for
upgrading it to 3.8. U recompiles the same 3.6 for nash. Q calls WSClean
directly and can choose its own SIF.

**Paper setup.** “We used WSClean 3.6 from the Stimela 1.8.4 cab pinned
for CARACal 1.2.2 (rebuilt for the host CPU in the tuned arm) and native
WSClean 3.8 with QuartiCal 0.2.7.”

### For the coordinator

The [runner](results/caracal-rows-605/tuned/) is unmeasured. Use the smoke
and launch sequence in the amendment below. Each invocation detaches and
prints the log path. It refuses an existing SHA directory, checks for 16
slots and checks each shared booking against the live lock limit. At startup
and before each exclusive hold it verifies and records that `MemTotal`
covers the 352 GB peak.

**Post hoc operational change (2026-12-30, before any run)** — Because
nash limits shared bookings to 320 GB, row T's 352 GB U selfcal runs in
its own exclusive hold and its times remain excluded from comparisons.

The recorded cab hash and version alone cannot establish the exact build
source. U stops if the stock cab cannot supply a traceable 3.6 revision
or if the native build changes the runtime libraries or entry point.
It uses §11's installed A and build manifest. The wait for §11 runs outside
the lock, every five minutes for at most 24 hours.

Each trial holds the machine exclusively for one CARACal iteration.
Stimela's job timestamps delimit image 1 through solve 1. CARACal also
makes a closing image outside that span. If its imaging settings differ
from U0, the shared check makes the comparison image from U0's recorded
second command on the trial's corrected MS. The full paper hold follows
the joint check. See `search/frozen.json`, `r0s/summary.json` and
`rows605/result.json` under the SHA directory. On a stop, keep `DONE`,
`failure.json` when present, the hold log and all attempts. Review the
receipts and the §11.1 tag diff before attributing any numbers to a release.

## Post hoc amendment, 2026-12-30, before the paper hold

**G7 §11 lost all three Q places.** On `claude/r0s-080`, [r0s.py:155](https://github.com/gijzelaerr/snelkat/blob/b89daa27960c6ff30a4202c0026286dc5a4bdd4f/research/results/g7-nash/r0s-080/r0s.py#L155)
raised `ValueError: cannot sample T4 directory` in `q38-1`, `q38-2` and
`q38-3`. On this tmpfs, `du -sb` on the newly created empty directory
under `/dev/shm` reports zero bytes and exits 0. The check rejected zero,
so it could never pass. Neither WSClean nor QuartiCal started. Keep all
three failures in `~/rang-data/outputs/20261230-r0s-080/`. No §11 repeat.
The tuned runner checks the exit status, accepts zero as the baseline
and still requires evidence of files during imaging.

**Replace the seven paper places with ten in one exclusive hold.** Keep
one fresh as-shipped K with the stated UHF and memory deviations, then
rotate the order as follows.

| Triple | First | Second | Third |
|---|---|---|---|
| 1 | A | Q | U |
| 2 | Q | U | A |
| 3 | U | A | Q |

Keep the frozen U and A at `5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b`
(0.8.0 candidate, declares 0.7.0, §11.1 tag rule). The 0.8.0 against
PyPI 0.7.0 comparison remains §11's alone. Show the three A times from
each hold side by side as a host check. Never pool holds. Keep the
CARACal comparisons, masks, stops and load-only retry rule for A and U.
Q has one attempt per place, including a load miss. Keep failed attempts.

Use §11's [Q-conv command](results/caracal-compare-430/R0s/fair/q-fair.sh),
winner, native WSClean 3.8 SIF and settings specified in the row T amendment
above. Use A's input, cores and memory binding, fresh MS and private warm
cache copy, T4 for all three images. Include all five steps in one clock.
Report peak RSS, peak tmpfs sampled every two seconds and their sum.

**Read Q under [§11.3](https://github.com/gijzelaerr/snelkat/blob/b89daa27960c6ff30a4202c0026286dc5a4bdd4f/research/g7-nash.md#113-images-and-reading).**
First reproduce amendment 14's five R–Q measures within 1e-9. Use
`post.sh` for each A and Q, with R0s's sources and K catalogue. For Q1
mask invalid K gains plus that run's Q gains for Q, or amendment 14's
r1-Q for the other arms. Keep these readings separate from the original
K–Q mask used for the CARACal pairs. Give each Q image 3 major count
and threshold or limit stop. Only threshold evidence establishes convergence.
Read all nine A/Q and nine U/Q products separately against all five frozen
R0s bounds including M1. Give later/earlier pairs within each arm as
scatter only. For each comparison independently give per-triple wall, CPU
and memory ratios, median and range of those ratios, ratio of medians and
min/max to max/min. Require three valid timing pairs and nine product
passes before calling disjoint wall ranges faster or touching/overlapping
ranges level. Missing evidence is unavailable. No change to scan 7.

### For the coordinator

From this checkout on nash outside a hold, use
`bash research/results/caracal-rows-605/tuned/chain.sh smoke`, then
`bash research/results/caracal-rows-605/tuned/chain.sh`. The first uses
`~/rang-data/outputs/20261230-caracal-tuned/smoke-<SHA>/`, the second the
sibling `<SHA>/`. Both refuse an existing root. Retain logs and failures.
Smoke uses #430's smallest exercised selfcal cut, S0 (300 s, 74,214 rows).
Run one CubiCal iteration each on S0 and S0-kt, including the first
WSClean image and CARACal's closing image. Use the clean input snapshot
for one A selfcal round (1,024², 16 integrations) and Q's first image
and solve through T4 (unchanged §11 commands on the short MS).
No timing comparison, selection, scoring or reuse of smoke products.
Only discard working MS copies within the root. Record the private
`/dev/shm/tuned-smoke-*` path in `events.jsonl` and leave it in place.

Smoke books and releases each real request, including the conditional
trial, through the main checkout's lock. K uses the shared K booking,
U the shared S0-kt booking, A the exclusive rounds booking and Q the
shared target booking last. Only its atomic `DONE` supplies
clearance. With K, U and the search bookings passed, preparation and the
singles may start while smoke finishes. Require full clearance for the
joint check, paper and #605. Reject failure, stale or mismatched evidence.

Planning allowances, excluding queues and retries, **unmeasured**.

- Smoke **2–2.5 h, 100 G** including its own build, serial working
  copies and probes. [S0](results/caracal-compare-430/README.md) took
  2,284 s for K, 369 s for Q and 177 s for R over two solves each.
  [S0-kt](results/caracal-compare-430/R0s/kt-fair/receipts/smoke/evidence.json)
  took 746 s for solve 1. Allow 48 GB free on tmpfs separately.
- §10.6's Q took 1,611 s median before staging. Allow 0.60 h per Q
  including copies and checks. Paper **4 + 3 × (0.35 + 0.60 + 2.40)
  = 14.05 h exclusive**, then **5.30 h shared** (10 × 0.35 plus
  6 × 0.30 for the additional A and U mask passes). Allow 140 G per
  active place, up to 9 × 30 + 140 = **410 G** in the hold and
  10 × 30 + 80 = **380 G** when scoring. Count retained smoke files.
- Including row T's 3–4 h exclusive U above, excluding smoke and §11,
  the plan totals **25.40–26.40 h exclusive and 30.80–45.30 h shared**
  with disk scratch in CARACal. Add 1.35 exclusive and 0.30 shared if
  CARACal admits T4. Q always uses T4.

## Post hoc amendment, 2026-12-30, before the search

Smoke 3 stopped in K with `escaped CPU allocation <pid> [0]`. On nash,
the allocation was the 16 odd cores 5–35 on node 1. In the shipped
`stimela_cubical_1.7.8-dev.sif`, `/opt/venv/lib/python3.8/site-packages/cubical/workers.py`
(about lines 150–215) uses `dist-pin=0` to start at core 0 and step by
one. Each solver gets `taskset -pc` on one core even when
`GOMP_CPU_AFFINITY` lists several. With `pin-io=False` and `pin-main=io`
neither main nor I/O is pinned. CARACal 1.2.2 cannot pass `dist-pin`.
K's `1+1 workers, --dist-nthread 1` therefore put its solver on core 0.

Use node 0 for K, U, A and Q throughout smoke, search, the paper hold
and the shared rows. Bind CPUs to all 18 even cores 0–34. Keep the
16-thread settings. Use `--preferred=0` for K and U and `--membind=0` for
A and Q. The A host check compares **G7 §11 on node 1 with this hold on
node 0**. Keep the holds separate.

K keeps shipped pinning. **U tuning** extends #1717 locally to pass
`cal_cubical.dist_pin: ''` as [`--dist-pin None`](https://cubical.readthedocs.io/en/latest/parset.html#dist)
in every U configuration. This leaves solver threads free within the
allocation. Otherwise N workers would use cores 0 through N−1 across
both nodes. For K and U, smoke records each observed CubiCal process
and thread's affinity and cumulative user plus system CPU ticks in
`K/evidence.json`. The allocation guard is unchanged.

Earlier K runs on nash (fair-430, R0s) used the same image and CARACal, so their solvers were most likely pinned to core 0 too; not checked from their records.

## Amendment, 2026-12-30, the disk cap (owner)

Gijs allowed up to **9,700 G** used on nash for this chain until #605 is done ("Ok", 2026-12-30), against his
standing 9,500 G. `quota -v` shows soft quota = hard limit = 10,240 G with no grace period, so 540 G stays free.
`quota.sh` caps at 9,700 G and still checks before every copy and step; read 9,700 for 9,500 in "Disk" above,
so **C can start at 9,250 G used or less**. After #605 the cap returns to 9,500 G.

**Addition, 2026-12-30 16:10 SAST (smoke 4, before any timed run).** K passed the smoke on node 0. U stopped at its
first CubiCal step: Stimela 1.8.4's cubical cab types `dist-pin` as `int`, so U's `"None"` was refused before CubiCal
ran. `build.sh` now lets that one cab parameter take `int` or `str` in U's own environment only, records the file's
SHA-256 before and after (`cab-dist-pin.json`), and changes nothing for K.

**Addition, 2026-12-30 17:35 SAST (after smoke 5, before any timed run).** The `dist-pin` change of 16:10 wrote
through a hardlink: uv links site-packages files to its cache and across venvs, so the write at 15:59:32 also changed
the K oracle's `stimela/cargo/cab/cubical/parameters.json` (nine links, one inode). Smoke 5's K ran with that file
(K passes no `dist-pin`, so its CubiCal commands were unchanged; smoke 4's K at 15:50 ran before it). The file was
restored at 17:2x to the stimela 1.8.4 wheel's bytes from public PyPI (SHA-256 `07daf143…9ffa6`, equal to the
installed RECORD), receipt in the run area's `restore-cab/`. `build.sh` now requires those stock bytes and replaces
U's link with a file of its own instead of writing through it. The first real start failed on that check
(prepare, 17:03) and wrote nothing else; a new smoke follows.
Checked 17:4x the same day: every RECORD-listed file of the K oracle venv (9,753) and of every tuned run area's U venv (9,754 each) against its RECORD: none differ except smoke 6's own unlinked cab file; receipt `restore-cab/record-check.json`.

**Addition, 2026-12-31 00:30 SAST (first real chain, stopped in the search's first check).** The chain passed
prepare, verify, S0-kt, S and smoke605 (rc 0, 22:30), then trial-U0 (rc 0, 23:52). check-U0 then crashed before it
read any gain, flag or image: `scoring.gains` passes the count `120` as an int, and `subprocess.Popen` refuses a
non-string argument (`TypeError`, `failure.json`). The smoke does not run the scoring code, so it never reached that
line; `scoring.py` passes ints in two more places (`120` for Q/R gains, `64` for the model expansion). This is a
harness fault, not a U0 result. `campaign.run` now turns int arguments into strings, which covers all three. The
stopped root is kept unchanged as `20261230-caracal-tuned/failed-start-3/`, smoke 6's as `smoke-6-record/`; neither
is reused. The changed harness needs a new smoke, then the whole chain starts again in a fresh root. Its trial-U0 is
the search's U0. The first trial-U0 timing stays in `failed-start-3/` as a record only and enters no ranking.
Before the restart, `search.validate` was run once on the stopped root's U0 products into a scratch directory as a
harness test (no reading, no timing); receipt in the run area's `harness-test-1231/`.

**Addition, 2026-12-31 02:45 SAST (harness tests before the new smoke).** Three runs, none timed, none read as a
result:

- `harness-test-1231/`: `search.validate` on failed-start-3's U0 products, control branch only: passed. A first
  attempt also ran the W branch, which imaged through a symlink into failed-start-3's corrected MS without
  `-no-update-model-required`; WSClean wrote a predicted MODEL_DATA into
  `failed-start-3/search/U0/K/msdir/base-ILTJ153010-corr.ms` before I stopped it. That column is now intermediate;
  the root stays a record only and nothing reads it.
- `scoring-test-1231/` and `-1231b/`: wrong inputs (a removed `base.ms`; then an R0s `run.ms` with every scored cell
  flagged, so q1 gave rms 0 and the seal divided by zero). Not harness faults; the gains export passed on K, Q, U, R.
- `scoring-test-1231c/`: every scorer stage on the R0s products with the pristine `K/target-flagged.ms` as base:
  product-K/Q/U/R, sources, q1-K/Q/U/R, seal, limits, pair-U-K, pair-R-{K,U,Q}, pair-R-K report-only, all ok
  (`root/stages.json`). pair-U-K scores the K run as its own U arm and gives identity (q1_f 1 - 5e-8, q2, flux and
  imgdiff deviations 0), which checks the pairing end to end.

The smoke gains no scoring step: the smoke's products hold round 1 only, so a scoring stage there would need scorer
parameters the protocol does not have. The saved-product test above stands in for it. The W branch is still to be
tested on a scratch copy of a corrected MS, before the new smoke.

**Addition, 2026-12-31 05:40 SAST (W-branch test).** `wbranch-test-1231/`: the W branch of `search.validate` on a
scratch copy of control-2's corrected MS, with the chain's own environment: passed. WSClean 3.6 rebuilt the
control images and every plane is finite. The scratch MS copy was deleted after the receipt. The new smoke then
passed (complete, rc 0, arms K, U, A and Q) and the chain started at 07:40 in a fresh root.

**Addition, 2027-01-01 12:30 SAST (post hoc: row C refused, rows restarted in the same root).** The chain ran
prepare, verify, S0-kt, S, smoke605, the search (U0, B2, B1, W3, W8, joint; B2 picked for the solve, W3 for the
imaging, W8 did not qualify; frozen digest `5830f11f…`), the paper hold (`rounds`, 19:49 to 07:04) and its scoring
(07:04 to 11:28), all rc 0. Row C then stopped in `rows605.py preflight C` after 0.4 s:
`9084 GB + 450 GB is over 9500 GB`. Nothing of C was made. `rows605.py` still guards at `QUOTA = 9500`: the
2026-12-30 addition above allowed 9,700 G and the wrong start limit of 9,250 G for C, but the code was never changed,
so **the code's guard is stricter than this note's 9,700 G, and C can start at 9,050 GB used or less**. The guard
stays as it is. `rows605.py` is inside the harness fingerprint, and that fingerprint is pinned in `start.json`,
`build.json`, `references.json` and the smoke's `DONE`, and checked again by every booked job. Changing it would put
the rows on a different harness from the one that ran the search and the paper hold.

The chain has no resume. The rows C, K, U, target and F are booked by a new `tuned/resume/rows_resume.py`, which
lives outside the fingerprint by construction: `provenance.harness()` reads `tuned/*.py|sh` and the tree above
`tuned/`, but never `tuned/resume/`. It checks that the harness equals `start.json`'s, that the full smoke still
clears, that the freeze, `rounds` and `score` receipts stand, that the stop is C's preflight refusal and that no
row after it was booked or made. It then renames, without deleting, `DONE` to `DONE-chain-1`, `failure.json` to
`failure-C-refused-1.json` and `holds/C` to `holds/C-refused-1`, writes `resume.json` and calls `driver.book` for the
five rows. Every job still runs `driver.py` under heavy_lock and checks the pinned harness itself.
`tuned/resume/rows_after_uhfd.sh` starts it detached, after uhf-d has ended with rc 0 in the after-rows sequencer
and once used + 450 ≤ 9,500 GB. It re-checks the space every 30 minutes for up to 7 days and never deletes. Room is
freed only on Gijs's yes, and never during the uhf-d timing. Meanwhile the after-rows sequencer took the stop's
`DONE` as the rows' end and started the L-band 0.8.0 run at 11:33. That order (L-band, uhf-d, then the rows) is
kept, so nash stays busy. The rows' results are read with the same rules as before; nothing is rerun.
