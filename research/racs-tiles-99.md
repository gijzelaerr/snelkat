# Facet fluxes against RACS images (#99)

> **On hold, do not run (2026-12-27).** Moved to v0.9.0 by Gijs. Codex reviewed this plan and asked for fixes that have not been made. Still open:
>
> - The rule cannot be met. A facet-flux claim needs **ext** and **faint** to agree in both facets, but all three extended apertures are in d1 and
>   all three faint ones in d2.
> - DD16's residual and WSClean's image of the same data are gone from glacier, so the comparison with WSClean needs a new image.
> - A low-band tile-to-catalogue ratio alone cannot show that MeerKAT misses emission: require an independent MeerKAT deficit, and handle mid-band non-detections explicitly. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
> - `results/racs-66/cells.json` keeps all eight R1 E1 fluxes and the recoverable WSClean fluxes; reuse them if the reference grid shifts. The independent astrometry gate still needs an image. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
>
> The plan below is unchanged. It needs an open amendment on these points and a second review before anything runs. It also needs DD16's M12 model, which must be rebuilt first and pass its check ([dd16-rebuild.md](dd16-rebuild.md)).

2026-12-27, cloud. **Plan, frozen by this commit before any reading.** Nothing here has run.

**Amendment 1 (end of this note) changes the source: the run can start without a login.** The text up to there is
the plan as first frozen.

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

## Amendment 1 (2026-12-27, before any RACS pixel was read)

**Change.** The reference is the pair of CDS cutouts already on glacier (`D:/rang/data/racs-eso137/`, hashes in
[dd-flux-racs.md](dd-flux-racs.md), A4), calibrated on the RACS catalogue. This drops A5's rule there, "no beam is fitted to
pixels". That rule kept a beam from being chosen to suit a result. Here the beam and the scale are fixed on sources that no
reading uses, and checked on others.

**What is available without a login** (read 2026-12-27):

| Source | Login | What it loses in flux |
|---|---|---|
| CSIRO archive tiles and cutouts | yes, by its user guide | nothing: unit, beam and primary processing are stated |
| **CDS cutouts of the RACS all-sky maps** | no | unit and beam are unstated; resampled; made from an earlier mosaic (`I0_mosaic_1.0`), not the 25" DR1 tiles. The scale must come from the catalogue. Expected 5 to 8 % per source, 2 % on the median, against about 7 % for RACS-low's own scale; the gate measures it |
| SkyView, CIRADA | no | we found no sign that they serve RACS. CIRADA's page could not be read, so this is not proven |
| The RACS catalogue alone | no | nothing new: racs-66 used it, and it left **ext** and **broad** open |

**Calibration, per band.** Compact catalogued sources: one component, at most 15" across, none within 90", at least 10 mJy,
outside all apertures and pins; 5 mJy for RACS-mid. The catalogues hold 39 and 48 such sources in the field, before the apertures are taken out. Sorted by right ascension, the odd ones calibrate and the even ones test.

1. Beam: one elliptical Gaussian fitted to the calibration sources stacked at their peaks. Both bands are then brought to a round 25".
2. Scale k: the median of catalogue flux over the 48" disc sum, less the median of a 48" to 96" ring.

**Gate, in place of the first one.** On the test sources, k times disc sum over catalogue flux: median 0.95 to 1.05; robust scatter
at most 0.12; the brighter and the fainter half within 0.06 of each other (a map that was clipped or had its background removed would fail);
at least 12 sources. RACS-low failing closes the run; RACS-mid failing leaves RACS-low with an index of -0.7, and then **ext** is not read.

**What it can and cannot decide.** The limits of section 4 stay. **broad** compares 0.5 with 0.8, which a 10 % scale error does
not blur. A background removed on scales of arcminutes would lower **broad** too, and the gate's compact sources do not show it. So "the emission is not in the image" is
reported as *not confirmed*, never as *disproved*. A facet-flux claim (A ≤ 0.10) is possible only if the gate's scatter is at most 0.05;
otherwise the best result is "consistent within the gate's scatter".

**If the gate fails**, the archive tiles are the only source left, and then Gijs's account is needed. Cost and hosts are unchanged; nothing is downloaded.
