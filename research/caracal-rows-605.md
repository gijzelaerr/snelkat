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

## Row C smoke, 2026-12-28: where the antennas went

**32 of 63 left on J1609+2641, 61 on J1939-6342.** The first field totals after the flag worker
already differ, **71.09% versus 34.91% flagged**. On J1609 the first delay application adds
9.77 percentage points and the secondary tfcrop with extension adds 13.15. **The first
solution table to separate the 31 lost antennas from the 32 kept over the whole field
is the appended G, before fluxscale.** Of the 31, two lack any solution in primary B1
and secondary K0, three in G0, 21 in K1 and all 31 in appended G and F0. When each
antenna lost its last unflagged visibility remains unknown. The 50-antenna stop stands.
**Row C stays off.**

This is a reading of the UHF D smoke, `cf8c58839`, `~/rang-data/outputs/20261229-rows605-smoke`
on nash, from the copy in `D:\rang\tmp\605-smoke-logs`. The first reading used logs and
summaries. The [second reading](#second-reading-2026-12-28) adds counts from the saved
flags and tables. `chain.log` lines 1–26 and `result.json` lines 287–289 record the run and the
report-only verdict. The smoke still tested the target split and flag copy (`chain.log`
28–43, [chain.sh](results/caracal-rows-605/chain.sh) 91–108). The later `flag__2` was on
the target (`K/run.yml` 202–228). It cannot account for a calibrator loss.

Below, **W** and **X** mean `logs-20261228-063621/log-caracal.txt` and
`logs-20261228-064504/log-caracal.txt`. **O** is `obsinfo/d-cut-obsinfo.txt`, **A** is
`post/antennas.json` and **S** is `post/solutions.json`. Numbers after a file are line
numbers. Table names use CASA's zero-based suffixes, with the scorer's names in parentheses.

### What was flagged on the calibrators

Each entry is a cumulative count of flagged correlations and its share. J1609 has
1,279,918,080 cells and J1939 has 511,967,232 (X 5979, 3930). The cut has 1,953 cross-pairs,
4,096 channels and four correlations per dump. J1609 has 15, 15, 5, 5 dumps in scans 3, 5,
6, 8 and J1939 has 8 each in 1 and 10 (O 10–28, 36, W 984–989, X 969–971, 5735–5737).

| Step | J1609+2641 | J1939-6342 | X lines, J1609 / J1939 |
|---|---:|---:|---|
| After flag worker, first apply input | 909,936,240 (71.093%) | 178,708,260 (34.906%) | 5981 / 3932, In |
| First apply, primary B1 / B0 | 933,550,008 (72.938%) | 194,482,080 (37.987%) | 5981 / 3932, Out |
| Then secondary / primary K0 | 1,058,573,120 (82.706%) | 194,482,080 (37.987%) | 5982 / 3933 |
| Then secondary / primary G0 | 1,067,219,852 (83.382%) | 194,482,080 (37.987%) | 5983 / 3934 |
| After each field's tfcrop + extension, final apply input | 1,235,590,712 (96.537%) | 248,396,268 (48.518%) | 6583 / 6504, In |
| Final apply, primary B1 | 1,235,590,712 (96.537%) | 248,396,268 (48.518%) | 6583 / 6504, Out |
| Then secondary / primary K1 | 1,249,117,656 (97.594%) | 253,884,796 (49.590%) | 6584 / 6505 |
| Then secondary F0 / primary G1 | 1,254,994,080 (98.053%) | 253,884,796 (49.590%) | 6585 / 6506 |

These are the four `calflag` reports in application order within each field (X 3901–3902,
5950–5951, 6467–6468, 6552–6553). The first apply output and final apply input bracket
each auto-flagging step. The intervening solves write solution tables. The final sum
of 1,508,878,876 / 1,791,885,312 gives the 84.2062% in R's verified flag copy
(`R/out/flags-cal.json` 8–19).

- The worker restored the input flags, selected autocorrelations, then ran AOFlagger
  `firstpass_QUV.rfis` on DATA (W 804, 929, 979–991, 96–104, 1001, 7467). The autocorrelation
  step adds zero on every cross-pair. The incoming shares and the increment due to AOFlagger
  alone are unknown. The L-band spectral ranges and mask were disabled (`K/run.yml.diff` 6–7).
  W 6880–7393 reports channels and 34.9% per correlation without a field breakdown.
  That number cannot stand for both fields together (60.754% from the two first inputs).
- Both auto-flagging steps used tfcrop on corrected data by scan, with polarization extension,
  growtime 50 and **growfreq 80** in the running agent (X 3975–3986, 4035–4037, 6024–6035,
  6084–6086). No rflag step appears. The agent summaries (X 4044–4062, 6093–6123) include
  262% for secondary Extend. They cannot be cumulative FLAG shares. Only the combined changes
  are identified, 168,370,860 extra flags on J1609 and 53,914,188 on J1939.
- MSUtils lists antenna names and paths to summary JSON (W 7403–7425, X 6645–6667).
  Neither summary JSON is in the copy. No intermediate log gives antenna-by-field shares.

### What the solves tell us

The following counts come from the **comparison** in S, without reading native FLAG.
For K, the scorer gives unit-modulus gains and repeats each hand across 4,096 channels.
Thus `(cells + only_caracal) / 4096` counts CARACal's available interval–antenna–hands.
For G the same calculation gives a lower bound because a zero in either unflagged gain
excludes the pair. For B the unit is a channel–hand on the scorer's grid. B's native mask
is taken across intervals, so that count cannot recover an individual scan's flags.
See [rows605.py](results/caracal-rows-605/rows605.py) 48–52, 118–131, 150–180, 182–209
and [caltable.py](../python/snel/formats/caltable.py) 567–608.

| Field and table | Intervals successful / expected | Unavailable on the comparison grid, among written intervals | S lines and X lines |
|---|---:|---:|---|
| J1939 K0 (K1) | 2/2 | 4/252 (1.59%) | S 97–105, X 982–998 |
| J1939 G0 (G1) | 2/2 | at most 4/252 (1.59%) | S 67–75, X 1092–1109 |
| J1939 B0 (B1) | 2/2 | at most 170,608/1,032,192 (16.53%) | S 37–45, X 1211, 3825–3834 |
| J1939 K1 (K2) | 2/2 | 10/252 (3.97%) | S 107–115, X 4141–4157 |
| J1939 G1 (G2) | 2/2 | at most 10/252 (3.97%) | S 77–85, X 4256–4273 |
| J1939 B1 (B2) | 1/1 combined | at most 93,072/516,096 (18.03%) | S 47–55, X 4375, 5647–5656 |
| J1609 K0 (Ks1) | 4/4 | 98/504 (19.44%) | S 117–125, X 5750–5767 |
| J1609 G0 (Gs1) | 4/4 | at most 106/504 (21.03%) | S 87–95, X 5866–5883 |
| J1609 K1 (Ks2) | 3/4 | 200/378 (52.91%) | S 127–135, X 6200–6215 |
| J1609 G appended to primary G1, then F0 (F) | 3/4 appended | F includes both fields in S. Native counts below separate them. | S 57–65, X 6315–6338, 6374–6386 |

The B solves report insufficient antennas on 625 and 679 of 4,096 channels in scans 1
and 10, then 633 in the combined solve (count the pairs of lines in X 1217–2466,
2467–3824, 4381–5646). These precede any gap filling (X 1178, 4342). Secondary K1 and
the appended G have no unflagged input at the scan 6 solve time (X 6206, 6325, O 15).
That is a missing interval, separate from the 200 flagged hands. The appended G reports
SNR below 3 for 8/38 (21.05%) in scan 3 and 2/58 (3.45%) in scan 5 (X 6323–6324, O 13–14).
Those denominators cover candidates for that test. Neither line names an antenna.

**Bound from S alone.** Secondary K0 has 406 available hands out of 504.
The eventual 32 survivors can supply at most 32 × 4 × 2 = 256. The other 150 or more
require at least 19 of the 31. Even G0 has at least 398 available hands, requiring at
least 18 of the 31. After the secondary auto-flagging step, K1 has only 178 available
hands across three intervals. That is the first observed collapse in solution coverage.
It does not identify which antennas lost their last visibility.

### The two sets and the R2 explanation

Final cross-pair FLAG shares, grouped only where the same statement holds for every
member (A 4–46 and `rows605.py` 296–318). A live antenna has at least one unflagged
correlation. Its exact share is unknown. The lost partners alone imply at least 31/62
(50%) flagged on each J1609 survivor and 2/62 (about 3.23%) on each J1939 survivor, given
the full cross-pair sampling above. Distances are straight-line separations from
m000 using the last three columns of O 39–101. There is no m005 (O 43–44).

| Antennas (m prefix omitted) | Distance | J1609 | J1939 |
|---|---|---:|---:|
| 000 | reference | <100% | <100% |
| 001 002 003 006 010 011 012 014 020 024 025 029 034 038 039 040 042 047 | <1 km | <100% | <100% |
| 004 007 008 009 013 015 016 017 018 019 021 022 023 026 028 030 031 032 035 036 037 041 043 054 | <1 km | 100% | <100% |
| 027 | <1 km | 100% | 100% |
| 033 048 049 050 052 053 055 056 057 059 061 062 063 | >1 km | <100% | <100% |
| 044 046 051 058 060 | >1 km | 100% | <100% |
| 045 | >1 km | 100% | 100% |

**No radius split here.** [R2](caracal-compare-430.md) lines 1081–1116 tied the
primary's second delay failures exactly to the 42 short m000 baselines. Here the primary
keeps 61, and J1609 loses 25/43 short and 6/19 long partners. Even m002 at 29 m survives,
while m058 at 4,037 m goes (O 39, 41, 96). The L-band trigger and exact radius split
are absent. The same reference-baseline failure could still operate on a different set.
Both secondary K solves used m000 with unrestricted uv range (X 5720–5726, 5748–5750,
6166–6171, 6193–6199). K1 also took G0. The G solves selected `>150` and required four
baselines (X 5829–5831, 6280–6282). The logs cannot distinguish a missing m000 link
from broader data loss, an earlier table flag or a subsequent gain rejection for each antenna.

### Corrected I and solution differences

**Counting the 31 alone explains neither result.** With 32 antennas, at most 496/1,953
(25.40%) of cross-pairs remain. CARACal actually leaves only 24,924,000/1,279,918,080
(1.947%) of all correlations across the band (X 6585). The corrected-I test requires
both XX and YY in both arms (`rows605.py` 264–293). In order from 544 to 1,044 MHz,
the five shares are **0.194%, 0.388%, 0.373%, 0.381%, 0.276%**, all below 10%.
That is 113,851, 228,167, 219,563, 224,154 and 162,447 of 58,824,360 cells per bin
(`post/calrows.json` 3–10, 27–41, O 24, `obsinfo/d-cut-summary.json` line 1,
`SPW.CHAN_FREQ`, 753 channels each). Even among the possible pairs of survivors
only 0.76–1.53% qualify. Even if all of CARACal's surviving correlations paired up as
XX and YY inside the five bins, they could supply at most 12,462,000 I cells. At
5,882,436 per qualifying bin, **at least three bins would fail on CARACal's flags alone**.
The split of the actual shortfall between CARACal's flags by bin and hand and R's apply
is unknown.
J1939 clears all five bins (23.25–68.56% common, `post/calrows.json` 58–75).

The J1609 product B2·Ks2·F misses both medians, **0.006281 vs 0.005** and **1.670° vs
0.5°**, on **429,986 common** cells. The 90,164 CARACal-only cells and zero R-only cells
do not enter either median. The scale difference is +0.498%, within 1% (S 16–35).
Ks2 alone already differs by 1.404° at the median (S 127–135). The primary product
meets all limits (S 5–15). R started even its first solve on K's **final** flags
([r605.sh](results/caracal-rows-605/r605.sh) 26–28, `R/out/flags-cal.json` 2–19,
`R/out/run.log` 4–27), while K solved on evolving flags. The support and input histories
differ. A causal attribution of the value differences would require matched solve inputs
and a comparison with and without the loss. The smoke has no such control.

### Second reading, 2026-12-28

**The saved NPZ matches the flag worker output.** At the smoke commit, `chain.sh`
81–83 passes `flags.*_flag_after` to `save-flags --table` (`rows605.py` 322–340, W 7467).
It runs after crosscal in wall time (`chain.log` 21–22) but reads the earlier version.
Both field totals match the first apply **inputs** above. The coordinator ran the
[reader](results/caracal-rows-605/antenna_loss.py) from `4e4d3a367` under the lock on
nash with the smoke's snelkat Python, from the smoke root.

```sh
reader=read-4e4d3a367/antenna_loss.py
python "$reader" K/output/caltables post/K-flags-cal.npz --scans
python "$reader" K/output/caltables post/K-flags-cal.npz --groups post/antennas.json
```

The receipts [scans.txt](results/caracal-rows-605/reader-20261228/scans.txt) and
[groups.txt](results/caracal-rows-605/reader-20261228/groups.txt) match the two files in
`D:\rang\tmp\605-smoke-logs\reader-4e4d3a367` byte for byte. Summing the scan counts
by antenna and grouping by A's **final J1609** membership reproduces all 83 group rows.
For the worker flags, the reader counts each cross-pair once for the field and once
at each endpoint for the groups. A wholly flagged antenna has no unflagged correlation at the worker or
no unflagged solution in any written interval of the named table.

| Step | Unit flagged | Lost (31) | Kept (32) | Wholly flagged, lost / kept |
|---|---|---:|---:|---:|
| J1609 worker | correlations at endpoints | 71.68% | 70.52% | 0 / 0 |
| J1939 primary B1 | channel–hands | 52,858/253,952 | 40,214/262,144 | 2 / 0 |
| J1609 secondary K0 | hands | 90/248 | 8/256 | 2 / 0 |
| G0 | hands | 98/248 | 8/256 | 3 / 0 |
| K1 | hands | 164/186 | 36/192 | 21 / 0 |
| Appended G (`primary_append-0.G1`, J1609 only) | hands | 186/186 | 42/192 | 31 / 0 |
| F0 (J1609 only) | hands | 186/186 | 42/192 | 31 / 0 |

**Worker.** All 63 antennas still had data in every scan on both fields. The difference
on J1609 was larger on the links to m000, **78.39% flagged for lost partners against
67.17% for kept**. On 767/1,240 versus 567/1,240 link dumps, over 80% of channels had a
flag in at least one correlation. Each group has 31 partners because m000 survived.
No link exceeded that threshold in all 40 dumps. Even m002, over it in 37, survived.

**Primary.** In J1939 scan 10 the worker left no data to m000 for m027 and m045.
Only those two were wholly flagged in that scan's K0, G0 and B0. Both still had
solutions in scan 1. Primary K1 and G1 lost the pair in both scans, plus m036 in
scan 10 only. The combined B1 lost just m027 and m045, exactly the final J1939 losses.
Excluding that pair, B1 flagged 36,474/237,568 channel–hands (15.35%) for the other
29 J1609 losses, against 15.34% for the 32 survivors.

**Secondary by scan.** Each K, G and F entry counts antennas with both hands flagged.
Every written antenna–scan had either zero or two flagged hands. Scan 6 was already
95.58% flagged at the worker, still had 36 antennas with G0 solutions, then had
**no rows** in K1, appended G or F0 (X 6206, 6325).

| J1609 scan | Worker, wholly flagged m000 links | K0 | G0 | K1 | Appended G | F0 |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 8 | 10 | 10 | 38 | 48 | 48 |
| 5 | 0 | 2 | 6 | 31 | 35 | 35 |
| 6 | 26 | 27 | 27 | — | — | — |
| 8 | 8 | 10 | 10 | 31 | 31 | 31 |

- **K0.** In each scan the antennas without delays are exactly those with a wholly
  flagged m000 link at the worker or a wholly flagged B1 (K0 uses B1, X 5726).
  Only m027 in scan 6 meets both conditions. This accounts for all 49 failed
  antenna–scans. **29 of the 31** had a delay solution in at least one scan.
- **G0** adds four failures in scan 5 only (m004, m008, m019 and m032). That was
  m008's only good K0 scan, leaving **28 of the 31** with a gain in at least one scan.
- **K1** after the first apply and tfcrop with extension loses **18 more** across
  the field. Omitting scan 6 alone would leave the same three wholly flagged in G0.
  Scan 8 already separates the two groups exactly at K1. In scans 3 and 5, seven
  and four of the lost group still have delays, with m060 in both.
- **Appended G** loses those last **ten** (m007, m009, m015, m018, m022, m030, m044,
  m046, m058, m060). Of the 28 additional flagged hands relative to K1, 22 belong
  to them and six to eventual survivors in scan 3. **F0** and appended G have the
  same flag counts for every field, scan and antenna (228/378 hands flagged on
  J1609). Fluxscale adds no antenna loss. The copied J1939 flag counts in both
  tables match primary G1 (10/252 hands flagged).

### For the coordinator

**The cause of the later failures remains open.** The match at K0 does not establish
R2's extension mechanism at K1. In scans 3, 5 and 8 the worker left 30 antenna–scans
with the m000 link above 80% in every dump. All 30 fail K1, as do 70 others.
The counts cannot separate the incoming flags from AOFlagger, tfcrop from extension,
or a missing reference link from wider loss after the first apply. The appended G
log names no antennas for the ten low-SNR hands. It cannot assign the losses to SNR,
the uv cut or too few usable baselines.

The next reading would count usable m000 and other baselines per antenna, hand and
scan before and after secondary tfcrop and just before extension, then after B1 and
G0 entering K1. For appended G, check support after B1, K1 and the uv selection,
then the baseline and SNR rejections by antenna. To locate the last live correlation
for each antenna we would also need visibility counts after each table application.
The receipts contain no such snapshots. Row C stays off, with the limits and
settings unchanged.
