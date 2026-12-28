# Why light curves scatter more than the noise (#229)

2026-12-27, cloud. **Plan, frozen by this commit before any reading.** Nothing here has run. No default changes.

## 1. Question

`snel lightcurve` forms its curves from the data minus the self-calibration model. On ESO 137-006 the scatter is
far above the thermal noise. #229 blames model incompleteness and proposes to form the residual with
direction-dependent (DD) gains. Is that the cause, and does it repair the floor?

**What is known already** (so the readings below are not blind):

- The issue's figures (1.316 mJy, 14,220 positive against 272 negative candidates) were taken with the MS
  weights. With unit weights, the default since 0.5.0, the same data give 0.953 mJy and 3,144 against 4,661
  ([ts-p3.md](ts-p3.md) section 9.5). The one-sided excess is gone; the floor is not.
- The issue's 0.08 mJy thermal noise was assumed, never measured on these snapshots.
- Injected sources come back to 1e-8 of the scatter, so the light-curve arithmetic is not the cause.
- With today's defaults (#228's development run, another reduction of the same field) the scatter at empty positions is 0.414 mJy.
  Neighbouring integrations correlate at 0.67. The cause is not known.
- In DD16 ([dd16-real.md](dd16-real.md)) DD gains lowered the off-axis residual of the one-hour image from 0.433 to
  0.282 mJy. That is another scan (2) than the one here (10), and an image, not a light curve.

**What this plan answers, and what not.** It measures the noise and the floor, and tests one cheap cause, the short baselines. **It does
not test DD gains.** That needs a DD model of this same scan, which does not exist. Whatever comes out here
neither confirms nor refutes the DD half of #229.

## 2. Data and arms

| Arm | Data, on nash | Residual |
|---|---|---|
| **R0** | #228's MS and final model, `~/rang-data/outputs/20261222-batch/eso137-l/defaults/`; 512 channels, 450 integrations of 8 s (scan 10) | today's: corrected data minus the model |
| **U5**, **U15** | same | as R0, without visibilities below 500 or 1,500 wavelengths |

Snapshots are 1024² pixels of 4", unit weights, `--candidates 5`. A sample is used only if all four correlations can be, so that Stokes I and V are made of
the same samples. The share of `snel lightcurve`'s own samples that this keeps is reported for each arm, after its uv cut.

## 3. Measures

- **σ is the scatter over time.** For each pixel, the robust rms of its 450 values; σ is the median over the pixels. That is what a light curve at a
  typical position scatters by. A source that stays the same adds nothing to it.
- **The noise T is measured, not assumed:** the same statistic as σ, taken over noise images: V[k] - V[k-1], neighbouring Stokes V snapshots of the
  same residual, scaled to the noise that the samples of Stokes I in integration k give. Each arm has its own, after its own uv cut. The difference removes
  leaked sources that stay put. A second estimate, from the second difference of three neighbouring channels in Stokes I, is reported beside it. It keeps
  some sky far from the centre, so it may lie above T. Both are read at every fourth pixel in x and y.
- An estimate counts only if at least 90 % of all integrations, those without data included, have a finite noise image. Otherwise the arm has no T.
- **Excess** E = √(σ² - T²), per arm.
- Reported, not gated: the rms across each image (which contains the static sky), the correlation between neighbouring integrations, and
  candidates at 5σ and 7σ, positive and negative, beside the counts in the noise images.
- **Oracle:** snapshots K = 10, 225 and 440 of the corrected data, with the MS weights, against WSClean 3.7 on the same MS, which is only
  read. Within 1e-5 of the peak. The model subtraction and the unit weights are not part of this check; the tests cover them.

## 4. Reading (frozen)

**Void, not null:** T above σ by more than 5 % in any arm; the channel estimate below 0.85 of T in any arm, because then Stokes V holds more
than noise; or the oracle fails.

**Undecided, not null:** σ, T, the channel estimate or E is missing or not finite in any arm; or, in any arm, the matching of Stokes I and V leaves less than 90 % of the
samples of the light curve, because then the noise is not that curve's.

1. E(R0) ≤ 0.5 T: the floor is already mostly noise, and no cause has to be found. #229 can close.
2. Otherwise E(U)/E(R0) for each cut: ≤ 0.5 **accounts for the floor**; 0.5 to 0.8 **contributes**; above 0.8 **null**.
3. A cut is worth advising only if σ itself also falls by 10 % or more, since it costs noise.
4. Both cuts null: short baselines are not the cause. The cause stays open, `docs/limits.md` gets the measured floor, and DD
   gains remain untested. Whether #229 then closes as a limit or waits for a DD test is Gijs's decision.

## 5. Cost

| Step | Host | Hold | Time | Disk |
|---|---|---|---:|---:|
| The three arms, in one pass over the MS | nash | shared, one slot, 8 GB booked | 3 to 4 h (measured 14 s of gridding per integration on one core here) | 6 GB, kept until #233 is decided |
| WSClean's three snapshots, and the score | nash | shared, one slot | 0.3 h | under 1 GB |

No exclusive time and no glacier time. The figure adds the measured gridding to #228's run (5,655 s, reading and prediction included).

## 6. Good enough for v0.8.0

The floor and the noise of today's default, both measured, and a yes or no on the uv cut. `docs/limits.md` says how far above the noise a light curve is.

**New work, not part of this:** a DD solve on this scan and the test of DD gains; an option that subtracts a DD model; a uv cut option for `snel
lightcurve`; and a printed noise reference beside every curve. Each needs its own go-ahead.

## 7. Commands

```bash
F=research/results/lightcurve-floor-229/floor.py
D=~/rang-data/outputs/20261222-batch/eso137-l/defaults; I=$D/eso137-lband-B.ms.snel-run/selfcal/ESO137-001/final/image
python $F nash $D/eso137-lband-B.ms --field ESO137-001 --model $I --channels-out M --out OUT/nash
python $F oracle $D/eso137-lband-B.ms W10-image.fits:10 W225-image.fits:225 W440-image.fits:440 --field ESO137-001 --out OUT/oracle
python $F score --nash OUT/nash --oracle OUT/oracle --out OUT/score
```

`M` is the final image's `-channels-out`. WSClean, for K = 10, 225 and 440: `-field ID -interval K K+1 -size 1024 1024 -scale 4asec -weight natural
-pol I -gridder wgridder -wgridder-accuracy 1e-6 -no-min-grid-resolution -niter 0 -data-column CORRECTED_DATA -no-update-model-required
-temp-dir OUT/tmp`. Set `RAYON_NUM_THREADS`, `OMP_NUM_THREADS` and `OPENBLAS_NUM_THREADS` to the slots booked. Exit status 2 is void.

Tested on simulated data (`tests/test_lightcurve_floor_229.py`): both noise estimates give the scatter of a noise-only field and do not follow a sky
that is added to it; a sky that stays the same shows across the image but not in the scatter over time; the snapshots are `snel lightcurve`'s; the oracle passes on our own images and
fails on a shifted one; flags that hit only XX, or thin out every third integration, make no excess; and a missing noise reads "undecided". The real inputs were not seen, and WSClean has not been run.

## Amendment 1 (2026-12-27, before any reading, from writing the script)

The channel estimate uses the second difference of three channels, not the first, because at the snapshot's edge a source turns by up to 0.1 turn
between channels. For the same reason its void rule works in one direction only. (Its other points concerned the DD arms and are gone with them.)

## Amendment 2 (2026-12-27, before any reading, after Codex's review)

1. **The arms DI and DD are taken out**, with their pulses and their oracle. DD16's data are scan 2 and R0 is scan 10, so a null there could not have refuted DD gains
   for R0. DD16's model, gains and residual image are also gone from glacier, so the check against that image cannot be made even after a rebuild.
2. **σ was the rms across each image.** That contains the static sky, which no light curve sees. It is now the scatter over time.
3. **The oracle** compared a DD residual. It now compares R0's own MS with WSClean.
4. **The kill rule** no longer says that the proposal of #229 is refuted.

## Amendment 3 (2026-12-27, before any reading, after Codex's second review)

1. **A missing noise read as null.** One Stokes V image without a value made T, and every ratio, "not a number", and the rule called that null. Section 4 now has "undecided".
2. **Unequal samples made an excess.** Stokes I needs XX and YY, Stokes V needs XY and YX, so a flag on XX alone lowered T and not σ. On noise only, with XX
   flagged on 60 % of the rows, the old script gave an excess of 1.1 T; it is now 0. The flags are now matched (section 2).
3. **The two statistics differed.** σ was a scatter over time and T a median of rms values across images, which disagree when the sampling changes from one integration to the
   next. With a tenth of the rows in every third integration, T came out 57 % above σ. T is now the same scatter over time, scaled to each integration's own samples; it is within 3 %.
4. The Stokes V check holds for every arm, not only R0. The oracle no longer passes when one of its three differences is not a number.

The three arms need about 0.7 GB more memory for the noise images, within the 8 GB booked, and no more disk.

## Amendment 4 (2026-12-27, before any reading, after Codex's third review)

Both limits stay at 90 %. The wording now says what each is a share of, and the script follows it.

1. **The share of samples kept was R0's in every arm.** A cut can lose more than the whole: 91 % kept overall with 88.75 % in U15 gave a recommendation. Each arm now counts its
   own samples, after its uv cut.
2. **The noise images were counted over the integrations with data,** not over all: 389 of 450 passed, as 93 % of 420. They are now counted over all.
