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

| Step | Host | Hold | Time | Disk |
|---|---|---|---:|---:|
| Copy the cut, clean it without the held-out channels | nash | shared, 8 slots | 0.5 h | one copy of the cut, temporary |
| Two real runs, 4096² × 96, M and MU imaged together; once with the clean model, once with MODEL_DATA | nash | shared, 8 slots | about 2.5 h | small: only the discs are kept |
| CASA run and contsub | nash | shared, 8 slots | 1.5 h | another copy, temporary |
| Simulation, 400 channels of 2880² | cloud or nash | - | 2 to 3 h | small |

No exclusive time. The times are estimates from the gate's log (8 to 11 min for a cube of 2048²), not measurements.

## 7. Good enough for v0.8.0

A ranking, or a null, for one real field at coarse channels plus a simulated one at 26 kHz, with a line in the line guide that
says which steps to use.

**New work:** the same on real 32k-channel data (MIGHTEE COSMOS needs #194 and an archive restage of weeks), a
per-spectrum median filter in `snel line`, and a visibility fit phased up on each bright source. The issue's
comparison with LADUMA's recipe is also left out: its details were not verified.

## 8. Commands

```bash
P=research/results/contsub-quality-224/recipes.py; G=~/rang-data/outputs/20261214-l1-oracle; S=research/results/l1-line-gate
cp -a $G/in/cut.ms OUT/blind.ms; python $P hold-out OUT/blind.ms
gemclean -size 4096 4096 -scale 1.5asec -weight briggs 0.5 -pol I -field 1 -data-column CORRECTED_DATA -channels-out 4 \
  -niter 200000 -mgain 0.8 -auto-mask 5 -auto-threshold 1.5 -name OUT/blind OUT/blind.ms
python $P real $G/in/cut.ms --model OUT/blind --channels-out 4 --out OUT/real                      # decides
python $P real $G/in/cut.ms --out OUT/selfcal                                                    # for the checks
python $S/casa_ops.py uvcontsub CUT-AFTER-SUBTRACT.ms OUT/casa.ms '0:0~36;46~59;70~95'             # CASA's python
python $P casa $G/in/cut.ms OUT/casa.ms --out OUT/casa
python $S/contsub_seeded.py OUT/selfcal/stamp.fits OUT/contsub 3 4000 0                            # contsub's container
python $P contsub OUT/selfcal CONTSUB-LINE.fits
python $P simulate --out OUT/sim
python $P score OUT/real OUT/sim --selfcal OUT/selfcal --casa OUT/casa --contsub OUT/selfcal/contsub.json --out OUT/score
```

`CUT-AFTER-SUBTRACT.ms` is a copy of the cut after `snel line subtract`, as in the gate's step L5. The cut itself is only read. Exit status 2 is void.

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
