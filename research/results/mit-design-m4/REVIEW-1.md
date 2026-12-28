# Review of the M4 (gridder, #259) and M2 (reader, #255) design notes

28 December 2026. Reviewer: Claude, project thread "Review the MIT gridder and reader designs".
Reviewed: `d0d1e01b5` (M4) and `49ea92d16` (M2): the note, `probe.py` and `cleanroom-audit.json` of each.
P1 = settle before the spec is frozen. P2 = fix in the note or the spec, doesn't block starting.

| Note | Verdict | Why |
| --- | --- | --- |
| M4 | **Fix first** | Its gates can't be passed by an independently designed gridder, and "much faster" has no evidence yet. The open 1e-6 finding is nearly solved: the reference chose another plan. |
| M2 | **Fix first**, small | The main public description of the file format isn't cited, and it doesn't cover the layout the note wants to build first. One audit gap. |

Both notes are honest about what they don't know. The fixes are to the text and the gates. Profiling can start now for both.

## 1. The open finding in M4: 1e-6 double precision

**The difference comes from ducc0 choosing another plan, not from an accuracy fault in snelkat.**

I ran the note's probe unchanged with the public wheels (snelkat 0.7.0, ducc0 0.42.0, NumPy 2.5.5) on Linux, and then the same inputs with ducc0's documented `nthreads` and `verbosity` options.

| 1e-6, f64, wheel against ducc0 | Dirty | PSF | Prediction | ducc0's own point error |
| --- | ---: | ---: | ---: | ---: |
| The note, Windows, `nthreads` not given | 3.72e-7 | 2.40e-8 | 4.71e-7 | 1.66e-7 |
| Linux, `nthreads` 1 | 1.78e-14 | 4.7e-15 | 5.8e-14 | 4.07e-7 |
| Linux, `nthreads` 4 or 16 | 3.72e-7 | 2.40e-8 | 4.71e-7 | 1.66e-7 |

- With 4 threads ducc0 reports a different support, grid size and number of w planes than with 1. The changed plan reproduces the note's numbers to every printed digit.
- The snelkat wheel's point error is 4.07e-7 on both systems, and its plan didn't change between 1 and 4 threads here.
- In a sweep of 12 accuracies from 1e-3 to 1e-12, only 1e-6 changed plan between 1 and 4 threads. On all the others the two tools agree to about 1e-13.
- **Still unknown:** why ducc0 takes the second plan on glacier with its default of one thread. A different build or processor could do it; I haven't tested that.
- **The test that closes it:** run the probe's 1e-6 case on glacier with ducc0 `verbosity=1`, at `nthreads` 1 and 4, and compare the reported plan with `evidence/output.txt`. It takes seconds. If the plan is the second one, the cause of the difference is proven. If it is the first, my explanation is wrong for Windows and the finding stays open.

The consequence is larger than the finding: "agrees with ducc0 at the same accuracy" isn't a fixed target, because ducc0 itself moves by 4.7e-7 with the thread count.

## 2. M4, the gridder

### P1

**M4-1. The accuracy gate can't be passed by an independent design (note §3, limit 2).** It keeps "same-ε ducc0 peak agreement at 1e-12 to 1e-14". Part K chooses its own window, support, padding and plane spacing. Two different approximations with error up to ε differ by about ε, not by 1e-12. Section 1 shows this inside ducc0 itself. The only way to pass at 1e-4 or 1e-6 is to reproduce ducc0's kernels and choices, which is what the clean room forbids.
*Fix:* gate the new gridder on the direct Fourier sum. Use ducc0 only for a difference no larger than the two allowed errors together. Keep 1e-12 for the adjoint test and for optimised against scalar versions of our own code. The original gate text is in plan §5, which I may not open, so the coordinator should check whether it says more.

**M4-2. The image gate contradicts itself (§3, limits 3 and 4).** It allows a restored image to move by at most 0.05σ, and asks that exact-only cases stay exact. The note also quotes a restored change of up to 1.75σ from a perturbation of only 7.6e-7. Any new kernel perturbs more than that at single-precision accuracies, so on such a case it must fail, however good it is.
*Fix:* first measure how far the present gridder moves each image when only its own accuracy setting is tightened, for example from ε to ε/10. Freeze limits from that, before the new code exists. Use the direct Fourier sum and fixed-depth images for pass or fail, and judge free-running CLEAN by flux, noise and source positions. The exact-only rule can hold for switches that are off, and not for a new kernel.

**M4-3. Nothing yet shows that twice as fast is reachable.** The note says so itself. But the abstract of the paper behind the reference (Arras et al. 2021) already describes explicit vectorisation, cache-friendly ordering, and automatic choice of kernel, support and oversampling. So S, V and K's planner mostly catch up with the published state. The parts that may go beyond it are A (PSF reuse), P (real PSF transform), R (keeping the geometry between cycles) and F (cheaper FFTs). On the old self-calibration run, R and F together are capped at 15.9 %, even if they made that work free.
*Fix:* for each part, say whether it is new or already in the published method. Make the headroom test in section 4 a condition for funding S and V. The licence rewrite (K) goes on either way.

### P2

- **M4-4. P is the wrong first part.** It needs K's window, planes, correction and inversion first, so it can't stand alone. It is also a pure FFT saving, while the note itself would fund spread and gather before FFT work. Its 11.33 % assumes the PSF is all FFT. At the FFT share measured for all inversions on the F cut (25.8 of 73.7 s), it is about 4 %. The true share for a double-width PSF is unmeasured and may be higher.
- **M4-5. Lead with the call timers.** 37.75 % charges whole major cycles to the gridder and comes from 0.7.0. The narrower timers give 57 % of the wall on the F cut, so 28.6 % saved at twice the speed, and 15.25 % on the old self-calibration.
- **M4-6. The 1.63 times CPU against WSClean may be mostly the wide PSF.** The brief puts 46 % of our one-thread inversion CPU in the three PSFs. If those figures describe the same job, everything else costs 0.54 × 1.63 = 0.88 of WSClean's *total*. This is my inference, not a measurement. Time ordinary inversions without the PSF in the first profile, because it decides whether the kernel loops have any gap to close. Also state which tool took 251 s and which 324 s.
- **M4-7. The probe hardly tests w.** At its test pixel the largest w term is 0.86 of a turn. Add a case with tens of turns before trusting it as the accuracy screen for wide fields.
- **M4-8. The probe's reference has its own error floor.** It computes n−1 as `sqrt(1−r²) − 1`, which loses digits. At 1e-12 the wheel then appears to miss the target (3.3e-12). With `−r²/(1+sqrt(1−r²))` the error is 3.8e-13. The spec needs the second form, and a stated rounding floor.
- **M4-9. "ε times the peak of the output" fails for cancelling inputs,** which the note wants to test: the peak can be almost zero. Scale by the summed absolute input there. The two kernel papers quote accuracy as an rms or ℓ2 error, so the spec must name its norm.
- **M4-10. The extra f32 adjoint limit is loose.** 1e-5 of the product of the norms can be a large fraction of the dot product itself for noise-like data. Keep it only next to the stricter existing check.
- **M4-11. The production accuracy setting isn't stated.** Cost depends on it more than on most parts, and no timing in §1 names it.
- **M4-12. Audit pattern gap.** The patterns don't look for M5's files (`grid.rs`, `core_grid.py`, `shader.rs`), which are also GPL and on the same subject. Rerun the log check with them.

## 3. M2, the reader

### P1

**M2-1. The key public source is missing, and the first part falls in its gap.** The note names AIPS++ Note 229, which describes the logical Measurement Set. It doesn't name casacore Note 260, "CTDS File Formats" (van Diepen, 2017), the public description of the files:

| Layout | Note 260, as I read it |
| --- | --- |
| AipsIO, `table.dat`, lock file | Byte level |
| StandardStMan, IncrementalStMan, MultiFile 1 and 2 | Byte level |
| **Tiled managers** (the DATA columns) | **Overview only** |
| Indirect array file | Overview only |
| AipsIO storage manager, reference and concatenated tables | Headings only |

The note wants the first format test on tiled DATA. That is the layout without a public byte description, so its rules must come from tables with known contents.
*Fix:* add a table with one row per layout: public section, or the experiment that will establish it. List the managers and versions that our users' files need. Order the known-content tables for the tiled managers now, since only the coordinator can supply them. I read the note through a page reader that summarises, so the spec writer should check the table above against the original.

**M2-2. Audit pattern gap.** The patterns cover the three reader files but not the GPL table *writer* (`ms_write.rs`, `ism.rs`, `multifile.rs`, `tiled.rs`), which holds the same formats. The note says only the three reader files were left out of the export. I found nothing in the note that needs the writer to explain it.
*Fix:* rerun the log check with those names. If one was opened, this run can't feed the spec for that layout. It is a check of a minute or so.

### P2

- **M2-3. "1.3 % and under 8 %" leaves out the stages where reading may matter most.** Full flagging read for 27.3 % of its wall (old profile), full imaging for 15.1 %, and on dev-cal the calibration's read timers add up to about 40 % of the wall. That 40 % includes overlap and isn't an available saving, as the note says. It is still the first place to look.
- **M2-4. Check for repeated reading first.** dev-cal returns 81.7 GB in about 88 s of read timers (0.93 GB/s). The image cut returns 16.6 GB in about 5 s (3.3 GB/s). If 81.7 GB is several times the size of dev-cal's columns, reading less often in the caller beats any faster parser, and needs no rewrite. Neither the size nor the cause of the slower rate is known.
- **M2-5. A isn't part of the rewrite.** It is a good cheap test, but it changes a caller. Give it its own issue, so M2 doesn't wait for it.
- **M2-6. The probe checks values only.** Keywords, byte order and exact bit patterns are untested, as the note says. The spec needs fixtures for all three.
- **M2-7. A licence warning for the spec writer.** `casa-formats-io`, an independent Python reader, is LGPL and says it used casacore to understand the format. It is off limits too. Add it to the forbidden list.

## 4. The questions asked

**Are the designs backed by sources?** Partly. M4 names three papers but calls them reading for the next run; none was opened. Its plain semicircle window is the published one of Barnett et al. M2 opened no external document. Both rest on black-box checks and saved timings. I found nothing that needs the GPL source to explain it. The internal phase names in M4's tables come from receipts. All audit hits have plausible reasons, but I saw only the audit files and not the logs.

**Do the numbers hold?** All the sums I recomputed are right: M4's four scenario rows, its caps, and M2's ceilings and totals. I didn't open the receipts behind them.

| Number | Status |
| --- | --- |
| 174.1, 131.44 and 39.46 s | Measured, 0.7.0; summed phase medians |
| Twice as fast | **Assumed** |
| 37.75 % | Arithmetic on that assumption, and an upper value because it charges whole major cycles |
| 58 % less PSF CPU | Measured on glacier, simulated data, CPU at 16 threads |
| 13.15 % | **Assumes** the 58 % also holds for wall time on nash. It changes images and isn't part of M4 |
| Reading 1.26 % (1.3 %) of an image | Measured, 0.7.0. The later cut agrees: about 5 of 430 s |
| Under 8 % of self-calibration | Measured, older main, and it **includes writes**. Reading in the solve alone is 3.6 % |

**Is "much faster" realistic?**

| If the part became | Single image | First self-calibration image, fast loop | Whole older self-calibration |
| --- | ---: | ---: | ---: |
| M4, twice as fast | 1.6 times (upper value) | 1.4 times | 1.18 times |
| M2, free | 1.01 times | not measured | at most 1.09 times, writes included |

- **M4:** worthwhile if twice as fast is reachable, and that is unproven. *Fastest way to find out,* before any new code: (1) from the receipts, compute kernel-cell updates per second per core for spread and gather, and compare with what one nash core can do in memory-resident data. (2) Time the public wheel by itself, with and without the double-width PSF, at two accuracies and at 1 and 16 threads. Proposed rule: if spread and gather already reach more than about half of the practical limit, drop S and V as speed projects, and do K for the licence only.
- **M2:** not for imaging. It could help flagging and calibration, but this isn't known. *Fastest way to find out:* the note's part P on dev-cal and one flagging run, counting repeated bytes first.

**Which part first?**
- M4: the profile with the headroom test, then **K** (window, scalar inversion, adjoint). Then S and V if the test allows, then R, F and P. A only if repeated PSF calls are found.
- M2: the trace (P) and, beside it, **B** (AipsIO, `table.dat`, keywords). B is publicly documented, and M1 needs it too. Then StandardStMan and IncrementalStMan. Start the tiled experiments at once, because they have the longest wait.

## 5. For both notes: a decision for the coordinator

Both notes promote new code only if it is **faster in every pair**. MIT-PLAN section 4 says the same for M2 and M4. A correct MIT version of equal speed would then never replace the GPL code, and the package could never become MIT. I suggest two gates: "correct and no slower" to replace the GPL code, and "faster" for each optional speed switch.

## 6. What I did not check

- The receipts and linked notes behind the timings, the code, and plan §5: outside my limits.
- M2's probe: its fixtures weren't on my list. I checked that its count of 815 adds up.
- Codex's logs.
- The papers beyond an abstract and machine-made summaries of the full text. The spec writer must read the originals.

## 7. Everything I opened

**Repository** (GitHub API, single files at the two commits): `research/mit-design-m4.md`, `research/mit-design-m2.md`, both `probe.py`, both `cleanroom-audit.json`, and `research/mit-rewrite-plan.md`. The API returns that last file whole. I read sections 1 to 4, saw the headings of the rest, and deleted the rest unread. Also the changed-file lists of the two branches.

**Project files:** `MIT-PLAN.md`, and a file listing of `reports/`.

**Clones:** five fresh clones were in the environment. I checked only that they had no local changes, and deleted them unread.

**Project memory:** the index is loaded into every thread, and two notes were shown to me automatically (the Codex queue and the README rewrite). I opened no memory file myself, and used none of this in the findings.

**Packages, black box only:** the PyPI wheels snelkat 0.7.0, ducc0 0.42.0 and NumPy 2.5.5. I read ducc0's public help text for `vis2dirty` and the signatures of three snelkat functions, and no package source. One ducc0 error message named a source file and an internal function. I followed neither and don't repeat them here.

**Web pages:** arXiv 2010.10122 (Arras et al.; PDF and ar5iv page), arXiv 1808.06736 (Barnett et al.; PDF), casacore Note 260 (twice), and the PyPI page of casa-formats-io. Five web searches: for those papers, for Ye et al. 2022 (search results only), for the casacore notes, and for casa-formats-io. Some results pointed to casacore header files; I opened none.

**Scripts:** three throwaway checks that call public functions, in `evidence/`. They are not proposals for code. **`evidence/output.txt` holds ducc0's plan values: keep it from the spec and code writers.**

Sources: [Arras et al.](https://arxiv.org/abs/2010.10122) · [Barnett et al.](https://arxiv.org/abs/1808.06736) · [Ye et al.](https://web3.arxiv.org/abs/2101.11172v3) · [casacore Note 260](https://casacore.github.io/casacore-notes/260.html) · [casa-formats-io](https://pypi.org/project/casa-formats-io)
