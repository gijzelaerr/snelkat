# Issue #97: CARACal's polcal strategies 2 and 3 as whole chains, against CASA

Issue #97, v0.8.0, part A. On main `1887024e`, 2026-12-27.
**Status: protocol, frozen by commit before the code.** Follows [polcal-strategies-97.md](polcal-strategies-97.md), whose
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
