# `single` as the default major-iteration mode (#596)

2026-12-27. **Plan, frozen by this commit before any run.** Nothing here has run on nash. Harness:
`results/major-single-596/` (`ms596.py`, `chain.sh`). Changing the default is Gijs's decision: this note
gives the image differences and the cost, and a recommendation by the rule in section 5.

## 1. Question

With an automatic mask, GeMClean's default is `-major-iteration-mode dual`, as in WSClean 3.7 and 3.8. The
cause of its fault is known ([dual-mask-430.md](dual-mask-430.md)): the Högbom mask freezes after the first
minor loop of major iteration 1, so every source fainter than (1 − mgain) × the field's peak keeps about 6σ
of its flux in the residual. `single` does not. All the evidence is from before the fast Högbom loop became
the default. What do the two modes give with it, and what does `single` cost?

## 2. What the code says (main `a05fa8ca`)

- **The two options are independent, so both apply.** `single` acts in one place: `AutoState::end_stage`
  (`core/src/gemclean/mask.rs`) starts no continued loop. The fast loop picks its candidate pixels once per
  minor loop, inside the mask in force (`core/src/gemclean.rs`, `run_masked`). `run_masked` still builds the
  mask once, at its first use, so `dual` freezes it early on the fast loop as well.
- **A check on this code, with a simulated sky** (`dual-mask-430`'s sky, recipe and settings, three joined
  channels, the default fast loop; cloud container). Model flux over true flux, median of eight sources:

  | Mode | 1 mJy | 2 | 4 | 8 | 16 | 40 | 176 | Model total |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | `dual` | 0.604 | 0.792 | 0.912 | 0.949 | 0.976 | 1.001 | 1.000 | 0.5681 Jy |
  | `single` | 0.965 | 0.984 | 1.007 | 0.994 | 1.000 | 1.001 | 1.000 | 0.5831 Jy |

  These are the values of the full search in dual-mask-430.md, to 0.001. So the fault is still there, and
  the run below is worth its time.

### Which runs a new default would change

- **None without an automatic mask.** `image.auto_mask` is null by default, and `selfcal.cleanmask_method` is
  empty.
- Högbom images and selfcal rounds with `auto_mask`, `abs_auto_mask` or `cleanmask_method: wsclean`. That
  includes every file from `snel config from-caracal` with that mask: today it runs `dual`, while CARACal's
  WSClean 3.6 behaves as `single`.
- Line cubes: they set `auto_mask` 10 but no mgain below 1, so the mask is finished in iteration 1 in both
  modes. `single` needs one more major cycle there. The image should hardly change; not measured here.
- **Multiscale is out of scope.** Its masks keep following the components (dual-mask-430.md), so the fault
  does not exist there. The proposal is `single` for Högbom CLEAN only.

The change itself also needs a `BEHAVIOUR_CHANGES_IF` entry, so that a resume reruns the images concerned, an
error text for `-radler-residual` (it needs `dual`), and the pages that describe the default
(`docs/limits.md`, `docs/cli.md`, README). It is not written yet.

## 3. Arms and data

| Part | Data | Arms | Runs |
|---|---|---|---|
| A, whole selfcal | #430 R0s, UHF, K's flagged target (the input of fast-subminor-674) | **S**: R0s's configuration, which sets `single`. **D**: the same without that option | S-1 D-1 D-2 S-2 |
| B, planted sources | S-1's calibrated data, and a copy with rule 7.4's 40 sources added | final image in S and in D, with S-1's own command | 4 images, a dirty image |
| C, L band | #430 R3 | **D** only | 1 |

- Both arms take the shipped defaults of one build of main, whose commit is given to `chain.sh` and recorded:
  the fast loop, and 12 cycles after the mask.
- **Part A has two pairs.** The repeated pairs of fast-subminor-674 agreed to 0.6 % in wall time. A third pair
  runs only if the two S/D wall ratios differ by more than 0.02.
- **Part B is the test of the truth.** Parts A and C compare with WSClean 3.8, which also ran `single`, so
  agreement alone would only show that equal modes agree. The planted fluxes are known. Both modes image the
  same calibrated data, so their difference is the CLEAN's alone. Limitation, as in rule 7.4: the sources are
  added after selfcal, so its response to them is not tested.
- **Part C reuses the `single` arm** of 2026-12-26 (`20261226-r3m/l`, RF, build `9a7c0288`), its WSClean 3.8
  run and its scores. D runs on that same build and configuration, without the mode option and with today's
  limit of 12 cycles. That limit never bound the archived runs (fast-subminor-r3.md). Their cost was measured
  on another day, so the L-band cost ratio is reported as indicative.

## 4. Measures

- Part A: the five bounds of #430 R0s, frozen since 2026-12-16 (`bounds.json`), for S-1 and D-1 against the
  three WSClean 3.8 rounds q38-1 to q38-3. D-1 against S-1 is reported. Every image must end on `Threshold`.
- Part A, cost: S/D per pair and its median, for wall time, CPU, image CPU, deconvolution CPU and peak memory.
  A run with more than 4 neighbour cores on average is repeated.
- Part B: `plant.py` unchanged. A mode **recovers** when at least 38 of 40 are matched, the median PyBDSF
  flux ratio is within 0.03 of 1, and the median aperture ratio within 0.02. The modes are **told apart** when
  the median aperture ratio of the 1 and 2 mJy sources differs by 0.02 or more. If the sign check on the dirty
  image fails, nothing is cleaned.
- Part C: the same five bounds for D against WSClean 3.8, beside the archived ones for `single`, and D against S.

## 5. Reading (frozen)

`ms596.py score` writes it. Part A needs two valid pairs whose images all end on `Threshold`; otherwise it is
not decided.

1. `single` does not recover the planted sources, or misses a bound against WSClean 3.8: **no recommendation**
   until the cause is known.
2. Else, the two modes are not told apart: **keep `dual`**.
3. Else, `dual` recovers as well: the gain is at the faint end only. Put to Gijs **without a recommendation**.
4. Else: **recommend `single`** for Högbom CLEAN with an automatic mask.

The cost does not gate the reading, because it buys flux and not speed. It is given beside it. Part C is
reported and gates nothing. Whether part C agrees is said in the same table.

**Expected**, from the older builds: rule 4; D about 3 % high in rms and PyBDSF flux, and about 11 % low in
model flux. The cost of `single` on the fast loop is not known.

## 6. Cost on nash

| Step | Hold | Memory | Temporary disk | Time |
|---|---|---:|---:|---:|
| Build, prep | 16 slots, then 4 | 24 GB | 5 GB | 0.3 h |
| Part A, 4 runs with staging | exclusive, 16 cores on node 1 | 30 GB | up to 120 GB | 1.7 h |
| Scores of S-1 and D-1 | 16 slots | 40 GB | 40 GB | 0.7 h |
| Part B | 16 slots | 64 GB | 60 GB | 0.8 h |
| Part C, run | exclusive, 16 cores on node 1 | 75 GB | about 200 GB | 1.3 h |
| Part C, scores | 16 slots | 64 GB | 246 GB | 0.7 h |

- About **5.5 h, of which 3 h exclusive**. The times come from the runs of 24-26 December, except part B's,
  which is an estimate. A third pair adds 0.9 h.
- UHF reads the input in place (a link, checked by SHA-256), and L band hard-links the target MS. Only the
  runs' own working copies take space. The chain removes them once their results are saved, and stops when a
  step would pass 9,500 GB of quota. About 5 GB stays.
- **The peak is 246 GB, for part C's scores.** The run's MS and the scores' MS never exist together: the run
  removes its own as soon as its result is written, before the scores start. Both figures are measured on
  25-26 December ([fast-subminor-r3.md](fast-subminor-r3.md)), and each step asks for 260 GB of room. The run's
  MS is removed only when everything that the scores read is on disk (final images, models and residuals per
  channel, the last gains, the cost figures); otherwise it is kept and part C stops. The scores do not read
  the run's MS: its held-out channels are flagged and its data columns rewritten, so they start from the
  target MS, as for every arm of #430.
- Part C is reported and does not decide (section 5), so it can be left out when space is short. Without it the
  peak is about 120 GB.
- **Order (coordinator, 2026-12-27, before the plan was frozen):** parts A and B run first, without part C
  (`MS596_PART_C` unset), so their peak of about 120 GB lets them share nash. Part C runs later, with
  `MS596_PART_C=1`, only if A and B give rule 4 (`single` recommended), because an L-band number is then wanted,
  and only when 260 GB fits under the 9,500 GB guard.
- Kept data it needs: `20261226-fsd674/K` or `20261226-r3m/uhf/K`, `20261226-r3m/l` with `venv-M9a7`,
  `20261223-wsc38/q`, `20261221-fair-430`, `20261214-caracal-compare-S0`.

```sh
setsid nohup nice -n 19 ionice -c3 bash research/results/major-single-596/chain.sh COMMIT < /dev/null > /dev/null 2>&1 &
```

`20261228-ms596/DONE` marks the end, and `result.json` holds everything the reading uses.
