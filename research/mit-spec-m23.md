# M23 · Sky-model interchange

**Frozen 2026-12-28 for issue #296.** Spec writer only. The owner identified a licensing dependency in the sky-format unit. The main export still has callers that require it. This note freezes their interface and the observable snelkat 0.7.0 results. It makes no claim about the absent implementation or the correctness of any upstream package. Independent Tigger checks remain open.

The unit is `snel.formats.sky`. It covers Tigger ASCII and HTML, the WSClean component list used by Crystalball, BBS, DDFacet DicoModel and the direction records used by DDFacet and killMS. These formats yield different products. Text gives sources, a DicoModel gives its stored object, a cluster catalogue gives a NumPy array. In particular `.npz` solutions belong to `snel.formats.killms`. The sky unit supplies the record type that passes through that interface. No separate Crystalball grammar, gain reader or DicoModel-to-Source projection was found among the public calls.

## Evidence and reproduction

Rule IDs are stable within this note. Each table row is one rule. **Public** rows give the documentation sentence in paraphrase with its section or example. W and B below supply the URL and retrieval date. **Probe** rows cite the script letter and stdout label, often with a short result. The full captured output follows `#>` at the end of each linked script. It is data from calls, including adverse results. **Own** marks a compatibility or gate decision. **Pending** means pending probe. Probe rows control where the manuals differ. A numeric example is evidence for the stated behavior within the tested domain, not a claim that only one computation could give those numbers.

Run from the clean export root in PowerShell. The probes need no project build, real observations, network or upstream command. File probes create temporary fixtures under their own directory and remove them on exit. Only paths under that temporary directory and changing object addresses in diagnostics are normalized to `<dir>` and `<address>` in the recorded output. Terminal line endings and trailing display whitespace are immaterial. Quoted returned text, including whitespace inside the quotes, matters.

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$box = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
$probes = '.\research\results\mit-spec-m23'
Get-ChildItem -LiteralPath $probes -Filter '*.py' -File | Sort-Object Name | ForEach-Object {
    & $box -I -B -W ignore $_.FullName
    if ($LASTEXITCODE -ne 0) { throw $_.Name }
}
& $box -I -B -W ignore "$probes\fixtures.py" --detail
```

S reports Windows Python 3.12.12, snelkat 0.7.0, NumPy 2.5.5. Probes catch errors and give only their class and message. `STOP` is a probe failure. A case label followed by an exception is an observed outcome. Compact source output gives name, RA, Dec, I and only fields differing from constructor defaults. C prints WSClean first and BBS second, with `=` for matching results. A numbered label indexes the corresponding sequence from zero. N compares little-endian binary64 bytes for the numerical hypotheses and decimal text for formatted seconds.

| Key | Probe with captured stdout | Coverage |
|---|---|---|
| S | [surface.py](results/mit-spec-m23/surface.py) | public names, constants, arity, records, Tigger availability |
| V | [values.py](results/mit-spec-m23/values.py) | spectra, summaries, arrays |
| A | [ascii_lsm.py](results/mit-spec-m23/ascii_lsm.py) | headers, fields, ASCII output |
| E | [edges.py](results/mit-spec-m23/edges.py) | shim, sign, columns, alternate spellings |
| C | [catalogue.py](results/mit-spec-m23/catalogue.py) | matched WSClean and BBS cases |
| N | [precision.py](results/mit-spec-m23/precision.py) | operation order, seed 29623 |
| R | [render.py](results/mit-spec-m23/render.py) | exact output including metadata, multiple rows, zero, empty |
| D | [decoration.py](results/mit-spec-m23/decoration.py) | HTML errors, extras, quotes |
| H | [html_io.py](results/mit-spec-m23/html_io.py) | synthetic tagged data and malformed input |
| K | [binary.py](results/mit-spec-m23/binary.py) | catalogues, restricted data, DicoModel |
| P | [routing.py](results/mit-spec-m23/routing.py) | path, suffix, BOM, dispatch and save |
| F | [fixtures.py](results/mit-spec-m23/fixtures.py) | inline fixture replay, conversions, CLI and binary gates |

### Document log

Both public pages were opened on **2026-12-28**. These are all page URLs opened. No links from the pages were followed.

* **W** — [WSClean, Component lists, File format and column descriptions](https://wsclean.readthedocs.io/en/latest/component_list.html), especially the header example, coordinates and two equations.
* **B** — [LOFAR Imaging Cookbook 24.3, Calibration with BBS, Source catalog](https://support.astron.nl/LOFARImagingCookbook/bbs.html), including the makesourcedb examples, Gaussian, spectral index and polarization sections.

Discovery used public documentation search only. Other returned snippets included the cookbook's Shapelets, DPPP, DPPP calibration, SAGECal, Source detection and Tutorial sections, cookbook PDF editions 24.3 and v19 and LSMTool module/API documentation. No additional page was opened or used as authority.

Local documents read in the supplied export on the same date, in full or in relevant extracts, were `AGENTS.md`, the supplied M23 brief, and the following interfaces, test data and callers. The file inventory and filtered call-site searches were limited to the export. No issue page or history was consulted.

* `python/snel/lsm.py` (re-exports), `python/snel/formats/{__init__,cli}.py` (dispatch, summary, conversion, trust and solution catalogue), `python/snel/{core_campaign_fieldmodel,fluxstd}.py` (prediction and construction).
* `tests/test_{lsm,dfio_formats,formats_594,bom_387,w4_6_portability,calmodels,setjy_deferred,core_campaign_fieldmodel,fluxstd}.py`. Search also surfaced path or attribution references in `test_{spdx_headers,w4_5_release,run_hygiene}.py`. The data checks covered the `tests/data` inventory and the first two lines of `qa/{nvss.tsv,pybdsf.srl,racs.csv,sumss.tsv}`. These are other catalogue dialects. There is no standalone sky-model file for this unit in that inventory. F uses the actual inline sky data and constructors from the tests.
* `examples/{check_formats,c3a_models,simulate_df5_field,astrodeconv_sim,compare_df5o}.py` for call sites. External campaign inputs named by examples were not available here.

### Published conventions

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| W01 | public | Treat the interchange as a header followed by comma-delimited component rows. | W, File format, describes one component per line and a first row beginning `Format =`. |
| W02 | public | Use a declared column default for a blank cell. | W, paragraph below the example, says an empty field takes the column default. |
| W03 | public | The two documented shapes are POINT and GAUSSIAN. | W, Type, shows blank size and angle cells on points. |
| W04 | public | Position denotes the component centre. | W, RA and dec, gives hours with colons and degrees with dots, both with fractional seconds. |
| W05 | public | I is flux density in Jy at the reference frequency in Hz. | W, I and ReferenceFrequency, states the normalization and units. |
| W06 | public | Interpret the width fields in arcseconds and orientation in degrees. | W, MajorAxis, MinorAxis and Orientation, gives these units. |
| W07 | public | Coefficients run from first power upwards inside square brackets. | W, SpectralIndex, introduces the two ordered series. |
| W08 | public | An absent LogarithmicSI column denotes logarithmic mode. | W, LogarithmicSI, says true selects logarithmic, false ordinary and omission logarithmic. |
| W09 | public | In ordinary mode add the polynomial in `frequency / freq0 - 1` to I. | W, ordinary equation, has an additive intercept and no multiplier on the higher terms. |
| B01 | public | Accept the parenthesized header ending in `= format`. | B, 3C196 example, places it on a comment line and uses an empty frequency slot. |
| B02 | public | Read columns in the declared order. | B, after the Cygnus A example, describes ordered values, header defaults and application fallbacks. |
| B03 | public | Interpret a coefficient list as index, curvature, then higher curvature. | B, Spectral index, defines the ordered list for the reference frequency. |
| B04 | public | Accept Stokes columns and shape fields in the same catalogue. | B, Gaussian example, uses I, Q, U, V with both widths and orientation. |

## Public interface and shared numerical contract

Signatures below give positional order and keyword spellings. A slash between function names in prose groups separate calls. Text methods take strings. File methods take paths, including strings and `Path`. `rad` in a formula means conversion of degrees to binary64 radians.

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| I01 | probe | Provide mutable dataclass `Source(name, ra, dec, i, q=0.0, u=0.0, v=0.0, freq0=None, spi=(), emaj=0.0, emin=0.0, pa=0.0, errors={}, extra={}, log_si=True)`. | S point, all, kinds, mutate, equal. |
| I02 | probe | Provide mutable dataclass `Model(sources, freq0=None, ra0=None, dec0=None, name=None, attributes={})`. | S model, Mset, all. |
| I03 | probe | Each omitted dictionary is fresh. Keep supplied constructor values without parsing or validation. | S equal gives True False False False, all retains integers. |
| I04 | probe | Return a list of Sources from `load(path, default_freq0=None)` and `loads(text, default_freq0=None)`. | S load/loads/types, A default_freq0, P default. |
| I05 | probe | Provide `parse_format(line)` returning column indices and `parse_line(line, columns, default_freq0=None)` returning one Source. | S parse_format/parse_line, E line, A hdr. |
| I06 | probe | `load_html(path)` and `loads_html(text)` return Model. | S model, P bom0. |
| I07 | probe | `load_wsclean(path)` and `loads_wsclean(text)` return source lists for Crystalball interchange. | S types, P bom2, F locale. |
| I08 | probe | `load_bbs(path)` and `loads_bbs(text)` return source lists. | S types, P bom3, bom5. |
| I09 | probe | `dumps_html(sources, freq0=None, ra0=None, dec0=None, name=None)` returns str and takes the iterable itself. | R all, single, empty, S html opts, html model raises TypeError. |
| I10 | probe | `dumps_ascii(sources)` and `dumps_wsclean(sources, pad_spectra=True)` return str. | S dumps, P pad_spectra, E ws. |
| I11 | probe | Keep `kind_of(path)`, `load_any(path)`, `save_any(sources, path, kind=None)`. | S arity, P kind, explicit, suffix. |
| I12 | probe | Preserve `snel.lsm` public re-export identity. | E shim, all nine True. |
| I13 | own | Keep importable `_ra`, `_dec`, `_extent` and `_float` bindings for the surviving shim. Their private calling signatures are outside the public probe boundary. | `python/snel/lsm.py` imports each. No surviving direct calls found. |
| I14 | probe | Angles in Source are radians, axes are FWHM, frequency Hz, I/Q/U/V are fluxes. | A file15, C col5, col10, F bbs, N unit tests. |
| I15 | probe | `source.gaussian` is true when either width is nonzero, independent of pa. | V first, null, plain, S cast, R B and C. |
| I16 | probe | `source.flux(frequency)` with empty spi returns I itself on scalar or zero-dimensional input, and a constant array with the input shape and I's inferred dtype otherwise. | V plain int and vector, E n. |
| I17 | probe | For nonempty spi use a float array of frequencies and ratio `r = frequency / freq0`. Ordinary flux is `i + sum(spi[j] * (r-1)**(j+1))` in ascending order. | N fluxFalse power, V tie at 8 gives −6.15. |
| I18 | probe | Log flux is `i * exp(sum(spi[j] * ln(r)**(j+1)))` in ascending order with NumPy operations. Keep the input coefficients unchanged. | N exponents log-series and spectral-* ln-exp matched 80 values each. Direct power forms differed. |
| I19 | probe | Apply no extra positivity guard during flux evaluation. | V none TypeError, zero inf, neg nan, E flux-negative. |
| I20 | probe | `direction_cosines(ra, dec, ra0, dec0)` accepts float-convertible arrays or scalars and broadcasts. Return `(cos(dec)*sin(ra-ra0), sin(dec)*cos(dec0) - cos(dec)*sin(dec0)*cos(ra-ra0))`, multiplying left to right. | V dir, broadcast, E dcscalar, S dtype, N l/d and m/first matched 900. |
| I21 | probe | `components(sources, phase_centre)` takes a pair in radians and preserves source order. Empty input raises ValueError `no sources`. | V empty-table, mixed-table. |
| I22 | probe | Return an ordered mapping with `lm` float64 [n,2], `kind` uint8 [n], `flux` float64 [n], `coeffs` float64 [n,k], `log_poly` bool [n], `ref_freq` float64 [n], `gauss_shape` float64 [n,3]. | V arrays, F records. |
| I23 | probe | Use the direction pair, integer Gaussian flag, raw I, log_si and the raw triple (emaj,emin,pa), even for points. | V single-table has shape row (0,0,0.9), mixed-table. |
| I24 | probe | Set k to at least 1 and otherwise the longest spi, padding on the right with zeros. | S table, V mixed-table, raw-table width 10. |
| I25 | probe | Use freq0 or 1.0 for a falsy reference. | V ref gives [1,−2,1,123] for [0,−2,None,123]. |
| I26 | probe | `summary(sources)` returns `components`, `gaussians`, `polarised` counts. Count a row once if any Q/U/V is nonzero. | V mixed, sep, S summary, F pol. |
| I27 | probe | `reference_frequencies_hz` is sorted, unique and omits falsy references. `max_spectral_terms` is the maximum raw length or zero. | V frequency gives [−1,2,4,10] and 10, V empty. |
| I28 | probe | `total_flux_jy_at_freq0` sums unscaled I with NumPy reduction, empty 0.0. | N summary-test gave 84.0 versus Python 100.0, V empty. |
| I29 | probe | `brightest` is the name at the first NumPy maximum of signed I or None for no rows. | V mixed chooses first on −7 tie, E sumnan chooses index 1, V empty. |

## Paths and conversion

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| P01 | probe | File readers decode UTF-8 with a leading BOM allowed. Invalid UTF-8 raises UnicodeDecodeError. | P bom0–5, decode, bad. F compares plain and BOM tables. |
| P02 | probe | `kind_of` tests the lowercased filename. `.lsm.html` and `.html` select `tigger-html`. | P suffix .lsm.html and .HTML, including nonexistent files. |
| P03 | probe | `.lsm` and `.lsm.txt` select `tigger-ascii` regardless of contents. | P suffix, including a WSClean header. |
| P04 | probe | `.skymodel`, `.bbs` and `.sky` select `bbs`. | P suffix, sky. |
| P05 | probe | `.wsclean` selects `wsclean`. | P absent.wsclean, suffix. |
| P06 | probe | For any remaining `.txt` use `wsclean` only if existing decoded text begins, after whitespace, with case-insensitive `format`. The equals sign is unnecessary. | P sniff2–4, 7–17, start0–11. A leading comment selects ASCII, even before a valid list. |
| P07 | probe | Other `.txt` paths including new, empty and HTML content select ASCII. | P absent.txt, sniff0, sniff5, absent.wsclean.txt. |
| P08 | probe | Other suffixes raise ValueError `unknown sky-model format for {path}`. | P .htm, .cat, .npy, .DicoModel, .csv and no suffix. |
| P09 | probe | Expose `READERS` with the five observed keys in order. HTML entries return the sources, `.skymodel`/`.bbs` use load_bbs and `.wsclean` uses load_wsclean. | S readers, P readers and bom. `.sky` is handled by dispatch. |
| P10 | probe | `load_any` dispatches by kind and always returns the source list, discarding HTML model metadata. | P load1–5, bom0. |
| P11 | probe | `save_any` uses explicit kind if provided, otherwise identifies the destination, including existing .txt contents. | P explicitNone retains WSClean, explicit overrides, override True on .ext. |
| P12 | probe | Write only the three exact kinds `tigger-html`, `tigger-ascii` and `wsclean`. Other explicit values and BBS raise ValueError `{kind} is read only`. | P explicitbbs, explicithtml, explicitascii, explicitbad. |
| P13 | probe | For HTML save, supply the first truthy source freq0 as model reference or None. Leave centre and title unset. | P saved0–8, diff. [7,8] gives 7 and [None,9] gives 9. |
| P14 | probe | Replace the destination with UTF-8 text, LF endings and no BOM. Return its Path and require an existing parent. | P bytes.*, none, save.*. |

## Tigger ASCII

The literal default format, with one space between fields, is

```text
name ra_h ra_m ra_s dec_d dec_m dec_s i q u v spi rm emaj_s emin_s pa_d freq0
```

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| A01 | probe | Export the above `DEFAULT_FORMAT`, `MAX_SPI_TERMS = 9` and `ANGLE_UNITS` in order `rad,d,m,s` with multipliers 1.0, 0.017453292519943295, 0.0002908882086657216, 4.84813681109536e-06. | S constants. |
| A02 | probe | `parse_format` removes the exact leading `#format:` if present, splits on whitespace and preserves case. A bare column list works. | A hdr, more. Direct leading spaces before the prefix leave a literal prefix token. |
| A03 | probe | Remove one trailing three-dot suffix from each token and map tokens to zero-based indices. | A more `c....` gives `c.`, E fmt1–4. |
| A04 | probe | Reject empty declarations and duplicate normalized names with ValueError `empty lsm format line` or `duplicate lsm column {name!r}`. Defer required fields to row parsing. | A hdr, E fmt0, F invalid3. |
| A05 | probe | Only a stripped **first physical line** starting with exact `#format:` changes the default. No space is required after the colon. | A file2–4, file8–11, plus0–1, E asc2. |
| A06 | probe | Ignore blank and stripped hash-prefixed lines. Preserve duplicates and order. No rows gives an empty list. | A file0–1, file8, file13, file16. |
| A07 | probe | Split a data line on whitespace. All declared positions must exist. Ignore surplus tokens even after an ellipsis field. There is no inline comment stripping. | A file5–7, cols26, plus9, plus11, E asc0, asc11. |
| A08 | probe | Short rows raise ValueError `lsm line has {count} fields, format needs more`. `loads` prefixes row ValueErrors with `lsm line {physical number}: ` starting at one. | A line, file7, E asc10 at line 5, F invalid2. |
| A09 | probe | Missing name becomes the empty string. Require lowercase i and convert i/q/u/v by float, defaulting absent q/u/v to 0.0. | A cols0, 11, 22, 28–29. Missing i gives `lsm format lacks the flux column i`. |
| A10 | probe | RA precedence is ra_h, ra_d, ra_rad. For hours use `rad((h + m/60 + s/3600)*15)` with absent parts zero. A negative h does not negate the remaining summands. | A cols6–7, plus3, E asc4–6, N left.rad. |
| A11 | probe | Convert ra_d directly from degrees, ignoring minutes/seconds. Use ra_rad directly. Absence raises `lsm format lacks an RA column (ra_h, ra_d or ra_rad)`. | A cols1–5, E asc14. |
| A12 | probe | Prefer dec_d. Use its text sign, even `-0`, on `rad(abs(d) + m/60 + s/3600)`. Missing parts are zero. Otherwise use dec_rad unchanged. | A cols5–7, plus5, E asc3–6, N left.rad, F lsm. |
| A13 | probe | Missing declination raises `lsm format lacks a Dec column (dec_d or dec_rad)`. No coordinate bounds or blanket finite checks apply. | A plus4, cols8–10. |
| A14 | probe | For each of emaj, emin, pa choose the first present suffix `_rad`, `_d`, `_m`, `_s` in that order and multiply by ANGLE_UNITS. Default zero. | A cols12–14, plus7, E asc13, N unit. |
| A15 | probe | Assemble spi, spi2 through spi9 with zero for missing terms and strip only trailing zero terms. A lone zero yields the empty tuple. | A cols15–17, 25. Gaps are significant. |
| A16 | probe | Use float freq0 when supplied, otherwise default_freq0. A nonempty spectrum with no reference raises `source {name!r} has a spectral index but no freq0`. | A cols18, plus6, E asc16, P default, F invalid1. |
| A17 | probe | Apply the validation below with context `lsm`. Missing spectrum permits zero, negative or nonfinite frequency. | A cols19–21, 24, F bad-line0–2. |
| A18 | probe | Store any `*_err` as a float under the full prefix in errors without unit conversion or sign changes. | A cols11, 27, 32 and E asc8. `emaj_s_err` gives key `emaj_s`. |
| A19 | probe | Unrecognized fields become extra strings, including rm, spi1, spi10, bare emaj/emin/pa and log_si. Recognized but superseded coordinate/axis fields are consumed. | A file15, cols7, 12, 14–16, 31, plus8. |
| A20 | probe | ASCII output starts `#format: name ra_rad dec_rad i q u v`, then as many `spi spi2 spi3 …` columns as the maximum supplied length, then `freq0 emaj_rad emin_rad pa_rad`. Include header even when empty. | S dumps_ascii, A loss, long, R ascii-empty. Writer can exceed nine. |
| A21 | probe | Emit rows in that order, single spaces, float text including .0 for integers, zero right padding, missing frequency 0.0, LF after each line. | A loss and long, R ascii-log. |
| A22 | probe | Omit errors, extras and log_si in ASCII output. | A loss, F default and ordinary. |
| A23 | probe | Empty names or names containing a literal space raise ValueError `source name {name!r} cannot be written as Tigger ASCII`. Hash, tab, newline, comma and apostrophe are emitted as supplied. | A name*, E ascname*. |

### Validation shared by ASCII and WSClean

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| X01 | probe | Once trailing zeros have been removed, require positive finite freq0 only for nonempty spi. Fail before the axis check. | E asc9, C spec3, 15–16, extra22, F invalid4–5. |
| X02 | probe | This ValueError reads `{context}: source {name!r} has a spectral index and freq0 {value}; the reference frequency must be positive and finite` except for A16. | F invalid4–5, bad-line0–1, C col18 gives None. |
| X03 | probe | Reject negative or nonfinite emaj or emin in radians with ValueError `{context}: source {name!r} has {axis} {value}; a Gaussian axis (FWHM) must be finite and not negative`. | F invalid6–7, bad-line2. |
| X04 | probe | Let unequal, reversed or single nonzero axes through. No equivalent validation applies to pa or the coefficients. | C col10–11, spec14, 21, A cols23, 25. |

## Crystalball / WSClean and makesourcedb / BBS

The exact one-line `WSCLEAN_FORMAT` constant has no newline. The writer adds one.

```text
Format = Name, Type, Ra, Dec, I, SpectralIndex, LogarithmicSI, ReferenceFrequency, MajorAxis, MinorAxis, Orientation
```

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| C01 | probe | For WSClean discard blank and stripped hash-comment lines before numbering. Header is logical line 1. | C h8, r13, short reports line 2, extra23 reports line 3. |
| C02 | probe | No remaining WSClean lines raises ValueError `empty WSClean source list`. Require a case-insensitive Format declaration, otherwise `not a WSClean source list (no Format line)`. | C empty, hash, h0–9, head7–10. |
| C03 | probe | Accept `Format=` with optional whitespace around the equals sign, strip the prefix and keep the rest as the declaration. Header alone gives []. Bare `Format` also yields [] alone or KeyError Ra with one cell. | C h2–3, h14, only, bare2–3, end0–2. |
| C04 | probe | For BBS skip blank lines and ordinary hash comments, recognizing the legacy parenthesized declaration even inside a hash comment. | C h6–8, head3–4, head11, bare4–7. |
| C05 | probe | BBS also accepts the case-insensitive `Format = fields` form. A hash before this forward form comments it out. | C h2–3, head0–2, head6. |
| C06 | probe | BBS empty or comment-only input returns []. Data before a recognized header raises ValueError `BBS sky model lacks a format line`. | C empty, hash, h0, bare0–3, bare8. |
| C07 | probe | Split both declarations at commas, trim tokens and keep field names case sensitive. A second forward declaration in the data is a row. | C h4, h13–19, col4. |
| C08 | probe | Parse `field = 'value'` as a default for a missing or empty field. Plain or double-quoted assignments do not set this default. A comma inside a quoted header default still splits it. | C col12–16, col25, opt18, extra9–10, extra15–16. |
| C09 | probe | Strip cells, splitting on commas except when the next square bracket to the right is a closing one. Preserve commas in bracketed values. Do not apply CSV string quoting, strip inner spaces from names or strip inline comments. | C r12, r15–16, r20, spec13, extra8, extra12, E si16–18. |
| C10 | probe | Repeated field names take the last value. WSClean requires exactly the declared cell count including trailing empties. | C h15, opt14, opt23, end4. Error `WSClean line {n} has {actual} fields, expected {declared}`. |
| C11 | probe | BBS ignores surplus cells and supplies defaults or blanks on the right of short rows. | C r10–11, h15, col13, extra16. |
| C12 | probe | Keep source order, spelling, punctuation and repeated names. | C r14–15, r20, recipe. |
| C13 | probe | Require exact Ra and Dec fields for populated rows. Missing keys raise KeyError. Bad numeric text and missing tuple parts raise ValueError. | C col3, h13, r18, ang2, E loads_wsclean5–6. |
| C14 | probe | Only case-insensitive exact GAUSSIAN uses shape columns. Treat absent, blank or other Type as a point, ignoring even invalid shape cells. | C r3, r5–8, col0, col9–11, col23, G, GAUSS, gaussian2, shapelet, disk. |
| C15 | probe | For a Gaussian use `rad(float(cell)/3600)` for each axis and `rad(float(cell))` for orientation. Missing/blank values independently default to zero. | C col10–11, extra4–7, N divide. |
| C16 | probe | Convert SpectralIndex to a float tuple, removing edge square brackets and surrounding whitespace, splitting remaining nonempty content by commas. A scalar is a one-term sequence. | C spec0, 10, 14, opt21, E si5–7, si17–18. |
| C17 | probe | Empty contents mean no spectrum. An empty element within a nonempty list or a space-separated pair raises a float ValueError. | C spec11–12, 17, opt22, end3. |
| C18 | probe | Remove trailing numeric zeros only. Preserve interior zero, nonfinite terms and lengths beyond nine. | C spec0, 3, 14, 18, opt7, end6. |
| C19 | probe | Read coefficients in their given basis without converting higher terms for either reader. | C recipe gives (−0.56,−0.05212), spec22 gives (1,0.1), N exponents. |
| C20 | probe | A leading BOM on an in-memory string may break header recognition. Strip it at the file boundary. | C h12, A file9, P bom0–5. |

### WSClean-specific fields

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| W10 | probe | Missing Name becomes `""`. Require I and parse it as a float, even when empty. | C col1–2, r4, r9, r17. |
| W11 | probe | Split Ra at colons into exactly three floats. Split Dec at the first two dots, keeping decimal seconds. Decimal degrees alone do not work. | C ang0–5, ang9–14, E loads_wsclean2–6. |
| W12 | probe | For positive magnitude use `(a/z + b/(60*z) + c/(3600*z))*pi` in that order, z=12 for RA and 180 for Dec. Apply a leading minus to the whole angle, including negative zero. | N parts0 alone matched all 80 for each axis. C ang6–9, E loads_wsclean0–4. |
| W13 | probe | Do not normalize or bound parsed hours, degrees or minutes. | C ang7 gives RA 6.815510729037857 and Dec 1.6846839571057057. |
| W14 | probe | ReferenceFrequency is float if present and nonblank, otherwise None. Explicit zero stays zero. Apply X01–X04 with context `WSClean line {logical number}`. | C col17–19, col21, spec2, spec15–20, extra22. |
| W15 | probe | With a LogarithmicSI column only case-insensitive `true` selects log mode. An unfilled blank, `1` or `T` selects ordinary mode. | C spec4–9, opt11–13, E si10. |
| W16 | probe | Retain nonempty unconsumed cells in extra as strings if their key is **not a substring** of WSCLEAN_FORMAT. This also excludes short coincidental substrings. | C col5, col22, extra14, E SI5 and substrings. Q/U/V survive only as extras. |

### BBS-specific fields

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| B05 | probe | Skip records lacking a nonempty Name, including patch headings. Never require an earlier patch declaration. | C r1–4, col1, col6, col8, F bbs. |
| B06 | probe | For nonempty Patch, name the row `Patch:Name` and set `extra["Patch"]`. Prefix even a name already containing the patch. | C col6–8, extra2 and extra17. |
| B07 | probe | Accept plain numeric degrees in either position. A dotted triple is degrees, minutes and seconds, with an optional decimal remainder. | C ang0–1, ang4, extra0, extra19, E loads_bbs8–9. |
| B08 | probe | For colon triples take RA in hours, Dec in degrees. Convert `rad((a + b/60 + c/3600)*scale)`, with scale 15 only for colon RA. Apply leading sign to the whole angle. | C ang3, ang6, extra20, N left.rad. Dec −20:30:00 gives −0.35779249665883756. |
| B09 | probe | Read I/Q/U/V as numbers with absent and empty fields zero. Ignore other columns except the documented mappings here. | C r9–11, col2, col5, col22, extra27 ignores rotation fields. |
| B10 | probe | Map blank or numeric zero ReferenceFrequency to None. Negative and nonfinite values survive. No WSClean frequency or axis validation. | C spec15–20, opt16–17, extra22. |
| B11 | probe | When the main index list initially has no terms, collect nonempty `SpectralIndex:N` values sorted by integer N, closing gaps. Ignore SpectralIndexDegree. | C col20, opt0–7, opt24, E loads_bbssi0, 1, 13–14. Nonnumeric N raises ValueError. |
| B12 | probe | A nonempty main list, even [0], takes precedence before zero trimming. | C opt3–4, E loads_bbssi2–3. |
| B13 | probe | Only case-insensitive `false` selects ordinary mode. Absent, blank, 0, no, F and arbitrary other values select log mode. | C spec1–9, opt11–13, E loads_bbssi4. |

### Component-list writer

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| W17 | probe | Write the header above and LF even for empty input. Each source contributes one comma-delimited line with no separator spaces and a final LF. | S format, R ws-empty, ws-mix. |
| W18 | probe | Reject a comma in a name with ValueError `source name {name!r} contains a comma`. Leave other text unchanged including spaces, hash, empty and newline. | N wsname*, edge. |
| W19 | probe | Use uppercase GAUSSIAN according to I15, otherwise POINT with three trailing empty cells. | R ws-mix, S dumps_wsclean. |
| W20 | probe | For right ascension use `(ra % (2*pi))*12/pi` hours. For declination use `abs(dec)*180/pi` degrees with explicit sign, including −0.0. | R ws-mix, N sec 2, sec 3, edge. |
| W21 | probe | Separate integer units, then minutes from fractional units times 60, then seconds from the remaining fraction times 60. Use at least two digits per whole part, 10 RA second decimals, 9 Dec second decimals and zero padding. | S 03:49:10.9870831398 and −11.27.32.961249419, N split matched 900 strings per axis. |
| W22 | probe | Carry seconds rounding to 60 into minutes, then carry minutes and wrap RA at 24. | N edge just below 2π gives 00:00:00.0000000000 and just below π/12 gives 01:00:00.0000000000. |
| W23 | probe | Emit I, coefficients and reference as decimal floats. Use 0.0 for absent reference. Join coefficients without spaces in square brackets and emit lower-case true/false. | R ws-mix, N edge. |
| W24 | probe | Default to right-padding coefficients with 0.0 to the longest length, using [] when all empty. With pad_spectra false print actual lengths. | R ws-mix, E ws, A ws-false. |
| W25 | probe | Emit only the declared fields. Drop Q/U/V, errors and extras. | F default and pol, R ws-mix. |
| W26 | probe | For a Gaussian start from `degrees(angle)*scale`, scale 3600 for axes and 1 for pa. Keep it if C15 converts back exactly. Otherwise use a nearby representable float that converts back exactly if one exists, falling back to the nominal value. | N counts, shift and nearest. On 900 values, nominal mismatched emitted axes 45 times and angles 46 times. |
| W27 | own | For reproducibility, test the nominal float, then neighbors at distances 1 and 2 ULP in increasing distance, lower first. This specifies tie order where the probes cannot discriminate. | N maj-nearest-1 missed four, maj-nearest-2 and pa-nearest-2 matched all 900. |
| W28 | probe | Supply reusable source sequences. A one-shot iterator to the default padded list or ASCII writer can leave only the header. | S dumps_wsclean-iter 117 and dumps_ascii-iter 68, dumps_html-iter 1135. |

## Tigger lsm.html writer

The following is a wire template for T01, taken from S `dumps_html` and R `empty`. Each physical line ends with LF including the last. A brace token stands for zero or more **whole lines**, including their LF. Remove an unused token line completely. There is exactly one empty line after the plot styles table. The record for S `dumps_html` is the exact single-point example with escaped newlines and spaces. R `all` covers a full row and the optional properties.

```html
<HTML><BODY mdltype=SkyModel>
{TITLE}
<H1>Source list</H1>
<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>
{ROWS}
</TABLE>
<H1>Plot styles</H1>
<TABLE BORDER=1 FRAME=box RULES=all CELLPADDING=5>
<A mdltype=dict mdlattr="plotstyles" ></A> </TABLE>

<H1>Other properties</H1>
{FREQUENCY}
{CENTRE}
</BODY></HTML>
```

For T02–T06, G is a tag, T a runtime type, K an optional attribute, V a literal, L a visible label and X the displayed value. In the inline patterns `␠` means exactly one space. Square brackets around an attribute clause in the description indicate optionality and are never printed.

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| T01 | probe | Preserve the envelope, headings, tables, empty plotstyles and LF layout above, independent of the number of rows. | S dumps_html, R empty and minor. |
| T02 | probe | An atomic cell is `<G mdltype=T mdlval="V"><A>L:X</A> </G>␠`. For a named cell insert `mdlattr="K"␠` immediately before mdlval. | S name, R all I_err, D row6. |
| T03 | probe | Use unquoted type names and normal displayed values. Numeric, bool, None and complex literals retain their Python scalar spelling and type. Convert NumPy scalars to their ordinary scalar forms. | R all B has int 0, R single NoneType, D row7 and row11. |
| T04 | probe | A string literal is surrounded by single quotes. Prefix embedded single and double quotes with one backslash. Leave other characters and the display text raw. | D row10, name/back pairs include `A'B`, `A"B`, newline, backslash and entities. |
| T05 | probe | A composite opens `<G mdltype=T >` or `<G mdltype=T mdlattr="K" >`. If labeled, begin its contents with `<A>L:</A>␠`. Concatenate child cells and end `</G>␠`. | R all Position, shape, spectrum, D row8. |
| T06 | probe | Each source gives `<TR mdltype=Source >` followed by TD cells, then `</TR>\n\n`. Keep source order. Use A for children of TD and nested components. | R all and minor. |
| T07 | probe | Begin each row with an unnamed str TD labeled name, unnamed Position TD and unnamed Polarization TD, in that order. The last two have no visible introducer. | S dumps_html. |
| T08 | probe | Position contains unnamed ra and dec in radians. Append named dec_err then ra_err if present in errors under dec and ra respectively. | R all, D row12 emits even 0.0. |
| T09 | probe | Polarization always contains unnamed I,Q,U,V in that order, followed by present named I_err,Q_err,U_err,V_err in that order from lowercase error keys. | S dumps_html, R all, D row12. |
| T10 | probe | For a Gaussian append a Gaussian TD named and labeled shape with unnamed ex, ey, pa from emaj, emin, pa in radians. Append any ex_err, ey_err, pa_err in order from emaj, emin, pa errors. | R all includes one zero width and the three errors. |
| T11 | probe | For nonempty spi append a SpectralIndex TD named and labeled spectrum after shape, with unnamed spi and freq0. Emit even a zero index and even a None frequency. | R all, html-missing, D row13–14. |
| T12 | probe | One term is scalar. Two or more use an A of type list labeled spi with unnamed children labeled 0,1,… . Preserve zeros and ignore log_si. | R all and minor, D row1, F ordinary. |
| T13 | probe | Append named spi_err only for a complete vector of error keys spi, spi2, … through the actual term count. Match the scalar/list convention. Ignore excess keys. | D row0–5 and 19–20. Partial errors omitted, complete zeros retained. |
| T14 | probe | A flat source gets no spectrum TD and loses its individual reference. The direct writer does not infer a model frequency. | R minor C, in-minor, F locale. |
| T15 | probe | Append extra items as named TDs in sorted key order except rm. Do not filter conflicting names or put rm in the flux. | D row6–9, row14, row18. |
| T16 | probe | For dict extras sort keys and emit named child cells. For list or tuple use the actual type and unnamed indexed child cells. Apply recursively. | D row8, row15. |
| T17 | probe | Other scalar types may be emitted even if unreadable on input. | D row16 bytes and row17 set then ValueError. |
| T18 | probe | A non-None model name, including empty string, gives a TITLE atomic cell named name with visible `Sky model: X`, then LF after the trailing space. | S html opts, R empty. |
| T19 | probe | A non-None freq0, including zero, produces `<P>`, a named A cell freq0 displaying `Reference frequency, Hz: X` and `</P>`, LF. | R single and all. |
| T20 | probe | If either centre coordinate is non-None emit one more P line with named A cells ra0 and dec0 displaying `Field centre ra: X` and `dec: X`. Missing partner is NoneType. | R single and empty. |
| T21 | probe | In T18–20 keep the space after the visible colon. In row labels place the value immediately after the colon. | S html opts, R all. |

## Tigger HTML reader

H builds its own small marked-up inputs, including non-table tags. Its output order is sources, freq0, ra0, dec0, name, attributes. An unnamed child contributes a positional value. A child with a nonempty mdlattr contributes a named value. A generic compound value below means a triple of type string, ordered positional list and named dictionary.

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| H01 | probe | Recognize HTML tags carrying mdltype regardless of the tag name. Ignore presentation text and untyped wrappers. Attribute names are case-insensitive, type names case-sensitive. | H root4, 6–7, 13, detail15–16, last9. |
| H02 | probe | Decode HTML entities in attributes once. Accept quoted and unquoted attributes and closed or self-closing atomic tags. | H root17, more15–17, last14, S model. |
| H03 | probe | Require the first completed unnamed top-level model value to have type SkyModel. Missing, wrong, named-only or unclosed root raises ValueError `no Tigger SkyModel in the file`. | H root0–3, 8, 11–12, 31, more0–2, last8. |
| H04 | probe | Process later markup for literal errors even when returning the first root. | H detail12 fails on a later invalid inline type. |
| H05 | probe | A present mdlval is inline data. For str, int, bool and complex keep the result of Python literal parsing without a type cast. For float cast the parsed literal to float. | H atomint, atombool, atomstr, literal3–7, 11–14. |
| H06 | probe | Inline NoneType produces None irrespective of text. | H atomNoneType, literal8. |
| H07 | probe | Refuse other inline types with ValueError `inline value for non-atomic Tigger type {T}`, including list, tuple, dict, bytes and unknown types. | H root20, atom*, D back16–17. |
| H08 | probe | Only parse safe literals, never execute expressions. Bare identifiers, nan, inf, ordinary arithmetic and calls raise ValueError. Malformed literal syntax can raise SyntaxError. | H meta6–10, literal0–2, 10, 15, F invalid8, D back. |
| H09 | probe | Without mdlval take child values. Both list and tuple yield positional lists. Dict yields the named dictionary. Other types yield the generic triple, even an unvalued str. | H meta1–2, 11, more13, 20, opt18. |
| H10 | probe | A duplicate attribute name takes the last value. An empty mdlattr counts as unnamed. | H meta4, opt16, last7, last13, detail24. |
| H11 | probe | SkyModel takes only direct positional Source children in order. Ignore other positional values. Named sources remain generic data. | H root9–10, 22, 30, meta5, more14, last5–6. |
| H12 | probe | Pull freq0, ra0, dec0 and name from root named values unchanged, default None. Drop plotstyles and pbexp. Put other names in attributes. | H meta0–4, detail11, keys. |
| H13 | probe | Assign the first three positional Source values to name, pos and flux. Named values override these. Ignore further positional values. Preserve name as supplied. | H root19, 25, 28, more22. |
| H14 | probe | Consume named shape and spectrum separately, treating None as absent. Keep remaining named source data in extra, even freq0, log_si, typecode or nested unknowns. | H opt0, 2, 6, 15–19, more6, 12, 22, keys. |
| H15 | probe | Position maps its first two unnamed values to ra,dec, then applies named overrides. Convert both to float. The compound type itself need not be Position. | H pos1–3, pos5, root16, root25. |
| H16 | probe | Flux maps positional I,Q,U,V with named overrides. Require float I, convert Q/U/V to float, defaulting missing fields to 0.0. Accept Flux, Polarization and other compound names. | H flux0–9, detail0–1. |
| H17 | probe | PolarizationWithRM additionally maps the fifth value to rm. Named rm overrides it. Copy flux rm to extra even if zero or conflicting. Do not infer reference frequency from the sixth value. | H more9–11, detail2, 19, last3–4 and 11. |
| H18 | probe | Copy named ra_err,dec_err from position and I_err,Q_err,U_err,V_err from flux to lowercase error keys without coercion. Ignore unrelated errors including rm_err. | H pos3, flux8, detail0, 8, last2, more24. |
| H19 | probe | Require type Gaussian for a supplied shape. Other compound types raise ValueError `unsupported Tigger shape {T}`. | H opt3 FITSImage. |
| H20 | probe | Map shape ex,ey,pa positionally with named overrides to emaj,emin,pa. Require all three. Map ex_err,ey_err,pa_err to errors under emaj,emin,pa. | H opt1, 4–5, 20, more5, 12, detail9. |
| H21 | probe | Map spectrum positional spi,freq0 with named overrides even for an unfamiliar compound type. spi is required. Convert a scalar to a singleton tuple, a list to a tuple, each term to float. Keep trailing zeros. | H opt7–12, opt21, more4, more18, detail3–4. |
| H22 | probe | Convert a supplied non-None spectral reference to float. Missing stays None even with a model frequency. Leave log_si True. Do not impose X01–X04 on HTML. | H opt5, 8–10, more18, last0–1, F ordinary. |
| H23 | probe | Map named spi_err scalar or sequence to spi,spi2,… in errors, retaining supplied values even when the length differs. Ignore separate spi2_err and freq0_err. | H more7, 23, detail5–7, 18. |
| H24 | probe | Missing required compound fields surface as KeyError, including pos before flux, dec, I, ey, pa, spi and name. Malformed scalar substitutes can raise TypeError. Abort the entire read on a bad source. | H root23–29, pos0, flux5 and 9, opt4 and 13–14, more3–5. |
| H25 | own | For damaged markup match the tested fail cases. Use nested tag boundaries, ignore ordinary text and never synthesize a missing close at EOF. No general HTML repair contract is assumed. | H root11–15, more16, detail17. |

## DDFacet and killMS direction catalogues

The common record is a packed NumPy dtype. In order, the fields are `Name:S200`, `ra:<f8`, `dec:<f8`, `SumI:<f8`, `Cluster:<i8`, `l:<f8` and `m:<f8`. Keep case and field order. This is the schema produced from Sources, not a restriction on records received from a user.

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| K01 | probe | Export `CLUSTERCAT_DTYPE` as the dtype above. | S constants and globals-type, K read0. |
| K02 | probe | `clustercat_from_sources(sources, phase_centre, cluster=None)` returns one record per row, retaining duplicates. Empty input yields a zero-length typed array. | K cat0–2, cluster. |
| K03 | probe | Put UTF-8 name bytes in the fixed 200-byte slot, truncating longer data. Accept an empty name. | K cat3–5 show `\xc3\xa9`, 200 Xs and empty bytes. |
| K04 | probe | Copy ra, dec, I into ra, dec, SumI. Compute l,m for the supplied centre by I20. No aggregation or frequency scaling. | K cat1, arg[2, 2] retains two rows, I values 2 and −1. |
| K05 | probe | Default Cluster is the zero-based row number even if an extra named cluster is present. Otherwise use NumPy integer field assignment semantics, including scalar and length-one broadcasting. | K cat1–2, arg[5, 3], arg[2], arg1.2, invalid strings. |
| K06 | probe | `read_clustercat(path)` accepts NumPy data with pickle disabled. Preserve dtype, shape and bytes even for non-record arrays, partial fields, additional fields and alternate precision. | K read0–9, object-containing input raises ValueError. |
| K07 | probe | A zipped NumPy archive passed directly to this reader yields the archive object. It does not implicitly select ClusterCat. | K npz gives NpzFile with key ClusterCat. |
| K08 | probe | `write_clustercat(path, records)` requires a record dtype. Unstructured arrays and a plain list of tuples raise ValueError `a cluster catalogue is a record array`. | K write1, write7, tuple. |
| K09 | probe | Write a standard NPY stream at the exact path, including when no extension is present. Return None. Preserve the supplied record layout. Disallow object pickle output. | K write0, 2–6 and 9 matched NumPy file bytes, write8 ValueError, paths includes other. |
| K10 | probe | The killMS solutions boundary accepts this dtype as ClusterCat. A separate empty SourceCatSub can have the same dtype. Preserve the caller's array across the archive. | F killms 0 and 1, read dict True True (0,). |
| K11 | own | Keep the CLI routing boundary. `.npy` summary reports row count and dtype. `.npz` goes to the existing killMS solutions API. | `python/snel/formats/cli.py` detect/summary/convert. No change to those callers is required. |

### DDFacet DicoModel

The public `DICOMODEL_GLOBALS` set contains these seven pairs, as reported by S globals. This is a compatibility allow-list for trusted input. No safety guarantee for arbitrary pickles is implied.

```text
collections                 OrderedDict
numpy                       dtype
numpy                       ndarray
numpy.core.multiarray       _reconstruct
numpy.core.multiarray       scalar
numpy._core.multiarray      _reconstruct
numpy._core.multiarray      scalar
```

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| K12 | probe | Keep `RestrictedUnpickler(stream).load()` and `restricted_load(stream)`, with only the globals listed above. | S globals, globals-type set, K class, protocol3–4, stream OrderedDict. |
| K13 | probe | A forbidden global raises pickle.UnpicklingError `global {module}.{name} is not allowed`. Do not retry using unrestricted loading. | K stream rejects builtins.complex. Protocols 0–2 reject _codecs.encode and 5 rejects NumPy _frombuffer on this fixture. |
| K14 | probe | Return one decoded object. Preserve arrays, numeric scalars, tuple keys, bytes, ordinary containers and OrderedDict, ignoring trailing bytes. | K stream, end returns 2, protocol4. |
| K15 | probe | Propagate malformed stream and default ASCII legacy-string decode errors. | K bad UnpicklingError and legacy UnicodeDecodeError. |
| K16 | probe | `load_dicomodel(path)` applies the restricted read to binary data and returns the object. Do not require a dict, reshape arrays, coerce keys or resolve a plain .npy string. | K load0–8, other0–2, F dico. |
| K17 | probe | `dicomodel_summary(d)` returns `type` from Type as given, default None, and `ref_freq` from float(RefFreq) if present, default None. | K sum0, 2, 5, 8, 10. Present None fails. |
| K18 | probe | `model_shape` is a list of int conversions from ModelShape, default []. | K sum1, 3, 7 gives [1,3] from 1.9 and string 3. |
| K19 | probe | `components` is the length of top-level Comp, zero when absent. Do not infer it from nested entries. | K sum0, 2, 4–6, summary1–2. None and scalar Comp fail. |
| K20 | probe | `keys` is the sorted list of strings for top-level keys. | K sum1 and sum9 with integer and string keys. |
| K21 | own | Keep the surrounding CLI's explicit trust requirement before summarizing any DicoModel. The file reader signature itself has no trust parameter. | `python/snel/formats/cli.py` summary, S load_dicomodel. |

## Fixture gate and measured baseline

F's recorded stdout is the receipt for the supplied export. It covers 15 sets and 45 source-list round trips. The phase centre is (5.14617966, −1.11198611) radians. Each digest covers the input Source representations and table, then the emitted UTF-8 bytes, read-back Sources and table of HTML (model freq0 1.3e9), ASCII and WSClean, in that order. These are fingerprints for triage. Use `--detail` for direct comparisons. That option emits ordered records with literal hex bytes, dtype strings and shapes. A change in dict presentation alone can change a fingerprint. Inspect the actual named values and arrays.

Within each conversion column, `=` means that the *before and after component tables* had equal keys, dtype strings, shapes and data bytes. `!` means that comparison failed. Following words name differing Source fields by value. A dash means no field difference was found. This distinction matters because the prediction table excludes errors, extras and Q/U/V. All conversions below completed. A lossy baseline remains part of the test.

| Set | Test data origin | HTML | ASCII | WSClean |
|---|---|---|---|---|
| lsm (3) | test_lsm TEXT | `!errors,freq0` | `=errors` | `!errors,ra` |
| default (1) | test_lsm headerless | `=extra` | `=extra` | `=extra,q,u,v` |
| extra (1) | test_lsm unknown column | `=-` | `=extra,freq0` | `=extra,freq0` |
| dfio (2) | test_dfio_formats lsm_sources | `=-` | `=-` | `!ra` |
| bbs (1) | test_dfio_formats patch | `=-` | `=extra` | `!extra,ra` |
| bom (2) | test_bom_387 SKY | `=-` | `=-` | `!dec,emaj,emin,ra` |
| bom-bbs (1) | test_bom_387 BBS | `=-` | `=-` | `!ra` |
| locale (1) | test_w4_6_portability UTF-8 | `!freq0` | `=-` | `=-` |
| flat (1) | test_formats_594 zero reference | `=freq0` | `=-` | `=-` |
| field (1) | test_core_campaign_fieldmodel file | `=-` | `=freq0` | `=freq0` |
| calmodels (2) | test_calmodels list | `=-` | `=-` | `=-` |
| pol (1) | test_calmodels HTML | `=-` | `=freq0` | `!dec,freq0,q,ra` |
| deferred (1) | test_setjy_deferred | `=-` | `=-` | `=-` |
| campaign (3) | test_core_campaign_fieldmodel constructors | `=-` | `=-` | `!dec,ra` |
| ordinary (1) | additional ordinary polynomial control | `!log_si` | `!log_si` | `!ra` |

F also records the four malformed ASCII loads, three invalid direct rows, four invalid WSClean rows and an inert nonliteral HTML call. The CLI converted two DFIO rows. The DFIO cluster catalogue at centre (5.146, −1.112) matched the NumPy file byte for byte and the reloaded data bytes. Its SHA-256 was `4d056c3c8fa3bfd10ffe13dfed969519d4abfb266a7185073917a87ebe958fac`. The DicoModel fixture's protocol-4 HMP component array matched the original bytes. The two synthetic killMS archives used seed 3. K covers other protocols, field layouts and failures. These are reference results only. No candidate implementation was tested.

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| G01 | own | Run F with the 0.7.0 box and the rebuilt candidate in separate isolated processes on the same host with matching dependencies. Compare every ordered input and reloaded table key, dtype, shape and raw byte in `--detail`. Require zero differences between versions. | Owner's fixture gate. Compare like readers and like conversions. The table above describes losses within 0.7.0. |
| G02 | own | For every sky fixture also compare names, order, Stokes values, reference, coefficient tuple, mode, shape, errors, extras and available model metadata. Check exact output text and file bytes against the reference including BOM reads. | F, R, D and P supply the cases. For direct BBS inputs round-trip via each writable format. BBS output must still fail. |
| G03 | own | Replay K and the binary part of F. Require equal record fields and bytes, DicoModel nested key/value types and array data, summary fields, CLI behavior and error classes/messages. Normalize only incidental addresses, paths and platform display differences. | No DicoModel emitter is part of M23. Use the test fixture's serialization as the input oracle. |
| G04 | own | In the complete checkout run the targeted tests for lsm, dfio_formats, formats_594, bom_387, w4_6_portability, core_campaign_fieldmodel, calmodels, setjy_deferred and fluxstd with the candidate. Keep the project's release gates separate. | Missing modules make this export unsuitable for an integrated pytest result. |
| G05 | pending | **Pending probe on glacier.** Have Tigger load each 0.7.0 HTML fixture and its candidate counterpart. Compare source count, order, names, I/Q/U/V, coordinates, point vs Gaussian, widths/angle and spectral coefficients/reference. Require the same components for representable input. Report any baseline failure or loss separately. | S Tigger ModuleNotFoundError. Run F `--tigger` in the authorized environment with Tigger installed for each version. Capture its version, per-source output and any errors. |
| G06 | pending | **Pending probe on glacier.** Verify Tigger handling of optional model centre, name, full and partial errors, nested extras, special characters and RM. Check a Tigger-saved point, Gaussian and polarized model back through both HTML readers. | No Tigger runtime here. Use R and D inputs, a real Tigger-generated sample and the same field comparisons. Do not infer acceptance from self-read. |

## For a later fix

These are discrepancies or losses to preserve in the compatibility pass. The observed mechanisms explain the differences at the interface. The underlying implementation history is unknown.

* W and B both specify base-10 logarithmic series. C19 and I18 retain the given coefficients and use natural logs. For I=1, r=10 and coefficients [0,1], the manuals give 10 and the observed law gives `exp(ln(10)**2)`. A lone first-order index cannot distinguish the conventions.
* B says colon-separated Dec implies hours. B08 treats it as degrees. B also describes Name, Type, Ra and Dec as mandatory. B05 and C14 silently skip an unnamed source and allow an absent Type. B describes polarization through rotation measure, angle and fraction. C extra27 shows that those fields are ignored.
* W describes unique component identifiers and two shape types. C12 and C14 keep duplicates and flatten unsupported types to points. W16 filters unknown fields by substring, which loses some unrelated columns. C08 breaks multi-value quoted defaults. B10 admits invalid references and dimensions rejected by WSClean.
* T04 can produce HTML that fails self-read on double quotes or newlines. Entities and escapes can alter names. T13–T15 lose partial errors, flat-source references, rotation measure and ordinary mode. A21–A23 can lose data or create unreadable rows. W20–W26 can change angles and discard polarization. The exact failures are retained in D, A, N and F.
* P06–P13 make .txt inference depend on existing content, while a leading comment masks a WSClean header. K13 rejects some otherwise ordinary NumPy serializations. Any future change to accepted data types needs its own review.

## For the coordinator

The export contains inline fixtures and no independent standalone Tigger, Crystalball, DDFacet or killMS observation products. F and K define the available baseline. Include any additional release fixtures in G01–G03 if supplied later. The Tigger decision is open under G05–G06. No private helper was invoked. There is no direct caller here beyond the four imports in I13. This note and its probes are the whole handoff. Glacier owns the index and commit.

## Amendments from review 5 (2026-12-29), binding

Copied from the fifth clean-room review as written. Where it says "paste", the text below is the rule; it wins over the rows above.

All 12 probe scripts ran on Linux and give the recorded results. The differences are Python 3.13 wording, paths, object addresses, and counts for rejected power formulas. The chosen formulas still give no mismatch.

It covers Tigger text and HTML, WSClean and Crystalball lists, BBS, DicoModel and cluster catalogues, so it is the full rewrite the plan asks for.

**G05 settled** with `astro-tigger-lsm` 1.8.0 from PyPI. Paste: "Tigger loads every HTML fixture written by 0.7.0, with the same number of sources, order, names, fluxes, positions, shapes, reference frequency and spectral terms. Gate: the new writer's files give the same Tigger output."

**G06 settled** with a model made and saved by Tigger. Paste:

- "Points, polarised sources, Gaussians, spectral terms, tags and nested tags saved by Tigger read back with the same values, including names with accents, `&` and `<`."
- "A source with a rotation measure but no spectrum reads back with `extra={'rm': value}` and `freq0=None`. The reference frequency of the rotation measure is lost. Keep this, and list it for a later fix."
- "A model centre set in Tigger is accepted and ignored."
- "A model name that contains a double quote makes the 0.7.0 HTML reader fail with SyntaxError. List it for a later fix. The new reader may raise ValueError instead."

The second and last lines are small faults in 0.7.0. The gate should allow a clearer error on the last one.
