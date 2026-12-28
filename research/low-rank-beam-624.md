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

---

# Result (2026-12-27, cloud container)

**The rule passes, barely: 51 % in arm N and 54 % in arm F.** By the rule the real MeerKAT case is next. A check over a
wider band, added after the result, fails with 43 %.

Share of the computed loops within the error ([N](results/low-rank-624/summary-N.json),
[F](results/low-rank-624/summary-F.json), [W](results/low-rank-624/summary-W.json)):

| Arm | Loops | r_b r_c <= 4 at **0.01 T** | at 0.1 T | at 0.001 T | r_u <= 4 at 0.01 T | r_u <= 6 at 0.01 T |
| --- | --- | --- | --- | --- | --- | --- |
| N | 86 | **0.512** | 0.895 | 0.174 | 0.558 | 0.581 |
| F | 90 | **0.544** | 0.978 | 0.189 | 0.656 | 0.711 |
| W (not in the rule) | 44 | 0.432 | 0.773 | 0.023 | 0.568 | 0.682 |

Per scale, r_b r_c <= 4 at 0.01 T, as passing share (loops); W's scales are about a tenth smaller:

| Arm | 0 | 11 px | 22 px | 45 px | 89 px | 179 px | 357 px |
| --- | --- | --- | --- | --- | --- | --- | --- |
| N | 0 (33) | 0.12 (8) | 0.78 (9) | 1 (10) | 1 (13) | 1 (7) | 1 (6) |
| F | 0.04 (23) | 0.19 (16) | 0.57 (14) | 1 (13) | 1 (14) | 1 (4) | 1 (6) |
| W | 0 (13) | 0.50 (2) | 0 (2) | 0.30 (10) | 0.89 (9) | 0.67 (3) | 1 (5) |

- **Validity:** in the checked loop (17 in each arm) all 8 channels' computed maps equal the run's own change, to at worst
  3.5e-7 (N), 3.7e-7 (F) and 3.7e-7 (W) of the peak.
- **Correction (2026-12-27, after review):** the first version checked channel 0 only, and skipped the check when the sampling
  missed that loop. It also read the shares at rank <= 4 and <= 6 from ranks 4 and 6 alone, although the largest error can grow with
  the rank. All three arms were traced again: every loop's trace is byte-identical to the first one's. The shares were made
  again from the stored errors of each loop; 21 loops computed again gave exactly the stored errors. **One figure changes:** arm N at
  0.1 T has r_u <= 4 in 0.919 of its loops, not 0.907 (scale 0: 0.788, not 0.758). Every figure in the tables above stands.
- **Arm W**, chosen after seeing N and F: the same sky and settings as N, 8 channels of 95 MHz from 0.95 GHz (the full L band),
  every eighth loop. It was added because the rule's cut has a band of only 11 %, which favours the idea.
- **Why it splits by scale:** a large scale's kernel removes the long baselines, where the channels' beams differ most. At
  scale 0 nothing is removed, and the beams stretch with wavelength, so few patterns do not describe them.

## What it could save

At most half of the transforms on about half of the loops: 16 transforms become 8 (4 forward, 4 inverse) when the product is
4, and no scheme knows beforehand which loops qualify. That is about a quarter of a phase that takes 41 % of the container cut and
16 % of the run on D: at best about 10 % and 4 % of those runs, before the cost of finding the patterns. It is an estimate from
transform counts, not a timing, and holds only for joined multiscale runs, which are not a default.

## Real case (rule frozen before the run)

[`nash.sh`](results/low-rank-624/nash.sh): ESO 137-006, 4096 x 4096 of 1.5 arcsec, 8 joined channels over the full band,
`-fit-spectral-pol 2`, about 80 loops. It is not timed, so it does not need the host alone. It builds gemclean with
[`trace.patch`](results/low-rank-624/trace.patch), which only writes files.

- **Go on** (write a design): the share with r_b r_c <= 4 at 0.01 T is above 0.5, and the validity check holds.
- **Close as null:** otherwise.

Arm W has the same width of band, so the expected outcome is null.

## Real case: result (nash, 2026-12-28)

**Null, by the frozen rule. Close the idea.** Over 79 loops, the share of loops with r_b r_c <= 4 at 0.01 T is **0.139**, against
the 0.5 the rule asks for. The validity check holds: in the checked loop, all 8 channels' computed maps equal the run's own
change to at worst 3.1e-7 of each channel's peak (limit 1e-4). The outcome is the one expected from arm W.

| Tolerance T | pair r_b r_c <= 4 | map rank <= 4 | map rank <= 6 |
|---|---:|---:|---:|
| 0.1 | 0.620 | 0.823 | 0.975 |
| **0.01 (the rule)** | **0.139** | 0.215 | 0.342 |
| 0.001 | 0.000 | 0.000 | 0.076 |

Run: [`nash.sh`](results/low-rank-624/nash.sh) on nash, main `cf8c5883` with `trace.patch`, ESO 137-006 (`dev-img-eso-src`,
823,500 rows, 512 channels into 8), shared hold, started 06:21 SAST and ended 09:33 (3 h 12 min wall, 21.3 GB peak RSS;
not a timing). Receipts in [`results/low-rank-624/nash-20261228/`](results/low-rank-624/nash-20261228/): `score.json` (per
loop and per scale), `score.log`, `img-mask.json`. Run root on nash: `~/rang-data/outputs/20261228-r624`.
