# The default time interpolation across flagged solutions (issue #93): protocol

2026-12-27, cloud. Frozen before the script is written; later changes are dated and labelled.

## 1. What is known

- `linear` flags the target wherever either bracketing calibrator solution is flagged. That equals
  CASA 6.7.6.14 exactly ([calinterp-edge.md](calinterp-edge.md) O1, [interp-flagged.md](interp-flagged.md)).
- `linearvalid` skips flagged solutions and interpolates between, or holds, the nearest unflagged
  ones. It equals CASA `linear` on the table with the flagged rows deleted (O2).
- On ESO 137-006, `linear` lost 15 of 61 antennas at 60 s solutions and 9 at `inf`.
- The owner kept CASA's default on 2026-12-10 when `nearestvalid` was added. The question stayed
  open because nothing measured **what the kept data are worth**: a gain carried across a longer
  gap has a larger error, and data with a wrong gain can hurt an image more than lost data.

## 2. Simulation (arrays, no MS)

- 61 antennas at the positions of `data/meerkat.itrf.txt` (the first 61), declination -60°,
  hour angle -2.5 to 2.5 h, one channel at 1.284 GHz, target dumps every 60 s.
- Schedule: calibrator scans of 5 min every 25 min, with the target between them. Solutions:
  one per 60 s (5 a scan).
- True G per antenna and hand: a phase random walk, set by its rms over 25 min, plus an amplitude
  walk of a tenth of it in radians. Drifts: **3, 10 and 30°**. Solutions carry the truth at their
  time, with no solve noise.
- Sky: a 1 Jy point source at the phase centre and one of 0.3 Jy, 20' away. Noise per
  visibility: 0 (gain errors alone) and 3 Jy.
- Flagged solutions, both hands: **edge** (15 antennas, chosen at random for each calibrator scan,
  lose the last solution of that scan or the first, half each) and **scan** (9 antennas a scan
  lose all 5 solutions). These are ESO 137-006's two losses.
- Seeds 9301-9305. The tables go through `snel.cal_apply.apply`, the code calibrate and apply use.

Arms: `linear`, `linearvalid`, and `full` (no solution flagged, `linear`), the floor.

## 3. Scores

Naturally weighted dirty images of Stokes I, 128 x 128 pixels of 5" at the phase centre, made by a
direct transform.

- **Kept:** unflagged target visibilities, as a fraction.
- **Error rms:** the rms of the image of (corrected minus true visibility) over the kept data,
  which holds the noise and the gain errors and not the changing beam.
- **Flux:** the centre pixel of the corrected image over that of the true sky with the same flags.

## 4. Frozen rule

The evidence **supports `linearvalid`** if, for both flag patterns and all three drifts:
1. with 3 Jy noise, the median over seeds of its error rms is at most 1.02 times `linear`'s, and at
   most 0.95 times it in at least one case;
2. its flux is within 1 % of `linear`'s.

With no noise, the ratio of error rms is reported, not gated: there `linear` can only win by
throwing data away, and it shows how large the gain error of the kept data is.

If the rule holds for `edge` only, the evidence supports a limit on how far a solution may be
carried. Such an option does not exist and would be a new proposal. A default change is the owner's
decision, and it ends CASA parity for `linear` tables with flags.

## 5. Not covered

Real data, bright sources whose gain errors dominate the image, self-calibration after the apply,
and solutions that are unflagged but wrong.

## 6. Result (2026-12-27, cloud container, simulation; `results/interp-default-93/`)

**The rule passes for `edge` and fails for `scan`, on the flux at the largest drift only.** So the
evidence does not support `linearvalid` as the default; it supports a limit on how far a solution
is carried.

`linearvalid` over `linear`, medians of five seeds; `linearvalid` keeps all the data in every case:

| Flags | Drift | Kept, `linear` | Error rms ratio, 3 Jy noise | Error rms ratio, no noise | Flux change, 3 Jy |
|---|---|---|---|---|---|
| edge | 3° | 0.585 | 0.772 | 0.806 | -0.10 % |
| edge | 10° | 0.587 | 0.770 | 0.874 | -0.20 % |
| edge | 30° | 0.587 | 0.819 | 0.956 | +0.06 % |
| scan | 3° | 0.525 | 0.737 | 1.046 | +0.03 % |
| scan | 10° | 0.521 | 0.734 | 1.098 | -0.03 % |
| scan | 30° | 0.531 | 0.851 | 1.215 | -1.75 % |

- `linear` throws away 41 % (`edge`) and 47 to 48 % (`scan`) of the target data in this setup,
  because one flagged neighbour of 15 or 9 antennas flags all their baselines between two scans.
  With noise, that costs 18 to 27 % in image noise.
- Without noise, the data it throws away after a lost scan are worse than the rest: `linearvalid`'s
  error is 5, 10 and 21 % larger at 3, 10 and 30°. After a lost edge solution it is smaller.
- The flux miss is the coherence loss of carrying a 30° (per 25 min) phase walk across a lost scan,
  50 minutes: -1.8 % against `linear`, limit 1 %. At 3 and 10° the change is at most 0.2 %.
- With no solution flagged (`full`) the flux at 30° is already 4 % low, so a field that drifts so
  much needs self-calibration in either mode.

**Recommendation to the owner:** keep `linear`, which is CASA's behaviour, as the default. Where
the scan-edge loss matters, set `linearvalid` by hand on data whose phases drift 10° or less
between scans. A carry limit (`linearvalid` up to a set time, flagged beyond) would take the gain
of the `edge` case without the miss, and is a separate proposal.
