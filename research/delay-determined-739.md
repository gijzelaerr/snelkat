# When do the data determine a delay? (#739)

2027-01-02, cloud. **Design, no solver code.** It follows three reviews of #769, in which a fixed limit on the
channels' response kept letting wrong delays through and flagged good ones. That limit is gone from #769.
Everything here is simulated. It needs a review before code, and the owner's yes before it flags by default.

## The question

Two delays `d` apart differ in the data only as far as the response of the channels to `d` is below 1:
`P(d) = |Σ W exp(2πi f d)| / Σ W`, with `W = Σ w |m|²` the information in a channel. So two things
decide whether the best delay is the right one: `P` at the other delays allowed, and the signal to noise.

**Why a fixed limit on `P` fails.** At `P = 0.97` the two delays cannot be told apart at a total signal to noise
of 5, and easily at 50. One limit is wrong in one of the two cases, whatever its value.

## Proposed test, per antenna and hand

1. **Weight the channels.** Take `Σ w conj(m) V` per channel, not divided by `Σ w` (#770). Its peak over
   delay, `G = |Σ …|² / Σ W`, is the signal to noise squared that the delay explains.
2. **Refine before comparing.** Evaluate the peak and its rivals at the channels' own frequencies, in steps of 1/64 of
   `1 / bandwidth` or with a few Newton steps. The present grid has steps of 1/8. Its loss between two points is larger than the
   difference between rivals when `P` is near 1.
3. **Chance of a wrong peak.** For each later peak of `P` inside the allowed delays, the chance that noise
   puts it above the true one has a closed form (two correlated signals of unknown phase, Stein 1964):
   `Q1(a, b) − ½ exp(−(a² + b²)/2) I0(ab)`, with `a², b² = G/2 (1 ∓ √(1 − P²))`. Their sum is an upper
   limit that counts the number of peaks searched. Flag above 1 %. An exact repeat has `P = 1` and a chance of
   one half, so it is always flagged and needs no rule of its own.
4. **Allowed delays.** The caller gives them. K and KCROSS: the search window, half a turn per spacing. Sd
   starts from zero and has no limit today, so its prior must be stated, for example the largest residual delay
   expected after K. One channel gives a phase only; Sd may keep that phase, marked as such.

## The antennas together

Counting channels per antenna is not enough. If baselines 0-1 and 2-3 have five channels and 1-2 has one,
antennas 2 and 3 can shift together without any change in the data.

- A baseline links two antennas only if its own channels pass the test. Antennas without such a path to the
  reference antenna are flagged. This is strict: a group of weak baselines may fix a delay together, and is flagged.
- The test uses the delay against the reference antenna that the solve ends with, not the one asked for.
- With several delay bins, the search for a start over other antennas goes bin by bin.
- After the iterations, `G` and `P` are taken from the data corrected with the solution, per hand. Rows that cancel each
  other then show as a low `G`.

## Trial of the test

400 noise draws each, one baseline, 1 MHz channels, `research/results/delay-739/probe.py`. "Predicted" is the summed chance of step 3.

| Case | s/n per channel | Wrong | Predicted | Kept | Kept and wrong |
| --- | --- | --- | --- | --- | --- |
| 1021 and 1037 MHz, ±62.5 ns | 20 | 0.59 | 0.50 | 0 | 0 |
| 1000, 1002, 1004, 1006 MHz, 499.8 ns | 20 | 0.72 | 0.89 | 0 | 0 |
| the same, allowed ±200 ns, 150 ns | 20 | 0 | 0 | 1 | 0 |
| half the band at 3, half at 0.25 | | 0 | 0 | 1 | 0 |
| 1000, 1002, 1002.2, 1013.2 MHz, 100 ns | 20 | 0 | 0 | 1 | 0 |
| first and last 4 of 64 | 20 | 0 | 0 | 1 | 0 |
| | 10 | 0.007 | 0.019 | 0 | 0 |
| | 5 | 0.29 | 0.26 | 0 | 0 |
| | 3 | 0.53 | 0.69 | 0 | 0 |
| 64 channels | 0.7 | 0 | 0 | 0.99 | 0 |
| | 0.5 | 0.007 | 0.06 | 0.57 | 0 |
| | 0.35 | 0.18 | 0.46 | 0.08 | 0 |

- No wrong delay was kept, and the good ones from the reviews were.
- With steps of 1/8 the case "first and last 4 of 64" at 20 had 5 % wrong, all kept. That is why step 2 is there.
- The prediction is too careful for weak signals in a full band: at 0.5 per channel 43 % are flagged and 0.7 % are
  wrong. The sum counts peaks that overlap, and `G` is measured at the peak. To be tuned on draws that the limit was not chosen on.

## Test cases for the code

Each is solved in both directions of the band, by all three K estimators, and by KCROSS where it applies.

| Case | Today | Wanted |
| --- | --- | --- |
| 1000, 1008, 1021, 1037, 1057 MHz with only 1021 and 1037, 38.336 ns | wrong, unflagged | flagged |
| 1000 to 1006 MHz, every second channel, 499.8 ns | 500, −500 or −0.2 ns by chance, unflagged | flagged |
| baselines 0-1 and 2-3 with five channels, 1-2 with one | unflagged | 2 and 3 flagged |
| 1000, 1002, 1002.2, 1013.2 MHz, 100 ns | right both ways | right both ways |
| the reference antenna absent, two others 40 ns apart | rivals not tested | tested against the one used |
| a middle antenna with one channel in one of two delay bins | no start in either | started in the other |
| first and last 4 of 64 channels, signal to noise 20 | right | right, unflagged |
| rows `[1, 1, 1]` and `[1, −1, −1]` | `casa` flagged, others not | all flagged |
| Sd with channels 9 and 12 only | unflagged | kept inside the stated prior |
| 32 channels, halves at 3 and 0.25 (#770) | 34 of 100 wrong | right or flagged |
| 4,096 and 32,768 channels with the static masks, signal to noise 1, 5, 20 | right | same bytes, unflagged |

The last row conflicts with steps 1 and 2, which move each delay a little. So the code comes in two parts: first
the test, as a flag on the delays as they are now; then, if the owner agrees to leave CASA's formula, the weights and the finer peak.

## To settle

- Whether the weights can be trusted. If they are wrong by a factor, so is `G`. The scatter of the residuals can give it.
- The limit of 1 %, per antenna or per solve: 64 antennas and two hands make 128 tries.
- Where the allowed delays for Sd come from.
