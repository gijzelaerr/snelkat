# The PSF of a dirty run at the image's size (#222)

2026-12-27, cloud container. **Changes plain dirty runs (`-niter 0`) in the last digits: the pixels of
the PSF files, and the fitted beam's keywords (BMAJ, BMIN, BPA) in every file.** Not timed on nash.

## What was wasted

gemclean grids the PSF on twice the image's size (`2n`). CLEAN needs that: a component at one edge changes the
residual at the other. Nothing else does. The written `-psf` file and the restoring-beam fit read only the central
`n x n`. With `-niter 0` nothing is cleaned, yet the run still gridded `2n` and prepared CLEAN's beam from it.
In a dirty line cube that was 72 to 79 % of the wall time (table below), most of it FFTs of the larger grids.

WSClean grids its PSF at the image's size. It writes the same PSF with and without cleaning (3.7, byte-compared on one MS).

## The change

- A **plain dirty run** is `-niter 0` without `-start-model`, `-replay`, `-replay-dump`, `-multiscale` or `-stop-rule certified`. Its
  PSF is gridded at `n x n`, for one image, channels (joined or not) and polarisations. CLEAN's beam is not made. The
  report says `null` for `f_outside_patch`, because nothing measured it.
- **0 is gemclean's own default for `-niter`**, so a gemclean command without the option is a plain dirty run. `snel image`,
  self-calibration and `line.cube` set a million.
- Every other run is unchanged, also one with nothing to clean because its mask is empty.

The first version went further, and the review found three faults in it, now tests in `tests/test_dirty_psf_222.py`:

- `-replay -niter 0` stopped with a panic: a replay convolves its model with the beam, also an empty model. It keeps its beam.
- With `-start-model` the restored image moved by 1e-6 of its peak, because the model is restored with the fitted beam. Such a run
  keeps the double-size PSF.
- Joined runs reported 0 for `f_outside_patch`: the largest value over the channels was taken with `f64::max`, which skips NaN.

## Results are the same, except the PSF and the beam keywords

[`against_main.py`](results/dirty-psf-222/against_main.py), 21 kinds of run on a simulated MS (512 x 512, 4 arcsec), main
(d56a34e8) against this change: pixels, header cards and the reports' `f_outside_patch`
([record](results/dirty-psf-222/against-main.json)).

- 14 kinds are equal in all three: the 9 cleaning runs, including three with empty masks, and `-niter 0` with `-multiscale`,
  `-stop-rule certified`, `-start-model`, `-replay-dump` and `-replay`.
- In the 7 plain dirty runs only the PSF's pixels differ. Dirty, image, residual and model keep theirs. BMAJ, BMIN and BPA
  change in all their files, and no other card does.

The gridder is only exact to `-wgridder-accuracy`, and another grid makes another error. Largest error of the
PSF, as a fraction of its peak, against a double-precision run at 1e-9 on the `2n` grid
([`accuracy.py`](results/dirty-psf-222/accuracy.py), [record](results/dirty-psf-222/accuracy.json); one 1.67 MHz channel at
1800 pixels, eight 20 MHz channels together at 512 pixels):

| Image | Accuracy | Before (2n) | Now (n) | WSClean 3.7 |
| --- | --- | --- | --- | --- |
| 1800 x 2 arcsec | 1e-6 | 6.0e-8 | 6.0e-8 | 6.0e-8 |
| 1800 x 2 arcsec | 1e-4 (default) | 3.2e-7 | 2.8e-6 | 6.1e-7 |
| 512 x 4 arcsec | 1e-6 | 6.0e-8 | 1.2e-7 | 3.0e-8 |
| 512 x 4 arcsec | 1e-4 (default) | 5.1e-6 | 1.8e-5 | 5.3e-6 |

**At the default accuracy the new PSF is further from the reference than the old one**, by 3.6 and 9 times, and
further than WSClean's. It stays inside the accuracy asked for. (6e-8 is the rounding of the FITS file's `f32`.) The largest change
from the old PSF was 2.3e-5 of the peak at 1e-4 and 1.8e-7 at 1e-6; the fitted axes moved by at most 8.8e-6 and 7.6e-8
of their length.

## Time and memory here (no claim)

8 channels, 806,400 rows, 1800 x 1800, one run each, shared container:

| Accuracy | `-j` | Wall s, before / now | PSF step s | Peak memory GB |
| --- | --- | --- | --- | --- |
| 1e-6 | 1 | 97.3 / 40.3 | 77.0 / 18.5 | 3.57 / 1.86 |
| 1e-6 | 4 | 32.4 / 15.0 | 24.0 / 6.4 | 3.60 / 1.87 |
| 1e-4 | 1 | 57.4 / 23.4 | 44.1 / 10.3 | 3.11 / 1.81 |
| 1e-4 | 4 | 21.5 / 10.2 | 15.5 / 4.2 | 3.13 / 1.82 |

The speed is to be read on nash: job D of [cube-throughput-222.md](cube-throughput-222.md).

## Possible later steps, not done

- **Empty mask planes** could take the image-size PSF as well. It would save the same PSF step for each such channel, about 5.5 s
  of 7 at `-j 1` and 1e-4 above. It would change files that a default cube run with a mask writes, so it is the owner's decision.
- **A peak below the threshold** is known only once the dirty image exists, which is after the PSF. Making the dirty image first
  would save the PSF step there too, with the same change of the PSF files.
- **Dirty and PSF in one gridding pass:** the gridder can do it, and both now have the same size. Not tried.
