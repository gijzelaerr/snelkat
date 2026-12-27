<!-- SPDX-License-Identifier: MIT -->
# A bandpass smoother that follows the noise (issue #91, second attempt)

Status: **proposed 2026-12-27**, frozen before the held-out measurement. Results
go under "Measured result"; nothing above it changes except by a dated,
labelled amendment.

## 1. Question

The first attempt (branch `bandpass-smooth-91`, b66bb1c6, not merged) failed
its rule because both smoothers had a fixed stiffness. A degree-12 polynomial
could not follow the bandpass at SNR 20 per channel, and a 5-channel median
left too much noise and filled gaps badly. Does a smoother that picks its
stiffness per row from the data keep the gain at low SNR without harm at high
SNR?

## 2. Change

After the per-channel solve, for each solution interval, antenna and hand:

1. divide out the row's strongest delay (FFT peak), so the complex values can
   be fitted directly, with no phase unwrapping (which fails at low SNR);
2. fit the complex values on the unflagged channels by penalised least squares
   on second differences, the penalty weight chosen by generalised
   cross-validation (Craven & Wahba 1979) over 10^-3 to 10^8;
3. fill flagged channels between the first and last unflagged one with a
   straight line between their smoothed neighbours;
4. put the delay back.

Arm `gcv` is this. Arm `gcv_common` first divides each row by the antennas'
median amplitude shape. The simulation gives every antenna the same band-edge
roll-off, which real receivers have only roughly, so `gcv_common` is favoured
here: it is **reported, not eligible to ship** from this note.

**Development, not evidence.** Built on the first attempt's own data (seeds
20261911-4, already read). One design step came from it: with the fit itself
filling the gaps, S3 failed at σ 0.01 and 0.05 (gap p95 0.149 and 0.176 against
0.101 and 0.117 for `fillgaps`), because a second-difference fit continues the
slopes at a gap's edges and overshoots. Hence step 3. After it every gate
passed on that data.

## 3. Rule (frozen)

Measured by `results/bandpass-smooth-91b/meas91b.py` as committed with this
note: the first attempt's gaps, gauge and error measure, on two new
realisations, `simtruth_ms generate full --seeds S,S+1,S+2,S+3 --scans 1
--max-per-scan 1` with S = 20262911 and S = 20263911, noise σ = 0.01, 0.05 and
0.2 of |B| per channel.

| Gate | Limit |
| --- | --- |
| S1 noise | median error on unflagged channels ≤ 0.7 × per-channel at σ 0.05 and 0.2, ≤ 1 × at σ 0.01 |
| S2 bias | p95 error on those channels ≤ per-channel, at every σ |
| S3 gaps | p95 error on the interior gap channels ≤ `fillgaps: 70`, at every σ |

Outcomes: 1. `gcv` passes every gate at every σ on both seeds: it is added as
an opt-in B key, absent by default (configurations hash and run as before),
with no claim about images. 2. It fails any: not added, the failing gate is
recorded, and the issue is recommended for closing as null.

## 4. What this cannot show

The truth here is `simtruth`'s model of a bandpass: 256 channels of 3.34 MHz,
1-4 % ripple. It holds no narrow real features (resonances, the 962 MHz step on
UHF run D). Whether B noise reaches a target image at all is a full-chain,
real-data read. Both come before any default.
