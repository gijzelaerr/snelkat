# M13 · Bandpass solution gaps (#277)

2026-12-28 · Clean-room specification from the supplied export of main.
**Round 4, 2026-12-29.** O08 and its acceptance test supersede the
round 3 wording. All seven CASA comparisons remain settled.
The 0.7.0 behaviour remains the compatibility target. The 82 rules comprise
7 public, 66 probe (59 wheel and 7 CASA) and 9 own rules.
This specifies the B term. No rewrite, review or release verification is claimed.

The export still registers the native function and calls the B module. The
licence boundary is the reason for replacement. There is no request to
change the science. Preserve the behaviour of the 0.7.0 wheel even where
an alternative seems preferable. The numbered rows are the rules. Examples,
measurements and the release gate below explain how to check them.

## Evidence and public scope

These are all the URLs opened, fetched **2026-12-28**. Each document
letter in the rows refers to the URL here and that date. The quoted
phrases are from D. Other public sentences below are paraphrases.

* **D** [CASAdocs, bandpass](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.calibration.bandpass.html),
  Description, Parameters, Bandpass normalization and Details.
* **S** [CASAdocs, Synthesis Calibration](https://casadocs.readthedocs.io/en/stable/notebooks/synthesis_calibration.html),
  solve parameters and frequency and time labels. No occurrence of `fillgaps`
  in the fetched chapter.
* **J** [CASAdocs, measures](https://casadocs.readthedocs.io/en/stable/api/tt/casatools.measures.html),
  `direction` parameters and degree example. Fixture setup only.
* **V** [CASAdocs, simulator](https://casadocs.readthedocs.io/en/stable/api/tt/casatools.simulator.html),
  `setfield`, `settimes` and `observe`. Fixture setup only.

| ID | Public rule | Sentence and locator |
|---|---|---|
| D01 | Apply this operation to individual channel solutions for each antenna in B. | D Description distinguishes channel solutions in B from a polynomial fit in BPOLY. D Details calls `fillgaps` a B subparameter. |
| D02 | The target is a flagged solution channel. | D Parameters, `fillgaps` means “Fill flagged solution channels by interpolation”. |
| D03 | Zero is the default and disables interpolation. | D Details, `fillgaps`, “default: 0 (don’t interpolate)”. |
| D04 | The width limit is inclusive, in solution channels. | D Details gives “interpolate gaps 3 channels wide and narrower” for 3. S Frequency and time labels distinguishes solution channels from input channels when aggregated. |
| D05 | CASA normalization defaults off. Its amplitude target when enabled is unity. | D Parameters, `solnorm=False`, “Normalize average solution amplitudes to 1.0”. |
| D06 | Treat normalization as a separate post-solve operation. | S Solve parameters says normalization occurs after obtaining solutions. D Bandpass normalization discusses a zero reference phase, and says earlier input tables are left alone. Neither passage orders normalization relative to gap filling. |
| D07 | Distinguish correlation selection during the solve from repair of a single solution hand. | S Solve parameters and D Details on `corrdepflags` say CASA normally rejects a visibility vector if any correlation is flagged. Enabling the option permits use of the others. |

**Probe key.** All probe paths are relative to
[results/mit-spec-m13/](results/mit-spec-m13/). The output excerpts and
counts in this note are the receipts. No installed source was used.

* **I, U, E, Sx, N, R** are `api`, `buffers`, `edge`, `special`,
  `exceptional_words`, `random` in
  [gaps.py](results/mit-spec-m13/gaps.py) (stdout I, U, E, S, N, R).
* **A, H, P, D32** are `order` (A and H), `angles`, `asymmetric` in
  [precision.py](results/mit-spec-m13/precision.py). These are tests of
  competing arithmetic expressions at selected points, not an implementation.
* **B, T, M, W** are `arrays`, `tables` and `paired_inputs` in
  [solve.py](results/mit-spec-m13/solve.py). The W1 fixture builder runs
  in a temporary directory alongside the probe. W uses only the NumPy
  fixture of C and the wheel.
* **V4** is [division.py](results/mit-spec-m13/division.py). Its
  `EXPECTED` block records the 0.7.0 stdout. Letters within that block
  are local to V4. See [O08 measurements](#o08-measurements).
* **C** is [casa_probe.py](results/mit-spec-m13/casa_probe.py), with
  [replay.py](results/mit-spec-m13/replay.py) for all antennas and hands.
  See the [CASA measurements](#casa-676-comparison) and
  [reproduction commands](#glacier-rerun) for this pair.

Run in the export root on glacier, Windows. The wheel reported snelkat
0.7.0 and NumPy 2.5.5. The two thread limits below applied throughout.
`-I` isolates the installed package from the export.

```powershell
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:PYTHONWARNINGS = 'ignore'
$py = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
$p = 'research/results/mit-spec-m13'
& $py -I -B -W ignore "$p/gaps.py"
& $py -I -B -W ignore "$p/precision.py"
& $py -I -B -W ignore "$p/solve.py"
$env:OPENBLAS_NUM_THREADS = '1'
& $py -I -B -W ignore "$p/division.py"
```

## Interfaces kept by the rewrite

Rows marked **own** specify the integration choices required by the
surviving MIT callers. They are not assertions about any missing source.
`T,C,A,H` denote time intervals, channels, antennas and hands. Channels
are zero-based. Native rows correspond to `(time, antenna)` pairs.

| ID | Rule | Evidence |
|---|---|---|
| O01 | Export `pub mod bandpass` at `snelkat_core::cal::bandpass`. | own · `core/src/cal/mod.rs:24`, `core/py/src/lib.rs:3236` |
| O02 | Expose `Complex32` there, with `new(re: f32, im: f32)`, public `re` and `im` of type `f32`. | own · `core/py/src/cal_delay_offset.rs:20,610–632` |
| O03 | Provide `pub fn fill_gaps(sol: &mut [Complex32], flag: &mut [bool], nrow: usize, nchan: usize, npar: usize, maxgap: usize) -> Result<(), String>`. | own · same caller at 622 needs a fallible in-place operation with thread-safe error convertible to ValueError. String is a compatible choice. |
| O04 | Check size products and both native lengths before mutation. Return an error on overflow or mismatch. | own · match the checked boundary in the binding. Direct Rust errors are not observable through that binding. |
| O05 | Use the project's parallel-hand amplitude-and-phase gain solve with `freq_bin=np.arange(C)`. Pass the B reference, thresholds, positions, CASA rules and stopping settings through. | own · array reference in `tests/test_e2a_bandpass_model_divided.py:85–112`, B output P30–36. |
| O06 | Resolve chunks to the complete solution spectrum before testing widths. Preserve table bytes, keywords, global stopping and diagnostics across channel and row splits. | own · `tests/test_w3b_chainchunks.py:48–56,149–156`, `test_sliced_read.py:328–332`. |
| O07 | Keep field and scan selection, solution bins, weights and prior K/G application. Reuse one packed K/G pair across slices of the same solve. | own · `tests/test_c2e_calibrate.py:109–150,214–244`, `test_calib_prepack.py:486–505`. |
| O08 | After O07, if `model_divided=True`, apply `snel.cal_gain.model_divided(data, model, weights, flag)` once to the prepared rows, even with `average_time=False`. Use all four outputs. On usable parallel hands divide by the effective model, set it to unity and scale weight by model power. At zero model keep data and model, flag the hand and zero its weight. With division off retain the prepared arrays. Only then, if requested, average by baseline within each interval. Otherwise pass the rows and original bins directly to O05. | own · [V4 precision and flags](#o08-measurements) and `tests/test_e2_average_time.py:230–260`. Both switches default off on the direct MS call. |
| O09 | Retain the optional `solver_flags` configuration and write callback, re-solve after flagging and include the `added` and `resolved` counts in `info["solver_flags"]`. | own · `tests/test_solver_flags.py:279–313`. |

The following is the **I** signature output, line-wrapped. The module is
`snel.cal_bandpass` except for the first line. Keyword-only boundaries and
defaults are part of the interface.

```text
snel._core.cal_bandpass_fill_gaps(nrow, nchan, npar, maxgap, sol, flag)
BandpassSolution(gains, flags, snr, err, filled, iterations, converged_fraction,
                 refant_used, used_alternate_refant, kernel_flags, settings=<factory>)
fill_gaps(gains, flags, maxgap)
filled_channels(table, filled=None)
solve(data, model, weights, flag, flag_row, antenna1, antenna2, time_bin, *,
      nant, refant=0, refantmode='flex', minsnr=3.0, minblperant=4,
      fillgaps=0, positions=None, casa_rules=True, max_iterations=50,
      stop_criterion=1e-07, stop_fraction=0.99)
bandpass(ms, *, field_id=0, solint='inf', combine='scan', refant=0,
         refantmode='flex', minsnr=3.0, minblperant=4, fillgaps=0, uvrange='',
         gaintable=(), interp='linear', data_column='DATA',
         model_column='MODEL_DATA', model=None, weight_column='WEIGHT_SPECTRUM',
         casa_rules=True, max_iterations=50, stop_criterion=1e-07,
         stop_fraction=0.99, scan=None, budget=None, average_time=False,
         model_divided=False, solver_flags=None)
to_caltable(sol, times, intervals, scans, *, field_id, ms, spw=0)
table_solutions(table, nant)
```

| ID | Probe rule | Probe and observed output |
|---|---|---|
| P01 | Keep the signatures above, including the mutable solution dataclass, positional field order and fresh settings dictionary. | I, constructor ends in `settings: dict = <factory>`. Two constructions and a field assignment gave `I dataclass True 2 {} {} False` (last value tests dictionary sharing). |
| P02 | Native cell index is `(row*nchan + channel)*npar + hand`. In Python the writable C-contiguous float32 buffer holds consecutive real, imaginary pairs. Use one writable uint8 flag per cell. Success returns None in place. | I, E, R and `core/py/src/cal_delay_offset.rs:596–633`, `lib.rs:88,185–195`. E returned None. |
| P03 | In the binding, interpret any nonzero flag as true and write canonical 0 or 1 even at zero limit. | E input 7 became 1. The `retained` case at zero turned `203409` into `101101`. |
| P04 | Reject wrong buffer lengths with ValueError. | E for `(1,3,2)` reported `sol must hold 12 elements, not 11` and `flag must hold 6 elements, not 5`. |
| P05 | High-level `fill_gaps` accepts array-like gains of rank four in `(T,C,A,H)` order and exactly matching flags. Validate even at zero. | I accepted lists. A rank-three gain raised ValueError naming `(time, channel, antenna, hand)`. Mismatched flags at zero raised ValueError containing `flags have shape` and both shapes. |
| P06 | Convert to complex64 and Boolean truth before filling. Return a pair of arrays with the original shape and those dtypes. | I complex128 and int32, E input flags `[0,256,0,-2]` gave `0101` at zero. Empty T, C, A or H gave empty arrays of the same shape. |
| P07 | Accept nonnegative whole values equal to their integer conversion, excluding Python bool. | I accepted `1.0`, NumPy int64(2) and NumPy bool false. For `-1`, `1.5`, True, False and string `'2'` it raised ValueError, `fillgaps must be a whole number of channels >= 0, not {value!r}`. |
| P08 | Preserve conversion exceptions. | I gave TypeError for None, ValueError for NaN and `'abc'`, OverflowError for infinity and 2^64. |
| P09 | Pack as `(T,A,C,H)`, with row `t*A+a`. Return independent arrays in logical `(T,C,A,H)` order. | R compared against the directly packed native call. I observed no returned sharing, and byte strides `(240,48,16,8)` for gains and `(30,2,10,1)` for flags for C-order `(2,5,3,2)`. |
| P10 | At positive limits preserve the observed input side effect when the transposed complex64 gains are already C-contiguous. The flag input remains unchanged. | I for `(1,6,1,2)` changed the gain argument from 9j to 1 and left four input flags. Ordinary `(2,6,2,2)` retained 9j. A packed view changed to 1. |
| P47 | Native array rank is immaterial for exact element counts. Reject non-C-contiguous buffers with ValueError and wrong types or read-only buffers with TypeError, even at zero limit for read-only. | U accepted shapes (3,4) and (2,3) for 6 cells and returned None when any one dimension was zero. A stride of two gave `sol must be C-contiguous` or the flag equivalent. Float64 or bool gave `type mismatch`. Both read-only cases failed at zero. |
| P48 | The native limit is an unsigned integer argument. Keep its conversion separate from P07. | U native −1 gave OverflowError, True succeeded and 1.0 gave TypeError. |
| P49 | The high-level call can take a read-only packed gain array at zero limit. At a positive limit it requires the packed buffer to be writable even without a hole. | U packed `(2,6,2,2)` succeeded at zero, raised TypeError `The given array is not writeable` at one. Ordinary read-only C-order gains of the same shape succeeded both times. |

## Channel rules

A mask string runs left to right in increasing channel order. A one means
flagged. **E** used two rows, three parameters per row, twelve channels.
Each field below is one complete spectrum. Every `kept` byte comparison
was true.

```text
limit  0/0          0/1          0/2          1/0          1/1          1/2
0      101001110011 011001010110 111111111111 111110111111 100110011101 001111011110
1      100001110011 011000000110 111111111111 111110111111 100110011101 001111011110
2      100001110011 000000000000 111111111111 111110111111 100000011101 001111011110
3      100000000011 000000000000 111111111111 111110111111 100000000001 001111011110
4,99   100000000011 000000000000 111111111111 111110111111 100000000001 000000000000
```

| ID | Probe rule | Probe and observed output |
|---|---|---|
| P11 | Work independently for each row and parameter, including adjacent hands with different masks. | E row 0 at 2 has a retained triple, a clear hand and an entirely flagged hand. R also tested three hands. |
| P12 | A gap is a maximal consecutive flagged run. Use the immediately adjacent unflagged channels on both sides. | E 0/1 at 1 cleared both isolated flags and kept both pairs. Sx used only two good samples around NaN placeholders. |
| P13 | Leave leading and trailing runs untouched even below the width limit. | E 0/0 at 99 kept channel 0 and channels 10–11. |
| P14 | A spectrum with zero or one good sample stays as supplied. | E 0/2 and 1/0 unchanged through 99. E also returned `1` for a single flagged channel. |
| P15 | Clear every flag in a qualifying run and none in a longer run. No partial repair or growing in from one end. | E 1/2 kept two entire runs of four at 3 and cleared both at 4. E at zero equals the input truth mask. |
| P16 | Preserve every component word outside repaired cells, including old flagged values. | E `retained` at 0 and 1 preserved `ffc12567/80000000` and `7fc12345/00000000`. At 2 only channels 2 and 3 changed. R checked untouched bytes on every trial. |

## Interpolation and rounding

Let L and U be the bounding channel indices, j an interior channel and
`F` rounding to IEEE binary32, nearest with ties to even. `a,p` are the
left amplitude and phase, `b,q` the right ones. These are observational
equations. They specify rounding boundaries, without inferring a particular
library or an internal representation from the wheel. Hex pairs are
float32 real/imaginary words, in that order.

| ID | Probe rule | Probe and observed output |
|---|---|---|
| P17 | Work in channel number. The common fraction is `t = F((j-L)/(U-L))` for these representable index differences. | A at 3/7, 7/11 and 70/73 matched this fraction in 4,096 trials each. No frequency vector enters either API. |
| P18 | Use a float32 hypotenuse for the endpoint magnitude. | H on conjugates gave zero nonzero imaginary parts and zero mismatches with rounded hypot. Squaring in float32 before the square root missed 654. Sx gave finite nonzero answers even for the 3,4,5 examples scaled by 1e20 and 1e-30. |
| P19 | Take signed phases as float32 atan2(imaginary, real), retaining the side selected by signed zero. | P and D32 below. Sx changing -1+0i to -1-0i reversed the sign of the midpoint imaginary component from -1 to +1 starting at 1. |
| P20 | Interpolate magnitude as `F(a + F(F(b-a) * t))`. Round the product separately. | A below. Sx between successive floats starting at 1 and then at its successor gave `3f800000` and `3f800002` respectively. |
| P21 | First round the phase difference `d = F(q-p)`. | D32 gave 0/0 differing real/imaginary words. Using the double difference into wrapping gave 335/438. |
| P22 | If d exceeds double π use `F(double(d) - 2π)`. If d is below −π use `F(double(d) + 2π)`. Otherwise keep d. Call this value w. | P far matched 1,007 pairs. Rounding 2π to float32 before correction missed 494 real and 502 imaginary words. |
| P23 | The rounded float32 value of positive π lies above double π and goes the negative way. The negative value goes the positive way. | Sx 1 to −1+0i gave `33a22169/bf800000`, reverse `324cde2e/bf800000`. D32 positive tie sweep gave `− − − − − + +` for input imaginary parts `0,1,2,4,8,16,32` times 1e−8. Negating both imaginary parts reversed all signs. |
| P24 | Interpolate phase as `r = F(p + F(w * t))`. Do not reduce r modulo a turn before reconstruction. | P far and Sx. Going from −1+0i to 1 produces the tiny positive real part `324cde2e` at the midpoint. The midpoint of −1+i to −2−2i is `c007c3b6/b4472094`. |
| P25 | Multiply the interpolated magnitude by separately rounded single-precision cos(r) and sin(r), rounding both products to float32. | D32. On this Windows host the real and imaginary parts of a complex64 unit exponential matched the two factors in the product test. Rounding only after double trig times amplitude missed 1,905/1,874. |
| P26 | Ignore the stored values of flagged channels, including NaNs. | Sx placed NaN−77i throughout each gap. From 1 to 4i the two replacements were `3fddb3d7/3f800000` and `3fbfffff/402646e2`, mask `0000`. |
| P27 | An unflagged zero endpoint participates, including its phase. | Sx from +0+0i to 2i and reverse gave `3f3504f3/3f3504f3`. Two positive zeros gave `00000000/00000000`. From −0−0i to 2 the result was `324cde2e/3f800000`. All three-channel masks cleared. |
| P28 | A NaN endpoint does not veto filling. Propagate the arithmetic result while clearing the gap flag. | Sx from NaN to 2 gave `7fc00000/7fc00000`, negative NaN gave `ffc00000/ffc00000`, and 2 to NaN imaginary gave two NaNs. Each mask was `000`. |
| P29 | Do not clamp, skip or reflag infinite endpoints. | Sx from +∞ to 2 gave `ffc00000/ffc00000`. From 2 to +∞ it gave `7f800000/ffc00000`. Both masks were `000`. |
| P50 | Preserve the observed NaN payloads and the signs of untouched NaNs. Avoid substituting a single canonical NaN. | N crossed 12 endpoints in both orders. The last four midpoints at limit 1 gave `ffc12567/ffc12567 ffc12567/ffc12567 7fc12345/7fc12345 ffc12567/ffc12567`. See N below for the sign comparison in computed cells. |

### Arithmetic receipts

* **A** seed 1301, two arrays uniform on [0,10), cast to float32. Counts of
  unequal real words against the wheel in column order are below. Here
  `D = F(b-a)`, `k = j-L`, `s = U-L`. The last column adds the rounded
  slope to a repeatedly.
* **H** same arrays used as real and imaginary parts, conjugate neighbours
  and a midpoint. Unequal words for rounded scalar hypot, NumPy hypot,
  square then sqrt, NumPy complex absolute value were `0 0 654 1305`.
* **P** seed 1302, conjugate unit phasors at 7/11, restricted to
  `abs(real) < 0.7071`. For the 1,026 pairs with positive real parts,
  slope-first, fraction-first and multiply-first produced respectively
  `178/275, 0/0, 219/335` mismatches (real/imaginary). For 1,007 negative
  real pairs using the double turn correction the counts were
  `143/147, 0/0, 160/163`. Sx for −1+i to −2−2i at quarters gave
  `bfd10cd1/3f2d2eca c007c3b6/b4472094 c01255c5/bf7274b1`.
  Conjugate endpoints gave exactly the three opposite imaginary signs.
* **D32** seed 1303, 8,192 independent complex Gaussian pairs, 5/9.
  Component mismatch counts for complex64 unit exponential, rounded
  Python math trig, NumPy real float32 trig, and double trig with late
  rounding were `0 5 1249 1905` (real), `0 8 814 1874` (imaginary).
  These differences are measured. The wheel's underlying math library
  and behaviour on other platforms cannot be identified by these calls.
  Recheck against the wheel on the same target.

```text
A       (D/s)*k   D*F(k/s)   (D*k)/s   weighted endpoints   double add   repeated
3/7         245          0        379                 1665          591       2388
7/11        477          0        609                 1082          783       3255
70/73       837          0        739                 1788         1191       3970
```

## Solve, table and downstream behaviour

**B** uses the six-antenna geometry of `tests/test_cal_bandpass.py`,
two times, 16 channels, seed 27713, model XX=YY=1, cross-hands zero,
unit weights, no row flags, reference 0, `minblperant=3`, `minsnr=3`,
`max_iterations=200`, stop criterion 1e−12 and fraction 1. It masks
channels 0, 4–5, 8–10, 15 for everyone and YY incident on antenna 2 at
channel 12 only at the first time. **T/M** use the exported
`tools/agent_bench.py` W1 builder, seed 27713, six antennas, 16 channels,
scan 1, field 0, two integrations.

| ID | Probe rule | Probe and observed output |
|---|---|---|
| P30 | The array solve takes row × channel × four-correlation complex data/model, float weights and Boolean flags plus one row flag, antenna pair and time bin per row. The two solution hands represent the parallel correlations. | B succeeded for four. One and two correlations raised ValueError requesting 3,840 data elements instead of 960 or 1,920. |
| P31 | Use the selected reference per interval. Accept a reference list and require antenna positions in flex mode. | B reported `[0,1]` for the list setting. It raised ValueError `refant out of range` for 6 and `refantmode='flex' needs the antenna positions` without positions. |
| P32 | Fill the solution after the per-channel solve, using its solution flags. | B `vs post True True True 50` compares gain, flag and filled bytes to a zero-limit solve followed by `fill_gaps`. The isolated YY input loss produced two flagged solution hands, both filled only for that antenna and time. |
| P33 | `filled` is the per-cell pre-fill flag AND the inverse final flag. Retain flags for unresolved gaps. | B 50 true, with final flag totals `24 0 0 0 0 0 0 0 24 24 24 0 0 0 0 24`. No invented gain for an edge, e.g. channel 0 retained 1+0i. |
| P34 | Keep the original SNR, error, kernel flags and reference selections through filling. | B zero vs two gave four true byte comparisons. At channel 4, time 0, antenna 0, SNR and err stayed `[0,0]`, kernel flag true. Both runs reported 35 iterations, 1.0 converged fraction and no alternate reference. |
| P35 | `BandpassSolution` has gains complex64, flags bool, snr and err float32, filled bool all `(T,C,A,2)`, kernel_flags bool `(T,C,A)` and refant_used int32 `(T,)`. | I/B reported `(2,16,6,2)`, `(2,16,6)` and `(2,)` with those dtypes. |
| P36 | Keep iterations (int), converged_fraction (float), used_alternate_refant (bool) and solve settings. | B gave `35, 1.0, False`. Settings were `calmode='ap', refant=[0], refantmode='flex', minsnr=3.0, minblperant=3, casa_rules=True, max_iterations=200, stop_criterion=1e-12, stop_fraction=1.0, fillgaps=2, term='B'`. False for casa_rules was also accepted. |
| P37 | In `solve`, invoke gap validation for positive limits. Nonpositive values skip filling and the stored setting is integer-converted. | B −1 and −1.5 each gave zero filled and setting −1. False gave zero and setting 0. 2.0 gave 50 and setting 2. 1.5 and True raised ValueError. None raised TypeError comparing with zero. M also accepted −1 and rejected 1.5 and True. |
| P38 | No `solnorm` option on either 0.7.0 B entry point. Do not introduce a normalization step. | B and M both raised TypeError for `solnorm=True`. Sx 1 to 4i preserved the endpoints and interpolated amplitudes 2 and 3. |
| P39 | `bandpass` returns `(CalTable, BandpassSolution, info)`. Retain settings for actual weights, uvrange, solint and combine. | M `WEIGHT_SPECTRUM` on the W1 MS without that column recorded `WEIGHT`, explicit None recorded None. Other settings included `'', 'inf', 'scan'`. |
| P40 | Return selected row count, interval labels, per-row time_bin and frequency vector in info. Accept named refant, scan selection and the two averaging switches. | M `rows=30, intervals=[(0,0)]`, int64 time_bin (30,), float64 frequency (16,). With `solint='int',scan=[1],refant='m000'` there were two bins `(0,0),(0,1)`. Both averaging switches true produced one. |
| P41 | Serialize B Jones rows in interval then antenna order. Map gains, flags, err, snr to CPARAM, FLAG, PARAMERR, SNR with cell axes channel, hand. | T gave 12 rows of `(16,2)`. All four reshaped byte comparisons were true. WEIGHT contained None and no filled column was present. |
| P42 | Keep TIME, FIELD_ID, SPECTRAL_WINDOW_ID, ANTENNA1, ANTENNA2, INTERVAL, SCAN_NUMBER and OBSERVATION_ID. ANTENNA2 records the reference. | T first antennas `0 1 2 3`, time 5e9, field/spw/observation 0, interval 8, scan 1. M reference 2 gave six 2s. M combined time 5000000003.925258 and span 8 s with WEIGHT, first individual time 5e9 and span 0. |
| P43 | Preserve B table keyword and subtable conventions. | T `ParType=Complex, MSName=probe.ms, VisCal=B Jones, PolBasis=unknown, CASA_Version=6.7.6-14`, subtables ANTENNA, FIELD, SPECTRAL_WINDOW, OBSERVATION. |
| P44 | `table_solutions` returns times, gains, flags, SNR and reference IDs, unpacked by interval and antenna. | T times `[5e9,5e9+8]` float64, gains/flags/SNR as P35, IDs int64 `[2,3]` after changing ANTENNA2. Fourth output matched SNR bytes and differed from err. An extra requested antenna gave 1+0i, true, 0. |
| P45 | `filled_channels` returns one Boolean per channel. Include any still-flagged cell of a row/hand having at least one good channel, even at an edge. Ignore totally flagged row/hands. | I row strings `10101,11111` gave `10101`, `11111,11111` gave `00000` and `11011,00000` gave `11011`. This downstream indicator is distinct from P33. |
| P46 | Union the optional channel mask into this result using Boolean truth and array broadcasting. | I `10101` with extra channel 1 gave `11101`. Two wholly bad rows with the same extra gave `01000`. U with hands `0100` and `1111` gave `0100`, with `[0,0,2,0]` gave `0110`, with True gave `1111` and with length 2 raised ValueError. |
| P51 | Keep reference fallback decisions from the gain solver. Never repair a completely missing antenna from a different interval. | B masked every baseline touching reference 0 at time 0. Flex selected `[1,1]` and reported an alternate. Flags for antenna 0 there stayed all true. Per-time counts filled at 1, 2, 3 and 99 were `[2,0] [22,24] [52,60] [52,60]`. Strict without positions gave `[-1,0]` at 2. |
| P52 | Keep the failed-solve sentinel values when all input is flagged. | B all bad at 99 returned all flags set, 0 filled, 1+0i, references `[-1,-1]`, 200 iterations and fraction 0.0. |
| P53 | In `table_solutions` group by ascending distinct TIME and index each row by ANTENNA1. | T reversing 12 rows returned `[5000000000,5000000008]` and three true byte comparisons with the original gains, flags and SNR. Requesting only five antennas raised IndexError at 5. |
| P54 | For duplicate rows use the last value in input order. For each time use the last ANTENNA2 encountered. | T with row numbers reassigned as references gave `[11,5]` on reversal. Selecting original rows `[7,2,0]` gave `[2,0]`. Appending another row 2 with CPARAM set to 17i gave `[3,0]` and 17i for antenna 2 at the earlier time. |
| P55 | At the MS boundary use the same post-solve operation even on isolated low-SNR hands. | M post below gave 22 fills on the SNR cut and 24 for two adjacent zero-model channels. All six solution and four table byte checks passed for each case. |
| P56 | To track actually filled channels alongside the table, reduce `solution.filled` with any over time, antenna and hand before passing it to `filled_channels`. | M masks below. Omitting the extra mask on the zero-model case loses channels 3 and 4 from the indicator. |
| P57 | Fail for a selection with no rows or an unknown named reference. | M scan [99] gave ValueError `no rows of field 0`. Reference m099 gave ValueError reporting it was absent from the list. |
| P58 | Count the width after the solve has combined the input flags. | W normal at limit 1 cleared 14 cells including 2X and 2Y at channel 20. Both 3X and 3Y retained 22–23 at 99 because 22 had joined the edge. |
| P59 | Preserve the solver's rejection of the zero and NaN cases in W. Apply P27–28 only to endpoints that remain unflagged. | W zero and nan both flagged 1X and 1Y at 2 before filling. With limit 1 both hands retained the run 2–3. Each case cleared 12 cells elsewhere. |

**M post.** W1 as above, unit parallel-hand model, `WEIGHT`, minimum
two baselines, combined solution, limits 0 and 2. The first pair with
`minsnr=0` had no holes. With `minsnr=1`, counts of flags by channel
were `5 2 2 4 3 2 1 0 2 3 2 3 1 2 3 3` before and
`5 0 0 0 0 0 0 0 0 1 1 1 1 2 2 3` after. Setting the entire model to
zero only at channels 0, 3–4, 9–11 and 15 with `minsnr=0` flagged all
12 cells there. Only 3–4 cleared. In each of the three pairs, the six
`M post` comparisons were true for gains and flags from a separate fill,
the flag difference, and the original error, SNR and kernel flags.
`M table` gave true for CPARAM, FLAG, SNR and PARAMERR. In the last pair
`M masks` gave `[0,3,4,9,10,11,15]`, `[0,9,10,11,15]` and
`[0,3,4,9,10,11,15]` for the raw, filled and filled-plus-mask calls.

**W, wheel solve on the C visibility pattern.** Four integrations of
15 ordered cross baselines (p < q), one time bin, unit weights, reference
0, two baselines minimum, `minsnr=0`, other solve defaults. Antenna
positions are 100 m apart on a line. There is no simulated MS geometry
or CASA task in W. Each input has 2,980 flagged correlation cells. The
NaN arm contains 20 NaN visibilities. All returned gains were finite.
For all seven positive-limit calls the gain, flag and filled bytes agreed
with a separate fill of that arm's raw solutions.

```text
W normal    limit      0    1    2    3    4   99
            cleared    0   14   38   74  122  122
g0 masks    0,1,4,5    100100110011100111100001  both hands
            2          100100110011100111101001  both hands
            3          100100110011100111100011  both hands
W zero/nan  1          101100110011100111100001  both hands at limits 0 and 1
```

At limit 1 the normal 1X channel 3 was
`1.0606601238250732 + 1.0606601238250732i`. In the zero and NaN
arms, 1X channels 2 and 3 both held the flagged value 1+0i. At channel 2
only antenna 1 lost both hands. The round 3 rerun of `paired_inputs`
confirmed the masks, counts and seven comparisons. C06–07 below show
how the raw CASA solutions differed.

## O08 measurements

**Correction, 2026-12-29.** The cited tolerance check did not establish
that division had no effect. `test_e2a_bandpass_model_divided.py:131–137`
compares flags and uses `atol=1e-5` on good gains. It can miss the
observed differences and does not compare convergence.

**Order.** V4 uses the public MS call and replays each arm with the
public array `solve`, which has no division switch. With priors, V4
uses `cal_apply.apply` in the corrupt direction on the sky model,
with linear interpolation. It leaves DATA alone. On this W1 fixture
the reported weight source is WEIGHT without priors and SIGMA with
priors, despite requesting WEIGHT. SIGMA is all ones. Using the raw
WEIGHT with K and G missed all 192 gains in each arm. The 30 rows stay
in one bin unless split explicitly. TIME agreed in bytes across each
pair, including holes at the first integration only.

The unity sky becomes **non-unit before division**. With K and G,
row 0 channel 0 XX was `−0.4209737181663513 − 0.09746336191892624i`.
Dividing the original unit sky before applying priors reproduced the
gains with division off and missed 148 gains with division on. Enabling
averaging as well missed 192 relative to division alone. The difference
is already visible after one solve iteration (127 gains) and with one
integration per bin (292 of 384 gains). Rounding the transformed
per-visibility inputs reproduces the effect without a time average.

**Precision.** V4 checks the following numerical description against
the public division outputs by bytes on the four-correlation fixtures.
Use the public operation in O08 as the reference, including for ties
and exceptional inputs. The probes establish output equivalence, not
an internal instruction sequence.

* Start with complex64 data D and effective model M, float32 weight W
  and Boolean flag. Cross-hands pass through. Treat indices 0 and 3
  independently. If already flagged or M is zero, keep D and M, set
  the flag and zero W. A nonzero M of `1e-24` with clear flag was
  divided even though the resulting weight rounded to zero.
* Otherwise the quotient matched NumPy complex128 division of the
  widened D and M, rounded to complex64. The returned model is 1+0i.
  For the weight, form the sum of squares of the widened real and
  imaginary model components in float64. Round that power to float32
  **before** multiplying by W in float32.
* In V4 P, retaining the original double-precision draws for data,
  model or weights individually gave the same four buffers as rounding inputs
  first. Of 864 usable cells, direct complex64 division missed 612.
  Single-precision power missed 172 weights and rounding only after
  scaling missed 227. The description above missed zero. In Q with
  D=M, replacing division by multiplication by the conjugate followed
  by division by the power missed 521 component words.
* In the 148-gain case, 856 usable hands gave zero quotient and power
  mismatches with that description. Changing only division to complex64
  missed 619 quotients and 173 gains. Changing only power to float32
  arithmetic missed 224 powers and 125 gains. Without priors, 1 and 2
  each gave equal off/on tables. With 2, division halved data and
  quadrupled weights on all 856 usable hands.

**Zero model.** With channels 3–4 zero in both hands, V4 Z saw 120
zero-model parallel cells, 110 newly flagged, all 120 zero-weighted.
DATA and model bytes there stayed intact. Either the new flags alone
or zeroing those weights alone reproduced the fraction change. The
public division outputs establish that **both** happen. With division
off the array replay kept the input flags and weights. With division
on the kernel marked all six antennas at both channels. Even zeroing
only XX gave 24 flagged solutions after division under the default
correlation selection, versus 12 with division off. With both hands
zero and K and G fixed, 129 gains changed before filling. Filling the
24 missing solutions at limit 2 brought the count to 141.

| V4 model | Priors | Fill limit | Changed gains off → on | Solution flags off → on | Converged fraction off → on |
|---|---|---:|---:|---|---|
| 1 | none | 0 | 0 | 0 → 0 | 0 → 0 |
| 1 | K only / G only | 0 | 154 / 143 | 0 → 0 | 0 → 0 |
| 1 | K then G | 0 | 148 | 0 → 0 | 0 → 0 |
| 2 | K then G | 0 | 152 | 0 → 0 | 0 → 0 |
| 1 except 3–4 | none | 0 | 0 | 24 → 24 | 0.125 → 0 |
| 1 except 3–4 | K then G | 0 | 129 | 24 → 24 | 0.125 → 0 |
| 1 except 3–4 | K then G | 2 | 141 | 0 → 0 | 0.125 → 0 |

All 24 pairs matched their array replays on gains, flags, errors,
SNR, filled masks, kernel flags and reference arrays by bytes, and
on iterations, fraction and alternate-reference use by value. All
four solution columns matched the corresponding replay bytes in
table order. The 91 output lines reproduced on a second invocation.

## CASA 6.7.6 comparison

**Run 1, setup failure.** The initial sandbox launch returned
`Wsl/Service/E_ACCESSDENIED` before CASA started. Glacier then ran the
first probe offline on 2026-12-28. The [stdout](results/mit-spec-m13/casa-output-glacier-1.txt)
contains only `M13 version [6, 7, 6, 14] 2.5.4`. The
[stderr](results/mit-spec-m13/casa-stderr-glacier-1.txt) reports
`Quantum::cos illegal unit type 'h'` and a failed Direction conversion.
The [replay](results/mit-spec-m13/replay-output-glacier-1.txt) reported
`No g0 vector`. These three files are unchanged. Run 1 produced no table.

The setup error was a duration in the longitude slot. J requires two
angles and V accepts a direction measure as `sourcedirection`. The first
probe supplied `"12h"` as the J2000 longitude. The revised probe supplied
`"180deg"` (12 hours of right ascension), retaining `"34deg"` latitude.

**Run 2, complete.** Glacier ran the revised probe on 2026-12-28 in
`rang-o-casa:6.7.6.14` with networking disabled. Both CASA and the
Windows 0.7.0 replay exited 0.

* [CASA stdout](results/mit-spec-m13/casa-output-glacier-2.txt) reports
  CASA [6, 7, 6, 14], NumPy 2.5.4, J2000 coordinates
  (3.141592653589793, 0.5934119456780721) rad and `observed fixture.ms`.
  There were 113 M13 lines, 14 tasks, 14 tables and no `M13 failure`.
  The solve log includes insufficient antennas on masked channels, zero
  chi-squared messages and the iteration limit in C07.
* [CASA stderr](results/mit-spec-m13/casa-stderr-glacier-2.txt) warns
  about unmanaged measures data and an outdated leap-second table.
  UTC times or coordinates may be off by at least a second. These
  comparisons use channel indices in paired solves on one synthetic MS.
  They do not validate astrometry or timing.
* [Wheel replay](results/mit-spec-m13/replay-output-glacier-2.txt)
  compares nine positive limits with fills of their own CASA g0 inputs.
  A local round 3 replay reproduced all 45 lines, comparing text by line.
  No CASA rerun was needed.

### Fixture and comparison

C used 60 cross-correlation rows, no autocorrelations, six antennas,
24 channels and four correlations (XX, XY, YX, YY). Each arm began with
2,980 flagged correlation cells. The common flagged channels were 0, 3,
6–7, 10–12, 15–18 and 23. Antenna 2 lost YY at 20 and antenna 3 lost
all correlations at 22. The zero and NaN trials changed only the 1X
gain generating visibilities at channel 2. The task used B, field and
spw 0, unit Stokes I, reference m000, `solint='inf'`, `combine='scan'`,
`minblperant=2` and `minsnr=0`.

Labels have the form `normal-n0-d0-g3.B`, with n for `solnorm`, d for
`corrdepflags` and g for `fillgaps`. X and Y denote the two solution
hands. Each `vector` contains 288 flags then 576 little-endian float32
component words, ordered by antenna, channel, hand, then real/imaginary.
All tables had antennas 0–5 and CPARAM shape (6,24,2). The table tool
returned complex128. All 14 `packing` checks recovered the original
bytes after conversion to complex64 and back. Thus the words preserve
the observed CPARAM values, including zero signs.

Compare each positive limit with **its own group's g0**. The task's
`delta` compares the original arrays read from the two CASA tables.
Replay passes g0 CPARAM and FLAG to the wheel's `fill_gaps`, bypassing
its solver. W above runs the wheel's own solve. This distinction matters
in C06–07. The C rows describe this fixture. The P rows govern the rewrite.

| ID | CASA probe rule | Run 2 evidence and 0.7.0 comparison |
|---|---|---|
| C01 | Fill a whole interior run up to and including the limit, independently per antenna and hand. Keep edge runs. | `normal-n0-d0` FLAG and delta at g0,1,2,3,4,99 gave 0,14,38,74,122,122 clears. Channel 3 and 2X/Y at 20 cleared at 1, 6–7 at 2, 10–12 at 3 and 15–18 at 4. Even g99 retained 0 and 23 for everyone and 22 for 3X/Y, 26 flags in all. Agrees with P11–16 and W. |
| C02 | Interpolate amplitude and wrapped phase separately. Preserve the wheel's rounding where the two differ. | `normal-n0-d0` g0 and g4 words below show unequal radii, wraps in both directions and the negative arc near a half-turn. All 24 1X cells matched replay in bytes at g4. The maximum absolute complex difference on other hands was 5.960464477539063e−8. See P17–26. |
| C03 | Clear only the filled flags. Keep CPARAM elsewhere and SNR and PARAMERR everywhere. | All nine `delta` lines gave `added 0` and `True True True` for the three byte checks. All nine replays agreed on every flag and on the bytes of both retained groups. See P16, P32–34. |
| C04 | With normalization enabled, changing the gap limit keeps the normalized endpoints fixed. | `normal-n1-d0` g0 to g3 kept all 140 good cells byte-for-byte and filled 74. Replaying normalized g0 gave the same mask and the error bound below. The printed means changed. See D05–06 and the statistics below. Keep P38, which exposes no normalization switch. |
| C05 | Apply correlation selection at solve time. Fill only the missing solution hands. | At 2X/Y channel 20, `normal-n0-d0` g0 flagged both and g3 filled both. With `normal-n0-d1`, only Y was flagged and filled. X stayed 1+0i. This was the sole g0 flag difference, giving 73 instead of 74 clears and equal final masks. See D07, P11, P32 and P58. |
| C06 | A zero generating gain can yield a small unflagged endpoint. Use the solved value and flag. | `zero-n0-d0` g0 1X at 2 was `ae51c654/00000000` (about −4.77e−11 + 0i). At 4 it was 2i. CASA and replay filled 3 with `bf3504f3/3f3504f3` at g1, with 14 clears overall. W cleared 12 and retained 2–3 on 1X/Y. Keep P59. P27 governs an exact unflagged zero. |
| C07 | A failed solve can turn a single gap into a longer run across every antenna. Respect the raw flags. | `nan-n0-d0` g0 and g1 hit 50 iterations at 2. All 12 cells there were flagged and finite (1X `3c5e8321/3ffffe7d`). All retained 2–3. Only 2X/Y at 20 cleared at g1. W cleared 12 and retained 2–3 only on 1X/Y. Keep P59. CASA supplied no unflagged NaN to test P28. |

### Component and flag checks

For C02, these are **solved** 1X endpoint words at g0 and CASA results
at g4 in `normal-n0-d0`. Read the pairs in increasing channel order.
The first midpoint has amplitude about 1.5 and phase π/4. The next two
runs cross the negative real axis in opposite directions. Channel 19 has
a small positive imaginary part (about 1.47e−8). Its phase rounds to the
float32 value of π in P23. Channels 15–18 all have negative imaginary
parts. The exact signed-zero ties are covered separately by Sx.

```text
L   U    g0 left            g0 right           g4 interior
 2   4   3f800000/00000000  00000000/40000000  3f87c3b6/3f87c3b6
 5   8   bf800001/3f800001  c0000001/c0000001  bfe92292/3ef9df9c c011b59b/bf1c2bbf
 9  13   bf7fffff/bf800000  c0000001/40000001  bfd10cd2/bf2d2ecb c007c3b7/34472095 c01255c7/3f7274b4
14  19   3f800000/00000000  bf800000/327c3cf3  3f4f1bbd/bf167918 3e9e377c/bf737870 be9e3778/bf737871 bf4f1bbb/bf16791a
```

The round 3 check decoded the saved vectors with `replay.py:decode`
and repeated `compare`'s public wheel call. For each pair it compared
the Boolean bytes, the CPARAM bytes outside `f & ~m` against both g0
and replay, and individual component words of CASA `z` and wheel `g`
using `np.ascontiguousarray(x).view("<u4").reshape(*x.shape, 2)`.
Here `f` and `m` are the CASA g0 and final flags. Counts include repeated
cells at different limits.

```text
group           g   cleared   retained   unequal filled words
normal-n0-d0    1        14        274        1
                2        38        250        2
                3        74        214        2
                4       122        166        2
               99       122        166        2
normal-n1-d0    3        74        214        4
normal-n0-d1    3        73        215        1
zero-n0-d0      1        14        274        1
nan-n0-d0       1         2        286        1
```

All 2,592 flags agreed. All 2,059 retained cells matched in bytes.
All gains were finite. Of 533 fills, 16 differed in one component each.
Every pair had the same maximum absolute complex difference, 2⁻²⁴.
For example at `normal-n0-d0-g1.B` channel 20, 2X was
`3f3504f3/3f3504f3` in CASA and `3f3504f4/3f3504f3` in replay.
At `normal-n1-d0-g3.B` channel 7 the 1X imaginary words were
`3e7daee4` and `3e7daee2`. The underlying cause of the component
differences is unknown. The 4e−6 product gate is a separate test.

### Normalization measurements

For C04 the `mean` lines give the arithmetic mean of unflagged absolute
values and the argument of the unflagged complex sum in radians, rounded
here to six decimals. The count is per hand on antenna 1.

| Group | Limit | Count | Mean 1X | Arg sum 1X | Mean 1Y | Arg sum 1Y |
|---|---:|---:|---:|---:|---:|---:|
| normal-n0-d0 | 0 | 12 | 1.457107 | 2.034444 | 1.030000 | 1.267986 |
| normal-n1-d0 | 0 | 12 | 0.906569 | 1.602896 | 0.989866 | 0.123282 |
| normal-n0-d0 | 3 | 18 | 1.643994 | 2.833317 | 1.007778 | 1.108751 |
| normal-n1-d0 | 3 | 18 | 1.022845 | 2.401769 | 0.968510 | −0.035954 |

Switching n at g0 changed all 12 good CPARAM cells in each of 1X and
1Y while preserving the masks. Changing g with n fixed left the old good
values intact. The results are consistent with filling already normalized
endpoints. They do not identify the internal ordering or normalization
statistic.

### Glacier rerun

The following reproduces the run 2 procedure. Use a fresh suffix to
preserve both sets of receipts. Inside the same offline container and
writable mount, run from the export root. The probe keeps its temporary
MS and tables under its own directory for the run.

```sh
cd /mnt/d/rang/tmp/m13-spec/src
p=research/results/mit-spec-m13
export CARGO_BUILD_JOBS=4 RAYON_NUM_THREADS=4 PYTHONWARNINGS=ignore
/opt/casa/bin/python -I -B -W ignore -u "$p/casa_probe.py" \
  > "$p/casa-output-glacier-new.txt" 2> "$p/casa-stderr-glacier-new.txt"
```

Back in PowerShell at the export root with the wheel and variables from
[above](#evidence-and-public-scope), replay the complete stdout.

```powershell
Get-Content -LiteralPath "$p/casa-output-glacier-new.txt" -Encoding UTF8 |
    & $py -I -B -W ignore "$p/replay.py" 2>&1 |
    Set-Content -LiteralPath "$p/replay-output-glacier-new.txt" -Encoding UTF8
$LASTEXITCODE
```

Keep both streams and exit statuses. Check for `M13 failure` even on
exit 0 because the probe continues to later trials. Check the packing
round trips before using the component words. Replay reports missing
tables with nonzero status. Exit 0 means the comparisons ran. Read the
flag differences, nonfinite lists and byte checks too.

**Round 2 transport check, wheel data only.** On Windows, NumPy
`default_rng(27713)`, a normal float32 array of shape (6,24,2,2) viewed
as complex64, one random mask below 0.25 per group in replay order.
Encoding the raw and wheel-filled arrays through `emit_vectors` and
replaying the 14 packets gave nine empty flag difference lists and 27
true byte comparisons (filled, retained good, still flagged). A second
stream with a changed flag at [channel 10, antenna 4, hand 1], a NaN at
[3,2,0] and twelve missing tables reported the flag, a nonfinite fill at
[4,2,0] and the missing tables. Replaying the preserved first stdout
still returned `No g0 vector`. None of these checks invoked CASA.

## Documentation and compatibility

D01–04 agree with C01–03 and the wheel in their common domain. The
public wording leaves edge eligibility, phase ties, rounding and
nonfinite inputs unspecified. C05 supports D07, including the effect of
enabling correlation-dependent flagging. B and W show the default case.

D05–06 describe a unity amplitude target and discuss zero reference
phase. C04 shows why a test requiring each returned hand to have mean
amplitude 1 and phase of its sum 0 would fail even at g0. The public
wording does not establish those specific statistics over the returned
unflagged channels. The wheel rejects `solnorm` on both B entry points
(P38). Keep that interface and use the wheel as the word-level reference.

## For a later fix

* P10 exposes packing-dependent mutation, reproducible with singleton
  antennas and a transposed packed view. The boundary condition is
  observable. The internal cause is unknown.
* P07 and P37 disagree on negative limits and False. The array solve
  skips the positive-limit path and records −1 for −1.5. The reason for
  this API difference is unknown.
* P28 and P29 can mark nonfinite output good because the decision in the
  tested cases depends on flags and width alone. Any change to that
  eligibility rule needs a separate decision.
* C06–07 and W disagree before filling. In W both special inputs cost
  two channel-2 solutions, compared with zero and twelve respectively
  in CASA. Those initial masks explain the differing fill counts. The
  reason the solves produced different masks is unknown. Investigate
  separately before changing P59. Do not compensate in the filler.

## Acceptance gate for the implementing session

This is a frozen gate, **not** a report that replacement code passed.

1. Run `pytest tests/test_cal_bandpass.py tests/test_c2e_calibrate.py` in
   the complete checkout with its own extension and table writer. Both
   suites must pass, including the command/library table and apply checks.
   Also exercise `test_bandpass_errors_105.py`, `test_skip_filled_b.py`
   and the B cases in `test_w3b_chainchunks.py`. A missing writer or
   skipped suite is not a pass.
2. Preserve the existing CASA product comparisons at absolute difference
   at most **4e−6** where achieved today. For matched intervals, channels
   and hands compare `g[p] * conj(g[q])` for antenna pairs p < q on
   valid cells in the existing comparison domain, with its masks checked
   independently so dropping cells cannot improve the result. Retain
   existing cases, limits and exceptions. The synthetic C comparison
   isolates interpolation and does not certify the product gate.
3. Run `python tools/gain_hash_gate.py --json` with the archived inputs.
   Require the existing byte hashes and all checks, with no regenerated
   expectations. The optional missing-archive skip is insufficient.
4. Run **R** against both 0.7.0 and the replacement on the same target.
   Compare every flag and every real and imaginary float32 word as uint32
   (or `to_bits`), including signed zeros. A numerical tolerance is
   insufficient. R tests native vs wrapper and retained input bytes too.
   Reproduce the four digests below on glacier, then check E, Sx and N.
   For computed NaNs compare the NaN mask per component first, then ignore
   **only the NaN sign bit** when comparing those words. Its sign is not
   a defined phase or magnitude and invalid operations can choose either
   sign across math libraries. Keep the payload and quiet bit visible.
   Do not mask infinity signs, any finite bit, or any untouched word,
   including copied NaN signs. The archived byte gate has no exceptions.
5. Run V4 on the same target. Compare the replacement to 0.7.0
   separately for each switch setting. The `H` lines in
   [division.py](results/mit-spec-m13/division.py) give SHA-256 in
   off/on order over `table_bytes` (main, keywords and subtables, sorted
   keys, typed array shapes and C-order bytes). The script checks its
   recorded output apart from the version banner. Counts alone cannot
   pass this test.

| Test | Inputs | 0.7.0 observation | Gate |
|---|---|---|---|
| V4 `KG one` (O08) | W1 `build_ms("probe.ms", 27713, 6, 16, [(1, 0, 2)], ["CAL"])`. Complex64 XX=YY=1, XY=YX=0, no holes. Field 0, refant 0, minsnr 0, minblperant 2, request WEIGHT throughout. Solve K with defaults otherwise, then G with K and `solint="inf"`. Use both in that order for B, `solint="inf"`, `combine="scan"`, linear interpolation, `average_time=False`, `fillgaps=0`, 50 iterations maximum, other defaults. Toggle only `model_divided`. | 148 of 192 complex gains differ, maximum absolute change 2.6973982585332124e−6. PARAMERR changes in 84 cells and SNR in 88. | Each complete logical table must equal its own 0.7.0 table byte for byte (`H one`). Also check the `H holes` and `H fill2` controls with unchanged priors, and the kernel flags and convergence in V4. |

**R output on 0.7.0.** Restart NumPy default_rng(27713) per shape. In
order, limits 0,1,2,3,7,70,300 each use probabilities 0.12, 0.5, 0.93.
Draw normal real then imaginary arrays, combine and cast to little-endian
complex64, then draw independent uniform flags below the probability.
Accumulate SHA-256 per shape over each result's C-order bool bytes followed
by C-order gain bytes. No nonfinite values occurred. The two wheel paths
matched in all 84 trials.

```text
(T,C,A,H)      cleared  SHA-256
(1,2,1,1)            0  1021a88fe695dbc6624b5133d467a2eda84e25106cc40d549c732a4bc1774bda
(1,13,4,2)         240  39489fd8633dc80c53c60dfb67a241303ddb0f9928c90c0ff81877c478658cb2
(3,65,5,3)       11810  a7a8a56391e7007e3a87720cb1a3490b70da58fbce619a33e5305a7e1e0ed3a9
(2,257,7,2)      33299  e178dd2aff50867afc4aa5a73d96e89a161d6d20374a01e7270a39b785b50b5e
```

**N output on 0.7.0.** Each of 144 ordered endpoint pairs has a hole at
channel 1 and a flagged edge at 3. Inputs include signed zeros, subnormal
components, large finite components, infinities and two NaN payloads.
Both limits passed the native/wrapper and retained byte checks. The
SHA-256 input is the returned flag bytes followed by the gain words in
C order, clearing bit 31 only for NaN components in actually filled cells.
The count is of components, so a complex double NaN counts twice.

```text
limit  computed NaNs  SHA-256
0                  0  7737f5715daa0080d4595d2b46de6e637ced3181e4fd3e60a1235a0007ae463c
1                151  f51e2b2b55a8b6cb4b7636ba10b3d0ed9e94ef3962400912ce41e8d37d158a3e
```

## Reading register and handoff

The brief for #277 was supplied on stdin. The export has no Git metadata.
The four CASAdocs pages listed above are the entire external document and
URL register. Local reading comprised `AGENTS.md`, the opening sections of
`research/README.md` and `research/STATE.md`, and these exported files
(including signature and call-site excerpts, grouped by folder).

* The earlier rounds of `research/mit-spec-m13.md`, the first five probes and
  the six linked glacier outputs from runs 1 and 2 in
  `research/results/mit-spec-m13/`. Round 3 read the revised CASA and
  replay probes and W excerpts, and all three run 2 outputs. No URL
  printed in stderr was opened. The leap-second diagnostic included a
  file and line number without source text.
* `core/src/cal/mod.rs`, `core/py/src/{cal_delay_offset,lib}.rs` and
  dependency-name check in `core/Cargo.toml`.
* `python/snel/{cal_chunks,cal_select,cal_stream,caracal_config}.py` and
  `python/snel/data/examples/ms-to-image/config.yaml`.
* `tests/test_{cal_bandpass,c2e_calibrate,bandpass_errors_105,skip_filled_b,w2_commands,w3b_chainchunks,sliced_read,solver_flags,calib_prepack,e2_average_time,e2a_bandpass_model_divided,cal_hot_517,calwt_memo_543,calwt_terms,xf_calwt,spectrum_columns_592,report_342}.py`.
* Fixture and gate excerpts from `examples/w1_writeback.py`,
  `tools/{agent_bench,gain_hash_gate}.py` and B call sites in
  `tools/oracles/{w3b/library_check,sliced/profile_b,chunk_tasks/thread_probe}.py`.
  Other fixture names appeared in directory and definition listings.
* Round 4 used the supplied follow-up, the local note and `solve.py`,
  fixture and public call excerpts in the files above, plus test names
  and calls in `tests/test_model_divided_569.py`. V4 used public wheel
  calls only. No new external reading or CASA run.

### For the coordinator

Frozen at 7 public (D01–07), 66 probe (P01–59 and C01–07) and 9 own
(O01–09) rules. Round 4 corrects O08 in place and adds V4 to the
same-tables gate. No measurement is outstanding for this specification.
Keep both sets of glacier receipts. The index already links this note.
Its “in progress” wording can be changed to “frozen” at integration.
The coordinator owns the commit and separation of roles. Independent
review, implementation and the acceptance gate remain outside this
specification task.
