Candidate 5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b (declares 0.7.0) / WSClean 3.8

Round 1 at 16 threads, matched accuracy, the same image
{"sigma_jy": 0.0009593627479741225, "dirty_check": {"file": "/home/gijs/rang-data/outputs/20261231-g7s12/GD-j16-r1/g-dirty.fits", "linf_over_peak": 6.904045832951531e-08}, "pairs": {"WM38-GC": {"restored_rms_over_sigma": 0.02330856347353199, "restored_largest_jy": 0.002416023512820692, "dq_over_q": 0.0029884234900685526, "inner_peak_change_jy": 0.0005446124583671219, "same_image": true}}}

### -j 16

| Arm | Wall s | CPU s | Memory GB | Failed |
|---|---|---|---|---|
| gem | 169.9 [169.9-173.2] | 2187.9 [2175.2-2235.6] | 13.1 [13.1-13.1] | 0 |
| 38 | 274.6 [272.0-275.6] | 1655.5 [1654.3-1661.6] | 16.5 [16.5-16.6] | 0 |

gem/38 gem faster 

Paired median [range] and §6 ratio [range]

- wall 0.6185 [0.6162, 0.6370]; 0.6185 [0.6162, 0.6370]
- cpu 1.3167 [1.3139, 1.3514]; 1.3216 [1.3091, 1.3514]
- mem 0.7905 [0.7899, 0.7911]; 0.7911 [0.7892, 0.7912]

### -j 1

| Arm | Wall s | CPU s | Memory GB | Failed |
|---|---|---|---|---|
| gem | 2095.5 [2094.8-2096.4] | 2030.6 [2029.7-2031.0] | 12.8 [12.8-12.8] | 0 |
| 38 | 1668.5 [1667.2-1669.8] | 1612.9 [1612.2-1614.7] | 8.1 [8.1-8.1] | 0 |

gem/38 38 faster 

Paired median [range] and §6 ratio [range]

- wall 1.2556 [1.2550, 1.2574]; 1.2560 [1.2545, 1.2574]
- cpu 1.2584 [1.2576, 1.2598]; 1.2590 [1.2570, 1.2598]
- mem 1.5815 [1.5778, 1.5815]; 1.5815 [1.5778, 1.5815]
