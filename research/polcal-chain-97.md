# Issue #97: CARACal's polcal strategies 2 and 3 as whole chains, against CASA

Issue #97, v0.8.0, part A. On main `1887024e`, 2026-12-27.
**Status: done; every gated row passes on `poldx` and on the held-out `polholdout`.** The protocol (sections 1 to 4)
was frozen by commit before the code. Section 6 corrects two statements after review and tightens the refusal. Follows [polcal-strategies-97.md](polcal-strategies-97.md), whose
solvers were checked one at a time only.

## 1. What is wrong now

The recipe of `docs/howto/calibrate.md` for a calibrator of unknown polarisation does not run, in 0.7.0 or on main. Df
with `poltype: Dflls` stops with `ValueError: tuple.index(x): x not in tuple`.

- **Cause.** `cal_gain.TYPE_ORDER`, the order in which CASA's Jones types are applied, has no `Xfparang` and no `DfLLS`.
  A solve that pre-applies such a table looks its type up there. The comparison of December pre-applied the simulation's
  own `Xf` table, so it did not see it.
- **A second fault behind it.** With the order put right, the leakages come out wrong without an error: `qu_from` solves
  against the point model [1, Q, U, 0], while a phase-only Gpol leaves the corrected data in Jy. The leakage scales with
  data over model. CARACal's Gpol solves amplitude and phase against that same model, which brings the data to it.

An exploratory run on `poldx` (same day, before this protocol, with a throwaway patch) had median leakage errors of 2.3 with
the first fault alone repaired, and agreed with CASA's chain to Q, U 1e-4 and leakages 2.6e-4 (median) with an
amplitude-and-phase Gpol. The limits below are not taken from that run but from C6 (`c6-polterms.md`) and the December note.

## 2. What is built

All of it is optional. A configuration without the new values resolves, hashes and runs as before.

1. `Xfparang` takes `Xf`'s place in the order and `DfLLS` takes `Df`'s, as in CASA.
2. Gpol takes `calmode: ap`. Unset or `p` stays phase only.
3. `smodel` (a point model such as `[1, 0, 0, 0]`) on Gpol, KCROSS and Xf with `poltype: Xfparang+QU`, as CARACal passes
   it. Without it a calibrator of unknown polarisation has no model for these solves.
4. **A refusal where the flux scales do not match.** Dflls and Xfparang+QU compare the corrected parallel hands with the
   model's, per channel `s = sum w Re(d conj(m)) / sum w |m|^2`, and stop when the median of `s` over the channels is
   more than 5 % from 1. The leakage is wrong by the factor `s`, and the calibrator's polarisation left in the residual
   is `(s - 1) p`: 5e-3 at 5 % and p = 0.1, C6's Df limit (p95). The record keeps the median and the range over channels.
5. `snel caracal-config` refuses a polcal worker of strategy 2 or 3, or leakage only, instead of writing strategy 1.

Not in part A: the choice of KCROSS's scan, CARACal's `Gxyamp` table for targets, and the translation of CARACal files.

## 3. Comparison

Simulation: `python -m snel.simtruth_ms generate poldx`, noisy, with the cells of its RFI mask flagged. Both sides use
snelkat's K and B tables of the same run, so that only the polcal chain differs. CASA 6.7.6.14.

- **S3**, `xcal_from_pa_xcal_leak`: CARACal's calls (`polcal_worker.py` at 8f7bb363) with `gain_solint` and `time_solint`
  `inf`: Gpol1 (ap, `[1,0,0,0]`, no parallactic angle), `polfromgain`, KCROSS on the best scan by CARACal's rule with
  `[1,0,1,0]`, Xfparang+QU, Gpol2 (ap, `[1,Q,U,0]`), Dflls without a reference antenna. snelkat runs the same terms from
  one configuration; it is given CASA's scan number, and needs no `polfromgain`.
- **S2**, `xcal_model_xcal_leak`: Gpol (ap), KCROSS, Xf, Dflls without a reference antenna, against the calibrator's known
  model in MODEL_DATA on both sides. CARACal gives its Dflls one model for the whole band; that is a poorer model, not
  used here.
- Leakages clipped at 0.9 on both sides, as CARACal does. CARACal's `tfcrop` on the Xf table is left out on both sides, as
  in C6 (O2).
- The gated runs use CASA's solve weights (`calibrate.*_calwt: true`). The same runs at snelkat's defaults are reported.

| Row | Quantity | Limit | From |
| --- | --- | --- | --- |
| Gpol (S3: Gpol2) | products `g_p conj(g_q)`, relative | median <= 7e-4, p95 <= 3e-3; flags equal | C6 4.1 |
| KCROSS | delay | <= 0.02 ns | C6 4.1 |
| Xf | phase per channel | median <= 0.5 deg, p95 <= 2 deg; flags equal | C6 4.1 |
| Q, U (S3) | against CASA | <= 1e-3 each | December note |
| Dflls | leakage parameters | median <= 1e-3, p95 <= 5e-3; flags equal | C6 4.1 |
| Composite | corrected data of the calibrator after each side's own apply, per cell over the cell's largest correlation | median <= 7e-4, p95 <= 3e-3; flags equal | C6 4.2 |
| Truth (S3) | Q, U of the corrected calibrator against the simulation's | <= 1e-3 each | as the Q, U row |
| Refusal | the recipe with a phase-only Gpol is refused; no gated run is | all | section 2 |

The leakages against the simulation's truth are reported for both tools, not gated.

**Held out.** `polholdout`, the same two chains and limits, run once after every other row has been read. A change after that
is post hoc and needs another held-out case. The protocol is not edited after this commit, except for the status line.

## 4. Where this meets #608

#608 is about KCROSS delays that come out wrong at UHF. These chains use the same KCROSS solve and do not change it. Strategy
3 solves it on one scan, with an assumed model of constant sign, so a calibrator whose feed-frame U changes sign inside the
band is exposed to the same error. A fix of #608 would reach these chains unchanged.

## 5. Results

`research/results/polcal-chain-97/chains.py`, with the code of the commit that added these scores, CASA 6.7.6.14, in a cloud container. The scores are the json
files beside it. `polholdout` was generated and run once, after the code, the tests and the `poldx` rows were final.

| Row | Limit | `poldx` S2 | `poldx` S3 | `polholdout` S2 | `polholdout` S3 |
|---|---|---|---|---|---|
| Gpol products, median (p95) | 7e-4 (3e-3) | 1.9e-7 (7.7e-7) | 6.6e-5 (1.0e-4) | 8.1e-7 (1.6e-6) | 9.3e-5 (1.2e-4) |
| KCROSS, largest difference, ns | 0.02 | 3.4e-5 | 5.0e-6 | 2.6e-6 | 7.2e-7 |
| Xf, median (p95), deg | 0.5 (2) | 0.006 (0.012) | 0.004 (0.089) | 0.007 (0.012) | 0.001 (0.078) |
| Q, U against CASA | 1e-3 | - | 8.0e-5 | - | 9.5e-5 |
| Dflls, median (p95) | 1e-3 (5e-3) | 1.7e-5 (3.6e-5) | 2.5e-4 (3.1e-4) | 2.1e-5 (3.3e-5) | 4.1e-4 (4.5e-4) |
| Composite, median (p95) | 7e-4 (3e-3) | 1.4e-6 (1.1e-5) | 5.6e-5 (9.1e-5) | 2.7e-6 (2.1e-5) | 1.0e-4 (1.6e-4) |
| Q, U against the truth | 1e-3 | 9.4e-5 | 2.2e-4 | 4.0e-5 | 1.8e-4 |
| Flags equal | all | yes | yes | yes | yes |

**Refusal.** The recipe with a phase-only Gpol stops at `Xfparang+QU` on both simulations (data 15.1 and 0.61 times the
model's flux). No gated run was refused.

**Defaults, reported.** The gated runs weight the solves as CASA does (`gpol_calwt`, `kcross_calwt`, `df_calwt`). With
snelkat's defaults, off, two rows of the four runs are over the limits:

- `poldx` S2, Dflls median 1.09e-3 (limit 1e-3). The composite is at 1.6e-4.
- `polholdout` S3, Xf median 0.58 deg (limit 0.5). KCROSS differs by 0.0075 ns there, and Xf, solved after it, takes up
  the opposite phase slope: 0.0075 ns is about 0.57 deg at 0.21 GHz from the reference. The composite is at 1.5e-4.

**Against the truth** the leakages of strategy 3 are off by a median of 1.1e-2 in both tools, on both simulations. Strategy
2 is off by 9.4e-3 on `poldx` and 3.2e-3 on `polholdout`, also in both tools. **The cause is not known.** The comparison
cannot tell: both sides used the same K and B tables and the same flags (the simulation's RFI mask, without CARACal's
tfcrop pass on the calibrator), so an error in any of those, or in the strategies, shows up alike in both.

**0.7.0.** The documented recipe was also run on the released snelkat 0.7.0 wheel. It stops with the same `tuple.index`
error. It is listed under the known problems of 0.7.0 in `docs/limits.md`.

**Not covered.** Real data, a circular-feed or other telescope, and applying these tables to a target: CARACal adds a table
of X/Y amplitude ratios there, which snelkat does not have yet.

## 6. After review

Codex's review of part A (2026-12-27) found the following. The comparison with CASA was not in question.

- **Section 2 overstates compatibility.** A configuration without the new values resolves and hashes as before, but one
  that already used `Xfparang+QU` or `Dflls` gets new fields in its calibrate summary, and can now be refused.
- **The refusal of section 2, item 4 had three gaps**, each of which let wrong solutions through:
  1. A Df term with `qu_from` and without `poltype: Dflls` was not checked. The check now also covers every solve against
     `qu_from`'s model, which has a flux of 1 Jy.
  2. Missing evidence passed. A NaN in a flagged model cell made the ratio of its channel NaN or empty, and parallel hands
     without weight skipped the check while the cross hands were solved. Only usable cells count now, and a solve is
     refused when more than half of the channels it would solve have no usable XX or YY.
  3. Intervals were summed, so 0.9 and 1.3 times the flux could average to 1. Each interval is now checked on its own.
     `flux_ratio` in the summary is the interval median furthest from 1.

`poldx` was run again with the changed check: all four score files are identical to the byte, and the phase-only recipe is
still refused. `polholdout` was not run again at this point. Its gated solves have one interval and all their parallel hands,
where the new check computes the same ratio as the old one (0.992 to 1.000 in the summaries of the first run).

A last gap, found in the second round: a channel whose XX and YY are all flagged or without weight, while XY and YX are
not, was left out of the ratio and still solved by Df. Codex's case, a 15 % flux error in 8 such channels of 256, raised
the median leakage error from 8.2e-4 to 1.36e-2 with a ratio near 1. Df now flags the leakages of those channels.
`Xfparang+QU` already left them out of its solve. The summary counts them (`flux_unchecked_channels`).
Both simulations were scored again with this change: all eight score files are identical to the byte, and no solve had
such a channel. This was the second run of `polholdout`, as a check that nothing moved.

Not changed: a plain Df against the model column, or against `calibrate.model.source: unity`, which every solve of such a
configuration uses, is not checked.
