# Issue #97, part B: the target's X/Y amplitudes, KCROSS's scan, and CARACal files

Issue #97, v0.8.0. On main `1887024e` with part A ([polcal-chain-97.md](polcal-chain-97.md)), 2026-12-27.
**Status: proposal, before the code, for review. The limits freeze when the review is in.**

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
CASA's own output, so the effect is not snelkat's. For small phases the loss grows with their square. **It has not been
measured on real data.**

**The cause is the scan phases, and nothing else.** From the complex gains per scan (`Gpol2`) and the weights alone, the
average over scans can be worked out per baseline and solved for amplitudes. That predicts CASA's `Gxyamp` with an X/Y error
of 4.2e-4 at most and an amplitude error of 6.5e-4, against effects of 5.3e-2 and 9.0e-2. The weights matter: they differ by a factor 8
between baselines, and with equal weights the prediction is off by up to 4.7 %.

### Is it a fault of CARACal in practice?

1. **Version and call.** `caracal/workers/polcal_worker.py`, function `xcal_from_pa_xcal_leak`, step
   `norm_gain_for_target`. The file is identical in 1.2.2, 1.2.3 and the main branch on 2026-12-27. The call is the one of
   section 1. It runs when the leakage and angle calibrator are the same source and
   `set_model_pol` is off, which is strategy 3 only.
2. **Do earlier steps remove these phases?** Read from the source, not run in CARACal. Not when xcal is a source of its own:
   the crosscal worker's callib gives every field but the flux calibrator the gain calibrator's gains (interpolated in
   time), and `Gpol2`, which holds what is left on xcal, is not in the list of tables pre-applied to `Gxyamp`. They are
   removed when xcal is itself the gain calibrator, because those gains were solved on it.
3. **What do real MeerKAT phases give?** Not known. The South African Radio Astronomy Observatory's calibration page says
   that the L-band phase is stable "to within 1% level over time-spans exceeding 1 hour". It does not say 1 % of what; read
   as a turn, that is 3.6 deg. It also concerns one direction, while here the difference between two is what counts. No
   published number was found for that. For 64 antennas, 4 scans and random phases:

| Phase left per scan, X and Y together / between X and Y (deg rms) | X/Y ratio: median, largest | Amplitude: largest |
|---|---|---|
| 3.6 / 1 | 0.03 %, 0.14 % | 0.5 % |
| 5 / 2 | 0.08 %, 0.44 % | 0.9 % |
| 10 / 2 | 0.15 %, 0.76 % | 3.2 % |
| 20 / 2 | 0.31 %, 1.6 % | 14 % |
| 31 / 5 | 1.2 %, 6.8 % | 32 % |

   (Calculation, exploratory.) A phase that X and Y share costs both the same amplitude, so the X/Y ratio suffers far less
   than the amplitudes. On stable data the X/Y ratio is then probably good enough, and it is the amplitudes, which CARACal
   does not mean to change, that move first. `97b-design/scan_phases.py` measures this on real data from existing tables. It
   needs the archive host.

So far this is a weakness of the method, shown on a simulation with harsh phases. It is not shown to be a fault in
practice.

## 3. What is proposed

All optional. A configuration without the new values resolves and hashes as before.

1. **`calmode: a` on Gpol.** CASA's estimator as measured above: model-divided data averaged over channels and the whole
   interval, then the amplitude, solved by the present `ap` kernel on real data. It takes this average whatever
   `calibrate.average_time` and `average_freq` say, because the average defines the estimator. No new Rust code. Memory
   stays within the chunk budget, as the averages are accumulated per chunk.
2. **`solnorm: true` on Gpol**, with `calmode: a` or `ap`: the one number of section 2, over the unflagged solutions. The
   summary records it.
3. **A warning on the amplitude the average loses**, worked out from the scan phases as in section 2. The solve also keeps
   the average per scan. It solves each for one gain per antenna and hand, turns the scans by those phases, averages again
   and solves for amplitudes. The difference between the two tables is the loss, with the data's own weights. The summary
   records the largest error of the X/Y ratio and of the amplitude. It warns, with the size and the worst antenna, when
   the X/Y ratio of any antenna is off by more than 2e-3. That level is not a free choice: it is the limit of section 4,
   where it puts 1e-3 of Stokes I into Q. A warning and not a refusal, so that CARACal's own call can still be run and
   compared.
4. **The recipe in the documentation pre-applies a phase-only Gpol** (`calmode: p`, one solution per scan, `qu_from` the
   Xfparang term) to the `calmode: a` term. This is the cure of section 2, with terms that exist.
5. **`scan_from: <Gpol term>` on KCROSS**: CARACal's rule for the scan. The summary records the ratio of every scan and the
   choice. Two differences from CARACal: flagged solutions do not count, and the first scan wins a tie.
6. **`snel config from-caracal` translates strategies 2 and 3** to the chain of item 4, with a note in the output that says
   how it differs from CARACal and why (coordinator, 2026-12-27). Strategy 2 gets no X/Y table, as in CARACal. It uses the crosscal tables that CARACal applies to xcal (K, B
   and the flux-scaled gains), xcal's own gains applied to xcal only and, for strategy 3, the X/Y table to the other fields. It still refuses a polcal
   worker without `pol_calib`. More notes in the output for what has no counterpart: CARACal's tfcrop pass over the Xfparang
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
| Predicted loss | the recorded X/Y error of C against the measured one, C's table over P's | <= 1e-3 for every antenna | twice section 2's 4.2e-4 |
| Part A's rows | unchanged | as there | - |

An error `e` in the X/Y ratio turns `e / 2` of Stokes I into Q on the target. 2e-3 keeps that at 1e-3, a tenth of the
leakages themselves.

Reported, not gated: C's X/Y error against the truth, and the target's Q over I with and without the X/Y table.

**Held out.** Two fresh simulations with new seeds and new calibrator polarisation, generated after the code and every other
row are final, and read once. They differ only in the phases between scans: `poltarget-harsh` has the 25 deg (X and Y
together) and 5 deg (between them) per scan of `poldx`, `poltarget-calm` 5 deg and 1 deg. All rows apply to both, except
that C need not warn on the calm one: there the warning has to agree with the measured X/Y error, above or below 2e-3.
`polholdout` is not used, because part A has read it.

**What this cannot show.** The simulation's gain calibrator is unpolarised, so the correct X/Y table is 1 everywhere: the
rows show that the table does no harm and equals CASA's, not that it helps. With a polarised gain calibrator the X/Y error
of its gains follows its parallactic angle, and one constant table can only correct the mean.

## 5. Settled since the first version

The first version asked three questions. The coordinator answered on 2026-12-27: translated files use the corrected chain
with a note; the warning level should be derived if possible (item 3 does); the held-out case is a fresh simulation with
realistic and harsh phases.
