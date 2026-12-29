# M25 · Beam holography and the EIDOS comparison control

Issue #300 · specification only · 2026-12-29 · second pass · target `snel.beam_holography` in snelkat 0.7.0

**Scope.** The owner requested a full rewrite for licence separation. The supplied export of main retains the consumers and tests and intentionally omits their implementation. The first probe environment lacked SciPy, katbeam and EIDOS. The replacement environment loads the target. This note specifies behaviour only. No implementation, numerical fix, performance claim or acceptance result is included.

**Evidence limits.** The range and file observations use real 0.7.0 calls and HTTP messages over in-memory streams. The live run on 127.0.0.1 succeeded on Windows and Linux. Review 5 supplies the EIDOS reconstruction rules. Direct EIDOS image generation failed in this environment. Q23 requires a successful comparison to both oracles on the finished code.

The comparison target is the observable 0.7.0 API, even where a paper or an intuitive convention differs. Keep the two comparison models and the measured-beam path distinct. A model's disagreement with measured data is not a compatibility failure. Do not replace the EIDOS arm with katbeam, power-only maps, the measured average or a new fit to the fixture.

## Reading the evidence

Each numbered row counts once. **P** is a public reference, **B** a black-box observation (including explicitly attributed review 5 measurements), **O** a caller requirement, mathematical consequence or test design, and **Q** an outstanding gate. Caller requirements keep their original IDs even when a new observation corroborates them. The historical Q numbers in headings locate the first-pass questions. B rows take precedence for details of 0.7.0. All review 5 amendments are incorporated below. Public citations use the URL and date in the following log.

### Public documents and URL log

The first pass made all retrievals and attempts on **2026-12-28**. Page numbers below refer to the author manuscript, not the journal pagination.

- **A** · K. M. B. Asad et al., *Primary beam effects of radio astronomy antennas – II. Modelling the MeerKAT L-band beam*, MNRAS 502, 2970 (2021). [Abstract and v2 bibliographic record](https://arxiv.org/abs/1904.07155). The web index supplied text for the paper at [p. 1](https://arxiv.org/pdf/1904.07155#page=1), [2](https://arxiv.org/pdf/1904.07155#page=2), [8](https://arxiv.org/pdf/1904.07155#page=8), [9](https://arxiv.org/pdf/1904.07155#page=9), [10](https://arxiv.org/pdf/1904.07155#page=10), [11](https://arxiv.org/pdf/1904.07155#page=11), [12](https://arxiv.org/pdf/1904.07155#page=12), [13](https://arxiv.org/pdf/1904.07155#page=13), [14](https://arxiv.org/pdf/1904.07155#page=14), [15](https://arxiv.org/pdf/1904.07155#page=15) and [16](https://arxiv.org/pdf/1904.07155#page=16). Used the indexed article text where cited. Direct opens of [the PDF](https://arxiv.org/pdf/1904.07155), its page 11 fragment, [the .pdf form](https://arxiv.org/pdf/1904.07155.pdf), [v2 PDF](https://arxiv.org/pdf/1904.07155v2) and [the journal DOI](https://doi.org/10.1093/mnras/stab104) failed. No reliance on unverified equation typography beyond what the indexed text shows.
- **Z** · E. W. Weisstein, [Zernike Polynomial, MathWorld](https://mathworld.wolfram.com/ZernikePolynomial.html), equations 1–12 and 21. Used for the textbook real basis.
- Searches were confined to finding the Asad paper on Oxford Academic and arXiv. Unrelated results were not opened or used. No model, remote product or source repository was fetched.

### Local documents and callers read

The brief and `AGENTS.md` set scope. Only the supplied export was consulted for caller evidence. The first pass supplied the caller inventory. This pass used the instructions, note, probes and golden fixture in the export and the approved black boxes. The following key covers full reads and matched lines or excerpts. A test assertion is an expectation, not a record that the test passed.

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

Neither pass encountered a file requiring a stopped read or an installed source line. File-name-only hits were not read as documents. The brief supplied the issue description. No issue tracker or history was consulted. The only deliverables are this note and the probe scripts linked below.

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
| P15 | Where spectral reconstruction is needed the paper calls for inverse DCT, type III. | A p. 11 text preceding eq. 6 describes the inverse. Its indexed formula has an ambiguous DC term and index order. See B40. |
| P16 | Do not introduce a new frequency-dependent pointing displacement on the strength of the paper. | A p. 15 says squint was removed while the beam-width variation remains in the fitted coefficients. |

The following are mathematical consequences and test design choices. They have no claim to be observations of EIDOS.

| ID | Rule | Basis |
| --- | --- | --- |
| O01 | For the unscaled real basis, the two order-one probes are u and v, with u=ρ cos φ, v=ρ sin φ. Test them separately at (0.3,−0.4) and the two axial reflections. At the origin all q>0 vanish and the q=0 value is (−1)^(n/2). | Own, by P05–P07. This tests sign, axis exchange and the polar singularity. |
| O02 | For coefficients in the P13 convention the mathematical inverse is $C_t=d_0/\sqrt N+\sqrt{2/N}\sum_{k=1}^{N-1}d_k\cos[\pi k(2t+1)/(2N)]$, with absent frequencies set to zero at their actual indices. | Own, transpose of P13. Check a constant and a single nonzero k before assuming any stored representation uses this convention. |
| O03 | A gate comparison must use the same legally accessible model data on both sides. Do not derive model files from the inspected installation or use a refit to emulate missing coefficients. | Own, source boundary. The paper alone gives neither the numerical tables nor their index mapping. |

## Reproducing the observations

Glacier, Windows, 2026-12-29. Run from the root of the supplied export. [surface.py](results/mit-spec-m25/surface.py) reported Python 3.12.12, snelkat 0.7.0, NumPy 2.6.0, SciPy 1.18.1, katbeam 0.1, EIDOS 1.1.2 and requests 2.34.2. No pytest distribution was found. In the first pass NumPy was 2.5.5 and the module import stopped with `ModuleNotFoundError` for SciPy. This pass supersedes the earlier dependency failures.

```powershell
$env:PYTHONWARNINGS='ignore'
$env:CARGO_BUILD_JOBS='4'
$env:RAYON_NUM_THREADS='4'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:NO_PROXY='127.0.0.1'
$python='D:\rang\tmp\m25-spec\bbox2\Scripts\python.exe'
$dir = '.\research\results\mit-spec-m25'
foreach ($name in 'surface','bands','profiles','controls') {
    & $python -I -B -W ignore "$dir\$name.py" 2>$null
}
foreach ($pkg in 'scipy','katbeam','eidos') {
    & $python -I -B -W ignore "$dir\surface.py" --without $pkg 2>$null
}
& $python -I -B -W ignore "$dir\archive.py" --temporary-fixtures 2>$null
foreach ($fixture in 'holography','pointing','validation') {
    & $python -I -B -W ignore "$dir\product.py" --temporary-fixtures --case $fixture 2>$null
}
& $python -I -B -W ignore "$dir\controls.py" --direct 2>$null
& $python -I -B -W ignore "$dir\fetch.py" --offline 2>$null
& $python -I -B -W ignore "$dir\fetch.py" 2>$null
```

Surface, [bands.py](results/mit-spec-m25/bands.py), [profiles.py](results/mit-spec-m25/profiles.py), [controls.py](results/mit-spec-m25/controls.py), [archive.py](results/mit-spec-m25/archive.py), [product.py](results/mit-spec-m25/product.py) and the offline cases of [fetch.py](results/mit-spec-m25/fetch.py) exited 0. Probes catch individual exceptions, so exit 0 includes the negative cases below and the direct EIDOS failure. The live fetch run exited 1. The initial long product runs were interrupted before completion, cause unknown. The split fixture runs completed, with all temporary fixtures removed. No host lock, pipeline, data job, build, remote product, package install or external search in this pass.

### Selector and archive inputs

B01–B07 concern the separate public `snel.meerkat.katbeam_model`. Inputs shown in MHz were multiplied by 10⁶. B08–B10 describe the seeded archive input. The wrapper and reader results follow.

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

### Public surface (former Q01–Q02)

| ID | Contract | Evidence |
| --- | --- | --- |
| B11 | Preserve the signatures and names in the inventory below. All listed parameters accept positional or keyword arguments. Method signatures omit the leading `self`. | surface.py · public signatures plus the caller hooks. |
| B12 | Integer constants are `ARRAY_AVERAGE=64`, `CENTRE_INDEX=64`, `NANT=65`, `NCHAN=1024`, `NPIX=128`. Float `PIXEL_DEG=0.0625`. Tuples `POLS=('HH','HV','VH','VV')`, `COMPARISON_BAND_HZ=(900000000.0,1650000000.0)`. | surface.py · constants with types. |
| B13 | `PRODUCT_CHANNELS` is the 95-element tuple of multiples of 11 from 0 through 1023 inclusive followed by another 1023. | surface.py · tail 990,1001,1012,1023,1023. fetch.py confirmed both final reads. |
| B14 | Preserve the five strings in the provenance block below. The fetch default is the value of L_BAND_URL. | surface.py · output only, no URL opened. |
| B15 | Missing SciPy prevents module import. Without katbeam or EIDOS the module imports but using the corresponding control raises ModuleNotFoundError. | surface.py --without · simulated missing package in a fresh interpreter for each test. EIDOS failure named `eidos.create_beam`. |

```text
file_reader(path)
http_reader(url)
npz_members(read)
read_member(read, member)
map_offset(member, pol, antenna, channel)
read_maps(read, member, pol, antenna, first, count)
fetch_product(out_dir, url=L_BAND_URL, antennas=range(0, 64), threads=16, log=print)
sha256_file(path)
_prefilter(maps)
stokes_i(jones)
grid(half_width_deg, step_deg)
gradient_magnitude(power, step_deg)
radial_profile(power, x_deg, y_deg, step_deg=0.03125, rmax_deg=3.5)
lobe_radii(radius, profile)
gaussian_2d(params, x, y)
fit_main_lobe(power, x_deg, y_deg, level=0.5)

HolographyBeam(product_dir, flip=1, native_average=True)    name = holography
    channels_for(antenna)
    bracket(antenna, freq_hz)
    pixel_coordinates(x_deg, y_deg)
    sample_channel(antenna, channel, x_deg, y_deg)
    _maps(antenna, channel)
    _coefficients(antenna, channel)
KatBeam(band=None, chan_freq=None, ms=None)                name = katbeam
EidosBeam(npix=256, flip=1, thresh=20)                     name = eidos
    _coefficients(channel)
All three
    _raw(antenna, x, y, freq_hz)
    raw_jones(antenna, x_deg, y_deg, freq_hz)
    norm(antenna, freq_hz)
    jones(antenna, x_deg, y_deg, freq_hz)
    power_i(antenna, x_deg, y_deg, freq_hz)
```

```text
CITATION = de Villiers M. S. (2023), MeerKAT Holography Measurements in the UHF, L, and S bands, V1, South African Radio Astronomy Observatory, doi:10.48479/wdb0-h061; AJ 165, 78
HOLOGRAPHY_BASE = https://archive-gw-1.kat.ac.za/public/repository/10.48479/wdb0-h061/data/
LICENCE = CC BY-NC 4.0
L_BAND_METRICS_URL = https://archive-gw-1.kat.ac.za/public/repository/10.48479/wdb0-h061/data/MeerKAT_L_band_primary_beam_metrics.npz
L_BAND_URL = https://archive-gw-1.kat.ac.za/public/repository/10.48479/wdb0-h061/data/MeerKAT_L_band_primary_beam.npz
```

### Byte readers and NPZ layout (former Q03–Q04)

The following are [archive.py](results/mit-spec-m25/archive.py) results. Pairs here denote (absolute byte start, byte count). The reader supplied by the caller must be callable with those arguments and expose `.size`. Without it listing failed with AttributeError before the first request.

| ID | Contract | Observation |
| --- | --- | --- |
| B16 | `file_reader` returns a function with integer size. Zero count returns empty bytes. Short reads raise OSError beginning `short read of` followed by the path. | Golden fixture `tests/data/core-backends-golden.npz` size 126859. (0,4) → `b'PK\x03\x04'`, (1,2) → `b'K\x03'`, (3,0) → `b''`, (126857,5) failed. SHA-256 `7d356d75b89001b176ab1bb029b542796d5518df0d8a6930163dc839647a63f8`. All 41 listed members use method 8. |
| B17 | Member dictionaries expose ZIP method, uncompressed size and absolute data_offset. Stored NPY entries add descr, fortran_order, shape and absolute array_offset. Read the tail, central directory, 30-byte local headers and up to 4096 bytes per stored header. | H beam values in that order 0, 30848, 58, `<c8`, False, (4,3,5,8,8), 186. H listing requested (0,31521),(31329,170),(0,30),(58,4096),(30906,30),(30968,168),(31136,30),(31198,131). Forced local ZIP64 size sentinels also yielded 58 and 186 and the last map. |
| B18 | `read_member` reads a contiguous payload with declared dimensions and byte order. Whole-object and whole-Fortran reads fail with ValueError `object or Fortran-order members are refused`. | Whole H read (186,30720) returned read-only complex64 and the big-endian variant returned `>c8`, both array-equal to inputs. Object listing succeeded with shape (2,) and object descriptor. |
| B19 | `map_offset` returns array_offset plus O09. Negative or one-past indices on any axis raise IndexError `map index outside the beam cube`. A run beyond F raises IndexError `channel range outside the beam cube`. | H starts 186,19642,30394 for the first three B10 probes. Count 3 at (1,2,1) read (13498,1536). All four map comparisons passed for stored native and big-endian, read-only on bytes. (0,0,4,2) failed without a read. |
| B20 | A zero count still validates the first channel. The map reader does not enforce the whole-member Fortran check. | (0,0,3,0) read (1722,0), shape (0,8,8). First 5 with count 0 raised IndexError. Count −1 at first 1 forwarded (698,−512) to the slicing fixture, yielding an empty first axis. All four Fortran map comparisons failed numerically, consistent with C-order plane addressing. |
| B21 | Deflated entries and the tested non-NPY payloads had only ZIP fields. Reading a compressed member raises KeyError `descr`, addressing its maps raises KeyError `shape`. | Compressed H beam method 8, size 30848, offset 58. Stored `text.txt` and invalid `bad.npy` had (size,offset) (5,38) and (12,37). |
| B22 | Empty, arbitrary and truncated input without an end record raises ValueError `no end-of-central-directory record`. Removing only the final byte of the single-member archive still allowed listing and map access. | Truncations at 186,30700,30906 failed, 30981 succeeded. A valid ZIP with a stored beam payload shortened by 256 bytes listed shape (4,3,5,8,8) but last map and whole read both raised ValueError `buffer size must be a multiple of element size` on the slicing reader. |

### HTTP and local products (former Q05–Q06)

[fetch.py](results/mit-spec-m25/fetch.py) serves a stored NPZ of 2,140,473 bytes. Each 1×1 complex64 plane contains the unique value `(65p+a)×1024+c`. The other inputs are byte-string polarisations, 65 byte-string names, 1024 MHz values starting at 900 with step 0.5, one zero margin and an extra integer member. These are transport stimuli, unsuitable as a physical beam. Use `threads=1` for reproducibility, leaving the default **selection** untouched. The default output still takes about 3.7 GB. Temporary cases are removed individually. `--ranges` prints every method and Range header. `--case` followed by case names restricts the run.

**Transport boundary.** The normal script binds a server on 127.0.0.1 with an ephemeral port. The live run on 127.0.0.1 succeeded on Windows and Linux. The following results are from the independent `--offline` protocol test, with URL `http://127.0.0.1:8080/fixture.npz`. A standard-library opener connects HTTP client and server parsers with byte streams in one process. The same server handler sees the HTTP requests. No installed function is replaced. This tests Range generation, response handling and actual on-disk products. It cannot certify TCP behaviour, network timeouts or resets.

Use these lossless abbreviations for the request log. Each pair below is an inclusive `Range: bytes=start-end` GET. Compare multisets with multiplicity because completion order can vary. The prefix **H** is one HEAD with no Range followed by these 18 GETs in the observed order.

```text
2074915-2140472  2140112-2140450  0-29             58-4153
2130106-2130135  2130164-2130299  2130300-2130329  2130362-2131334
2131335-2131364  2131397-2135492  2139717-2139746  2139781-2139916
2139917-2139946  2139976-2140111  2130292-2130299  2130490-2131334
2131525-2139716  2139909-2139916
```

- Let `s(p,a,c) = 186 + 8 × ((65p+a) × 1024+c)`. **A** comprises 64 ranges starting at s(p,64,c) with inclusive end start+511, p=0…3 and c=0,64,…,960. Each covers 64 consecutive native planes.
- **S(L)** comprises 380 ranges per antenna occurrence, p=0…3, a in supplied list L, c in B13 order. Each starts at s(p,a,c) with end start+7. The duplicated final channel causes two GETs for the same range. H+A+S uses the listed nesting in the default, chosen and repeated runs. One recovery run had the same multiset with an ordering difference.
- **Complete** denotes exactly `small.npz`, `array_average_native.npy`, `antennas_sampled.npy` and `manifest.json`. See file checks below. Every count includes HEAD.

| ID | Case and requests | Output |
| --- | --- | --- |
| B23 | `http_reader(url)` returns a function with `headers` and `size`. Reader trial made HEAD, then bytes=1-2 for (1,2). | Size 2140473, result `b'K\x03'`. No files. |
| B24 | Default L=0…63. H+A+S(L) = 24403. | Complete. Sample shape (4,64,95,128,128), 260 block hashes. Every plane and all block and file hashes checked. |
| B25 | Chosen [2,0] and a second fetch to the same path each made H+A+S([2,0]) = 843. | Complete both times, same three data digests, fresh wall time. No request savings. 12 block keys. |
| B26 | Repeated [2,0,2] made H+A+S([2,0,2]) = 1223. [64] made H+A+S([64]) = 463. | Both complete. Repetition preserves order and all three slices but only 12 distinct block keys. 64 also samples the native average as a listed antenna, 8 block keys. |
| B27 | [65] and [−1] each made H+A = 83. No sample GET. | IndexError `map index outside the beam cube`. Small file, complete native average and allocated sample file (4,1,95,128,128) with 0 nonzero plane origins. No manifest. |
| B28 | Short 206 with a consistent shorter length, or ignoring ranges with 200 and the whole body. Each made HEAD and six attempts at 2074915-2140472. | Empty directory. OSError `range 2074915+65558 of <url> failed: ValueError('short read N of 65558')`, N=65557 or 2140473 respectively. |
| B29 | Missing Content-Length made just HEAD. Closing halfway through the first body while advertising its full length made HEAD and one 2074915-2140472. | Empty directories. Missing length raised TypeError converting None to int. Half body raised IncompleteRead with 32779 bytes read and 32779 more expected, no retry. |
| B30 | Cut the 528570-529081 response halfway during A. H+A = 83. Then retry [2] in the same folder with normal replies, H+A+S([2]) = 463. | IncompleteRead (256 read, 256 expected). Small file and partial native allocation. Three runs had 0, 448 and 256 nonzero origins out of 4096 despite the same range multiset. The reason for the variation is unknown. No sample file or manifest. Recovery complete, 8 block keys. |

**File checks for B24–B30.** The tiny planes expand across the fixed 128×128 output. Native is complex64 (4,1024,128,128), 536871040 bytes. Sampled is complex64 (4,len(L),95,128,128), 128 + 49807360×len(L) bytes. The small archive is 10063 bytes with `pols`, `antnames`, `freq_MHz`, `margin_deg` in that order, shapes (4,), (65,), (1024,), (1,) and types S2, S13, float64, float64. The extra member was omitted.

| ID | Contract | fetch.py observation |
| --- | --- | --- |
| B31 | Success returns a dict matching the JSON manifest after JSON conversion. Include url, size, last_modified, etag, licence, citation, layout, channels_sampled, antennas_sampled, blocks, the three data filenames and wall_s. | Date `Wed, 02 Jan 2019 03:04:05 GMT`, ETag `"fixture-01"` retaining quotes. Layout has method 0, size 2130048, data_offset 58, descr `<c8`, shape (4,65,1024,1,1) as tuple in memory, list in JSON, array_offset 186. No fortran_order here. |
| B32 | Each data filename maps to sha256 and bytes. Blocks map `pol{p}_ant64_native` and `pol{p}_ant{a}_sampled` to SHA-256 of the contiguous expanded complex64 block excluding NPY framing. | Compared each successful block, each file and the plane values independently. Native p=0 block digest starts `81d13d85323ff51e`. No manifest self-hash. |

SHA-256 receipts for complete products, with the last five rows referring to antennas_sampled.npy.

```text
native    f98b7e383719e55d89eb667e152c0c7788c5a74bd1b16905c308e6743430e162
small     933983320024f3fa4e2dc01fd995b3c13a3bfd4357d50600e81d096143911d83
default   f03c1256824056507cd9b8c337aacb3ca7858b23be0c6bd4a299dc9480dc0c83
[2,0]     836d71fc1ab5593ca925491cb339c861e23245ccaeb02eee634843c9e3d9414a
[2,0,2]   4e7b7ebd78f8566cf30ea46deef0131e10dd168683d7d503d8571727d5b661fe
[64]      dace7e96e22edf9bd8e370f4904b709b7b82b9cbe72252c174650559c98c8c67
[2]       6da98769f388e3799cf90598b5840ce6fa71ecc05be76b7130e994fd8d39cc87
```

### Measured beams (former Q07–Q10)

[product.py](results/mit-spec-m25/product.py) uses H and T as defined in O57–O59. All 216 combinations in O61 returned finite raw and normalised complex128 arrays (97,97,2,2) and float64 power (97,97). These are reference runs only.

| ID | Contract | Observation |
| --- | --- | --- |
| B33 | H exposes `average` and `sampled` as complex64 memory maps, lists `antnames`, `sampled_antennas`, int64 array `product_channels`, float64 vectors `margin_deg`, `freq_hz`, integer flip. Only the string `array_average` selects the average. Other selectors resolve as integers by position in sampled_antennas when maps are needed. | At 1015 MHz H norms for average, 0 and 1 were 0.9388876921261725, 0.9387205482182657, 0.9481077515937442. String "1" selected 1. Reversing the manifest antennas gave 1 the original 0 norm. 2, 64, −1 raised ValueError `<index> is not in list`. m000 and absent raised ValueError converting to int, None raised TypeError. Unsampled channel 1 for antenna 1 gave KeyError `channel not in the product`. |
| B34 | Construction rejects flip 0 with ValueError `flip must be +1 or -1` and a 0.01° shifted margin with ValueError `unexpected holography grid`. Byte names are decoded. Reordered, short or absent pols did not prevent use or reorder the test voltages. | Unicode strings raised AttributeError for decode. Missing freq_MHz or channels_sampled raised KeyError. Absent antennas_sampled manifest key defaulted to 0…63. Without the sample file the average worked and antenna evaluation failed with TypeError on subscripting None. Missing native file raised FileNotFoundError. |
| B35 | `channels_for` gives every native channel only for native average, otherwise the manifest knots even for invalid antenna selectors. Bracket the first knot ≥ f with its predecessor, using the first two at the lower endpoint. Both ends inclusive. Outside the selected knot range or NaN raises ValueError `frequency outside the holography band`. | In order 1000,1010,1015,1020,1040,1050 MHz native returned (0,1,0),(0,1,1),(1,2,½),(1,2,1),(3,4,1),(4,5,1). Reduced average and antennas returned (0,2,0),(0,2,½),(0,2,¾),(0,2,1),(2,5,⅔),(2,5,1). At 999.999 and 1050.001 both failed. |
| B36 | Weights use actual frequency gaps. The manifest may restrict the band further. No automatic sorting, data realignment or removal of duplicate frequencies was observed. | Uneven 1001–1020 at 1015 gave (1,2,14/19). Knots [1,3,4] gave (1,3,¼) for antenna 1 and rejected both original endpoints. [0,2] rejected 1050. [2] returned (2,2,NaN) at 1020. Descending frequencies failed at evaluation. Duplicate 1010 returned (0,1,1) there and (2,3,¼) at 1015 on native. |
| B37 | Pixel coordinates are (64+16×flip×y,64+16×x). The accepted square includes ±3.90625° on both axes. Beyond either limit raise ValueError `beam coordinates outside the holography grid`. Filter each real and imaginary plane separately at cubic order with mirror boundaries into float64. Evaluate the coefficients with cubic order, nearest extension, no second prefilter. | Both diagonal endpoints returned pixel indices 1.5 and 126.5 at flip +1. The next outward floats failed on each axis. 5×5 corner and centre impulses differed from SciPy mirror filtering by max 0, reflect/nearest by 1.39264048, other planes unchanged. For a last-column impulse `sample_channel` gave complex128 (5,2,2), max difference 0 from nearest evaluation, 0.04575318 from mirror/constant. |
| B38 | Interpolate voltages at the bracket weight before dividing by the common O35 scale. Do not repair singular norms. | At 1015 MHz H variant with the edge column set to one, sample points (0.125,−0.125), (0.21,−0.21), average and antenna 1, max deltas 0 for weighted raw and for normalised versus raw/norm. All-zero average gave norm 0 and NaN Jones. A NaN in central HH gave NaN norm and NaN Jones. Antenna 1 remained usable. |

### EIDOS comparison (replacement for Q12–Q17)

The next nine rows carry review 5 rules 1–9 in order. R5 refers to the binding 2026-12-29 review supplied with this task. Its author reports a maximum difference of 3.1×10⁻¹² against 0.7.0 over 3000 random points out to 5.6°, including exterior points. The review did not specify a seed. That measurement belongs to the review. It is neither a rerun here nor a pass for the future replacement.

| ID | Binding reconstruction rule | Evidence |
| --- | --- | --- |
| B39 | **Read the coefficient file as data at run time. Do not copy values from it into the spec, the code or a test.** Use the installed EIDOS AH resource `data/meerkat_beam_coeffs_ah_zp_dct.npy`. Never ship it. Its dictionary contains nu (8001 frequencies nominally 870…1670 MHz at 0.1 MHz), dctc and dcti (2,40,2,2,20), zi (2,2,2,20). Axes are part (real, imaginary), spectral term where present, Jones row and column, spatial mode. | R5.1 and controls.py --direct · all four arrays float64. Only schema and beam diagnostics recorded. |
| B40 | For each part, Jones pair and mode, channel t has weight $\sum_{h=0}^{39} dctc_h\,s(k_h)\cos[\pi k_h(2t+1)/(2N)]$, where $k_h=dcti_h$, N=8001, $s(0)=\sqrt{1/N}$ and $s(k)=\sqrt{2/N}$ otherwise. | R5.2 · resolves the DC ambiguity in P15. The data's grid supersedes the paper's P12 grid. |
| B41 | Use Noll j = zi+1. Within each increasing radial order n, enumerate allowable q in increasing order, once for zero, twice otherwise. For q>0, even j uses cosine and odd j sine. q=0 is angularly constant. Use P05–P07 without orthonormal scaling. The radial factor is one at the rim, and the basis vanishes outside the unit disk. | R5.3 · zero-based storage. P06 fixes the piston and defocus conventions. |
| B42 | For each Jones entry sum the real expansion plus i times the imaginary expansion. Use a square npix grid, node coordinate (index−npix/2)×2/npix, 10° across. x increases with column, y with row times flip. Equivalently sample at column npix/2+x×npix/10 and row npix/2+flip×y×npix/10. | R5.4 and controls.py · npix 128 and 256, both signs at 128. Changing sign reversed fitted y from +0.00845617° to −0.00845617°. |
| B43 | Cubic spline filter the maps in mirror mode, then evaluate order 3 in nearest mode using the filtered coefficients. Extend the edge outside the map. The circular mask belongs to the nodes, before spline evaluation. | R5.5 and controls.py · axial and corner probes through 6° did not raise holography bounds errors. |
| B44 | Choose the first minimum of abs(nu−f) in MHz. No spectral interpolation. | R5.6 · linear mixing differed by 2×10⁻⁵ to 6×10⁻⁵. controls.py · at (0.3,−0.4), 1284.049 and 1284.05 matched the displayed 1284 response, 1284.051 matched 1284.1. |
| B45 | `raw_jones` returns the complex voltage including cross terms. Divide the full matrix by the square root of on-axis Stokes I (half the sum of all four squared moduli) for `jones`. | R5.7 · controls.py E128 at (0.3,−0.4), 1284 MHz gave normalised HH ≈0.750854−0.044560i and HV ≈−0.002755−0.003570i. Centre power was within 5×10⁻¹⁶ of one in all 20 direct-probe wrapper cases. |
| B46 | At `thresh=m` retain the m largest absolute weights independently for each channel, Jones entry and part. | R5.8 · m=20,10,5 checked to 6×10⁻¹⁶ in review. Surface default 20. |
| B47 | Ignore antenna. Reject frequency outside the stored endpoints or NaN with ValueError `frequency outside the EIDOS coefficients`. 1670 MHz is valid. Do not validate flip. | R5.9 and controls.py · reported band_hz (870000000.0,1670000000.000182), both included, adjacent outer floats rejected. npix 127 worked, flip 0 and 2 worked at 64, npix 1 returned NaN Jones, 0 raised ZeroDivisionError. |

**Independent oracle status.** On EIDOS 1.1.2, `eidos.create_beam.zernike_parameters(filename, npix=n, diameter=10, thr=m)` returned an object array (8001,4) and frequencies (8001,). [controls.py --direct](results/mit-spec-m25/controls.py) called the public `recon_par(params[k])` for nearest k at 1000,1015,1050,1284,1650 MHz, with (n,m)=(128,20),(128,10),(128,5),(256,20). All 20 calls raised TypeError beginning `Calling np.sum(generator) is deprecated` under NumPy 2.6.0. No direct image was returned. No installed code was inspected or changed. Review 6 traced the failure to `np.sum` over a generator in EIDOS 1.1.2's own reconstruction started by `recon_par`. Direct EIDOS works with NumPy 2.2.6 and 2.3.5 and raises TypeError from NumPy 2.4 on (2.4.6, 2.5.5, 2.6.0). The EIDOS beam in snelkat 0.7.0 does not make that call. Run the direct comparison for Q23 in a separate environment with NumPy 2.3.5.

### Control wrappers and array shapes (former Q10–Q11)

| ID | Contract | Observation |
| --- | --- | --- |
| B48 | KatBeam selects JimBeam by the B01–B07 contract. Its evaluation range is the closed interval 900–1650 MHz for L or 550–1050 MHz for UHF, independently of the wider selector ranges. | bands.py · wrapper and selector agreed on the explicit, channel and override tests. controls.py · outer adjacent floats and NaN raised ValueError `frequency outside the katbeam table: <MHz to one decimal> MHz, <model> covers <lo>-<hi> MHz`. Both endpoints and inward neighbours worked. |
| B49 | Raw diagonal entries are the signed real HH and VV results for x,y in degrees and scalar MHz. Zero cross terms. Apply the same common on-axis normalisation as O35–O37. | controls.py · six coordinate pairs including (2,1.2) and (3,−0.4), L 900,1000,1284,1650 and UHF 550,700,816,1050 MHz. Max raw and normalised differences 0 versus direct JimBeam diagonals and their common scaling. Negative responses include −0.0131431 at L 1284 and −0.0607753 at UHF 816. |
| B50 | Broadcast coordinates to S, accept scalars, singleton, empty and 2-D inputs. Return complex128 Jones S+(2,2) and float64 powers on the tested grids. Mismatched coordinate lengths fail with ValueError. Vector frequency fails with TypeError requiring a scalar. | product.py and controls.py · scalar (2,2), singleton (1,2,2), empty (0,2,2), outer shapes (3,3,2,2) on H/T and (2,2,2,2) on controls. NaN coordinate propagated through all entries for holography and EIDOS, diagonals only for katbeam. |
| B51 | Both controls ignore the difference between selectors 0 and array_average on these inputs. Repeating the initial frequency after other calls does not perturb these samples. | controls.py · maximum selector and repeat deltas 0 in all five instances. All 21 grid records finite. Major FWHM at 1284 MHz on the 49×49 grid was 1.13725358° for L and 1.13198335° for E128. |

### Coordinate grids, profiles and fits (former Q18–Q22)

[profiles.py](results/mit-spec-m25/profiles.py) provides the deterministic arrays, including the threshold and fit controls. These rules describe numerical observations. They do not prescribe a particular optimiser implementation.

| ID | Contract | Observation |
| --- | --- | --- |
| B52 | For half width h and step d, use a float axis starting at −h, step d, stopping before h+d/2. Repeat across rows for x, down columns for y. | h=1, d=0.4,0.47,0.39,0.55,0.58 ended at 1,0.88,0.95,1.2,0.74 with lengths 6,5,6,5,4. h=2.5,3.5,4.5 with d=2 excluded exact half-step ties. (0,1) gave one zero, (1,−1) empty (0,0), (1,0) ZeroDivisionError. |
| B53 | Stokes I reduces the last two axes regardless of their lengths, with NaN propagation. Complex64 gave float32. | Identity 1, complex test 17, (3,4) ones 6, (4,) AxisError for axis −2. Shape (2,3,2,2) produced [[7,63,183],[367,615,927]]. |
| B54 | Gradient magnitude is the Euclidean length of the two differences divided by spacing, centred in the interior and first-order one-sided at edges. | Quadratic ramp in rows of four, d=0.5, first corner √(32²+2²)=32.06243908. 2–4 rows succeeded, one raised ValueError for insufficient size, zero spacing gave infinities on this ramp. |
| B55 | Bin all flattened samples by floor(hypot(x,y)/step). Use ceil(rmax/step) whole bins with midpoint radii. Include the lower bound and exclude the upper. Take the arithmetic mean, NaN for empty bins and for bins containing NaN. | Defaults produced 112 bins, radii 0.015625…3.484375. Step 1, rmax 3 gave [1.5,5,7.5]. At 3.25 the extra bin centred at 3.5 averaged 10 including r=3.5. Zero maximum yielded two empty arrays. The 2-D example gave [4,NaN,4,NaN]. |
| B56 | Skip NaN profile samples and find the first value strictly below absolute 0.5. Linearly interpolate from its preceding retained sample. Exact-half plateaux give the last half sample before the drop. | At spacing 0.25 the ordinary, scaled, plateau and NaN examples gave 0.41666667,0.59375,0.5,0.5°. No below-half sample or empty input raised IndexError, a profile starting below half raised ValueError `array of sample points is empty`. |
| B57 | Drop NaN samples. A minimum is a sample after the half-power crossing that is not above the one before it and is below the one after it. So the last sample of a flat stretch counts, also on a rising slope. The last sample of the profile never counts. The first null is the first minimum, at radius a. The second null is the first later minimum with radius **greater than a + 0.2 degrees**, compared as `r > a + 0.2`. If there is none, use the last minimum, which may be the first null itself. The first sidelobe is the first highest sample from the first null to the second, both included. If there is no minimum, raise IndexError, also when the profile starts below half power. | The fifth key in addition to O55 is `r_first_sidelobe_deg`. Early dip above half ignored. Wide dip selected 1°. When only one minimum existed the no-second example used its radius 0.75° for both nulls and the sidelobe, level 0.04. No minimum raised IndexError `list index out of range`. Sinc² returned 0.44294647966578,1,2,1.43° and 0.04719040823263. |
| B58 | `gaussian_2d` takes (x₀,y₀,amplitude,σ₁,σ₂,θ) with θ in radians. For centred offsets rotate to u=dx cosθ+dy sinθ, v=dy cosθ−dx sinθ. Return amplitude times exp(−½[(u/σ₁)²+(v/σ₂)²]). | [2,1,3,4,5,θ] at (2,1) gave 3 for θ=0,π/4,π/2. At (6,5) the three values were 1.321294963518,1.103638323514,1.321294963518. |
| B59 | For positive peaks fit the axis-connected component containing the first global peak at power ≥ level×peak. Thresholds are relative to the peak and inclusive. Use unweighted squared residuals in power. | At levels 0.25,0.5,0.75 and scales 0.1,1,2, counts 2107,1040,437 exclude the isolated 0.99 peak. The 3×3 patch included an exact-half corner and excluded its diagonal neighbour (9 pixels). An earlier tied isolated peak gave the tiny fit error. For g+0.02, measured major/minor 1.216710692/0.709757990 matched the linear residual fit within 10⁻⁸. Log fit gave 1.217280884/0.710092750. |
| B60 | Report `x0_deg`, `y0_deg`, descending `fwhm_major_deg` and `fwhm_minor_deg` (2√(2 ln 2) times absolute σ), `angle_deg` for the major axis measured from +x toward +y modulo 180 in [−90,90), and integer `pixels`. | Rotations 0,30,−30,90° gave 0,30.00000737,−30.00000002,−90°. Scaled Gaussian widths near 1.2 and 0.7°. Truncation through 0.5 left 1040 pixels, 0.6 and 0.7 left 897 and 771. Flattening changed connectivity, selecting 28. |
| B61 | Preserve observed degeneracies. Fewer than six selected samples raised ValueError from method lm. The NaN input failed with ValueError `Initial guess is outside of provided bounds`. Do not claim meaningful widths for constant inputs. | One through five selected samples failed, six succeeded. Flat +1, zero and −1 returned all 14641 pixels. Flat nonzero widths exceeded 445000°. Zero gave centre (−1.5,−1.5), equal widths 0.941928018°, angle 0. |

## Interface required by the exported callers

These are minimum call forms. The shorthand here gives argument roles. Use B11 for verified spellings and defaults. The shape prefix `S` below is the broadcast shape of x and y, in particular a 1-D batch or a 2-D image. Suffixes are in NumPy axis order. A frequency argument is scalar Hz unless explicitly labelled MHz.

### Archive and product

| ID | Rule | Basis |
| --- | --- | --- |
| O04 | Export `file_reader(path)` accepting a pathlib path. Its result must pass unchanged to `npz_members`, `read_member` and `read_maps`. | Own · H, stored NPZ |
| O05 | `npz_members(read)` returns a name-indexed mapping with the `.npy` suffix intact. The value for `beam.npy` is mapping-like with integer `method` 0 and tuple `shape` (4,3,5,8,8) on H. | Own · H, B08 |
| O06 | `read_member(read, entry)` returns the numeric array with its original shape and values. The H `freq_MHz.npy` gives [0.,1.,2.,3.,4.]. | Own · H |
| O07 | Listing `names.npy` with object dtype succeeds. Reading its data raises ValueError. Do not unpickle it. | Own · H, object array containing "a" and None |
| O08 | `map_offset(entry, pol, ant, chan)` must raise IndexError at (4,0,0) for four polarisations. | Own · H |
| O09 | For an ordinary stored C-order cube [P,A,F,Y,X], the start of the plane relative to the **array payload** is `((pol*A+ant)*F+chan)*Y*X*itemsize` bytes. The payload follows both ZIP and NPY headers. | Own · H and B08. Absolute offsets in B19. |
| O10 | `read_maps(read, entry, pol, ant, chan, count)` returns [count,Y,X] including the count=1 axis. Preserve the complex samples, x fastest. | Own · H checks full array equality for the first three B10 triples at count 1 and (1,2,1) at count 3. |
| O11 | Expose `fetch_product` and keep the local product consumable offline by path. | Own · C, M, I. Fetch details in B23–B32. |
| O12 | `array_average_native.npy` represents [4,F,Y,X], all native channels. `beam.average[:,ch]` gives one plane per polarisation. | Own · C, H, M |
| O13 | `antennas_sampled.npy` represents [4,A_sample,F_sample,Y,X]. `beam.sampled[:,i,k]` uses positions in the two manifest lists, distinct from the original antenna and channel numbers. | Own · C, H, M |
| O14 | `small.npz` supplies `pols`, `antnames`, `freq_MHz`, `margin_deg`. Accept byte strings HH, HV, VH, VV in that order and m000, m001, array_average. | Own · H, T |
| O15 | Read `manifest.json` with just `channels_sampled` and `antennas_sampled` present. For the two products they are [0,2,5] and [0,1]. | Own · H, T |
| O16 | A fetched product for C additionally supplies manifest `url`, `size`, `last_modified` and `etag`. The report consumes file metadata. Use the nested manifest schema of B31–B32. | Own · C, product report |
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
| O26 | `_prefilter(real_maps)` must produce per-plane real cubic B-spline coefficients preserving shape and Jones ordering. Imaginary components are passed separately. | Own · S, T. T's independent interior reference uses `ndimage.spline_filter(order=3)` plane by plane. See B37. |
| O27 | `_coefficients(ant,ch)` returns a pair (real,imag) of those coefficient planes. D samples both directly at order 3, with no second prefilter. | Own · D, S |
| O28 | Interior spatial interpolation must agree with the separable four-tap cubic B-spline in each coordinate. For distance d in absolute pixels the weight is (4−6d²+3d³)/6 below 1, (2−d)³/6 from 1 to 2, zero beyond. | Own · D, S, T interior interpolation contract |
| O29 | `bracket(ant,f)` returns low and high native **indices** and a dimensionless upper weight. Between distinct nodes a and b the weight is (f−freq[a])/(freq[b]−freq[a]). | Own · D, S and H's midpoint check. See B35–B36. |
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
| O47 | Keep `EidosBeam(npix=128)` and `EidosBeam(flip=sign)` on the public module. The example's default comparison includes EIDOS and accepts an explicit skip in the caller. | Own · H and C. B11 fixes the default at 256. |
| O48 | Both controls accept `jones(ant,x,y,f)` and `power_i(ant,x,y,f)` with selectors 0 and `"array_average"` on the fixture and comparison paths. Return Jones matrices and powers compatible with O32 and O37. | Own · H, C, N |
| O49 | EIDOS with npix=128 has normalised centre power one at 1284 MHz. Its fitted major FWHM agrees with katbeam to 5% relative on `grid(1.5,PIXEL_DEG)`. | Own · H. A smoke check, insufficient for the numerical gate. |
| O50 | `grid(half,step)` supplies two same-shaped angular images x and y, x varying along columns and y along rows. Callers require steps `PIXEL_DEG`, half that, 0.02, 0.03 and 0.25 degrees. | Own · H, C, N, A1. See B52. |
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
| O57 | Build H and T with the 0.7.0 constants from B12. Set m[i]=(i−CENTRE_INDEX)×PIXEL_DEG. Use x=m[col], y=m[row], six native frequencies 1000+10c MHz, c=0…5. Store maps as complex64 in O12–O15 layout. | Own · H, T, product.py `fixture` |
| O58 | For H use $v=\exp[-2\ln(2)((x-0.05)^2+(y+0.1)^2)/(1+0.1c)^2]$. Average planes are v, 0.01iv, 0, 0.9v. Antenna 0 takes the sampled average, antenna 1 scales those stored planes by 1.01. | Own · H |
| O59 | For T use the same Gaussian form centred at (a,b) with width w(1+0.05c). Planes are sv, 0.01iv(x−a), 0, 0.95v. Tuples (a,b,w,s) for average, antenna 0, antenna 1 are (.02,−.03,1,1), (.05,−.01,1.02,1), (−.03,.04,.98,1.01). | Own · T |
| O60 | For archive H seed NumPy default_rng(3), draw standard normal real then imaginary cubes of shape (4,3,5,8,8), combine and cast to complex64. Save uncompressed with the two B09 members, antenna names a,b,c as bytes. | Own · H, archive.py |
| O61 | On H and T compare raw Jones, normalised Jones and power over `grid(1.5,PIXEL_DEG/2)` for average, 0 and 1 at 1000,1010,1011,1015,1020,1025,1030,1040,1050 MHz. Include both flip signs and nominal and reduced average sampling as separate arms. | Own · brief, H, T, A1. product.py exercises the cross product of flip and native_average. |
| O62 | For EIDOS compare npix 128 at flip ±1 and the default at +1. Use `grid(1.5,PIXEL_DEG)` at 1284 MHz and `grid(3.5,PIXEL_DEG)` at 1000,1015,1050,1284 MHz. Include selector 0 on the first and array_average on the second. Compare raw and normalised full Jones matrices, including cross terms, and power. | Own · brief, H, C, controls.py |
| O63 | Also exercise L katbeam on the same grids, UHF on the first grid at 816 MHz, and the H raw diagonal checks. Preserve existing tests' stricter exact or relative checks wherever specified. Also compare with 0.7.0 on the same machine: archive reading (B16 to B22), fetching (B23 to B32), and grids, reductions, profiles and lobes (B52 to B58). Values, shapes, types and error types must be equal, with 1e-12 allowed for the profile means, lobe results and Gaussian values. Include 20,000 random profiles for `lobe_radii`, with flat stretches, NaN samples and steps from 0.01 to 0.4 degrees. | Own · H |
| O64 | **Pass** only if shapes and coordinate grids match, all valid samples are finite and each array's maximum absolute elementwise error is ≤10⁻⁶ against 0.7.0. For complex elements use complex modulus, no relative allowance, averaging, post-fit scale, rephasing or axis search at acceptance time. For `fit_main_lobe` the selected pixels must be equal. Allow 0.001 degrees in centre and widths, and 0.05 degrees in angle for clearly elongated beams. The 1e-6 limit does not apply to fits. | Own · brief, explicit norm chosen here. Also require matching errors on invalid calls. |
| O65 | Require a separate comparison to EIDOS 1.1.2 AH on the identical grid with the same polarisation and normalisation conventions and maximum absolute error ≤10⁻⁶. Record results separately against each oracle. Run the direct EIDOS comparison with NumPy 2.3.5. Run the comparison with 0.7.0 on the NumPy version that the release uses. | Own · brief. If either comparison fails, retain the observations and leave the joint gate unresolved. |
| O66 | For each arm record versions, options, shape, dtype, max error, argument of maximum (channel, pixel, Jones indices), both values there, finiteness and outcome. A missing dependency, exception on a valid arm, or skipped arm is never a pass. Compare request lists as sets with counts, not in order. Do not compare the digest of `small.npz` across platforms. No slower than 0.7.0 on nash for the default comparison in `examples/b1_beam_product.py`. | Own · gate reproducibility |

### Gate for the finished code

| ID | Gate | Required record |
| --- | --- | --- |
| Q23 | **Pending acceptance only.** Run O57–O66 on the finished code. Require ≤10⁻⁶ maximum absolute error against 0.7.0 on every numerical beam arm and independently ≤10⁻⁶ against direct EIDOS for every EIDOS arm. Also run the H tests and T product-dependent tests. | Record every O66 receipt, failed or skipped dependency, and test result. A blocked oracle leaves this gate open. No candidate was supplied in the spec export. |

Generate the same coordinate arrays for each reference and candidate, and check grid creation separately. For EIDOS obtain the public AH reconstruction for the nearest stored channel with the same npix and thresh. Compare the native voltage maps, then use the fixed B42–B45 conventions for the off-grid comparison, including the reference's own centre scale. Compare each complex entry by modulus of the difference, including both leakage terms. Match dimensions, avoid post-hoc phase, scale or coordinate corrections, and keep independent reference receipts. A comparison of the two models to one another or a fit to the measured beam cannot stand in for this gate.

For full reference streams append `--full` to the H and T product calls and the ordinary controls call. Each pixel line in C order has four (real, imaginary) pairs HH, HV, VH, VV for raw voltage, then four for normalised voltage and a power. Retain compact numerical differences. Summaries alone cannot certify tolerance. The direct diagnostic currently records parameter schema and reconstruction success or error. It does not perform the candidate comparison.

## For the coordinator

The 144 rules comprise **16 public, 61 probe, 66 own and 1 pending**. Q23 is the only pending rule. The live run on 127.0.0.1 succeeded on Windows and Linux. The same fetch script with no flags uses 127.0.0.1 only. The reviewed AH data rule supersedes the first-pass ban on reading the installed coefficient resource. No coefficients are redistributed.

- **For a later fix.** B57 uses a fixed angle of 0.2 degrees that does not scale with frequency. Keep it unchanged for the rewrite.

No change to defaults, no performance, bit-identity, scientific or release claim. No branch or commit in this export. The glacier session handles integration, the research index and licence audit for the probe files.
