# Low-rank channel structure of the multiscale beam updates (#624): kill test

2026-12-27. **Rule written and committed before any number was computed.** No new cleaner: the test only reads
what a normal run does. It changes no output.

## Does the new default already remove the cost?

No. `-fast-subminor`, the default since #541, is for Högbom CLEAN only; multiscale keeps the Fourier resync. After
every sub-minor loop each of the K channels still gets one forward and one inverse transform of its 2n grid
(`resync_beam`: 41 % of the container cut of [imaging-profile-157.md](imaging-profile-157.md), 16 % of the run on
D, there cited from p10). But `snel image`, selfcal and the line cube clean without multiscale by default, so the
saving would reach only runs that ask for `-multiscale` with `-join-channels`.

## The idea, exactly

A loop at scale s subtracts from channel k the map `U_k = B_k * S_s * c_k`: beam, scale kernel, the loop's new
components. If the K weighted beams are combinations of r_b patterns and the K component images of r_c patterns,
then `U_k` is a mix of r_b r_c maps, each one inverse transform. Today it takes K. The best that any scheme
linear in the channels can do is the rank r_u of the K maps `U_k` themselves, and r_u <= r_b r_c.

## Data

- The cut of imaging-profile-157.md: `sim::simulate`, sky `disc`, 2048 side, 2 arcsec, 90 dumps of 8 s over 6 h,
  8 channels from 1.30 GHz by 20 MHz, dec -40 deg, noise 0.01 Jy, seed 7. `gemclean -size 2048 2048 -scale 2asec
  -niter 100000 -mgain 0.8 -auto-threshold 1 -auto-mask 5 -multiscale -channels-out 8 -join-channels`.
- Arm N: as above. Arm F: with `-fit-spectral-pol 2`, the pipeline's usual setting, whose components have
  rank 2 at most by construction.
- The sources have flat spectra and the band is 11 % wide. Both favour a low rank.
- Taken from the run: each loop's scale, component values per channel and stop level, and the channels' 2n PSFs.
  Every fourth loop is computed, from the first. All loops cost the same K transforms.

## Error and ranks

- The level T is the one the loop's minor cycle stops at (the largest of the cycle's level and the threshold), on
  the integrated map. An approximation is good enough when its largest error over the image is at most
  **0.01 T on the integrated map and 0.01 T sqrt(K) on every channel map**. A minor cycle has tens of loops
  whose errors add, so 0.01 is the "demanding" level; 0.1 T and 0.001 T are reported beside it, not read.
- Beam patterns: eigenvectors of the channel Gram matrix of the beams, weighted by the scale's spectrum squared and
  each channel's component norm. Component patterns: the singular vectors of the loop's (component, channel) matrix.
- For a loop, every pair with r_b r_c <= 4 is tried and the best one counts, which a real cleaner could not know.
- r_u: singular vectors of the K maps, the smallest rank that meets the error.

## Rule (frozen)

For each arm, the share of the computed loops in which some pair with r_b r_c <= 4 meets 0.01 T.

- **Pass** (go on to the real MeerKAT case on nash): the share is above 0.5 in arm N or in arm F.
- **Fail** (close as null, no nash run): at most 0.5 in both.

Reported beside: the shares per scale, the same shares for r_u <= 4 and r_u <= 6, and the two other error levels.

## Validity

The computed `U_k` must equal the change that the run itself made to its maps in one checked loop per arm with a
scale above 0, to 1e-4 of its peak. If not, nothing is read.
