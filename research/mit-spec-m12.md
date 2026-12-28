# M12 · Reference antennas and solve limits (#275)

> **VOID (2026-12-28).** This specification must not be used. Its folder still held GPL files of other units, and its runs read the bodies of python/snel/cal_gain.py (c-src: the refant and SNR rules taken from CASA), and of python/snel/cal_bandpass.py, so no row can be shown to come from public sources and black boxes alone. A fresh run in a folder without all 68 GPL files writes the spec again from nothing. Keep this note, its probes and its outputs away from every later spec and code run of M12.

2026-12-28 · Clean-room specification for the MIT replacement · **Frozen after comparison with CASA 6.7.6.14.**

The compatibility target is the behaviour visible at the snelkat 0.7.0 wheel boundary.
The exported main callers still depend on this unit. The reason for replacement is
licensing. No scientific change, timing claim or adjustment of defaults is proposed.
A discrepancy is a separate decision for the owner. This note specifies observations
and the interface, without prescribing an internal decomposition.

**55 rules** · 9 public (D), 36 probe (P), 10 own (O). Follow the measured
wheel rule where the public wording or CASA task output differs. All 55 rules
stand after the second glacier run. The task results below distinguish a
missing solve from a rejected reference. Later corrections need a dated
amendment with evidence.

## Evidence key and complete reading record

All three public pages were fetched **2026-12-28** and checked again that day.
These are all the URLs opened across the three runs. Run 3 used the recorded
public statements and opened no URLs.
The key in a row supplies its URL and date. Quotation marks indicate short verbatim
extracts. Other public sentences are paraphrased with their parameter or paragraph.

- **G** · [CASAdocs, gaincal](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.calibration.gaincal.html), signature, parameter summary and Details for `refant` through `minsnr`.
- **B** · [CASAdocs, bandpass](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.calibration.bandpass.html), signature, parameter summary and Details for the same available arguments. Also checked the G and B `smodel` parameter statements.
- **S** · [CASAdocs, Synthesis Calibration](https://casadocs.readthedocs.io/en/stable/notebooks/synthesis_calibration.html), Solving for Calibration, paragraphs on the reference, SNR and baselines, and polarization discussion.

The following is the local reading record for the three runs, including partial reads and matched lines.

- Owner's brief for #275, `AGENTS.md`, `research/README.md` (index), `research/STATE.md` (current block and recent log).
- `core/src/cal/mod.rs`, `core/src/cal/diag.rs`, `core/src/cal/leakage.rs` (unrelated test namespace), `core/py/src/cal_gain.rs`, `core/py/src/lib.rs`, `core/py/src/cal_pol.rs` (other parameter occurrences), `core/src/solve.rs`, `core/src/jones.rs`. Symbol checks in the exported Rust trees identified the binding calls below.
- `python/snel/cal_gain.py`, `python/snel/cal_bandpass.py`, `python/snel/cal_amplitude.py` (caller checks), `tests/test_cal_gain.py`, `tests/test_c2e_calibrate.py`, `tests/test_w2_commands.py` (fixture and test contracts), `tools/gain_hash_gate.py` (gate description).
- The five probe scripts and both glacier logs linked below, plus the previous drafts of this note. No issue page, implementation history, upstream source, design notes or installed files were consulted. Only the supplied issue brief and exported main were available for the queue check.

### Reproduction

All measurements below are small black-box probes. Run from the export root.
Set `CARGO_BUILD_JOBS=4` and `RAYON_NUM_THREADS=4`. The Windows runs also set
`OMP_NUM_THREADS=1` and `OPENBLAS_NUM_THREADS=1`. Use
`D:\rang\tmp\m4-design\bbox\Scripts\python.exe -I -B` followed by the relative
script path for L, R, P and W (snelkat 0.7.0, NumPy 2.5.5). Each evidence cell gives
the named run and its relevant output, abbreviated to the tested coordinates.

- **L** · [limits.py](results/mit-spec-m12/limits.py), graph masks from `cal_gain_minblperant` and a public `cal_gain.solve` sweep on 15 pairs, 8 channels, unit parallel model and independent complex noise (seed 1207, scale 0.05 per component). Mask 1 means accepted for graph output and flagged for the SNR sweep. Masks run in increasing antenna order, hand fastest for SNR.
- **R** · [reference_cases.py](results/mit-spec-m12/reference_cases.py), direct `cal_gain_apply_refant` inputs. Default five antennas at x = 0,10,20,30,40, one hand and channel. Each string gives missing antenna IDs for one time. The input modulus is `2+a+h+c+t` and angle in degrees is `10+20a+(7+3a)t+11h+13c` unless overridden. Output is used IDs, alternate bit, flag counts, then selected detailed rows as amplitude@degrees (rounded, * flagged).
- **P** · [precision.py](results/mit-spec-m12/precision.py), the same binding, 3 times, 4 antennas, 257 channels, complex normal components (seed 275), antenna 2 set to unity. Counts require equality of **both** binary64 bit patterns via uint64 views. Candidate expressions use measured previous outputs. The additional `axes` cases cross the eight signed-zero representations of ±1 and ±i with those targets and all four complex zero sign combinations. Counts compare both words of each complex result, including the sign bits of zeros.
- **W** · [wheel_cases.py](results/mit-spec-m12/wheel_cases.py) runs `cal_gain.solve` and `cal_bandpass.solve` on the synthetic arrays defined by C below, with unit parallel model and zero cross terms. It uses increasing pairs in time order, one G bin or eight B bins. It prints IDs, alternate bit, channel, six chronological flag masks and antenna 3 phases in R/L order. It checks that the two hands’ masks agree on the printed channels in the noiseless cases.
- **C** · [casa_cases.py](results/mit-spec-m12/casa_cases.py), CASA task comparison on a temporary synthetic MS, seven antennas, six ten-second integrations, eight channels, one field and spectral window, 21 cross pairs per time. Parallel gains have antenna phase slopes `20+3t` and `20−2t` degrees per antenna index. Noise only in the SNR sweep (seed 1207, scale 0.03 per component). The second probe assigns noise by time and unordered pair so row order does not select the noise. G and B each test the lowest positive finite unflagged SNR away from antenna 0, with the neighbouring binary32 cuts and equality. Select the cell separately for each solver. All MS and calibration tables are transient under the probe directory.

**First attempt on glacier** · [CASA 6.7.6.14 diagnostic](results/mit-spec-m12/casa-output-glacier-1.txt),
2026-12-28 06:16:29–30 in the log, exit 1. The fixture already called
`me.direction`. Its bare `12h` was a time quantity. CASA reported
`Quantum::cos illegal unit type 'h'` before rejecting the direction record in
`setfield`. No baseline, gain or bandpass result was produced. The second
probe supplies J2000 angles `180deg`, `34deg` (same sky position), prints the
record and checks its type before calling `setfield`. The separate measures
data warning has no demonstrated effect on this failure.

**Second attempt on glacier** · [CASA 6.7.6.14 output](results/mit-spec-m12/casa-output-glacier-2.txt)
on 2026-12-28, 06:28:38 in the log. The coordinator reported 46 s and exit 0.
The log confirms the J2000 direction, six times, 126 rows, the expected
antenna offsets, `M12 end` and `rc=0`. CASA warned about the measures data
and a stale leap-second table. Comparisons use integration indices, with no
claim about absolute UTC or astrometric accuracy. Solver diagnostics are
retained below. The coordinator ran C with this PowerShell command. The
spec writer did not run WSL or Docker.

```powershell
wsl -d Ubuntu -- docker run --rm --network none -e HOME=/tmp -v /mnt/d/rang/tmp/m12-spec/src:/mnt/d/rang/tmp/m12-spec/src --entrypoint /opt/casa/bin/python rang-o-casa:6.7.6.14 -I /mnt/d/rang/tmp/m12-spec/src/research/results/mit-spec-m12/casa_cases.py
```

## Required interface

The normative rows are the numbered rows in the tables. **Own** denotes local
caller requirements or choices, **public** denotes a public sentence, and **probe**
denotes a measured behaviour. Classifications count each rule once. Use zero-based
IDs and C order throughout. Let T, F, A, H, C denote time bins, frequency bins,
antennas, parameters (hands), and reference channels. In the gain caller H = 2 and
C = F. In a probe label C refers to CASA.

| ID | Contract | Basis |
| --- | --- | --- |
| O01 | Keep `snelkat_core::cal::reference` public with accessible `Mode::Flex` and `Mode::Strict` variants. | own · `core/src/cal/mod.rs:36`, `core/py/src/cal_gain.rs:17,348` |
| O02 | `minblperant_ok(&crate::solve::Problem<'_>, usize) -> Vec<bool>` returns exactly T×F×A entries indexed by `(t*F+f)*A+a`. No input mutation or Result here. | own · binding lines 279–317 and `cal_gain.py:675–681` |
| O03 | Use Problem's `nrow,nchan,ntime_bins,nfreq_bins,nant` (usize), `antenna1,antenna2,time_bin` (u32 per row), `freq_bin` (u32 per input channel). Use `flag_row[row]` and `flag[j]` (u8), `data` (f32 pairs) and `weights[j]` (f32), correlations ordered parallel, cross, cross, parallel. At `j=4*(row*nchan+chan)+corr` the complex data are at `2j,2j+1`. The binding supplies `model` as `Model::Stored`. The graph does not need to read it. | own · `solve.rs:48–68`, binding lines 45–112 |
| O04 | `apply_refant(&mut [crate::jones::C64], &mut [bool], usize, usize, usize, usize, &[f64], &[usize], Mode) -> Result<Output, Error>`. Dimension arguments are T,A,H,C in that order. Gains and flags use `((t*A+a)*H+h)*C+c`. `C64` has binary64 `re,im`. Next arguments are A consecutive XYZ triples, ordered IDs and mode. | own · binding lines 328–363, `jones.rs:5–8` |
| O05 | Provide success fields `pub refant: Vec<i32>` of length T and `pub used_alternate: bool`. Error has public tuple field `.0` usable as a Python ValueError message (String suffices). Output and Error here are descriptive names. Callers infer both. | own · binding lines 350–363 |
| O06 | The binding already validates input lengths and problem indices. It converts nonzero flag bytes to true and writes booleans as 0/1. Return an error for an invalid list before updating any output. Assume buffers of the required lengths and valid problem indices. Check reference IDs and H,C as in P13 and P33. | own · binding lines 295–363 |
| O07 | Python owns validation, flags autocorrelations and nonfinite inputs, groups rows by time and ORs failure of either endpoint into every correlation of that baseline cell **before** the diagonal solve. Keep the graph mask separately as `GainSolution.blperant_ok`. `BandpassSolution` carries the final flags and kernel flags but omits the graph mask. | own · `cal_gain.py:522–556,574–582,617–714,786–799`, `cal_bandpass.py:142–169` |
| O08 | In the CASA-rules path the solver receives reference −1. Python assembles all times, broadcasts kernel flags to two hands, applies the SNR cut, then transposes `[T,F,A,2]` to contiguous `[T,A,2,F]` for one reference call per window. Reverse the transpose afterwards. Leave SNR, errors and solver metadata intact. No additional Rust SNR entry point. | own · `cal_gain.py:704–799` |
| O09 | Keep the current G and B paths and amplitude caller. B can pass a strict mode in snelkat, and any requested gap filling follows referencing. Store the selected ID in G table ANTENNA2. | own · `cal_bandpass.py:113–169,270–273`, `cal_amplitude.py:86–95`, `cal_gain.py:2042–2060` |
| O10 | The G and B array interfaces default to reference ID 0 with `casa_rules=True`, flex, k=4 and cut 3.0. MS gaincal resolves names to indices first. Python accepts an index or ordered list and validates all IDs. Strict may supply dummy positions. | own · `cal_gain.py:336–354,574–582,767–770,1946–1948`, `cal_bandpass.py:124–130` |

## Public contract

| ID | Rule | Public sentence or parameter statement |
| --- | --- | --- |
| D01 | Take a prioritized list, first antenna preferred. | public · G and B `refant` allow ordered antenna names and give an index example. S describes trying the next listed antenna. |
| D02 | Gain reference mode defaults to flex. Switch if the current reference drops out. | public · G `refantmode` lists flex as default and says “switch to another”. |
| D03 | Strict uses only the first entry. | public · G `refantmode`, strict, “only the first is used”. |
| D04 | Reject the entire strict interval when the preferred antenna is absent. | public · G `refantmode`, strict, “flag all antennas at that solution”. |
| D05 | Apply a common phase rotation to each hand after solving. | public · S describes post-solve phase rotation and says the “two polarizations are referenced independently”. |
| D06 | Preserve the new reference's phase across a handover. The preferred antenna can resume at a nonzero phase. | public · S, reference dropout paragraph, “usually at a new value (not zero)”. |
| D07 | Count baselines to other antennas per solution. Default minimum 4. Exactly meeting the minimum qualifies. | public · S `minblperant` describes baselines to other antennas. G and B give 4 and say ten suffices for a request of ten. |
| D08 | Default SNR limit is 3.0 for G and channelized B. | public · G and B `minsnr` defaults. B limits the option to “bandtype = B”. See L below for equality. |
| D09 | Treat B's task surface separately from G's when testing CASA. | public · B signature lists `refant`, `minblperant` and `minsnr`, with no `refantmode` argument. |

## Baseline eligibility and SNR

For the first nine probe rows, `k` is the requested minimum. L graph outputs are
in k = 0 through 5 order where several are printed. The mask experiments vary one
property at a time. The split experiments test combinations.

| ID | Rule | Probe and observed output |
| --- | --- | --- |
| P01 | Use independent graphs for each mapped time and frequency bin, including unused bins. | probe · L `bins`, input channels mapped [1,0,1], returns `11000/11100/00000/00000/00011/00011`. |
| P02 | Ignore any nonzero row flag and all self pairs. | probe · L `row 1` with byte 2 → 00. `auto` at k=1 → 00000. |
| P03 | Require all four flags clear in a row-channel sample. | probe · L `flag` sweep over bit masks 0…15 accepts only 0. `adjacent` with byte 2 → 101. |
| P04 | Require positive weights on both parallel correlations. Cross weights do not enter this test. | probe · L `weight` accepts masks 9,11,13,15 only (bit j sets weight j to one). All −1 or NaN → 00, +∞ or 1e−30 → 11, `negative cross` → 11. |
| P05 | Require complex DATA unequal to zero on both parallel correlations. No test of the cross values or model amplitude. | probe · L `data` accepts 9,11,13,15 only, imaginary-only, negative and 1e−30 pass. `model` accepts all 16 masks. Raw NaN and infinity in DATA pass this direct probe. O07 acts first in Python. |
| P06 | A single sample must meet the conditions together. One qualifying sample anywhere in the bin establishes its pair. | probe · L `split flag/weight/data` opposite missing hands on two channels → 00, adding a good row → 11. `onechannel` → 11. |
| P07 | Count distinct undirected neighbours. Repeating, reversing or observing the pair in more channels cannot raise the count. | probe · L `single` and `duplicate` both give 11000 at 1 and 00000 at 2 despite two channels. |
| P08 | Keep the maximal subset with each degree at least k **within the subset** (graph k-core). Include disconnected qualifying components. | probe · L `tail` at 2 → 11100, `longpath` at 2 → 32 zeros, `islands` at 2 → 111111. `complete` at 4 → 11111 and at 5 → 00000. |
| P09 | At k=0 accept even isolated antennas and empty bins in this mask. | probe · L `empty0` → 111/111, `allflag 0` → 11. This says nothing about solver success. |
| P10 | Require `snr > float32(minsnr)` independently per hand in addition to kernel validity. | probe · L antenna 1 hand 0 SNR 90.40967559814453. Cut at the preceding f32 gives flags 000000101000. Equality, 1e−12 below equality and the next f32 all give 001000101000. |
| P11 | Reference eligibility uses the post-threshold flags. | probe · L strict, antenna 0 hand 0 SNR 90.98838806152344. One f32 below → used [0], flags 001000111010. Equal → [−1] and all 12 flags set. |
| P12 | With `casa_rules=False` bypass both limits and this reference pass. Use the solver's primary reference. | probe · L `off` with k=9 and cut 1e9 → 0 flags, all mask entries true, [0], false. Caller `cal_gain.py:671–706,761–766`. |

## Reference selection

The following rows apply to one invocation. “Previous” means the most recent
**successful** time in this invocation. “Primary” is the first supplied ID.
Do not infer reference IDs from the antenna whose phase is closest to zero.

| ID | Rule | Probe and observed output |
| --- | --- | --- |
| P13 | Reject an empty list or any ID outside [0,A), including unused entries, in either mode. Accept duplicate valid IDs. | probe · R `empty, badref, badextra, badstrict` → `refant list empty or out of range`. `dups` with [0,0,4] → [4,4]. `no_antennas` and `both_invalid` (empty list and C=0) give the list error first. |
| P33 | After list validation require H in {1,2} and C positive. | probe · R `third_hand, no_hands, no_channels` → `npar must be 1 or 2 and nchan positive`. |
| P34 | Allow zero time bins. Return an empty ID vector and false. | probe · R `no_times` → `[] 0 bad []`. |
| P14 | The Python layer requires positions for flex and validates mode and reference separately. | probe · L `check` → `refantmode='flex' needs the antenna positions`, `refantmode must be 'flex' or 'strict'`, `refant out of range` for [] or 6 of 6. |
| P15 | Choose one antenna for the entire time. A candidate needs at least one unflagged channel **in each hand**. | probe · R `nohand` → [1], `cross` → [0] despite disjoint hands. `good1/32` → [0] with 31 bad cells. `allpartial` → [−1], 10 bad. |
| P16 | Before the first success, test current availability alone. | probe · R `start` → [1,1,0,0], `fromgap` → [−1,1,1,1]. First successful reference phase 0° in both. |
| P17 | Thereafter require availability both now and in the previous success. Test the two times separately. A common good channel is unnecessary. | probe · R `disjoint` → [0,0] with opposite channel halves missing. `separate` (disjoint antenna sets) → [0,−1,−1,0,0]. `overlap` → [0,1,1,1] despite listed 3 having returned. |
| P18 | In flex try the primary first whenever eligible, even after an alternate. | probe · R `switch` with only time 2 missing 0 → [0,0,1,1,0,0]. `flexpartial` with a whole hand missing → [0,1,1]. |
| P19 | Next prefer the last successful reference ahead of other alternates, even those listed earlier. | probe · R `rank` list [0,2,4], missing [none,02,0,0,04,0,0] → [0,4,4,4,2,2,2]. `sticky2` → [0,1,2,2,2,2]. |
| P20 | Then try the remaining supplied IDs in order. | probe · R `listorder` list [0,4,2] with 0 missing → [4]. `ordered` list [0,3,2] → [0,3,3,3,0]. `firstother` → [1,4,0,0]. |
| P21 | If exhausted, search beyond the list. Order by increasing **squared** Euclidean XYZ distance from the **last supplied ID**, fixed for the invocation. | probe · R `anchorList3/4` x=[0,100,101,495,500], 0,1,4 absent. Lists [0,4,1] and [0,1,4] yield [0,2] and [0,3]. `anchor2` x=[0,5,−6,7,11], list [0] → [0,1,2,2], although 3 is nearer to 1. `3d,3d2,3d3` → [3],[2],[1]. |
| P22 | Break equal distances by increasing ID. | probe · R `tie` x=[0,−2,2,4,5] → [0,1,1], `coincident` → [1], `nonzero_tie` with primary 2 → [0]. |
| P35 | Compare binary64 `(dx*dx + dy*dy) + dz*dz` directly, where d is the position difference from the P21 origin. | probe · R `almost` separates 1+2⁻³⁰ from 1. `root_tie` picks 2 over 1 for squared distances 1 and 1+2⁻⁵² even though their square roots round to 1. R `sum0/1/2` with the unit component on x/y/z respectively and two small components gives [1],[1],[2]. |
| P23 | Strict never falls back. A whole missing hand disqualifies the primary, a partial hand need not. | probe · R `strict` with [0,3] → [0,−1,0,0]. `strictpartial` → [0,−1,0]. `partial1-1-2x3` → [0,0,0], bad [0,1,0]. |
| P24 | If nothing qualifies, report −1, set all flags for that time, leave complex samples untouched and retain previous successful history. | probe · R `strict` time 1 has five flags with original phases 17,40,63,86,109°. `bridge` → [0,1,−1,2,0,0], antenna 2 holds 43° across the failed interval. `gapcarry` → [0,1,−1,1,1]. P `axes-failed` matches input bits on 192/192 complex cells. |
| P25 | On success keep existing flags. The returned alternate indicator is true if any successful ID differed from primary, including a first-time alternate. A failure alone does not count. | probe · R `switch` alternate 1, bad [0,0,1,0,0,0]. `alt_then_gap` [1,−1] → 1. `strict` and `never` → 0. |

## Phase transfer and arithmetic

Let `r` be the selected ID for this time. For a given hand and channel let `q`
be the unit phase of its current input at r and `u` the unit phase of the
**already referenced output at r** at the previous success. Let `D` be complex
division as measured below. Angles in the examples are rounded only for display.

| ID | Rule | Probe and observed output |
| --- | --- | --- |
| P26 | Derive q and u independently per hand and channel. Only use u if there is history. | probe · R `full` first phases [0,20,40,60,80]°. In `segmented` antenna 1 has [23,−120,62,23]° at time 1 and keeps all four phases at time 2. |
| P27 | A flagged reference cell contributes unit phase 1 on its own side of the ratio. This does not flag other antennas or skip the opposite side. | probe · R `phasegap` antenna 1 channel 0 phases 20°,20°,70° flagged,0°. `carry` begins with flagged 20° then 0°. P `partial0/1` ratio matches 1/1 each. P `axes-now-flag` matches division by 1 on 96/96 targets versus 64/96 unchanged. |
| P28 | For unflagged z use magnitude `m=hypot(re,im)`. Below `2^−23` use phase 1, including zero. At equality normalize. Magnitude does not select r. | probe · P `tiny` final three, immediately below/at/above 1.1920928955078125e−7 on imaginary axis, give 1,−i,−i on a unit target. `diagonal` rotates with subthreshold components but larger modulus. R `zeroFalse` → [0,0,0]. P `extremes` includes nonfinite raw references (NaN,1) and (1,+∞). Both give (NaN,NaN) on the unit target. |
| P29 | Normalize with componentwise binary64 division by m. Keep double precision throughout. | probe · P `first3` direct 257/257, reciprocal multiplication in normalization 136/257. `large` hypot 257/257 with reference scaled by 1e200. `extremes` 3+4i → 0.6−0.8i on unit target. |
| P30 | For `D(x+iy,a+ib)` use real `(x*a+y*b)/(a*a+b*b)` and imaginary `(y*a−x*b)/(a*a+b*b)`, with individual divisions. Preserve signs of zero. | probe · P `first0,first2,first3` direct 257/257 each. Multiplying each numerator by a rounded reciprocal gave 233,210,229. Simply multiplying by the conjugate gave 125 for each. |
| P36 | At the **first success** use `D(g,q)` directly for every antenna, including r and flagged targets. An initial run of failed times does not supply u. | probe · P `axes-first` and `axes-gap-False/True` match 96/96 with direct division, only 82/96 with `D(g,D(q,1))`. P `first0` matches all 257 reference cells. |
| P31 | With a previous success apply `D(g,D(q,u))` to each current gain g, even when u = 1. Use the same reference values for the whole antenna vector, including r and flagged targets. | probe · P `change1/2` ratio matches 257/257 each, replacing the inner quotient with a conjugate product gives 137 and 112. P `axes-next`, `axes-prev-flag/zero/tiny` and `axes-resume-False/True` all match 96/96 with the inner division, 82/96 without. R `switch` at time 2 reports flagged antenna 0 at −3° (input 24°), antenna 1 at 23°, antenna 2 at 49°. |
| P32 | Continue the phase transfer on every success, including unchanged references, strict mode and return to primary. Do not force a real reference value or reset phase on return. | probe · P `steady1/2,strict1/2,back1/2` ratio matches 257/257 each. Dividing by q alone in strict gives 219 then 193. R `switch` primary phases at times 3,4,5 are −6°,−6°,−6°. |

## CASA 6.7.6.14 comparison · frozen 2026-12-28

**Use the wheel rules above for every case.** C confirms the tested fallback
origin, delayed return, strict failure, pruning on the tail and rejection at
SNR equality. Differences in the output masks, reference history and phases
are recorded here for the owner. No task output changes the compatibility
target.

C returned all 38 case labels in [run 2](results/mit-spec-m12/casa-output-glacier-2.txt).
They cover 16 gaincal (G) and 14 bandpass (B) noiseless cases, plus a noise
control and three cuts per task. Of 228 case-times, 217 have rows and 11
have `NO_ROWS`. No `ERROR`, `SNR_ERROR` or `NO_TABLE` occurred. The log also
includes 36 iteration limit messages, some in cases with output. A solver
diagnostic by itself does not identify a rule in M12.

### Reading the comparison

Each sequence runs from t=0 to 5. Digits give W's `refant_used` or C's single
distinct ANTENNA2 per time. `–` means a returned −1. `×` means C omitted
the entire time. A returned −1 can accompany clear flags for an empty CASA
list. In a mask, 1 flags the antenna at that position, in ID order 0…6.
R/L are the two hands. G samples channel 0 and B samples 0 and 7. Numbers in
parentheses after the case name are C log lines, G then B where both apply.
The W and C labels encode task, case, ordered IDs, mode and k. For B, `flex`
is a label only (D09).

| Case and C lines | W result | C result and decision |
| --- | --- | --- |
| `full`, explicit 0 (12–17, 161–172) | `000000`, both masks clear. | Same IDs, masks and displayed phases. |
| `full`, empty (18–23, 183–194) | Both calls raise `refant out of range`. | Empty string gives `––––––`, all clear. Displayed angles match explicit 0 modulo signed zero. Keep O10, P13–P14. |
| `return`, flex 0 (24–29, 205–216) | `001100`. Antenna 3 R 60,69,75,81,90,99° and L 60,54,50,46,40,34°. | Same. Antenna 0 recovers at t=3, becomes reference at t=4 and retains −6/+4° there. Supports P17–P18 and P32. |
| `return`, flex 042 (30–35, 227–238) | `004400`. Antenna 3 at t=2 is 66/56°. | Same. The list chooses 4 before 2 even though 2 is closer to 0 (P20). |
| `return`, strict 04 (G 105–110) | `00–000`. At t=2 both masks are `1111111`. | Same. ID 4 cannot rescue the interval. ID 0 resumes immediately after the rejection (D03–D04, P23–P24). |
| `start` (36–41, 249–260) | `110000`. First reference 1 at 0/0°. | Same, including the first successful alternate and delayed return (P16–P18). |
| `rank`, flex 024 (42–49, 261–272) | `044422`. At t=5 antenna 3 is 57/62°. | B agrees throughout. G gives `0444×4` and 45/70° at t=5. Both retain 4 when 2 recovers at t=2,3 (P19). G reports an iteration limit at t=4. Without that time the last success is t=3, when 4 was usable and 0 absent. Preserve W's history. |
| `distance` (50–55, 273–284) | `012220`. | Same. At t=2, ID 2 is nearest to listed 0, whereas 3 is nearest to previous 1 (P21). |
| `exhaust`, flex 04 (56–61, 285–296) | `033330`. | Same. At t=1, ID 3 is nearest to last listed 4, whereas 1 is nearest to previous 0 (P21). |
| `gap` (62–68, 297–308) | `01–110`. All flagged at t=2. | `01×110`, no unflagged data at t=2. At t=3 both resume on 1 with antenna 3 at 78/48°. Carry across the gap (P24, P31). |
| `disjoint` (69–74, 319–330) | `0––000`. Both masks all ones at t=1,2. | Same. These times have rows. IDs 4–6 cannot bridge to 0–3 at t=0, even at the second attempt. Recovery uses t=0 (P17, P24). |
| `graph`, k=2 (75–82, 331–357) | `0000–0`. | `0000×0`. At t=1 both reject the two tail antennas (`0000011`), including 5 whose initial degree is 2. At t=2,3 both keep the four-clique and triangle respectively. Insufficient antennas for the pair at t=4 (P08). |
| `graph`, k=3 (83–92, 358–399) | `000––0`. | `000××0`. Same tail rejection and four-clique kept exactly at k. Insufficient antennas for triangle and pair (D07, P08). |
| `graph`, k=1 (G 111–120) | `000000`, all clear at t=1 and `0011111` at t=4. | `0×00×0`. Iteration limit at t=1 and zero chi-square diagnostic at t=4. Neither missing solve tests the graph mask. Keep W and direct L (P07–P08). |
| `cell`, k=4 (93–98, 400–411) | `000000`. Antenna 6 flagged in both hands at t=1…4. | Same IDs. Cross flag and parallel flag reject both hands at t=1,2. At t=3 zero RR DATA leaves **both clear**. At t=4 zero RR weight flags **R only**. At t=5 both solvers lose 6 only on B channel 0 among sampled bins. Keep P03–P06. |
| `holes` (99–104, 420–431) | `000110`. G flags 0 at t=3 only. B flags 0 at t=1,3 on channel 0 and t=2,3 on channel 7. | Same IDs and flags. ID 0 survives complementary missing halves at t=1,2 (P15, P17). G phases agree. B phases differ as detailed below. |

### Phase differences on the noiseless solves

To repeat the full comparison, use W's `solve(task, kind, refs, mode, k)`
for the nonempty lists in C's `cases_for(task)`. Join by label, time and
printed channel. Skip `NO_ROWS`. Compare `refant_used[t]`, both
`flags[t,c,:,h]` and, wherever both flags are clear,
`np.angle(gains[t,c,:,h], deg=True)` formatted with `.2f`. Subtract in
hundredths of a degree modulo 360°. W's usual output shows antenna 3 only.
Its `solve` result supplies all antennas. A first diagnostic read tried
`blperant_ok` on B and raised `AttributeError`. That field belongs to
`GainSolution`. Only the G mask was read on the successful repeat.

Of 246 expected time-channel records for those 28 cases, 15 were absent
(7 G times and 4 B times with two sampled channels). In the 231 returned
records, one ID differs (G `rank`, t=5) and nine individual hand flags
differ (antenna 6 in `cell`). Of 2,862 jointly clear phases, 78 differ at
printed precision. Within each affected time, channel and hand the difference
is common to all jointly clear antennas.

| Case | Time and channel | W antenna 3 R/L in degrees | C antenna 3 R/L in degrees | C minus W, R/L in degrees |
| --- | --- | --- | --- | --- |
| G `rank` | t=5, c=0 | 57/62 | 45/70 | −12/+8 |
| B `holes` | t=1, c=0 | −11.50/−9 | 69/54 | +80.50/+63 |
| B `holes` | t=2…5, c=7 | −13/−8, −7/−12, −1/−16, 8/−22 | 52/32, 58/28, 64/24, 73/18 | +65/+40 throughout |

For B channel 7, antenna 1 has −65/−40° in W versus 0/0° in C at t=2.
It becomes the reference at t=3 with those same respective phases. The
offset persists through the return of 0. C exposes no pre-reference gains.
These task outputs cannot distinguish a difference in incoming phases from
a different treatment of a flagged reference cell. Use the direct R and P
experiments for P26–P32. Flagged phases can also differ, e.g. at G strict
t=2 antenna 3 has −13/−8° in W and 52/32° in C, both flagged. Printed
angles say nothing about gain amplitudes or the product tolerance.

### SNR equality and reference eligibility

C and W each selected the lowest positive finite unflagged SNR away from
antenna 0 in their own control. Coordinates are (time, antenna, hand,
channel), with R=0 and L=1. Each triplet gives the previous binary32 value,
the control SNR and the next binary32 value. All twelve tests retained the
selected row and returned the control SNR unchanged at the printed precision.

| Task and source | Coordinate | Low, equal, high cuts | Selected antenna flags R/L in that order |
| --- | --- | --- | --- |
| G W | (2,6,0,0) | 158.5740509033203, 158.57406616210938, 158.57408142089844 | 00, 10, 10 |
| G C (121–150) | (0,1,1,0) | 149.3504180908203, 149.35043334960938, 149.35044860839844 | 00, 01, 01 |
| B W | (5,6,0,7) | 46.473018646240234, 46.4730224609375, 46.473026275634766 | 00, 10, 10 |
| B C (432–485) | (5,6,0,7) | 46.47393035888672, 46.473934173583984, 46.47393798828125 | 00, 10, 10 |

Both tasks in both boxes reject the tested hand at equality and above,
leaving the other clear (P10). The diagnostic text in C prints `SNR <`
even at equality. L tests rounding of a nonrepresentable cut in W.

The controls use `000000`. For the three cuts, W keeps `000000` for both
tasks. At t=0 CASA gaincal flags L on antenna 0 at the low cut and on
antennas 0 and 1 at equality and above. The corresponding sequences are
`110000`, `220000`, `220000`. In B both boxes flag R at t=5, channel 7 on
antenna 0 at the low cut and on 0 and 6 at equality and above. Both
retain `000000`. This distinguishes a lost hand in
the only G bin from one bad B channel (P11, P15). To repeat in W, read
`result.refant_used` and `np.argwhere(result.flags)` (time, channel,
antenna, hand) for the three solves in `threshold`. The absolute SNRs
differ, so the comparison concerns the predicate at each solver's own cut.

### For a later fix

These are separate owner decisions. Preserve the wheel outcomes in M12.
The black boxes establish the following differences and limits on diagnosis.

- **Fallback origin (P21).** G's `refantmode` describes proximity to the most recently used reference. Both CASA tasks and the wheel select as if measured from the last supplied ID in `distance` and `exhaust`. Keep the fixed origin.
- **Return and priority (P17–P20).** G describes switching back on return. S describes progressing down the list and preserving phase. Both boxes wait for overlap in `return` and retain 4 ahead of recovered 2 in `rank`. Document these qualifications. G's missing t=4 prevents a same-history comparison at t=5.
- **Cut equality (P10).** G and B describe rejection below the limit and S describes a minimum acceptable SNR. Both boxes also reject equality. Preserve the strict greater-than test. The cause of the different absolute SNRs is unknown.
- **API scope (O09–O10, P13–P14).** G and B describe empty `refant` as no referencing. C returns −1 without flagging in `full`. W defaults to 0 and rejects an empty list. W also exposes strict B, absent from B's task signature. These are interface differences.
- **Zero RR data and weight (P04–P06).** W's joint eligibility test removes all edges to 6 in these two `cell` intervals. The G mask is `1111110` in both and O07 propagates the failure to both hands. C's final flags differ. Its internal eligibility mask is unobserved. Do not loosen either wheel test.
- **B phases and missing solves (P24, P27, P31).** Keep the wheel's phase transfer and fixed output shape. The cause of the initial B offsets and the reason for CASA's convergence failures are unknown. A missing table time cannot establish a new reference rule.

## Acceptance gate for the replacement

Run with the replacement extension and archived inputs available. These are
required future checks. The probes above do not establish a passing replacement.

1. `python -m pytest tests/test_cal_gain.py tests/test_c2e_calibrate.py` passes.
2. At existing CASA comparison points keep valid baseline products `g[p] * conj(g[q])` within **4e−6** of CASA. Preserve the existing comparison domain and flags. The synthetic truth tolerance in an individual test does not relax this bound.
3. `python tools/gain_hash_gate.py` passes with **byte-identical** archived outputs. A skipped archive provides no evidence. Verify unchanged defaults directly on fixtures, including flag, reference and gain bytes. Stop on a changed default and refer it to the owner.

## For the coordinator

The M12 specification is frozen. All planned CASA comparisons are resolved
at the level of the recorded outputs. No further task run is needed to
choose the compatibility rules. Keep both glacier transcripts with the note.
The rewrite is for licensing. No change to default results is authorized.
No implementation, review, build, pytest, product gate, archive gate or commit
was done here. The supplied export has no branch or commit metadata.

Second spec-writing run on 2026-12-28 (Africa/Windhoek, UTC+02:00), first
clock reading 08:17:27, end 08:23:54 (0.108 h). No start/end times were recorded in
the earlier draft. This run added W, the near-tie, dimension and signed-zero
cases, and the corresponding rules P33–P36. These IDs appear with the rules
they qualify. P36 corrects the draft's use of an identity quotient at the
first success.

Third spec-writing run on 2026-12-28 (Africa/Windhoek, UTC+02:00), start
08:34:12, end 08:41:19 (0.119 h). Read the second glacier transcript and
repeated L, R, P and W on
the wheel (all exit 0, 50, 279, 31 and 77 stdout lines respectively).
Compared all returned noiseless records with nonempty lists and checked
the threshold sweeps separately. The spec writer used C's array generator
only. Glacier ran the CASA tasks. All five scripts compiled in memory.
Checks passed for the 55 rule IDs and their categories, seven local evidence
files, 38 case labels and line ranges, and all 12 threshold observations.
No files were excluded after partial reading.

Index entry for glacier to append to `research/README.md` at commit time.
This run may write only the note and probe scripts.

- [M12 reference antennas and solve limits](mit-spec-m12.md) (2026-12-28, #275). Frozen clean-room contract for flex and strict referencing, minimum baseline counts and SNR cuts, with wheel and CASA 6.7.6.14 evidence.
