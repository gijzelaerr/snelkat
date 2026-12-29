# M25 · Beam holography and the EIDOS comparison control

Issue #300 · specification only · 2026-12-28 · target `snel.beam_holography` in snelkat 0.7.0

**Partial freeze.** The exported main tree still has callers and tests for this unit, including the EIDOS control. The owner removed the module from this export for licence separation. The missing file here is intentional. No numerical bug in the original module has been established. A complete 0.7.0 freeze is blocked at import by missing SciPy. EIDOS and katbeam were also absent. The available observations, caller contracts and open questions are separated below. No reconstruction or acceptance result is claimed.

The comparison target is the observable 0.7.0 API, even where a paper or an intuitive convention differs. Keep the two comparison models and the measured-beam path distinct. A model's disagreement with measured data is not a compatibility failure. Do not replace the EIDOS arm with katbeam, power-only maps, the measured average or a new fit to the fixture.

## Reading the evidence

Each numbered row is one rule. **P** means public, **B** means probe, **O** means own (including requirements imposed by the brief or visible MIT callers, without a 0.7.0 observation), **Q** means pending probe. The last column gives the basis. Public sentences are paraphrased with section or equation locators. A citation key in a row incorporates the linked URL and retrieval date here. B rows name the exact script and observed output. Q rows ask for evidence, they do not specify fallback behaviour.

### Public documents and URL log

All retrievals and attempts were on **2026-12-28**. Page numbers below refer to the author manuscript, not the journal pagination.

- **A** · K. M. B. Asad et al., *Primary beam effects of radio astronomy antennas – II. Modelling the MeerKAT L-band beam*, MNRAS 502, 2970 (2021). [Abstract and v2 bibliographic record](https://arxiv.org/abs/1904.07155). The web index supplied text for the paper at [p. 1](https://arxiv.org/pdf/1904.07155#page=1), [2](https://arxiv.org/pdf/1904.07155#page=2), [8](https://arxiv.org/pdf/1904.07155#page=8), [9](https://arxiv.org/pdf/1904.07155#page=9), [10](https://arxiv.org/pdf/1904.07155#page=10), [11](https://arxiv.org/pdf/1904.07155#page=11), [12](https://arxiv.org/pdf/1904.07155#page=12), [13](https://arxiv.org/pdf/1904.07155#page=13), [14](https://arxiv.org/pdf/1904.07155#page=14), [15](https://arxiv.org/pdf/1904.07155#page=15) and [16](https://arxiv.org/pdf/1904.07155#page=16). Used the indexed article text where cited. Direct opens of [the PDF](https://arxiv.org/pdf/1904.07155), its page 11 fragment, [the .pdf form](https://arxiv.org/pdf/1904.07155.pdf), [v2 PDF](https://arxiv.org/pdf/1904.07155v2) and [the journal DOI](https://doi.org/10.1093/mnras/stab104) failed. No reliance on unverified equation typography beyond what the indexed text shows.
- **Z** · E. W. Weisstein, [Zernike Polynomial, MathWorld](https://mathworld.wolfram.com/ZernikePolynomial.html), equations 1–12 and 21. Used for the textbook real basis.
- Searches were confined to finding the Asad paper on Oxford Academic and arXiv. Unrelated results were not opened or used. No model, remote product or source repository was fetched.

### Local documents and callers read

The brief and `AGENTS.md` set scope. Only the supplied export was consulted for caller evidence. The following key covers full reads and matched lines or excerpts. A test assertion is an expectation, not a record that the test passed.

| Key | File and scope |
| --- | --- |
| H | `tests/test_beam_holography.py`, both NPZ cases, Gaussian product, controls and diagnostics |
| T | `tests/test_b1_pointing_selfcal.py`, product, antenna, spline and raster checks |
| C | `examples/b1_beam_product.py`, native grid, fits, comparison, metadata and report keys |
| D | `python/snel/beam_identifiability.py`, `spline_sample` and `HolographyGradient` |
| S | `python/snel/pointing_selfcal.py`, stack, antenna and raster consumers |
| A1 | `examples/b1_identifiability.py`, native switch, profiles and gradient calls |
| A2 | `examples/b1_baselines.py`, `examples/b1_pointing_selfcal.py` and `examples/b1_survey_rerun.py`, antenna indices, names and amplitudes |
| N | `python/snel/notebook/science.py` and `tests/test_d3_notebooks.py`, plotting calls and comparison labels |
| M | `python/snel/beam_compact.py`, `tools/beam_compact_measure.py`, average and sampled product consumers |
| K | `python/snel/beams.py`, `tests/test_beams.py`, `tests/test_mk1_meerkat.py`, related model and selector checks |
| I | `pyproject.toml` dependency pins, `python/snel/core_cli.py` dependency name, `docs/installation.md` beam extras, `docs/research/index.md` HTTP usage |
| Other matches | `python/snel/mosaic.py` and `examples/gc-mosaic/gc_mosaic.py`, mentions only |

No stopped read or installed source line. File-name-only hits were not read as documents. The brief supplied the issue description. No issue tracker or history was consulted. The only new files are this note and the probe scripts linked below.

## Public reconstruction model

Here AH denotes the astro-holography model, EM the electromagnetic model. The equations describe what the public paper supports. They do not determine the numerical conventions of the released control.

| ID | Rule | Public sentence or equation, paraphrased |
| --- | --- | --- |
| P01 | Use the MeerKAT L-band Zernike model as the EIDOS comparison. | A abstract and p. 13 describe an average of three antennas over a 10° diameter. |
| P02 | Keep AH and EM coefficient sets distinguishable. | A pp. 11, 15 describe the measured and simulated models as separate coefficient products. |
| P03 | Work on a unit disk with radius ρ in [0,1] and azimuth φ modulo 2π. | A p. 8 places the analytic functions on disks. Z following eq. 2 gives the coordinate domain. |
| P04 | Let q be the absolute azimuthal order. Valid integer pairs have n ≥ q ≥ 0 and n−q even. | A Appendix A gives the permissible orders. Z eq. 2 assigns zero to odd n−q. |
| P05 | For a valid pair take $R_n^q(\rho)=\sum_{s=0}^{(n-q)/2}(-1)^s(n-s)!\rho^{n-2s}/[s!((n+q)/2-s)!((n-q)/2-s)!]$. | A p. 16 eq. A2 and Z eq. 2 define the radial polynomial. |
| P06 | The radial factor is one at the rim. Low-order checks are 1, ρ, 2ρ²−1, ρ² for (0,0), (1,1), (2,0), (2,2). | A p. 16 after A2 fixes the rim value. Z eqs. 7–10 supply the examples. |
| P07 | In a real basis the two branches multiply the radial factor by cos(qφ) and sin(qφ). At q=0 only the cosine contributes. | Z eqs. 1, 3, 4 assign positive m to cosine and negative m to sine using the positive magnitude in the argument. |
| P08 | Treat the two voltage components as real expansions with complex weights combined per mode. | A p. 9 describes separate real and imaginary fits using real polynomials. A1 on p. 16 instead writes the mathematical complex basis $R_n^q e^{im\phi}$. |
| P09 | Synthesis at a frequency is a weighted sum of the retained basis images for each Jones element, $E_{ab}=\sum_j C_{ab,j} Z_j$. | A p. 8 eq. 4 reconstructs from selected coefficients. Eq. 3 is the inverse problem of fitting them. |
| P10 | A rank in the list of dominant coefficients is distinct from a polynomial index. | A pp. 8–9 order the selected terms by strength. The 1070 MHz example selects 15 out of 300 modes. |
| P11 | The paper's broadband compression uses 20 dominant spatial coefficients. | A p. 11 distinguishes the full band from the one-frequency illustration. |
| P12 | The paper's interpolation grid is 900 + 0.1t MHz for t=0…7700. | A p. 11 describes linear interpolation onto 7701 channels, filling AH gaps from clean channels first. |
| P13 | The spectral transform in the paper is orthonormal DCT-II, with cosine argument πk(2t+1)/(2N) and scale 1/√N for k=0, √(2/N) otherwise. | A p. 11 eq. 5 and the adjacent definition of w give the weights. |
| P14 | The reported spectral truncation keeps 40 DCT terms for AH and 30 for EM. | A p. 11 reports different counts because the noise differs. |
| P15 | Where spectral reconstruction is needed the paper calls for inverse DCT, type III. | A p. 11 text preceding eq. 6 describes the inverse. Its indexed formula has an ambiguous DC term and index order. See Q13. |
| P16 | Do not introduce a new frequency-dependent pointing displacement on the strength of the paper. | A p. 15 says squint was removed while the beam-width variation remains in the fitted coefficients. |

The following are mathematical consequences and test design choices. They have no claim to be observations of EIDOS.

| ID | Rule | Basis |
| --- | --- | --- |
| O01 | For the unscaled real basis, the two order-one probes are u and v, with u=ρ cos φ, v=ρ sin φ. Test them separately at (0.3,−0.4) and the two axial reflections. At the origin all q>0 vanish and the q=0 value is (−1)^(n/2). | Own, by P05–P07. This tests sign, axis exchange and the polar singularity. |
| O02 | For coefficients in the P13 convention the mathematical inverse is $C_t=d_0/\sqrt N+\sqrt{2/N}\sum_{k=1}^{N-1}d_k\cos[\pi k(2t+1)/(2N)]$, with absent frequencies set to zero at their actual indices. | Own, transpose of P13. Check a constant and a single nonzero k before assuming any stored representation uses this convention. |
| O03 | A gate comparison must use the same legally accessible model data on both sides. Do not derive model files from the inspected installation or use a refit to emulate missing coefficients. | Own, source boundary. The paper alone gives neither the numerical tables nor their index mapping. |

## Black-box receipts

Run from the root of the export, on glacier, Windows. Use the approved interpreter only. Scripts catch errors by type and message. The command discards stderr as additional protection against tracebacks. A failed import is a failed probe, even if some input checks precede it. No packages installed, no data jobs, no model downloads, no builds or host lock.

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$python = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
foreach ($name in 'surface','bands','archive','profiles','product','controls') {
    & $python -I -B -W ignore ".\research\results\mit-spec-m25\$name.py" 2>$null
    Write-Output "$name exit $LASTEXITCODE"
}
```

- [surface.py](results/mit-spec-m25/surface.py) reported `python 3.12.12`, `snelkat 0.7.0` and `numpy 2.5.5`. For scipy, katbeam, eidos, pytest and requests it reported `PackageNotFoundError No package metadata was found for …`. The module import ended with `ModuleNotFoundError No module named 'scipy'`, exit 1. A separate guarded pytest import gave `ModuleNotFoundError No module named 'pytest'`. I lists `katbeam==0.1` and `eidos==1.1.2` as beam extras and `scipy>=1.12` under pointing. These pins are targets, not installed versions.
- [bands.py](results/mit-spec-m25/bands.py) completed, exit 0. These are observations of the separate **0.7.0 public selector** `snel.meerkat.katbeam_model`. They constrain the compatible selection behaviour. They do not establish the wrapper signature or its evaluation limits. Pairs below are MHz multiplied by 10⁶ on input.
- [archive.py](results/mit-spec-m25/archive.py) measured the **input** using public NumPy and ZIP interfaces, then failed to import the target, exit 1. B08–B10 below describe only those fixture facts.
- [profiles.py](results/mit-spec-m25/profiles.py), [product.py](results/mit-spec-m25/product.py) and [controls.py](results/mit-spec-m25/controls.py) each exited 1 on the same SciPy import. No product was materialised in this run. No class construction, beam sampling, fit, reader or EIDOS execution has been observed. There are **zero completed target-module probes**.

| ID | Observed constraint | Script and output excerpt |
| --- | --- | --- |
| B01 | Selector default and explicit L select the same model. | bands.py · `('explicit', None) MKAT-AA-L-JIM-2020`, `('explicit', 'L') MKAT-AA-L-JIM-2020` |
| B02 | Explicit UHF wins even when passed L frequencies. | bands.py · `('explicit', 'UHF') MKAT-AA-UHF-JIM-2020`, `override MKAT-AA-UHF-JIM-2020` at [900,1650] |
| B03 | The overlap selects L. | bands.py · `(900, 1000) MKAT-AA-L-JIM-2020`, `(850, 1000) MKAT-AA-UHF-JIM-2020` |
| B04 | Channel selection includes the sampled UHF and L endpoints. Preserve the selector's edge tolerance by using its public contract. | bands.py · (544,1088), (543.999,1088), (580,1080), (1050,550) all gave `MKAT-AA-UHF-JIM-2020`. (856,1712) and (856,1712.001) gave `MKAT-AA-L-JIM-2020`. |
| B05 | Recognised S fails as unsupported. | bands.py · S, (1750,3400) and (1750,3500) gave `ValueError no katbeam model covers MeerKAT S band (1750-3500 MHz)` followed by the L/UHF alternatives. |
| B06 | Band spelling is case-sensitive. | bands.py · X, l, uhf and empty string gave `ValueError band must be one of UHF, L, S, not …` with the repr of the bad input. |
| B07 | Empty or incompatible channels fail. | bands.py · `(600, 1300) ValueError no katbeam model for channels at 600.0-1300.0 MHz: not inside one MeerKAT band`. (100,400) gives the same category. Empty begins `ValueError no katbeam model for no channels`. |
| B08 | The seeded H archive contains a stored C-order complex64 NPY v1 member with a 128-byte NPY header, exclusive of ZIP framing. | archive.py · `stored 31521`, `('beam.npy', 0, 0, 30848)`, `version (1, 0)`, `array ((4, 3, 5, 8, 8), False, dtype('complex64')) 128` |
| B09 | The two following ZIP members in the stored input are numeric frequencies and antenna byte strings. | archive.py · `('freq_MHz.npy', 30906, 0, 168)` and `('antnames.npy', 31136, 0, 131)`, tuples are name, local header offset, method and uncompressed size. |
| B10 | The map selection probes refer to distinct planes. | archive.py · first complex64 sample by (pol,ant,channel), rounded for display. (0,0,0) `2.040919-0.8738108j`, (2,1,3) `-0.40711838-0.07796919j`, (3,2,4) `-1.0098628-0.3988869j`, (1,2,1) `0.78109354+1.3347778j`. |

## Interface required by the exported callers

These are minimum call forms. Arguments in positional examples denote roles, not verified keyword names. Keyword spellings shown with `=` are used by callers. The shape prefix `S` below is the common shape of x and y, in particular a 1-D batch or a 2-D image. Suffixes are in NumPy axis order. A frequency argument is scalar Hz unless explicitly labelled MHz.

### Archive and product

| ID | Rule | Basis |
| --- | --- | --- |
| O04 | Export `file_reader(path)` accepting a pathlib path. Its result must pass unchanged to `npz_members`, `read_member` and `read_maps`. | Own · H, stored NPZ |
| O05 | `npz_members(read)` returns a name-indexed mapping with the `.npy` suffix intact. The value for `beam.npy` is mapping-like with integer `method` 0 and tuple `shape` (4,3,5,8,8) on H. | Own · H, B08 |
| O06 | `read_member(read, entry)` returns the numeric array with its original shape and values. The H `freq_MHz.npy` gives [0.,1.,2.,3.,4.]. | Own · H |
| O07 | Listing `names.npy` with object dtype succeeds. Reading its data raises ValueError. Do not unpickle it. | Own · H, object array containing "a" and None |
| O08 | `map_offset(entry, pol, ant, chan)` must raise IndexError at (4,0,0) for four polarisations. | Own · H |
| O09 | For an ordinary stored C-order cube [P,A,F,Y,X], the start of the plane relative to the **array payload** is `((pol*A+ant)*F+chan)*Y*X*itemsize` bytes. The payload follows both ZIP and NPY headers. | Own · H and B08. Absolute return convention still Q03. |
| O10 | `read_maps(read, entry, pol, ant, chan, count)` returns [count,Y,X] including the count=1 axis. Preserve the complex samples, x fastest. | Own · H checks full array equality for the first three B10 triples at count 1 and (1,2,1) at count 3. |
| O11 | Expose `fetch_product` and keep the local product consumable offline by path. | Own · C, M, I. Fetch call details are Q05–Q06. |
| O12 | `array_average_native.npy` represents [4,F,Y,X], all native channels. `beam.average[:,ch]` gives one plane per polarisation. | Own · C, H, M |
| O13 | `antennas_sampled.npy` represents [4,A_sample,F_sample,Y,X]. `beam.sampled[:,i,k]` uses positions in the two manifest lists, distinct from the original antenna and channel numbers. | Own · C, H, M |
| O14 | `small.npz` supplies `pols`, `antnames`, `freq_MHz`, `margin_deg`. Accept byte strings HH, HV, VH, VV in that order and m000, m001, array_average. | Own · H, T |
| O15 | Read `manifest.json` with just `channels_sampled` and `antennas_sampled` present. For the two products they are [0,2,5] and [0,1]. | Own · H, T |
| O16 | A fetched product for C additionally supplies manifest `url`, `size`, `last_modified` and `etag`. Preserve the report's file entries ending in `.npy`, `_sha256` and `_bytes` where generated. | Own · C, product report |
| O17 | Expose `sha256_file(path)` for the metrics file and JSON-compatible `LICENCE` and `CITATION` values. | Own · C |
| O18 | Export integer `NPIX` and `CENTRE_INDEX` and angular spacing `PIXEL_DEG`. H and T construct the coordinate axis as `(arange(NPIX)−CENTRE_INDEX)*PIXEL_DEG`. | Own · H, T, S |
| O19 | Export `ARRAY_AVERAGE` as an index usable in the external metrics arrays. Keep it distinct in the contract from the string selector `"array_average"`. | Own · C uses both, and separately tests 0,1,2,3. |
| O20 | Export a two-value `COMPARISON_BAND_HZ`. C selects product channels with both limits included, then drops channel index 0 and applies the requested stride in the caller. | Own · C |

### Measured Jones beam

| ID | Rule | Basis |
| --- | --- | --- |
| O21 | Accept `HolographyBeam(product_dir)` with a pathlib path or string and support `flip=1`, `flip=-1` and `native_average=True/False`. | Own · H, C, N, A1 |
| O22 | Expose `antnames` as decoded names supporting `.index(name)`, `sampled_antennas` supporting `.index(index)`, and `product_channels` usable with list and NumPy indexing. | Own · C, A2 |
| O23 | Expose `margin_deg` in degrees, `freq_hz` as a vector of native MHz values multiplied by 10⁶, and `flip` as a numeric sign. | Own · H, M, S, C |
| O24 | For `pixel_coordinates(x,y)` return (rows,cols) in pixel units. At grid nodes x=margin[col] and y=flip×margin[row]. Increasing x advances the column. Increasing y advances the row for flip=+1. | Own · C, D, H |
| O25 | `_maps(ant,ch)` is a required caller interface, where ch is the original channel number. Present [2,2,Y,X] with axes [[HH,HV],[VH,VV]], suitable for separate real and imaginary filtering. | Own · S stack order, C, T |
| O26 | `_prefilter(real_maps)` must produce per-plane real cubic B-spline coefficients preserving shape and Jones ordering. Imaginary components are passed separately. | Own · S, T. T's independent interior reference uses `ndimage.spline_filter(order=3)` plane by plane. Edge handling is Q09. |
| O27 | `_coefficients(ant,ch)` returns a pair (real,imag) of those coefficient planes. D samples both directly at order 3, with no second prefilter. | Own · D, S |
| O28 | Interior spatial interpolation must agree with the separable four-tap cubic B-spline in each coordinate. For distance d in absolute pixels the weight is (4−6d²+3d³)/6 below 1, (2−d)³/6 from 1 to 2, zero beyond. | Own · D, S, T interior interpolation contract |
| O29 | `bracket(ant,f)` returns low and high native **indices** and a dimensionless upper weight. Between distinct nodes a and b the weight is (f−freq[a])/(freq[b]−freq[a]). | Own · D, S and H's midpoint check. Ties still Q08. |
| O30 | The default array-average path uses the native grid. At 1015 MHz the H raw result must be the half sum of channels 1 and 2, rtol 1e−6 and atol 1e−7. | Own · H |
| O31 | Antenna indices refer to sampled antennas and their knots are the product channels. At 1020 MHz the H antenna 1 raw beam equals 1.01 times average channel 2 to rtol 1e−5. | Own · H. The T raster also depends on bracketing antenna 1 at 1011 and 1030 MHz. |
| O32 | `raw_jones(ant,x,y,f)` returns complex voltage matrices with shape S+[2,2]. Interpolate the complex voltages before computing power. | Own · H, D, T |
| O33 | At H channel 2, x=margin[60:70], y=margin[50:60], the output HH vector matches the diagonal of `average[0,2,50:60,60:70]` to rtol 1e−6. | Own · H, catches transpose and off-by-one errors |
| O34 | `stokes_i(J)` is one half the sum of squared complex magnitudes over the final two Jones axes. Preserve the other axes. The identity gives one. | Own · H, M, S, C |
| O35 | `norm(ant,f)` is a scalar voltage scale. For finite nonzero on-axis response use the square root of Stokes I of the raw Jones matrix at (0,0) at the requested frequency. | Own · D divides every component by one scale, S and T give the centre reference. |
| O36 | `jones(ant,x,y,f)` returns raw voltage divided by that common norm. Keep the phase and the two cross terms. | Own · D, T. Separate normalisation of the two diagonals would lose the H amplitude ratio. |
| O37 | `power_i(ant,x,y,f)` returns Stokes I of the normalised Jones matrices with shape S. For H average channel 3 the centre is one to rtol 1e−12. | Own · C, N, H |
| O38 | On H, requesting average `raw_jones` at x=[4.5], y=[0], f=1 GHz raises ValueError. | Own · H |
| O39 | On H, requesting average `raw_jones` at f=2 GHz and otherwise valid coordinates raises ValueError. | Own · H |
| O40 | Retain enough information to let S form native average plus an interpolated antenna-minus-average difference. This separate **caller** calculation is tested at 1025 MHz with delta weights 5/6 and 1/6 on channels 2 and 5. | Own · T, S. This does not establish that the direct antenna sampler uses that combination. |
| O41 | Preserve the derivative contract in D. Convert column derivative to x by dividing by pixel spacing, row derivative to y by multiplying by flip and dividing by spacing. Both share the same voltage norm as the response. | Own · D. Derivatives are computed by the caller. |

### Controls and diagnostics

| ID | Rule | Basis |
| --- | --- | --- |
| O42 | Keep `KatBeam()`, `KatBeam("UHF")` and `KatBeam(chan_freq=[…])`. Expose `model.name` and `band_hz`. | Own · H, C, N |
| O43 | Default to MKAT-AA-L-JIM-2020, including channels [900,1000] MHz. [580,1080] MHz chooses MKAT-AA-UHF-JIM-2020. `KatBeam("S")` raises ValueError containing `no katbeam model covers MeerKAT S band`. | Own · H, consistent with B01–B05 |
| O44 | The UHF evaluation interval is (550e6,1050e6) Hz inclusive. At 1284 MHz `jones` raises ValueError matching `MKAT-AA-UHF-JIM-2020 covers 550-1050`. The default L control raises ValueError at 1700 MHz. | Own · H. Channel selection in B04 and valid evaluation frequencies differ. |
| O45 | Keep KatBeam's caller-visible `_raw(ant,x,y,f)`. On H UHF the diagonals equal JimBeam HH and VV respectively at x,y in degrees and f/10⁶ in MHz. | Own · H compares full arrays at 550,700,816,1050 MHz on x=[0,.3,−.7,1.1], y=[0,−.4,.2,.9]. |
| O46 | `KatBeam.jones` is diagonal, with both off-diagonals zero. `power_i` at (0,0) is one at 1284 MHz. | Own · H |
| O47 | Keep `EidosBeam(npix=128)` and `EidosBeam(flip=sign)` on the public module. The example's default comparison includes EIDOS and accepts an explicit skip in the caller. | Own · H and C. No inference about the default pixel count. |
| O48 | Both controls accept `jones(ant,x,y,f)` and `power_i(ant,x,y,f)` with selectors 0 and `"array_average"` on the fixture and comparison paths. Return Jones matrices and powers compatible with O32 and O37. | Own · H, C, N |
| O49 | EIDOS with npix=128 has normalised centre power one at 1284 MHz. Its fitted major FWHM agrees with katbeam to 5% relative on `grid(1.5,PIXEL_DEG)`. | Own · H. A smoke check, insufficient for the numerical gate. |
| O50 | `grid(half,step)` supplies two same-shaped angular images x and y, x varying along columns and y along rows. Callers require steps `PIXEL_DEG`, half that, 0.02, 0.03 and 0.25 degrees. | Own · H, C, N, A1. Endpoint details Q18. |
| O51 | `gradient_magnitude(power,step_deg)` supplies a same-grid magnitude of the two spatial derivatives in power per degree. The 30 arcsec factor is applied externally. | Own · C, N |
| O52 | `fit_main_lobe(power,x,y)` returns a mapping with `x0_deg`, `y0_deg`, `fwhm_major_deg` and `fwhm_minor_deg` for Stokes I or individual co-polar power maps. FWHM is a full power width in degrees. | Own · H, C |
| O53 | For H channel 0 and `grid(1.5,PIXEL_DEG/2)` fitted centre is (0.05,−0.1×flip) degrees within 0.002° on each axis, and major FWHM is 1° within 0.5% relative. | Own · H, both signs |
| O54 | `radial_profile(power,x,y)` returns (radius,profile). Support `step_deg=` and `rmax_deg=` independently and together. C uses half a pixel and 3.5°, A1 sets 2.4° as the maximum. | Own · C, A1 |
| O55 | `lobe_radii(radius,profile)` returns a mapping including `r_half_power_deg`, `r_first_null_deg`, `r_second_null_deg` and `first_sidelobe_level`. | Own · H, C. C catches IndexError and ValueError on comparison profiles. |
| O56 | For 3001 uniformly spaced radii 0…3 and squared normalised sinc, half power is 0.4429±0.001°, nulls at 1° and 2° within 0.002° each, first sidelobe 0.0472±0.001 in linear power. | Own · H |

## Reproducible fixture and acceptance contract

All coordinates are in degrees in the antenna frame. No noise is added to the Gaussian products. Only the NPZ archive uses randomness.

| ID | Rule | Basis |
| --- | --- | --- |
| O57 | Build H and T with the 0.7.0 constants from Q02. Set m[i]=(i−CENTRE_INDEX)×PIXEL_DEG. Use x=m[col], y=m[row], six native frequencies 1000+10c MHz, c=0…5. Store maps as complex64 in O12–O15 layout. | Own · H, T, product.py `fixture` |
| O58 | For H use $v=\exp[-2\ln(2)((x-0.05)^2+(y+0.1)^2)/(1+0.1c)^2]$. Average planes are v, 0.01iv, 0, 0.9v. Antenna 0 takes the sampled average, antenna 1 scales those stored planes by 1.01. | Own · H |
| O59 | For T use the same Gaussian form centred at (a,b) with width w(1+0.05c). Planes are sv, 0.01iv(x−a), 0, 0.95v. Tuples (a,b,w,s) for average, antenna 0, antenna 1 are (.02,−.03,1,1), (.05,−.01,1.02,1), (−.03,.04,.98,1.01). | Own · T |
| O60 | For archive H seed NumPy default_rng(3), draw standard normal real then imaginary cubes of shape (4,3,5,8,8), combine and cast to complex64. Save uncompressed with the two B09 members, antenna names a,b,c as bytes. | Own · H, archive.py |
| O61 | On H and T compare raw Jones, normalised Jones and power over `grid(1.5,PIXEL_DEG/2)` for average, 0 and 1 at 1000,1010,1011,1015,1020,1025,1030,1040,1050 MHz. Include both flip signs and nominal and reduced average sampling as separate arms. | Own · brief, H, T, A1. product.py covers default, flip −1 and native_average=False separately. |
| O62 | For EIDOS compare npix 128 at flip ±1 and the default at +1. Use `grid(1.5,PIXEL_DEG)` at 1284 MHz and `grid(3.5,PIXEL_DEG)` at 1000,1015,1050,1284 MHz. Include selector 0 on the first and array_average on the second. Compare the full Jones matrix, including cross terms, and power. | Own · brief, H, C, controls.py |
| O63 | Also exercise L katbeam on the same grids, UHF on the first grid at 816 MHz, and the H raw diagonal checks. Preserve existing tests' stricter exact or relative checks wherever specified. | Own · H |
| O64 | **Pass** only if shapes and coordinate grids match, all valid samples are finite and each array's maximum absolute elementwise error is ≤10⁻⁶ against 0.7.0. For complex elements use complex modulus, no relative allowance, averaging, post-fit scale, rephasing or axis search at acceptance time. | Own · brief, explicit norm chosen here. Also require matching errors on invalid calls. |
| O65 | Where EIDOS is available compare its independent public reconstruction on the identical grid and in the same polarisation and normalisation convention to the same absolute tolerance. Record results separately against each oracle. | Own · brief. If the oracles disagree, preserve 0.7.0, record both discrepancies and leave the joint gate unresolved. |
| O66 | For each arm record versions, options, shape, dtype, max error, argument of maximum (channel, pixel, Jones indices), both values there, finiteness and outcome. A missing dependency, exception on a valid arm, or skipped arm is never a pass. | Own · gate reproducibility |

**Probe operating notes.** In a later authorised fixture run, the --temporary-fixtures flag on archive.py adds file-backed checks using the original reader on the synthetic H cube. On the product probe, `product.py --temporary-fixtures` builds the two synthetic products and one-change validation variants in temporary directories under the script folder and cleans them up. Neither temporary option was used in this export. The default invocation tests the caller-visible filter only once import works. For full comparisons add `--full` to the temporary fixture command and to `controls.py`. The grid records are in C order. Each pixel line has four (real,imaginary) pairs in HH, HV, VH, VV order for raw then four pairs for normalised Jones on H/T, or just four normalised pairs for the controls, then one power. Use the same grid arrays as the reference and check the grid function separately. Compare the full streams numerically. Printed summaries and selected samples cannot certify the tolerance. Retain only compact comparison receipts.

## Pending probe register

All entries here are **pending probe**. Start by restoring the missing dependencies in the coordinator's authorised environment, with the target pinned. Keep the same import isolation and source suppression. The named probes are starting points, not evidence until outputs are attached. Some cases explicitly require a follow-up stimulus after the public signatures are known.

| ID | Rule to settle | Required black-box observation |
| --- | --- | --- |
| Q01 | Full export inventory, signatures, defaults, keyword-only parameters, classes, inherited methods and any extra public functions. | surface.py after import. Record every public signature as printed, including functions with no current MIT caller. Verify failures with optional controls unavailable separately. |
| Q02 | Exact constants, including grid size and spacing, zero pixel, average index, comparison band, product provenance and any other public constants. | surface.py. Record exact values and types, including any band-specific options. H's slices and C's report cannot determine them. |
| Q03 | Byte-reader convention, full entry schema, file size handling, offset base, zero count and bounds. | archive.py. Compare (1,2) on the file reader to the two possible range conventions. Confirm its call protocol before interpreting logged ranges. Check first/last planes, one-past and negative indices, and crossing a channel block. |
| Q04 | Unsupported, malformed and unusual archive behaviour. | archive.py. Record big-endian, Fortran, compressed, object, empty and truncated outcomes. Extend using synthetic stored ZIP64, non-array and truncated payloads where supported, and record exception types and messages. |
| Q05 | Complete fetch and any HTTP reader interface. | After Q01, have glacier provide an authorised local fixture endpoint. Record requested byte ranges, partial/short replies, missing length, ignored ranges, retries, timestamps, ETag and error handling. Do not contact the remote release. |
| Q06 | How product channels and antennas are chosen and written, overwrite, reuse, interruption and integrity checks. | Use that same offline endpoint with asymmetric per-index cube values and small metadata. Compare default and explicit selections, duplicate and out-of-range selectors, repeat fetch and interrupted fetch. Capture output names, shapes, manifest fields, hashes, return type and errors. |
| Q07 | Product validation and selector dispatch. | product.py. Resolve average string versus numeric sentinel, names, None, out-of-range, negative and missing antennas, invalid flip, missing or reordered polarisations, mismatched metadata, sparse lists and optional files. Perturb one input at a time after the nominal fixtures work. |
| Q08 | Exact channel ties, endpoints and non-native policy. | product.py. Record all bracket triples for average and antennas in default and reduced modes, including 1000, 1010, 1020, 1050, just outside and NaN. Add exact ties and uneven frequency gaps to distinguish nearest from linear. |
| Q09 | Spatial filtering and borders. | product.py. Compare centre and corner impulses to independent cubic spline values, note coefficient dtype, range cut, margin inclusivity, exterior error, flipping and padding. Check whether filtering spatial axes affects any other Jones plane. |
| Q10 | Input broadcasting, dtype, frequency arrays, zero or invalid centre and nonfinite coordinates. | product.py and controls.py. Test scalar, singleton, empty, mismatched vector and broadcast grid. Repeat H with all centre planes zero or one component NaN. Record which errors occur at construction and which at evaluation. |
| Q11 | katbeam wrapper model choices, exact L evaluation band, units, signs, raw layout and normalisation. | surface.py and controls.py with katbeam 0.1. Match both diagonal amplitudes and the phase/sign off-axis. Test each `band_hz` endpoint and the adjacent floats. Verify accepted arguments against B01–B07 and absent-extra behaviour. |
| Q12 | EIDOS data origin, version and model choice. | With EIDOS installed, record public reconstruction entry points, supported model labels, input units, and returned structures only. Compare AH and EM via their public interface at 1000,1284,1650 MHz to the wrapper. Use no installed data files as source material. |
| Q13 | EIDOS spectral representation and sampling. | Determine whether the public API supplies spatial weights directly or requires spectral reconstruction. Probe 900, 1670, adjacent floats, 1284, 1284.049, 1284.05, 1284.051 and 1284.1 MHz. Compare complex samples to both neighbouring nodes, their linear mixture and the public reconstruction. Check DC scale and sparse indices only via supported test inputs. |
| Q14 | Zernike index to (n,q,branch), sign, scale and truncation. | Where a public coefficient input exists use isolated piston, x, y, defocus, both astigmatisms and a higher mode. Record centre, axes and oblique samples at several radii, swap real/imaginary weights and compare P05–P08. Otherwise compare complete model outputs on asymmetric grids and leave non-identifiable internals open. |
| Q15 | Native spatial coordinates and boundary mask of the EIDOS control. | controls.py and matched direct calls. Compare odd/even npix, origin and half-pixel offsets, actual angular span, row/column order, signs, flip ±1, ±5° on axes, points just inside and outside the circle and square corners. Determine sampling/interpolation by comparing nodes and subpixels at two resolutions. |
| Q16 | EIDOS Jones ordering, cross terms, handedness and on-axis normalisation. | Compare all four complex entries at origin, (.3,−.4), (−.7,.2), (1.1,.9) and reflections using matched controls and direct EIDOS. Test antenna invariance, complex conjugation, common scalar versus per-hand scaling and zero response. Do not infer off-diagonals from P01 or a power fit. |
| Q17 | EIDOS error behaviour and repeatability. | controls.py plus calls with invalid npix, flip, out-of-band and nonfinite input. Repeat f₁,f₂,f₁ and change npix and flip between instances. Record output or failure and whether a second call changes the result. |
| Q18 | Grid rounding, shape, axis orientation and invalid input. | profiles.py. Compare step 0.4, 0.47 and 0.39 for half-width 1 and try zero/negative cases. |
| Q19 | Power reduction axes and gradient finite differences. | profiles.py. Resolve non-2×2, complex64 and NaN Stokes inputs. Use quadratic grid samples to separate one-sided edge orders, dimensions 1–4 and zero spacing. |
| Q20 | Profile bins, empty bins, reduction and defaults. | profiles.py. Half-bin ties, exact upper edge, nonintegral rmax/step, NaN and a 2-D grid distinguish rounding, representative radius and cutoff. Add defaults from Q01. |
| Q21 | Half-power crossing, extrema search and failure mode. | profiles.py. Compare sinc² to short piecewise profiles, scaling, exact half, plateaux, premature minima, missing nulls, missing half power, NaN and empty input. Record every returned key. |
| Q22 | Fit objective, included region, orientation convention, output keys and degeneracy. | profiles.py. Compare rotated ellipses, weak wings, baseline offset, signed and constant planes, NaN, tiny samples and flattened inputs. Refine truncation around any observed threshold. Check scaling before inferring fixed versus relative cuts. |
| Q23 | Actual acceptance. | Run O57–O66 with 0.7.0 and the later candidate, plus direct EIDOS where available. Run the H tests and T product-dependent tests with skipped dependencies listed. Record maximum errors and deviations in full. |

## Discrepancies and faults for a later fix

- **Public basis convention.** A p. 16 presents the complex angular form. A p. 9 describes the real functions used to model each voltage component. These are different ways to span the space. The coefficients cannot be transferred between them without checking their convention. Q14 must determine the convention of the actual coefficient set.
- **Spectral DC.** The indexed text of A eq. 6 appears to include k=0 both separately and in the sum, with a scale different from the transpose of eq. 5. The direct PDF could not be verified. Treat this as a transcription or notation question. No fault in either package is established.
- **Cross terms.** A p. 9 describes omitting noisy cross terms from the final model, while pp. 12–15 also discuss errors for off-diagonal terms. The present wrapper's numerical choice is unknown. Keep Q16 open. The measured H and T products explicitly have nonzero HV.
- **Fit threshold.** A p. 13 describes a Gaussian fit where beam amplitude exceeds 0.01. H and C pass power into `fit_main_lobe`. Do not silently apply the paper's cut to those inputs. Resolve Q22.
- **Dependency check.** The pinned 0.7.0 environment was unable to import the module without SciPy. The exported extras put SciPy under pointing. Check the intended optional-dependency contract separately. This run did not test installation with all extras or establish a packaging defect.
- **Later fixes.** No 0.7.0 numerical discrepancy could be measured. If either oracle disagrees with the public description, attach the two observations, retain present behaviour in this unit and refer the discrepancy for a separate decision. No fix or change to defaults is authorised by this note.

## For the coordinator

The provisional register has 16 public, 10 probe (7 selector and 3 input-only), 66 own and 23 pending rows. The unit is **not ready for implementation from this note alone**. A fresh, source-isolated spec run needs a working import before it can close the interface register. Obtain the matching optional dependencies on glacier, run the six scripts, confirm signatures before interpreting the assumed byte reader or control keywords, and complete the remaining stimuli in Q01–Q22. The direct EIDOS probes require the installed public interface and matching model data. Do not infer a numerical reconstruction from the paper alone. Q23 is a later implementation gate.

No branch, commit, issue change, index edit or source audit change in the export. When integrating, add the index entry and account for the new probe files in the licence audit. No pipeline timing, speed, bit-identity, scientific or release claim.
