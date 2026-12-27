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

## 5. Measures

All with #430's own scorers. One mask serves all six arms: a held-out cell counts only if every
arm, and #430's K and Q, have a valid gain there. An arm cannot gain by flagging more.

- **Held-out residual** F: the robust rms of the dirty image of (corrected data minus the arm's final
  model) on held-out channels, within 1°. As a ratio to D. N is the same without gains.
- **Image:** rms ratio of the final residual image, the two flux ratios, and the rms of the image
  difference over the noise.
- **Solutions, each round:** iterations, converged fraction, flagged fraction, and the difference in
  delay and phase from D's. A **jump** is a delay that moves by more than 0.7 / bandwidth, half the
  distance to the first sidelobe.
- **Cost:** wall time, CPU and peak memory of the run, and the wall time of the two solves.

## 6. Frozen rule

The reading is for B against D. "Both schedules" means long and short.

**Not informative** (no reading) if F is not below N for D in either schedule, or under two
valid timed pairs.

**Safe** needs all of:
1. held-out F ratio at most 1.001 and image rms ratio at most 1.015, both schedules;
2. both flux ratios within 0.002 of 1, both schedules;
3. in every round, flagged fraction at most D's + 0.002, and converged fraction at least the smaller
   of D's and 0.99;
4. no jump in a schedule, unless its F ratio is at most 0.999 (then the held-out data prefer B).

**Gain** needs one of:
- **quality:** F ratio at most 0.999 in at least one schedule;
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
in shared holds of 16 slots. Up to 48 GB of memory per hold and 120 GB of temporary disk.
