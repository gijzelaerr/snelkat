# Would smooth gains over frequency help weak directions? (#98)

> **On hold, do not run (2026-12-27).** Moved to v0.9.0 by Gijs. Codex reviewed this plan and asked for fixes that have not been made. Still open:
>
> - Section 1's argument does not hold. A partly smoothed solution can be better than both ends, so splitting the band does not decide whether a
>   Gaussian kernel helps.
> - The held-out baselines were used to build M12, so choosing the split on their score leaks. The model loops would have to run again without them.
> - P also changes the order of the solves. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
> - Score gain-product errors against truth, and freeze the noise subtraction, a nonpositive remainder, multiple comparisons and inconclusive cases. (Codex's first review, outputs/review/plans80-codex-review.md on glacier.)
>
> The plan below is unchanged. It needs an open amendment on these points and a second review before anything runs. It also needs DD16's M12 model, which must be rebuilt first and pass its check ([dd16-rebuild.md](dd16-rebuild.md)).

2026-12-27, cloud. **Plan, frozen by this commit before any reading.** Nothing here has run. No default changes.

## 1. Question

LOFAR's DP3 can force DD gains to vary smoothly over frequency (`smoothnessconstraint`, a Gaussian kernel; its
`smoothness_dd_factors` shrink it per direction). That lowers the noise of weak directions. #98 asks for the same in `solve_dd`. Step 1 of the issue
is to compare the scatter of off-axis gains with the noise prediction on DD16's saved solutions.

**That step cannot answer it.** DD16 solved with **one** frequency interval over its whole 27 MHz
([dd16-real.md](dd16-real.md), section 4). Its gains have no frequency axis to smooth: they are already the limit of an
infinitely wide kernel. So the step is changed: split the band and see whether anything is gained.

**Why this decides it without writing the kernel.** Splitting the band into n parts is no smoothing. One interval is full smoothing.
A kernel lies between the two. If full smoothing is best in every direction, a kernel cannot improve on what `snel` already does here.

## 2. Arms

DD16's data, flags, held-out baselines, M12 model, solver (Gauss-Seidel, 32 s) and limits, on glacier.

| Arm | Frequency intervals |
|---|---|
| **F1** | 1 (DD16's arm R; must be reproduced) |
| **F2, F4, F8** | 2, 4, 8 in every direction |
| **P** | per direction: the centre keeps the best of F2 to F8 and is subtracted; the three weak directions are then solved with one interval |

P stands in for a kernel whose width depends on the direction's flux. `solve_dd` takes frequency bins today.

**Control:** simulation B of [dd5-sim.md](dd5-sim.md), whose gains are constant over frequency and whose model is exact. The scatter must follow
that note's noise prediction within 20 %, rising as √n. This is the oracle for the scatter; QuartiCal with the
same intervals is run on F4 only.

## 3. Measures

- **H:** the weighted mean squared residual on DD16's held-out baselines, which no solve sees. It decides. Noisier gains
  raise it, and so do gains too stiff to follow the truth.
- Its uncertainty: a bootstrap over the 113 solution intervals, paired between arms, 95 %.
- Reported: the scatter of the gains over frequency against the prediction, per direction; residual rms in DD16's off-axis annuli; converged fractions.

## 4. Reading (frozen)

The noise part of H is estimated from differences of adjacent channels and taken off first. The percentages below are of what remains.

1. **F1 is lowest**, or no arm is below it by 2 % with an interval that excludes zero: **null**. Smoothing over
   27 MHz has nothing to add to one interval. #98 closes.
2. P is below **both** F1 and the best uniform arm by 2 % or more, interval excluding zero: a width per direction helps. The kernel is worth
   building, and P's gain is reported as what to expect of it.
3. A uniform F2 to F8 is best and P is not: shorter intervals help, which `solve_dd` can do already. #98 closes with that advice.

**Void:** F1 does not reproduce DD16's held-out score to 1e-6, or the control fails.

**Expected:** null or 3. The weak directions are wrong mainly because the model lacks sources ([dd8-offaxis.md](dd8-offaxis.md)), and a
kernel does not repair a model.

## 5. Cost

- **nash:** none. **glacier:** about 2.5 h shared on DD16's booking (361 s per solve, twice for each arm, plus prediction and the control); QuartiCal on F4 takes
  0.8 h of it, on one thread. Disk 5 GB. These are estimates from DD16's logs.
- **To write:** a driver over `dd16.py`; its held-out score reads one frequency interval only and needs a second axis.
- **Missing:** nothing, if DD16's run root and `sub.ms` are still on glacier. DP3 is not needed for this step.

## 6. Good enough for v0.8.0

Outcome 1 or 3 closes the issue. Outcome 2 gives a measured reason to build the kernel.

**New work:** the kernel itself, off by default, with DP3's DDECal as its oracle: large, and outside this plan. So is the same question over
the full 856 MHz, where gains must vary over frequency and a kernel has more room. A null here does not cover it.
