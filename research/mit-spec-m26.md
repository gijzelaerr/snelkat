# M26 · Clean masks from a restored image or an existing FITS mask

Frozen compatibility specification, 2026-12-28, issue #302. Spec writer only.
The supplied main export still has a CLI that calls `snel.mask.mask_file` and a
QA consumer of `snel.mask.label`. The unit is absent by construction. The
reason for replacement is the licence boundary identified in the brief.
This document describes observable requirements for an independent MIT implementation.

**Decision.** Preserve snelkat 0.7.0 (S). On 33 of 35 paired FITS cases, S and
breizorro 0.2.0 (B) gave exactly the same first-plane mask values. Two stress
cases separate the contracts. Their seven differing locations are fixed below.
The size test is **area ≥ N** in both programs despite B's help. No result
change is proposed. No implementation or science run is part of this record.

## How to read the evidence

Each numbered row is one requirement. P denotes a public sentence, R a probe
and O an own decision. Source keys refer to the dated register below. In the
evidence column, A means [arrays.py](results/mit-spec-m26/arrays.py), F means
[files.py](results/mit-spec-m26/files.py), and C means
[compare.py](results/mit-spec-m26/compare.py) followed by its case name.
A0 is the public call signature transcript. Rows and the output ledger give
the observed values, with array formatting shortened. Array indices are
zero-based `(y, x)` in NumPy order. The first plane fixes every preceding
index at zero. The frozen rules concern real, nonempty, two-dimensional
images unless a row describes a different input.

| ID | Public requirement | Public evidence, fetched 2026-12-28 |
|---|---|---|
| P01 | The restored-image route produces a binary CLEAN mask by default. | [D1](https://pypi.org/project/breizorro/) “A tool for creating a binary mask given a FITS image” |
| P02 | Estimate local noise for the threshold. | [D2](https://academic.oup.com/mnras/article/520/3/4410/7025957) “The breizorro tool was used to generate all external masks, as it estimates a local noise rms” |
| P03 | The default spatial statistic is a square minimum. | [D3](https://academic.oup.com/mnras/article/543/1/285/8245862) “applies a minimum filter over 50 × 50 pixel windows to estimate the local background” |
| P04 | Default to 6.5 times the noise. | [D3](https://academic.oup.com/mnras/article/543/1/285/8245862) “We used the default threshold of 6.5σ” |

## Public Python interface

The signatures below are the A0 output, including positional arguments,
keyword-only boundaries and default values. S is the interface oracle even
for calls whose original caller is unavailable. Names belong to `snel.mask`.

| ID | Public name and contract | Probe and output |
|---|---|---|
| R01 | Export `DEFAULT_THRESHOLD` and `DEFAULT_BOXSIZE`. | A0 → `6.5 50` |
| R02 | `minimum_filter(image, size)` returns the window minima as an array. | A0, A2 → `float32` for a float32 ramp |
| R03 | `noise_map(image, boxsize=50)` returns `(noise, median_noise)`. | A0, A1 → `float64` array, Python `float` |
| R04 | `label(mask)` returns `(labels, count)`. QA passes a comparison array. | A0, A5 → `int32` array, Python `int` |
| R05 | `islands_at_least(mask, minimum_size)` returns a boolean plane. | A0, A5 → 5 selected at 2, A6 → `bool` |
| R06 | `dilate(mask, radius)` returns a boolean plane. | A0, A8 → `bool`, 13 selected at 2 |
| R07 | `erode(mask, iterations=1)` returns a boolean plane. | A0, A8 → `bool`, cross leaves centre |
| R08 | `fill_holes(mask)` returns a boolean plane. | A0, A8 → `bool`, diagonal opening filled |
| R09 | `island_number(spec, labels, header)` returns an integer ID. | A0, F3 → 7 at `1h58m:0d15m` |
| R10 | `read_plane(path)` returns `(plane, header)` with a FITS header. | A0, F1 → `(5,6)`, header `NAXIS=4` on the four-axis case |
| R11 | `write_mask(path, mask, header, numbered=False, unit=None)` writes FITS and returns `None`. | A0, F1 → `None`, `>f4` |
| R12 | `make_mask(image=None, threshold=6.5, boxsize=50, *, mask=None, merge=(), subtract=(), number_islands=False, remove_islands=(), extract_islands=(), minimum_size=0, make_binary=False, invert=False, dilate_radius=0, erode_iterations=0, fill=False, info=None)` returns one array. | A0, A4, A6 → `bool` or `int32` |
| R13 | `mask_file(restored_image=None, outfile=None, *, mask_image=None, threshold=6.5, boxsize=50, savenoise=False, merge=(), subtract=(), number_islands=False, remove_islands=(), extract_islands=(), minimum_size=0, make_binary=False, invert=False, dilate=0, erode=0, fill_holes=False)` returns a JSON-ready dict. | A0, F4 → ledger below |

The surviving CLI accepts a positional restored image or `-r`, or `-m` for
editing. It supplies lists of path strings for merge/subtract, and splits
island options at commas, discarding empty pieces. It prints the returned
record as JSON and handles `ValueError` and `OSError` as exit 2. The CLI
owns parsing. The file API's `dilate`, `erode`, `fill_holes` correspond to
`dilate_radius`, `erode_iterations`, `fill` in the array API.

## From intensities to detections

Use the following rows in order. The quantile is an empirical numerical
specification inferred from S outputs. The probability for a minimum of
`b²` independent standard normals to be at most `z` motivates the hypothesis.
The papers do not specify the numerical grid. A1 distinguishes it from
other ways of evaluating that probability.

| ID | Requirement | Probe and output |
|---|---|---|
| R14 | Exactly one of `image`, `mask` is required by `make_mask`. | A4 → both and neither raise `ValueError: give a restored image or a mask, not both` |
| R15 | Reject a non-2D selected array at this entry point. | A4 → `ValueError: the image must be one plane` or `the mask must be one plane` |
| R16 | At each position take the least sample in the Cartesian product of the two index intervals from `i − floor(b/2)` through `i + b − 1 − floor(b/2)` inclusive. The extra sample for an even width is on the low side. | A2 → width 2 spreads the −8 at (2,2) to rows 2–3 and columns 2–3 |
| R17 | Limit each interval to the image extent. Keep the plane shape even when the window is larger than the image. | A2 → width 4 on 1…6 gives `1 1 1 2 3 4`, on −1…−6 down a column gives `−2 −3 −4 −5 −6 −6`. Width 50 gives 1 and −6 everywhere respectively |
| R18 | The raw minimum preserves sample precision and gives native byte order for a FITS float array. | A2 → `>f4` becomes `float32`, `u1` stays `uint8`, boolean stays boolean |
| R19 | The raw minimum propagates a NaN in the window and orders infinities normally. | A3 → width 2 on `[NaN,−1,−1,−2,0,1,+∞,−∞]` gives `[NaN,NaN,−1,−2,−2,0,1,−∞]` |
| R20 | The raw filter acts on axes 0 and 1 if passed more dimensions. | A10 → 2×3×2 at width 2 gives two copies of `[[1,2],[1,2],[3,4]]`. A vector raises `AxisError` |
| R21 | Nonpositive sizes fail with `ValueError`, fractional size with `TypeError`. | A2 → −1 and 0 give “index can't contain negative values”, 1.5 gives an integral-width error |
| R22 | Retain the signed-integer failure on the restored route. | A2, A10, F2 → int16 and int32 filter, int16 image and signed FITS image raise `OverflowError: cannot convert float infinity to integer` |
| R23 | For noise estimation only, substitute zero for all nonfinite image samples without changing the caller's array. | A3 → original bytes unchanged, all NaN or either infinity gives median 0 at width 3. A10 → seven maps byte-equal to explicit zero substitution |
| R24 | For side `b` use `n=b²` even at an edge. Define `z` as the 1,000 equally spaced float64 values from −10 through +10 inclusive (NumPy `linspace`). | A1 → 2…129, 256 and 500 on a 10×15 ramp, zero byte misses for the joint scale hypothesis |
| R25 | On that grid form `p = 0.5 + 0.5 erf(z / sqrt(2))` and `F = 1 − (1 − p)^n` using binary64 arithmetic. Use scalar `math.erf` and NumPy array power as the reproducibility reference. | A1 → inferred factors in the scale ledger, including `2.644324146840728` at 13 |
| R26 | The divisor `q` is the absolute value of the linearly interpolated `z` at `F=0.5` (NumPy `interp(0.5, F, z)`). | A1 → `q=3.452978586425932` at 50, `0.9981552034587127` at 2 |
| R27 | For each window minimum `v`, evaluate `−float64(v) / q` by division. Keep double precision for testing the threshold. | A1 → 130 ramp maps and medians match their predicted bytes. Substituting reciprocal multiplication missed 32 maps |
| R28 | Replace strictly negative noise estimates by `1e−10` before taking the median. Preserve zero and tiny positive estimates. | A3 → all ones give `1e−10`, zeros give `−0.0` at width 2, `−1e−13` gives `1.0018482061055185e−13` |
| R29 | Compute a single ordinary median over all preliminary noise pixels, including the border. Average the middle two for even length. | A3 → `[−1,0,1,2,5,0]`, width 3 gives `5e−11` |
| R30 | Raise each estimate strictly below this median to the median. Return the original median as the second result. | A3 → same example gives `[0.6916836438224478,0.6916836438224478,5e−11,1e−10,5e−11,5e−11]` |
| R31 | Width 1 has divisor +0. Retain IEEE infinities and NaNs through the ordinary median and comparison rules. | A3 → same input gives `[+∞,NaN,1e−10,1e−10,1e−10,NaN]`, median NaN. C one → 1 detection |
| R32 | Detect where the **original signed intensity** is strictly greater than `threshold × noise`. Equality is false. | A1 → 390 below/equal/above trials all `[0,0,1]`. C tie → both `[0,0,1]` on its first triplet |
| R33 | Apply the same comparison for zero or negative thresholds and nonfinite samples. | A4 → at −1, 0 and 6.5 the interior row selects columns 3…7, 5…7 and 5…7. +∞ passes a finite cut, NaN fails. A10 → zero predicate differences |
| R34 | Clear the outermost row and column on all four sides of the detection plane once, before edits. | A4 → shapes 1×6, 2×4, 4×2, 4×5 give 0,0,0,6. Dilation later reaches (0,2), merge reaches all 35 cells. C border → 64 of 100 |
| R35 | If `info` is supplied, add `median_noise` on the image route while keeping unrelated keys. | A4 → `{'tag': 1, 'median_noise': 0.28960503952475075}`. A6 → no noise key for mask input |

## Editing and island selection

Read down the table for the operation order. A disabled step leaves the
current values and dtype alone. Some steps necessarily turn IDs into
booleans. In particular, numbering followed by size filtering can report
a count of islands even though the output is binary.

| ID | Requirement | Probe and output |
|---|---|---|
| R36 | For a supplied mask take a separate copy, without the image threshold or border cut. | A6 → untouched int32 values, equal input bytes, no shared memory. C edit → 22 including (0,0) |
| R37 | Preserve boolean masks. For numeric mask input, replace nonfinite entries by zero and truncate finite values toward zero into int32. | A6 input → `[0,−1,0,2,3,1,0,0,0]` from `[0,−1.9,0.5,2,3.5,1,+∞,−∞,NaN]`, boolean stays `bool`. C unusual |
| R38 | First merge all additional planes by logical union of nonzeros. This yields booleans. | A7 merge → `[0,1,1,1,1,1,0,1,0]` including fractional, NaN and negative inputs. F6 → 20 pixels |
| R39 | Next subtract each plane by clearing positions where that plane is nonzero, keeping other values and dtype. | A7 subtract → `int32 [2,0,0,0,0,0,2,0,2]`. A7 order → overlap cleared before numbering. C combine |
| R40 | Array merges/subtractions accept NumPy-broadcastable operands. | A7 order accepts 1×6 on 4×6. A7 bad shape → `ValueError` at 4×2 |
| R41 | For `label`, foreground is nonzero, including distinct touching IDs and nonfinite values passed directly to this helper. | A5 → 2,7,1,9,9 form one bridged component. `[[1,NaN,0],[0,0,+∞]]` gives `[[1,1,0],[0,0,2]]` |
| R42 | Connectivity is by shared horizontal or vertical edge only. | A5 → the diagonal between the bridge and the final pair leaves distinct IDs. C labels → 4 components on the corner-touching fixture |
| R43 | Label complete components consecutively from 1 by the first pixel in row-major order. Background stays 0. | A5 bridge → `[[1,0,1,0,2],[1,1,1,0,0],[0,0,0,3,3]]`, count 3. Empty foreground → all 0, count 0 |
| R44 | If requested, renumber the current foreground after merge/subtract and before selection. Record the count at this point as `info["islands"]`. | A6 → 4 before removing ID 1, kept IDs 2,3,4. F4 → 2 before removal, 1 pixel after. A7 order → 3 IDs |
| R45 | Without numbering, selection compares existing values. A binary mask's separate foreground regions all have value 1. | A6 → removing 1 clears both separated groups of ones, leaves −2 and 3. F7 → extracting 1 selects both sources |
| R46 | In `make_mask` use integer selectors directly, with no coordinate or decimal-string conversion. | A6 → removing `["1"]` leaves 7 pixels and extracting it gives 0. Removing `[1]` leaves 2 |
| R47 | In `mask_file`, resolve selectors with `island_number` against the post-combination, optionally renumbered plane before either selection. | F5 → renumber then remove by coordinate leaves ID 2. Subtract then resolve at the cleared point raises. Removing and extracting the same coordinate gives 0 with no error |
| R48 | Accept unsigned decimal digits as an ID, even zero, leading zeros or an absent ID. | F3 → `0`, `1000`, `"003"` return 0,1000,3. F5 → extracting 17 or 0 leaves no pixels |
| R49 | Reject other non-coordinate strings, signs, negative integers, whitespace and decimal points. | F3 → `-1`, `" 1"`, `"1.0"`, `"+2"`, `"abc"` and comma-only coordinates give `ValueError: invalid island specification: <spec>` |
| R50 | For `RA:DEC`, interpret two unit-bearing sky angles using the header's celestial WCS, including with extra frequency and Stokes axes. Use longitude for x, latitude for y. | F3 → `1h58m:0d15m` gives label 7 at [1,2]. F8 → a 4D cube gives value 8 there. C sky → ID 4 occupies 2 pixels |
| R51 | Round zero-origin pixel coordinates to nearest integer, ties to even. Return the sampled nonzero ID including its sign. | F3 → at RA 29.5° and Dec 0.125°, 0.375°, 0.625°, −0.125° the results are 2,12,12,2. `01h59m00s:00d15m00s` gives −3 |
| R52 | A rounded point outside the plane or on zero raises `ValueError`. | F3 → `coordinates <spec> do not select an island` at the origin and on either side outside the image |
| R53 | Propagate angular-unit and WCS errors for malformed coordinates or missing celestial coordinates. | F3 → `29.5:0.25` gives `UnitsError: No unit specified`. No WCS gives `ValueError` |
| R54 | Clear every occurrence of any removal ID. | A6 → `[1,1,−2,3,1,1,1]` becomes `[0,0,−2,3,0,0,0]`. F5 → removing `"4"` leaves 9 |
| R55 | For a nonempty extraction list keep only matching remaining values, without renumbering, duplication or reviving removed IDs. | A6 → `[1,1,55]` keeps five ones. F5 → both coordinates keep 4 and 9. C select → 19 pixels with values 7 and 10 |
| R56 | If `minimum_size` is nonzero, return the boolean support of fresh edge-connected components of area **at least** that many pixels. Ignore old ID values when counting. | A5 → sizes −1,0,1,2,3,4 give 7,7,7,5,3,0 on IDs and 8,8,8,7,5,5 on the bridge. A6 → −1 coerces to bool. C min2, min3, idmin, labelmin |
| R57 | `make_binary` converts all surviving nonzeros to true. | A6 → 7 true including the negative ID. C binary → 22 |
| R58 | `invert` gives boolean true exactly at zeros, including any cleared border. | A6 → 17 true on 24 cells, all original nonzeros false. C inv → 134 |
| R59 | Dilate by the union of filled integer discs `dx² + dy² ≤ R²` centred on true pixels, clipped at the frame. | A8 → exact footprint comparisons true at radii 1,2,3,4,10 with 5,13,29,49,121 pixels on 11×11. Edge case → `[1,1,1,0,0,0]` |
| R60 | Erode for N iterations. Retain a true cell only if all four axial neighbours in the previous plane were true, with exterior false. | A8 → a five-cell cross leaves its centre. Two iterations on full 5×5 leave one central pixel |
| R61 | Direct dilation/erosion convert their count to integer. Nonpositive counts leave boolean support unchanged. Zero-valued pipeline options skip the operation. | A8 → 1.9 gives 5 and 76, `"2"` gives 13 and 36. −1 and 0 give 1 and 120. A6 → disabled keeps IDs, −1 gives bool |
| R62 | Finally fill only background components with no four-connected path to the edge. | A8 → a central hole with only a diagonal gap fills, with an axial gap stays open. C fill → 31 |
| R63 | Preserve this suffix order even when options interact — size, inversion, dilation, erosion, filling (binary conversion, if enabled, precedes inversion). | A9 → suffix matches with 0 pixel differences. Each adjacent swap in sequence gives 25,135,89,12 differences. C sequence → 72. Boolean conversion commutes with logical inversion |

## FITS contract

| ID | Requirement | Probe and output |
|---|---|---|
| R64 | `mask_file` accepts one source path, either `restored_image` or `mask_image`. Strings and `Path` objects work. | F4 → both and neither give `ValueError: give restored_image or mask_image, not both` |
| R65 | Read the primary HDU's first plane, leaving both spatial axes intact and the header at its original dimensionality. Do not clean or cast the returned samples. | F1 → 2D through 5D first-plane bytes match the `>f8` fixture including NaN and infinities. `(3,1,4)` gives `(1,4)` |
| R66 | Missing primary data or fewer than two axes is an error even if an extension contains an image. | F2 → `ValueError: <path>: no image in the primary HDU` on extension-only and vector files |
| R67 | Treat auxiliary paths as FITS images, checking exact plane shape against the source before edits. | F6 → FITS content called `mask.reg` works. `bad.fits: (1, 6) is not the image's (5, 6)` raises `ValueError` |
| R68 | Propagate file errors. Do not create a missing destination directory. | F2, F4, F6 → `FileNotFoundError` for missing input, parent and operand |
| R69 | Derive sibling names by removing only the last suffix. Append `.mask.fits` for restored input and `.out.fits` for mask input unless an explicit output path is supplied. | F4 → `d.fits.gz` gives `d.fits.mask.fits` and `d.fits.out.fits`. `nosuffix` gives `nosuffix.mask.fits`. C default → `s.fits` |
| R70 | `savenoise` on the restored route writes the threshold's noise plane as `.noise.fits` beside the input, independently of `outfile`. Ignore it on the mask route. | F4 → `a.noise.fits`, no `result.noise.fits`, only input and edit output in `input/`. C noise |
| R71 | An auxiliary read failure can precede noise output. Invalid island selection can leave the noise file but no output mask. | F8 → missing merge gives `False False` for noise and mask existence. Invalid ID gives `True False` |
| R72 | Write one float32 primary image. Use the given plane's width and height with leading singleton axes up to the header rank, at least two dimensions. Overwrite an existing file. | F1 → repeated writes to `out.fits`, `(2,3,5,6)` becomes `(1,1,5,6)`, `BITPIX=−32`, matching float32 bytes. F2 → empty header gives 3×3 |
| R73 | Start from a copy of the input header. Retain WCS, beam, object and history while reflecting the new dimensions and pixel type. | F1 → original header text unchanged, output includes `CTYPE1/2`, `CRVAL1/2`, `CDELT1/2`, `CRPIX1/2`, `BMAJ`, `OBJECT`, `HISTORY` |
| R74 | Drop `DATAMIN`, `DATAMAX`, `BLANK`, `BSCALE` and `BZERO` for the float output. | F1, F8 cards → all absent, `ORIGIN` and extra axis descriptors retained |
| R75 | Preserve existing checksum cards as observed in S, including stale values. | F8 → `CHECKSUM` and `DATASUM` retained `[True, True]`, verification `0 0` |
| R76 | The writer sets `BUNIT` to a nonempty explicit unit, else `Source_ID` when numbered, else `mask`. | F1, F2 → default `mask`, numbered `Source_ID`, explicit `rms` overrides numbered, empty string falls back to `mask` |
| R77 | For `mask_file` choose `Source_ID` for a final integer plane even when values are only 0 and 1, `mask` for boolean, and `noise` for the saved noise. | C edit → `Source_ID`, C labelmin → `mask`. F4 → `noise`. F5 → all-zero ID extraction still `Source_ID` |
| R78 | Return the eight fields in order — `mask`, `source`, `threshold`, `boxsize`, `median_noise`, `islands`, `pixels`, `fraction`. Use native path strings without resolving relative paths to absolute. | F4 and C default records below. `./input/edit.fits` gives `input\edit.fits` on Windows |
| R79 | Echo the requested threshold and box size and report the noise median for restored input. Set all three to `None` on the edit route. | C noise → `5.0, 8, 0.9829482292983146`. F4 edit → three nulls |
| R80 | Report the pre-selection component count only when numbering was requested, else `None`. | F4 → 2 before removing one. C labelmin → 4 before filtering, C min2 → `None` |
| R81 | `pixels` counts final nonzeros and `fraction` divides that count by the total number of spatial pixels. | F4 → one surviving value 2 gives `1, 0.03333333333333333`. C min2 → `21, 0.1346153846153846` |

## Frozen acceptance gate

These are acceptance criteria for the future writer. This run measured
only S and B. There is no permission to change a default to close an
upstream difference.

| ID | Gate | Basis |
|---|---|---|
| O01 | Keep the S public surface and behavior above. Exclude region parsing, GUI, catalogues, polygon export, beam options, sum-to-peak filtering and an ignore-missing switch. | own · scope limited to the S interface, A0 and the exported CLI |
| O02 | For every fixture require zero pixel differences from S, including exact numbered IDs, shape, and dtype. Compare complete FITS bytes with S under the pinned environment, including saved noise when requested. Check records and exceptions separately. | own · freeze S as primary oracle |
| O03 | Against B require zero differing first-plane mask pixels on all C cases except the exact exceptions below. Compare values AND the big-endian float32 plane bytes, without changing S's shape to follow B. | own · independent reference gate |
| O04 | On the repository's regular mask fixtures require exact S and B mask pixels as well. During integration run the existing mask tests and compare the same fixture inputs through both packages. Any additional discrepancy goes back to the owner before changing the contract. | own · no open-ended tolerance |

For C, rerun `compare.py` with the candidate installed in an isolated
interpreter matching S's dependencies. The script checks all known
difference positions, the number of matching cases and the complete S file
digest. For a direct comparison retain the S run's outputs in the test
harness and compare corresponding files byte for byte. In script order the
digest covers each full S mask file followed by its noise file when present.
Each byte string is prefixed by its length as an unsigned 8-byte big-endian
integer. The same digest was observed on repeat. Keep the S golden value
fixed during candidate testing. A and F are observational transcripts.
Compare their values and exceptions as well as the C gate.

### Disagreements and exceptions

| Case | Observed difference and cause | Frozen disposition |
|---|---|---|
| Minimum size | D1 and H say the equal-size island is removed. H reads “Remove islands with areas fewer than or equal to the specified number of pixels”. C starts with components of 1,2,3,16. At 2 both keep 21 pixels, at 3 both keep 19. | Keep equality. Removing equal areas would have left 19 and 16 pixels respectively. |
| Selector spelling | D1's historical example uses spaces between IDs and a comma inside a sky coordinate. H uses commas between IDs and a colon inside the coordinate. C select and sky work with the latter syntax. F3 rejects a comma inside a coordinate. | Keep S's comma-separated CLI, list-valued file API and integer array API. |
| Output naming | D1 describes a suffix. H describes a file. C explicitly supplied `b.fits` and `s.fits` and read those exact files. | Honor explicit output paths. |
| C infinite | The 3×3 noise window contains −∞ next to intensity 20. B writes nine infinite noise values. S substitutes zero in the noise input (A10) and keeps a finite local threshold. | Exactly one B exception, [4,6] is S=1, B=0. No S tolerance. |
| C unusual | The edit row is `[−2,−0.8,0.4,1.8,4,NaN,+∞,−∞]`. B retains it. S converts IDs to int32 after clearing nonfinite values, giving `[−2,0,0,1,4,0,0,0]`. | Exactly six B exceptions in row 2 at columns 1,2,3,5,6,7. No S tolerance. |
| Noise output | C nonfinite has 16 infinite noise pixels in B and none in S, although the masks agree. C infinite differs as above. On C odd and tie B keeps float64 and S writes float32. | Compare noise to S. Other paired noise planes match after B is cast to float32. |
| FITS layout | B retains a second plane in C cube and input precision in odd/tie. B uses `Jy/beam` for these noise outputs and many input-mask edits. C labelmin gives `Source_ID` in B, `mask` in S. | Apply S dimensions, precision and units. The B gate is on first-plane mask values, including labels. |

### For a later fix

- Correct the upstream minimum-size help if its maintainers choose to. The
  reason for the wording discrepancy is unknown.
- Decide how to treat infinities, fractional mask IDs, signed integer
  restored images and the width-one division by zero. Zero substitution
  during noise estimation does not prevent an infinite input intensity
  from passing a finite threshold.
- Decide whether to regenerate or drop stale checksums. F8 verifies that
  copying both cards after changing the data invalidates them.
- Consider whether edit-mode binary inputs should receive a different
  unit, and whether an invalid selector should leave a noise file. Keep
  current behavior for this rewrite.

## Reproduction and output ledger

On 2026-12-28 the permitted Windows export was
`D:\rang\tmp\m26-spec\src`. From that root in PowerShell, use the two
provided interpreters. The script calls the installed B console entry point
with the named public command arguments. B help also goes through that entry
point. The scripts create only short-lived FITS inputs and outputs next to
the scripts, in a fresh temporary directory. The version triples in C are
package, NumPy and Astropy. B ran with NumPy 2.4.6 and S with 2.5.5, both
with Astropy 8.0.3.

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$s = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
$b = 'D:\rang\tmp\bbox2\Scripts\python.exe'
$d = '.\research\results\mit-spec-m26'
& $b -I -B -W ignore "$d\compare.py" B help 2>$null
& $s -I -B -W ignore "$d\arrays.py" 2>$null
& $s -I -B -W ignore "$d\files.py" 2>$null
& $s -I -B -W ignore "$d\compare.py" $b 2>$null
```

The paired comparisons use deterministic synthetic FITS fixtures. C uses
`default_rng(260302)` for a 96×112 float32 field with positive sources,
a cavity, a negative excursion and bright edge samples. The small case
takes the upper left 32×32 at scale 0.001. The 12×13 edit fixture has a
corner singleton, a pair, a triplet and a hollow 5×5 square. The ID variant
uses 1,4,7,10. All coordinates, FITS cards and option sets are in C's
`fixtures` and `compare`. A9 uses `default_rng(30226)`, A10 uses
`default_rng(426)`. F3 uses a CAR projection centred at 30°,0° on the first
pixel with increments −0.25°, +0.25°. The paired cases use a SIN projection.

**A excerpts.** A1 columns are box side, candidate divisor, S noise on
constant −1, map type and median type. The ramp trial compares all map and
median bytes. A9 swap −1 is the stated order. A10 reports side, equality
to explicit finite substitution, S median and threshold predicate misses.

```text
A1 2 0.9981552034587127 1.0018482061055183 float64 float
A1 3 1.4457476462414305 0.6916836438224478 float64 float
A1 5 1.9213484948034816 0.5204677874444019 float64 float
A1 8 2.298334259719692 0.4350977216525334 float64 float
A1 13 2.644324146840728 0.3781684636487312 float64 float
A1 50 3.452978586425932 0.28960503952475075 float64 float
A1 64 3.5840077180006755 0.2790172562903536 float64 float
A1 128 3.930974980156854 0.25438981551597106 float64 float
A1 500 4.543090858641175 0.2201144619632584 float64 float
A1 130 division misses [] reciprocal misses 32 ties missed []
A10 1 True nan 0
A10 2 True 0.4153538005705295 0
A10 3 True 0.6884018477595282 0
A10 4 True 0.7326018010853437 0
A10 8 True 0.7887775369103969 0
A10 13 True 0.8123658186266369 0
A10 50 True 0.9003936584253279 0
A9 swap -1 0
A9 swap 0 25
A9 swap 1 135
A9 swap 2 89
A9 swap 3 12
```

**F excerpts.** Examples include the two source routes, a relative path,
and the output status after input and selector errors.

```text
F4 {'mask': 'result.fits', 'source': 'a.fits', 'threshold': 3, 'boxsize': 3, 'median_noise': 0.0, 'islands': 2, 'pixels': 1, 'fraction': 0.03333333333333333}
F4 {'mask': 'b.out.fits', 'source': 'b.fit', 'threshold': None, 'boxsize': None, 'median_noise': None, 'islands': None, 'pixels': 2, 'fraction': 0.06666666666666667}
F4 {'mask': 'input\\edit.out.fits', 'source': 'input\\edit.fits', 'threshold': None, 'boxsize': None, 'median_noise': None, 'islands': None, 'pixels': 2, 'fraction': 0.06666666666666667}
F8 {'mask': 'cube.out.fits', 'source': 'cube.fits', 'threshold': None, 'boxsize': None, 'median_noise': None, 'islands': None, 'pixels': 1, 'fraction': 0.03333333333333333} 8.0
F8 checksums retained [True, True]
F8 verification 0 0
F8 cards ['SIMPLE', 'BITPIX', 'NAXIS', 'NAXIS1', 'NAXIS2', 'CTYPE1', 'CTYPE2', 'CRVAL1', 'CRVAL2', 'CDELT1', 'CDELT2', 'CRPIX1', 'CRPIX2', 'BUNIT', 'BMAJ', 'OBJECT', 'CTYPE3', 'CTYPE4', 'ORIGIN', 'HISTORY']
F8 FileNotFoundError [Errno 2] No such file or directory: 'missing.fits'
F8 noise, mask False False
F8 ValueError invalid island specification: bad
F8 noise, mask True False
```

**C output.** Each case prints selected S pixels, selected B pixels,
unequal pixels, then the byte comparison after casting B's first plane to
`>f4`. The two trailing triples are shape, BITPIX and BUNIT. Indented noise
lines show B's BITPIX and BUNIT, equality after the same cast, maximum
absolute difference before casting, first samples and counts of infinities.

```text
S 0.7.0 2.5.5 8.0.3
default {'mask': 's.fits', 'source': 'in.fits', 'threshold': 6.5, 'boxsize': 50, 'median_noise': 1.0142173134599073, 'islands': None, 'pixels': 25, 'fraction': 0.0023251488095238095}
noise {'mask': 's.fits', 'source': 'in.fits', 'threshold': 5.0, 'boxsize': 8, 'median_noise': 0.9829482292983146, 'islands': None, 'pixels': 25, 'fraction': 0.0023251488095238095}
min2 {'mask': 's.fits', 'source': 'in.fits', 'threshold': None, 'boxsize': None, 'median_noise': None, 'islands': None, 'pixels': 21, 'fraction': 0.1346153846153846}
labelmin {'mask': 's.fits', 'source': 'in.fits', 'threshold': None, 'boxsize': None, 'median_noise': None, 'islands': 4, 'pixels': 19, 'fraction': 0.12179487179487179}
0 B 0.2.0 2.4.6 8.0.3
default 25 25 0 same32 True (96, 112) -32 mask (96, 112) -32 mask
noise 25 25 0 same32 True (96, 112) -32 mask (96, 112) -32 mask
  noise -32 Jy/beam True 0.0 0.9845643 0.9845643 0 0
small 36 36 0 same32 True (32, 32) -32 mask (32, 32) -32 mask
odd 27 27 0 same32 True (96, 112) -32 mask (96, 112) -64 mask
  noise -64 Jy/beam True 1.2564886642252304e-07 1.1777446 1.1777446517855137 0 0
pipeline 62 62 0 same32 True (1, 1, 96, 112) -32 mask (1, 1, 96, 112) -32 mask
border 64 64 0 same32 True (10, 10) -32 mask (10, 10) -32 mask
  noise -32 Jy/beam True 0.0 1e-10 1e-10 0 0
flat 1 1 0 same32 True (10, 10) -32 mask (10, 10) -32 mask
  noise -32 Jy/beam True 0.0 -0.0 -0.0 0 0
zero 0 0 0 same32 True (10, 10) -32 mask (10, 10) -32 mask
  noise -32 Jy/beam True 0.0 -0.0 -0.0 0 0
nonfinite 26 26 0 same32 True (96, 112) -32 mask (96, 112) -32 mask
  noise -32 Jy/beam False inf 1.3129123 1.3129123 0 16
infinite 1 0 1 same32 False (10, 10) -32 mask (10, 10) -32 mask
  diff [[4, 6]] [0. 1.] [0.]
  noise -32 Jy/beam False inf 0.69168365 0.69168365 0 9
tie 4 4 0 same32 True (6, 10) -32 mask (6, 10) -64 mask
  ties [[0.0, 0.0, 1.0], [1.0, 1.0, 1.0]] [[0.0, 0.0, 1.0], [1.0, 1.0, 1.0]]
  noise -64 Jy/beam True 1.1754317241763346e-08 0.28960505 0.28960503952475075 0 0
zerothresh 1 1 0 same32 True (10, 10) -32 mask (10, 10) -32 mask
negative 9 9 0 same32 True (10, 10) -32 mask (10, 10) -32 mask
positive 24 24 0 same32 True (1, 96, 112) -32 mask (1, 96, 112) -32 mask
one 1 1 0 same32 True (10, 10) -32 mask (10, 10) -32 mask
  noise -32 Jy/beam True 0.0 nan nan 1 1
cube 25 25 0 same32 True (1, 1, 96, 112) -32 mask (1, 2, 96, 112) -32 mask
  noise -32 Jy/beam True 0.0 1.0142173 1.0142173 0 0
number 25 25 0 same32 True (96, 112) -32 Source_ID (96, 112) -32 Source_ID
edit 22 22 0 same32 True (12, 13) -32 Source_ID (12, 13) -32 Jy/beam
min2 21 21 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
min3 19 19 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
labels 22 22 0 same32 True (12, 13) -32 Source_ID (12, 13) -32 Source_ID
select 19 19 0 same32 True (12, 13) -32 Source_ID (12, 13) -32 Jy/beam
sky 2 2 0 same32 True (12, 13) -32 Source_ID (12, 13) -32 Jy/beam
missing 0 0 0 same32 True (12, 13) -32 Source_ID (12, 13) -32 Jy/beam
idmin 19 19 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
labeldrop 18 18 0 same32 True (12, 13) -32 Source_ID (12, 13) -32 Source_ID
labelmin 19 19 0 same32 True (12, 13) -32 mask (12, 13) -32 Source_ID
binary 22 22 0 same32 True (12, 13) -32 mask (12, 13) -32 mask
inv 134 134 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
disc 122 122 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
erosion 0 0 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
fill 31 31 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
combine 22 22 0 same32 True (12, 13) -32 Source_ID (12, 13) -32 Source_ID
sequence 72 72 0 same32 True (12, 13) -32 mask (12, 13) -32 Jy/beam
unusual 3 8 6 same32 False (6, 8) -32 Source_ID (6, 8) -32 Jy/beam
  diff [[2, 1], [2, 2], [2, 3], [2, 5], [2, 6], [2, 7]] [-2.  0.  1.  4.] [-inf -2.  -0.8  0.   0.4  1.8  4.   inf  nan]
cases 35 pixels 90500 matches 33 differences {'infinite': 1, 'unusual': 6} noise differences ['nonfinite', 'infinite']
S full FITS 3703ae3ff325042ea4554798f41df25e7473288cdbe18918b381c39cb7840bdc
paired gate passed
```

## Documents and access register

All accesses below were on 2026-12-28. Public sentences P01–P04 use the
following documents. No source links were followed.

- D1 — [breizorro on PyPI](https://pypi.org/project/breizorro/), project description
  and usage. The returned page identifies 0.1.2 and reproduces help from
  0.1.1. The [0.2.0 URL](https://pypi.org/project/breizorro/0.2.0/)
  and [variant without the final slash](https://pypi.org/project/breizorro/0.2.0)
  were inaccessible. No 0.2.0 README text is inferred.
- H — `breizorro --help` from installed 0.2.0, via `compare.py B help`
  (local command, no URL). Relevant output includes “Sigma threshold for
  masking (default = 6.5)” and “Box size over which to compute stats
  (default = 50)”. The actual CLI run supplies the version-specific evidence.
- D2 — [Mining mini-halos with MeerKAT I. Calibration and imaging](https://academic.oup.com/mnras/article/520/3/4410/7025957),
  paragraph on external masks, [publisher redirect](https://oup.silverchair-cdn.com/article-minimal/7025957).
- D3 — [H I gas in the rejuvenated radio galaxy PKS 2014–55](https://academic.oup.com/mnras/article/543/1/285/8245862),
  paragraph on the self-calibration clean mask, [publisher redirect](https://oup.silverchair-cdn.com/article-minimal/8245862).
  The [search result variant](https://academic.oup.com/mnras/article/543/1/285/8245862?rss=1)
  returned a snippet, direct find failed there. The canonical page supplied the text.
- Additional literature search snippets only, unused for rules —
  [A spatially resolved spectral analysis of giant radio galaxies with MeerKAT](https://academic.oup.com/mnras/article/537/1/272/7958396?login=false),
  [MeerKAT observations of Abell 1775 and Abell 1795](https://academic.oup.com/mnras/article/546/2/stag054/8443330),
  [Detection of an extremely luminous radio counterpart to the Be/X-ray binary A0538−66](https://academic.oup.com/mnras/article/548/1/stag224/8456373?searchresult=1).
- Local documents — the supplied #302 brief, `AGENTS.md`, the index and
  headings in `research/README.md` and the current block of `research/STATE.md`.
  No issue page or history was consulted.
- Local caller evidence — `python/snel/core_cli.py` mask CLI around lines
  1771–1833 and `python/snel/qa.py` lines 475, 502 and 519. Targeted import
  and call searches in the exported Python package, tests, tools and
  examples also returned unrelated mask names in `python/snel/line_stage.py`,
  `examples/oracle_tricolour.py` and `examples/oracle_tricolour_050.py`.
  The first matching-lines output for `tests/test_mask.py` included a test
  name attributing calls to the upstream tool. Reading stopped there as a
  precaution. No behavior here depends on that attribution or on its
  reference comparisons. No installed source lines appeared.
- The remaining materials used were the public S constants, signatures,
  calls and outputs, the B command observations, the three probe scripts
  and synthetic FITS fixtures. No existing FITS file was found by filename
  under the exported tests. No raw observation was processed.

## For the coordinator

**4 public, 81 probe, 4 own, 0 pending probe.** The last isolated run
on the supplied Windows host exited 0 for A, F, C and H. The separate
module invocation for B was unavailable, so H and C invoke the registered
console command. During setup an exploratory output held an open FITS
mapping and prevented immediate temporary cleanup. It was released and
removed. The retained probes close their files and clean up their fixtures.
An early help wrapper reported successful CLI exit 0 as a failure. The
current wrapper handles it and the repeated help run exited 0.

The 35 C cases are generated for this specification. The repository's
original test-image generator was not read further or executed. The
integration gate on those fixtures, pytest, builds and CI remain for the
implementation checkout. No additional glacier-only measurement is needed
to define a rule. This export has no branch or commit. The coordinating
session owns the commit, including the requested one-line research index
entry. No implementation, review, similarity check, or issue change was made.

## Amendments from review 5 (2026-12-29), binding

Copied from the fifth clean-room review as written. Where it says "paste", the text below is the rule; it wins over the rows above.

This is the strongest of the six.

- A throwaway model written only from R14 to R63 gives **the same bytes and the same type as 0.7.0 in all 700 random cases**. They cover both routes, all options mixed, NaN and infinities, and window sizes 1 to 29. They do not cover the file rules.
- The digest of all 0.7.0 files in the gate is the same on Linux as the spec's Windows value, `3703ae3f...`. So it works as a gate on both.
- `compare.py` with breizorro 0.1.2 from PyPI: 30 cases are equal and the same 2 differ in the same 7 pixels. The other 3 (`select`, `sky`, `labeldrop`) can't run, because 0.1.2 has an older way to write island numbers.

Two small additions, not blocking:

1. Version 0.2.0 is not on PyPI's list from here. Say where it was installed from, or allow 0.1.2 for the 32 cases it can run.
2. Add: "No slower than 0.7.0 on nash for one full-size image."
