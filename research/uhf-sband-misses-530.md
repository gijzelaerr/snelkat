# The UHF and S-band gate misses without a cause (issue #530)

2026-12-27. Sections 1-9 are desk work on the archived receipts and on notes written
after the gates were read. Then the two arms' saved UHF tables came from nash and were
read by the rule of section 10; **section 11 has the result and overrides the earlier
sections where they differ**. Nothing was rerun. **Post hoc throughout: every value was seen
before this note, and no gate row is rescored.** Script and output:
[results/uhf-sband-530/](results/uhf-sband-530/) (`misses.py`, `misses.json`).

## 1. Where each miss stands

"Shown" means a measurement on that block's data names the cause. "Inferred"
means the cause was shown on another block, or the numbers fit, and one more
read would settle it.

| Row | Status | Cause |
| --- | --- | --- |
| S band 3a, S0 460 and S1 46 cells | **shown** | two roundings at a flagging threshold (section 2) |
| S0 flux transfer, +2.05 to +2.28 % | **partly explained** | no correction for the atmosphere between 22° and 48° elevation, about 0.9 % (section 3). The rest, up to 1.3 % and rising with frequency, is not explained |
| H gate 1 | **shown** | the run was resumed after the disk quota ran out, so there are two receipts and the reader wants one ([uhf-gate.md](uhf-gate.md)). No data effect |
| H 3b K | **shown** (section 11) | the two delay estimators differ by definition, and B absorbs it |
| H 3b composite, 1934-638 | **shown** (section 11) | B per scan against CASA's `combine='scan'`, and channels without a B solution |
| H 3b composite, gain calibrator | p95 **shown**; median **not explained** | p95: channels without a B solution. The median is not the order of the scans, as section 4 had it |
| H secondary, χ in four bins | **shown** (arithmetic) | the source is all but unpolarised there, so the χ limit asks for more than the other limits allow (section 5) |
| H 3C 286, χ 0.769° in one bin | limit: shown; the difference itself: **partly explained** | limit as above, at p 1.15 % (section 5). About two thirds follows from the parallel-hand gains (section 11) |
| H secondary, I 2.91 % at 944-1044 MHz | inferred, now with sign and size | CASA's gains lose coherence in the 925-962 MHz gap in B (section 11) |
| H 3c compact scatter, 1.23 % | **shown** to be noise-like, narrowly | additive differences between two CLEANs (sections 6 and 11) |
| H target compact scatter, 2.13 % | **located**: the oracle's 952-1020 MHz image; cause inferred | as the secondary's I (section 11) |
| H 2b applycal, 1 cell of 5.96e9 at 11.44 eps | **not located** | section 7 |
| H gate 4 (CARACal) | not a miss | reported only, never run (section 8) |

Two rows of H that are not in the issue have their cause on record: 3b Xf is the
solve's weighting plus the tables ([xf-h-458](results/xf-h-458/README.md); `xf_calwt`
is on by default since), and 3c dirty is WSClean's small inversion plus the 1e-4
accuracy floor ([g3c-small-inversion.md](g3c-small-inversion.md)).

## 2. S band against Tricolour

The issue says the cells were not located because Tricolour's flags were not
kept. They have been since: [host-185-167.md](host-185-167.md) section 2 ran
Tricolour again on every scan and got the gate's 460 and 46 cells back, per
baseline. The causes are the transform's rounding (#185) and the modulus of the
residual (#548). With `transform_precision: complex64` the count is **0 on S0 and
on S1** (its section 5). The default stays `float64` and keeps the difference.
"About one cell per dump" was one threshold cell on one baseline that the last
step spreads over the scan.

## 3. S0's flux transfer

- **Not a difference between the tools.** CASA reads the same excess to 3.4e-5.
- **Not the flux model.** Both scans are 1934-638 with one model, so an error in
  it cancels. The error of #615 is in the 3C 286 and 3C 138 models, which do not
  enter this row.
- **The elevations differ.** The gain was solved at 21.7° and applied at 34.9°
  (katdal 17) and 47.6° (katdal 35), from the scan times and the position. The
  signal crosses 2.71 air masses in the first scan, then 1.75 and 1.35. Neither tool
  corrects for that here, so the later scans must come out too bright.
- **Size.** ITU-R P.676 gives a zenith opacity of 0.0067-0.0069 neper at
  1.8-2.5 GHz for the site's height. The weather was not looked up; a cold dry
  and a warm wet atmosphere change the last row below by 0.14 points at most.
- **S1 is a check of the sign.** There the gain was solved high (43.3°) and
  applied low (23.0°), and the row reads negative.

| Held-out scan | Read, lowest to highest bin | Atmosphere alone | Left |
| --- | --- | ---: | --- |
| S1 katdal 43 (43.3° to 23.0°) | −0.17 to −1.07 % | −0.74 to −0.76 % | +0.57 to −0.31 % |
| S0 katdal 17 (21.7° to 34.9°) | +1.11 to +1.93 % | +0.64 to +0.66 % | +0.46 to +1.26 % |
| S0 katdal 35 (21.7° to 47.6°) | +1.08 to +2.28 % | +0.91 to +0.93 % | +0.17 to +1.33 % |

With the atmosphere taken out, every bin of all three scans is inside the 2 %.

**What is left is not explained.** It grows with frequency on S0 and falls with
frequency on S1, so it also changes sign with the direction in elevation. A
pointing or dish-shape error that depends on elevation would do that, because the
beam narrows with frequency. That is a guess: three scans cannot separate it from
a slow drift of the receivers. The run root is deleted, so the per-antenna gains
that could tell are gone.

**Consequence for users.** A flux scale carried from a primary scan to a target at
another elevation is off by about this much, in CASA alike. A gain calibrator near
the target does not remove it: its own flux is found across the same difference in
elevation, and the target inherits the error.

## 4. H's gain solutions

D's diagnosis ([uhf-3b-diag.md](uhf-3b-diag.md)) rests on D's tables. H's archived
summary fits it:

- K misses by the same amount: median 0.0119 ns and p95 0.0426 ns, against D's
  0.0129 and 0.042 ns.
- snelkat's B has 120 rows (two scans of 60 antennas) and CASA's has 60, the same
  mismatch as on D.
- The gain calibrator's median is worse than on D (6.3e-3 against 2.9e-3). That
  follows from the scan order: 7 of H's 14 gain-calibrator scans come before the
  first 1934-638 scan, where snelkat uses that scan's B alone. All of D's lie between
  its two scans, where interpolating comes close to CASA's average.
- B has no solution at 925-962 MHz on H either
  ([tables.json](results/xf-h-458/tables.json)). The secondary's I agrees to
  0.36-0.47 % in the four bins below 944 MHz and to 2.91 % in the bin that starts
  at 944 MHz. D shows the same step (0.02 % or less, then 0.64 %). One point against:
  844-944 MHz also holds part of the gap and does not stand out.

H's tables would settle all three. The scripts exist (`results/uhf-3b-diag/`), take
minutes, and need the tables only: the scan times and antennas are in the
repository.

## 5. The χ rows

χ turns by ΔQU / 2p, with ΔQU the difference in (Q, U) over I. At a low p the χ
limit is therefore far tighter than the limits on p (1e-3 of I) and on Df (median
1e-3).

| Row, bin (MHz) | p (CASA) | ΔQU / I between the arms | ΔQU / I that the χ limit allows |
| --- | ---: | ---: | ---: |
| J1605-1734, 544-644 | 0.028 % | 2.6e-4 | 1.0e-5 |
| J1605-1734, 644-744 | 0.079 % | 1.2e-4 | 2.7e-5 |
| J1605-1734, 744-844 | 0.034 % | 2.8e-5 | 1.2e-5 |
| J1605-1734, 844-944 | 0.047 % | 1.5e-4 | 1.6e-5 |
| 3C 286 on H, 544-644 | 1.15 % | 3.1e-4 | 2.0e-4 |

- **J1605-1734.** The arms agree on Q and U to 2.6e-4 of I or better, well inside
  the limit on p. The frozen χ limit could not be met at this p, as on D's
  J1609+2641.
- **3C 286.** Its p in the bin average is only 1.2 % at the bottom of the band
  (2.8 % on D, 9.8 % in the model). The same ΔQU at D's p would read 0.32° and
  pass. That p is low in both tools, so it is not part of this comparison. Still,
  ΔQU is seven times D's (3.1e-4 against 4.4e-5), and why is not known. H's tables
  can say whether the gain differences produce it.

A gate frozen today should put the limit on ΔQU / I, not on χ, where p is small.
That is a change of protocol for the next gate, not for this one.

## 6. The compact-source rows

On S band, where these rows are met, the scatter between two imagers is a fixed
fraction of the noise: 0.08-0.27σ in every signal-to-noise bin (`misses.json`).
As a fraction of the flux it falls from about 1 % at 10-15σ to 0.1 % above 100σ.
E2-N gave 0.26σ, and 0.94 % for WSClean against itself
([gate3c-attrib.md](gate3c-attrib.md)).

- **3c, 1.23 %.** Both imagers read the same data here. 0.15-0.26σ gives 1.23 %
  when the typical source is at 12-21σ, which is likely for 398 sources above
  10σ. H's list of sources is not archived, so this is not shown.
- **Target, 2.13 %.** Here the calibration differs too, and the noise does: snelkat's
  is 0.952 times the oracle's (1.000 and 1.001 on S band). The composites of section 4
  are the obvious candidate and nothing here tests it. The list of sources would
  show whether the extra scatter is like noise, or grows with flux, or with distance
  from the centre.

## 7. The one cell in 2b

The 11 eps limit came from the largest error in about 352,000 cells of a shorter
chain, 10.3 eps ([dfio-formats.md](dfio-formats.md)). H compared 17,000 times as
many. S0 and S1 reached 8.45 and 10.41 eps. One cell at 11.44 fits the tail of
CASA's single-precision arithmetic, but the cell was not recorded, so that is not
shown. It has no effect on an image. I would not spend a run on it.

**D's miss in the same row is not of this kind, and #530 does not list it**: 1.16e9 of
4.01e9 cells over, up to 29.5 eps, "not diagnosed". The earlier suggestion that two
time slots cause it does not hold by itself, because H has two slots as well and
one cell over. With D's tables it can be tried on made-up data.

## 8. Gate 4

It has no pass bar and D's was read. CARACal's calibration on D is measured again by
row C of [caracal-rows-605.md](caracal-rows-605.md). A second block adds little for
a day of nash. Recommendation: drop H's arm.

## 9. What is still needed

`fetch530.sh` collects it on nash. It reads only, and copies no visibilities, flags
or images. It lists what is missing instead of stopping.

| From `uhf-gate-20261126/{D,H}/R/` | For |
| --- | --- |
| `rang-run/calibrate/` (or `rang-run-moved/`): K, G, B, Gsec, F, Gpol, Kcross, Xf, Df, `summary.json` | sections 4, 5 and 7 |
| `casa/tables/`: K, G, B, Gsec, Gapp, F, Gpol, Kcross, Xf, Df | sections 4 and 5 |
| `g3c.json`, `row-target.json` | section 6 |
| `*applycal*.json` | section 7 |
| listed only: whether the images in `H/R/oracle-c3` and `H/oracle/R/oracle-c3` still exist | WSClean against itself on H, section 6 |

If the tables are gone, sections 4 and 5 stay "inferred" and the issue can close on
this note: H's run and its checks took more than four days on nash, and no result
depends on them.

## 10. Reading rule for the fetched tables

Written 2026-12-27 after the archive arrived (sha256 `1a7778c8…a08a`) and before any
number in it was read; only file names, JSON keys and the lengths of the lists had
been looked at. The gate's own rows were known, so this is still post hoc. No row is
rescored.

**How the difference is made.** The snelkat arm's corrected data are
`J_s⁻¹ D J_s⁻ᴴ`, CASA's are `J_c⁻¹ D J_c⁻ᴴ`. To first order the difference needs no
visibility: take the sky CASA reads, corrupt it with CASA's tables, correct it with
snelkat's, and compare. The flags of the data are not in the archive, only the
tables' own.

**A. 3C 286 at 544-644 MHz.** Sky: CASA's I, p and χ per bin. Scans 2 and 12, the
gate's table chain, cell averages as the gate's.

- **Shown** when the predicted Δ(Q + iU)/I, as a complex number, is within 25 % of the
  read one, **and** the same script on D gives at most 1e-4 in that bin (read 4.4e-5).
- **Partly** when the prediction covers 50 % or more of the read vector along its
  direction. Otherwise **the tables do not explain it**.
- If shown or partly: swap one table at a time (Kcross and Xf also as a pair). A table
  carries the difference when it alone gives 70 % or more of the prediction. Then the
  same by channel: with a B solution in both arms, and without.
- The other bins, and the secondary, are printed beside their read values. The
  secondary's I at 944-1044 MHz is **shown** when the prediction is within 0.5 points
  of +2.91 % and falls below 1 % without the channels that lack a B solution.

**B. The target's compact scatter.** The snelkat image is the same in both rows, so the
ratio of the two lists, source by source, is WSClean on snelkat's calibration over
WSClean on CASA's.

1. *Kind.* Robust scatter of that paired ratio by S/N, by radius and by sub-band.
   Additive, like noise, when the scatter in units of the noise changes by less than a
   factor of 1.5 across the S/N bins from 10 to 100. Proportional to flux when the
   fractional scatter does.
2. *Size.* The oracle's noise is 1/0.952 of snelkat's. If that is extra noise of its
   own, the paired scatter is about 0.31 of the oracle's σ. Agreement within a factor
   of 1.3 counts as consistent, not as shown.
3. *Cause.* Predict each source's error from the tables: the gain ratio on every
   baseline, time and channel, times the sky of the source list, summed back at each
   source. **Shown** when prediction and reading correlate at 0.7 or more in flux
   units and removing the prediction halves the paired scatter. **Inferred** when the
   predicted scatter is within a factor of 1.5 of the read one with a correlation of
   0.3 to 0.7. Otherwise **not explained by the tables**.

The 3c row is **shown** noise-like when its own list passes the test of step 1.

**C. K and the composites** (inferred from D so far).

- K: **shown** when K plus the slope of B's phase agrees between the arms to 0.0025 ns
  in the median, at least four times better than K alone.
- fcal composite: **shown** when the script reproduces the gate's median and p95
  within 5 %, the mean of snelkat's two B scans lowers the median by half or more on the
  channels with a B solution, and those channels alone lower the p95 by half or more.
- gcal composite: **shown** when, on channels with a B solution, the median over the
  seven scans before the first 1934-638 scan is at least 1.5 times that over the
  scans between the two.

**D. S0.** The archive holds D and H, both UHF; S0's run root is deleted. Nothing in it
can explain S0's excess, so that row is not tried and stays open.

The work stops after these reads. Whatever they leave goes to `docs/limits.md`.

## 11. What the tables say

Scripts: `tables530.py` (part A), `reads530.py` (parts B and C), `target530.py` (B,
step 3), with their JSON. Read 2026-12-27 on the cloud container, tables and source
lists only. "Post hoc" marks what the rule did not foresee.

### One fault of the oracle behind two rows

B has no solution at 925-962 MHz, so both tools fill those channels from the edges.
**At 961.6-962.5 MHz CASA's B is turned by 179.5° on every antenna that has a
solution there; snelkat's continues the channels above within about 1°.** D has the same
([uhf-3b-diag.md](uhf-3b-diag.md) section 3), consistent with CASA changing the reference antenna
where m022 has no solution; not traced in its source. Each antenna is filled from its own
edge, so in the gap the baselines no longer agree. If snelkat's gains are the right
ones, CASA's data keep 47 % of a source's flux at 936-940 MHz and 7 % at 948-956 MHz
(post hoc). Two rows of H carry the mark:

- **Secondary, I +2.91 % at 944-1044 MHz.** By the rule: **not shown**. The rule takes CASA's
  gains as the truth, and in the gap they are not. With snelkat's as the truth
  the sign is right, and the size needs 3.5 % of the bin's unflagged cells in the gap.
- **Target, compact scatter 2.13 %.** snelkat's image and WSClean's on snelkat's
  calibration agree in every sub-band. The oracle differs from them in one: at 952-1020 MHz its
  sources scatter by 47 µJy, against 8-19 µJy in the other seven, and its 34 sources above
  100σ are 2.6 % too faint, while they are 0.3 % too faint to 0.9 % too bright in the others. That needs a gap
  weight of 3.7 %, close to the secondary's. On D the same sub-band is normal
  (10 µJy, 0.1 %).

Left out of the ratio, that sub-band takes the scatter from 2.13 to 1.67 % (397
sources), or from 1.97 to 1.49 % for the 358 sources that are in both lists. No other sub-band
lowers it.

**Why this is inferred and not shown.** The weights of 3.5 and 3.7 % are fitted: the flags of the data
are not in the archive. The rule's test, source by source, fails: predicted and read
errors do not correlate (rank correlation 0.01 in that sub-band). Interference in the unflagged
gap cells would also differ between the arms and is not in the prediction. **Nothing here
points at snelkat's calibration.**

### Part B by the rule

- **Kind: additive.** The paired scatter is 0.36-0.45σ in every S/N bin from 10 to 100, a
  factor of 1.25. The 3c row's own list gives 0.22-0.34σ, a factor of 1.49 against the
  limit of 1.5, so it passes narrowly.
- **Size: consistent.** In the unit of the rule the paired scatter is about 0.29σ, against 0.31σ
  expected from the oracle's extra noise.
- **Cause: not explained by the tables source by source**, as above.
- The mean offset (post hoc): the tables make the oracle's sources 0.95 % brighter in the lowest sub-band
  and 0.94 % is read. Between 612 and 952 MHz they give 0.65-0.78 %, and 0.31-0.69 % is read.
- One source of the oracle's list has 0.995 Jy at 952-1020 MHz, where the others say
  0.09 mJy: a failed fit in the scorer. The robust scatter is not affected.

### 3C 286 at 544-644 MHz

In 1e-4 of I, (ΔQ, ΔU):

| | H | D |
| --- | --- | --- |
| Read | (−3.07, −0.45) | (−0.12, −0.43) |
| Predicted, all channels the tables leave | (+3.83, +1.17) | (−0.10, −3.48) |
| Predicted, channels with a B solution | (−2.01, −1.11) | (−1.20, −1.42) |

- **By the rule: not shown.** With all channels the prediction fails, and D's control is above
  1e-4 either way. With a B solution only, 69 % of the read difference is covered (miss 40 %).
- The first line of the prediction is unfair (post hoc): the data are flagged in most
  gap channels (34 % of the bin is unflagged, against 98 % by the tables alone).
- The part that is predicted comes from K, G, B and Gpol together (72 %; G alone 82 %).
  Kcross with Xf, and Df, give nothing. So it is the X against Y amplitude, not the
  polarisation solves.
- The prediction changes from about 0 at 580-600 MHz to −4.5e-4 in Q at 608-635 MHz, so which
  channels the data keep decides the rest. The polarisation assumed for 3C 286 does
  not matter (0 to 9.8 % gives the same to 3e-6).
- **The method works where the source is unpolarised.** On the secondary, with a B solution, it
  gives the read ΔQU of H's first three bins within 8-9 %, and I within 0.01 points; in the
  fourth it covers 63 % of ΔQU. The χ rows of section 5 are therefore the gain tables, **shown**
  for three bins of four (post hoc).

### Part C

| | H | D | Rule |
| --- | --- | --- | --- |
| K, median difference | 0.0119 ns | 0.0129 ns | |
| K plus the slope of B | 0.0006 ns | 0.0005 ns | ≤ 0.0025: **shown** |
| fcal composite, median and p95 | 5.32e-3, 0.0913 | 6.00e-3, 0.0611 | gate on H 5.07e-3, 0.0929: reproduced to 4.9 % and 1.8 % |
| same, channels with a B solution | 4.40e-3, 0.0149 | 4.93e-3, 0.0185 | p95 down by more than half: **shown** |
| same, mean of B's two scans | 1.82e-3, 0.0108 | 1.89e-3, 0.0104 | median down by more than half: **shown** |
| gcal composite, median, B solution | 5.08e-3 | 2.25e-3 | |
| same, scans before 1934-638 over between | 4.5e-3 / 5.2e-3 | – | 0.9, needs 1.5: **refuted** |

Section 4's reason for H's worse gain-calibrator median is wrong: the seven early scans
are no worse, and averaging B changes little. The difference sits in F (post hoc):
snelkat's gain power on the gain calibrator is 0.2-1.1 % above CASA's and changes from scan to scan,
against 0.26 % on 1934-638; on D it is 0.0-0.3 %. The same lost coherence would do that, because F
is averaged over the band, but no table can test it.

### S0

Not tried, as the rule says. Up to 1.3 % stays unexplained.

### What stays open

Nothing more can be had from the tables. Open: what makes the H target's errors source by
source, about a third of 3C 286's Q/U difference on H, the median of H's gain-calibrator composite, the rest
of S0's flux excess, and the one cell in 2b. The count of unflagged cells per channel on H would
turn the two "inferred" rows into shown or refuted ones. No snelkat result depends on
it. **Proposal: close #530**, with the open part in [limits.md](../docs/limits.md).
