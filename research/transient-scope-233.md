# A blind search for transients: scope (#233)

> **On hold, do not run (2026-12-27).** Moved to v0.9.0 by Gijs. Codex reviewed this plan and asked for fixes that have not been made. Still open:
>
> - Tracks in the negated images do not bound the positive artefacts. TS-P3 had 1,914 positive against 8 negative peaks at 7σ.
> - #229 gives no ranking of arms that holds across scans, so "the best arm of #229" is not defined.
> - Gate the uninjected positive peaks too. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
> - Freeze the per-width noise with its temporal covariance, the matching tolerances and the aggregation over five seeds, and calibrate the 36/40 recovery bar against the injected S/N distribution. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
>
> The plan below is unchanged. It needs an open amendment on these points and a second review before anything runs.

2026-12-27, cloud. **Scope note, frozen by this commit before any reading.** #233 asks for a scope note first. This is it, with one cheap test
that says whether a search is worth building. Nothing here has run. Building it needs Gijs's yes.

## 1. Question

`snel lightcurve --candidates` lists bright pixels per snapshot and stops there. A search needs more: link detections over time, look for events longer than one
snapshot, and reject artefacts near bright sources. Would that give a usable list on real data, or mostly artefacts?

**It depends on #229.** On ESO 137-006 there are thousands of 5σ candidates per hour, both signs. While the
floor is mostly residual sky, a search finds the residual sky. **The real-data part runs only after #229 is read**, on the arm that #229 finds best.

**An older failure is explained.** The first check counted 239 candidates where 188 were expected ([ts-p1.md](ts-p1.md), section 14). Positive and
negative counts agreed (239 and 234). The expected number was wrong, not the detector: it depends on the shape assumed for the noise peaks. So this
plan never uses a calculated number. **The negated images are the null.**

## 2. Scope proposed

| In | Out |
|---|---|
| Boxcars of 1, 2, 4 and 8 snapshots | Periodic or dispersed signals |
| Linking detections within one beam and adjacent in time | Real-time operation |
| A mask around bright model components | Matching with catalogues, classification |
| A candidate table with light curves, and the same table from the negated images | Alerts |

## 3. The test

A prototype script, outside the package, that reads the snapshot FITS files `snel lightcurve --fits` writes today.

- **Mask:** a circle around each model component above 50σ of the snapshot, with radius 3 beams × √(flux / 50σ), at most 5'. Fixed here and not tuned.
- **Simulated:** 450 snapshots of noise with the ESO coverage, five seeds, and 40 injected events (10 per width, matched S/N 7 to 12, seed 233).
- **Real:** #229's snapshots, with the same 40 events added to them.

## 4. Reading (frozen)

Threshold 7σ in each boxcar, on the images themselves.

- **Simulated, must pass:** at least 36 of 40 events found, each once, at the right width or its neighbour; the positive count without events agrees
  with the negated count within 3√(sum of the two), all seeds together. If it fails, the design is wrong and the test stops.
- **Real:** *usable* if at most 10 tracks per hour come from the negated images, the mask takes at most 20 % of the field, and at least 32 of the 40 events are
  found (events under the mask count as missed).
- **Kill rule:** not usable on the best arm of #229: a blind search on snapshots is not worth building at today's floor. #233 closes with those numbers, and is
  worth reopening only when the floor changes.
- TraP and VASTER are named by the issue as comparators. Neither is run here: a comparison makes sense only if the search is built.

## 5. Cost

- **Cloud:** the prototype, and about 2 h for the simulation; 10 GB.
- **nash:** shared, 2 slots, under 1 h on #229's snapshots, which must then be **kept until this is done** (about 4 GB for the best arm).
- **Missing:** #229's result.

## 6. Good enough for v0.8.0

This note, the test's numbers, and a yes or no from Gijs on the scope. A no, or the kill rule, closes #233.

**New work:** the search itself, `snel transients` or an option of `lightcurve`, with TraP or VASTER beside it. Large, and not started without that yes.
