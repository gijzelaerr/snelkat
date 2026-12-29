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

- Main against base, both with `-reorder`: wall **1.137**, RSS **0.954**.
- Base with `-reorder` (309.7 s) takes the same wall as base without it (310.3 s, from the table above): before #157, reordering cost nothing here.
- So the 15-16 % is not the cost of reordering. It came with #157's leaner `-reorder` buffers: the same CPU time (+1 %) spread over fewer cores (about 10.2 instead of 11.5), which saves 0.68 GB. Which step waits is not measured; the cause is not known.
- Not a claim beyond this cut. For #157: the saving of `-reorder`'s buffers costs wall on nash, and a fix should keep both.
