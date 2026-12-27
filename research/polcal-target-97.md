# Issue #97, part B: the target's X/Y amplitudes, KCROSS's scan, and CARACal files

Issue #97, v0.8.0. On main `1887024e` with part A ([polcal-chain-97.md](polcal-chain-97.md)), 2026-12-27.
**Status: done, all limits met on `poldx` and on both held-out simulations (section 5). Design reviewed by Codex; design
and limits frozen in the commit "Protocol: design and limits of #97 part B", before the solver was written.**

## 1. What CARACal does

`polcal_worker.py` at 8f7bb363. In strategies 2 and 3 the polarised calibrator (xcal) gets its own gains, and all other
fields the gain calibrator's gains from the crosscal worker. Strategy 3 (unknown model) adds one table for those other
fields, `Gxyamp`, solved on xcal. Strategy 2 (known model) has no such table. (The first version of this note said that
both have it.)

`gaincal(gaintype='G', calmode='a', solnorm=True, solint='inf', combine='scan,obs', smodel=S2, parang=True)`

with the crosscal tables, KCROSS, `Xfparang` and the leakages pre-applied, but not `Gpol2`. The crosscal tables on xcal are,
by default, K, B and the flux-scaled gains of the gain calibrator (`crosscal_worker.py`, the callib's default entries).

KCROSS of strategy 3 is solved on one scan: the one where the rms over the antennas of `|g_x| / |g_y| - 1` in the first Gpol
is smallest.

## 2. What CASA does with `calmode='a'`, measured

Exploratory, on `poldx`, with the tables of part A's strategy 3 run. No limits were set for it. The script, its output and
the amplitudes of CASA's tables are in [results/polcal-target-97/](results/polcal-target-97/).

- **The datum.** CASA divides the corrected data by the model, averages over the channels and over the whole solution
  interval, **across scans**, and only then takes the amplitude. A throwaway patch that does the same in snelkat agrees with
  CASA to a median of 2.3e-4 (largest 8.5e-4) over all scans, and to 2.1e-7 (3.5e-6) with one solution per scan. Taking the
  amplitude per scan first and combining the scans afterwards is off by a median of 17 %.
- **The solutions** have phase 0.
- **`solnorm`** divides every solution by one number, the rms amplitude over all antennas, both hands and all intervals. The
  SNR and PARAMERR columns are not scaled. So the differences between antennas stay in the table, not only the X/Y ratios
  that the comment in CARACal's source mentions.

**The consequence.** Gain phases that differ between the scans of xcal make that average lose amplitude, by a different amount
for each antenna and hand. The table then holds this loss. On `poldx`, where the phases left after the gain calibrator's
gains scatter by 31 deg rms between scans (each scan of the simulation has its own phases, harsher than a stable
observation):

| Largest error over the antennas | X/Y ratio | Amplitude |
|---|---|---|
| CARACal's call | 5.3 % (median 1.2 %) | 9.0 % |
| The same call with a phase-only Gpol per scan pre-applied | 0.04 % (0.02 %) | 0.03 % |

"Error" is against the mean over the scans of `Gpol2`'s own amplitudes, whose X/Y ratio scatters by 0.04 %. All of this is
CASA's own output, so the effect is not snelkat's. For small phases the loss grows with their square. **It has not been
measured on real data.**

**The cause is the scan phases.** From the complex gains per scan (`Gpol2`) and the weights alone, the average over scans can
be worked out per baseline and solved for amplitudes. That predicts CASA's `Gxyamp` to 4.2e-4 in the X/Y ratio and 6.5e-4 in
amplitude, against effects of 5.3e-2 and 9.0e-2. The weights matter: they differ by a factor 8 between baselines, and with
equal weights the prediction is off by up to 4.7 %.

### Is it a fault of CARACal in practice?

Not shown. It is a weakness of the method, seen on a simulation with harsh phases.

1. **Version and call.** `caracal/workers/polcal_worker.py`, function `xcal_from_pa_xcal_leak`, step
   `norm_gain_for_target`. The file is the same in 1.2.2, 1.2.3 and the main branch on 2026-12-27
   ([caracal-call.md](results/polcal-target-97/caracal-call.md) has the hashes and the call). It runs in strategy 3 only:
   the leakage and angle calibrator are one source, and `set_model_pol` is off.
2. **Do earlier steps remove these phases?** Read from the source, not run in CARACal. Not when xcal is a source of its own:
   the crosscal worker gives every field but the flux calibrator the gain calibrator's gains, interpolated in time, and
   `Gpol2`, which holds what is left on xcal, is not pre-applied to `Gxyamp`. They are removed when xcal is itself the gain
   calibrator, because those gains were solved on it.
3. **What do real MeerKAT phases give?** Not measured. Finlay et al. (MNRAS 524, 3231, section 2.4.7) read a drift of less
   than 10 deg over 2 hours off MeerKAT gain plots. That is one direction. What counts here is the difference between two,
   and how it splits between X and Y, for which no published number was found.

Examples by calculation, 64 antennas, 4 scans, random phases, the median over 20 draws of the largest error. Single draws
go higher, so these are not bounds:

| Phase left per scan, X and Y together / between X and Y (deg rms) | X/Y ratio | Amplitude |
|---|---|---|
| 5 / 2 | 0.44 % | 0.9 % |
| 10 / 2 | 0.76 % | 3.2 % |
| 20 / 2 | 1.6 % | 14 % |

A phase that X and Y share costs both the same amplitude, so the X/Y ratio suffers less than the amplitudes. The summary of
the new solve (section 3, item 3) records both errors, so any real calibration with it will measure them.

## 3. What is proposed

All optional. A configuration without the new values resolves and hashes as before.

1. **`calmode: a` on Gpol.** CASA's estimator as measured above: model-divided data averaged over channels and the whole
   interval, then the amplitude, solved by the present `ap` kernel on real data. It takes this average whatever
   `calibrate.average_time` and `average_freq` say, because the average defines the estimator. No new Rust code. Memory
   stays within the chunk budget, as the averages are accumulated per chunk.
2. **`solnorm: true` on Gpol with `calmode: a`**: the one number of section 2, over the unflagged solutions. The summary
   records it.
3. **A record of what the average loses, and a warning.** The solve keeps the average per scan. It solves each scan for one
   gain per antenna and hand, turns the scans by those phases, averages again and solves for amplitudes. With
   `r = a / a_turned` per antenna and hand (both divided by their own rms with `solnorm`), using the table on baseline `pq`
   multiplies XX by `1 / (r_px r_qx)` and YY by `1 / (r_py r_qy)`. With `e_x` and `e_y` for these minus 1:
   - the part of Stokes I that turns into Q is `|e_x - e_y| / 2`; it warns above **1e-3**, a tenth of the leakages;
   - the error of Stokes I is `|e_x + e_y| / 2`; it warns above **1e-2**. This level is a choice. It is below the 2 to 3 %
     over which SARAO says MeerKAT's amplitudes drift in an observation.

   Both are absolute, and the largest over the baselines whose two antennas have both hands in both tables. The summary has
   the two numbers, their baselines, the number of baselines judged, the `r` of every antenna and hand, and the number of
   scan solutions without a phase, whose data are left out of the turned average. An interval of one scan has no loss of
   this kind. Phases that change within a scan are not seen.
   It is a warning and not a refusal, so that CARACal's own call can still be run and compared.
4. **The recipe in the documentation pre-applies a phase-only Gpol** (`calmode: p`, one solution per scan, `qu_from` the
   Xfparang term) to the `calmode: a` term. This is the cure of section 2, with terms that exist.
5. **`scan_from: <Gpol term>` on KCROSS**: CARACal's rule for the scan. The summary records the ratio of every scan and the
   choice. Two differences from CARACal: flagged solutions do not count, and the first scan wins a tie.
   A term also has to reach the solve of every field when it is named by `scan_from` or `qu_from` only. The recipe that is
   sent to a worker held the pre-applied tables alone, so a term on two or more fields stopped with `KeyError`.
6. **`snel config from-caracal` translates strategies 2 and 3.** The tables pre-applied on xcal are those CARACal applies to
   it: K, B and the flux-scaled gains. xcal's own gains are applied to xcal only. For strategy 3 the output has the
   phase-only step as a term of its own, **`Gxyphase`**, before the X/Y table `Gxyamp`, and a note that names it and says that
   CARACal does not have it, and why. Leaving `Gxyphase` out of `Gxyamp`'s `preapply` gives CARACal's own table. Strategy 2
   gets no X/Y table, as in CARACal. A file without `pol_calib` is still refused. Notes cover what has no counterpart:
   CARACal's tfcrop pass over the Xfparang table, and `calwt` on the two gain tables. What got past part A's refusal is
   refused: a polcal worker with a suffix (`polcal__2`), and polcal with crosscal disabled.

**Not proposed.** A change of the default terms, of the KCROSS solve (#608), or of strategy 1's translation.

## 4. Comparison and limits

Simulation, harness and settings as in part A, with K, B and the gain calibrator's gains pre-applied. Two tables, each
solved by both tools with the same calls: **C**, CARACal's call; **P**, with the phase-only Gpol first. CASA solves C and P
separately.

"Error of I to Q" and "error of I" are the two numbers of section 3, item 3, for any two tables: absolute fractions, the
largest over all baselines whose antennas have both hands in both tables. The number of baselines is reported, and a row
fails when it is below 90 % of the baselines.

| Row | Measure | Limit | From |
|---|---|---|---|
| X/Y table, C and P | amplitudes against CASA, per antenna and hand | median <= 7e-4, p95 <= 3e-3; flags equal | C6 4.1, Gpol |
| `solnorm` | rms of the table - 1 | <= 1e-6 | float32 |
| Phases | largest | 0 | CASA |
| KCROSS's scan | snelkat's choice against CARACal's rule on CASA's table | equal | - |
| Target, C and P | corrected data of the target after each side's own apply | median <= 7e-4, p95 <= 3e-3; flags equal | C6 4.2 |
| P against the truth | error of I to Q, and of I, of snelkat's P against the true amplitudes left on xcal | 1e-3 and 1e-2 | item 3 |
| Predicted loss, per antenna | each `r` of C's record against CASA's C over CASA's P | <= 1e-3 for every antenna and hand | about 1.5 x section 2 |
| Predicted loss, per baseline | the record's two numbers against those of CASA's C over CASA's P | within 1e-3 | same |
| Warning | C warns on `poldx`, P does not | all | item 3 |
| Part A's rows | unchanged | as there | - |

Reported, not gated: C's errors against the truth, and the target's Q over I with and without the X/Y table.

**Held out.** Two fresh simulations, generated after the code and every other row are final, and read once. They have the
same seeds, new ones (`jones` 20261166, `sky` 20261167, `rfi` 20261168, `noise` 20261169), and differ only in how far the phases
walk from one scan to the next. `poldx` draws one step common to X and Y (25 deg) and one for each hand on its own (5 deg
each, so 7.1 deg between X and Y). The new ones draw the common step and the step of X minus Y themselves:

| | Common step | X minus Y step |
|---|---|---|
| `poltargetharsh` | 25 deg | 7 deg |
| `poltargetcalm` | 2.5 deg | 0.5 deg |

The calm walk reaches about 8 deg rms after 2 hours, against Finlay et al.'s less than 10 deg in all; the X minus Y step is
a choice. All rows apply to both. Whether C warns must agree with the errors of CASA's C over CASA's P, on each side of the
two levels, unless one of these is within 1e-3 of its level. `polholdout` is not used, because part A has read it.

**What this cannot show.** The simulation's gain calibrator is unpolarised, so the correct X/Y table is 1 everywhere: the
rows show that the table does no harm and equals CASA's, not that it helps. With a polarised gain calibrator the X/Y error
of its gains follows its parallactic angle, and one constant table can only correct the mean.

## 5. Results

Run once more with the final code on `poldx`, then the two held-out simulations, generated after the code was final (the
commit before this section's) and read once. CASA 6.7.6.14. Scores: `score-*.json` in [results/polcal-target-97/](results/polcal-target-97/),
written by `target.py` there. Simulations only.

| Row | Limit | `poldx` | `poltargetharsh` | `poltargetcalm` |
|---|---|---|---|---|
| X/Y table C against CASA, median / p95 | 7e-4 / 3e-3 | 9.8e-6 / 2.1e-5 | 1.6e-5 / 4.0e-5 | 7.2e-6 / 1.3e-5 |
| X/Y table P against CASA, median / p95 | 7e-4 / 3e-3 | 8.5e-6 / 1.2e-5 | 6.8e-6 / 1.2e-5 | 7.4e-6 / 1.3e-5 |
| `solnorm`, worst of C and P | 1e-6 | 5.7e-9 | 4.4e-9 | 1.0e-8 |
| Largest phase | 0 | 0 | 0 | 0 |
| KCROSS's scan, snelkat / CASA's table | equal | 14 / 14 | 14 / 14 | 14 / 14 |
| Target with C, median / p95 | 7e-4 / 3e-3 | 6.2e-5 / 2.9e-4 | 5.9e-5 / 2.5e-4 | 6.0e-5 / 2.6e-4 |
| Target with P, median / p95 | 7e-4 / 3e-3 | 6.2e-5 / 2.9e-4 | 5.5e-5 / 2.4e-4 | 6.0e-5 / 2.6e-4 |
| P against the truth, I to Q / I | 1e-3 / 1e-2 | 7.3e-4 / 3.6e-3 | 8.4e-4 / 2.2e-3 | 9.3e-4 / 2.2e-3 |
| Predicted loss per antenna, largest difference | 1e-3 | 2.9e-5 | 4.6e-5 | 2.4e-6 |
| Loss I to Q, record / CASA's C over P | within 1e-3 | 5.161e-2 / 5.159e-2 | 5.825e-2 / 5.827e-2 | 3.80e-4 / 3.81e-4 |
| Loss I, record / CASA's C over P | within 1e-3 | 0.1602 / 0.1602 | 0.2347 / 0.2346 | 2.01e-3 / 2.01e-3 |
| C warns / P warns | yes / no; held out: as CASA's C over P | yes / no | yes / no | no / no |
| Reported: C against the truth, I to Q / I | - | 5.2e-2 / 0.162 | 5.8e-2 / 0.235 | 9.1e-4 / 2.6e-3 |

Flags are equal in every table and target, and every row has all 120 baselines. Part A's eight score files (strategies 2 and
3, gated and default, on `poldx` and `polholdout`) are byte for byte those from before part B.

Three things to read with the table:

- On `poltargetcalm` the I to Q loss, 3.8e-4, lies within 1e-3 of its level, so the warning row there passes by its own
  rule and tests nothing. Only the harsh simulations test the warning, and only its presence.
- P against the truth comes to 73 to 93 % of its limit. What it consists of (noise, or errors
  of the pre-applied tables) was not separated.
- On calm phases CARACal's table and the one with `Gxyphase` are equally good (9.1e-4 and 9.3e-4). The extra step matters
  only where phases move between scans.

**Not known.** How far the gain phases of a real polarised calibrator differ between scans after the gain calibrator's gains,
and so how large the loss is in practice. No real table was read, and nothing here shows a fault in a published CARACal
result. Every solve with `calmode: a` over several scans now records it (`scan_phase_loss`).

**CARACal files.** `snel config from-caracal` translates strategies 2 and 3. Both translations were run from the file to
corrected data on a small noiseless track (`tests/test_polcal_strategies_97.py`): the calibrator's Q and U over I come back
within 3e-3. The simulated calibrator has no CARACal model, so strategy 2 read the MS's own model column there.

**Issue #714.** The same change stops polcal terms from interpolating in time between gains of several fields when none of
them is the solved one. Such a term is refused unless it has a `gainfield`: a field or `nearest`, as `apply.targets` has, or
`all` to pool on purpose. Pooling is wrong where the phases of the fields differ, and better where a drift is common to them;
which holds on real data is not shown. So strategy 1's translation keeps pooling for several primary fields, now written out
as `all` with a note, and its results do not change.

**After Codex's review of the finished patch.** Three faults were repaired. (1) A first version changed that translation to
`nearest`. (2) `qu_from` read the first field's Q and U for every field of an `Xfparang+QU` table; each field now has its
own. (3) The record normalised both tables over the antennas they share, while each real table is divided by the rms of all
its own solutions: with one of 16 antennas, at amplitude 0.8, missing from one of them it reported nothing where Stokes I is
2.25 % off. The record now uses each table's own rms, and counts the solutions it could not check (`unchecked`), which also
warn. Every antenna of the three simulations is in both tables, so their rows do not move; they were scored again with the
repaired code as a check (no longer held out).

**Issue #608** (KCROSS) is untouched: `scan_from` chooses the scan before the solve starts and hands it over as `scan`. A
new KCROSS estimator there meets this change in `cal_chain._solve_pol` only.
