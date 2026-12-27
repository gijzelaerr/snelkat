# Multiscale CLEAN against WSClean 3.8 (#156)

2026-12-27. **Plan, frozen by this commit before any run.** Nothing here has run on nash. Harness:
`results/multiscale-156/` (`ms156.py`, `chain.sh`). The commit of main to measure is open: it has to hold
batch 74, with the per-channel beam change. Any change to the plan after this commit is an amendment.

## 1. Question

How long does snelkat's multiscale CLEAN take against WSClean 3.8's, at the same depth, and are the images
comparable? Only the plain CLEAN has been compared with 3.8 ([g7-nash.md](g7-nash.md) 10.6). The multiscale
comparisons so far used WSClean 3.7 on a shared machine ([g5-multiscale.md](g5-multiscale.md)), or made no
timing claim ([wsclean38-rebaseline.md](wsclean38-rebaseline.md) 7.3).

**WSClean 3.8 has the multiscale speed-ups the issue asks about.** The issue names radler merge request 224. It
was closed, not merged. It went in as separate requests from 225 on ("This is the first commit of !224"), merged from
26 October 2026, and those commits are ancestors of `703c1bd7`, the radler in our 3.8 build (GitLab's history, read
2026-12-27; no source was read). Whether every part of 224 came through was not checked. So 3.8 may be much faster here than
3.7 was, and no older ratio is a forecast.

## 2. Data

| Case | Data | Image | Why |
|---|---|---|---|
| **P** | ESO 137-006 pilot, `cal.ms` of g7-nash: 512 channels, 823,500 rows | one image, 4096² at 3″, Briggs 0.5, to 3 mJy | 10.6's own case, with `-multiscale` |
| **E** | ESO 137-006 showcase, scan 10, calibrated | six joined channels, 4800² at 1.5″, Briggs −0.5, automatic mask | the issue's showcase field, as users image it |

- **The issue's `dev-img-3k` is left out.** WSClean's largest scale ran away on that cut
  ([gate3c-attrib.md](gate3c-attrib.md), section 9): the compact fluxes of two identical runs scattered by 2.8 %, and their
  models differed by 7 Jy. No image check can pass there, so no time would count.
- **Case E's input is a small copy**: scan 10 only, `DATA` = the source's `CORRECTED_DATA`, every unflagged weight
  1 (about 21 GB instead of 73 GB; `tools/dev_fixtures.py`'s writer). The showcase images with `-unit-weights`,
  which WSClean does not have. With the weights in the data both imagers read the same ones.
- One copy per case serves all runs. Both imagers only read it. Its SHA-256 is checked at the end.

## 3. Arms

- **S**: snelkat at the given commit of main, with its own defaults for gridding and precision.
- **W**: WSClean 3.8, the native build of g7-nash section 10 (SIF `37924c26…7877`), its own default gridding, with
  the best settings of section 4.
- **The same cleaning options for both**: gain 0.1, `-mgain 0.8`, thresholds, scales, masks and channels. This differs
  from 10.6, where snelkat used its own major-cycle rule: g5-multiscale compared multiscale with 0.8 on both sides.
- **Case E uses absolute levels**, 71.2 µJy for the mask and 17.8 µJy for the end. They are 4 and 1 times the noise of
  [clean-stability-383.md](clean-stability-383.md). The two tools measure noise differently, so levels in sigma would give
  different depths. Both get 12 major cycles after the mask, so that neither stops early.
- **Case E has six scales, 0 to about 207 pixels**, for both. The larger automatic scales are the ones that ran away on
  `dev-img-3k`; leaving them out did not change the spread
  of snelkat's restored image over nine runs of this field (clean-stability-383.md, D2). Case P keeps every
  automatic scale, as in g5-multiscale.
- **The beam change of batch 74 does not touch these cases.** It acts on `-channels-out` without `-join-channels`. The run
  waits for it so that the numbers belong to the code that ships.

## 4. Fairness

As g7-nash sections 9 and 10:

- **WSClean's settings are searched first**, one exclusive run each. All use a temporary directory in memory, 10.6's best.
  - P: as it is, `-parallel-deconvolution 2048`, `-parallel-deconvolution 1024`.
  - E: as it is, `-parallel-gridding 3`, `-parallel-deconvolution` at P's better size, and both together if each one counts.
  - A setting counts when it is at least 2 % faster, reaches its threshold, and meets section 5's limits against the plain
    run. The fastest one that counts is used. snelkat gets no search.
- Then three pairs per case, S W / W S / S W, each run alone on the machine, on node 1's 16 cores and memory, after
  reading the input and the program in full.
- A run with more than 4 neighbour cores on average is repeated, at most twice. A run that fails counts as failed.
- Memory is the peak resident memory plus the peak of the temporary directory.
- One pair of P with one thread each comes last. It is reported and decides nothing.
- The result is written down whatever it shows.

## 5. Reading (frozen)

`ms156.py score` writes it, per case. A case is **not decided** when:

- fewer than three runs of an arm are valid;
- a run of either arm did not end at its threshold (a limit, or divergence);
- the scale lists differ by more than a pixel;
- the dirty images differ by more than 10⁻³ of the peak;
- fewer than five compact sources can be compared.

Otherwise the first pair's images are compared, both restored with WSClean's beam:

| Measure | Limit | From |
|---|---|---|
| Residual rms, 12′ to 25′ from the centre, S/W | within a factor 1.02, both ways | wide-mask.md, term 1 |
| Residual rms within 10′, S/W | within a factor 1.05, both ways | wide-mask.md, term 2 |
| The 20 brightest compact sources | each within 1 % | wide-mask.md, term 4 |
| Model flux on the source (above 10σ, widened by 7 pixels) | within 2 % | g5-multiscale.md, D |

- **All met**: the images are comparable. snelkat is *faster* or *slower* when the three times of the two arms do not
  overlap, else *level*. The median and range of the per-pair ratios are given for wall time, CPU and memory.
- **One missed**: the times are reported without a speed claim, and the cause is looked for first.

10.6's measure, the difference of the restored images, is reported without a limit. Two snelkat runs of case E that differ
only in rounding already differ by up to 39σ at single pixels of the bright emission (clean-stability-383.md), so 10.6's limits cannot
hold for it. That spread is also a reason why a compact source could miss 1 %.

**Expected**: comparable images in both cases. For the times there is no forecast (section 1).

## 6. Cost on nash

| Step | Hold | Memory | Temporary disk | Time |
|---|---|---:|---:|---:|
| Build, inputs, a check of every command on a small cut | 16, 4 and 8 slots | 48 GB | 35 GB | 0.7 h |
| P: search and three pairs | exclusive | 35 GB | +2 GB | 1.3 h |
| E: search and three pairs | exclusive | 60 GB | +4 GB | 4 to 7 h |
| P with one thread | exclusive | 35 GB | – | 3 h |
| Images and ratios | 4 slots | 32 GB | – | 0.5 h |

- About **10 to 13 h, of which 8 to 11 h exclusive**. `no-one` as second argument leaves out the one-thread pair and saves
  3 h. These are estimates: snelkat took 32 minutes for case E on 8 shared cores, and WSClean 3.8 has not run on either case.
  A run is stopped after 2 h (P), 4 h (E) or 8 h (one thread).
- Peak disk is about **41 GB**. The chain removes both copies when `result.json` is written, and stops when a step would
  pass 9,500 GB of quota. About 8 GB stays: the build and the first images.
- It reads `20261223-wsc38/g7/inputs/cal.ms` (or g7-nash's) and `dev-img-eso-src/eso137-lband-B.ms` (or the batch set's).

```sh
setsid nohup nice -n 19 ionice -c3 bash research/results/multiscale-156/chain.sh COMMIT < /dev/null > /dev/null 2>&1 &
```

`20261228-ms156/DONE` marks the end, and `result.json` holds everything the reading uses.
