# Six faults that can give wrong results (0.9.0)

2027-01-02, cloud. Issues #715 and #724 have code on this branch. #729 and #615 have a
plan and evidence. #690 is not here. Everything measured here is simulated, except section 5,
which reads archived results. Nothing ran on nash or glacier.

| Issue | Root cause | State |
| --- | --- | --- |
| #739 wrong delays on uneven channels, or from one channel | known, shown | own change, with #771 |
| #715 FLAG_ROW ignored by the flagger | known, shown | fixed but for the A step, which waits for the 0.8.0 tag |
| #724 sources too faint without a mask | known (see the issue) | warning added, default unchanged |
| #729 repeat lost cycles by default | not a fault; a default to test | plan below, needs the owner's yes |
| #615 3C 286 bright at the bottom of UHF | **not known**; three candidates excluded | evidence below |
| #690 interrupted writes | known | on its own branch |

## 1. Delays on uneven channels (#739)

Not in this change. The search for a delay takes its channel width from the first two frequencies and places the data by channel
number. The repair belongs with that of the search itself (#771), and follows as one change with its own note.

## 2. Rows flagged only in FLAG_ROW (#715)

**Cause.** The flagger read FLAG alone. A row flagged only in FLAG_ROW was used as good data. That
also changes the statistics for the good rows beside it.

**Measured.** Every fifth dump noisy and flagged only in FLAG_ROW. With the default strategy the
flagger flagged 100 % of the good rows; with those dumps left out it flags 0.6 %. A small test
strategy went the other way, 0 % against 57 %.

**Fix.** A row flagged in FLAG_ROW counts as flagged in every read of the flagger and of
`flag.residual`. `snel apply` counts such a row as flagged in its summary. What it writes is
unchanged: CASA `applycal` does not read FLAG_ROW either (`c4b-apply-ms.md`), and a reader of both
columns still leaves the row out. Tests: `tests/test_flag_row_715.py`.

**Resuming.** 0.9.0 marks finished flag stages of older versions stale, with calibrate where `flag.residual` is on and apply where
`target_flag` has a strategy (`core_config.BEHAVIOUR_CHANGES`).

A command that leaves a stage out starts from what that stage left. What is out of date follows from
the recorded run, whatever the command asks for (`core_pipeline._outdated`): a stage is out of date when
a release since changed its outputs, judged by the settings that made it, or those of a stage it starts
from. So after `snel flag` alone, `snel image` is refused until calibrate and apply have run again. The
message names the stages to run, in order. They are not run unasked, since that restores flags and
replaces products that the user did not name; `--keep-stale-code` goes on with the old products. Where
only an earlier stage ran again, without a new release, there is a warning and no refusal. A stage made
by 0.7.0 or before has no record of its settings; those of the current configuration are used. The
tables of earlier releases follow the same rule. Releases up to 0.8.0 check only the stages that are asked for.

**What the rule misses (#773).** The state keeps one record per stage, that of its last run. When a record is
replaced, what an older product was made from is lost. Codex found three ways to image old CORRECTED_DATA with
only a warning: calibrate runs again with `flag.residual` now off, and apply does not; calibrate and apply ran
in 0.9.0 on old flags with `--keep-stale-code`, and then flag alone runs again; apply fails, and its record is
replaced. Also, for a run of 0.7.0 or before, a change of the configuration since can hide an old stage or
refuse a good one. In all of these, running every stage from flag on gives the right result. The summary of the flag stage counts the rows
of FLAG_ROW too. An apply made by 0.8.0 whose flags and data did not change keeps its summary, in which
those rows are not counted: only these two numbers differ, and running apply again would make every
image stale.

**Still to do after the 0.8.0 tag.** `flag_corrected` and `FlagAhead`, the flagger of the A step in
`cal_chain.py`, still read FLAG alone. That file is reserved for the release; the patch is ready.
The notebook and campaign helpers that call `core_flag.flag_rows` themselves still pass FLAG alone.

## 3. CLEAN that fits the noise (#724)

**Cause** (from the issue). `-auto-threshold` follows the noise of the residual. CLEAN without a
mask lowers that noise by fitting it, so the threshold falls too. The components on noise take flux
from every source.

**The sign.** The ratio of the residual's MAD noise to the noise of the visibilities. That noise
comes from half differences of the correlations, `(XX − YY)/2` and `(XY − YX)/2`, measured while
the data are read. Each holds the noise plus any polarised or miscalibrated signal, so each is an
upper limit, and the lower one is used. A correlation of weight w_c has variance K/w_c, and each
difference gives K for its channel. Stokes I has weight w = 4 min(w_XX, w_YY), so its variance times
w is `v = K (1 + min/max)` of the two weights: 2 K for equal ones, K for very unequal ones. The two
weights are not kept, so a cell takes the mean of v over the visibilities of its channel with the
same w (bins of a quarter of a power of two). With gridding weights W the image noise is
`σ² = ½ Σ W² v/w / (Σ W)²`. It needs no extra image.

**Measured.** Simulated MeerKAT, 1° field, half of the baselines flagged, 50 sources of 10 mJy
to 1 Jy, the 25 brightest read. The loss is against a masked image of the same data, for sources at 10 to 60 times the
noise. The limit of 0.7 was chosen on seeds 1 to 3; seeds 4 and 5, below, were made afterwards.

| Data | Residual / noise | Loss / noise | Flux ratio |
| --- | --- | --- | --- |
| 4 s, 1 channel | 0.33, 0.42 | 2.3, 1.9 | 0.94, 0.95 |
| 4 s, 4 channels (3 MHz) | 0.21, 0.24 | 3.3, 2.4 | 0.93, 0.92 |
| 4 s, 16 channels (13 MHz) | 0.29, 0.28 | 2.7, 2.3 | 0.94, 0.93 |
| 4 s, 32 channels (27 MHz) | 0.47, 0.48 | 1.7, 1.7 | 0.96, 0.93 |
| 4 s, 64 channels (54 MHz) | 0.68, 0.67 | 1.4, 1.0 | 0.97, 0.96 |
| 4 s, 128 channels (107 MHz) | 0.83, 0.82 | 0.8, 0.4 | 0.98, 0.99 |
| 4 min, 4 channels | 0.26, 0.25 | 2.8, 3.1 | 0.93, 0.90 |
| 4 min, 32 channels | 0.76, 0.75 | 1.2, 1.0 | 0.97, 0.97 |

The noise agreed with that of a Stokes Q image within 3 % in all 16. Below 0.7 the loss was at least
1.0 times the noise, above it at most 1.2. On seeds 1 to 3 a full band gave 0.93 to 0.99, and one
channel over 4 h gave 0.96. The warning of #678 was silent in all of these.

**What snelclean does now.** It warns below 0.7, for Stokes I without a mask. The report has
`visibility_noise` and `residual_over_noise`, for a single image and for each output channel, and a line cube names the
planes from them. Averaged channels count by their weights in each row, so a flagged one takes no part. The cross
hands are scaled by their own weights, and left out without any. A visibility with a non-finite weight takes no
part, as in the image. With `-join-channels` the two values are those of the joined loop. Images do not change.
Tests: `tests/test_clean_bias_724.py`.

**Limits.**

- Simulated only. Real data have signal in both differences; that raises the noise estimate and can
  give a false warning. How often is not known. Cross hands whose weights are wrong relative to the
  parallel hands could hide a warning.
- The estimate assumes that visibilities of the same w have the same mix of hand weight ratios all over
  the uv plane. Where that mix changes with the uv density, uniform and Briggs weighting make the noise
  estimate wrong: with 512 dense cells at weights (1, 1) and 128 sparse ones at (1, 256) it is 33 % too
  high, which gives a false warning (0.65 for a true 0.86). The opposite case can hide one. Natural
  weighting avoids this, except for a small error from sharing one value between weights within a quarter of a
  power of two: 0.695 for a true 0.707 in Codex's worst example. Neither was measured on real data.
- The loss grows smoothly, so 0.7 is a choice. Above it sources can still be 2 to 3 % low.
- Pixels too large for the beam keep the residual noise up (6″ pixels: 0.87 where 3″ gave 0.32).
  Whether sources are still too faint there was not measured.
- Not measured for several polarisations at once, or with `-doppler-factors`.

## 4. Repeating lost cycles by default (#729): plan, not frozen, no run

A new default needs the owner's yes, and this run comes before that question.

**The check as sketched in the issue could fail for the wrong reason.** It compares images without a
floor with a reference that has one. Without a floor, CLEAN loses 2 to 4 times the noise (#724). The
frozen limit is the larger of 3 % and 3 times the residual noise of the reference, so #724 can use it
up before the repeat does anything. Proposed change: judge against a reference made the same way.

- **Data.** The two selfcals of `repeat-lost-678.md` again (1.3 h; the calibrated data were deleted).
- **Cuts.** 12 new ones, 6 per band. Channels nearest 2/8, 4/8 and 6/8 of the band, where the first
  test used odd eighths; at 1/3 of the track one integration, at 2/3 of it 2 minutes. The other
  definitions stay as in amendment 4.
- **Arms.** Default route and `-fast-subminor -mgain 0.95`, each `off` and `on`, no mask, no floor.
- **Reference.** `-mgain 0.075 -nmiter 200 -no-fast-subminor`, no mask, no floor. Dropped if a cycle
  is over its limit, or with fewer than five islands. The reference with a floor and an image with
  `-auto-mask 5` are reported and decide nothing.
- **Full band.** UHF and L without a mask, both arms, `off` and `on`.
- **Rule.** Where `off` has no cycle over its limit, `on` has the same bytes. Elsewhere each of the five
  brightest sources is within 3 % of the reference or 3 times its residual noise, and `on` is nowhere
  worse than `off`. One failure fails. Fewer than 8 cuts kept, or 3 `off` images over the limit: not tested.
- **Cost.** 2.5 to 3 h on nash at 16 slots, 300 GB at the peak.
- **Still to write.** The harness has the old cuts as constants and no arm without a floor.

Even a pass leaves those images too faint by #724. For such data the advice stays: use a mask.

## 5. 3C 286 at the bottom of UHF (#615): cause not known

**New evidence, from our own archive.** The UHF and L-band gates measured 3C 286 on a 1934-638 scale,
in three observations. They were read for parity with CASA; nobody compared them with the
flux standard. Stokes I over Perley-Butler 2017, averaged over each bin:

| MHz | reporter's blocks, corrected | 1752418159 | 1726220298 |
| --- | --- | --- | --- |
| 544-644 | 1.09, 1.09 | 1.070 | 1.092 |
| 644-744 | 1.07 to 1.09 | 1.071 | 1.091 |
| 744-844 | 1.05, 1.05 | 1.052 | 1.069 |
| 844-944 | 1.03 to 1.04 | 1.046 | 1.058 |
| 944-1044 | 1.02, 1.02 | 1.013 | 1.023 |

L band (1735268787): 1.028, 1.037, 1.022, 1.017, 1.014, 0.999 and 1.013 from 1050 to 1625 MHz.
Source: `I_rang` and `I_casa` in `results/uhf-gate/D-rows/rows.json`,
`results/uhf-gate/H-rows/serial-R_rows.json` and `results/e2n/score/rows.json`. The standard is averaged
evenly over a bin. Flags can shift a value by up to 3 % at worst.

**What this excludes.**

- *Our solver.* CASA gives the same values within 0.5 % in every bin.
- *The sources around 1934-638.* Both UHF blocks used the field model with 7,779 components.
- *One bad observation.* Our two UHF blocks and the reporter's agree within about 2 %. The issue does not
  name the reporter's blocks, so ours may be among them.

**What is left.** The ratio falls smoothly with frequency and joins the L-band values. That fits a
difference between the two flux standards, 1934-638 (Reynolds) and Perley-Butler 2017. The SARAO report
quoted in #615 finds about 7 % at UHF. An effect of the telescope common to all blocks would look the
same, so this is the likely cause and not a proven one. snelkat has nothing to correct until it is known.

**What would decide it.** A second source on the Perley-Butler 2017 scale, such as 3C 138, in a UHF block
that also has 1934-638. The same excess points to the 1934-638 scale. None points to 3C 286 or its data.

## 6. Proposed changelog text for 0.9.0

- **The flagger** treats a row flagged only in FLAG_ROW as flagged, and `snel apply` counts it so (#715).
- **Resuming** a run of an older version runs flag again, and what follows it (#715). A command that
  starts from a stage that a later release put out of date, directly or through an earlier stage, and
  leaves that stage out, is refused.
- **SnelClean** warns when CLEAN without a mask fitted the noise, which makes sources too faint (#724).
