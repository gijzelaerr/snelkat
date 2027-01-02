# When do the data determine a delay? (#739)

2027-01-02, cloud. **Design, no solver code.** Second version, after a review by Codex. It follows three reviews of #769, in which a fixed limit on the
channels' response kept letting wrong delays through and flagged good ones. That limit is gone from #769.
Everything here is simulated. It stays off by default unless the owner decides otherwise.

## The question

Two delays `d` apart differ in the data only as far as the response of the channels to `d` is below 1:
`P(d) = |Σ W exp(2πi f d)| / Σ W`, with `W = Σ w |m|²` the information in a channel. So two things
decide whether the best delay is the right one: `P` at the other delays allowed, and the signal to noise.

**Why a fixed limit on `P` fails.** At `P = 0.97` the two delays cannot be told apart at a total signal to noise
of 5, and easily at 50. One limit is wrong in one of the two cases, whatever its value.

## First: find the right peak (#771)

Before any flag, the search itself must be right. Today's FFT can miss the top of the true peak by more than the rivals are lower, so
noiseless data with the two ends of the band left give a wrong delay, in 0.7.0 too. That is a separate small fix, without a
threshold. The flag below comes after it and cannot replace it: it judges the delay that the solve returns.

## Proposed test, per antenna and hand

Changed after Codex's review of the first version. `G(τ) = |Σ w conj(m) V exp(−2πi f τ)|² / Σ w |m|²` is what a delay explains, in units
of the noise power, with `w` the inverse variance of a complex datum (half of a weight given per real part).

1. Take `G` at the **returned** delay, at the channels' own frequencies.
2. **Is there a signal?** `G` is above the 99th percentile of the highest `G` that noise alone gives in the allowed delays.
3. **Is it the right peak?** `G` is at least `ln 100` above the strongest rival in the data further than half of `1 / bandwidth`
   away, edges included, each peak refined. With the phase free, that is 100 to 1 between the two delays. An exact repeat has a difference
   of 0. Rounding must not change that, so exact repeats are also refused by name.
4. **Allowed delays** are given by the caller as an interval in ns, not derived from the channels that are left. Sd needs
   its prior stated and enforced. One channel gives a phase only; Sd may keep that phase, marked as such.

**Why not the first version.** It summed the chance that each side peak of the noiseless response beats the true delay (Stein's
formula). That formula holds for two delays fixed beforehand, with the true signal to noise. Here the best peak is chosen after looking and `G` is read
from it. At 64 channels of 0.5 it asked for `G` above 16.25 where the true value is 16, so it flagged 43 % of good solutions.

## The antennas together

Counting channels per antenna is not enough. If baselines 0-1 and 2-3 have five channels and 1-2 has one,
antennas 2 and 3 can shift together without any change in the data. Asking that every link passes on its own, as the first version
did, flags too much: two links of one channel each, at different frequencies, do fix the delay between two groups.

- Test the solution as a whole, per hand and delay bin: the weighted residuals over all delays and offsets, with the reference antenna that the
  solve ends with. First the rank of the equations, which finds the bridge of one channel; then rivals in which a group of antennas shifts together.
- Which groups to try is open. All of them is too many for 64 antennas; the weakest links are the natural first ones.
- The `casa` estimator keeps CASA's rule: only baselines to the reference antenna count.
- With several delay bins, the search for a start over other antennas goes bin by bin.
- Rows that cancel each other show as a low `G` of the corrected data.

## Trial of the test

One baseline, 1 MHz channels, random delays in ±490 ns, `research/results/delay-739/probe.py`, written apart from Codex's own
simulation. "Today" is the peak that the present FFT picks.

| Case | s/n per channel | Search | Wrong | Good ones flagged | Wrong ones kept |
| --- | --- | --- | --- | --- | --- |
| 64 channels | 0.7 | today | 0 | 0 | none |
| | 0.5 | today | 0.009 | 0.12 | 4 of 183 |
| | 0.35 | today | 0.19 | 0.58 | 9 of 966 |
| first and last 4 of 64 | 20 | today | 0.34 | 0 | 0 of 1,683 |
| | 20 | fine | 0 | 0 | none |
| | 10 | today | 0.37 | 0.15 | 2 of 1,864 |
| | 10 | fine | 0.02 | 0.16 | 2 of 95 |
| | 5 | fine | 0.23 | 1 | 0 of 469 |

- Codex found 10.7 %, 57.7 %, 0.2 % and 15.0 % of good ones flagged in the four cases that both ran, so the two agree.
- The rule finds nearly every wrong delay, also those of #771. With a fine search most of these are not wrong in the first place: 34 % becomes 0.
- **These are trial figures.** Neither limit is fixed yet. Before that: at least 100,000 draws for each kind of data, with random delays
  between grid points, both directions of the band, real masks, unequal weights, correlated noise and all estimators, with intervals on the rates.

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
| first and last 4 of 64 channels, 31.25 ns (on a grid point), signal to noise 20 | right | right, unflagged |
| the same, noiseless, 30.25 ns | `casa` and KCROSS 46.894 ns, unflagged (#771) | right, unflagged |
| rows `[1, 1, 1]` and `[1, −1, −1]` | `casa` flagged, others not | all flagged |
| Sd with channels 9 and 12 only | unflagged | kept inside the stated prior |
| 32 channels, halves at 3 and 0.25 (#770) | 34 of 100 wrong | right or flagged |
| 4,096 and 32,768 channels with the static masks, signal to noise 1, 5, 20 | right | same bytes, unflagged |

The last row limits the order of work: first the search (#771), which must leave a band with one clear peak alone; then the test, off by
default; then, if the owner agrees to leave CASA's formula, the weights (#770).

## To settle

- Whether the weights can be trusted. If they are wrong by a factor, so is `G`. The scatter of the residuals can give it.
- Noise that is correlated between channels changes both `G` and the response. Averaged or Hanning-smoothed data have it.
- The risk per antenna or per solve: 64 antennas and two hands make 128 tries, so 1 % each means about one false signal per
  solve of pure noise.
- Where the allowed delays for Sd come from.
- Whether it is ever on by default. At weak signals it costs 12 % of good solutions or more.
