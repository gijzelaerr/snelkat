# Facet fluxes against RACS images (#99)

2026-12-27, cloud. **Plan, frozen by this commit before any reading.** Nothing here has run.

**It cannot start without Gijs.** RACS image tiles come from the CSIRO archive (CASDA), which gives images only
to a signed-in OPAL account (its [user guide](https://research.csiro.au/casda/casda-user-guide), read 2026-12-27).  The all-sky preview images already on glacier state neither unit nor beam and were ruled out in
[dd-flux-racs.md](dd-flux-racs.md) (A4 to A6). They stay unopened.

## 1. Question

After DD calibration (DD16), fluxes in small apertures differ from the RACS catalogue by -131 % to +22 % in one
facet and -75 % to +65 % in another. [racs-66.md](racs-66.md) explained the faint sources and left two classes open, because a
catalogue holds fitted Gaussians and not the sky. Do the fluxes agree with RACS images?

## 2. Data

- DD16's M12 model and residual, and WSClean's image of the same data, on glacier. No new solve and no new image.
- **To fetch:** the RACS-low DR1 tiles (887.5 MHz, all at 25"; file names `DR1*A.fits`, project AS110) and RACS-mid tiles
  (1367.5 MHz) that cover 1.2° around 243.80°, -60.91°. One to three tiles per band, each a few hundred MB
  (estimate). Their headers must give Jy/beam and a beam.

## 3. Method

The estimator is racs-66's, unchanged: cell R1 E1. Both images are brought to a circular 25" beam and summed in the
same 48" discs, and the sum is divided by the beam's area. Only the reference changes, from rendered Gaussians to the tile.

- The two RACS bands are interpolated to 1043 MHz per disc by a power law through the two disc sums, times the same
  primary beam as before.
- Apertures: the eight of DD16 in their three classes (**ext**, **broad**, **faint**), and racs-66's compact sample. A disc whose RACS sum is
  below 3σ is not read.
- ε = our flux over RACS's, minus 1. A = the mean of |ε| over a class.

**Gate, before any aperture is read:** on RACS-catalogued single sources outside all apertures, above 20 mJy, tile
over catalogue is 0.95 to 1.05 (median of at least ten) and positions agree within 2.5". Our own field is known to sit about 4" from RACS; one
common shift, measured on those sources, is taken out first and recorded.

## 4. Reading (frozen)

| Class | Agrees | Differs |
|---|---|---|
| each | A ≤ 0.10 and the mean of ε within ±0.10 | otherwise, with its size |

- **broad** has its own question. RACS-low tile over RACS-low catalogue in the same disc: ≤ 0.5 means the catalogue's
  broad Gaussian is not in the image, so the reference was wrong. ≥ 0.8 means that the emission is there and we miss
  it. Between: undecided.
- A facet-flux claim needs ext and faint to agree in both facets, for `snel` and not only for WSClean. Agreement
  in one class is reported for that class only.
- **Kill rule:** the gate fails, or no tile states unit and beam: closes as a limit. Any class that differs stays a limit too, with its size,
  and no further estimator is tried.

**Limits stated beforehand.** The two telescopes see different angular scales and the epochs differ, so a gap in **broad** or **ext** can be
real. The discs' earlier numbers are known; only the tiles are blind.

## 5. Cost

- **nash:** none. **glacier:** 2 slots, 10 GB, under 1 h; disk about 5 GB.
- **To write:** a small driver on top of `tools/oracles/racs66/racs66.py`.
- **Missing:** the tiles, so an OPAL account of Gijs's.
- **To check:** DD16's and racs-66's run roots are still on glacier.

## 6. Good enough for v0.8.0

One table of eight apertures against images, the two open classes decided or named undecidable, and `docs/limits.md` updated. If the
tiles do not come before the release, #99 cannot be answered: the limit already in the docs stands, and what to do with the issue is Gijs's call.

**New work:** other fields, a full-band DD flux scale, and any change to the facet imaging that a deficit would suggest.
