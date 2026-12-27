# The PSF of a dirty run at the image's size (#222)

2026-12-27, cloud container. **Changes the PSF files of runs with `-niter 0`, in their last digits.** Not timed on nash.

## What was wasted

gemclean grids the PSF on twice the image's size (`2n`). CLEAN needs that: a component at one edge changes the
residual at the other. Nothing else does. The written `-psf` file and the restoring-beam fit read only the central
`n x n`. With `-niter 0` nothing is cleaned, yet the run still gridded `2n` and prepared CLEAN's beam from it.
In a dirty line cube that was 72 to 79 % of the wall time (table below), most of it FFTs of the larger grids.

WSClean grids its PSF at the image's size. It writes the same PSF with and without cleaning (3.7, byte-compared on one MS).

## The change

- `-niter 0`: the PSF is gridded at `n x n`, for one image, channels (joined or not) and polarisations. CLEAN's beam is not
  made; the report says `null` for `f_outside_patch`.
- A channel with nothing to clean because its mask is empty: only the unused beam is left out. Its PSF is still made at `2n`,
  so all its files keep their bytes.
- Unchanged: runs with components, `-multiscale`, `-stop-rule certified` and `-replay-dump`.

## Results are the same, except the PSF

[`against_main.py`](results/dirty-psf-222/against_main.py), 18 kinds of run on a simulated MS (512 x 512, 4 arcsec),
before (a3785ec3) and after ([record](results/dirty-psf-222/against-main.json)):

- the 9 cleaning runs, including three with empty masks, and the dirty runs with `-multiscale` and
  `-stop-rule certified`: every FITS file byte-identical;
- the other 7 dirty runs: only the PSF files differ. Dirty, image, residual and model keep their bytes.

The gridder is only exact to `-wgridder-accuracy`, and another grid makes another error. Largest error of the
PSF, as a fraction of its peak, against a double-precision run at 1e-9:

| Image | Accuracy | Before (2n) | Now (n) | WSClean 3.7 |
| --- | --- | --- | --- | --- |
| 1800 x 2 arcsec | 1e-6 | 6.0e-8 | 6.0e-8 | 6.0e-8 |
| 1800 x 2 arcsec | 1e-4 (default) | 3.2e-7 | 2.8e-6 | 6.1e-7 |
| 512 x 4 arcsec | 1e-6 | 6.0e-8 | 1.2e-7 | - |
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
