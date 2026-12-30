# M6 · Imaging weights and tapers · #263

2026-12-28 · Specification only · Main export, Windows, snelkat 0.7.0 from PyPI.
**Frozen 2026-12-28 after the second round of black-box probes.**
The 94 rows comprise 12 public, 57 probe, 25 own and 0 pending rules.
Implementation waits for the 0.8.0 release. No changes to defaults are authorized.

The export's M6 entry still requires a replacement. The MIT bindings still call the
weighting unit. This note specifies observable results and the boundary those
callers need. There is no independent access here to main's history, the issue
tracker, the removed callers or the historical observation archives.

Two facts matter most for compatibility. First, a sample receives an **imaging
factor** even if its own statistical weight is zero, provided its selected cell
has weight. Second, a channel that contributes nothing **after** tapering can
still affect the other channels through the earlier density calculation. See
E04 and the numerical witness below before treating an empty plane as absent.

## How to read the evidence

Each numbered row is one requirement. **Public** rows give the relevant public
sentence in my words with a source key and section. Every key expands to a
dated URL below. **Probe** rows give a script key, test label and observed
output, sometimes rounded for display. **Own** rows are project contracts or
explicit choices, including requirements from the task and exported callers.
W01–W05 record the 3.7 comparisons. On disagreement preserve the 0.7.0
numerical behavior. The line wrapper follows the newer exported #709
contract. Record discrepancies separately. A test below described as a gate
is a future acceptance condition unless an actual observation is given.

### Public documents and URL record

All visits were **2026-12-28**. Documentation labelled latest is evidence for
the documented intent, not a versioned 3.7 observation.

* B · D. S. Briggs, 1995, NMT dissertation, [NRAO abstract and chapter index](https://www.aoc.nrao.edu/dissertations/dbriggs/).
  [Chapter 3, §3.6 and §3.6.2, pp. 59–62](https://casa.nrao.edu/Documents/Briggs-PhD.pdf#page=89)
  and [p. 62, gridded normalization](https://casa.nrao.edu/Documents/Briggs-PhD.pdf#page=90).
  The indexed PDF pages worked. The [bare PDF](https://casa.nrao.edu/Documents/Briggs-PhD.pdf)
  lookup and the [chapter download](https://www.aoc.nrao.edu/cgi-bin/diss-manager?gzip%3Fch3=)
  did not. The [ASCII index](https://www.aoc.nrao.edu/dissertations/dbriggs/diss-ascii.html)
  appeared in the thesis search.
* Y · S. Yatawatta, 2014, [Adaptive weighting in radio interferometric imaging](https://academic.oup.com/mnras/article/444/1/790/1023625),
  §2, equations for natural and uniform weighting. The publisher redirected to
  [this text](https://oup.silverchair-cdn.com/article-minimal/1023625).
* J · H. Junklewitz et al., 2016, [RESOLVE, Appendix C](https://www.aanda.org/articles/aa/pdf/2016/02/aa23094-13.pdf#page=21).
  The indexed page worked after the [unanchored PDF](https://www.aanda.org/articles/aa/pdf/2016/02/aa23094-13.pdf) lookup failed.
* W · WSClean [weighting index](https://wsclean.readthedocs.io/en/latest/weighting.html)
  and [Image weighting](https://wsclean.readthedocs.io/en/latest/image_weighting.html).
* R · WSClean [Weight rank filter](https://wsclean.readthedocs.io/en/latest/weight_rank_filter.html).
* T · WSClean [Tapering](https://wsclean.readthedocs.io/en/latest/tapering.html).
* M · WSClean [Multi-frequency weighting](https://wsclean.readthedocs.io/en/latest/mf_weighting.html).
* Also tried [PDS 70, Appendix A](https://academic.oup.com/mnras/article/513/4/5790/6583287).
  Only a search excerpt was available. No rule relies on it.

The paper search returned excerpts, without opening the articles, for
[LensClean](https://academic.oup.com/mnras/article/349/1/1/3101531),
[learned imaging](https://academic.oup.com/rasti/article/doi/10.1093/rasti/rzaf025/8177123),
[MROP](https://academic.oup.com/mnras/article/543/2/1727/8250644),
[constrained least squares](https://www.aanda.org/articles/aa/pdf/2016/04/aa26214-15.pdf#page=17),
[adaptive weighting PDF](https://academic.oup.com/mnras/article-pdf/444/1/790/18508311/stu1494.pdf#page=2),
[RM synthesis](https://www.aanda.org/articles/aa/pdf/2016/05/aa27236-15.pdf#page=14),
[PolyCLEAN](https://www.aanda.org/articles/aa/pdf/forth/aa50970-24.pdf#page=3)
and [vis-r](https://academic.oup.com/rasti/article/doi/10.1093/rasti/rzaf004/8024424).
No rule relies on those excerpts.

### Public meaning

| ID | Kind | Requirement | Sentence or equation and source |
|---|---|---|---|
| P01 | public | Keep statistical weight, imaging factor and taper conceptually separate. | J, Appendix C, expands the imaging operator into sampling, noise, baseline and taper factors. W, Relation to visibility weights, says image weighting normally acts on the MS weights. |
| P02 | public | Natural adds a unit factor on occupied cells. | W, Natural weighting, adds no further weighting before gridding. Y §2 makes the initial natural weight proportional to inverse variance. |
| P03 | public | Uniform gives each occupied cell the same total before tapers while preserving within-cell ratios. | W, Relation to visibility weights, gives the example of weights 1 and 10 in one cell and 100 in another. B, after (3.13), gives inverse summed weight in the uniform limit. |
| P04 | public | Support a continuous robustness parameter, with larger values closer to natural. | B, abstract and §3.6.2, describes the two limits. W, Briggs' weighting, warns that ±1 are intermediate choices. |
| P05 | public | For cell totals D, use the gridded density statistic A = Σ D² / Σ q, where q denotes the sample weights admitted to this grid. | B (3.17) gives this approximation to (3.16). The latter averages over visibilities. |
| P06 | public | The normalized coefficient is (5 × 10^(−robust))² / A. | B (3.15) defines the scale. Equation (3.13) gives an inverse affine dependence on cell density. The unit intercept and floating-point choices are tested below. |
| P07 | public | Support both super- and sub-weighting. | W, Super-uniform and super-Briggs weighting, says the factor scales the counting cell and can be below one. |
| P08 | public | Rank filtering clips excessive weights locally, using covered cells. | R, opening and Syntax, describes a local RMS, default factor 3 and size 16. The **statistic** differs in the wheel, see R01. |
| P09 | public | Gaussian taper size means image-plane FWHM, with a bare number in arcseconds. | T, Gaussian taper, states that the uv Gaussian is chosen to give that real-space FWHM. |
| P10 | public | Provide circular inner and outer tapered cosine transitions and a square grid-edge transition. | T, Tukey taper, identifies the three edges with minuv-l, maxuv-l and the edge of the grid. |
| P11 | public | MF on shares a grid across all imaged channels. MF off assigns each output channel its own grid. | M, paragraph on gridding, says “the weights of all imaged channels will be gridded on one grid” when enabled. |
| P12 | public | Default MF off except when joining channels, with explicit disable available. | M, default and spectral use paragraphs, says joining enables MF and warns of artificial spectral structure in individual images. |

### Local probes

* A = [array_probe.py](results/mit-spec-m6/array_probe.py). Public signatures,
  small explicit arrays, boundary witnesses and the existing seed-7 fixture.
  NumPy 2.5.5 on this host reports 52 explicit mantissa bits for long double.
* S = [sky_probe.py](results/mit-spec-m6/sky_probe.py). Deterministic W1 test
  MSs, seed 20261228. Calls the public GeMClean command on temporary fixtures
  below the script directory. No archive, network, telescope job or WSClean
  execution. The command-generation mode is separate.

Run from the export root in PowerShell. The wheel has no pytest. These scripts
are direct black-box probes, independent of the missing build.

```powershell
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '1'
$py = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
& $py -I -B -W ignore .\research\results\mit-spec-m6\array_probe.py 2>$null
& $py -I -B -W ignore .\research\results\mit-spec-m6\sky_probe.py 2>$null
& $py -I -B -W ignore .\research\results\mit-spec-m6\sky_probe.py --commands
```

### Interfaces to preserve

R, C below denote row and channel counts. Memory is C order with the last
index fastest. f32 and f64 denote IEEE binary32 and binary64. Complex64
consists of two f32 values, real first. Public Python names live in
`snel.core_weights`. Rust names live under `snelkat_core::weights`.

| ID | Kind | Requirement | Evidence |
|---|---|---|---|
| I01 | probe | Export `SPEED_OF_LIGHT=299792458`, `DEFAULT_PADDING=1.2`, `DEFAULT_RANK_FILTER=(3.0,16)`, `CLASSES={"natural":0,"uniform":1,"briggs":2}`. | A api printed those values. |
| I02 | probe | Preserve `padded_size(trimmed, padding=1.2)`, `grid_shape(width, height, super_weight=1.0)`, `pixel_scale_radians(arcsec)` and `wsclean_wavelengths(frequency_hz)`. | A api public signature output, transcribed at left. |
| I03 | probe | Preserve `stokes_i(data, weights, flags)` and `weight_sums(weights, imaging)`. | A api signatures. A I shape and S show the two output contracts below. |
| I04 | probe | Preserve positional and keyword arguments `imaging_weights(uvw, wavelength, weights, row_selected, mode='briggs', robust=0.5, width=None, height=None, pixel_scale=None, super_weight=1.0, rank_filter=(3.0,16), return_grid=True)`. No taper or MF arguments here. | A api signature. This Python default differs from the CLI default. |
| I05 | probe | Return a mapping in order `weights` (R,C) f32, `sums` (mapping), then `grid` (H/2,W) f64. When `return_grid=False`, omit only the last key. | A default (308,616), width 10 (308,10), height 10 (5,616), false gives keys weights and sums. A golden checks shape and dtype. |
| I06 | own | Accept array-like inputs. Convert UVW in metres (R,3) and wavelengths in metres (C,) to contiguous f64, q (R,C) to f32 and selection (R,) to u8. Nonzero bytes select rows. Do not infer flags or autocorrelations here. | MIT `ffi_weights.rs`, `core/py/src/lib.rs`, campaign, notebook and core imaging callers. A rect uses selection [2,1,0]. |
| I07 | own | Retain Rust `WeightClass::{Natural, Uniform, Briggs(f64)}` and public-constructible `WeightSettings` with class, width and height (usize), scale_x, scale_y, super_weight, rank_filter_level (f64), rank_filter_size (usize). | MIT `core/src/ffi_weights.rs` constructs all fields. `clean_major_cycles.rs` uses level and size zero. |
| I08 | own | Supply `padded_size(usize,f64) -> usize`, `WeightGrid::shape(usize,usize,f64) -> (usize,usize)` and `grid.cells()` readable as a contiguous f64 slice. | MIT C and Python bindings require the shape before output allocation. |
| I09 | own | `stokes_i_from_linear(&[f32], &[f32], &[u8], usize)` returns a Result with interleaved visibilities and weights, both owned f32 buffers. For N cells input lengths are 8N, 4N, 4N and outputs 2N, N. | MIT `snelkat_core_stokes_i` and its input/output structs. |
| I10 | own | `imaging_weights(&WeightSettings, &[f64], &[f64], &[f32], &[bool])` returns a Result with (owned f32 factors, WeightGrid), same argument order as I06. | MIT `snelkat_core_imaging_weights` and `core/examples/clean_major_cycles.rs`. |
| I11 | own | `weight_sums(&[f32], &[f32])` returns a Result with readable f64 fields `visibility_weight_sum`, `total_weight`, `max_gridded_weight` and integral `count`. Keep those Python keys in that order with count an int. | MIT ABI packs the fields in that order as four doubles. A default count 1. |
| I12 | own | Preserve C names and buffer contracts. `snelkat_core_weight_grid_shape` writes W,H. `snelkat_core_padded_size` returns the size directly. Stokes needs both outputs. Imaging needs factors and permits null grid and sums. Keep 0 success, 1 invalid, 2 caught panic on status APIs. Reject wrong slice lengths before writing. | MIT `core/src/ffi_weights.rs`. The exported PyO3 calls are `weight_grid_shape` returning (status,W,H), `padded_size`, `stokes_i`, `imaging_weights` with arrays and scalars in the same order. |
| I13 | own | Preserve the separation between caller selection, Stokes weights, imaging factors and reader flags. A caller may zero a reader row after evaluating density. Supply GeMClean with the equivalent of accumulating several batches on one grid, finalizing once, tapering and looking up factors without changing the Python signature. | `core_imaging.py` applies FLAG_ROW to reader weights after the call. `notebook/image.py` supplies its own reader weights. Private Rust method names and error types used only by absent callers are unknown. No new ABI is prescribed. |

### Array behavior and numerical witnesses

| ID | Kind | Requirement | Probe and output |
|---|---|---|---|
| A01 | probe | For positive dimensions pad each separately to the smallest multiple of four at least trimmed × padding. Do not force a minimum of the trimmed size. | A pad 1.2 gives 4→8, 10→12, 512→616, 1024→1232. At 1.01, 4→8. At 0.9, 512→464. Zero product gives 0. |
| A02 | probe | The Python None defaults resolve independently to 616 by 616 and 8 arcsec per pixel. Explicit dimensions are already padded. Scale is a scalar for both axes. | A default [1000,1000,0] at λ=1 lands at [23,331]. A api width/height 10 affects only that dimension. A golden matches the reference with defaults. |
| A03 | probe | For each dimension n, first round n/super_weight to nearest integer with positive halves up, then increase odd integers by one. No minimum grid size in the shape query. Name the two resulting dimensions W,H. | A shape, s=2 and n=0…7 gives 0,2,2,2,2,4,4,4. s=3 gives 1→0 and 616→206. s=.75 gives 616→822. |
| A04 | probe | Convert arcseconds by multiplying by π then dividing by 648000 in f64. | A scale 8,17.5,24 returns hex 0x1.455a5b2ff8f9dp−15, 0x1.63dad3bc78513p−14, 0x1.e80788c7f576bp−14. Multiplying by a pre-rounded conversion constant misses the latter two. |
| A05 | own | Use c/ν in metres for Hz. Request the platform's long-double division before returning f64, preserving frequency shape. Keep the archive's supplied wavelengths in the gate. | `test_wavelengths_round_long_double_division` names the precision target. This Windows probe cannot distinguish extended precision. A lambda at 856 MHz gives 0x1.66a156c308eaap−2. |
| A06 | probe | Require equally shaped data, weights and flags with trailing four linear correlations XX,XY,YX,YY. Preserve leading axes in both outputs. A lone (4,) currently raises ValueError. | A I shape (2,2) fails, (2,3,4)→two (2,3), (1,1,1,4)→two (1,1,1), (4,) gives a 0d dtype error. |
| A07 | probe | Average XX and YY as complex64, componentwise f32 sum then half. Replace a nonfinite result by complex zero. Flagging alone leaves a finite visibility intact. Ignore cross hands. | A I includes flagged NaN XY. (2+3i,4−2i)→3+0.5i. Flagged XX with 2,4→3. Two 3.3e38 values overflow to a zero visibility while q=8. |
| A08 | probe | For each parallel hand use 0 if flagged or its input is nonfinite, else four times its f32 statistical weight. Choose YY's candidate if strictly less than XX's, else XX's. Do not clamp negative input weights. | A I (2,.5)→2, either flag or nonfinite hand with positive partner→0. Weights (NaN,1)→NaN, (1,NaN)→4, flagged or nonfinite XX paired with −1→−4. |
| A09 | probe | Reject inconsistent UVW, wavelength, weights and selection shapes with ValueError. Allow empty row and channel axes when shapes agree. | A shapes gives ValueError for (1,2) UVW, matrix λ, matrix selection or vector q. Empty shapes give (0,1) and (1,0) factors. |
| A10 | probe | Accept only the three lower-case modes. Nonpositive or NaN super-weight gives ValueError. An unsigned negative width gives OverflowError. Zero width or scale gives RuntimeError code 1. | A api, shape zero and shape NaN. “Briggs” gives ValueError, a scale pair or a single rank number gives TypeError. |
| A11 | probe | In an included row divide u,v by λ per channel. When v in wavelengths is strictly negative, negate both coordinates. Ignore w here. Do not reflect for negative zero. | A C axis 1 with u=1.2 on an 8 grid gives [0,2] at −0.1 and [0,5] at −0.0. A rect includes opposite rows with w=99 and 0. |
| A12 | probe | Use x=floor(((u/λ) × W) × scale_x + W/2), y=floor(((v/λ) × H) × scale_y) with signs folded as in A11. Apply the horizontal shift before the floor. Index [y,x]. | A C axis 0, scaled −0.1→3, −1e−16→4, +.9→4. A Y returns 0,5,3 for heights 14,90,616. Of four product associations tested only divide, multiply by dimension, multiply by scale gives all three. |
| A13 | probe | Keep 0 ≤ x < W and 0 ≤ y < H/2. Unselected and outside samples contribute nothing and receive zero, with no wrap. | A C on side 8, u=−4 enters column 0, −4.1 and +4 miss, v=±4 miss. A B excludes weights 50 and 100 outside and unselected even for natural. |
| A14 | probe | Preserve observed exceptional-coordinate behavior. Nonfinite inputs are outside the physical contract. A NaN coordinate converts to index zero, an infinite offset misses. | A C NaN u→[0,0], NaN v→[0,5]. A unphysical (1,1) for λ=0,−1,+∞,NaN gives no cell, [1,5], [0,4], [0,0]. |
| A15 | probe | Use one grid for the entire array call. Accumulate admitted q as f64, input rows first and channels within each row, into both the cell and total. | A order at 2²⁴ followed by 1,1 yields reciprocal 0x1.fffffc0000080p−25. A channel order with 2⁵⁴ first vs third gives 0x1.0000000000000p−54 vs 0x1.ffffffffffffcp−55. A B total with the large sample first vs last gives suffix b14 vs b11 regardless of its column. |
| A16 | probe | A zero cell total stays zero in every mode, including cancellation. For nonzero D set the natural factor to 1 or the uniform factor to 1/D. | A C inputs (0,0) and (1,−1) give zero. (2,3) gives 1 or .2. (−1,2) gives uniform 1. NaN with 2 gives natural 1 and uniform NaN. |
| A17 | probe | A Briggs grid uses the squared cell totals accumulated in grid order in f64. Divide their sum by the admitted sample total to form A. Exclude outside and unselected samples from both quantities. | A B order, large D=2²⁷ before four unit cells gives 0x1.3b13b0a398fecp−5, after them …8feep−5, independent of input order. A B with 2,3 inside gives A=13/5. |
| A18 | probe | For nonzero D use f=5 × exp(−ln(10) × robust), k=(f × f)/A and 1/(1 + D × k), in f64. Do not clamp robustness. | A B 0.5 on 2,3 gives .3421052631578948 and .25742574257425743. A B bits compares both doubles at six robustness values. The exp form matches all six. At .125 and −.43 both power alternatives miss. |
| A19 | probe | Look up the final factor for **every** selected in-grid sample and round to f32. Never multiply q into the returned factor. | A C uniform (0,2) in the same cell returns [.5,.5], count 1. A rect s=1 gives [.5,.25,.5,.25,0,0] for the three rows. |
| A20 | probe | For sums form p = f32(q × f32 factor). Count p ≠ 0. Sum q for those entries, sum p in f64 and take maximum p starting at zero. Return zeros for no contributions. | A C uniform (2,3) gives [5,1.0000000298023224,.6000000238418579,2]. A S [0,2,4] with [3,0,−1] gives [4,−4,0,1]. Underflow 1e−39 × 1e−10 gives four zeros. |
| A21 | probe | Standalone weight_sums accepts matching array shapes, raises ValueError on mismatch and allows empty arrays. Retain the observed NaN difference between the standalone and native maximum. | A S empty→four zeros, length 1 vs 2→ValueError. [NaN] × [1] gives standalone NaN max. A C uniform (NaN,2) gives native max 0 and count 2. |

### Rank filter

| ID | Kind | Requirement | Probe and output |
|---|---|---|---|
| R01 | probe | Clip **transformed imaging factors** to level × arithmetic mean of the original nonzero factors in the window, including the target. Empty cells remain zero. | A rank, uniform q=[1,10,20,10] gives factors [1,.1,.05,.1]. At level 1 the first becomes .31250000000000006. At 3 it becomes .9375000000000002. An RMS would leave the first value at 1 at level 3. |
| R02 | probe | Disable for None or a level below 1. Level 1 is active. Sizes 0 and 1 leave this grid unchanged. | A rank .999 with [1,2,4,8] leaves [1,.5,.25,.125]. Level 1 gives [.46875,.46875,.25,.125]. R offsets at sizes 0,1 have no hits. |
| R03 | probe | For integer size n set h=floor(n/2). In each axis include offsets −h through h−1. Intersect the square with the stored half grid. Never wrap, reflect or shift the window inward. | A R offsets, both axes sizes 4 and 5 include −2,−1,+1. Size 16 includes −8 through +7. At the low corner (+1,+1) clips 1 to .625, (+2,0) and opposite edges leave 1. |
| R04 | probe | Use the same unfiltered snapshot for all targets. Divide a row-major f64 sum by the nonzero count before multiplying by level. | A R level 1 clips the first **two** to .46875. A R bits with weights 2,3,12 in row order at 1.01 gives 0x1.3c048d159e26ap−2. Interchanging the last two cells gives …26bp−2. |
| R05 | probe | Include signed nonzero factors in the mean. Do not replace the input by absolute values. | A R signed with [−1,2,3,4] returns [−1,.02083333333333333,.02083333333333333,.02083333333333333]. |
| R06 | probe | Apply the filter also to Briggs. Constant occupied natural cells stay at 1. | A rank [1,10,20,10], Briggs first .8542999289267947→.45506105608904235 at level 1. Natural returns four ones. |
| R07 | probe | CLI defaults are uniform, rank level 3, rank size 16, padding 1.2, super-weight 1. Accept `-weighting-rank-filter` and `-weighting-rank-filter-size`. | Wheel `python -I -B -m snel.gemclean -help` reports these defaults. S r0, r1, r3 (default level), r4 (size 4), rs (super 2, off) give WSCIMGWG 4.0000000447, 3.3125000447, 3.9375000447, 3.3833333999, 2.0000000820. |

### Tapers and cuts

S scan uses 44 output channels, natural weighting, 64², pad 1, scale
1/2048 rad. Frequencies start at 4c Hz with 1024 Hz increments. UVW in
metres is (8(i+.125),8(j+.125),0) for each point (i,j) in the script.
A constant set of four anchor samples is present in every channel. Channel 0
has only anchors. Channel k+1 adds POINTS[k] with q=1. Subtracting channel
0's WSCIMGWG isolates its imaging factor. The frequency increment keeps the
anchors and perturbed points in their intended cells. Plain returns 4 then
43 differences of 1. Distances below are in wavelengths, indices in cells.

| ID | Kind | Requirement | Probe and output |
|---|---|---|---|
| T01 | probe | Apply metre baseline limits to rows **before** weighting. | S clip and rowbr restrict to 90…100 m. Two rows remain per plane, q sum 2. Briggs .5 gives .5714285969734192 as for two separate unit cells. |
| T02 | probe | Use inclusive enabled metre limits on sqrt(u²+v²+w²), before division by wavelength. | S mlo and mhi use baseline lengths 13,13,5,14,25,17 m with q=1,2,4,8,16,32. The first is (3,4,12), the fourth (0,0,14). [5,13] gives count 3, sum 7. [13,17] gives count 4, sum 43. |
| T03 | probe | Apply grid tapers and wavelength cuts **after** weighting and rank clipping. Do not recompute A or the rank statistic after a cut. | S rc removes the fourth cell from r1. The first stays .3125, sum 2.3125000298 and WSCVWSUM 31. S br and bcut show a shared Briggs grid with a subsequent cut, E04 isolates its effect. |
| T04 | probe | For tapering use U=(x−W/2)/(W × scale_x), V=y/(H × scale_y), r=sqrt(U²+V²), with the dimensions after super-weighting. No half-cell shift or interpolation. | S gauss (3,4), (4,3), (5,0), (5.7,0) all give .82466906. S gausssub with factor 2 maps (5,0) to 4 original cells and (−5,0) to −6, giving .88393229 and .75760490. |
| T05 | probe | Multiply by exp(−(πθr)²/(4 ln 2)) for positive Gaussian FWHM θ in radians. | S gauss 300 and gaussunit 5amin return WSCIMGWG 1.428098738193512 on anchors. For r=0,160,320,640 the extracted f32 words are 3f800000, 3f531d83, 3eeccdc8, 3d3b6da1 for both. |
| T06 | probe | Hard `-minuv-l a` and `-maxuv-l b` keep both boundaries, a ≤ r ≤ b for the active limits. | S cuts 160…640 gives 0,1,1,0 at 4,5,20,21 axial cells. The raw sample at cell 20 lies beyond the cut in continuous uv. |
| T07 | probe | Define a rising window F(t) equal to 0 for t ≤ 0, (1−cos(πt))/2 for 0 < t < 1 and 1 for t ≥ 1. A positive `-taper-inner-tukey d` multiplies by F((r−a)/d) with a default of 0. | S inner a=160,d=128 at 5…9 cells gives 0,.14644662,.5,.85355341,1. S nomin gives that sequence at 0…4 cells. |
| T08 | probe | A positive `-taper-tukey d` multiplies by F((b−r)/d). The zero at the outer boundary replaces the hard cut's unit factor there. | S outer b=640,d=128 at 16…20 cells gives 1,.85355341,.5,.14644662,0. |
| T09 | probe | Preserve the current failure when outer Tukey is requested without an outer limit on the scan fixture. Do not infer a limit from the longest baseline. | S nomax with just `-taper-tukey 128` exits 2, output channel 0 has no weighted visibilities. |
| T10 | probe | Combine active factors multiplicatively, including overlapping inner and outer transitions. | S overlap with a=160,b=480 and both widths 320 gives .25 at r=320. S both with Gaussian 300 gives .34267166 at 7 cells and .04111069 at 18. |
| T11 | probe | Measure distances from the two grid edges as dx=1/(2 scale_x)−abs(U) and dy=1/(2 scale_y)−abs(V). With hard edge e keep dx ≥ e and dy ≥ e. The v=0 seam is internal. | S edge e=64 keeps ±30, rejects ±31 and keeps (0,30). S nonint e=75 keeps 29 and rejects 30. |
| T12 | probe | With edge transition d>0 apply F((dx−e)/d) × F((dy−e)/d). Edge e defaults to 0. | S edgecos e=64,d=128 at 26…30 gives 1,.85355341,.5,.14644662,0. (28,28) gives .25, (27,28) gives .42677671. S onlyedgecos gives .5 at 30. S edgesub gives .5 at both 28 and 29. |
| T13 | probe | In the tested CLI header, multiply the rounded f32 imaging factor by q at wider precision when summing WSCIMGWG. Keep this distinct from A20. | S rg with rank 1 and Gaussian 1500 gives 0x1.a495619000000p−1. The four-term wide dot product has that word. Rounding each product to f32 first gives 0x1.a49561c000000p−1. |
| T14 | own | With a taper absent or its width zero skip that smooth multiplier, retaining any hard cut. Evaluate the product in f64 and round the final sample factor once to f32. | Compatibility prescription for the writer. S both and rg constrain the result but cannot distinguish every equivalent intermediate expression. |

### Spectral grids and line images

In S mf there are eight selected rows, four input channels and seven occupied
cells per channel. Six cells have frequency-independent q, including one with
two coincident rows. The seventh sees q=1,2,4,8. Thus a global uniform grid
assigns each channel 6/4 plus its share of 15. S reports WSCIMGWG, WSCNVIS
and WSCVWSUM per output, excluding MFS files.

| ID | Kind | Requirement | Evidence |
|---|---|---|---|
| M01 | probe | With separate grids aggregate all input channels of **each output group** before transforming. | S sep returns 7,7,7,7. S pair with two contiguous groups returns 7.000000029802322 twice, counts 16,16 and q sums 17,26. |
| M02 | probe | With MF, pool admitted samples across the selected groups once, at each sample's wavelength. Use that common grid for all groups, keeping counts and sums per output. | S mf and join return 1.5666666701,1.6333333403,1.7666666806,2.0333333611 with counts 8 each and q sums 8,9,11,15. S pairmf returns 3.2000000104,3.8000000417. |
| M03 | probe | Honor an explicit disable even before a join flag. An explicit disable following enable turns sharing off. | S off, switch and last each return four 7s. Join alone gives the M02 sums. |
| M04 | probe | Restrict density to the requested half-open input channel range. With one output use one grid for all selected channels. | S sub [0,3) gives 2.1428572088,2.2857143581,2.5714286566. S joint with all four gives 7.000000052154064 for 32 samples. |
| M05 | probe | Use a single Briggs normalizer over the pooled grid with MF. | S br at robust .5 gives 3.0958471298,3.2820696831,3.6545147896,4.3994050026. S bcut at 400 λ leaves 2.4477972984 per plane for six samples each. |
| M06 | own | #709 changed batching in line imaging. Last explicit MF switch wins, default off. With sharing enabled require batch ≥ number of requested channels **before trimming empties**. A mask must not split the grid. | Exported `line_image.py`, `test_line_image.py`, `test_pipeline_config_576.py`. Three channels with batches 1 or 2 fail. Batches 3 or 8 must equal one direct three-output run with the corresponding mask, byte for byte for each plane. |
| M07 | own | Without sharing allow any positive batch and independent retries. Keep the original plane numbering and the matching mask planes in ascending frequency. Discard per-batch MFS products. | `line_image.py` and its batch, mask and explicit disable tests. Before #709 separate processes got separate grids and a masked run could defeat sharing. |
| M08 | own | For shared cubes check known batch limits at config validation. Before MS changes use the dirty run with the cube's own selection and polarization to detect emptiness. | `line_stage.py`, `test_line_stage.py`, CHANGELOG #709. A regrid or flags from a later continuum fit can create newly empty channels that cannot be known in advance. |
| M09 | own | On resume remake an enabled 0.7.0 MF line cube with more than one or unspecified channel count, even for one batch. Do not invalidate a disabled, single-channel or explicitly unshared cube for this reason. | `test_run_hygiene.py::test_mf_weighted_line_cubes_of_0_7_0_are_made_again`. |

### Edge channels, including the #730 question

| ID | Kind | Requirement | Evidence |
|---|---|---|---|
| E01 | probe | A raw GeMClean run refuses an output with no weighted samples even if its cells have support from other channels. Use zero-based output indices. | S end flags only XX on the last channel. Stokes I exits 2 naming channel 3. S yy succeeds, q sums 2,2.25,2.75,3.75. S gap flags all of channel 1 and exits 2 naming 1. |
| E02 | own | Under #709 remove empty channels at either end, including adjacent empties, and retry the single remaining interval. For a named interior empty, determine whether each side has weight with the same imaging options. Refuse if both do. Refuse an entirely empty selection. | Exported `line_image.py`, `test_line_image.py` including [1,6) with empty sets {3,4,5}, {1,2,3}, {1,4,5}. An interior hole must never produce two shared grids. |
| E03 | own | Restore each omitted plane at its original output index with zero pixels. Copy the nearest imaged same-kind header, lower index on a tie. Shift CRVAL3 by the channel frequency difference, remove BMAJ/BMIN/BPA and zero any WSCNVIS/WSCIMGWG/WSCVWSUM/WSCNITER. Return sorted zero-based empty offsets. | `line_image.py` and `test_line_image.py`. Stacking can blank the empty planes. |
| E04 | probe | Distinguish a channel without q from one empty only after a cut. The latter can change the shared density and Briggs normalizer before its factors become zero. | S fullone and trimone return WSCIMGWG **8.524305760860443** and **6.00641718506813**, both WSCNVIS=18 and WSCVWSUM=18. S fullcube exits 2 on channel 3. S trimcube returns 2.002139061689377 three times. |
| E05 | own | Preserve the exported wrapper's retry on the shortened range, including when this changes surviving weights relative to retaining all pre-cut densities. Do not silently change this policy in M6. | E02 plus E04. This is an inference about the exported wrapper and a measured raw-command distinction. It is not a run of a 0.8.0 wheel. |

S cutend is a discriminator for #730. On channel 3 only the two long
baselines still have positive input weight. The 400 λ limit removes both.
The other three channels each retain six samples. The full single-output
grid has seen the two long baselines before the cut. The trimmed grid has
never seen their last-channel contributions. This explains the E04 difference
without attributing it to reordering or numeric noise. W05 measures the
effect on each surviving plane. For the **#730 edge question**, this freeze
distinguishes a fully flagged channel, loss of one hand and removal by a
cut. The export identifies #709 but does not specify which of these cases
the issue names. The issue text was outside the permitted evidence.

## Acceptance gates for the later implementation

The task fixes the comparison target as **snelkat 0.7.0**. The older
`examples/oracle_wsclean_weights.py` identifies its historical oracle as
WSClean **3.6-1**. Keep those archived inputs and the separate 3.7 black-box
checks labelled with their versions. A historical tolerance pass cannot
establish a bit match to the wheel. None of these campaign gates ran here.

| ID | Kind | Requirement | Source and decision |
|---|---|---|---|
| G01 | own | Use exactly the following 19 distinct core-B jobs with the original checkpoints and the archived WAVELENGTH column. Keep both repeat controls. | Task, exported M6 gate and `core_compare.py::weights_expected_runs`. Require every job and corresponding repeat. |
| G02 | own | Use field 0, DATA_DESC_ID 0, cross-correlations only, channels [1024,3072), CORRECTED_DATA, FLAG and WEIGHT_SPECTRUM. Use the selected rows and Stokes I independently in wheel and candidate. | `core_compare.py::_selected_rows` and `weights_core_job`. Supply 512² padded by 1.2 to 616², scale 8π/648000, super 1, rank (3,16), Briggs .5 unless named otherwise. |
| G03 | own | Compare all bytes of the f32 IMAGING_WEIGHT_SPECTRUM equivalent, including zeros. Also compare visibility and q bytes. | In identical (row,input channel,correlation) order put returned factors into XX and YY within the selected range, zero XY/YX and all other entries. Compare shapes, types and contiguous bytes or f32 words to 0.7.0. Fail on any mismatch, including signed zero. Report job, first index, both words and unequal count. |
| G04 | own | Check the archived oracle separately, including identical XX/YY, zero cross hands, outside and unselected, repeat controls and header sums. | `core_compare.py::_column_structure` and `weights_oracle_only`. Existing reproduction bounds are 1e−6 Jy maximum pixel difference and 1e−9 relative headers. Record any 3.7 discrepancy without changing G03. |
| G05 | own | Run G4 T0…T6 and post hoc T6p per below. Compare each candidate dirty and PSF plane to 3.7. | `g4-masks-scripts/score.py::crit_s`. For each file max absolute error divided by max absolute reference pixel ≤ 1e−5. Missing expected files or no comparisons fail. |
| G06 | own | Check the G4 dirty headers and any evaluable image beams. | Same scorer. WSCIMGWG relative error ≤ 1e−6. Require exact WSCNVIS and relative WSCVWSUM ≤ 1e−6 when their reference values are nonzero. Report zero reference counters as unevaluable. For positive reference BMAJ require BMAJ and BMIN relative errors ≤ 1e−3. Preserve historical misses separately. |
| G07 | own | For G2/G3 identity, compare the complete set of named FITS file SHA-256 values to the unchanged baseline with the same build, data, platform and settings apart from M6. | G2 and G3 identity scripts and G4 `id_run.py`. Require every expected filename and hash, including per-channel and MFS products. No skipping missing manifests or collapsing several planes to one suffix. |
| G08 | own | Once the code can be built, exercise the public wrapper and ABI, golden weights, campaign and line tests against the branch's extension. | `test_core_weights.py`, `test_core_backends.py::test_weights`, `test_core_imaging.py`, `test_core_campaign_array.py`, `test_df2c_campaign_gridder.py`, `test_line_image.py`, MF cases in `test_line_stage.py`, `test_pipeline_config_576.py` and `test_run_hygiene.py`. Include masked and unmasked plane-byte comparisons. |

**G01 manifest.** Fifteen Briggs labels in archive order are
`unit-compact`, `unit-extended`, `fixedG0-reference`, `clean-full`,
`omitted-full`, `omitted-total`, `omitted-direct`, `omitted-adaptation`,
`complete-full`, `complete-total`, `complete-direct`, `complete-adaptation`,
`caracal-no-change`, `caracal-mild`, `caracal-firstpass-rejected`.
Add `clean-full--uniform`, `clean-full--natural`,
`caracal-firstpass-rejected--uniform`, `caracal-firstpass-rejected--natural`.
The two controls are `clean-full--repeat` and
`caracal-firstpass-rejected--repeat`. The historical run identifier is
`core-b-20261030-01`, with `oracle/<name>.json` and `.npz` per run.
These names identify coordinator inputs, absent from this export.

**G05 matrix.** The authoritative recipe is
[the G4 run table](results/g4-masks-scripts/runs.py). Use s2.ms except
T5 on D2.ms, DATA field 0, 2048², 1.5asec, Briggs .5, dirty only, 16
threads for that historical protocol. T0 has no selection. T1 uses Gaussian
10 arcsec. T2 sets min/max uv 300/20000 λ. T3 sets min/max uvw 150/5000 m.
T4 adds inner/outer widths 200/5000 λ to T2. T5 uses four joined channels,
Gaussian 8 arcsec and min uv 300 λ. T6 sets edge/width 2000/1000 λ.
T6p reaches the data at 35000/5000 λ. Keep the cleaned A3 and H taper
regressions with their original mask and multiscale scoring when checking
the wider campaign. The research index records historical misses on beam,
per-iteration sigma and two apertures. This note claims no new passes.

**G07 manifest.** [G4's identity recipe](results/g4-masks-scripts/id_run.py)
specifies G2 s1,s2,s3,h1,h2,h3,h4,p256 in both def and coarse
(`-single -wgridder-accuracy 1e-4`). Each has dirty, PSF, model, residual
and image files. Add G3 D1-C1 (8 joined, fit-spectral-pol 4) and D1-C3
(4 separate) in def, 18 jobs total. Compare every output, including its
header. [G2](results/g2-memory-scripts/identity.py) and
[G3](results/g3-spectral-scripts/identity.py) document the historical
manifest convention. No actual reference digests are available here.

## WSClean 3.7 comparison · round 2

Glacier ran [S](results/mit-spec-m6/sky_probe.py) with `--prepare` once
in a fresh directory, then `sh ../wsclean37.sh` from
`research/results/mit-spec-m6/inputs` in `rang-wsclean-native:3.7` with
network off and OMP_NUM_THREADS=1. The version banner says 3.7
(2026-02-16), v3.7. All 46 commands exited 0. Stderr was empty.
The [shell script](results/mit-spec-m6/wsclean37.sh) gives the exact
commands. Each used a separate synthetic MS, one thread and no cleaning.

In this section **W** denotes the 3.7 products read by S with
`--readback`. **S** denotes the 0.7.0 runs. Use the same PowerShell variables from the export
root. This mode only reads the returned files. Use `--prepare` only to
recreate inputs for a new coordinator run with no existing `inputs` directory.

```powershell
& $py -I -B -W ignore .\research\results\mit-spec-m6\sky_probe.py --readback
```

The receipt directory is `research/results/mit-spec-m6/`. Readback checked
`prepare-glacier.txt` against S and the shell commands, the version and
statuses in `wsclean37-glacier-stdout.txt`, `wsclean37-glacier-stderr.txt`
and all `inputs/<name>/log` counts against the non-MFS dirty headers.
The resulting summary was **46 commands, 782 planes, 750 grids, 12 columns,
46 empty planes**. The measurements below use `w*-dirty.fits`,
`w*-weights.fits`, the corresponding PSF and image for empty planes and
`x.ms` in each named directory. WSCIMGWG is the sum quoted unless specified.

| ID | Kind | Frozen interpretation | Probe and deciding output |
|---|---|---|---|
| W01 | probe | Keep R01 and T03. Both tools clip by the arithmetic mean before tapering. Preserve T13 for the wheel's CLI header. | W r0, r1, r3 first factors 1, .3125, .9375 exclude RMS. W r4 endpoints .550000012 and .083333336, rs cell values .090909094 and .033333335. In rc the fourth factor goes to 0 while the first stays .3125. In rg the first becomes .144533589 after the Gaussian. |
| W02 | probe | Store the final cell factor in both parallel hands of selected Stokes I samples, including flagged samples in supported cells. Use the grid coordinates of T04 for the radial tapers. | W fullone has six positive factors at flagged positions in channel 3. W plain gives 43 unit increments. W gauss and gaussunit give .82466906 at (5,0) and (5.7,0). W gausssub gives .88393229 at +5 and .75760490 at −5. W cuts, inner, outer, both and overlap give the T06–T08 and T10 witnesses below. |
| W03 | probe | Use the origin for the omitted inner limit and multiply the two edge transitions at corners. For outer Tukey alone retain T09 and the observed origin-cell exception. | W nomin at 0…4 gives 0,.14644662,.5,.85355341,1. W nomax leaves only channel 1 with weight 1. W edge keeps ±30 and rejects ±31. W edgecos gives .25 at (28,28) and .42677671 at (27,28). W onlyedgecos at 30 and edgesub at 28,29 give .5. W nonint keeps 29 and rejects 30. |
| W04 | probe | Keep M01–M05 including the wheel's explicit disable in the conflicting-switch case. | W sep, off and switch give four sums of 7. W mf and join give the four M02 sums. W last (`-mf-weighting -no-mf-weighting`) also gives those **shared** sums and logs MF precalculation. S last gives four 7s. Both commands were accepted. Group, range, Briggs and metre checks follow below. |
| W05 | probe | Keep E01–E05. Only an end with no input contribution can be dropped without risking a change to the shared pre-cut density. | W end, gap and fullcube write empty planes at 3, 1 and 3 where S exits 2. W yy still has eight samples per plane. W fullcube gives 2.84143525362015 on each survivor, trimcube 2.00213906168938. W fullone and trimone give 8.52430576086044 and 6.00641718506813 with identical counts of 18. |

### Measurements behind W01–W03

**Header precision.** For all seven rank jobs, multiplying the stored f32
factors by [1,10,20,10] in f32 and summing in f64 reproduced W to within
1e−12 absolute. Multiplying in f64 reproduced S to the same tolerance.
For rg the two results are .8214521929621696 and .8214521873742342.
For r1 they are 3.3125 and 3.3125000447034836. This distinguishes a
product-rounding difference from a change to the rank statistic.

**Column evidence.** Only the 12 single-output runs left
`IMAGING_WEIGHT_SPECTRUM` in the original MS. The other 34 logged
reordering and the column was absent even with `-store-imaging-weights`.
No sample values were inferred from a missing column. In all 12 f32 arrays,
XX and YY bytes matched and XY/YX bytes were zero. Shapes in row, channel,
correlation order were (4,1,4) for the seven rank cases, (6,1,4) for mlo
and mhi, and (8,4,4) for joint, fullone and trimone. In fullone channel 3
the four flagged anchors receive .530059278 each and the two flagged
coincident rows .360599071 each. Both unflagged long baselines get zero.
In trimone the excluded channel has all zeros. Thus a stored factor by
itself cannot establish that a visibility was counted.

**Scan.** The nonnegative-v half of a saved grid begins at row H/2 with
zero u at column W/2. Across all 16 scans the 43 added points per scan
matched their anchor-subtracted W sums within 1e−12 absolute at the saved
cells. For the 15 scans completed by S, all 645 increments agreed between
tools at eight decimal places. In W cuts the axial sequence at 4,5,20,21
is 0,1,1,0. W inner at 5…9 and outer at 20…16 give the same rise as
nomin at 0…4. W both at 7 and 18 gives .34267166 and .04111069.
W overlap at 10 gives .25.

**Omitted maximum.** The point in nomax channel 1 is in cell (0,0)
despite its nonzero baseline. The other 43 planes have zero weight.
As a control, repeat S on its scan MS with the same BASE and
`-weight natural -channels-out 1 -taper-tukey 128 -channel-range lo hi`.
For [0,44) and [1,2) the wheel returns (WSCIMGWG,WSCNVIS,WSCVWSUM)
= (1,1,1). For [0,1), [2,44) and [40,41) it exits 2 with
“weights must have a positive sum”. Channel 40 tests the adjacent axial
cell. With 44 outputs S stops at the empty first channel. These observations
constrain the sampled cells without assigning an undocumented outer radius.

### Measurements behind W04–W05

**Sharing and selection.** W mf, join, last, joint and pairmf have
byte-equal saved f32 grid pixels, checked against mf. The variable cell
has factor .0666666701 and the coincident pair .125. The four saved grids
for off and switch match sep in pixel bytes, with variable factors
1,.5,.25,.125. W pair gives .333333343 and .083333336 there, sums
7.0000000298 twice, versus 3.2000000104 and 3.8000000417 for pairmf.
Both count 16 per group with q sums 17,26. W joint gives 7.0000000522
for 32 samples. W sub gives 2.1428572088,2.2857143581,2.5714286566.
W br gives 3.0958471298,3.2820696831,3.6545147896,4.3994050026.
W bcut leaves 2.4477972984 on six samples each. W clip and rowbr retain
two samples per output and give 2 and .571428597. W mlo and mhi give
counts 3 and 4 with q sums 7 and 43. Across the 19 successful pairs
outside the scans, rank jobs and last, W and S agree within 1e−12
absolute on WSCIMGWG and exactly on WSCNVIS and WSCVWSUM. These are
synthetic comparisons, separate from the 19 archive jobs in G01.

**Empty outputs.** W wrote 46 empty planes across nomax, end, gap and
fullcube. In each dirty header WSCIMGWG, WSCNVIS, WSCVWSUM, BMAJ, BMIN
and BPA were present and zero. The dirty and restored planes each contained
4096 NaNs and the PSF contained 4096 zeros.
This differs both from raw E01 refusal and from E03's zero-filled
replacement. W end with only XX flagged on channel 3 matches sub in
saved grid bytes and in dirty pixel bytes for planes 0…2. W yy gives
the four M02 sums with q sums 2,2.25,2.75,3.75. W gap gives
2.0769231394,0,2.3076923788,2.6153846979 on one shared grid.

**An end lost to the cut.** In fullcube the seven pre-cut cell totals
are 3,3,3,3,6,4,15. In trimcube the last two become 3,7. P05 therefore
gives 313/37 versus 130/28. The cut removes those same two cells from
both grids after they have set the Briggs coefficient. The remaining
four anchor factors and one coincident-cell factor change from
.530059278 and .360599071 to .382352948 and .236363634. The saved grid
pixel bytes matched fullone against fullcube and trimone against trimcube.
For planes 0…2, fullcube versus trimcube retained six samples and q sum
6 each, yet the maximum absolute dirty pixel differences were
.034350932, .034350932 and .034351140. This is the consequence of E05
that a later policy change would have to address.

## For a later fix

* **Rank statistic.** The public R page says RMS. The wheel's help says mean.
  R01 and W01 measure the arithmetic mean in both tools. Preserve mean.
* **Header arithmetic.** W01 isolates the different rounding of q times
  factor. Preserve the wheel's wider CLI product and the separate A20
  array contract. Do not use the 3.7 header to override either.
* **Conflicting switches.** W04 shows different results for the tested
  enable-then-disable order. The reason 3.7 keeps sharing is unknown.
  Retain M03 and M06. No precedence for an untested 3.7 order is inferred.
* **Edge selection.** Removing an end plane after weighting can discard
  contributions made before tapering. E04 and W05 measure the change.
  A channel with no parallel-hand weight is a different case. Keep the
  #709 retry and empty-plane policy until the owner chooses otherwise.
* **Missing outer bound.** T09 fails because the first channel has no
  surviving weight. W03 isolates the occupied origin cell. The documentation
  describes a transition at an explicit outer bound and does not promise
  a default here. The general behavior outside these probes is unknown.
* **Exceptional inputs.** The scalar four-correlation case, nonfinite
  coordinates, signed weights and NaN maxima have surprising outcomes.
  Do not silently sanitize them during a licence change. An exploratory
  positive super-weight of 5000 with default dimensions also produced a
  zero-sized grid and a caught status 2. Do not deliberately panic. This
  isolated invalid-size observation is outside the valid-data gate.

## Local document and probe record

Read or consulted in part, including matching caller lines and test names.
Paths in braces are separate files. Search-only filename inventories do not
supply behavioral evidence.

* `AGENTS.md`, `research/{README,STATE,mit-rewrite-plan}.md` (index, current
  status, M6 scope and gate), `CHANGELOG.md` (#709 and targeted matches).
* `core/src/{lib,ffi_weights,ffi_grid}.rs`, `core/py/src/lib.rs`,
  `core/src/gpu/{ffi,tests}.rs`, `core/src/bin/gridder_gram_bench.rs`,
  `core/examples/{clean_major_cycles,gemclean_sim}.rs`.
* `python/snel/{core_campaign,core_campaign_array,core_compare,core_imaging,core_wgridder,lightcurve,line_image,line_stage,caracal_config}.py`
  and `python/snel/notebook/{__init__,image}.py`.
* `tests/test_{core_weights,core_backends,core_imaging,core_campaign_array,df2c_campaign_gridder,ts_v_lightcurve,g8_gemclean,line_image,line_stage,pipeline_config_576,run_hygiene,config_angles_328,w4_unsupported,w2_commands}.py`.
  The seed-7 reference was `tests/data/core-backends-golden.npz` (weights keys only).
* `examples/{w1_writeback,oracle_wsclean_weights,compare_core_weights,ts_p1_measure,b1_identifiability,clean_certified_export,compare_df2b,gemclean_bench_compare,gemclean_heldout_real,floor_tests,floor3_score,floor4_tests,floor5_tests}.py`.
* Under `research/results/`, `g2-memory-scripts/identity.py`,
  `g3-spectral-scripts/identity.py` and `g4-masks-scripts/{runs,score,id_run}.py`.
* Public 0.7.0 calls only. `snel gemclean` was an unknown dispatcher verb.
  `python -m snel.gemclean -help` and direct command calls worked. Public
  signature queries and function outputs established the Python boundary.
  One early zero-frequency call emitted a warning displaying an installed
  source line automatically. Reading stopped there. Diagnostics were
  suppressed thereafter. No installed file was opened or used as a source.
  No exported document was found to require stopping.
* Round 2 used the local instructions, research index and state, M6 scope,
  this note, line wrapper and test matches, S and its shell commands. The
  three glacier text receipts and per-case outputs are inventoried above.
  No new URLs or external documents were opened.

## For the coordinator

The first-round array probe compared shape, dtype and bytes for archive keys
`weights.{0,1,4,5,7,8,10,11}`. **Eight of eight** matched the 0.7.0 wheel
on these inputs. The first S run completed all 46 commands, 42 successes
and four recorded refusals (nomax, end, gap, fullcube). Temporary MSs and
FITS files were removed by the fixture scope. The first array and sky probes
took 0.33 s and 23.37 s wall time on glacier respectively, using four as the
Rayon limit and one imaging thread. These times identify the fixture runs only.

Round 2 on glacier repeated S in 22.98 s with the same 42 successes and
four refusals. The read-only 3.7 check took 4.43 s. Glacier supplied the
imager outputs. The extra single-output nomax controls used the same
temporary fixture scope. W01–W05 are closed. No further probe is requested.
The earlier 89 rules and the release hold are unchanged.

Hand off this note and the updated `sky_probe.py`. Keep the returned binary
fixtures local. The existing index entry still says “await glacier” in the
export. Suggested replacement for its final sentence at integration is
“Frozen after 46 WSClean 3.7 comparisons, including shared grids and
empty edge channels.” Reconcile private interfaces of absent callers at
integration. No implementation, review, release checks, data campaigns,
branch operation or commit was performed here.

## Amendments from review 3 (2026-12-28), binding

Review 3 (Claude, clean room) gave the verdict "fix first (small)" and wrote the fixes below. They are copied here from
the review without any change of content, by the glacier session, which writes no spec text of its own. Where they
differ from a rule above, they win. The code starts from the spec with these amendments; no further spec review.

**Fix before code**

1. **No gate compares tapered weights with 0.7.0.** G03 compares bits, but only for 19 runs without tapers. G05 compares tapered images with WSClean 3.7 to 1e-5, and G07 has no taper cases. T14 itself says that the exact order of the taper arithmetic is not fixed by the probes. So a writer can change tapered images and still pass. Add a row: run both probe scripts on 0.7.0 and on the new build, on the same platform, and require equal output with all digits. Also require equal bytes of the dirty and PSF images for T0 to T6p. If the taper can't be bit-equal, set a tolerance before the code is written.
2. **The interface for several batches is missing (I13).** GeMClean fills one grid from several batches, finishes it once, applies the taper and looks up factors. The spec describes that, but the names and types are unknown to it. Give the writer declarations only, as for M3.

**Smaller**

- A05: on Linux, long-double division matches the wheel on 4,097 of 4,097 frequencies and plain f64 division on 4,094. So the rule matters on Linux, although the Windows probe could not show it. Run that test on Linux.
- M06 to M09, E02, E03 and E05 describe callers that are already MIT. Mark them "keep as they are", so that the writer doesn't rewrite those files.
- Save the wheel's output of both probe scripts on the branch. Only the WSClean logs are there.
- "No slower than 0.7.0 on nash" is missing from the gate.


**Gate, added by the coordinator (2026-12-28):** the new code is no slower than 0.7.0 on nash beyond the spread of the repeats, frozen before the code. The taper gate of point 1 must cover the taper rules T01 to T14 well, because review 3 did not test them.

The glacier outputs of both wheel probe scripts on Windows are saved as `*-output-glacier-windows.txt`.


## Amendments from code review 1 (2026-12-28), binding

Written by the coordinator from code review 1 (Claude, clean room; `research/results/mit-code-review-m6.md`) and copied here word for word by the glacier session, which writes no spec text of its own. Where it differs from a rule above, it wins.

- T08 (src/weights.rs:322): *for r at most b, apply F((b-r)/d) only where r > |b-d|, otherwise 1. Beyond b the weight stays 0.* It must be > and not >=; check at the exact radius for (b, d) = (256, 288), (256, 384) and (400, 464). Add d larger than b to the taper gate.
- A08 (src/weights.rs:406-408): *if YY is flagged or its data are nonfinite, the result is +0. Otherwise compare the two hands as now.*
- Speed: one thread only. At 4 threads the new code took 1.2 to 2.1 times as long as 0.7.0, and at grid 9832 without a strong rank filter it is slower on one thread as well, cause unknown. Use threads with every bit the same, find the cause at 9832, and time grids of 616, 4916 and 9832.
- P2: a grid with zero width or height gives a clean error where 0.7.0 returns zeros or an internal error. That's fine; write it down.

## 2026-12-29 · Round 4 amendment · `GridOptions::default()`

**D01 · own.** Require `impl Default for GridOptions` in the Rust weighting
interface. The coordinator's integration check found six imager call sites
that rely on the omitted trait, both directly and via `..GridOptions::default()`.
Every field left out of an update retains its default. All earlier rules stand.

Use the following 0.7.0 defaults for the existing grid options. The keys
identify settings by their public names. This export ends at round 2 and
does not contain the reviewed Rust field declaration. Keep the integrated
field layout unchanged. The evidence establishes the values exposed to
callers, without observing a Rust constructor in the wheel.

| Option | Default | Evidence from 0.7.0 |
|---|---|---|
| `padding` | `1.2_f64` | GeMClean `-padding` help and the `padded_size` signature agree. Omitting padding takes 512 to 616 (A01). |
| `super_weight` | `1.0_f64` | `-super-weight` help, `grid_shape` and `imaging_weights` signatures. The probe below returns a 32 by 64 half grid for 64 by 64. |
| `rank_filter_level` | `3.0_f64` | `-weighting-rank-filter` help and the first component of `rank_filter` in I04. S r3 gives WSCIMGWG 3.9375000447 versus 4.0000000447 with filtering disabled (R07). |
| `rank_filter_size` | `16_usize` | `-weighting-rank-filter-size` help and the second component in I04 give 16. The observed offsets below confirm the window. R03 alone would also admit 17. |

The no-option imager context is uniform weighting (R07) with no active
UV taper or cut (S plain, all 43 differences equal 1). For a taper group
carried by the options use the inactive `UvTapers` default. These settings
do not add fields or change the Python mode in I04.

**Rust acceptance test `grid_options_default_values`.** Destructure
`GridOptions::default()` exhaustively, without `..` or ignored fields.
Compare each grid scalar directly with its literal above, using `to_bits()`
on both sides for f64 and exact equality for the window size. Check any
grouped taper settings individually for the inactive values. Repeat with
`GridOptions { rank_filter_level: 1.0, ..GridOptions::default() }`, requiring
only the level to change. This test is specified for the integration tree.

**Reproduction.** With `$py` and the thread limits from Local probes, run

```powershell
& $py -I -B -W ignore -m snel.gemclean -version
& $py -I -B -W ignore -m snel.gemclean -help
& $py -I -B -W ignore .\research\results\mit-spec-m6\grid_defaults_probe.py
```

[The probe](results/mit-spec-m6/grid_defaults_probe.py) checks the public
signatures and moves the fourth uniform sample of weights [1,10,20,10].
At offsets −9, −8, 3, 7, 8 the first factors were 1, .9375, .9375, .9375, 1.
For all five inputs the returned factors and grids matched in shape, dtype
and bytes with the options omitted and with explicit super-weight 1 and
rank (3,16). The probe passed on glacier in 0.36 s. The public scalar
names for super-weight and rank are also in `core/src/ffi_weights.rs`
and `core/py/src/lib.rs`. In addition to the local record above, round 4
consulted the option lines in `docs/cli.md`, `python/snel/mcp_tools.py`
and `tests/test_mcp_pid_and_options.py`. No new external documents were used.

## 2026-12-29 · Round 5 · D01 corrected (from the spec review, binding)

> **D01.** `GridOptions` keeps its three fields. `impl Default for GridOptions` gives `super_weight` 1.0, `rank_filter_level` 3.0 and `rank_filter_size` 16. Padding is not part of it: the command's default of 1.2 stays with the callers of `padded_size`. `GridOptions` holds no taper settings.

This replaces round 4's D01: drop its `padding` row and its sentence on a taper group. The test `grid_options_default_values` checks the three fields.
