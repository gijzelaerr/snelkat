# M19 · Empirical visibility weights

2026-12-28 · #288 · Specification only · **0.7.0 observations frozen, CASA 6.7.6 pending probe**

The main export still declares the reweighting module and links its variance function through the MIT Python binding. The brief excludes both providers for the licence rewrite. This is an interface and output compatibility requirement. No change to default science products is authorised. The export has no history. Its status as main and the unit boundary come from the brief.

Read the numbered rows as the contract. **P** gives public CASA context, **B** gives observed 0.7.0 behaviour or a quantitative inference tested against its outputs, **O** is own (including obligations from callers and the brief), **Q** is pending probe. For a difference, retain **B**. Do not turn a CASA option into a new snel option. There is no implementation or completed rewrite gate here.

## Evidence and notation

- [T, statwt](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.manipulation.statwt.html) and [T74, statwt 6.7.4](https://casadocs.readthedocs.io/en/v6.7.4/api/tt/casatasks.manipulation.statwt.html), retrieved 2026-12-28 through indexed public task-page passages. [W, Data Weights](https://casadocs.readthedocs.io/en/stable/notebooks/data_weights.html), fetched 2026-12-28. Each P row names the relevant sentence by section and paraphrases it, with these URLs and dates applying to each reference. These pages do not establish a 6.7.6 run.
- [observe.py](results/mit-spec-m19/observe.py) produces tags A–G. [paired.py](results/mit-spec-m19/paired.py) produces named cases. Each B row points to the corresponding script output in the receipts below. The probes use public Python calls, in-memory arrays, and an in-memory table session. The scripts contain the complete inputs. No data reduction or installed source inspection.
- R rows, C channels, P correlations, G distinct groups, K positive channel width, B = ceil(C/K). Numeric subscripts are zero-based. Shapes are in C order. Complex inputs are complex64 unless stated otherwise. `W` and `S` in output mean `WEIGHT` and `WEIGHT_SPECTRUM`. In the P table, W as a source means the chapter above.

## Public reference

| Rule | Public sentence, paraphrased | Source |
|---|---|---|
| P01 | SIGMA describes channel noise for DATA. | W, The SIGMA and WEIGHT columns, first definition |
| P02 | WEIGHT starts as inverse squared sigma and weights calibrated samples. | W, WEIGHT definition and equation |
| P03 | The optional spectrum columns encode channel dependence. | W, Weights in CASA 4.3 |
| P04 | Split unflagged complex measurements into real and imaginary components. | T, Description step 1 |
| P05 | For exposure e, use mean Σ(ex)/Σe and component variance Σ[e(x−mean)²]/N. | T, Description step 2 |
| P06 | Average the two component variances. | T, Description step 3 |
| P07 | Bin separately by baseline, data description and normally correlation. | T, aggregation paragraph |
| P08 | Scan, field and state boundaries normally separate samples. | T, combine paragraph |
| P09 | Integer chanbin partitions a spectral window from channel zero, retaining a short tail. | T, Channel Binning, integer example |
| P10 | `spw` takes all channels in one window, while a frequency width uses CHAN_FREQ offsets from each bin start. | T, Channel Binning, first two paragraphs |
| P11 | Integer timebin scales the integration duration. A quantity gives a physical time. | T, timebin parameter |
| P12 | Duration blocks restart at the next observed time after the preceding block expires. | T, block processing example with 110 s |
| P13 | The default is block processing. A sliding window is optional. | T, slidetimebin parameter |
| P14 | An empty fitspw uses all channels. A selection includes only those channels in the statistics. | T74, Including/excluding channels |
| P15 | excludechans reverses the fitspw selection. | T74, excludechans parameter |
| P16 | Omitted channels can receive a bin weight. Entirely excluded bins can fail minsamp. | T, exclusion example and T74, fitspw warning |
| P17 | CASA requires at least two unflagged samples and a minimum setting of two. | T74, minsamp parameter |
| P18 | CASA offers classic, chauvenet, fit-half and hinges-fences with minimum matching. | T74, statalg parameter |
| P19 | Residual uses corrected minus model, with a virtual model or no subtraction possible when the model column is absent. | T74, DATA column |
| P20 | A flagged cell does not contribute, but receives updated weights. | T, Other considerations |
| P21 | A zero-variance bin gets flags and zero weights. | T, Other considerations |
| P22 | With an initialized spectrum, derive WEIGHT from its median. | T, spectrum rules item 3 |
| P23 | Non-default channel binning creates a missing spectrum. Whole-window defaults can leave it absent. | T, spectrum rules items 4–5 |
| P24 | The output-column description assigns corrected and residual to the weight columns only. | T, output-column rules item 1 |
| P25 | A second passage says residual with corrected data leaves weights alone. This conflicts with P24. | T, spectrum rules item 2 |

## Boundaries the code writer must retain

| Rule | Requirement | Evidence |
|---|---|---|
| O01 | Export `pub mod reweight` from `snelkat_core` with `Statistic::{Classic, Mad, Clipped}`. | own · `core/src/lib.rs:75` and MIT binding |
| O02 | Provide Rust `variances(values: &[f32], valid: &[u8], group: &[u32], ngroup: usize, nchan: usize, chanbin: usize, statistic: Statistic, minsamp: usize)` returning a fallible pair of flat `Vec<f64>` and `Vec<u64>`. `Result<(Vec<f64>, Vec<u64>), String>` satisfies the caller. The precise error type is an own choice. | own · `core/py/src/reweight.rs:18–64` |
| O03 | Keep `snel._core.reweight_variances(nchan, chanbin, ngroup, values, valid, group, statistic, minsamp, var, count)`. The binding takes contiguous arrays and copies results to writable output buffers, returning None. | own · same binding and `core/py/src/lib.rs:3280` |
| O04 | Keep the test-only callable `_unique_int_rows(cols)` equivalent to unique rows of the column stack, lexicographically sorted, and a flat inverse, including widely spaced signed integers. | own · `tests/test_reweight_speed.py` call assertions |
| O05 | Keep test helper `_nanmedian(a)` as a scalar median ignoring NaN. An empty usable set gives NaN. | own · same caller, no private installed function invoked |
| O06 | Apply must bypass stage in off mode. Preserve the prior apply hash and omit the reweight summary. | own · `tests/test_apply_reweight.py` off assertions |
| O07 | The apply caller selects applied fields, supplies a session, retains warnings on zero usable weights and reports the result under `reweight`. Preserve the existing short-field warning and refusal to image a field without weight. | own · apply and #475 test callers |
| O08 | Work within a homogeneous spectral layout and linear cross-hand order for V. Selection, table creation and backups stay with the existing callers and WriteBack. Do not add a general MS selector. | own · task boundary and surviving session API |

### Settings and public Python API

The A2 receipt below is the complete positional order and defaults for `snel.reweight`. Include the methods in B03–B06. Calls in this specification are Python calls unless labelled Rust.

| Rule | 0.7.0 contract | Probe and observed output |
|---|---|---|
| B01 | Keep the module constants and public signatures exactly as recorded. | A1–A2, including `XY=1`, `YX=2`, `READ_BYTES=40` |
| B02 | Settings is immutable. Defaults in field order are `off, 16, scan, clipped, 200, 5, True`. | A2–A3, mutation raises FrozenInstanceError |
| B03 | `Settings.of(cfg)` takes the flat mapping, drops unknown keys, defaults absent fields, validates and preserves supplied values without normalizing their types. | A4, A5, A7 |
| B04 | `check()` returns None on success. Mode and statistic are exact members of `MODES` and `STATISTICS`. Reject other strings with the A5 ValueErrors. | A1, A3, A5 |
| B05 | Validate int-convertible chanbin and minsamp ≥1 and smooth ≥0. Even smooth passes. Validation accepts a fractional 1.5 and a string fill value. Use integers and a boolean in normal calls. | A4–A5 |
| B06 | `timebin_s()` maps exactly `scan` to None. Otherwise parse the string form as float seconds after removing one terminal lower-case s, require >0. Whitespace accepted by float is allowed. Invalid syntax and nonpositive values have distinct errors. | A6, including NaN rejected and inf accepted |
| B07 | `fitspw`, `excludechans` and `statalg` are not constructor parameters. Use `statistic`. There is no native CASA selection-string syntax here. | A7, paired chauvenet/hinges/half rejected |

### Block variances

| Rule | 0.7.0 contract | Probe and observed output |
|---|---|---|
| B08 | `block_variances` accepts (R,C) complex values, matching valid mask and length-R groups. Round to complex64 first. The bridge sees interleaved real/imaginary f32, u8 validity and u32 group numbers. | B1–B3, consecutive integers at 2²⁴ collapse |
| B09 | Each nonzero mask byte enables one sample. Reject the complex pair if either component is nonfinite. | B1 last, B3, B4 finite subset count 3 |
| B10 | Index output by group then floor(channel/K). Return (G,B) float64 variance and uint64 count. Aggregate all assigned rows and keep the final partial bin. | B2, group 1 counts [4,2] |
| B11 | Retain the original eligible count. If empty or below minsamp, report NaN. One sample with minimum one yields 0. | B2–B5 |
| B12 | A zero channel width, inconsistent lengths, out-of-range group or wrong output length must fail with the distinct B1 ValueErrors at the extension boundary. Zero channels with empty arrays succeeds. | B1 |
| B13 | Classic gives half the sum of the two population variances, dividing each centered sum by N. No Bessel correction. | B4, [0,2] gives 0.5, [0,2+2i] gives 1 |
| B14 | Use component medians and medians of absolute deviations for MAD. Average the central pair for even length. Return half the sum of squared deviations after scaling each MAD by 1.4826. | B4, [0,2] gives 1.09905138 and 1…6 gives 2.472865605 |
| B15 | Clipped starts at the complex component medians and the MAD variance. A zero starting variance returns classic without the clipping correction. | B4, [1,1,1,100] gives 918.84375 |
| B16 | For a positive start select whole complex samples inside the circle of squared radius 18 times the current variance about the current centre. Include the boundary. | B6 axis and diagonal transitions, B9 edge 11119.5 |
| B17 | Recompute the centre as component means of survivors. Recompute their population variance as for classic and multiply by `1.0011120606286232`, the observed factor consistent with `1/(1−9/(exp(9)−1))`. Apply even with no rejection. | B4, [0,2+2i] gives the factor, [0,1,2,100] gives factor/3 |
| B18 | Re-evaluate the original eligible set each round. Previously excluded samples can return. Use the corrected variance in the next radius. | B6, [-1,0,1] plus imaginary spike re-enters up to √(6 × factor) ≈ 2.45085, above initial 2.2239. Moving the centre to 1 shifts edge to 2.23756 |
| B19 | Limit to 20 selections including the initial one. A stable selection can terminate. The symmetric-pair experiment distinguishes 19 further refinements from convergence. | B10, 19 pairs leave the core, 20/21/22 leave 1/2/3 pairs in addition to the core |
| B20 | Do not re-test minsamp against the clipped subset or return its size as count. | B5, four admitted and three retained passes 4, fails 5 |
| B21 | Preserve order-sensitive precision. Reversing the B7 vector changes its lowest bits. Use the B7 and B8 hex results as diagnostics. | B7 first pair ends `7d` versus `7c` |
| O09 | A numerical prescription for classic is to widen inputs to f64, take separate component means in input row then channel order, then sum centered squares sequentially per component, divide separately and average. Use the probe vectors to check operation order. The exact internal reduction order and early exit test for clipped are unknown. | own · candidate evaluation order for B13, B17 and B21 |

B16–B19 are inferences from outputs. In B10 the core consists of 100 copies of (−1,0,1). Adding any listed prefix of symmetric pairs leaves the initial median zero and each spike within the initial radius 4.4478. With j pairs still included, the radius predicted by the measured classic value is √(18 × factor × classic[j]). For j = 1…22 it falls between the outer two amplitudes (below the first for j = 1). Thus each subsequent selection drops one pair. The final reported variance for 22 pairs is 0.39468227379296955, consistent with factor × classic[3]. No inference about source structure is needed.

### From selected rows to statistics

| Rule | 0.7.0 contract | Probe and observed output |
|---|---|---|
| B22 | `session_rows` selects integer row indices in table order by FIELD_ID membership. Intersect with SCAN_NUMBER membership for a nonempty scans argument. Empty fields selects nothing, empty scans imposes no restriction. | E1 |
| B23 | `unreachable` takes a column mapping and returns only requested, present fields whose best possible count is strictly below minsamp, mapped to that count. Ignore flags and actual noise. | E2, field 9 omitted, equality 2 passes |
| B24 | The bound is min(K,C) times the largest row count for one unordered baseline in the field. With fill disabled also partition by scan and time block. With fill enabled allow pooling across scans and times. | E2, E14–E15 |
| B25 | This bound can include autocorrelations even though estimation excludes them. | E18–E19, only autos still give bound 4 |
| B26 | `estimate` takes `read(name, rows, chans=None)`, row numbers and global C. A spectral read returns (rows, channels, correlations) for the supplied channel slice. Scalar columns give vectors. | E5–E6, F3 |
| B27 | Assign dense uint32 group numbers in ascending lexicographic order of (scan, time block, min antenna, max antenna). Map them back in input order. No reversal conjugation. Keep empty groups. | E3, E16, E18, identical imaginary signals on reversed pairs give 0.125 |
| B28 | For scan use block 0. For width t seconds use floor((TIME−earliest selected TIME in this scan)/t), including the exact boundary in the next block. Gaps do not reset the grid. | E3 4s, E4, E16, paired gaps |
| B29 | With details, keys are int64 (G,5) in order field, scan, block, lower antenna, higher antenna. Field is a label, not a split. The last input field in a shared group is observed. DATA_DESC_ID, STATE_ID and EXPOSURE are not requested. | E3 first two rows share key field 8, E5–E6 |
| B30 | Exclude FLAG_ROW, autocorrelations and cells flagged in the relevant correlation(s). A group with no usable samples still has entries. | E5, E7, E18 |
| B31 | `fit` is an optional per-input-row boolean inclusion mask, ANDed with eligibility. It keeps the output row mapping. A length-C mask fails on the 4×5 example. | E5 masked first count drops 4→2, length 5 fails |
| B32 | For residual, subtract MODEL_DATA from CORRECTED_DATA per cell and estimate each correlation separately. No automatic substitution for missing MODEL_DATA. | E8 residual variances, E9 two correlations, E13 KeyError |
| B33 | For stokes_v use the difference of corrected XY and YX (indices 1,2). Both must be good. Use half the variance of that difference, equivalently twice the variance of half the difference. A common sign or quarter-turn has no effect on this statistic. | A1, E7–E9, F2 cross, difference [0,6] gives 2.25 |
| B34 | V modes access both cross hands. A two-correlation input fails at index 2. Output variances have no correlation axis. | E7, E9 |
| B35 | `differenced` returns complex64 differences and a same-shaped boolean mask, both in original row order. In a multiple-row group sort by increasing time with ties in input order. The earliest row gives zeros and false. | D8 |
| B36 | Take current minus immediately preceding sample at the same channel times float32 1/√2. A pair is good iff both ends are good. Compute the numeric difference even for invalid pairs. | D8, difference 3 gives 2.1213202476501465 |
| B37 | A singleton group instead uses next channel minus current at the current position with the same scale and pair mask. Its last channel gives zero and false. | D8 singleton, E4 |
| B38 | stokes_v_diff applies that operation to the V proxy before variance estimation with the same V normalization. A flagged companion in a multi-row group does not trigger singleton fallback. | E7, E8, first two counts 1 and 1 in E7 |
| B39 | Singleton differences stop at each read edge. For 5 channels and K=2, whole, 2-channel and 4-channel reads give counts [2,2,0], [1,1,0] and [2,1,0]. | E4 |
| B40 | A missing or zero channel step reads all C. A positive step rounds down to whole K, at least one K, with final slice truncated to C. | E4, F3 |
| B41 | `chans_for` with no budget or zero returns C. For positive budgets on nonempty scans use max(K, min(C, K × floor(budget_bytes / (40 × R × P × K)))). | A1, D9–D10, 2880 gives 8, 3200 gives 9 |
| B42 | `estimate` returns (group, var) with float64 (G,B,P) residual or (G,B) V variance. With details append a dict containing keys, raw and count. Raw and uint64 count match var shape. | E5, E7, E10 |
| B43 | Raw retains sub-minimum estimates down to one sample. Threshold by count before regularisation, separately for each correlation and group. | E5 singleton raw 0 becomes NaN, E7 raw 27335.11 becomes 84000 after filling |
| B44 | `estimate` alone does not perform cross-scan fill. `estimate_rows` processes scans in numeric order, slices fit consistently, offsets groups into concatenated variance rows and returns int64 groups in input order, variance and a fill counter dict. | E10–E11, groups [1,0,1,0] |
| B45 | `chans_for_scan` is called with the scan row count. For empty residual input the two variance shapes differ, (0,B,P) in the small estimate and (0,1) for estimate_rows. | E10 callbacks [2,2], E12 |
| B46 | Off is a caller decision. Direct estimate with off returns a correlation-shaped result. | E17 |

### Missing estimates and the two weight columns

| Rule | 0.7.0 contract | Probe and observed output |
|---|---|---|
| B47 | `regularise` operates on (G,B), one correlation at a time. Zero smooth leaves holes alone. Positive smooth preserves finite estimates including zero. | D1 second row and E7 |
| B48 | At each missing block use the median ignoring NaN in the original row within ±floor(smooth/2), clipped to the row. If unavailable use the whole row median. All missing stays missing. | D1, widths 2 and 3 agree, width 4 fills with 15 between 10 and 20 |
| B49 | A nonfinite location is a hole. In D2 the window [-1,NaN,16] gives 7.5 and the infinite endpoint becomes 16. | D2 |
| B50 | `estimate_rows` with fill false leaves the regularised results and zero counters. With fill true, run `fill` on remaining holes after assembling scans. | E10 |
| B51 | For each field, ordered key antenna pair, channel block and correlation pool across scans and times. Use Σ(raw × count)/Σcount only for finite raw values and only if their summed count reaches minsamp. | D3 gives 4.2, D4 excludes infinite raw and its count |
| B52 | Only replace missing entries. A count-eligible donor may itself have an existing estimate different from raw. Leave it intact. | D3 retains 1 and 20 |
| B53 | Next fill holes using the available array median per (scan, time block, channel block, correlation), including pooled results and finite zeros. It can cross field labels in the same scan and time block. Leave unfillable holes NaN. | D3, D4 differing field and E10 |
| B54 | Return (filled variances, `{"pooled": n, "array": m}`). Count individual replacements, not samples or rows. | D3–D4, E10 |
| B55 | `weights_of` expands each group/block to its rows and channels through the truncated tail. For 2-D input broadcast to ncorr (default 4). For 3-D input keep the supplied correlation dimension. | D5 |
| B56 | For positive finite variance use reciprocal in double precision then round to float32. Otherwise write +0. Tiny positive variance can overflow on conversion. | D6, 0.03 yields uint32 bits 1107645781 and 1e−40 gives +inf |
| B57 | `row_weight` gives float32 (R,P), the median of strictly positive unflagged spectral weights per row and correlation. Ignore NaN, retain positive infinity, average the central pair for even length. No contributors gives zero. | D7, [1,0,0,4] gives 2.5, all flagged gives zero |
| B58 | Stage estimates through the session, ensures WEIGHT_SPECTRUM, then iterates `w.chunks(chunk_rows)`. For mixed chunks preserve unselected values by reading both weight columns. Write S then W as float32. No flag or sigma writes. | F2 part preserves 3 and 7, F3 |
| B59 | Use cell FLAG for the row median. FLAG_ROW alone does not suppress a weight at output. Assign spectral weights even to flagged cells. | F2 full row 2 has positive W, F2 cross first row has positive S and zero W |
| B60 | Explicit stage channel width overrides the budget. Otherwise use per-scan budget sizing then the estimate step rule. | F4 |
| B61 | Return the F1 dictionary with the seven settings, filled_blocks, selected row and group totals, elapsed seconds as float and the diagnostics below. | F1 full and none |
| B62 | `blocks_with_weight` is the fraction of variance entries with usable positive weight, or 0 for none. | F1 full 5/6, part 1/3, zero 0 |
| B63 | `unflagged_cells_at_weight_0` counts selected zero-weight cells where cell FLAG is false, even if FLAG_ROW is true. | F1 short 80, flagged 0 |
| B64 | `fields_all_weight_0` lists fields with unflagged cells but no usable weights. Entirely flagged fields do not appear. | F1 short [0,1], flagged [] |
| B65 | To compare CASA fit selections, the paired probe adds the complement of the selected **channels** to the estimator's FLAG input only, then takes the row median with actual flags. This is a probe input convention. | paired in/out W 0.020283118 / 0.003744588, emptybin versus partial S |
| B66 | The paired model case changes W when the model is subtracted. For fixed corrected values the exposure case gives the base W. | paired model 0.029988095, exp and base 0.025478810 |

## Gates and pending CASA comparison

| Rule | Acceptance condition | Evidence |
|---|---|---|
| O10 | Require byte-for-byte equality of **both** float32 columns against 0.7.0 on all reweighting fixtures. Compare actual contiguous bytes separately with shape and dtype checks. Test the off path and unselected rows as well. No tolerance here. | own · owner brief, G1 byte stream below and apply tests |
| O11 | Require the existing CASA G1 bound of 1e−5 relative on the matched classic arm. For each column compare the maximum absolute relative difference over nonzero CASA values, require finite outputs and exact zero agreement, and compare new flags against zero weights on initially clear cells. | own · `research/README.md` #55 gate, archived G1 fields and owner brief |
| O12 | Use matched inputs on both sides, constant exposure, no fill or smoothing, same samples, time/scan boundaries and channels. Compare classic corrected via a zero model, residual via the same nonzero model. Do not grant a pass on missing output, an exception or an unmatched arm. | own · execution protocol |
| Q01 | **pending probe** · Check denominator, normalisation, both columns, per-correlation isolation and the short tail. | paired base, tail, one, rfi |
| Q02 | **pending probe** · Resolve P24 versus P25 with the corrected and residual column values and sigma changes. | paired base, model |
| Q03 | **pending probe** · Check integer and physical time bins and scan boundaries. Test whether gaps restart CASA bins as P12 describes. | paired default, time, scan, gaps |
| Q04 | **pending probe** · Check FLAG, FLAG_ROW alone, median contributors and zero-variance flags. | paired flags, rowflag, flat |
| Q05 | **pending probe** · Check 11 versus 12 contributors at threshold 12, no passing bins at 13 and validation of 1. | paired min12, min13, min1 |
| Q06 | **pending probe** · Check fitspw inclusion and inversion and weights assigned to excluded channels. | paired in, out |
| Q07 | **pending probe** · Check partially and wholly excluded bins, zero masks, flags and medians. | paired partial, emptybin |
| Q08 | **pending probe** · Check unequal exposure against P05. | paired exp |
| Q09 | **pending probe** · Check absent spectrum creation for integer chanbin and whole SPW, plus an initialized spectrum. | paired create, spw, base |
| Q10 | **pending probe** · Record CASA outlier responses and rejected statistic names. Do not equate algorithms by their purpose. | paired rfi, chauvenet, hinges, half, mad, clipped |

The #55 index gives the tolerance. The archived `g12-256ch-rev1.json` and `g1-flags-minsamp200.json` G1 entries report 0.0 maximum relative errors for their own runs. The second includes row-weight error and new flags. These are historical observations, not evidence for 6.7.6 in this run. The underlying proposal is absent from this export. G2 quality results are outside this gate.

Use base, model, tail, one, time, scan, flags, flat, min12, min13, in, out, partial, emptybin, default, create and rfi for matched comparisons where the specified columns and inputs exist. Keep any failure. The remaining cases diagnose scope or known differences, including an intentionally inconsistent FLAG_ROW, unequal exposure, gaps, missing S under whole-window default, threshold 1 and incompatible statistic choices. No mapping of a CASA robust algorithm onto a snel one. Only the two-column comparison is a numerical equivalence test. Flag changes are a separate check. No fresh implementation or CASA run has passed either gate here.

## How to reproduce

From the export root on Windows use the approved executable. Keep stderr out of the transcript. Both probes catch exceptions and report only the type and first message line. No use of package source, private callables or installation paths for input.

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$py = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
& $py -I -B -W ignore .\research\results\mit-spec-m19\observe.py 2>$null
& $py -I -B -W ignore .\research\results\mit-spec-m19\paired.py --snel 2>$null
```

`observe.py --bytes` emits only the G1 fixture output, binary on stdout. Capture with a binary-safe process reader. Compare the reference and candidate byte streams, **not** text passed through PowerShell. Each of nine records has 3,840 bytes of W (240,4) then 61,440 of S (240,16,4), little-endian float32, last axis fastest. The mode order is residual, stokes_v, stokes_v_diff, each with classic, mad, clipped in that order. The candidate must be the intended build in its own isolated environment. Check its identity independently. Do not accidentally run 0.7.0 twice as a replacement test.

The synthetic G1 inputs use the W2 dimensions, baseline ordering, field/scan split and W1 random sequence, seed 20261106. Corrected data here are the synthetic input, model zero, pre-existing S = 3. Only field 0 is selected. K=4, scan, minimum 4, smooth 0, fill on, write chunks of 37. These are direct stage fixtures, distinct from the CLI pipeline fixtures. Also compare the existing apply test fixtures through the full caller when available, including off, residual, stokes_v, short scans and target rows. Exercise `test_apply_reweight.py`, `test_reweight_580.py`, `test_vdiff_reweight_417.py`, `test_reweight_minsamp_475.py` and `test_reweight_speed.py` on the candidate.

On 2026-12-28 the 0.7.0 binary stream was captured twice in memory and directly compared. Both runs produced 587,520 bytes, equality true. The 18 slices also matched the SHA-256 values in the tagged receipts. The paired local run covered 27 names, 24 returning columns and three rejecting unsupported statistics. A deliberately mismatched all-ones input exercised the comparison reader and reported nonzero relative errors in both columns. No CASA output was used in that check.

### Glacier only

Use CASA **6.7.6** Python in the container with the export mounted writable. `CASA_PYTHON` below stands for its executable. `paired.py` is the only CASA probe. It creates disposable, independent synthetic Measurement Sets within its script directory, using public simulator, clearcal, table and statwt calls. It leaves inputs elsewhere untouched. Return the complete `M19` stdout records including version and any errors, without library logs. The temporary directory is removed on normal exit.

```bash
cd /mnt/d/rang/tmp/m19-spec/src
export PYTHONWARNINGS=ignore CARGO_BUILD_JOBS=4 RAYON_NUM_THREADS=4
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$CASA_PYTHON" -I -B -W ignore research/results/mit-spec-m19/paired.py --casa 2>/dev/null
```

In a later clean run feed that stdout to the same 0.7.0 Python command as above, replacing `--snel` with `--compare` and supplying the records on stdin. Expect the CASA version and 27 distinct case records. Require `missing []` and review individual errors, finite checks and zero mismatches. The comparator prints full-array diagnostics, plus the first correlation with repeated rows compressed. E.g. `221100` means rows 0 and 1 use displayed vector 2, rows 2 and 3 use vector 1 and rows 4 and 5 use vector 0. CASA table axes are transposed into row-first order. Preserve both original output and the comparison when freezing Q01–Q10.

All paired cases use one cross baseline, one window, six rows, eight channels and four linear correlations. Time offsets normally advance by 10 s. At zero-based row i, channel c, correlation p, corrected data are (p+1) × [(i+1)(c+1) + imaginary unit × (2i−c²)]. The model is c + imaginary unit × i. CASA starts with W = 7, S = 5 where present and SIGMA = 3. Default test parameters are corrected, classic, K=2, timebin 1000s, minsamp 2, flag backup disabled. The CASES table and fixture function give every change, including mask and outlier positions. The local arm uses residual with model zero except for `model`, expands `spw` to eight channels, and represents one integration by 10s. It passes exclusions as a temporary mask in the probe reader. In and out select or omit 1–4 inclusive. Emptybin and partial omit 0–1 and 4–5 with K=2 and 4 respectively.

## For a later fix

- P05 weights by exposure. 0.7.0 does not read EXPOSURE. P07–P08 allow separate data descriptions and field/state boundaries. The measured grouping in B27–B29 assumes homogeneous data and can mix fields in a reused scan. Array fallback can also cross fields. Get an owner decision before altering this.
- P12 restarts at the next time. 0.7.0 keeps a scan-anchored grid. For offsets 0,10,35,45,56,66 and width 20 it groups [0,10], [35], [45,56], [66]. The documented restart would give [0,10], [35,45], [56,66].
- P17 forbids minimum 1. The package accepts it and can produce zero variance. P19 allows absent model fallback. The residual reader here raises KeyError. P21 sets flags, whereas this stage writes only W and S. FLAG_ROW used for fitting can still leave positive row weights or count as unflagged in the summary. B25 can overestimate attainable sample counts.
- B39 shows that a read boundary changes singleton V differences. Missing last pairs can change counts and weights. Preserve this for compatibility until explicitly changed.
- P18 robust names, time units, channel quantities, column policy and fitspw syntax are scope differences. Do not quietly add translations. Resolve the P24/P25 documentation conflict and any additional empirical discrepancies after the CASA run. Record faults separately from the compatibility result.

## Reading and access ledger

Local passages read in this export on 2026-12-28, including selected lines and caller signatures only where applicable.

- Owner brief for M19 (#288), `AGENTS.md`, `research/README.md` (index and #55 gate extracts), `research/STATE.md` (current status). The brief substitutes for issue access. No issue or history lookup.
- `core/src/lib.rs`, `core/py/src/lib.rs`, `core/py/src/reweight.rs`, `python/snel/core_cli.py`, `python/snel/formats/weightversions.py`, `python/snel/core_ms_write.py` and `python/snel/core_writeback.py`. Only MIT boundary, registration, API and caller information.
- `tests/test_apply_reweight.py`, `tests/test_reweight_580.py`, `tests/test_reweight_minsamp_475.py`, `tests/test_vdiff_reweight_417.py`, `tests/test_reweight_speed.py` (stopped at a comment about a fallback path, no use of that detail), `tests/test_weights_keep_536.py`, `tests/test_msv4_apply.py`, `tests/test_w2_commands.py` and `examples/w1_writeback.py`. Other filename hits were inventories, not documents read.
- `research/results/apply-reweight/g12-256ch-rev1.json` and `research/results/apply-reweight/g1-flags-minsamp200.json`. The new probes and their stdout below are part of this record.

Web ledger, 2026-12-28. Only public CASAdocs task and chapter URLs were requested. Direct task-page opens failed, so T and T74 use indexed passages. No linked source page was opened. The initial documentation search also returned automatic source-listing snippets. Those results were set aside and are not evidence. Subsequent extracts were filtered to the task page. No installed traceback line was used.

| URL requested | Result |
|---|---|
| https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.manipulation.statwt.html | T, indexed passages |
| https://casadocs.readthedocs.io/en/v6.7.4/api/tt/casatasks.manipulation.statwt.html | T74, indexed passages |
| https://casadocs.readthedocs.io/en/v6.7.0/api/tt/casatasks.manipulation.statwt.html | direct open unavailable |
| https://casadocs.readthedocs.io/en/v6.7.6/api/tt/casatasks.manipulation.statwt.html | direct open unavailable |
| https://casadocs.readthedocs.io/en/stable/notebooks/data_weights.html | W, opened |
| https://casadocs.readthedocs.io/en/v6.7.0/notebooks/data_weights.html | opened, same relevant definitions |

## 0.7.0 receipts

The transcript is stdout, with elapsed duration represented by its type and trailing spaces stripped. A–G labels are local to the script. `G1` here identifies fixture hashes and is distinct from the historical CASA G1 gate. In B4, B6, B8 and B9 the order is classic, mad, clipped.

<details>
<summary>A · Public interface and settings</summary>

```text
A1 0.7.0 2.5.5 ('off', 'residual', 'stokes_v', 'stokes_v_diff') ('classic', 'mad', 'clipped') 40 1 2
A2 Settings(mode: str = 'off', chanbin: int = 16, timebin: str = 'scan', statistic: str = 'clipped', minsamp: int = 200, smooth: int = 5, fill: bool = True) -> None
A2 block_variances(values, valid, group, ngroup, chanbin, statistic, minsamp)
A2 chans_for(nrow, nchan, ncorr, chanbin, budget_bytes)
A2 differenced(v, ok, group, times)
A2 estimate(read, rows, settings, nchan, fit=None, chans_per_read=None, details=False)
A2 estimate_rows(read, rows, settings, nchan, fit=None, chans_for_scan=None)
A2 fill(var, keys, raw, count, minsamp)
A2 regularise(var, smooth)
A2 row_weight(wsp, flag)
A2 session_rows(w, fields, scans=None)
A2 stage(w, rows, settings, chunk_rows, chans_per_read=None, budget_bytes=None)
A2 unreachable(rows, fields, settings, nchan)
A2 weights_of(var, group, nchan, chanbin, ncorr=4)
A3 Settings(mode='off', chanbin=16, timebin='scan', statistic='clipped', minsamp=200, smooth=5, fill=True) FrozenInstanceError cannot assign to field 'mode' None
A4 Settings(mode='residual', chanbin='3', timebin='scan', statistic='clipped', minsamp=200, smooth=5, fill='False')
A5 mode data ValueError reweight.mode must be one of ('off', 'residual', 'stokes_v', 'stokes_v_diff')
A5 statistic chauvenet ValueError reweight.statistic must be one of ('classic', 'mad', 'clipped')
A5 chanbin spw ValueError invalid literal for int() with base 10: 'spw'
A5 chanbin 0 ValueError reweight: chanbin and minsamp at least 1, smooth at least 0
A5 smooth -1 ValueError reweight: chanbin and minsamp at least 1, smooth at least 0
A5 minsamp 0 ValueError reweight: chanbin and minsamp at least 1, smooth at least 0
A5 minsamp 1 Settings(mode='off', chanbin=16, timebin='scan', statistic='clipped', minsamp=1, smooth=5, fill=True)
A5 minsamp 1.5 Settings(mode='off', chanbin=16, timebin='scan', statistic='clipped', minsamp=1.5, smooth=5, fill=True)
A5 smooth 2 Settings(mode='off', chanbin=16, timebin='scan', statistic='clipped', minsamp=200, smooth=2, fill=True)
A5 fill no Settings(mode='off', chanbin=16, timebin='scan', statistic='clipped', minsamp=200, smooth=5, fill='no')
A6 'scan' None
A6 '1' 1.0
A6 2 2.0
A6 '1.2s' 1.2
A6 '1e2s' 100.0
A6 '1 s' 1.0
A6 ' 3s ' ValueError reweight.timebin ' 3s ': scan or seconds, such as 120s
A6 '1min' ValueError reweight.timebin '1min': scan or seconds, such as 120s
A6 '1S' ValueError reweight.timebin '1S': scan or seconds, such as 120s
A6 '1ss' ValueError reweight.timebin '1ss': scan or seconds, such as 120s
A6 'SCAN' ValueError reweight.timebin 'SCAN': scan or seconds, such as 120s
A6 '0s' ValueError reweight.timebin must be positive
A6 -1 ValueError reweight.timebin must be positive
A6 'nan' ValueError reweight.timebin must be positive
A6 'inf' inf
A7 TypeError Settings.__init__() got an unexpected keyword argument 'fitspw' TypeError Settings.__init__() got an unexpected keyword argument 'excludechans' TypeError Settings.__init__() got an unexpected keyword argument 'statalg' Settings(mode='off', chanbin=16, timebin='scan', statistic='clipped', minsamp=200, smooth=5, fill=True)
```

</details>

<details>
<summary>B · Variance and clipping probes</summary>

```text
B1 (0, 1, 0, 0, [0], 'classic', 0) None [] []
B1 (2, 0, 4, 2, [0], 'classic', 1) ValueError chanbin must be at least 1 [-1.0] [0]
B1 (2, 1, 3, 2, [0], 'classic', 2) ValueError values must be nrow * nchan complex and valid nrow * nchan [-1.0, -1.0] [0, 0]
B1 (2, 1, 4, 1, [0], 'classic', 2) ValueError values must be nrow * nchan complex and valid nrow * nchan [-1.0, -1.0] [0, 0]
B1 (2, 1, 4, 2, [1], 'classic', 2) ValueError a group index is out of range [-1.0, -1.0] [0, 0]
B1 (2, 1, 4, 2, [0], 'classic', 1) ValueError var and count must be ngroup * nblock [-1.0] [0]
B1 (2, 1, 4, 2, [0], 'chauvenet', 2) ValueError statistic must be classic, mad or clipped [-1.0, -1.0] [0, 0]
B1 (2, 2, 4, 2, [0], 'classic', 1) None [1.0] [2]
B2 float64 uint64 [[0.0, nan], [2.5, 0.5], [nan, nan]] [[2, 1], [4, 2], [0, 0]]
B3 (0.5, 2) (0.0, 2) (nan, 0) (nan, 1)
B4 [1] [(0.0, 1), (0.0, 1), (0.0, 1)]
B4 [0, 2] [(0.5, 2), (1.09905138, 2), (0.5005560303143116, 2)]
B4 [0, 2j] [(0.5, 2), (1.09905138, 2), (0.5005560303143116, 2)]
B4 [0, (2+2j)] [(1.0, 2), (2.19810276, 2), (1.0011120606286232, 2)]
B4 [0, 1, 2] [(0.3333333333333333, 3), (1.09905138, 3), (0.33370402020954104, 3)]
B4 [1, 2, 3, 4, 5, 6] [(1.4583333333333333, 6), (2.472865605, 6), (1.4599550884167423, 6)]
B4 [8388608, 8388609] [(0.125, 2), (0.274762845, 2), (0.1251390075785779, 2)]
B4 [0, 0.1, 0.2, 0.4] [(0.010937500325962904, 4), (0.010990514127542837, 4), (0.01094966348945096, 4)]
B4 [1, 1, 1, 100] [(918.84375, 4), (0.0, 4), (918.84375, 4)]
B4 [0, 1, 2, 100] [(919.09375, 4), (1.09905138, 4), (0.33370402020954104, 4)]
B4 [0, 1, 2, 10, 100] [(755.1200000000001, 5), (4.39620552, 5), (7.852472725555764, 5)]
B4 [1j, (1+2j), (2+3j), (100+4j)] [(919.71875, 4), (2.19810276, 4), (0.6674080404190821, 4)]
B4 [0, 1, 2, nan, (nan+infj), (3+nanj)] [(0.3333333333333333, 3), (1.09905138, 3), (0.33370402020954104, 3)]
B4 [inf, nan] [(nan, 0), (nan, 0), (nan, 0)]
B5 [(0.33370402020954104, 4), (nan, 4)]
B6 [-1, 0, 1] 1 4.94779 [2.545058812, 1.09905138, 2.547889072]
B6 [-1, 0, 1] 1 4.94781 [2.545077391, 1.09905138, 0.33370402]
B6 [-2, -1, 0, 1, 2] 1 7.17169 [4.405078977, 2.472865605, 4.409977692]
B6 [-2, -1, 0, 1, 2] 1 7.17171 [4.405098926, 2.472865605, 1.001112061]
B6 [-2, -1, 0, 1] (1+1j) 3.14506 [2.354229252, 1.09905138, 2.356847298]
B6 [-2, -1, 0, 1] (1+1j) 3.14508 [2.35425101, 1.09905138, 0.625695038]
B6 [(-1-1j), 0, (1+1j)] 1 5.47278 [3.307936571, 1.373814225, 3.311615197]
B6 [(-1-1j), 0, (1+1j)] 1 5.4728 [3.307956632, 1.373814225, 0.66740804]
B6 [(-1-1j), 0, (1+1j)] (1+1j) 4.94779 [5.090117624, 2.19810276, 5.095778143]
B6 [(-1-1j), 0, (1+1j)] (1+1j) 4.94781 [5.090154783, 2.19810276, 0.66740804]
B6 [-1, 0, 1] 1j 2.45084 [0.813120314, 0.274762845, 0.814024554]
B6 [-1, 0, 1] 1j 2.45086 [0.813129518, 0.274762845, 0.33370402]
B6 [0, 1, 2] 1j 2.23755 [0.813121571, 0.274762845, 0.814025812]
B6 [0, 1, 2] 1j 2.23757 [0.813129973, 0.274762845, 0.33370402]
B6 [-1, 0, 1] (1+1j) 3.3851076 [2.398553669, 1.09905138, 2.401221006]
B6 [-1, 0, 1] (1+1j) 3.3851276 [2.398579092, 1.09905138, 0.33370402]
B7 [0, 1, 0, 0, 0] 0x1.47ae147ae147dp-4 0x1.47ae147ae147cp-4
B7 [1, 3, 2, 6, 11, 5, 4, 8, 2] 0x1.2aaaaaaaaaaacp+2 0x1.2aaaaaaaaaaaap+2
B7 [8000000, 8000001, 8000003] 0x1.8e38e38e38e38p-1 0x1.8e38e38e38e38p-1
B8 9 ['0x1.62db4d1b45733p+1', '0x1.3494dd6ad0698p+1', '0x1.6340530f8c9b3p+1']
B8 25 ['0x1.1d270ddb819c3p+1', '0x1.e406a722d0cf2p+0', '0x1.1d783bc6f6612p+1']
B8 101 ['0x1.4e063d544f97fp+1', '0x1.7b78c05b3e19ap+1', '0x1.4e655507075a7p+1']
B8 999 ['0x1.2f0357039de9dp+1', '0x1.21d0579e6cc2ap+1', '0x1.2f599a9b48c68p+1']
B9 [0, 0, 2500, -2500, 11119] [(11140572.88, 5), (6869071.125, 5), (11152961.872480156, 5)]
B9 [0, 0, 2500, -2500, 11120] [(11142352.0, 5), (6869071.125, 5), (1564237.5947322238, 5)]
B9 [-5000, -2500, 0, 2500, 5000, 11119.5, 0] [(12034282.464285715, 7), (6869071.125, 7), (12047665.316007977, 7)]
B10 0 0.3333333333333333 (0.33370402020954104, 300)
B10 1 0.35263871074206954 (0.33370402020954104, 302)
B10 2 0.37292829535569144 (0.33370402020954104, 304)
B10 3 0.39424385072849755 (0.33370402020954104, 306)
B10 4 0.41663182706272583 (0.33370402020954104, 308)
B10 5 0.44013813978163896 (0.33370402020954104, 310)
B10 6 0.46481179026416425 (0.33370402020954104, 312)
B10 7 0.49070311188768756 (0.33370402020954104, 314)
B10 8 0.5178637739105822 (0.33370402020954104, 316)
B10 9 0.5463467982597705 (0.33370402020954104, 318)
B10 10 0.5762086136809158 (0.33370402020954104, 320)
B10 11 0.6075071382401631 (0.33370402020954104, 322)
B10 12 0.6403017882972887 (0.33370402020954104, 324)
B10 13 0.6746556721930975 (0.33370402020954104, 326)
B10 14 0.7106313271036372 (0.33370402020954104, 328)
B10 15 0.74829509777133 (0.33370402020954104, 330)
B10 16 0.7877172991212165 (0.33370402020954104, 332)
B10 17 0.8289677171246834 (0.33370402020954104, 334)
B10 18 0.8721202410497051 (0.33370402020954104, 336)
B10 19 0.9172506079236493 (0.33370402020954104, 338)
B10 20 0.9644364128523545 (0.35303086636841424, 340)
B10 21 1.0137596691711732 (0.37334301423025607, 342)
B10 22 1.0653044167464691 (0.39468227379296955, 344)
```

</details>

<details>
<summary>D · Medians, fills, differences and weights</summary>

```text
D1 0 [[nan, nan, 10.0, nan, nan, 20.0, nan, nan, nan], [1.0, 30.0, 0.0, 4.0, 5.0, -1.0, 11.0, 12.0, 17.0], [nan, nan, nan, nan, nan, nan, nan, nan, nan]]
D1 1 [[15.0, 15.0, 10.0, 15.0, 15.0, 20.0, 15.0, 15.0, 15.0], [1.0, 30.0, 0.0, 4.0, 5.0, -1.0, 11.0, 12.0, 17.0], [nan, nan, nan, nan, nan, nan, nan, nan, nan]]
D1 2 [[15.0, 10.0, 10.0, 10.0, 20.0, 20.0, 20.0, 15.0, 15.0], [1.0, 30.0, 0.0, 4.0, 5.0, -1.0, 11.0, 12.0, 17.0], [nan, nan, nan, nan, nan, nan, nan, nan, nan]]
D1 3 [[15.0, 10.0, 10.0, 10.0, 20.0, 20.0, 20.0, 15.0, 15.0], [1.0, 30.0, 0.0, 4.0, 5.0, -1.0, 11.0, 12.0, 17.0], [nan, nan, nan, nan, nan, nan, nan, nan, nan]]
D1 4 [[10.0, 10.0, 10.0, 15.0, 15.0, 20.0, 20.0, 20.0, 15.0], [1.0, 30.0, 0.0, 4.0, 5.0, -1.0, 11.0, 12.0, 17.0], [nan, nan, nan, nan, nan, nan, nan, nan, nan]]
D1 12 [[15.0, 15.0, 10.0, 15.0, 15.0, 20.0, 15.0, 15.0, 15.0], [1.0, 30.0, 0.0, 4.0, 5.0, -1.0, 11.0, 12.0, 17.0], [nan, nan, nan, nan, nan, nan, nan, nan, nan]]
D2 [[1.0, 0.0, 4.0, -1.0, 7.5, 16.0, 16.0]]
D3 [1, 4, 6, 1, 1, 1] [nan, nan, nan, nan, nan, nan] [4.2, 4.2, 11.428571428571429, 11.428571428571429, 7.814285714285715, nan] {'pooled': 4, 'array': 1}
D3 [1, 1, 1, 1, 1, 1] [nan, nan, nan, nan, nan, nan] [nan, nan, nan, nan, nan, nan] {'pooled': 0, 'array': 0}
D3 [1, 4, 6, 1, 1, 1] [1.0, nan, 20.0, nan, nan, nan] [1.0, 4.2, 20.0, 11.428571428571429, 10.5, nan] {'pooled': 2, 'array': 1}
D3 [1, 1, 1, 1, 1, 1] [1.0, nan, 20.0, nan, nan, nan] [1.0, nan, 20.0, nan, 10.5, nan] {'pooled': 0, 'array': 1}
D3 [1, 4, 6, 1, 1, 1] [0.0, 1.0, 2.0, 3.0, nan, nan] [0.0, 1.0, 2.0, 3.0, 1.0, nan] {'pooled': 0, 'array': 1}
D3 [1, 1, 1, 1, 1, 1] [0.0, 1.0, 2.0, 3.0, nan, nan] [0.0, 1.0, 2.0, 3.0, 1.0, nan] {'pooled': 0, 'array': 1}
D4 [0, 1, 1, 0, 1] [[1.0, nan], [1.6666666666666667, nan]] {'pooled': 1, 'array': 0}
D4 [1, 2, 0, 0, 1] [[1.0, nan], [nan, nan]] {'pooled': 0, 'array': 0}
D4 [1, 1, 0, 0, 2] [[1.0, nan], [1.0, nan]] {'pooled': 0, 'array': 1}
D4 [0, 1, 0, 1, 0] [[1.0, nan], [1.0, nan]] {'pooled': 0, 'array': 1}
D4 [0, 1, 1, 0, 2] [[1.0, nan], [nan, nan]] {'pooled': 0, 'array': 0}
D5 (1, 3) float32 [[[1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0], [0.25, 0.25, 0.25, 0.25], [0.25, 0.25, 0.25, 0.25], [0.0, 0.0, 0.0, 0.0]]]
D5 (1, 3, 2) float32 [[[1.0, 0.5], [1.0, 0.5], [0.25, 0.125], [0.25, 0.125], [0.0, 1.0]]]
D6 [0, 0, 0, 0, 2139095040, 71362, 1107645781, 1099257173, 1090868565, 1089873762, 1082479957]
D7 float32 [2.5, 2.5, 1.0, 2.5, 6.0, 0.0, 2.0] [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
D8 [1, 1, 2, 1] [3, 2, 1, 1] complex64 [[-0.7071067690849304, -0.7071067690849304, 0.7071067690849304, 2.8284270763397217], [-4.242640495300293, -1.4142135381698608, -0.7071067690849304, 3.535533905029297], [-1.4142135381698608, 4.242640495300293, -4.242640495300293, 0.0], [0.0, 0.0, 0.0, 0.0]] [[1, 0, 1, 1], [1, 1, 1, 1], [0, 0, 1, 0], [0, 0, 0, 0]]
D8 [0, 0, 0, 0] [1, 1, 1, 1] complex64 [[0.0, 0.0, 0.0, 0.0], [0.7071067690849304, 0.7071067690849304, -0.7071067690849304, -2.8284270763397217], [2.1213202476501465, -0.7071067690849304, 2.8284270763397217, -2.1213202476501465], [2.1213202476501465, 2.1213202476501465, -2.1213202476501465, -1.4142135381698608]] [[0, 0, 0, 0], [1, 0, 1, 1], [1, 0, 1, 1], [1, 0, 1, 1]]
D9 None 9
D9 0 9
D9 1 2
D9 639 2
D9 640 2
D9 1279 2
D9 1280 4
D9 2000 6
D9 2880 8
D9 3200 9
D10 8 5
```

</details>

<details>
<summary>E · Grouping and input selection</summary>

```text
E1 None [0, 1, 2]
E1 [] [0, 1, 2]
E1 [1] [0, 1]
E1 [2] [2]
E1 no fields []
E2 False 2 {}
E2 False 3 {1: 2}
E2 False 5 {0: 4, 1: 2}
E2 False 200 {0: 4, 1: 2}
E2 True 2 {}
E2 True 3 {1: 2}
E2 True 5 {1: 2}
E2 True 200 {0: 6, 1: 2}
E3 scan [2, 2, 1, 0] [[10, 1, 0, 0, 1], [9, 1, 0, 1, 1], [8, 2, 0, 1, 2]] [2, 0, 4]
E3 6s [2, 2, 0, 1] [[9, 1, 0, 1, 1], [10, 1, 1, 0, 1], [8, 2, 0, 1, 2]] [0, 2, 4]
E3 4s [2, 3, 0, 1] [[9, 1, 0, 1, 1], [10, 1, 2, 0, 1], [7, 2, 0, 1, 2], [8, 2, 1, 1, 2]] [0, 2, 2, 2]
E3 10 [2, 2, 1, 0] [[10, 1, 0, 0, 1], [9, 1, 0, 1, 1], [8, 2, 0, 1, 2]] [2, 0, 4]
E4 None [0, 1, 1, 2] [[0, 0, 0, 0, 1], [0, 0, 1, 0, 1], [0, 0, 2, 0, 1]] [[2, 2, 0], [2, 2, 1], [2, 2, 0]] ['slice(0, 5, None)']
E4 0 [0, 1, 1, 2] [[0, 0, 0, 0, 1], [0, 0, 1, 0, 1], [0, 0, 2, 0, 1]] [[2, 2, 0], [2, 2, 1], [2, 2, 0]] ['slice(0, 5, None)']
E4 1 [0, 1, 1, 2] [[0, 0, 0, 0, 1], [0, 0, 1, 0, 1], [0, 0, 2, 0, 1]] [[1, 1, 0], [2, 2, 1], [1, 1, 0]] ['slice(0, 2, None)', 'slice(2, 4, None)', 'slice(4, 5, None)']
E4 3 [0, 1, 1, 2] [[0, 0, 0, 0, 1], [0, 0, 1, 0, 1], [0, 0, 2, 0, 1]] [[1, 1, 0], [2, 2, 1], [1, 1, 0]] ['slice(0, 2, None)', 'slice(2, 4, None)', 'slice(4, 5, None)']
E4 5 [0, 1, 1, 2] [[0, 0, 0, 0, 1], [0, 0, 1, 0, 1], [0, 0, 2, 0, 1]] [[2, 1, 0], [2, 2, 1], [2, 1, 0]] ['slice(0, 4, None)', 'slice(4, 5, None)']
E5 None uint32 float64 int64 uint64 [0, 0, 1, 1] [[0, 1, 0, 0, 1], [1, 2, 0, 0, 1]] [[30752.0, 84000.0, 135200.0], [30752.0, 39200.0, nan]] [[30752.0, 84000.0, 135200.0], [30752.0, 39200.0, 0.0]] [[4, 4, 2], [2, 2, 1]]
E6 ['ANTENNA1', 'ANTENNA2', 'TIME', 'SCAN_NUMBER', 'FIELD_ID', 'FLAG_ROW', 'CORRECTED_DATA', 'FLAG', 'MODEL_DATA']
E5 [True, False, True, False] uint32 float64 int64 uint64 [0, 0, 1, 1] [[0, 1, 0, 0, 1], [1, 2, 0, 0, 1]] [[32.0, 800.0, nan], [nan, nan, nan]] [[32.0, 800.0, 0.0], [nan, nan, nan]] [[2, 2, 1], [0, 0, 0]]
E6 ['ANTENNA1', 'ANTENNA2', 'TIME', 'SCAN_NUMBER', 'FIELD_ID', 'FLAG_ROW', 'CORRECTED_DATA', 'FLAG', 'MODEL_DATA']
E5 [True, True, True, True, True] ValueError operands could not be broadcast together with shapes (4,) (5,)
E7 residual (2, 3, 4) [[84000.0, 92528.0, 41568.0, 47600.0], [84000.0, 92528.0, 41568.0, 110832.0], [84000.0, 92528.0, 41568.0, 110832.0]] [[3, 3, 4, 4], [4, 4, 3, 4], [2, 2, 2, 2]] [[27335.111111111113, 34268.444444444445, 41568.0, 47600.0], [84000.0, 92528.0, 113664.0, 110832.0], [135200.0, 145800.0, 156800.0, 168200.0]]
E7 stokes_v (2, 3) [nan, nan, nan] [3, 3, 2] [110.22222222222221, 110.22222222222221, 100.0]
E7 stokes_v_diff (2, 3) [nan, nan, nan] [1, 1, 1] [0.0, 0.0, 0.0]
E8 residual [[[2, 2, 2, 2], [2, 2, 2, 2], [1, 1, 1, 1]]] [[[0.0, 0.5, 0.125, 0.0], [0.0, 0.5, 3.125, 0.0], [0.0, 0.0, 0.0, 0.0]]]
E8 stokes_v [[2, 2, 1]] [[0.0, 2.25, 0.0]]
E8 stokes_v_diff [[2, 2, 0]] [[0.0, 0.4999999407388822, nan]]
E9 residual (2, 3, 2)
E9 stokes_v IndexError index 2 is out of bounds for axis 2 with size 2
E9 stokes_v_diff IndexError index 2 is out of bounds for axis 2 with size 2
E10 False 2 [[nan, nan, nan], [nan, nan, nan]] int64 [1, 0, 1, 0] [[nan, nan, nan], [nan, nan, nan]] {'pooled': 0, 'array': 0} [2, 2]
E10 True 2 [[nan, nan, nan], [nan, nan, nan]] int64 [1, 0, 1, 0] [[404.0, 404.0, nan], [404.0, 404.0, nan]] {'pooled': 4, 'array': 0} [2, 2]
E11 [3872.0, 14112.0]
E12 (0, 3, 4) (0, 1)
E13 KeyError 'MODEL_DATA'
E14 True scan {0: 15, 1: 5}
E15 True scan {0: 10}
E14 True 7s {0: 15, 1: 5}
E15 True 7s {0: 10}
E14 False scan {0: 10, 1: 5}
E15 False scan {0: 5}
E14 False 7s {0: 5, 1: 5}
E15 False 7s {0: 5}
E16 [2, 1, 0, 3] [[0, 2, 0, 0, 1], [0, 2, 0, 0, 2], [0, 2, 1, 0, 1], [1, 2, 1, 0, 2]]
E17 (2, 3, 4)
E18 [0, 0, 1, 1] [[0, 1, 0, 0, 1], [0, 2, 0, 0, 0]] [4, 0] [0.125, nan]
E19 {0: 4}
```

</details>

<details>
<summary>F · WriteBack session observations</summary>

```text
F1 full {'mode': 'residual', 'chanbin': 2, 'timebin': 'scan', 'statistic': 'classic', 'minsamp': 2, 'smooth': 0, 'fill': False, 'filled_blocks': {'pooled': 0, 'array': 0}, 'unflagged_cells_at_weight_0': 8, 'fields_all_weight_0': [], 'rows': 4, 'groups': 2, 'blocks_with_weight': 0.8333333333333334, 'wall_seconds': 'float'}
F2 full [[3.2518211810383946e-05, 3.2518211810383946e-05, 1.190476177725941e-05, 1.190476177725941e-05, 7.396449746011058e-06], [3.2518211810383946e-05, 3.2518211810383946e-05, 1.190476177725941e-05, 1.190476177725941e-05, 7.396449746011058e-06], [3.2518211810383946e-05, 3.2518211810383946e-05, 2.551020406826865e-05, 2.551020406826865e-05, 0.0], [3.2518211810383946e-05, 3.2518211810383946e-05, 2.551020406826865e-05, 2.551020406826865e-05, 0.0]] [1.190476177725941e-05, 1.190476177725941e-05, 2.9014208848821e-05, 2.9014208848821e-05]
F1 part {'mode': 'residual', 'chanbin': 2, 'timebin': 'scan', 'statistic': 'classic', 'minsamp': 2, 'smooth': 0, 'fill': False, 'filled_blocks': {'pooled': 0, 'array': 0}, 'unflagged_cells_at_weight_0': 24, 'fields_all_weight_0': [], 'rows': 2, 'groups': 2, 'blocks_with_weight': 0.3333333333333333, 'wall_seconds': 'float'}
F2 part [[3.0, 3.0, 3.0, 3.0, 3.0], [0.00025826445198617876, 0.00025826445198617876, 0.00013888889225199819, 0.00013888889225199819, 0.0], [0.0, 0.0, 0.0, 0.0, 0.0], [3.0, 3.0, 3.0, 3.0, 3.0]] [7.0, 0.00019857667211908847, 0.0, 7.0]
F3 [('SCAN_NUMBER', [1, 2], 'None'), ('ANTENNA1', [1], 'None'), ('ANTENNA2', [1], 'None'), ('TIME', [1], 'None'), ('SCAN_NUMBER', [1], 'None'), ('FIELD_ID', [1], 'None'), ('FLAG_ROW', [1], 'None'), ('CORRECTED_DATA', [1], 'slice(0, 4, None)'), ('FLAG', [1], 'slice(0, 4, None)'), ('MODEL_DATA', [1], 'slice(0, 4, None)'), ('CORRECTED_DATA', [1], 'slice(4, 5, None)'), ('FLAG', [1], 'slice(4, 5, None)'), ('MODEL_DATA', [1], 'slice(4, 5, None)'), ('ANTENNA1', [2], 'None'), ('ANTENNA2', [2], 'None'), ('TIME', [2], 'None'), ('SCAN_NUMBER', [2], 'None'), ('FIELD_ID', [2], 'None'), ('FLAG_ROW', [2], 'None'), ('CORRECTED_DATA', [2], 'slice(0, 4, None)'), ('FLAG', [2], 'slice(0, 4, None)'), ('MODEL_DATA', [2], 'slice(0, 4, None)'), ('CORRECTED_DATA', [2], 'slice(4, 5, None)'), ('FLAG', [2], 'slice(4, 5, None)'), ('MODEL_DATA', [2], 'slice(4, 5, None)'), ('ensure', 'WEIGHT_SPECTRUM'), ('FLAG', [0, 1], 'None'), ('WEIGHT_SPECTRUM', [0, 1], 'None'), ('WEIGHT', [0, 1], 'None'), ('FIELD_ID', [0, 1], 'None'), ('write', 'WEIGHT_SPECTRUM', 0, 2, 'float32'), ('write', 'WEIGHT', 0, 2, 'float32'), ('FLAG', [2, 3], 'None'), ('WEIGHT_SPECTRUM', [2, 3], 'None'), ('WEIGHT', [2, 3], 'None'), ('FIELD_ID', [2, 3], 'None'), ('write', 'WEIGHT_SPECTRUM', 2, 2, 'float32'), ('write', 'WEIGHT', 2, 2, 'float32')]
F1 none {'mode': 'residual', 'chanbin': 2, 'timebin': 'scan', 'statistic': 'classic', 'minsamp': 2, 'smooth': 0, 'fill': False, 'filled_blocks': {'pooled': 0, 'array': 0}, 'unflagged_cells_at_weight_0': 0, 'fields_all_weight_0': [], 'rows': 0, 'groups': 0, 'blocks_with_weight': 0.0, 'wall_seconds': 'float'}
F1 short {'mode': 'residual', 'chanbin': 2, 'timebin': 'scan', 'statistic': 'classic', 'minsamp': 20, 'smooth': 0, 'fill': False, 'filled_blocks': {'pooled': 0, 'array': 0}, 'unflagged_cells_at_weight_0': 80, 'fields_all_weight_0': [0, 1], 'rows': 4, 'groups': 2, 'blocks_with_weight': 0.0, 'wall_seconds': 'float'}
F1 flagged {'mode': 'residual', 'chanbin': 2, 'timebin': 'scan', 'statistic': 'classic', 'minsamp': 2, 'smooth': 0, 'fill': False, 'filled_blocks': {'pooled': 0, 'array': 0}, 'unflagged_cells_at_weight_0': 0, 'fields_all_weight_0': [], 'rows': 4, 'groups': 2, 'blocks_with_weight': 0.0, 'wall_seconds': 'float'}
F1 zero {'mode': 'residual', 'chanbin': 2, 'timebin': 'scan', 'statistic': 'classic', 'minsamp': 2, 'smooth': 0, 'fill': False, 'filled_blocks': {'pooled': 0, 'array': 0}, 'unflagged_cells_at_weight_0': 80, 'fields_all_weight_0': [0, 1], 'rows': 4, 'groups': 2, 'blocks_with_weight': 0.0, 'wall_seconds': 'float'}
F1 cross {'mode': 'stokes_v', 'chanbin': 2, 'timebin': 'scan', 'statistic': 'classic', 'minsamp': 2, 'smooth': 0, 'fill': False, 'filled_blocks': {'pooled': 0, 'array': 0}, 'unflagged_cells_at_weight_0': 8, 'fields_all_weight_0': [], 'rows': 4, 'groups': 2, 'blocks_with_weight': 0.8333333333333334, 'wall_seconds': 'float'}
F2 cross [[0.009615384973585606, 0.009615384973585606, 0.009615384973585606, 0.009615384973585606, 0.009999999776482582], [0.009615384973585606, 0.009615384973585606, 0.009615384973585606, 0.009615384973585606, 0.009999999776482582], [0.25, 0.25, 0.25, 0.25, 0.0], [0.25, 0.25, 0.25, 0.25, 0.0]] [0.0, 0.009615384973585606, 0.25, 0.25]
F4 None None ['slice(0, 4, None)', 'slice(4, 5, None)', 'slice(0, 4, None)', 'slice(4, 5, None)']
F4 2 None ['slice(0, 2, None)', 'slice(2, 4, None)', 'slice(4, 5, None)', 'slice(0, 2, None)', 'slice(2, 4, None)', 'slice(4, 5, None)']
F4 None 1 ['slice(0, 2, None)', 'slice(2, 4, None)', 'slice(4, 5, None)', 'slice(0, 2, None)', 'slice(2, 4, None)', 'slice(4, 5, None)']
F4 4 1 ['slice(0, 4, None)', 'slice(4, 5, None)', 'slice(0, 4, None)', 'slice(4, 5, None)']
```

</details>

<details>
<summary>G · Whole-column fixture SHA-256, WEIGHT then WEIGHT_SPECTRUM</summary>

```text
G1 residual classic 120 6 e08e8b21868481eff112716960a73cb9b3e046faf828a3f660dbaf73f02e671b b58ecaaec85581d55cc33a791f546359a6797ecb4bcc26b6ce0c4af52be0c67e
G1 residual mad 120 6 48ed13ab87e202634735ec5919423fcd32311419de8f369d19e1e65a7c8143bb d536d361cf2229af4178e6b09a59de9b4aeb6d35c19873496c2d5c541eaba169
G1 residual clipped 120 6 2375f6247e8ceb76199108c1a61aa8ba336761bdb25f7da954ff7575fb690130 21ba3f56e289e96e75895a1b99919cee2ce9df977028de4cceff3fdf216e7659
G1 stokes_v classic 120 6 60025abea812ce9b74e784886282cb7cc68bb36cdaeea4065ccfc07c1b11753d e5ac2a2023885eec0caa0126361fd5d081bf4691613ef74847cf97ed894fa9e3
G1 stokes_v mad 120 6 d6275b3f555c2e670e4650f23ed0e1a3580af6d395710d1c5bc47358206895bc 8e3b845064cda5f963801383fd7a29eb8a6c0e1560a820005af28e42212e437f
G1 stokes_v clipped 120 6 d370c68774c9dd87d6caf39e266811bdfac90fb3cef49b35bc6f9930aad6d6ee 629558a2037e3c7f4475677779e312678bbf58e1fc86edb05fa0d806e9bc0fda
G1 stokes_v_diff classic 120 6 7d1a8ccb2584eb8805f8b7e09d1d3f1a2730db46c911f86c1dd0b1b4e5500a54 83cc80c527e7b68cfb487278f9414c4c96b8c8e691c0616b43d82a3fbebdd661
G1 stokes_v_diff mad 120 6 b5cf37b685cccc3c42e7635da3f94908ca746328c643e7971853a6cbdeff5af3 0688b16b8b0ec345ba94b47067eb7ea44f0094008f40a8d9006544720d77f017
G1 stokes_v_diff clipped 120 6 d3a2fc45a1402790c68e0939b37c0b02d41230804b340e43902c0fde0bd0c2c9 e33d9ae2cc5735b582a961362906611f3a5dad45191509f6d952ef71089c7ab7
```

</details>

<details>
<summary>Paired inputs · 0.7.0 only</summary>

```text
base W 000000 [[0.02547881007194519]]
base S 000000 [[0.0898035541176796, 0.0898035541176796, 0.03482045605778694, 0.03482045605778694, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
model W 000000 [[0.02998809516429901]]
model S 000000 [[0.16637781262397766, 0.16637781262397766, 0.042384106665849686, 0.042384106665849686, 0.017592083662748337, 0.017592083662748337, 0.009455333463847637, 0.009455333463847637]]
tail W 000000 [[0.014536644332110882]]
tail S 000000 [[0.055045872926712036, 0.055045872926712036, 0.055045872926712036, 0.014536644332110882, 0.014536644332110882, 0.014536644332110882, 0.009018318727612495, 0.009018318727612495]]
one W 000000 [[0.02896551787853241]]
one S 000000 [[0.1371428519487381, 0.08571428805589676, 0.05274725332856178, 0.034285712987184525, 0.023645320907235146, 0.017142856493592262, 0.012938005849719048, 0.010084033943712711]]
time W 221100 [[0.08319338411092758], [0.10572975873947144], [0.12539884448051453]]
time S 221100 [[0.21192052960395813, 0.21192052960395813, 0.11149825900793076, 0.11149825900793076, 0.05488850921392441, 0.05488850921392441, 0.03079884499311447, 0.03079884499311447], [0.40506330132484436, 0.40506330132484436, 0.14883720874786377, 0.14883720874786377, 0.0626223087310791, 0.0626223087310791, 0.033092036843299866, 0.033092036843299866], [0.8205128312110901, 0.8205128312110901, 0.18285714089870453, 0.18285714089870453, 0.06794055551290512, 0.06794055551290512, 0.03451995551586151, 0.03451995551586151]]
scan W 111000 [[0.06275521218776703], [0.07739339023828506]]
scan S 111000 [[0.1846153885126114, 0.1846153885126114, 0.08510638028383255, 0.08510638028383255, 0.04040404036641121, 0.04040404036641121, 0.022514071315526962, 0.022514071315526962], [0.35820895433425903, 0.35820895433425903, 0.10958904027938843, 0.10958904027938843, 0.0451977401971817, 0.0451977401971817, 0.023928215727210045, 0.023928215727210045]]
flags W 011111 [[0.01613716594874859], [0.026741422712802887]]
flags S 000000 [[0.11594203114509583, 0.11594203114509583, 0.037345677614212036, 0.037345677614212036, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
rowflag W 000000 [[0.024973541498184204]]
rowflag S 000000 [[0.08658009022474289, 0.08658009022474289, 0.03407154977321625, 0.03407154977321625, 0.01587553508579731, 0.01587553508579731, 0.008891260251402855, 0.008891260251402855]]
flat W 000000 [[0.01613716594874859]]
flat S 000000 [[0.0, 0.0, 0.03482045605778694, 0.03482045605778694, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
min12 W 000000 [[0.01613716594874859]]
min12 S 000000 [[0.0, 0.0, 0.03482045605778694, 0.03482045605778694, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
min13 W 000000 [[0.0]]
min13 S 000000 [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]]
min1 W 000000 [[0.02547881007194519]]
min1 S 000000 [[0.0898035541176796, 0.0898035541176796, 0.03482045605778694, 0.03482045605778694, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
in W 000000 [[0.02028311789035797]]
in S 000000 [[0.02028311789035797, 0.02028311789035797, 0.02028311789035797, 0.02028311789035797, 0.02028311789035797, 0.02028311789035797, 0.02028311789035797, 0.02028311789035797]]
out W 000000 [[0.0037445880006998777]]
out S 000000 [[0.0037445880006998777, 0.0037445880006998777, 0.0037445880006998777, 0.0037445880006998777, 0.0037445880006998777, 0.0037445880006998777, 0.0037445880006998777, 0.0037445880006998777]]
emptybin W 000000 [[0.021919388324022293]]
emptybin S 000000 [[0.0, 0.0, 0.03482045605778694, 0.03482045605778694, 0.0, 0.0, 0.009018318727612495, 0.009018318727612495]]
partial W 000000 [[0.021919388324022293]]
partial S 000000 [[0.03482045605778694, 0.03482045605778694, 0.03482045605778694, 0.03482045605778694, 0.009018318727612495, 0.009018318727612495, 0.009018318727612495, 0.009018318727612495]]
exp W 000000 [[0.02547881007194519]]
exp S 000000 [[0.0898035541176796, 0.0898035541176796, 0.03482045605778694, 0.03482045605778694, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
gaps W 223001 [[0.09424325823783875], [0.09976179897785187], [0.12539884448051453], [0.16209150850772858]]
gaps S 332110 [[0.21621622145175934, 0.21621622145175934, 0.13114753365516663, 0.13114753365516663, 0.0683760717511177, 0.0683760717511177, 0.039024390280246735, 0.039024390280246735], [0.28828829526901245, 0.28828829526901245, 0.1295546591281891, 0.1295546591281891, 0.0589318610727787, 0.0589318610727787, 0.03203203156590462, 0.03203203156590462], [0.800000011920929, 0.800000011920929, 0.23529411852359772, 0.23529411852359772, 0.08888889104127884, 0.08888889104127884, 0.04494382068514824, 0.04494382068514824], [0.8205128312110901, 0.8205128312110901, 0.18285714089870453, 0.18285714089870453, 0.06794055551290512, 0.06794055551290512, 0.03451995551586151, 0.03451995551586151]]
default W 543210 [[0.0042803636752069], [0.004884005058556795], [0.005521048791706562], [0.006144393235445023], [0.006683375220745802], [0.007054673507809639]]
default S 543210 [[0.0042803636752069, 0.0042803636752069, 0.0042803636752069, 0.0042803636752069, 0.0042803636752069, 0.0042803636752069, 0.0042803636752069, 0.0042803636752069], [0.004884005058556795, 0.004884005058556795, 0.004884005058556795, 0.004884005058556795, 0.004884005058556795, 0.004884005058556795, 0.004884005058556795, 0.004884005058556795], [0.005521048791706562, 0.005521048791706562, 0.005521048791706562, 0.005521048791706562, 0.005521048791706562, 0.005521048791706562, 0.005521048791706562, 0.005521048791706562], [0.006144393235445023, 0.006144393235445023, 0.006144393235445023, 0.006144393235445023, 0.006144393235445023, 0.006144393235445023, 0.006144393235445023, 0.006144393235445023], [0.006683375220745802, 0.006683375220745802, 0.006683375220745802, 0.006683375220745802, 0.006683375220745802, 0.006683375220745802, 0.006683375220745802, 0.006683375220745802], [0.007054673507809639, 0.007054673507809639, 0.007054673507809639, 0.007054673507809639, 0.007054673507809639, 0.007054673507809639, 0.007054673507809639, 0.007054673507809639]]
create W 000000 [[0.02547881007194519]]
create S 000000 [[0.0898035541176796, 0.0898035541176796, 0.03482045605778694, 0.03482045605778694, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
spw W 000000 [[0.004666310269385576]]
spw S 000000 [[0.004666310269385576, 0.004666310269385576, 0.004666310269385576, 0.004666310269385576, 0.004666310269385576, 0.004666310269385576, 0.004666310269385576, 0.004666310269385576]]
rfi W 000000 [[0.012577742338180542]]
rfi S 000000 [[2.0954549029283953e-07, 2.0954549029283953e-07, 0.03482045605778694, 0.03482045605778694, 0.01613716594874859, 0.01613716594874859, 0.009018318727612495, 0.009018318727612495]]
chauvenet ValueError reweight.statistic must be one of ('classic', 'mad', 'clipped')
hinges ValueError reweight.statistic must be one of ('classic', 'mad', 'clipped')
half ValueError reweight.statistic must be one of ('classic', 'mad', 'clipped')
mad W 000000 [[0.018780376762151718]]
mad S 000000 [[0.042817674577236176, 0.042817674577236176, 0.026761045679450035, 0.026761045679450035, 0.01079970970749855, 0.01079970970749855, 0.005573510192334652, 0.005573510192334652]]
clipped W 000000 [[0.025450509041547775]]
clipped S 000000 [[0.08405117690563202, 0.08405117690563202, 0.03478177636861801, 0.03478177636861801, 0.01611923985183239, 0.01611923985183239, 0.009008300490677357, 0.009008300490677357]]
```

</details>

## For the coordinator

The 113 rules comprise 25 public, 66 package probe, 12 own and 10 pending probe rows. Obtain the 27 case records from glacier, inspect exceptions and differences, add the measured CASA rules and retain the discrepancy list before freezing the full spec. Exact internal floating-point evaluation beyond the observations is unknown. No branch, commit, build, pytest, CI, pipeline job or CASA run was made in this export.

Proposed research index line for the committing session under the restricted write list.

- [M19 empirical visibility weights](mit-spec-m19.md) (2026-12-28, #288). The 0.7.0 interface and synthetic weight fixtures are recorded. CASA 6.7.6 statwt probes await glacier.
