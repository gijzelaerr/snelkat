# Rebuilding DD16's model and gains

2026-12-27, cloud. **Procedure and check, frozen by this commit before any run.** Nothing here has run on the real data.

## 1. Why

DD16's run root is gone from glacier: the M12 model, its gains, its residual images and the loops they came from. What survives is the
data, `sub.ms` (2.5 GB), in `D:/rang/outputs/20261215-dd17-420/dd7-20261125/real/`. #98, #396 and the DD half of #229 need M12 and its gains, and #99 needs the
model and the residual. DD17 already rebuilt a part of this chain once
([dd17-joint-lm.md](dd17-joint-lm.md), section 13), but never M12.

## 2. The steps

One script, `tools/oracles/dd16/rebuild.py`, runs the recorded builders in a new directory with DD16's layout. Nothing under the
old roots is read. Besides `sub.ms`, everything comes from this repository: the catalogue selection, the 145 bad baselines
(`results/gemclean-heldout.json`), the noise scale and the recorded scores.

| Stage | What | Its own check | Recorded time |
|---|---|---|---:|
| inputs | DD4's run directory, bad baselines, held-out baselines | the 168 held-out pairs and 75,600 rows are DD16's | 1 min |
| start | DD4's arm DI0, the start model M0c | none; seen in G2 | 13 min |
| deep | DD7's deep clean, then the model RM | **G2**: three fluxes within 1e-3 Jy | 7 min |
| first | DD11's loop R-Q6 to M6 | PSF peak | 2.7 h |
| second | DD16's loop to M12 | **G0** and **G1** (M6 rebuilt bit for bit from its own parts) | 1.3 h |
| arms | DD16's solves R and DI on M12 | - | 0.3 h |
| check | section 3 | | 2 min |

**About 4.6 h on glacier, 8 slots, 20 GB, shared; about 5 GB of disk.** The times are DD16's and DD11's own logs, not measured again. It resumes after an interruption.

- **The code is the commit that holds this note.** The deep clean gets `-multiscale-double`: the f32 minor loop that became the default in 172c1ce3 moves its
  flux by 0.14 Jy and fails G2 (DD17, #531). The loops do not call `gemclean`.
- QuartiCal's and WSClean's arms (O, RW) are not rebuilt. #396 makes its own.

## 3. The check, fixed beforehand

The arms R and DI are scored by DD16's own functions and compared with `results/dd16-real/score-M12.json`.

- Off-axis rms d1 to d3, field rms, peak and held-out score: within **1e-3**, relative.
- Model and restored flux in each of the twelve apertures: within 1e-3 of the catalogue flux, or 0.1 mJy where that is larger.

**Every value must pass. One failure means that M12 is not reproduced, and then no arm that needs it runs.** The tolerance is not
loosened afterwards. The failing numbers and the cycle-by-cycle record, which the script prints beside DD16's, go into this note.

**Why 1e-3.** The start model already differs from November's in its last digits, because the data were rebuilt too. DD17's rebuild of the
12-cycle loop QP12 shows what that does: the noise in all twelve cycles came back to 1e-9 relative, with the same number of components in each. So
1e-3 leaves ample room for rounding. It is still three times below the difference between DD16's two solvers on the
same model (0.24 % in d2), so another solver or a changed kernel fails it. It is 50 times below the 5 % that DD16's readings use.

**What it does not show.** M12 comes back as DD16 made it, with its faults. A pass says nothing on whether the model is right. DD16's stored
residual image is also gone, so agreement pixel by pixel cannot be tested, only these scores.

## 4. Commands

```bash
python tools/oracles/dd16/rebuild.py D:/rang/outputs/BASE D:/rang/outputs/20261215-dd17-420/dd7-20261125/real/sub.ms
```

BASE is a new, empty directory. Results: `BASE/check.json`, `BASE/stages.json`, and DD16's layout under `BASE/20261129-dd16`. Exit status 1 is a failed gate or check.

**Tested:** `tests/test_dd16_rebuild.py` (no old path is left in any of the builders, the inputs taken from the repository, the check). The whole script
also ran once from start to end on a small simulated MS in this layout (61 antennas, 8 integrations, 4 channels; 17 minutes in the cloud). All stages completed, G0 and G1
passed there, and G2 and the final check failed, as they must on other data. For that run the script went on after G2; in real use it stops.
