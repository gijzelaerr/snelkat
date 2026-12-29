# The least-squares Sd step on real data (issue #534): plan

2026-12-27, cloud. Frozen by its commit, before the script is written and before any run. Later
changes are dated and labelled. The runs are nash's.

## 1. Question

Should an Sd term use `solver_step: least_squares` by default? In simulation the default step
(`quartical`) stops at 50 iterations with nothing converged, and the least-squares step converges to
smaller errors ([sd-step-534.md](sd-step-534.md) section 7). Nothing has been measured on real data.
The same option for Sp (#533) passed its simulation and then changed nothing on a real target.

## 2. What can be proposed as a default

Only the pairing `start: phase` with `solver_step: least_squares`. From the default zero start the
least-squares step did worse than the default step in simulation, once true phases reached ±180°
(sd-step-534.md section 5). One field with small phases cannot take that back. So `least_squares` from the zero start
is measured here to tell the two changes apart, and is never recommended on its own.

| Arm | Settings of each Sd term |
|---|---|
| D | none (the defaults: zero start, `quartical`) |
| B | `start: phase`, `solver_step: least_squares` |
| L | `solver_step: least_squares` |

**Amended 2026-12-27, before any run,** after a review by Codex: every repeat is scored, not the first
only (sections 4 to 6); a missing or non-finite value reads "undecided" (section 6); results are tied
to their commit and settings (section 4). No bound has changed.

## 3. Data and schedules

- **Data:** #430's row R0s (UHF, 62 antennas, 1,024 channels, one scan of about 225 dumps), with its
  committed configuration `rang-selfcal-r0s.yaml`: two Sd rounds and three images. Channels c with
  c mod 8 in {3, 4, 5, 6} are flagged before self-calibration, so they can score the solutions.
- **Long:** `solint: 120`, as committed. This gives two intervals. The default step already meets its
  stop criterion there, in 35 and 36 iterations with 99.2 % and 99.6 % converged. **I expect no
  difference in quality in this schedule.** It gives the times and the check that nothing gets worse.
- **Short:** `solint: 8` in both rounds, everything else the same. Each solution has a fifteenth of the
  data, which is where the default step should stall.

## 4. Runs

- **Timed, long:** D-1 B-1 B-2 D-2, each alone on the machine, 16 cores of node 1. A run beside
  more than 4 busy cores is repeated. If the two B/D wall ratios differ by more than 0.02: D-3 B-3.
- **Not timed:** L long, and D, B and L short, once each in a shared hold. Their times are recorded
  but not used.

**Every valid run is scored.** A repeat whose images and gains have the same bytes as those of an earlier
run of its arm shares that run's scores. Any other repeat gets its own gains, catalogue, held-out
image and comparison. B-k is compared with D-k. The arms that run once cannot show their scatter.

**Which build and settings.** Each result is stored with its commit and the hashes of its wheel,
configuration, input and run scripts. The gains, posts, pairs and score are stored with the hashes of
the runs they were made from. Anything that does not match is refused, not reused.

## 5. Measures

All with #430's own scorers. One mask serves all scored runs: a held-out cell counts only if every
one, and #430's K and Q, have a valid gain there. An arm cannot gain by flagging more.

- **Held-out residual** F: the robust rms of the dirty image of (corrected data minus the arm's final
  model) on held-out channels, within 1°. As a ratio to D. N is the same without gains.
- **Image:** rms ratio of the final residual image, the two flux ratios, and the rms of the image
  difference over the noise.
- **Solutions, each round:** iterations, converged fraction, flagged fraction, and the difference in
  delay and phase from D's. A **jump** is a delay that moves by more than 0.7 / bandwidth, half the
  distance to the first sidelobe.
- **Cost:** wall time, CPU and peak memory of the run, and the wall time of the two solves.

## 6. Frozen rule

The reading is for B against D. "Both schedules" means long and short, and in the long one every pair
B-k / D-k.

**Undecided** if anything the rule needs is missing or not finite: a run, a score, a solve report, a delay
of a valid solution, or a second timed pair (a third, if the first two differ by more than 0.02).

**Not informative** (no reading) if F is not below N for any D run in either schedule.

**Safe** needs all of:
1. held-out F ratio at most 1.001 and image rms ratio at most 1.015, both schedules;
2. both flux ratios within 0.002 of 1, both schedules;
3. in every round, flagged fraction at most D's + 0.002, and converged fraction at least the smaller
   of D's and 0.99;
4. no jump in a schedule, unless its F ratio is at most 0.999 (then the held-out data prefer B).

**Gain** needs one of:
- **quality:** F ratio at most 0.999 in at least one schedule (in the long one, in every pair);
- **time:** median B/D of the solves' wall at most 0.90, and of the whole run at most 1.00.

**Affordable:** median B/D of wall time at most 1.02 (1.10 with a quality gain) and of peak memory at
most 1.02.

- Safe, gain and affordable: **recommend both settings as the Sd default**, to the owner.
- Safe, no gain: **keep the default**; the option stays for schedules that stall.
- Safe with a gain but not affordable: keep the default; the numbers go to the owner.
- Not safe: **no recommendation**; the cause has to be found first.

The bounds 0.001, 0.015 and 0.002 are #430's frozen ones for this row. F barely depends on
self-calibration here: all of it lowers F by 3.4 % on the long schedule. So 0.1 % is about a
thirtieth of what self-calibration gives.

**Whatever the reading, the default is the owner's decision**, because it changes results.

## 7. What this cannot show

One field, UHF, one scan, phases that a first calibration has already made small, and no truth. The
short schedule is not one that anybody recommends for this field; it is there to reach low
signal-to-noise. L band is not covered. A recommendation says so.

## 8. Cost on nash

About 7 h: 1.7 h alone on the machine (four runs with staging; 2.6 h with a third pair) and about 5 h
in shared holds of 16 slots. Each repeat that is not byte-identical adds about half an hour of
shared holds, at most 2 h. Up to 48 GB of memory per hold and 120 GB of temporary disk.

## Result (2026-12-28, nash, measured)

Run root `~/rang-data/outputs/20261228-sd534` (`chain.sh`, build main `864b3b1a`, wheel `2951db71`). Reading by the frozen
rule: **keep the default: a gain that costs too much; the numbers go to the owner.** The least-squares step (B) against the
default (D), two pairs: wall 1.528 and 1.525, solve wall 2.797 and 2.782, CPU 1.176 and 1.174, peak RSS 1.98 and 1.95.
No solve missed in any pair, no delay jump, no non-finite value; mask valid fraction 0.969. Owner decision recorded by the
coordinator (2026-12-29): the default stays; no code change. Receipt: `results/sd-step-real-534/receipts/result.json`.
