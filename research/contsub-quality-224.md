# Continuum left in line cubes near bright sources (#224)

2026-12-27, cloud. **Plan, frozen by this commit before any reading.** Nothing here has run. No default changes.

## 1. Question

Line cubes need the continuum removed. The surveys combine up to three steps: subtract the model from the
visibilities, fit a low-order polynomial over frequency to each visibility, and filter each spectrum of the cube.
Which combination leaves the least continuum near bright sources, without eating the line?

`snel line` has the three steps. Gate L-1 ([l1-line-gate.md](l1-line-gate.md)) already shows that two of them match
their originals: the visibility fit equals CASA's `uvcontsub` to 1.8e-5 of the noise, and the image step equals
contsub to 6.4e-6 at 4,000 km/s. So CARACal's recipe run with `snel` stands for CARACal's own. What has not been
compared is the recipes.

## 2. Arms

| Arm | Recipe | Whose |
|---|---|---|
| **M** | model subtraction only | baseline |
| **MU** | M, then `line uvcontsub --fitorder 1` | the first two steps of CARACal |
| **MUI** | MU, then `line imcontsub --order 3` at 4,000 km/s | CARACal, MHONGOOSE |
| **MF** | M, then per spectrum: clip at 2.3σ (five rounds), interpolate, 9-channel median, first-order Savitzky-Golay | MIGHTEE DR1 (arXiv:2409.17713, sections 3.2 and 3.6) |

MF is written in the test driver from the paper's text, not from code. The Savitzky-Golay width was not
legible in the text we read. It must be checked in the paper's table 2 and added here before the run.

## 3. Data

- **Real:** `cut.ms` of gate L-1 on nash (`~/rang-data/outputs/20261214-l1-oracle/in/`): ESO 137-006, one hour, 96
  channels of 1.67 MHz, self-calibrated, with bright extended galaxies. The brightest ten sources come from the
  continuum model, at least 10' apart.
- **Its limit:** a channel is 353 km/s wide, as wide as a whole galaxy's line. It can show residual continuum. It
  cannot show what happens to a real line profile.
- **Simulated, for the line:** 400 channels of 26 kHz, MeerKAT layout, ten sources with spectral slopes out to 1°,
  noise, and gain errors of 1 % and 1° that vary smoothly over frequency. Twenty Gaussian lines, 50 to 300 km/s
  wide, peak 5 to 30σ, ten of them within 5' of a bright source. Frozen seed 224. MF uses 31 channels here, as MIGHTEE does.

## 4. Measures

- **Channels are held out.** `cut.ms` channels 60 to 69 are excluded from every fit, as a line would be. They
  decide. The fitted channels are only reported: a fit always looks good where it was fitted. MF has no such list, so its
  mask is forced on over those channels.
- **Residual r:** robust rms within 5' of each source over the rms in ten empty discs of the same size, per channel,
  before primary-beam correction. The median over sources and held-out channels decides.
- **Line flux:** recovered over injected, median over the twenty lines, and separately for the ten near sources.
- Oracle: arm MUI is also made with CASA `uvcontsub` and contsub. Its r must agree within 1 %.

## 5. Reading (frozen)

- A recipe **keeps the line** if both median flux ratios lie in 0.95 to 1.05.
- A recipe is **at the noise** if r ≤ 1.10.
- **Kill rule:** MU, MUI and MF are within 0.05 of each other in r: null. No recipe is better here, and #224 closes with that.
- Otherwise the best recipe is the one with the lowest r among those that keep the line. The gap to the next must
  exceed 0.05 and its bootstrap interval over the ten sources (95 %) must exclude zero; else "not decided", which closes too.
- If none is at the noise, the size of the remainder goes to `docs/limits.md`.

**Expected:** MU leaves residuals growing with distance from the phase centre, where a polynomial no longer follows
the fringe. MUI and MF are close.

## 6. Cost

| Step | Host | Hold | Time | Disk |
|---|---|---|---:|---:|
| Four real cubes, 2048² × 94 | nash | shared, 8 slots, 9 GB | about 1 h | 30 GB, temporary |
| CASA and contsub check | nash | shared, 4 slots | 0.4 h | in the above |
| Simulation, four recipes | cloud | - | 2 to 3 h | 10 GB |

No exclusive time. The nash times come from the gate's log (8 to 11 min for a cube, 2.5 min for a visibility fit, 3 to 9 min
for an image filter); disk is an estimate. **To write:** the driver, with arm MF. Tools and data are on nash; confirm that
`cut.ms` and the CASA environment are still there.

## 7. Good enough for v0.8.0

A ranking, or a null, for one real field at coarse channels plus a simulated one at 26 kHz, with a line in the line guide that
says which steps to use.

**New work:** the same on real 32k-channel data (MIGHTEE COSMOS needs #194 and an archive restage of weeks), a
per-spectrum median filter in `snel line`, and a visibility fit phased up on each bright source. The issue's
comparison with LADUMA's recipe is also left out: its details were not verified.
