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
| R0, U5, U15, each in I and V | nash | shared, six runs of one slot, 5 GB each | about 1.6 h together, 9.5 slot-hours | 11 GB, temporary |
| DI and DD: solves, prediction, snapshots, pulses | glacier | shared | about 2 h | 20 GB |
| Scoring | either | shared, one slot | 0.2 h | none |

No exclusive time. The nash figure comes from #228's run (5,655 s for one arm); the glacier figure is an estimate
from DD16's logs. **To write:** one driver. It applies the uv cut in memory, so no MS is copied on nash. It
takes the gain-corrupted sum from DD16's code.

**To check first:** that `sub.ms` and DD16's run root (`20261129-dd16`) are still on glacier. Without them the DD
arms cannot run, and the issue is answered for R0, U5 and U15 only.

**Not covered:** DDFacet, which the issue names as a comparator. It is installed on neither host and belongs to #396.

## 6. Good enough for v0.8.0

The floor and the noise of today's default, both measured; each proposed cause read by section 4; `docs/limits.md`
says how far above the noise a light curve is and what helps. #229 then closes, whatever the sign.

**New work, not part of this:** an option that subtracts a DD model (`snel` has the solver as a library only), a uv
cut option for `snel lightcurve`, and a printed noise reference beside every curve. Each needs its own go-ahead.
