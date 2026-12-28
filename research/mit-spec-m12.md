# M12 · Reference antennas and solve limits

2026-12-28 · Issue #275 · Clean-room specification for the MIT rewrite  
**Frozen 2026-12-28 after the CASA 6.7.6.14 comparison.** The compatibility
target is the supplied snelkat 0.7.0 Windows wheel. The 61 rules comprise
10 public, 47 probe and 4 own rules. The comparison below supplies additional
evidence for the existing rows. No implementation or gate result is implied.

The exported main still declares `cal::reference`. Its MIT extension calls two
functions there. The reason for the rewrite is the licence boundary. Changing
the science or correcting a discrepancy is outside this unit. The numbered
rows below specify observed behaviour at the relevant boundary. P means public
documentation, W a wheel experiment and O an own choice where no public or
experimental rule fixes the detail. The task parameters describe context.
Where they differ, implement the wheel result.

## Sources and reading log

These are all the URLs opened, all fetched **2026-12-28**. Keys in the tables
refer to these URLs and this fetch date. Public sentences are paraphrased,
with locators in the rendered text.

- **G** [CASAdocs, gaincal](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.calibration.gaincal.html), signature, parameter descriptions and expanded `refant` through `minsnr` (lines 423–473).
- **B** [CASAdocs, bandpass](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.calibration.bandpass.html), signature and expanded `refant` through `minsnr` (471–514).
- **S** [CASAdocs, Synthesis Calibration](https://casadocs.readthedocs.io/en/stable/notebooks/synthesis_calibration.html), Solving for Calibration, reference choice and solution constraints (451–458), frequency labels (473–474).

Local reading in the supplied main export, in addition to the assignment and
the probes here, comprised the following files or excerpts.

- `AGENTS.md`, `research/README.md` (opening index) and `research/STATE.md` (current block and latest entry).
- Rust call-site search in `core/src`, `core/py` and `src`. Matches read in `core/src/cal/mod.rs`, `core/py/src/{cal_gain,cal_pol,lib}.rs`. Type definitions in `core/src/{solve,fused,jones}.rs`.
- Python binding-name search in `python/snel` and `tests`. Public test calls, fixtures or test names in `tests/{test_cal_gain,test_cal_bandpass,test_c2e_calibrate,test_w2_commands}.py`.
- Round 2 used the existing `research/mit-spec-m12.md`, the four probe scripts below and Glacier's stdout and stderr linked under C. The same three public pages were checked again on 2026-12-28.

The assignment supplied the issue scope and acceptance gates. The export has
no Git metadata. No removed caller's internal contract is assumed.

## Interface to retain

The evidence for this section is the MIT call site `core/py/src/cal_gain.rs`,
especially lines 49–117 and 275–366. The following are type requirements,
with inferred compatible return shapes identified separately. No new Python
entry point is needed.

| Consumer | Required interface |
| --- | --- |
| `cal_gain_minblperant` | `snelkat_core::cal::reference::minblperant_ok(&crate::solve::Problem<'_>, usize)`. An iterable of truth values in time-bin, frequency-bin, antenna order, antenna fastest. The binding writes each through `u8::from`. |
| `cal_gain_apply_refant` | `snelkat_core::cal::reference::Mode` with `Flex` and `Strict`. `apply_refant(&mut [crate::jones::C64], &mut [bool], usize, usize, usize, usize, &[f64], &[usize], Mode)` in the order gains, flags, time count T, antenna count A, hand count H, channel count C, positions, reference IDs, mode. |
| Result of `apply_refant` | A `Result`. Success has public `refant` readable as `&[i32]` of length T and `used_alternate: bool`. Failure has public tuple field `.0` usable as a Python `ValueError` message. Neither return type name is used by this caller. |
| Python bridge | Same four size arguments, complex128 storage viewed as contiguous f64 pairs, byte flags, flat f64 positions, ID list, Boolean strict selector, mutable int32 used array. Return the alternate Boolean. The bridge checks exact buffer lengths, translates nonzero flags to true and copies gains, flags and IDs out on success. |

`Problem` supplies `nrow, nchan, ntime_bins, nfreq_bins, nant`. For row r and
channel c the cell index is `r*nchan+c`. The four correlations are XX, XY, YX,
YY. DATA and stored MODEL have four complex values per cell as eight f32s
(real first). WEIGHTS and FLAG have four f32s and four u8s respectively.
FLAG_ROW is a u8 per row. The two antenna IDs and time bin are u32 per row,
frequency bin u32 per channel. Rows are grouped by time bin. The binding
constructs `Model::Stored`, checks lengths and checks IDs and bins against
their dimensions. The gain solver in this binding returns SNR and error as
two f32 values per gain. No `minsnr` argument is passed to either M12 function.

For referencing, one call covers one window. Offset
`(((t*A+a)*H+h)*C+c)` addresses one gain and its flag. `C64` has f64 real
and imaginary parts. Positions are A consecutive xyz triples. At the higher
`cal_gain.solve` and `cal_bandpass.solve` boundaries the visible order is
time, solution frequency, antenna, hand. Their flags mean bad, the opposite
polarity from the baseline acceptance mask.

| ID | Own compatibility choice | Basis |
| --- | --- | --- |
| O1 | Return `Vec<bool>` for the baseline mask. | own, fits the observed iterator use. |
| O2 | Use an owned result containing `Vec<i32>` for IDs and an owned tuple error containing `String`. Choose type names locally if no further caller constrains them. | own, fits the two field accesses and error conversion. |
| O3 | Give `Model::Scalar` and `Model::StokesI` the same baseline test as stored models. | own, these encodings exist on `Problem` but are inaccessible in this binding. |
| O4 | For safe Rust callers check gain, flag and xyz slice lengths against the stated shapes before writing. Return an error for mismatches. | own, malformed lengths cannot get past the Python bridge. |

## Public task contract

| ID | Rule | Public sentence and locator |
| --- | --- | --- |
| P1 | Resolve a task reference as an ordered preference list. | G 423–440 and B 471–489 allow names, numeric IDs and ordered alternatives. |
| P2 | At the CASA task boundary an omitted reference requests no phase anchor. | G 427 and B 475 give that meaning to the empty string. See W13 for the array boundary. |
| P3 | Gaincal defaults to flexible selection. | G signature and 442–445 allow switching when the chosen antenna disappears. |
| P4 | Strict selection only considers the first ID. | G 446 restricts strict selection even when more IDs are supplied. |
| P5 | An absent strict reference invalidates that interval for every antenna. | G 446 specifies collective flagging to preserve the cross-hand phase relation. |
| P6 | Reference the phases after solving. | S 451 describes rotating the solved antenna phases together. |
| P7 | Carry the replacement's phase across a switch. | S 453 describes maintaining continuity and a possibly nonzero phase on return. |
| P8 | The minimum baseline count is per antenna, default 4, with equality sufficient. | G 448–465 and B 491–508 include the antenna at the stated count. S 458 counts links to other antennas. |
| P9 | The default minimum SNR is 3. | G 473, B 510–514 and S 456 give the threshold. B limits its use to bandtype B. |
| P10 | Distinguish G's per-window solutions from B's solution channels. | S 473–474 describes their different frequency granularity. B's signature has no `refantmode` argument. |

## Black-box evidence

Run from the export root. Commands use isolated interpreters. Set
`CARGO_BUILD_JOBS=4` and `RAYON_NUM_THREADS=4` for the Windows probes,
`OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`. All scripts print observations.
The evidence columns below transcribe outputs or specify the exact slices
used. All measurements here are synthetic.

| Key | Script | Invocation |
| --- | --- | --- |
| L | [limits.py](results/mit-spec-m12/limits.py) | `D:\rang\tmp\m4-design\bbox\Scripts\python.exe -I -B research/results/mit-spec-m12/limits.py` |
| R | [reference.py](results/mit-spec-m12/reference.py) | Same interpreter and switches, `research/results/mit-spec-m12/reference.py` |
| Q | [solve.py](results/mit-spec-m12/solve.py) | Same interpreter and switches, `research/results/mit-spec-m12/solve.py` |
| C | [casa.py](results/mit-spec-m12/casa.py) | Glacier ran this in `rang-o-casa:6.7.6.14` with networking off. [stdout](results/mit-spec-m12/casa-output-glacier-1.txt) and [stderr](results/mit-spec-m12/casa-stderr-glacier-1.txt) |

### Baseline eligibility

L calls `snel._core.cal_gain_minblperant`. One digit per antenna, `1`
accepted. Slashes separate bins in flattening order. The graph cases print
cuts 0, 1, 2, 3, 5 and 6 in that order. Single-cell perturbations change
edge 0–1 of triangle 0,1,2 at cut 2. The five masks respectively perturb
XX alone, YY alone, both cross hands, both parallel hands and all four.

| ID | Rule | Probe and output |
| --- | --- | --- |
| W1 | A zero cut admits even absent antennas and empty bins. | L `missing 0` gives four `111111` masks. |
| W2 | Use independent graphs per time and frequency bin. | L `times` gives `111000/000000/000000`. `split-time` gives `000000/000000`. |
| W3 | Only cross-correlations between distinct antennas add edges. | L `auto` at 1 and `self` at 2 both give `000000`. |
| W4 | Count each unordered pair once, regardless of repeats, direction or channel multiplicity. | L `repeat` at 1,2 gives `110000`, `000000`. `rev 2` gives `111000`. Three pooled channels fail at 3. |
| W5 | Skip a row with nonzero row flag. | L `row` gives `000000 000000` for row flag 2. |
| W6 | A nonzero flag on any correlation rejects that cell. | L `single-flag` 0 through 3 and `odd` each give `000000`. |
| W7 | Require strictly positive weights on both parallel hands. | L `weight` 0, −1 and NaN each give `000000 000000 111000 000000 000000`. Positive infinity passes all five. |
| W8 | Each parallel DATA value must differ from complex zero. | L `data 0` has the same five masks as weight 0. `imag` at 1j, 1e−22j and 1e−40j all give `111000`. DATA NaN and infinity pass all five perturbations. |
| W9 | Ignore cross-hand DATA and weights for eligibility. | L `data 0` and `weight 0`, third mask `111000`. |
| W10 | Stored MODEL values do not determine eligibility. | L `model` 0, i, NaN and infinity each give five `111000` masks. |
| W11 | One qualifying cell in the bin is sufficient for an edge. Both hands must qualify in that same cell. | L `split` 0,2,3 each give `000000 111000` before and after a clean reverse row. `cancel` gives `111000`. Grouping channels as (1,1,0) at 2 gives `000000/111000`. |
| W12 | Retain the maximal subgraph of minimum degree at least the cut, including disconnected components. Re-evaluate degrees after losses until stable. | L at 2 gives `star` and `path` all zero, `tail` only `111000` and `two` all ones. `complete` at 5,6 gives all ones then all zero. `wide` retains 0,64,65. |

### Reference selection and phase transfer

R calls `snel._core.cal_gain_apply_refant`. Traces give the returned IDs in
time order. A trailing `+` means the alternate Boolean is true and `.` means
false. Flag strings use `1` for bad. The small examples have input amplitude
`a+2` and phase in degrees
`10+7a+11t+3ta+13h+5c+t(h+2c)` with indices starting at zero.
Reported example phases are rounded to whole degrees. A successful time
means one with a nonnegative output ID. Let s be the most recent such time
before t in this call.

| ID | Rule | Probe and output |
| --- | --- | --- |
| W13 | Require a nonempty list of in-range zero-based IDs, including the unused tail in strict mode. | R `default0/1`, `invalid0/1` and `bad20/21` give `ValueError` with `refant list empty or out of range`. |
| W14 | Repeated valid IDs are allowed. | R `duplicate0`, list [2,2,3], gives `2,3,3,2+`. |
| W15 | H is 1 or 2 and C is positive. | R `hand3`, `zero_hand` and `zero_chan` give `npar must be 1 or 2 and nchan positive`. |
| W16 | A window of zero times can succeed with empty IDs and no alternate. | R `zero_time` gives just `.`. |
| W17 | An antenna is usable at a time if each hand has at least one unflagged channel. The channels need not coincide. | R `diag0` gives `0,0,0,0.` with mask `1001` at antenna 0. `hand0` gives `0,1,1,0+`, `hand1` gives `0,-1,0,0.`. `otherhand` starts at −1. |
| W18 | Choose a single antenna for the whole time, independent of gain amplitude or phase. | R `channel0` keeps 0 with a whole missing channel. `0`, `1e-40j`, NaN and infinity cases keep `0,0,0.`. |
| W19 | Strict requires only the preferred ID to be usable now. It can resume immediately after a gap. | R `strictgap` gives `0,-1,-1,0,0.` and `strictsecondary` gives `0,-1,0,0.`. |
| W20 | Flex before any success requires usability now only. | R `initial` gives `1,1,0,0+`. `startgap` gives `-1,1,1,0+`. `single` gives `4,4,4+`. |
| W21 | Subsequently flex requires usability both now and at s. The two tests are independent across channels. | R `before` gives `0,2,2,2+` when 1 was absent at time 0. `no_overlap` gives `0,0,0,0.`. `two_now` gives `0,-1,-1,0,0.`. |
| W22 | In flex try the first ID before any other eligible choice, including the previous winner. | R `bridge` gives `0,1,1,0,1,2,2,0+`. The first returning sample lacks a usable predecessor for 0. |
| W23 | Next prefer the previous successful choice, even over a recovered secondary preference. | R `rank` gives `4,4,4,4,4+` on [0,1,4]. `retain` gives `2,2,2,4+` on [0,4,1]. |
| W24 | Next take the earliest eligible remaining listed antenna. | R `first_order` on [0,4,1] gives `4,1+`. `secondary` ends in 4 on [0,4,3]. |
| W25 | Exhausting the list still allows unlisted antennas. Rank them by increasing 3D Euclidean distance from the **last listed** ID, fixed for the call. | R `origin[0, 4, 1]` gives `2,2+`, `origin[0, 1, 4]` gives `3,3+`. `nomove` gives `1,2,3+` for x = [0,2,−3,4,−5]. `xyz` chooses 4 and `geometry` chooses 3. |
| W26 | Break equal-distance ties by lower antenna ID. | R `tie` gives `1,2+`, `tie2` gives `1+` and `flat` gives `0,1,3+`. |
| W27 | On failure output −1, flag every cell at t and leave its gains alone. | R `strict` at t=1 gives `11111` and phases 21,31,41,51,61. `disjoint` gives `0,-1,-1,0,0.`. |
| W28 | Failure does not replace s or its reference choice. | R `altgap` gives `0,1,-1,1,0+`. `gap` gives `0,1,-1,2,2,0+` with phase 17° at antenna 2 both before and after the gap. |
| W29 | Set the aggregate alternate indicator iff a successful ID ever differs from the first ID. | R `list0` gives `0,4,4,0+`. `none` gives `-1,-1.`. `strict` gives `0,-1,0,0.`. |
| W30 | On success preserve all cell flags. Apply the phase change to every antenna, including flagged recipients. | R `bridge` at t=1 keeps `10000` and changes antenna 0 from 21° to −3°. |
| W31 | Derive a separate phase factor for every hand and channel of the chosen antenna. | R `one0` at t=1 gives antenna 0 phases 21,0,0,0 and antenna 1 phases 31,10,10,10. |
| W32 | The current reference phasor p is its input gain divided componentwise by its magnitude. Substitute 1 for a flagged reference cell. | R `channel0` at t=1 yields 0,28,0,42 at antenna 0. `partial` yields 28,−3 at that antenna when the alternate has a missing channel. See also R `precision`. |
| W33 | Substitute 1 also for magnitude strictly less than 2⁻²³. Equality uses the measured phase. | R `small` with positive imaginary input gives unit witness 1 at 1.1920928955078124e−7, −i at 1.1920928955078125e−7 and its next larger f64. `blank` gives 28,0,48 at t=1. |
| W34 | For q use the same antenna's already rotated gain at s, normalized by the same rule, even when that antenna was not the reference at s. Use 1 if there is no s or that cell was flagged. | R `list0` keeps antenna 4 at 28° for t=0,1,2, then holds antenna 0 at −24°. `prevbad` gives 0,7 for antenna 1 at t=1. `back` gives 0,−6 for antenna 0 at t=4. |
| W35 | For an input gain g the output is g divided by (p divided by q). Use the two complex divisions in that order, including in uninterrupted strict mode. | R `precision` and `continuity`, exact component counts below. |
| W36 | Do not turn nonfinite phasors into selection failures. | R `(nan+1j)` and `(inf+1j)` keep flags `000/000/000` and give NaN phases at every antenna for the last two times. |

**Numerical witness for W32–35.** For finite ordinary values use f64.
For `(a+ib)/(c+id)` compare real `(ac+bd)/(cc+dd)` and imaginary
`(bc−ad)/(cc+dd)`, with each numerator divided directly. The length
`sqrt(re*re+im*im)` in the tested range and Windows Python complex `abs`
gave the same counts. Use a magnitude that also handles large finite
values. R `small 1e+180` gives −i. The general rounding of a robust
magnitude for extremes remains undetermined.

R `precision` uses seed 120275, shape (12,4,2,257), antenna 2 as witness
and the measured previous output as input to each comparison. The reference
sequence is 0 four times, 1 four times, 0 four times. Comparing both f64
component bit patterns via uint64, the two divisions matched **6168/6168**
samples. Dividing by `p·conj(q)` matched 4256, multiplying by
`conj(p)·q` matched 2077. Python `math.hypot` in the two-division test
matched 4739. With no missing antenna, `continuity` gives 6168 matches for
both strict and flex, versus 3974 for division by p alone in each mode.
These are observations on selected outputs, not a gain-hash gate result.

### Integration with solving

Q calls `snel.cal_gain.solve` (G) and `snel.cal_bandpass.solve` (B).
Seed 120275, normally six antennas and four channels, all cross pairs,
unit parallel model and weights, independent complex noise. Q prints
flags in solution order, then G's `blperant_ok`, then the selected IDs
and alternate Boolean. Each row below concerns the caller-visible contract.
The SNR estimator itself is outside the two M12 interfaces.

| ID | Rule | Probe and output |
| --- | --- | --- |
| W37 | The default with positions is flexible selection starting at ID 0. A list can override fallback order. | Q `{}` with 0 missing at time 1 gives [0,1,1,0] true for G and B. [0,4] gives [0,4,4,0] true. |
| W38 | Flex needs positions. Strict works without them. | Q `positions=None` gives `refantmode='flex' needs the antenna positions`. `no positions` gives [0] false in strict. |
| W39 | Validate the caller's mode and IDs. | Q `other` gives `refantmode must be 'flex' or 'strict'`. Empty, −1, 7 and strict [0,8] give `refant out of range`. [2,2] gives [2] false. |
| W40 | Apply the baseline test before estimating gains. Exclude data incident on a failed antenna for that bin. | Q `weak` at one channel leaves only antenna 5 flagged, mask `000000000011`, its SNR [0,0]. Maximum absolute gain difference from explicitly removing the contaminated edge is 0 in both solves. |
| W41 | Default degree cut is 4 for both solves. | Q `default4` flags all, `default5` none. `pair1` admits both at cut 1, `pair2` rejects both. |
| W42 | Pool channels for ordinary G. Apply the degree cut independently by solution channel for B. | Q `channel` leaves G clear and flags only B antenna 5 in channel 0. |
| W43 | Apply the SNR condition to each solution hand independently after estimating SNR and before selecting the reference. | Q G at 20.972402572631836 flags `111111100000` and selects 4. B at 9.19764232635498 begins `110111100000` and still selects 0. All reported `snr changes` are zero. |
| W44 | Acceptance requires `snr > f32(minsnr)`. Equality fails. | Q at each W43 value and one f64 step either side rejects antenna 3 hand 0. One f32 step down accepts it. `gt mismatch` is zero for all tested cuts including NaN and +infinity. |
| W45 | Preserve pre-existing failures regardless of low or disabled thresholds. | Q `lost` at baseline cut 0 and SNR −1 leaves antenna 0 flagged in the dropout, although G's degree mask is all ones. `negative` at degree cut 7 still rejects all. |
| W46 | The default SNR cut behaves as 3. | Q `noisy` default and 3 give G `101010000100` and B `110111100100001000000100101100100000001100001011`. Cut 0 clears both. |
| W47 | With `casa_rules=False` bypass these cuts and flexible replacement. | Q cut 7 and SNR 10⁶ with dropout gives [0,0,0,0] false, G baseline mask all ones and only the missing antenna flagged in both solves. |

## CASA comparison · 2026-12-28

C completed with 128 `M12` records, from the version and fixture through
`done`, including 117 slot records and eight noise records. No task printed
`ERROR`, `absent` or `empty`. Stderr warns about measures data and stale leap
seconds. Comparisons use relative slots. Line numbers below count **all**
stdout lines, including solver diagnostics. In evidence tables G and B
denote gaincal and bandpass in C. References to public text retain the
source keys and locators above.

C used six antennas, six 10 s slots, 15 pairs per slot, four channels and
four correlations (lines 1–2). Each mask lists two flags per antenna in ID
order, `1` for bad, with slashes between channels. A missing slot has no
table rows. The wheel returns dense arrays, so compare a missing slot with
its flags separately. **Replay** below uses C's synthetic inputs at Q's
wheel interfaces. The W rows remain the requirements throughout.

### Which reference held phase

The `012345` column is the list of table row antennas. C printed no selected
reference IDs. Infer a switch from hand 0, channel 0 when the anchor is
unflagged in both slots. In this scan the phase step between adjacent IDs
is `7+3t` degrees. If antenna r carries its phase from slot s, antenna a at t has phase
`phase(s,r)+(a−r)·(7+3t)`. Replay returned the ID sequences below directly.
Use only unflagged cells for this comparison.

| Case and rules | Replay IDs by slot | Evidence from C |
| --- | --- | --- |
| `drop` [0], W21–23, W34 | 0,1,2,2,2,0 | G 3–8, B 90–95. ID 1 holds 7° at slots 0–1, then 2 holds 17° at 1–4. ID 0 reappears at 4 and holds −21° at 4–5. The switch back occurs at 5, once 0 is usable at both slots. |
| `drop` [0,5,1], W22–24 | 0,5,5,5,5,0 | G 9–14, B 96–101. ID 5 holds 35° through slot 4, then 0 holds −60°. |
| `exhaust` [0,5], W23, W25 | 0,5,3,3,3,0 | G 21–26, B 108–113. Both listed IDs are missing at 2. ID 3 holds 15° at 1–4, even as 5 recovers. ID 0 holds −42° at 4–5. |
| Strict `drop` [0,5], W19, W27 | 0,−1,−1,−1,0,0 | G 290–295. All 12 flags set at slots 1–3 despite 5 being available. All clear immediately at 4. |
| `start`, W20–22 | 1,1,0,0,0,0 | G 296–301. ID 1 stays at 0° through slot 1. ID 0 holds −10° from 1 onwards. |
| `gap`, W28 | 0,1,−1,1,0,0 | G 302–307. No slot 2. ID 1 holds 7° across slots 1 and 3, then 0 holds −9°. |
| `disjoint`, W21, W27 | 0,−1,0,0,0,0 | G 308–314. Slot 1 is missing with a zero chi-square diagnostic. C alone cannot identify the cause. Replay accepts `111000` then `000111` by degree. R `disjoint` isolates the lack of a shared reference. |
| `partial`, W17, W32 | 0,0,0,0,0,0 | B 315–320. At slot 1 only channel 0 has mask `110000000000`. The other channels keep 0 usable in the wheel. See the phase difference below. |

**Distance origin (W25).** Positions are collinear at offsets
`[0,2,−3,4,−5,6]` times a common vector. In `drop` [0] at slot 2 the nearest
survivor to 0 is 2, whereas the nearest to previous winner 1 is 3. The
held phase selects 2. In `exhaust` [0,5] the nearest to 5 is 3 and the
nearest to 0 is 1. The held phase selects 3. Together these distinguish
the fixed **last listed ID** from both a moving origin and an always-first
origin. R supplies the 3D and tie tests. CASAdocs G 445 describes distance
from the last **used** antenna. G 445 and S 452–453 describe a switch back
on return without spelling out the two-slot condition. Keep W21–25.

With an empty task string (G 15–20, B 102–107), the first available antenna
has phase 0° in each slot, consistent with P2 and S 453. This case has no
empty-list analogue in the wheel binding (W13, W37).

### Baseline exclusions

| Case and rules | C and replay |
| --- | --- |
| `graph`, W12 | G 51–67, B 167–213. At cut 2 the single edge and path yield no rows. The triangle and four-clique with tails give `000000111111` and `000000001111`. At cut 3 only the four-clique survives among these four slots. Replay flags all cells in the omitted slots and gives the same surviving masks. |
| `chan`, W42 | G 27–32, B 114–119. At cut 4 G stays clear. Only B channel 0 flags antenna 5, mask `000000000011`, in every slot in both boxes. |
| `cells` slots 1–2, W6 | G 33–40, B 120–145. At cut 5, flagging only XY or only YY on pair 0–1 in every channel removes the whole slot in CASA. Replay flags all cells. |
| `cells` slot 3, W8 | G 38, B 143. Zero XX DATA on that pair leaves all CASA flags clear. Replay flags all cells. Keep the wheel's nonzero test. |
| `cells` slot 4, W7 | G 39, B 144. Zero YY weight on that pair leaves all CASA flags clear. Replay flags all cells. Keep the wheel's positive-weight test. |
| `cells` slot 5, W11, W42 | G 40, B 145. Only channel 0 retains the pair. G stays clear. B keeps channel 0 and flags every cell in channels 1–3 in both boxes. |

In replay the G degree masks for `cells` are `111111`, four times `000000`,
then `111111`. Losing one edge at cut 5 leaves both endpoints with four
neighbours. Removing them takes every remaining degree below five. L tests
the two cell predicates independently. C exposes final solutions only.

### SNR equality (W43–44)

C `noise` uses seed 120275. Take antenna 3, hand 0, channel 0, slot 0 at
cut zero. Repeat at its lower f32 neighbour, its measured SNR and its upper
f32 neighbour, in that order.

| Task | SNR at cut zero | SNR rejections out of 12 | Final target flags | C stdout |
| --- | --- | --- | --- | --- |
| G | 27.141807556152344 | 9, 10, 10 | 1, 1, 1 | 68–89, especially 69, 76, 83 |
| B | 16.150545120239258 | 5, 6, 6 | 0, 1, 1 | 214–289, especially 218, 239, 243, 264, 268, 289 |

B channel 0 changes from `010001010110` to `010001110110` exactly at
equality and stays there. G has twelve final flags at all three cuts.
Its **SNR counts** show the extra rejection at equality. Its final mask
cannot isolate that comparison. Replay returns −1 for G at all three cuts,
with no antenna passing both hands, and ID 1 for B with the same channel 0
mask transition. Replay uses its own SNRs, 29.01546287536621 and
16.14990234375 respectively. CASAdocs G 473 and B 510 speak of rejection
below the cut and C prints `<`. The observed boundary rejects equality. Keep
`snr > f32(minsnr)`. Q tests rounding of the cut separately.

### Wheel replay recipe

Use L's interpreter and switches from the export root. The following probe
uses C's own synthetic column writer in memory. Pass the cases, cuts and
lists from C to `replay` with Q's `cal_gain` or `cal_bandpass`. Read
`refant_used`, `flags`, `gains`, `snr` and G's `blperant_ok` as in Q.
The noise test uses each solve's own uncut SNR as in C.

```python
import sys
from pathlib import Path
from unittest.mock import Mock
import numpy as np
from snel import cal_gain, cal_bandpass

sys.path.insert(0, str(Path('research/results/mit-spec-m12').resolve()))
import casa as C

a, b = np.tile(np.triu_indices(6, 1), (1, 6))
t = np.repeat(np.arange(6), 15)
C.rows = a, b, t
C.ct = Mock()
tb = C.ct.table()
tb.colnames.return_value = []
columns = {}
tb.putcol.side_effect = columns.__setitem__
offsets = np.array([0., 2., -3., 4., -5., 6.])
pos = [5109224., 2006790., -3239100.] + 150 * offsets[:, None] * [1., .5, .2]


def replay(case, kind, k=3, refs=(0,), mode='flex', cut=0):
    C.populate(case)
    d, f = [columns[key].T.copy() for key in ['DATA', 'FLAG']]
    w = np.repeat(columns['WEIGHT'].T[:, None], 4, axis=1)
    m = np.zeros_like(d)
    m[..., [0, 3]] = 1
    return kind.solve(d, m, w, f, columns['FLAG_ROW'], a, b, t, nant=6,
                      positions=pos, refant=list(refs), refantmode=mode,
                      minblperant=k, minsnr=cut)


print(replay('exhaust', cal_bandpass, refs=[0, 5]).refant_used)
print(replay('cells', cal_gain, k=5).blperant_ok)
```

## For a later fix

- In user guidance, clarify the distance origin, the first eligible return
  slot and SNR equality where a literal reading of G 445, G 473 or B 510
  would predict a different result. The probes agree on these boundaries.
- Investigate the two `cells` differences at cut 5 before considering any
  change to W7–8. The wheel's degree exclusions explain its result. The
  reason CASA keeps these solutions is unknown.
- Keep solver outcomes separate from the degree test at cut 1. CASAdocs G 463–465
  describes a single pair as sufficient. C `graph` G 41–50 returns only
  slots 0 and 5. B 146–166 omits slot 1. The log includes zero chi-square
  and iteration-limit diagnostics. Replay admits the pair at slot 1
  (flags `000011111111`) and the whole path by degree at 2, where its
  final mask is `000011110000` versus B's all-clear mask. At 3 the last
  antenna's hand 0, channel 0 phase is 79.979° in replay and 80° in B.
  These outputs do not establish a different baseline-count rule.
- In `partial` at slot 1, B reports 10°, 20°, 30°, 40°, 50° on IDs 1–5 in
  channel 0, hand 0. Replay gives −20°, −10°, 0°, 10°, 20°. The common
  offset cancels in phase differences at the printed precision. C does
  not expose the phases before referencing. Its cause is unknown. Keep
  W32 as isolated by R.

No M12 rule awaits a decision. The comparisons above concern these probes
only. They do not settle general rounding for extreme magnitudes or
establish the cause of solver differences.

## Gate and coordinator handoff

A replacement must pass `tests/test_cal_gain.py` and
`tests/test_c2e_calibrate.py` against the rebuilt extension. Retain agreement
of the currently covered valid baseline products `g_p · conj(g_q)` with
CASA within **4e−6**. Compare masks and reference IDs separately. Require
**byte-identical** results from `tools/gain_hash_gate.py` on its fixtures.
Recheck the B path with `tests/test_cal_bandpass.py` and replay L, R and Q,
including the numerical witnesses, on the candidate. No approval to move
a threshold or regenerate expected products follows from a discrepancy.

These are future gates. No build, replacement test, archived comparison,
hash run or implementation review was performed in the spec export.

## Amendments from review 3 (2026-12-28), binding

Review 3 (Claude, clean room) gave the verdict "fix first (small)" and wrote the fixes below. They are copied here from
the review without any change of content, by the glacier session, which writes no spec text of its own. Where they
differ from a rule above, they win. The code starts from the spec with these amendments; no further spec review.

**Fix before code**

1. **The length must be `hypot` (W32, W33 and the numerical witness).** The spec says that `sqrt(re*re+im*im)` gives the same result as the wheel. On Linux it doesn't: the spec's own test matches 4,708 of 6,168 values with the square root and 6,168 of 6,168 with C `hypot` (NumPy `hypot` or Python `abs` of a complex number). A writer who follows the text gets other bits on Linux and fails the hash gate. Write: "use f64 `hypot(re, im)`", and drop the sentence about the square root. On Windows, check this once with NumPy `hypot`.
2. **The first success is a direct division (W34, W35).** With no earlier success the wheel returns g divided by p. The spec has g divided by (p divided by 1), which gives other signs of zero. On 370 values with zeros and axis cases, the direct form matches 370 and the spec's form 348. After that first success the spec's form is right (370 of 370, direct division 348). On ordinary random values the two agree.
3. **Compare squared distances (W25, W26).** With antennas at squared distances 1 and 1 + 2^-52, the wheel picks the nearer one. After a square root they tie, and the lower ID would win. Write: compare `(dx*dx + dy*dy) + dz*dz` in f64, without a root.

**Smaller**

- State that an invalid list is reported before an invalid number of hands or channels, and that no output is written on an error.
- Positions that are NaN or infinite are not described. Say they are outside the contract, or probe them.
- The outputs of the three wheel scripts are quoted but not saved on the branch. Save them, for Windows and Linux.

**Gate (review 3).** It replays all probes, runs the tests and the byte-identical hash gate, which covers the rules. Add three things: equality with 0.7.0 on random input on the same platform, the cases of points 1 to 3, and "no slower than 0.7.0 on nash". The standing rule that #104 comes first isn't mentioned.


The glacier outputs of the three wheel scripts on Windows are saved beside them as `*-output-glacier-windows.txt`; Linux outputs come with the code run.

**Gate, added by the coordinator (2026-12-28):** #104's calibration-table hashes (`tools/gain_hash_gate.py`, rounds 1 to 3) pass unchanged, and the code is no slower than 0.7.0 on nash beyond the spread of the repeats.


## Amendments from code review 1 (2026-12-28), binding

Written by the coordinator from code review 1 (Claude, clean room; `research/results/mit-code-review-m12.md`) and copied here word for word by the glacier session, which writes no spec text of its own. Where it differs from a rule above, it wins.

- W7: *both parallel weights are nonzero and their sum is greater than zero.* Tests for (-1, 5), (5, -1), (-1, 1), (0, 5) and (NaN, 1).
- W17: *the first hand must always have an unflagged channel. The second hand must have one only if any antenna and channel in the window has an unflagged second hand.* The code already does this.
- P2: when a time bin comes back after another bin, the new code keeps only the last group and 0.7.0 adds them up. The solves never do that. Write the precondition down and check it in debug builds, or handle it.
- probe.rs is for tests only and stays out of the core.
