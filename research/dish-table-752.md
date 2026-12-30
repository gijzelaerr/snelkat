# MeerKAT dish positions and their effect on simulations (#752)

2026-12-30 · Owner approved generating the table from real ANTENNA tables.
Implemented and measured locally on glacier (Windows), base `5bd1022bd`.

**Simulated visibilities change even without M022 and M023.** A1 small
omits both, yet 2,526,448 of 3,194,880 complex samples change. Its largest
baseline UVW change is 0.09310 m. The change affects new simulations and
their derived products. Existing observations carry their own positions.

## Source and diagnosis

The simulator used an old simms layout from 2018. Relative to the names in
MeerKAT data, it exchanged M022 and M023 and placed the array centre
35.26823 m away. Smaller dish-specific differences remain after correcting
both. The historical cause of the offsets and swap in the old layout is
unknown.

The [CSV](results/dish-table-752/dishes-1752217944.csv) comes from a
read-only extraction of block 1752217944's 64 ANTENNA rows with
[the extractor](results/dish-table-752/dish_table.py) (reformatted with ruff here; the run on nash used the bytes whose SHA-256 is in the provenance) and python-casacore
3.8.1. The [archived provenance](results/dish-table-752/provenance-subset.json)
includes block paths, table digests and four further blocks (1680455600,
1747682474, 1726220298 and 1752418159). Each dish occurs in three to five
blocks, with maximum reported separation 0.0 m. The blocks most likely
copy one SARAO catalogue. This is what MeerKAT data carries. It does
not establish independently measured positions. Only the local files
were used here.

[write_itrf.py](results/dish-table-752/write_itrf.py) sorts by dish name,
rounds XYZ to 0.0001 m and omits trailing fractional zeros as before.
All 192 coordinates were checked against the CSV and the archived ANTENNA
rows. The largest coordinate rounding error was 0.00004995 m. Both
[the repository table](../data/meerkat.itrf.txt) and
[the package table](../python/snel/data/meerkat.itrf.txt) have six
tab-separated fields, LF endings, 13.5 m diameters and ALT-AZ mounts.
Their bytes were compared directly. The [old table](results/dish-table-752/meerkat.itrf.old.txt)
matches the base file (SHA-256
`cbca5dbe41867fd29878302c3f79f2e8e90fa2278677a2bc7f72ce791fb9e638`).

## Old and new ITRF coordinates

The common shift is the mean **new minus old** XYZ over all 64 dishes,
**(+28.2481422, +11.0532234, −17.9921234) m**. Swapping two labels
preserves the centroid. The last column is the length of the same-name
difference after subtracting that vector. The
[comparison script](results/dish-table-752/compare_tables.py) prints these
rows and saves the residual vectors and closest matches in
[compare.json](results/dish-table-752/compare.json).

After translation, the nearest old dish to new M022 is M023 (0.01647 m)
and the nearest to new M023 is M022 (0.06808 m). Every other dish matches
its own name. Across those 64 nearest matches the median distance is
0.03504 m. The three largest are M006 (0.3130 m), M038 (0.2388 m) and
M047 (0.1849 m).

| Dish | Old X Y Z (m) | New X Y Z (m) | Residual (m) |
| --- | --- | --- | ---: |
| M000 | 5109243.2462 2006797.8657 -3239112.7373 | 5109271.4974 2006808.8930 -3239130.7361 | 0.0269 |
| M001 | 5109256.5818 2006813.1682 -3239082.1260 | 5109284.8541 2006824.2217 -3239100.1265 | 0.0256 |
| M002 | 5109243.9171 2006772.4952 -3239127.3403 | 5109272.1993 2006783.5460 -3239145.3300 | 0.0342 |
| M003 | 5109266.6570 2006744.4674 -3239108.2839 | 5109294.9286 2006755.5099 -3239126.2662 | 0.0276 |
| M004 | 5109263.6398 2006681.9128 -3239151.9405 | 5109291.9021 2006692.9680 -3239169.9464 | 0.0199 |
| M005 | 5109241.7033 2006696.4329 -3239178.0780 | 5109269.9751 2006707.4932 -3239196.0735 | 0.0249 |
| M006 | 5109205.7120 2006772.4085 -3239188.9832 | 5109233.7178 2006783.3452 -3239206.8152 | 0.3130 |
| M007 | 5109180.9980 2006685.9930 -3239281.3577 | 5109209.2635 2006697.0723 -3239299.3667 | 0.0356 |
| M008 | 5109120.0771 2006657.8872 -3239395.4414 | 5109148.3564 2006668.9215 -3239413.4522 | 0.0410 |
| M009 | 5109151.7501 2006805.5465 -3239254.3189 | 5109180.0352 2006816.6101 -3239272.3224 | 0.0400 |
| M010 | 5109065.2871 2006831.4555 -3239375.9048 | 5109093.5566 2006842.5269 -3239393.9239 | 0.0389 |
| M011 | 5109141.8763 2006857.1541 -3239238.0548 | 5109170.1806 2006868.2361 -3239256.0121 | 0.0721 |
| M012 | 5109113.9889 2006906.3786 -3239252.0776 | 5109142.2473 2006917.4374 -3239270.0826 | 0.0174 |
| M013 | 5109067.1981 2006991.9931 -3239274.0359 | 5109095.4332 2007003.0195 -3239292.0873 | 0.0664 |
| M014 | 5109101.8514 2007052.7292 -3239181.1996 | 5109130.1105 2007063.7808 -3239199.2244 | 0.0345 |
| M015 | 5109158.4813 2006999.7369 -3239123.5157 | 5109186.7468 2007010.7929 -3239141.5085 | 0.0176 |
| M016 | 5109146.0089 2007078.1213 -3239094.9384 | 5109174.2679 2007089.1719 -3239112.9349 | 0.0120 |
| M017 | 5109212.7092 2007009.1673 -3239031.2180 | 5109240.9539 2007020.2447 -3239049.2192 | 0.0261 |
| M018 | 5109183.9326 2006897.0427 -3239146.3960 | 5109212.2308 2006908.0826 -3239164.3812 | 0.0523 |
| M019 | 5109141.9161 2006950.4032 -3239180.4917 | 5109170.1720 2006961.4614 -3239198.4921 | 0.0124 |
| M020 | 5109161.8663 2006878.9912 -3239192.8000 | 5109190.1342 2006890.0452 -3239210.7864 | 0.0206 |
| M021 | 5109291.0346 2006507.5012 -3239215.5798 | 5109319.2750 2006518.5606 -3239233.6196 | 0.0487 |
| M022 | 5109387.5800 2006517.0932 -3239055.8123 | 5109501.2780 2006507.2823 -3238950.5448 | 151.4263 |
| M023 | 5109473.0190 2006496.2316 -3238932.5648 | 5109415.8382 2006528.1891 -3239073.8565 | 151.4526 |
| M024 | 5109535.4460 2006544.3017 -3238803.5868 | 5109563.6943 2006555.3871 -3238821.5631 | 0.0359 |
| M025 | 5109509.7000 2006715.8524 -3238738.7384 | 5109537.9663 2006726.9236 -3238756.7407 | 0.0275 |
| M026 | 5109381.6007 2006754.6457 -3238918.9632 | 5109409.8809 2006765.7592 -3238936.9514 | 0.0684 |
| M027 | 5109312.2349 2006877.3136 -3238953.9012 | 5109340.5069 2006888.3619 -3238971.9275 | 0.0420 |
| M028 | 5109315.2696 2006780.0367 -3239008.9417 | 5109343.5173 2006791.0743 -3239026.9717 | 0.0410 |
| M029 | 5109311.4930 2006738.1555 -3239040.7898 | 5109339.7482 2006749.2163 -3239058.7646 | 0.0202 |
| M030 | 5109329.2508 2007024.5085 -3238835.8675 | 5109357.5053 2007035.5728 -3238853.8763 | 0.0210 |
| M031 | 5109292.2496 2007090.8821 -3238853.3144 | 5109320.5351 2007101.9369 -3238871.3346 | 0.0468 |
| M032 | 5109252.5743 2007305.9350 -3238782.9734 | 5109280.8187 2007317.0134 -3238800.9988 | 0.0419 |
| M033 | 5109533.1459 2007544.4614 -3238189.1768 | 5109561.4112 2007555.5083 -3238207.1742 | 0.0190 |
| M034 | 5109194.7659 2007172.1120 -3238959.0568 | 5109223.0448 2007183.1622 -3238977.0475 | 0.0309 |
| M035 | 5109112.9398 2007170.4125 -3239090.8880 | 5109141.2054 2007181.4666 -3239108.9063 | 0.0315 |
| M036 | 5109060.3518 2007152.0037 -3239185.6679 | 5109088.6290 2007163.0767 -3239203.6304 | 0.0460 |
| M037 | 5108984.2505 2007113.5635 -3239331.2502 | 5109012.5101 2007124.6149 -3239349.2358 | 0.0133 |
| M038 | 5108993.1378 2006937.6651 -3239425.6168 | 5109021.1944 2006948.6299 -3239443.4971 | 0.2388 |
| M039 | 5108967.5628 2006971.0624 -3239445.5481 | 5108995.8415 2006982.1189 -3239463.5814 | 0.0514 |
| M040 | 5109012.6197 2006687.2346 -3239548.4941 | 5109040.8639 2006698.3280 -3239566.5034 | 0.0439 |
| M041 | 5109130.4265 2006453.4935 -3239504.0997 | 5109158.6857 2006464.5311 -3239522.0884 | 0.0194 |
| M042 | 5109252.1047 2006421.5787 -3239330.2606 | 5109280.3570 2006432.6366 -3239348.2271 | 0.0264 |
| M043 | 5109505.3576 2006232.9659 -3239043.1579 | 5109533.6130 2006244.0292 -3239061.1446 | 0.0136 |
| M044 | 5109944.4442 2006119.3316 -3238413.5477 | 5109972.6994 2006130.3757 -3238431.5218 | 0.0214 |
| M045 | 5110128.8126 2005185.3941 -3238700.8732 | 5110157.0953 2005196.4430 -3238718.8431 | 0.0413 |
| M046 | 5110695.4515 2005800.6404 -3237420.2880 | 5110723.7009 2005811.6971 -3237438.2906 | 0.0111 |
| M047 | 5109303.6363 2006209.1645 -3239378.8588 | 5109331.7460 2006220.1314 -3239396.7639 | 0.1849 |
| M048 | 5111627.0100 2004728.6922 -3236615.1496 | 5111655.2609 2004739.7495 -3236633.1052 | 0.0369 |
| M049 | 5110859.8592 2003567.5587 -3238556.2616 | 5110888.0666 2003578.5873 -3238574.2545 | 0.0476 |
| M050 | 5109685.4311 2004775.3980 -3239658.2787 | 5109713.6535 2004786.4686 -3239676.2401 | 0.0437 |
| M051 | 5109283.1117 2005908.8575 -3239595.5034 | 5109311.3515 2005919.9351 -3239613.4750 | 0.0329 |
| M052 | 5109011.1679 2006078.2881 -3239923.1199 | 5109039.4227 2006089.3084 -3239941.0733 | 0.0513 |
| M053 | 5108720.4025 2006611.3984 -3240059.3351 | 5108748.6557 2006622.4710 -3240077.3205 | 0.0211 |
| M054 | 5108786.2401 2007564.0307 -3239366.6432 | 5108814.4520 2007575.0842 -3239384.6676 | 0.0485 |
| M055 | 5108946.4049 2007981.3093 -3238852.3003 | 5108974.6633 2007992.3399 -3238870.2867 | 0.0255 |
| M056 | 5108974.9681 2008418.6174 -3238532.5051 | 5109003.2002 2008429.6694 -3238550.4782 | 0.0249 |
| M057 | 5110765.2696 2007721.0728 -3236121.9314 | 5110793.5210 2007732.1494 -3236139.9716 | 0.0536 |
| M058 | 5109580.3844 2009953.5890 -3236618.1996 | 5109608.6659 2009964.6397 -3236636.2094 | 0.0378 |
| M059 | 5108354.3753 2010418.1312 -3238283.6510 | 5108382.6181 2010429.2325 -3238301.7020 | 0.0762 |
| M060 | 5107225.7690 2009688.3025 -3240524.6007 | 5107254.0135 2009699.3572 -3240542.5873 | 0.0068 |
| M061 | 5108250.2917 2006399.0679 -3240938.8982 | 5108278.5592 2006410.1369 -3240956.8853 | 0.0255 |
| M062 | 5108685.7928 2005039.9408 -3241093.8176 | 5108713.9824 2005051.0165 -3241111.8291 | 0.0656 |
| M063 | 5109720.3198 2003320.2326 -3240520.8836 | 5109748.5263 2003331.2320 -3240538.8537 | 0.0715 |

## What changes in simulated data

Both runs used `snel.simtruth.design("small")`, every fourth dish starting
at M000, 120 cross baselines, 64 channels across 856–1712 MHz, four
correlations and 104 integrations of 8 s starting with the scan at
2024-08-18 19:09 UTC. The Jones, sky, interference and noise seeds were
20261116, 20261117, 20261118 and 20261119 respectively. The script uses
`simtruth.geometry` and the `simtruth_ms._chunk` worker in memory, four
integrations per chunk. No Measurement Set was written. Only the table
path changed between arms.

For each baseline the script subtracts the two **row** UVW vectors
(antenna 1 minus antenna 2) and takes the maximum Euclidean norm over time.
The 120 values in metres are in `small_data.max_uvw_norm_m_by_baseline`
in [compare.json](results/dish-table-752/compare.json).

| A1 small quantity | Measured difference |
| --- | ---: |
| Smallest baseline maximum, M004–M012 | 0.005383 m |
| Median baseline maximum | 0.042080 m |
| Largest baseline maximum, M032–M052 | 0.093101 m |
| Separate maxima of absolute Δu, Δv, Δw | 0.073743, 0.081416, 0.077765 m |
| Largest absolute wrapped parallactic angle change over dishes and times | 2.50977 × 10⁻⁷ rad (0.05177 arcsec) |
| Changed complex64 DATA samples and largest absolute difference | 2,526,448 of 3,194,880, 4.59940 Jy |
| Same noise with interference events removed in both arms | 2,435,131 of 3,194,880, 0.015421 Jy |

A common translation cancels in a baseline. The remaining relative
offsets change the projected UVW and therefore the phases of off-axis
sources. The parallactic angle uses each dish's absolute geodetic
position. Simulated interference also uses local baseline lengths and
geometric delays (`enu_baselines` and `rfi_chunk`). Removing just those
events isolates their effect on the large DATA difference. Counts compare
complex values directly, with one sample per row, channel and correlation.

### Including the swapped pair

A separate control uses M000, M022 and M023 at the first target
integration (scan 4), with the same small sky and band. It predicts the sky
alone, before gains, noise or interference. For the relabelled comparison,
the old table is read in order 000, 023, 022 before prediction. This
reverses the old pair's baseline direction and keeps each complex
correlation in the appropriate orientation.

| Quantity | Same names | After relabelling |
| --- | ---: | ---: |
| M000–M022 UVW change (m) | 151.42644 | 0.03101 |
| M000–M023 UVW change (m) | 151.45243 | 0.08256 |
| M022–M023 UVW change (m) | 302.87886 | 0.07852 |
| Maximum absolute wrapped angle change (rad) | 5.72692 × 10⁻⁵ | 9.48690 × 10⁻⁹ |
| Maximum absolute sky visibility change (Jy) | 1.72625 | 0.006146 |
| Changed complex samples | 768 of 768 | 768 of 768 |

## Reproduction and consumers

Run from this worktree on glacier. The specified venv is editable against
`merge-batch82`. Extending the package search path makes its existing
`_core.pyd` available for the component predictor while both Python modules
and the table come from this worktree. No extension was built. The run used
Python 3.13.16, NumPy 2.5.5, Astropy 8.0.3 and astropy-iers-data
0.2026.12.28.0.32.20. The extension SHA-256 was
`cb29f1d17fd54d955646ca0de2337bde96741cff4d1c829e2296dd6bb84de85c`.

```powershell
$py = 'D:\rang\build\merge-batch79\venv\Scripts\python.exe'
$env:PYTHONPATH = 'python'
$env:OPENBLAS_NUM_THREADS = $env:OMP_NUM_THREADS = $env:RAYON_NUM_THREADS = '1'
& $py research/results/dish-table-752/write_itrf.py
& $py -c "import pkgutil, runpy, snel; snel.__path__ = pkgutil.extend_path(snel.__path__, snel.__name__); runpy.run_path('research/results/dish-table-752/compare_tables.py', run_name='__main__')"
```

With a matching installed extension the last line can be shortened to
`python research/results/dish-table-752/compare_tables.py`.

- `core/src/snelclean/sim.rs` (formerly `gemclean`) and the four
  `clean_*` examples with `include_str!` take the repository file on
  rebuild. The FFT layout benchmark's build script copies it and declares
  it as a rebuild input. No Rust edit was needed.
- `examples/gemclean_bench_simulate.py` and `examples/simulate_df5_field.py`
  read the repository file. A1 and other `simtruth.antenna_table` callers
  read the package copy. The interactive
  [interferometer](../docs/_extra/interferometer/index.html) had a literal
  array. The writer regenerates it and all 192 values were checked.
- No test expected an old numerical position. `test_cal_pol.py` compares
  angle paths at the same input positions and keeps separate casacore
  cases. `test_v3_intro.py` checks the copies, shape, first name, diameter
  and row count. `test_w4_5_release.py` checks the packaging, attribution
  and six fields. `test_a1_simtruth.py` derives its predictions from the
  simulated geometry. No expectation or tolerance was changed.

## Checks on glacier

Rerunning both scripts reproduced the tables, HTML and JSON byte for byte.
The 64 printed rows matched this note. Ruff lint and format passed for the
two new scripts and the usual `python examples tests` paths. All three
`cargo fmt --check` commands passed. Git whitespace checks passed with
the extractor's CRLF record endings recognised for the archived CSV alone.
The sandbox blocked the shared lock before pytest started. No Rust build,
Clippy, Rust tests or full check ran here.

## For an issue

`docs/licence.md`'s paragraph on the antenna tables should say plainly which tables ship (filed separately).

## State at merge (2026-12-30)

- The extraction on nash ran the extractor whose SHA-256 is in `provenance-subset.json`; the committed `dish_table.py` and `test_dish_table.py` are the same code reformatted with ruff 0.17.3.
- **Output-hash references renewed on both platforms** (owner's yes, 2026-12-30). Before recording, the gate passed on the old table with this branch's code on glacier (win32-amd64-ucrt10.0.26100, reference 079b840a) and on nash (linux-x86_64-glibc2.39, reference 6052f6ab). With the new table, 106 of 335 hashes per platform change: ms:UVW and ms:DATA at generate and everything downstream; the cases and keys are unchanged. The gain-hash gate has no input from this table and passes unchanged.
- **Carry-over rule:** this merge changes only the table that `snel.simtruth`/`simtruth_ms`, SnelClean's compiled-in simulator, the examples and the documentation read, plus the gate's references. Calibration and imaging of real data take positions from the Measurement Set. The 0.8.0 timing runs on nash (§11, §12, L-band, the #605 rows, uhf-d) use their own builds of 5bd1022bd on real data, so nothing they time or score changes.
