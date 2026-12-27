# Issue #97, part B: the target's X/Y amplitudes, KCROSS's scan, and CARACal files

Issue #97, v0.8.0. On main `1887024e` with part A ([polcal-chain-97.md](polcal-chain-97.md)), 2026-12-27.
**Status: proposal, before the code, for review. The limits freeze when the review is in.**

## 1. What CARACal does

`polcal_worker.py` at 8f7bb363, for strategies 2 and 3. The polarised calibrator (xcal) gets its own gains, `Gpol2`. All
other fields get the gain calibrator's gains from the crosscal worker, and on top of them `Gxyamp`, solved on xcal:

`gaincal(gaintype='G', calmode='a', solnorm=True, solint='inf', combine='scan,obs', smodel=S2, parang=True)`

with the crosscal tables, KCROSS, `Xfparang` and the leakages pre-applied, but not `Gpol2`. The crosscal tables on xcal are,
by default, K, B and the flux-scaled gains of the gain calibrator (`crosscal_worker.py`, the callib's default entries).

KCROSS of strategy 3 is solved on one scan: the one where the rms over the antennas of `|g_x| / |g_y| - 1` in the first Gpol
is smallest.

## 2. What CASA does with `calmode='a'`, measured

Exploratory, on `poldx`, with the tables of part A's strategy 3 run. No limits were set for it. Scripts:
`/mnt/project-files/reports/97b-design/`, not in the repository.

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
CASA's own output, so the effect is not snelkat's. For small phases the loss grows with their square: about 1.5 % for 10 deg
rms per baseline. It has not been measured on real data.

## 3. What is proposed

All optional. A configuration without the new values resolves and hashes as before.

1. **`calmode: a` on Gpol.** CASA's estimator as measured above: model-divided data averaged over channels and the whole
   interval, then the amplitude, solved by the present `ap` kernel on real data. It takes this average whatever
   `calibrate.average_time` and `average_freq` say, because the average defines the estimator. No new Rust code. Memory
   stays within the chunk budget, as the averages are accumulated per chunk.
2. **`solnorm: true` on Gpol**, with `calmode: a` or `ap`: the one number of section 2, over the unflagged solutions. The
   summary records it.
3. **A warning when the average loses amplitude.** The solve also averages per scan, and compares the amplitude of the
   average with the average of the per-scan amplitudes, per antenna and hand. Above 1 % it warns, names the worst antenna
   and points to item 4. The summary has the number.
   A warning and not a refusal, so that CARACal's own call can still be run and compared.
4. **The recipe in the documentation pre-applies a phase-only Gpol** (`calmode: p`, one solution per scan, `qu_from` the
   Xfparang term) to the `calmode: a` term. This is the cure of section 2, with terms that exist.
5. **`scan_from: <Gpol term>` on KCROSS**: CARACal's rule for the scan. The summary records the ratio of every scan and the
   choice. Two differences from CARACal: flagged solutions do not count, and the first scan wins a tie.
6. **`snel config from-caracal` translates strategies 2 and 3**, with the crosscal tables that CARACal applies to xcal (K, B
   and the flux-scaled gains), `Gpol2` applied to xcal only and the X/Y table to the other fields. It still refuses a polcal
   worker without `pol_calib`. Notes in the output for what has no counterpart: CARACal's tfcrop pass over the Xfparang
   table, and `calwt` on the two gain tables. It also refuses what gets past part A's refusal today: a polcal worker with a
   suffix (`polcal__2`), and polcal with crosscal disabled.

**Not proposed.** A change of the default terms, of the KCROSS solve (#608), or of strategy 1's translation.

## 4. Comparison and limits

Simulation, harness and settings as in part A, with K, B and the gain calibrator's gains pre-applied. Two chains, each run by
both tools with the same calls: **C**, CARACal's call; **P**, with the phase-only Gpol first.

| Row | Measure | Limit | From |
|---|---|---|---|
| X/Y table, C and P | amplitudes against CASA, per antenna and hand | median <= 7e-4, p95 <= 3e-3; flags equal | C6 4.1, Gpol |
| `solnorm` | rms of the table - 1 | <= 1e-6 | float32 |
| Phases | largest | 0 | CASA |
| KCROSS's scan | snelkat's choice against CARACal's script on CASA's table | equal | - |
| Target, C and P | corrected data of the target after each side's own apply | median <= 7e-4, p95 <= 3e-3; flags equal | C6 4.2 |
| X/Y against the truth, P | X/Y amplitude ratio of the table over that of the gains left on xcal | <= 2e-3 for every antenna | below |
| Warning | C warns on `poldx`, P does not | all | item 3 |
| Part A's rows | unchanged | as there | - |

An error `e` in the X/Y ratio turns `e / 2` of Stokes I into Q on the target. 2e-3 keeps that at 1e-3, a tenth of the
leakages themselves.

Reported, not gated: C's X/Y error against the truth, and the target's Q over I with and without the X/Y table.

**Held out.** `polholdout`, chains C and P, once, after the code and every other row are final. Part A has used it for its
own rows. No row above has been read on it, but it is not a fresh simulation for the terms before the X/Y table.

**What this cannot show.** The simulation's gain calibrator is unpolarised, so the correct X/Y table is 1 everywhere: the
rows show that the table does no harm and equals CASA's, not that it helps. With a polarised gain calibrator the X/Y error
of its gains follows its parallactic angle, and one constant table can only correct the mean.

## 5. Questions for the review

1. **What should a translated CARACal file do?** Proposed: chain P, with a note that this differs from CARACal and why. The
   alternative is chain C, equal to CARACal with its amplitude loss, which then warns.
2. Is 1 % the right level for the warning? It is a choice, not derived.
3. Is a second, fresh simulation needed instead of `polholdout`?
