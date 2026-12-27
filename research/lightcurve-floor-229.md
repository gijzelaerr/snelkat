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
  0.282 mJy, about ten times the thermal noise in both. If a snapshot's excess fell by the same share, the ratio of
  section 4 would be 0.65.

## 2. Data and arms

| Arm | Data, host | Residual |
|---|---|---|
| **R0** | #228's MS and final model, `~/rang-data/outputs/20261222-batch/eso137-l/defaults/` on nash; 512 channels, 450 integrations of 8 s | today's: corrected data minus the model |
| **U5**, **U15** | same | as R0, without visibilities below 500 or 1,500 wavelengths |
| **DI** | DD16's `sub.ms` and M12 model on glacier (`D:/rang/outputs/`); 64 channels, the same 450 integrations | one gain for the whole field, DD16's arm DI |
| **DD** | same | DD16's arm R: four directions, 32 s solutions; the sum of the facet models, each with its own gains, is subtracted |

- DI and DD use the same model, data and flags. They are compared with each other only, never with R0: another
  model, another bandwidth.
- **The noise T is measured, not assumed.** On nash, from Stokes V snapshots of the same residual (`--stokes V`): T is
  the robust rms of (V[k+1] - V[k]) / √2 over neighbouring integrations of one scan. The difference removes
  leaked sources that stay put. `sub.ms` holds XX and YY only, so V does not exist there. For DI and DD, T is the
  robust rms of half the difference between the snapshots of the odd and of the even channels. The sky nearly
  cancels in it (channels 0.42 MHz apart) and the noise does not. Both estimates are made for R0 and reported.
- Snapshots are 1024² pixels of 4", unit weights, `--candidates 5`.

## 3. Measures

- σ: the median over snapshots of the Stokes I robust rms. **Excess** E = √(σ² - T²), per arm.
- Candidates at 5σ and above, positive and negative, against the counts in the images that give T.
- For the attribution, not gated: E after subtracting each pixel's mean over the hour (what is constant), and
  the correlation between neighbours.
- **A pulse must survive the DD solve.** Ten pulses of 10σ, one integration long, at empty positions with a frozen seed, are
  added to `sub.ms`'s data before both solves. They are read from a second pass, not from the pass that gives E.
- Oracle: three snapshots of the DD residual against WSClean 3.7 `-intervals-out`, within ts-p1's T1 tolerance.

## 4. Reading (frozen)

**Void, not null:** T above σ by more than 5 % in any arm; the two estimates of T for R0 more than 15 % apart; the oracle check fails; or DD16's
stored residual image is not reproduced to 1e-5 of its peak.

1. E(R0) ≤ 0.5 T: the floor is already mostly noise. The issue closes on R0 alone and DD is reported.
2. Otherwise, for U5 and U15 against R0 and for DD against DI, the ratio of the excesses decides: ≤ 0.5
   **accounts for the floor**; 0.5 to 0.8 **contributes**; above 0.8 **null**.
3. A uv cut is worth advising only if σ itself also falls by 10 % or more, since it costs noise.
4. DD is worth advising only if the pulses keep 0.95 to 1.05 of their flux (median) relative to DI.

**Kill rule.** All three arms null: the proposal of #229 is refuted on this field, the cause is recorded as
unknown, and the issue closes with the measured floor in `docs/limits.md`. No further arm is added.

## 5. Cost

| Step | Host | Hold | Time | Disk |
|---|---|---|---:|---:|
| R0, U5, U15, in one pass over the MS | nash | shared, one slot, 8 GB booked | 3 to 4 h (measured 14 s of gridding per integration on one core here) | 6 GB, kept until #233 has read them |
| DI and DD: snapshots; then four solves for the pulses | glacier | shared, DD16's booking | about 2 h | 4 GB, and a copy of `sub.ms` for WSClean |
| Scoring | either | shared, one slot | 0.2 h | none |

No exclusive time. The nash figure adds that to #228's run (5,655 s, reading and prediction included); the glacier figure is an estimate
from DD16's logs. The script is [floor.py](results/lightcurve-floor-229/floor.py); it opens the nash MS for reading only.

**To check first:** that `sub.ms` and DD16's run root (`20261129-dd16`) are still on glacier. Without them the DD
arms cannot run, and the issue is answered for R0, U5 and U15 only.

**Not covered:** DDFacet, which the issue names as a comparator. It is installed on neither host and belongs to #396.

## 6. Good enough for v0.8.0

The floor and the noise of today's default, both measured; each proposed cause read by section 4; `docs/limits.md`
says how far above the noise a light curve is and what helps. #229 then closes, whatever the sign.

**New work, not part of this:** an option that subtracts a DD model (`snel` has the solver as a library only), a uv
cut option for `snel lightcurve`, and a printed noise reference beside every curve. Each needs its own go-ahead.

## 7. Commands

```bash
F=research/results/lightcurve-floor-229/floor.py
D=~/rang-data/outputs/20261222-batch/eso137-l/defaults; I=$D/eso137-lband-B.ms.snel-run/selfcal/ESO137-001/final/image
python $F nash $D/eso137-lband-B.ms --field ESO137-001 --model $I --channels-out M --out OUT/nash   # nash
python $F dd D:/rang/outputs/20261129-dd16 --out OUT/dd                                             # glacier
python $F dd D:/rang/outputs/20261129-dd16 --pulses --out OUT/pulses
python $F oracle-write D:/rang/outputs/20261129-dd16 COPY.ms                                        # a copy of sub.ms
python $F oracle-read D:/rang/outputs/20261129-dd16 K10-image.fits:10 K225-image.fits:225 K440-image.fits:440 --out OUT/oracle
python $F score --nash OUT/nash --dd OUT/dd --pulses OUT/pulses --oracle OUT/oracle --out OUT/score
```

`M` is the final image's `-channels-out`. WSClean, for K = 10, 225 and 440: `-interval K K+1 -size 1024 1024 -scale 4asec -weight natural
-pol I -gridder wgridder -wgridder-accuracy 1e-6 -no-min-grid-resolution -niter 0 -data-column DATA`. Set `RAYON_NUM_THREADS`,
`OMP_NUM_THREADS` and `OPENBLAS_NUM_THREADS` to the slots booked. Exit status 2 is void.

Tested on simulated data (`tests/test_lightcurve_floor_229.py`): both noise estimates give the scatter of a noise-only field and do not follow a sky
that is added to it; the snapshots are `snel lightcurve`'s; four facets with known gains go through the DI and DD arms, the solves and the pulses. The real inputs were not
seen, and WSClean's part has not been run.

## Amendment 1 (2026-12-27, before any reading, from writing the script)

1. **Channel noise.** The first version took the difference of odd and even channels. At the snapshot's edge a source turns by up to 0.1 turn between DD16's
   channels, so a first difference keeps part of it. The script uses the second difference of three neighbouring channels, scaled to
   the full data's noise. It cancels the sky to second order. With nash's channels of 1.67 MHz, it still
   keeps some of the sky far from the centre.
2. **Void rule for R0.** For that reason T from channels may lie above T from Stokes V on nash. Only the other direction is void now: T from channels below 0.85 of
   T from Stokes V, because then Stokes V holds more than noise.
3. **For DI and DD, T is an upper limit** in the same way, so their excess is slightly too low, in both arms alike.
4. **Pulses.** Both arms are solved again without the pulses as well, so that a changed solver version cannot pass for a loss of flux.
5. **WSClean check.** Samples beyond the snapshot's grid are left out on both sides ([ts-p1.md](ts-p1.md), 9.1). They stay in the measured arms.
