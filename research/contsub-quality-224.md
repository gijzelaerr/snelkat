# Continuum left in line cubes near bright sources (#224)

2026-12-27, cloud. **Plan, frozen by this commit before any reading.** Nothing here has run. No default changes.

## 1. Question

Line cubes need the continuum removed. The surveys combine up to three steps: subtract the model from the
visibilities, fit a low-order polynomial over frequency to each visibility, and filter each spectrum of the cube.
Which combination leaves the least continuum near bright sources, without eating the line?

`snel line` has the three steps. Gate L-1 ([l1-line-gate.md](l1-line-gate.md)) already shows that two of them match
their originals: the visibility fit equals CASA's `uvcontsub` to 1.8e-5 of the noise, and the image step equals
contsub to 6.4e-6 at 4,000 km/s. So a step run with `snel` stands for the same step run with the original. What has not been
compared is the recipes.

## 2. Arms

| Arm | Recipe | Whose |
|---|---|---|
| **M** | model subtraction only | baseline |
| **MU** | M, then `line uvcontsub --fitorder 1` | the first two steps of CARACal |
| **MUI** | MU, then `line imcontsub --order 3` at 4,000 km/s | **adapted**: the three kinds of step that CARACal and MHONGOOSE combine, with `snel`'s spline and gate L-1's setting, not a configuration of theirs |
| **MF** | M, then per spectrum: clip at 2.3σ (five rounds), interpolate, median filter, first-order Savitzky-Golay | MIGHTEE DR1 (arXiv:2409.17713, sections 3.2 and 3.6). **Adapted** on the real cut: its channels are 1.67 MHz, 16 times the paper's L1 |

MF is written in the script from the paper's text, not from code, with the numbers of table 2 of the published
paper (MNRAS 534, 76). Per spectrum:

1. five rounds of clipping at 2.3σ give a mask;
2. **one binary erosion** (three channels wide) drops single-channel detections;
3. **4 binary dilations** in L1 (104.5 kHz), **16** in L2 (26.1 kHz), widen what is left;
4. linear interpolation over the mask;
5. a running median, then a first-order Savitzky-Golay filter, both 9 channels wide in L1 and 31 in L2; the result is subtracted.

The real cut takes the L1 values and the simulation the L2 values. The widths are in channels, so on the real cut the filter is 16 times as wide in frequency as in the
paper. A result there is about this adaptation, not about MIGHTEE's cubes. The simulation has the paper's own L2 channels.

## 3. Data

- **Real:** `cut.ms` of gate L-1 on nash (`~/rang-data/outputs/20261214-l1-oracle/in/`): ESO 137-006, one hour, 96
  channels of 1.67 MHz, self-calibrated, with bright extended galaxies. The brightest ten sources come from the
  continuum model, at least 10' apart.
- **The model that decides has not seen the held-out channels.** The MS's MODEL_DATA comes from self-calibration on the whole band. So
  a copy of the cut gets those channels flagged, `gemclean` cleans that copy, and its model is subtracted from the original cut.
  The *gains* still come from the whole band, 512 channels of which the ten are 2 %. That is not removed; it is the same for all recipes.
- **Its limit:** a channel is 353 km/s wide, as wide as a whole galaxy's line. It can show residual continuum. It
  cannot show what happens to a real line profile.
- **Simulated, for the line:** 400 channels of 26 kHz, MeerKAT layout, ten sources with spectral slopes out to 1°,
  noise, and gain errors of 1 % and 1° that vary smoothly over frequency. Twenty Gaussian lines, 50 to 300 km/s
  wide, peak 5 to 30σ, ten of them within 5' of a bright source. Frozen seed 224.

## 4. Measures

- **Channels are held out.** `cut.ms` channels 60 to 69 are excluded from every fit, as a line would be. They
  decide. The fitted channels are only reported: a fit always looks good where it was fitted. MF has no such list, so its
  mask is forced on over those channels.
- **Residual r:** robust rms within 5' of each source over **M's** rms in ten empty discs of the same size, per channel,
  before primary-beam correction. The median over sources and held-out channels decides. All recipes share M's denominator, so one that raises the noise
  of the whole image pays for it. Each recipe's own noise there, over M's, is reported.
- A disc where a recipe blanks pixels that M has, has no r.
- **Line flux:** recovered over injected, median over the twenty lines, and separately for the ten near sources.
- Oracle: arm MUI is also made with CASA `uvcontsub`, from MODEL_DATA, and compared with `snel`'s from MODEL_DATA. CASA leaves its result in DATA. Its r must agree within 1 %. contsub and
  our spline, on the same cube of the brightest source, must agree within 1 % in rms.

## 5. Reading (frozen)

In this order:

1. **Void** if a check of section 4 fails. **Undecided** if a check, a line flux, or r for any source and held-out channel has no value.
2. A recipe **keeps the line** if both median flux ratios lie in 0.95 to 1.05. A line that the recipe blanks counts as zero flux. A recipe that does not keep the line is
   **advised against**, whatever its r, and takes no further part. M is a candidate like the others. If only M keeps the line, that is the result: no further step is advised.
3. If the lowest r left is not at least 0.05 below M's: **null**, nothing is gained over subtracting the model.
4. If the recipes left are within 0.05 of each other: **null** between them, and #224 closes with that.
5. Otherwise the lowest r wins, M included. The gap to the next must
   exceed 0.05 and its bootstrap interval over the ten sources (95 %) must exclude zero; else "not decided", which closes too. Each draw pools sources and channels as r
   does and takes its own best and next. What a gap gains on average from having been picked (never less than zero) comes off both the gap and the interval.

Reported beside it: which recipes are **at the noise** (r ≤ 1.10). If none is, the size of the remainder goes to `docs/limits.md`.

**Expected:** MU leaves residuals growing with distance from the phase centre, where a polynomial no longer follows
the fringe. MUI and MF are close.

## 6. Cost

All on nash, in one chain (section 8), every step in a shared hold. **Nothing has to run alone:** no time measured here is used. No glacier time.

| Step | Slots | Memory booked | Time expected | Disk while it runs |
|---|---:|---:|---:|---:|
| Build of the wheel | 16 | 24 GB | 0.3 h | 3 GB, kept |
| Trial: ten integrations, small images, every step | 1 to 8 | up to 32 GB | 0.3 h | under 2 GB |
| Copy the cut, clean it without the held-out channels | 8 | 32 GB | 0.5 h | 14 GB copy, 2 GB of images |
| Three real runs, 4096² × 96, M and MU imaged together: clean model, MODEL_DATA, CASA's MU | 8 | 24 GB | 0.5 to 0.8 h each | small: only the discs' figures are kept |
| `line subtract` on a copy, CASA's `uvcontsub`, contsub on the stamp | 1 to 4 | up to 32 GB | 0.3 h | 14 GB and 7 GB copies |
| Simulation, 400 channels of 2880² | 8 | 24 GB | 2 to 3 h | small |
| Score, including the trial's oracle checks | 1 | 4 GB | unmeasured | small |

**About 6 h in all (5 to 7), and 25 GB of disk at the most;** about 5 GB stays. The build step stops if 60 GB would go over the quota.
How they were got, on a cloud container with 4 cores: one channel of M and MU at 4096² with 867,000 rows took 7.2 s and 1.6 GB; the recipes on one of the 20 discs took 15 s;
the simulation took 2.7 s to 10 s per channel and pass, and peaked at 8.3 GB; on a small MS a real run took 26 minutes and peaked at 7.0 GB (the cut's
rows add about 5 GB), and the clean at 4096² peaked at 7.9 GB. The cut has 1.05 million rows. CASA's step is
gate L-1's own time (3.7 min).

## 7. Good enough for v0.8.0

A ranking, or a null, for one real field at coarse channels plus a simulated one at 26 kHz, with a line in the line guide that
says which steps to use.

**New work:** the same on real 32k-channel data (MIGHTEE COSMOS needs #194 and an archive restage of weeks), a
per-spectrum median filter in `snel line`, and a visibility fit phased up on each bright source. The issue's
comparison with LADUMA's recipe is also left out: its details were not verified.

## 8. Commands

[chain.sh](results/contsub-quality-224/chain.sh) runs all of it. On nash, from a checkout that has it:

```bash
cd research/results/contsub-quality-224
setsid nohup nice -n 19 ionice -c3 bash chain.sh COMMIT < /dev/null > /dev/null 2>&1 &
```

`COMMIT` is the `main` commit to measure; its wheel is built as for #94 and #222 (`speed.build`). The run root is `~/rang-data/outputs/20261229-contsub224`. `DONE` there ends in
`CHAIN-DONE` or in `STOPPED at <step>`, and `chain.log` has every step's time and peak memory. The same command goes on where it stopped, and refuses another commit or a changed cut.

Leave the run root absent on the first start. The chain creates it and checks its `.chain-224` marker on restart.
It refuses an existing unmarked directory, including one from an older harness. An interrupted copy that leaves
an unexpected `.part` path needs inspection before retrying. The chain checks the quota on every start
(`speed.need(60)`, 9,500 GiB ceiling). On restart it checks the build receipt, wheel and installed extension
hashes and executables under a shared hold of one slot and 4 GB.

**The trial comes first.** [smoke.py](results/contsub-quality-224/smoke.py) is `recipes.py` with small images, on the first ten integrations of the target. It goes through every step, CASA
and contsub included, and the chain goes on only if both checks pass. Its figures for the recipes are not a reading and decide nothing.

What the chain then runs (`G` is gate L-1's run root, `OUT` is `run/`):

```bash
P=research/results/contsub-quality-224/recipes.py; S=research/results/l1-line-gate
cp -a $G/in/cut.ms OUT/blind.ms; python $P hold-out OUT/blind.ms
gemclean -size 4096 4096 -scale 1.5asec -weight briggs 0.5 -pol I -field 1 -data-column CORRECTED_DATA -channels-out 4 \
  -niter 200000 -mgain 0.8 -auto-mask 5 -auto-threshold 1.5 -j 8 -name OUT/model OUT/blind.ms
python $P real $G/in/cut.ms --field 1 --model OUT/model --channels-out 4 --out OUT/blind           # decides
python $P real $G/in/cut.ms --field 1 --out OUT/selfcal                                          # for the checks
cp -a $G/in/cut.ms OUT/sub.ms; snel line subtract OUT/sub.ms                                     # as gate L-1's row L5
$G/venv-casa/bin/python $S/casa_ops.py uvcontsub OUT/sub.ms OUT/casa.ms '0:0~36;46~59;70~95'
python $P casa $G/in/cut.ms OUT/casa.ms --field 1 --out OUT/casa
apptainer exec contsub_1.0.5.sif /venv/bin/python $S/contsub_seeded.py OUT/selfcal/stamp.fits OUT/contsub 3 4000 0
python $P contsub OUT/selfcal OUT/contsub-line.fits
python $P simulate --out OUT/simulation
python $P score OUT/blind OUT/simulation --selfcal OUT/selfcal --casa OUT/casa --contsub OUT/selfcal/contsub.json --out OUT/score
```

The cut is only read, and the chain checks that it is the same at the end. It deletes `blind.ms`, `sub.ms`, `casa.ms` and the trial's `cut.ms`, each by its exact path and only
after the results read from it are saved. Exit status 2 of `score` is void, which is an answer.

**As coded:** the simulation has 60 integrations over one hour and `imcontsub` segments of 1,000 km/s, since its band is only 2,200 km/s wide. MU fits all channels there,
as CARACal does by default. MUI gets a mask on the lines; MUI without a mask is reported as well. The flux a recipe keeps is measured from the same data with and
without the lines. Empty discs are where the model's image is weakest.

Tested on simulated data (`tests/test_contsub_quality_224.py`): MF keeps a line and removes a slope; `real` gives the same r as `snel line`'s own steps; the held-out
copy, a model cleaned from it, and the rule work; CASA's place is taken by an MS with `snel`'s result in DATA and nonsense in CORRECTED_DATA. The real cut was not seen, CASA and contsub were not run, and the full simulation has not been run.

## Amendment 1 (2026-12-27, before any run)

The Savitzky-Golay width, open at first, was read from the published table 2.

## Amendment 2 (2026-12-27, before any run, after Codex's review)

1. The recipe MF left out the erosion and the dilations (4 or 16) of the paper. They are in section 2 now, and in the script.
2. The held-out channels had been seen by self-calibration and by MODEL_DATA. The deciding run now uses a model cleaned without them. What the gains saw remains, as stated in section 3.
3. The null rule compared r only, so a recipe that eats the line could end in "no difference". Line loss is now read first.

## Amendment 3 (2026-12-27, before any run, after Codex's second review)

1. **CASA's result was read from the wrong column.** `uvcontsub` writes it to DATA, as gate L-1's `compare.py` has it; the script read CORRECTED_DATA. The test had the
   same mistake, because its stand-in for CASA was written by `snel`, which does use CORRECTED_DATA.
2. **M was left out of the line test,** so with M at 100 % and the others at 80 % the script said that no recipe keeps the line. M is now a candidate.
3. **r had each recipe's own noise below the line.** A recipe that doubled the noise of the whole image won, with r = 1.7 against 3.0. The denominator is now M's.
4. **The bootstrap** resampled each source's median, not the pooled one that r is, and took the best and the next as given. Section 5 has the new one. With three equally good
   simulated recipes it names a winner in 2 % of 300 trials (3.3 % before), and at a true gap of 0.6 it finds the winner in 92 %, as before.
5. A figure that is not a number read as null. It now reads "undecided".
6. MUI, and MF on the real cut, are labelled as adapted recipes.

## Amendment 4 (2026-12-28, before any run)

The chain and the trial were written; sections 6 and 8 are new. Data, recipes, measures and reading are as they were, and `recipes.py` is unchanged.

**Rehearsed** in a cloud container on a simulated MS cut to 96 channels of 382 km/s, with CASA 6.7.6.14 itself: the whole trial, then every step at full size up to the
simulation. CASA's MU and `snel`'s gave the same r for MUI to 1e-7 in the trial. The chain also resumed after two real failures. **Not rehearsed:** the build on nash, the heavy lock, the full simulation (stopped at its
start, so that it was not read) and contsub, whose container could not be fetched there: `snel`'s own spline stood in for it. The trial on nash is contsub's first run on this stamp.

`tests/test_contsub_quality_224_chain.py` runs the chain with stand-ins: the order, the stop at a failure, the restart, and what is deleted.

## For the coordinator (2026-12-28, review of a800eb2fd)

The chain inferred ownership from names and accepted a zero score exit even when an oracle had no value.
It also lost failures in the cut pipeline, cleanup and fetch. Both scores bypassed the shared hold and
`done/build` skipped all checks on restart. The chain now checks the identity of each copy before deletion,
stops on those errors and requires both trial ratios to pass `recipes.within` and contsub to report true.
The full run still accepts a void score. The Git fixture now uses a private directory and a stand-in.

On glacier, 22 new regression cases and the expanded end-to-end test failed on the original chain.
The old fixture failed the Git isolation assertion before any fetch. All 33 cases passed in a Git Bash rehearsal
with four pytest workers. WSL was unavailable. The rehearsal adapted Windows paths and the case collision
between `DONE` and `done`, and used stand-ins for Linux permissions, flock, ionice and time.
Removing just the trial container call failed `test_the_whole_chain` at `smoke-contsub`. Removing both
trial contsub steps failed it at `smoke-score`. The Linux run, live build, quota, bookings and oracles
remain for the host coordinator. This review used no observational data.

## Result (2026-12-28/29, nash, measured)

Run root `~/rang-data/outputs/20261229-contsub224` (`chain.sh` at `8cb083ea6`, base main `18935d78`), every step rc 0; the
blind, selfcal and CASA arms took about 40 min each and the simulation 2 h 30 min. Reading by the frozen rule: **null:
nothing gained over subtracting the model.** Gap 0.032, interval [-0.170, 0.205], optimism 0.074. Ratios r: M 1.708,
MU 1.374, MUI 1.676, MF 2.252; the line is kept by M, MUI and MF, not by MU, which is advised against; no arm is at the
noise. CASA over snelkat 1.0001; no figure missing. Receipt: `results/contsub-quality-224/receipts/result.json`.
