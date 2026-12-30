# #32 and #157: time and memory pairs on nash (2026-12-29)

main 3e3cedac3 (with #32's joined major cycles and fast sub-minor loop, and #157's leaner joined Stokes I and `-reorder` buffers) against 72c1b796 (before both). Host nash, exclusive under heavy_lock, `-j 16`, nice 19, ionice -c3, 3 rounds with the arm order rotated. Input `dev-img-3k.ms` (dev fixture). Script `chain2.sh`, log `chain.log`; run root `~/rang-data/outputs/20261229-pairs32/` (runs2/, `/usr/bin/time -v` per run).

Common: `-size 3072 3072 -scale 3asec -field 3 -data-column CORRECTED_DATA -no-update-model-required -channels-out 8 -join-channels -mgain 0.9 -auto-mask 5 -auto-threshold 3 -niter 20000 -j 16`.

Medians of 3 rounds:

| arm | wall | CPU (user+sys) | max RSS | wall / base | RSS / base |
| --- | ---: | ---: | ---: | ---: | ---: |
| base, -pol I | 310.2 s | 3575 s | 14.87 GB | 1 | 1 |
| main, -pol I | 305.6 s | 3541 s | 14.57 GB | 0.985 | 0.980 |
| main, -pol I -reorder | 355.9 s | 3647 s | 14.19 GB | 1.147 | 0.954 |
| base, -pol IQUV | 1250.2 s | 12101 s | 5.15 GB | 1 | 1 |
| main, -pol IQUV | 1228.2 s | 12058 s | 5.00 GB | 0.982 | 0.971 |

Spread between rounds: under 1 % except base I round 1 (339 s, the first run of the chain).

Reading: on this cut main is 1.5-2 % faster and holds 2-3 % less than before #32 and #157; `-reorder` saves another 2.6 % of memory for 16 % more wall. These are the first nash numbers for both issues; no claim beyond this cut. The IQUV runs hold less than Stokes I because IQUV streams its planes (#32).

## The `-reorder` cost: base with `-reorder` against main with `-reorder` (2026-12-29, nash)

Same cut, flags and host as above, `-pol I -reorder` in both arms, exclusive under heavy_lock, `-j 16`, 3 rounds alternated (base first). Script `night1229b.sh`, log `chain-b.log`; run root `~/rang-data/outputs/20261229-night/reorder/`.

| arm | wall per round (s) | median | user+sys (median, s) | CPU used | max RSS |
|---|---|---:|---:|---:|---:|
| base 72c1b796, -reorder | 342.4, 309.7, 307.9 | 309.7 | 3565 | 1043-1155 % | 14.86 GB |
| main 3e3cedac3, -reorder | 357.3, 348.9, 352.2 | 352.2 | 3602 | 1010-1030 % | 14.18 GB |

- **Measured:** on this cut, main with `-reorder` takes **1.137** times the wall of base with `-reorder`, with **0.954** of the memory and about the same CPU time (+1 %) on fewer cores (about 10.2 instead of 11.5).
- **Base is no control for the reordering.** Its log says `warning: -reorder is ignored with one polarisation (it acts on several -pol entries)`: before 0f9aaf75b the option did nothing in joined Stokes I, so base with and without it taking the same wall (309.7 and 310.3 s) is what an option without effect gives. Main prints no such warning and does reorder. Whether the 14 % is a fault or the price of the option is therefore undecided.
- The imager's own progress lines (round 2) put most of it before the first major cycle ends: cycle ends at 81.1, 130.6 and 219.1 s in main against 68.1, 111.1 and 194.7 s in base, total wall 346.5 against 309.3 s. A per-stage profile of main with and without `-reorder` would say where; **the cause is not known.**
- Not a claim beyond this cut. `-reorder` is optional and off by default; the docs should give its cost.

### Profile of main with and without `-reorder` (2026-12-30, nash)

One exclusive pair, main 3e3cedac3, the same joined Stokes I command at `-j 16`, with `SNEL_GEMCLEAN_TRACE=1` and `SNEL_WGRIDDER_TIMING=1` ([`prof157/`](prof157/): script, chain log, both stderr files). One round only, so the numbers are a diagnosis, not a timing.

Each “after” row sums the time from each occurrence of the named marker to the next
`gemclean trace` line. The `residual: grid` and `cycle N: minor` markers record the
end of the grid and the minor cycle, respectively. The w-gridder times come from
its own timers and can overlap these intervals.

| | without | with `-reorder` | difference |
| --- | ---: | ---: | ---: |
| wall | 308.6 s | 354.6 s | +46.0 s (1.149) |
| CPU | 1140 % | 1021 % | |
| peak RSS | 13.9 GiB | 13.5 GiB | -0.4 |
| after `residual: grid` | 72.1 s | 103.8 s | +31.7 |
| after `wgridder layout` | 21.8 s | 32.1 s | +10.3 |
| after `cycle N: minor` (cycles 1-3) | 0.6 s | 2.4 s | +1.8 |
| w-gridder vis2dirty, its own phases | 132.0 s | 135.2 s | +3.2 |
| w-gridder dirty2vis | 41.2 s | 40.9 s | -0.3 |

The intervals after `residual: grid` and `wgridder layout` account for about
42 s of the 46 s increase in wall time. The w-gridder's own totals rose by about
3 s and CPU use fell from 1140 to 1021 %. **We withdraw the attribution to
visibility preparation**, which was not separately measured. The cause remains unknown.
The next step for #157 is to time visibility preparation directly in both arms.
