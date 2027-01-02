# KCROSS with a central flagged block (#771), glacier 2027-01-02

`probe.py` (run from the main checkout, `snel._core` built 2026-12-21 from 0.7.0's code): `cal_pol.kcross_solve`,
4 antennas, one interval, L band 856-1712 MHz, noiseless 3C 286-like model, 30 true delays uniform in +-20 ns
(seed 771), the middle fraction of the channels skipped.

| channels | 0-82 % lost | 84 % | 86 % | 88 % | 90 % | 95 % |
|---|---|---|---|---|---|---|
| 4,096 | 0.000 ns | 1.266 | 1.254 | 1.241 | 1.229 | 2.396 |
| 32,768 | 0.000 ns | 1.266 | 1.254 | 1.241 | 1.229 | 2.396 |

Worst error over the 30 delays; none flagged. A first pass (12 delays; 4,096, 16,384 and 32,768 channels; 0-90 %)
gave 0.000 up to 80 % and 1.229 ns at 90 % for all three. Noise and weights not tried.
