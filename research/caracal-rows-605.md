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
