# M18 · setjy manual spectra and calibrator models

**Issue #287 · spec writer · 2026-12-28 · partial freeze.** The observed contract is for the
Windows PyPI release snelkat 0.7.0. The supplied main export still has callers and tests
for this unit. There are two blockers to signing off the whole specification.

1. **The two baselines disagree.** At 3 GHz, the wheel writes 10.28019 Jy for the
   `pb2013_xcal("3C286")` model, measured as half the sum of XX and YY. The main
   test requires 9.908513069152832 Jy. The wheel uses the 1.47 GHz manual intensity
   law of `caracal_xcal` for this source. Main requires the PB2017 intensity law
   and calls `nrao_xcal`, absent from the wheel. The different reference frequency
   and normalisation applied to the spectral coefficients explain the discrepancy.
   This is a change in the contracted spectrum. Keep the wheel result as the
   measured reference. No authority here to change defaults or waive either gate.
2. **The CASA run is pending.** The exported `tests/data` inventory (99 files)
   contains table fragments, an MSv4 zip and other fixtures, but no identifiable
   setjy MS or saved setjy MODEL_DATA. The executable calibration tests construct
   small MSs. Their replicas below give additional pinned inputs. Obtain the named
   `tests/data` cases or confirmation of the intended fixture set before closing
   the original gate.

## How to use the evidence

One normative statement per numbered row. **P** means public, **B** a black-box
observation, **O** own (including requirements from callers and tests), **W**
pending probe. Only those rows count. Read W as a question to resolve, never as
permission to emulate an assumed CASA result. Parentheses around a single
coefficient with a trailing comma denote a one-element tuple. Numeric arrays
in the examples are in channel order. In receipts, keys in quotes are strings.

All public citations in the P rows refer to the dated URLs below. The evidence
column identifies the public sentence or equation in paraphrase. B rows give
the probe label and relevant stdout, sometimes rounded for display. Script
inputs, tags and commands are part of this note. All wheel measurements were
made here on 2026-12-28 with Python 3.12.12, NumPy 2.5.5 and Astropy 8.0.3,
four Rayon threads. No repository implementation of the unit was available.

| Key | Public document and locator | Fetched |
|---|---|---|
| D | [CASAdocs, setjy, signature, Parameters and Description](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.imaging.setjy.html) | 2026-12-28 |
| C | [CASAdocs, Synthesis Calibration, model visibility specification and flux density scale calibration](https://casadocs.readthedocs.io/en/stable/notebooks/synthesis_calibration.html) | 2026-12-28 |
| F | [Perley & Butler 2013, An Accurate Flux Density Scale from 1 to 50 GHz](https://arxiv.org/pdf/1211.1300) | 2026-12-28 |
| L | [Perley & Butler 2013, Integrated Polarization Properties, Table 3, p. 8](https://arxiv.org/pdf/1302.6662) | 2026-12-28 |
| J | [Perley & Butler 2017, An Accurate Flux Density Scale from 50 MHz to 50 GHz, eq. 1 and Table 5, pp. 6–7](https://arxiv.org/pdf/1609.05940) | 2026-12-28 |
| R | [Reynolds, 29 July 1994, AT/39.3/040, A Revised Flux Scale for the AT Compact Array, Polynomial Fit to the Data](https://www.atnf.csiro.au/observers/memos/d96783~1.pdf#page=1) | 2026-12-28 |
| SM | [CASAdocs simulator, open, setconfig, setspwindow, setfeed, settimes and observe](https://casadocs.readthedocs.io/en/stable/api/tt/casatools.simulator.html) | 2026-12-28 |
| TB | [CASAdocs table, column access](https://casadocs.readthedocs.io/en/stable/api/tt/casatools.table.html) | 2026-12-28 |

| Probe key | Script in this export | Output convention |
|---|---|---|
| S | [surface.py](results/mit-spec-m18/surface.py) | `configN` and `manualN` index the two input lists from zero. Other labels name calls, constants and errors. |
| N | [spectra.py](results/mit-spec-m18/spectra.py) | `flat` through `noindex` use 0.8, 1, 1.5 and 2 GHz, 2 Jy at 1 GHz, then a 1.01 frame ratio. `pivot` tests Table 5 precision. |
| M | [fixture.py](results/mit-spec-m18/fixture.py) | `bytes` identifies a whole column. `receipt`, `fieldN`, `refN` and named cases exercise MS semantics. |
| A | [oracle.py](results/mit-spec-m18/oracle.py) | `sample` gives wheel Stokes values with ratio 1 or exceptions. `casa` and paired `replay` await glacier. |

## Public model and provenance of numbers

| ID | Rule | Public basis |
|---|---|---|
| P01 | Set calibrator model visibilities before solving gains. | C, model specification says to set the calibrator models before calibration. It assigns secondary scale transfer to fluxscale. |
| P02 | An explicit point model is at the field phase centre. | D, Description gives the point location in the absence of an image. |
| P03 | Use Jy and the order I, Q, U, V. | D, fluxdensity parameter and the 1 Jy example specify the order and units. |
| P04 | Sample each selected channel with `scalebychan=True`. | D, scalebychan distinguishes per-channel and per-window scaling. |
| P05 | A materialised model uses MODEL_DATA. | D, usescratch describes the on-disk column. |
| P06 | The implicit point source for an unset field is unpolarised 1 Jy. | C, model specification states the fallback in calibration solving. |
| P07 | For frequency ν, reference ν₀ and ratio r = ν/ν₀, I = I₀ r raised to the polynomial exponent with coefficients `spix` in ascending powers of log r. | D, Description, spix equation. B18 fixes the base. |
| P08 | Evaluate fractional linear polarisation p as the ascending `polindex` polynomial in x = (ν − ν₀)/ν₀. | D, PI equation gives the constant, linear and quadratic terms. |
| P09 | Evaluate intrinsic position angle χ as the ascending `polangle` polynomial in x, in radians. | D, polangle parameter and χ equation. |
| P10 | Nonzero supplied linear Stokes flux fixes p₀ in place of the supplied constant fraction. | D, note below the χ equation relates p₀ to Q, U and I. |
| P11 | The same flux fixes χ₀ in place of the supplied constant angle. | D, same note and half-angle relation. |
| P12 | With Q₀ = U₀ = 0 use the series constants at ν₀. | D, second note about zero Q and U. |
| P13 | Apply Faraday rotation for `rotmeas` in rad/m². | D, rotmeas parameter and final polarisation note. |
| P14 | Keep the 2013 absolute flux scale distinct from the 2013 fractional polarisation data. | F, abstract describes the Mars-based flux scale and variability of 3C138. L, Table 3 reports percentages and angles. |
| P15 | In the PB2017 law, log₁₀(S/Jy) is a polynomial in log₁₀(ν/GHz) starting at degree zero. | J, eq. 1 and the following paragraph give the units and 1 GHz intercept. |
| P16 | The published PB2017 3C286 coefficients are (1.2481, −0.4507, −0.1798, 0.0357), valid 0.05–50 GHz. | J, Table 5, row 3C286. |
| P17 | The published PB2017 3C138 coefficients are (1.0088, −0.4981, −0.155, −0.010, 0.022), valid 0.2–50 GHz. | J, Table 5, row 3C138. |
| P18 | The seven 3C286 checks (GHz, fraction) are (1.45,.095), (1.64,.099), (1.95,.101), (2.45,.105), (2.95,.108), (3.25,.109), (3.75,.111). | L, Table 3, 3C286 p column divided by 100. |
| P19 | The 3C286 position angle in those seven rows is 33°. | L, Table 3, last column. |
| P20 | The Reynolds 1934−638 fit is log₁₀(S/Jy) = −30.7667 + 26.4908 t − 7.0977 t² + 0.605334 t³ with t = log₁₀(ν/MHz). | R, cubic and units immediately before Table 1. The author cautions about interpolation between measurements. |

## Interface and validation

The Python module is `snel.calmodels`. Unless stated otherwise the following
exceptions are `ValueError`. A quoted error fragment is a useful discriminator.
The lower-level model dictionary and the higher-level pipeline YAML have
different keys.

| ID | Rule | Evidence and output |
|---|---|---|
| B01 | Keep four frozen value types `Manual`, `Standard`, `PointStokes` and `SkyModel`. | S object, frozen ×4 → FrozenInstanceError. S legacy.constant and pb.constant → True for separately constructed equal values. |
| B02 | `spec_from_config(config)` returns an existing instance unchanged. | S pass through → True for each type. |
| B03 | Otherwise take a dictionary-compatible input and require `skymodel` or `standard`. | S config0,1,5,6,21,22 → “needs 'standard' or 'skymodel'”, config34,35 → TypeError, ValueError. |
| B04 | A falsey `scalebychan` raises NotImplementedError even for a sky file. | S config16,31,41 → “only scalebychan=True”. |
| B05 | Ignore `usescratch` in this API, including False. | S config36,37 → same Standard. M usescratch.false → populated MODEL_DATA. |
| B06 | `skymodel` selects `SkyModel(path)` and takes no additional model keys. | S config18 → SkyModel(path='x'), 19,20 → unknown standard or source key. |
| B07 | Match `manual` case-insensitively without trimming. Stringify other standard identifiers without checking them yet. | S config3,25,26,38,39 → missing preserved, MANUAL accepted, Manual needs flux, spaced name preserved, None becomes 'None'. |
| B08 | A manual dictionary requires both `fluxdensity` and `reffreq`. | S config4,7–10,32 → “needs fluxdensity and reffreq”, including when only `reffreq_hz` was supplied. |
| B09 | Its only optional spectral keys are `spix`, `polindex`, `polangle` and `rotmeas`. | S config23,30 → Manual, 11–13,24,42 → unknown keys for reffreq_hz, q, source, extrapolate, unverified_ok. |
| B10 | Other standards accept `source` and truth-converted `extrapolate` and `unverified_ok`. | S config2,28,40 → even string 'false' becomes True. |
| B11 | Reject remaining keys with “unknown model keys” and the sorted names. | S config14,15,27,43 → e.g. ['field', 'model', 'spw']. |
| B12 | `parse_frequency(value)` returns float Hz for a numeric scalar or bare numeric string. | S arguments, freq0–2,15–17 → 1.0, 2.5, 1.0, 1e9, 1.0, 1.0. |
| B13 | Parse signed decimal and scientific syntax with optional surrounding and unit whitespace, case-insensitive Hz, kHz, MHz, GHz, THz (multipliers 1 through 10¹² by thousands). | S freq10–14,18,25,26,29 → 1000, 4e8, 1.47e9, 856e6, 2000, 1e12, 3, 1e5, 1e9. N extra → 1 mhz = 1e6. |
| B14 | Reject malformed or trailing text, unsupported units and non-scalar containers. | S freq19,20,22–24,28 → “cannot read a frequency”, N extra → 1PHZ, 1G and 1GHz x refused. |
| B15 | Reject nonpositive or nonfinite Hz after conversion. | S freq3–9,21,27 → “positive and finite”, including overflow. |
| B16 | `Manual(fluxdensity, reffreq_hz, spix=(), q=0., u=0., v=0., polindex=(), polangle=(), rotmeas=0.)` accepts positional fields in that order and uses B12–15 for its reference. | S object, manual.positional → 1, 2, (3,), 4, 5, 6, (7,), (8,), 9. manual9 → 3e9, manual15–17 refused. |
| B17 | Accept scalar I or 1–4 flux values, padding trailing Q,U,V with zero. | S manual0–5,9,10 → scalar, list, string and ndarray examples accepted. Lengths 0 and 5 refused. |
| B18 | Use log₁₀ r in P07, in double precision, via `fluxstd.manual(freq_hz, I₀, ν₀, spix)` for ordinary I. | N curve with (−.7,.3,−.04) → 1.3073851689498917 Jy at 2 GHz. N flat, plain, curve, fraction, override → I bytes True vs that public helper. |
| B19 | For more than one flux entry, reject simultaneous nonzero separate q, u or v even if the corresponding vector entry is zero. | S manual6,7 → “not both”, manual8 → [1] with v=2 accepted. |
| B20 | Require finite positive I. | S manual11–14 and A zero, negative → “positive Stokes I in Jy”. |
| B21 | Store spix and both polarisation series as tuples of floats, mapping scalar to singleton and None to empty. | S manual18,19,32,35 and config23 → [], [0.2], [], [1,2] in descriptions and singleton tuples on the object. |
| B22 | Reject nonfinite model coefficients and Q,U,V or RM. | S manual20,21,33,34 → “parameters must be finite” for NaN index, NaN Q, infinite angle, NaN RM. |
| B23 | With both Q and U zero, require both polarisation series or neither, even if V is nonzero. | S manual22,23,39, config29 → “together”, manual24,37 accepted with a linear Stokes input. |
| B24 | Accept polarisation without a magnitude bound. | S manual8 accepts V=2 for I=1. N negative → [2,−4,−0,0] for p=−2. |
| B25 | `polarised` is true for nonzero Q, U, V or a populated pair of polarisation series, including zero constants. RM alone leaves it false. | S manual2,25–27,36 → True, False, True, True, True. |
| B26 | `casa_path` is `tabular` if any of the three series has length greater than one, including trailing zeros. | S manual24,28–30,35,37,40 → tabular. |
| B27 | Otherwise `casa_path` is `spectral-index-channel0` if polarised and `spectral-index` if unpolarised. | S manual0,25–27,31,36,38. |
| B28 | `Manual.describe(field_name=None)` returns kind 'manual', scalar fluxdensity, reffreq_hz and a spix list. Add q,u,v, polindex and polangle lists, rotmeas and casa_path only if polarised. | S manual0,25,28 → four keys even for curvature. M receipt polar → all eleven keys. |

## Stokes spectra, frames and visibility convention

The following quantities refer to sky Stokes parameters. Keep feed rotation,
gain solving and transfer out of this model. The small residuals in the
examples are intentional. In particular, computing the channel-zero branch by
scaling the whole frequency grid is observably different in double precision.

| ID | Rule | Evidence and output |
|---|---|---|
| B29 | `Manual.stokes(freq_hz, field_name=None, ch0_frame_ratio=1.)` returns floating IQUV on a final axis. Unpolarised output follows the input shape and has zero QUV. | S shape.plain → (4,), (2,2,4), (0,4) for scalar, matrix, empty. N plain → [2,0,0,0] at the reference. N shifted calls use both optional positional arguments. |
| B30 | A polarised spectrum requires a 1-D frequency axis. | S shape.V and shape.poly → “needs a 1-d channel axis” for scalar or matrix. Empty gives IndexError for channel0 and (0,4) for tabular. |
| B31 | Refuse nonfinite or nonpositive channels, including a nonpositive shifted first channel. | S shape cases [0], [−1], [nan], extra.axis, bad.ratio → “frequencies must be finite and positive”. |
| B32 | Ignore `ch0_frame_ratio` outside `spectral-index-channel0`. | N plain, curve, fraction, override → same bytes True at 1 and 1.01. |
| B33 | On that branch evaluate I at kν[0] with B18, then multiply that anchor by (ν/ν[0]) raised to the single spectral index (zero if absent). | N channel0 → 0/37 double mismatches for k=1 and 1.00002. First values 5.3734418563459165 and 5.373377376075324. N scaled → 17 and 12 mismatches, maximum 8.882e−16. N noindex → I=2 throughout. |
| B34 | When Q₀ or U₀ is nonzero set p₀ = hypot(Q₀,U₀)/I₀ and χ₀ = atan2(U₀,Q₀)/2, preserving both higher series when both are present. | N override → at 1 GHz (Q,U) ≈ (−.3,.4), at 2 GHz (−.35380518030965713,−.007373500402394123) with RM=−10. |
| B35 | If that override applies and one series is missing, discard any lone series, including its slope. | N onlyp → U/I=.1 at all four channels and Q≈1e−17. N onlya → Q/I=.5, U=0 throughout. |
| B36 | Add RM × [(299792458/ν)² − (299792458/ν₀)²] to the intrinsic angle at the unshifted channel frequency, even on the channel-zero branch. | S C_LIGHT → 299792458. N rm at .8 GHz → (Q,U)=(−.09965395124107301,.21151168690927152), shifted (−.0989622501168208,.21004357781971042) with the same angle. N noindex also rotates. |
| B37 | Form Q = p I cos(2χ) and U = p I sin(2χ) without clipping or snapping tiny values to zero. | N fraction → at ν₀, p=.1 and χ=.5 give (.10806046117362796,.16829419696157932). N onlyp → Q=1.2246467991473533e−17 there. |
| B38 | Keep fractional circular polarisation V₀/I₀ constant, with no linear component generated by V alone. | N v → at .8 GHz I=2.338121119556553, Q=U=0, V=.11690605597782766. N override → V=−.1 at 1 GHz. |
| B39 | `PointStokes(stokes_fn, name="point")` has `describe(field_name=None)` returning kind 'point-stokes' and name. | S object and describe → name 'point', M receipt lin. |
| B40 | `PointStokes.stokes(freq_hz, field_name=None)` passes only the float64 frequency array to the callback and converts its output to float with shape input.shape + (4,). | S point.input → ndarray float64. point.shape → (1,2,4) even for [[0,−1]]. point → (4,) refused for (1,4), negative and infinite values pass, complex Python list gives TypeError. |
| B41 | `correlations(stokes, corr_type)` requires final extent four and returns complex128 with the same leading axes, last extent the number of requested codes. | S corr.shape → malformed length 3 refused, (1,2,4) and two codes give (1,2,2), complex inputs retained. |
| B42 | Preserve supplied order and duplicates after integer conversion, rejecting unsupported codes. | S corr[12,9,9] → [8,12,12], [] → (1,0), 0 and 13 → “CORR_TYPE … is not handled”, 'XX' fails int conversion. |
| B43 | Codes 1–4 mean I,Q,U,V without scaling. | S CORR_NAMES and corrrange(1,13) → [10,2,−3,4] for the first four. |
| B44 | Codes 5–8 are RR,RL,LR,LL = I+V, Q+iU, Q−iU, I−V. | Same S output → [14,2−3i,2+3i,6]. |
| B45 | Codes 9–12 are XX,XY,YX,YY = I+Q, U+iV, U−iV, I−Q. | Same S output → [12,−3+4i,−3−4i,8]. M reverse → [9.5,−.25−.125i,−.25+.125i,10.5]. |
| B46 | Preserve signed zeros from complex arithmetic, including in opposite cross hands. | S zeros for [1,−0,−0,−0] → XY=(−0,+0), YX=(+0,+0), RL=(−0,+0), LR=(+0,+0). |

## Standards and point calibrator factories

The existing `snel.fluxstd` is the public numerical dependency for standards.
Use its catalogue, range policy and provenance. There is no second catalogue
to transcribe. Values below are checkpoints from public calls or published
measurements. In particular, the legacy manual pivots, rounded angles and
quadratic fit are wheel data. Table 3 alone does not specify those constants.

| ID | Rule | Evidence and output |
|---|---|---|
| B47 | Keep `Standard(source=None, standard="Stevens-Reynolds 2016", extrapolate=False, unverified_ok=False)`. | S object → these four fields in this order. S standard.requires → stokes needs field_name even for explicit source. |
| B48 | `Standard.stokes(freq_hz, field_name)` is the `fluxstd.flux` IQUV law with explicit source or, for falsey source, the field name, forwarding both switches. | S stokes gives I=14.80532769 at 1 GHz for J1939-6342 and 17.22264931 for 3C286 under PB2010 with the same field. S standard.empty, N 3C138, M ext. |
| B49 | `Standard.describe(field_name=None)` returns kind 'standard', canonical standard and source, catalogue provenance string and extrapolate flag. | S describe → 1934-638 and Stevens-Reynolds 2016, or 3C286 and Perley-Butler 2010. Even with both flags True there is no unverified_ok key. |
| B50 | Use `fluxstd.standards()`, `sources`, `model` and their aliases for lookup. Keep unsupported names as errors. | S aliases and catalogue → Baars (6), caracal = CARACal 2016 (1), PB2010 (7), PB2017 (20), SR2016 (1). M invalid → unknown standard 'bad', 'TGT' is not in Stevens-Reynolds 2016. |
| B51 | For 1934-638 accept J1939-6342 and PKS1934-638. Below the breaks both SR2016 and PB2010 use the GHz cubic with coefficients (1.170418,.248618,−1.649694,.605334) rounded to float32 then widened. | S aliases and standard.1934-638.SR2016, .PB2010 → (1.1704180240631104,.2486180067062378,−1.6496939659118652,.6053339838981628). P20 is the original MHz fit. |
| B52 | For SR2016 the upper piece begins at 11149595659.53616 Hz with GHz coefficients (1.7581,−1.3763) rounded to float32. | S standard.1934-638.SR2016 → upper piece (1.7581000328063965,−1.3762999773025513). A sr_high → 1.6787260212764767 Jy at 13 GHz. |
| B53 | For PB2010 on this source use the upper GHz cubic strictly above 10 GHz, float32 coefficients (−2.5739,10.0707,−10.0595,2.9372). | S standard.1934-638.PB2010 → second interval starts 10000000000.000002 Hz. A pb10_high → 1.6662104680725305 Jy at 13 GHz. Both 1934 models have catalogue limits 50 MHz–50 GHz. |
| B54 | The caracal standard is 0408-65, log₁₀ MHz polynomial (−.979,3.3662,−1.1216,.0861), 843 MHz–20 GHz. | S standard.0408-65.caracal, aliases → J0408-6545, PKS0408-65, 0408-658, PKS0408-658 and PKS 0408-658. M ext → 22.382057133190372 Jy at 1 GHz. |
| B55 | Respect the catalogue verification guard independently of extrapolation. | S standard.3C286.PB2017 → verified Table 5 coefficients stored as float32 and widened to (1.2481000423431396,−.4507000148296356,−.17980000376701355,.0357000008225441). S standard.3C138.PB2017 → unverified published decimals. N 3C138 False → ValueError “not verified against CASA”, True → 5.4439599423493545 Jy at 3 GHz. |
| B56 | `caracal_xcal(name)` returns a Manual with exact, case-sensitive names 3C286 or 3C138. No band argument. | S caracal_xcal.*, legacy.band → 3C48, 3c286, extra spaces refused as “no CARACal polarisation model”, second argument TypeError. |
| B57 | `NRAO_XCAL_ALIASES` maps J1331+3030 → 3C286 and J0521+1638 → 3C138 for these factories. | S NRAO_XCAL_ALIASES and the two alias calls return the corresponding canonical manual values. |
| B58 | The wheel's 3C286 manual has I₀=14.7172 Jy, ν₀=1.47e9 Hz, spix=(−.4507,−.1798,.0357), polindex=(.098,), polangle=(.575959,), RM=0, Q₀=U₀=V₀=0. | S caracal_xcal.3C286 output, legacy.constant.3C286 → True. |
| B59 | Its 3C138 manual has I₀=8.33843 Jy, ν₀=1.47e9 Hz, spix=(−.4981,−.1552,−.0102,.0223), polindex=(.078,), polangle=(−.16755,), RM=0, Q₀=U₀=V₀=0. | S caracal_xcal.3C138 output, legacy.constant.3C138 → True. |
| B60 | In 0.7.0 `NRAO_XCAL[name]` holds the six Manual keyword values fluxdensity, reffreq_hz, spix, polindex, polangle and rotmeas for B58–59. | S legacy.constant.* → both reconstructed values compare equal. S nrao_xcal.* → AttributeError for the function. |
| B61 | `pb2013_xcal(name, freq_hz=None)` on the wheel returns B58 with polindex=(.096101,.016379,−.004472) in the **1.47 GHz** fractional coordinate. | S pb2013_xcal.3C286 and .J1331+3030, pb.constant → equal to Manual from PB2013_XCAL, pb.I → [10.280190397307353,.4528541532004313,1.0171289801678036,0] at 3 GHz. |
| B62 | Limit this factory to 3C286 and its alias. | S pb2013_xcal.3C138 and .J0521+1638 → “no pb2013 polarisation model”. |
| B63 | If a band is supplied, reject a span extending below 1.45e9 or above 3.75e9 Hz. This check is at construction. | S band → endpoints accepted, 1.44 and 3.76 GHz refused with “fitted over”, [] and [nan] accepted. PB2013_RANGE_HZ is the two endpoints. |
| B64 | Expose `PB2013_TABLE3_3C286` as an ordered tuple of (Hz, fraction) pairs. | S PB2013_TABLE3_3C286 → P18 times 1e9 on the first coordinate only. |

## Reading and writing an MS

A DDID is a row number in DATA_DESCRIPTION. An SPW is a row number in
SPECTRAL_WINDOW. The two need not be equal. M `multi` deliberately swaps
the mapping. Source positions are in radians. A phase-centre point does
not use UVW.

| ID | Rule | Evidence and output |
|---|---|---|
| B65 | `metadata(ms)` returns field_names in FIELD order, phase_centres (field × 2), ddid (list in DDID order) and array_centroid_itrf_m or None. | M metadata → ['J1939-6342','3C286','TGT'], centres beginning [5.146179,−1.111986], one DDID, None. M receipt frame gives the centroid. |
| B66 | Each ddid entry contains integer spw, ordered freq_hz array, corr_type tuple and integer meas_freq_ref. | M multi → DDID 0 maps to SPW 1 with [1,1.1,1.2,1.3] GHz and code 1. DDID 1 maps to SPW 0, code 5. Both have (9,10,11,12). |
| B67 | Keep `set_model(ms, field, model, *, spw=None, column="MODEL_DATA", chunk_rows=None, session=None)` returning a dict. | S arguments and arity → three positional parameters. M select, write, shared1, sr demonstrate keyword calls and receipts. |
| B68 | `field=None` selects all. Accept a scalar integer ID, exact string name, or iterable mixing these. Combine matches once in ascending ID order. | M field0 → all three. field7 → J1939-6342 then 3C286. field11,13 → 3C286 for np.int64(1) and True. field12 → first and last. |
| B69 | Refuse out-of-bounds IDs, unrecognised field names and selection syntax such as '*', '0' for an unnamed ID, comma lists or whitespace variants. | M field1–5,8–10 → “no field named” or “does not exist”. field6 [] → IndexError, field14 scalar float → TypeError. |
| B70 | A duplicate name selects all matching field rows but the last same-name field wins the receipt key. | M duplicate cells → both a rows 7 Jy, receipt a → field_id 1 and 20 rows. |
| B71 | `spw=None` includes all. Accept integer window IDs or their decimal strings, singly or as a list. Match through DDID. | M spw0, '0', [0] accepted. select '1' → 10 rows, first changed row 4 at 4.8948211669921875 Jy. |
| B72 | Reject absent windows and unsupported SPW selection syntax. | M spw1,−1,[], '0:1','*', select.name → nonexistent, no matching description or “no spw named 'second'” despite that SPW NAME. |
| B73 | Evaluate the selection and model before opening a new write transaction that changes the MS. | M before → second field not in standard. after → no MODEL_DATA and journal None. |
| B74 | Use channel-zero frame metadata only for B27's polarised branch, including flat spectra. | M noant0–2 → TOPO conversion requires positions even for no spix or zero index. M receipt polar and manual → no channel0_frame. |
| B75 | LSRK (code 1) has ratio 1 without needing antenna positions. Reject other codes except TOPO (5) on this branch. | M select → centroid None and ratio 1. ref1 → both 1. ref3 and ref.flat3 → NotImplementedError mentioning MEAS_FREQ_REF. |
| B76 | For TOPO take the first MS row TIME in UTC MJD seconds and the array centroid in ITRF metres. Use the direction of each field. | M receipt frame → epoch 5000000000, centroid [5109224,2006790,−3239100]. ref5 → .9999384480629634 and 1.0000027799520366. |
| B77 | `lsrk_over_topo(time_utc_s, ra_rad, dec_rad, itrf_xyz_m)` returns a scalar matching the first element of `snel.line_regrid.frame_factors` with those arguments and 'LSRK'. The retained helper uses 1 − v/c for the barycentric radial velocity correction plus the solar LSRK projection along the ICRS direction. | N frame → equal bytes on all three directions, including .9998836623556123 for TGT. S arguments gives the parameter names. |
| B78 | Write all selected rows in channel and correlation order as complex64, including flagged data, with one point spectrum per field and DDID. | M sr, manual, polar, lin, circ, stokes, reverse → (60,16,4) complex64. M sr.flags → 125 flagged cells among the 20 selected rows, same spectrum True. See full-column fingerprints below. |
| B79 | Unselected cells in newly created unity columns hold unit I in the actual correlation layout. | M sr.cells, reverse, stokes → rest [1,0,0,1] or [1,0,0,0] in Stokes order. M write 2 → MODEL_CUSTOM same linear unity. |
| B80 | Preserve unselected bytes of an existing column. | M existing → kept True for 40 rows seeded 2−3i. |
| B81 | Preserve writeback defaults for non-unity destinations. | M write 3 → CORRECTED_DATA data.rest True. |
| B82 | Write each chunk of a new unity column once, then skip wholly unselected chunks on later calls. | M write 0,2 → starts 0,16,32,48 and lengths 16,16,16,12. write 1 → only 0,16. |
| B83 | Own a `setjy` writeback context if none is passed, otherwise leave lifecycle to the caller. | M sr.stage → setjy, sr.cells → closed. shared1,shared2 → both writes inside one calibrate session, closed on caller exit. |
| B84 | `SkyModel(path).sources()` returns parsed sky sources. Reject a polarised component for writing. | M sky.sources → A and B. p.sky → NotImplementedError naming P and “Stokes I only”. |
| B85 | `SkyModel.describe(field_name=None)` returns kind 'skymodel', string path and lower-case SHA-256 of file bytes. | M sky.describe and sky.input → 6fdffc9e1b4b651d25e9048ac61cc20775cd9d48c1072a08ce769ff2060148e9. |
| B86 | Return `ms` as text, `column`, `column_added` bool, `spec` from describe using the first selected field and `fields` keyed by exact name. | M receipt sr → MODEL_DATA, True, standard with source 1934-638. multi.std input [1,0] → spec for 1934-638, distinct spectra for both sources, False. |
| B87 | For each point field include field_id, selected rows count and spectral_windows keyed by decimal SPW string, even when no rows match that field. | M absent → TGT, field_id 2, rows 0 and keys '1','0'. |
| B88 | Per window sample indices 0, floor(nchan/2), nchan−1 in original order, retaining repeats, in freq_hz and stokes_i_jy as lists before complex64 casting. | M receipt sr → 1282328125,1284000000,1285462890.625 Hz with first I 15.093479070746314 vs stored 15.09347915649414. onechan → 1284000000 repeated three times. |
| B89 | Add stokes_iquv_jy as three IQUV rows if any channel has nonzero Q, U or V. | M receipt polar, lin → present. point.zero and zero.pol → absent. point.middle → present even with all three sampled QUV zero. |
| B90 | A sky file's field entry replaces spectral_windows with components count and phase_centre_rad pair. | M receipt sky → components 2, phase_centre_rad [5.146179,−1.111986]. |
| B91 | On B74 add channel0_frame with epoch_time_utc_s, array_centroid_itrf_m (list or None), and lsrk_over_topo keyed by 'NAME/spwN'. | M receipt frame → '3C286/spw0' = 1.0000027799520366. M select → '3C286/spw1' = 1. |
| B92 | Refuse frequencies outside a standard's valid interval unless extrapolate is enabled. | M out → “outside 0.843-20 GHz”, ext → evaluated 22 GHz, 1 GHz, .5 GHz in that order. |
| B93 | `extrapolated_span(spec, meta, fields, ddids)` takes ID collections and returns a mapping for extrapolated field/window pairs only. | M span with [2],[0] → 'b/spw0'. span.off and span.manual → {}. |
| B94 | Add nonempty spans under `extrapolated`. Each span has valid_hz, band_hz (min,max), below_hz and above_hz intervals (None on an unaffected side), channels_outside and channels. | M ext → valid [843e6,20e9], band [.5e9,22e9], below [.5e9,843e6], above [20e9,22e9], 2 of 3. M low → [.5e9,843e6] and None, 3 of 3. M edges → both endpoints in range, key absent. |

## Own requirements and merge gates

These requirements come from the assignment, exported interfaces and executable
test assertions. They do not assert the results of a replacement run. The
main-only requirements O08–O12 describe what callers need, including the
unresolved conflict with B61. They cannot establish private implementation
details or exact unobserved defaults.

| ID | Rule (own) | Basis |
|---|---|---|
| O01 | Keep YAML translation outside `spec_from_config`. The pipeline's manual flux_jy, reffreq_hz and spix must yield the same column as direct `Manual`. | `tests/test_w2_commands.py`, [2.5,0,0,0], 1.4e9, [−.7]. `tests/test_setjy_check.py` expects source setjy to default to `Standard(standard="Stevens-Reynolds 2016")` and preserve extrapolate. |
| O02 | Join FIELD.NAME and first PHASE_DIR pair, DATA_DESCRIPTION.SPECTRAL_WINDOW_ID and POLARIZATION_ID, SPECTRAL_WINDOW.CHAN_FREQ and MEAS_FREQ_REF, POLARIZATION.CORR_TYPE and mean ANTENNA.POSITION. Select on both FIELD_ID and DATA_DESC_ID. | `tests/test_calmodels.py` fixture and frame assertion, M metadata, multi and select. `examples/c3a_models.py` and `examples/c7a_polmodels.py` index field_names and ddid. |
| O03 | For file-based Stokes I use `snel.formats.sky.load_any` and `sky.components(sources, (ra,dec))` at the selected centre, then `snel.core.predict_components` on selected UVW in metres and ordered frequencies, passing the component keywords. Put the complex prediction in I before correlation conversion. | `test_skymodel_equals_direct_prediction` compares both diagonals to complex64 predictions and cross hands to zero for a point and a Gaussian. |
| O04 | On a new unity destination use the `core_writeback.WriteBack` deferred initialisation contract and mark it initialised after the last chunk. Do not read the new column. | `tests/test_setjy_deferred.py` expects exactly (start,length) = (0,16),(16,16),(32,16),(48,16),(64,8) on 72 rows, both bases, custom and default names. Journal closes with no initialising entry. |
| O05 | For an existing column read its old values only for partly selected chunks. | Same test file, 24 selected rows of 72 at chunk size 16 → read (16,16) alone, write first two chunks. Others must match the complex sentinel byte for byte. |
| O06 | Respect an interrupted caller session's recovery and the column's registered default. | Same file, `on_interrupted="continue"` with unfinished MODEL_DATA → column_added False, initialising cleared, unity restored elsewhere. CORRECTED_DATA inherits DATA. |
| O07 | Keep these methods callable with a positional field name, and keep serialisable receipts and public model constants. | `examples/check_c2e.py`, `check_w2b.py`, `check_c6w.py`, `c3a_models.py` and `c7a_polmodels.py` use Standard, PointStokes, .stokes, .casa_path, metadata, NRAO_XCAL and receipt['spec']. S and M supply argument and return examples. |
| O08 | Exported main needs `nrao_xcal(name, freq_hz=None)` for both names and aliases in B57, returning a tabular Manual with PB2017 intensity, the constant fractions in B58–59 and angles within .01° of 33° and −9.6° respectively. | `tests/test_calmodels.py`, test_xcal_models_and_published_angles and test_nrao_xcal_flux_is_perley_butler_2017. Unknown 3C48 must raise ValueError containing “polarisation model for '3C48'”. |
| O09 | When a band is supplied to that factory reject channels outside the inclusive P16–17 ranges with ValueError containing “holds over”. | `test_nrao_xcal_refuses_channels_outside_the_published_range`. This is distinct from the narrower B63 fit. |
| O10 | For the main-only intensity contract use the public PB2017 coefficients of `fluxstd.model` at 1 GHz with I₀=10 raised to coefficient zero, remaining coefficients as spix. This parameterisation is a proposal. The exact main object has not been measured. | N pivot → 17.705167605187917 Jy (3C286), 10.20469431942199 Jy (3C138). Peak relative errors on the four test anchors 2.496e−8 and 1.191e−4 respectively. Direct P16 decimals give 1.30523e−7, missing the 3C286 bound. |
| O11 | Main's `NRAO_XCAL` must expose fluxdensity, reffreq_hz, spix, polindex, polangle and rotmeas for the model consumed by `check_c6w`. Keep the legacy factory independently available. | `examples/check_c6w.py` builds its manual request from the mapping. `tests/test_calmodels.py` requires 3C286 polindex=(.098,) and new/legacy flux ratios near 1.0620 and 1.0472 at 578 MHz (absolute error <1e−4), near 1 at 1.47 GHz (<2e−5). |
| O12 | Main requires the PB2013 option to share exactly the new 3C286 I samples while retaining the Table 3 fraction fit. This conflicts with B61. | `test_pb2013_3c286_follows_perley_butler_table3` and `tests/test_c6w_polwire.py`. If the pivot changes from 1.47 GHz, the same p law is evaluated in x_old = (ν_new/1.47e9)(1+x_new)−1, with ν_new the new pivot in Hz. No main coefficients inferred from the wheel. |
| O13 | Require a byte comparison of the complete C-order complex64 MODEL_DATA against 0.7.0 on every setjy fixture in `tests/data` and retain the generated-case checks below. | Owner gate. Compare shape, dtype, both components, zero signs, flagged and unselected rows on fresh identical inputs. Missing fixtures block the gate. Never substitute numerical equality or the stored digests. |
| O14 | On unpolarised CASA cases require zero real parallel-hand float32 ULP distance, equal local parallel hands, local imaginary and cross terms zero, and maxima of CASA parallel imaginary magnitude and cross-hand modulus divided by local absolute real XX ≤ 1e−9. | `examples/c3a_models.py`, point_vs_casa. Its ULP mapping gives ±0 distance zero. Byte tests remain separate. |
| O15 | On polarised CASA cases require all three C7a checks. | `examples/c7a_polmodels.py`, compare. G1 max complex difference divided by unshifted `spec.stokes(freq)[:,0]` ≤ 1e−6. G2 max real float32 distance 0 ULP over all hands and max absolute imaginary difference divided by that I ≤ 1e−9. G3 unselected rows identical in bits. Use complex128 for subtraction. |
| O16 | Keep the independent manual IQUV test on 37 equally spaced channels 856–1712 MHz and all seven parameter sets. | `tests/test_calmodels.py` uses rtol=1e−12, atol=1e−12 × 14.7172 Jy, tabular I exactly equal by array comparison. Unpolarised I equals fluxstd.manual. The single-index frame test uses k=1.00002, exact first I and rtol=1e−12 on ratios. |
| O17 | Keep PB2017 numerical bounds for the main-only model. | `tests/test_calmodels.py`, 200 equally spaced channels .544–3.75 GHz vs P16–17 with rtol=1e−6, then at 557941996, 1010000000, 1496788647, 3000000000 Hz vs the four CASA anchors embedded in N with rtol=1e−7 (286), 2e−4 (138), atol=0. |
| O18 | Require absolute p error <.0011 at all P18 points and angle error <.01° for the PB2013 option. | `tests/test_calmodels.py`. `tests/test_c6w_polwire.py` also checks written (XX+YY)/2 at 1496788647, 557941996 and 3000000000 Hz with rtol=1e−6 and recovered p with rtol=1e−5, using NumPy's default atol. |
| O19 | Retain the separate flux-standard archive checks on their original samples. | `tests/test_fluxstd.py` FS1 max absolute relative error <1e−13 for doubles including dense 1934 breaks, exact L-band float32. FS2 verified regular PB2017 sources <1e−7 and exact L-band float32. The Reynolds comparison below 10 GHz uses <3e−7. These are not replacement tolerances for O14–15. |
| O20 | Keep a mismatch or refusal as an explicit result. A missing case, missing version, wrong frequency frame, empty selection, NaN or setup failure cannot pass a gate. | Own decision rule for interpreting the pending experiment. No default changes or acceptance by averaging. |

## Reproduce the wheel measurements

From the root of the supplied export in PowerShell, use the isolated
interpreter. The scripts print results to stdout. The fixture and replay
probes use transient directories beside the script, removed on exit.
The probes do not import tests or require pytest. M calls only the exported
`examples/w1_writeback.py` fixture builder and public wheel functions.

```powershell
$env:PYTHONWARNINGS = "ignore"
$env:CARGO_BUILD_JOBS = "4"
$env:RAYON_NUM_THREADS = "4"
$py = "D:\rang\tmp\m4-design\bbox\Scripts\python.exe"
$p = ".\research\results\mit-spec-m18"
& $py -I -B -W ignore "$p\surface.py" 2>$null
& $py -I -B -W ignore "$p\spectra.py" 2>$null
& $py -I -B -W ignore "$p\fixture.py" 2>$null
& $py -I -B -W ignore "$p\oracle.py" sample 2>$null
```

The first three finished successfully. The last emitted 27 case records.
The `sample` mode exercises manual and standard spectra on the nominal
grid only. It does not perform MS frame conversion. For the byte gate, pass
`--hex` to M on both interpreters, take all lines starting with `RAW ` and
compare the entire lower-case hex strings for each tag. Require exactly the
16 unique tags below on both sides and the same shape and dtype on the
`bytes` lines. Two independent 0.7.0 invocations matched on all 16 full
hex strings (30,720 bytes each). There is no measurement against a replacement.

M constructs 60 cross-correlation rows with four antennas, seed 20261106,
16 channels, four products, FIELD_ID cycling through 0,1,2, SPW 0 TOPO,
ν[j] = 1.284e9 + 208984.375 (j−8) Hz. Fields are J1939-6342, 3C286 and
TGT, with the phase pairs given at the top of M. Start clean except for
labelled repeats, session and existing-column tests. The file prediction
uses two deterministic source records in M. `frame` uses two positions
±10 m along the first axis about the B76 centroid. `pb` overrides the grid
to 3e9 + 1000 j Hz. All hashes below are SHA-256 of the raw column in
row, channel, product order on Windows. They exclude the MS file headers.

| M tag | Input or operation | 0.7.0 fingerprint |
|---|---|---|
| sr | SR2016, field 0, chunks of 16 | `686f93a75bacf9d0736017a457c1009727b3e7c201a47ce48dd3c96ca8e6d120` |
| sr2 | Repeat sr in chunks of 7 | `686f93a75bacf9d0736017a457c1009727b3e7c201a47ce48dd3c96ca8e6d120` |
| manual | Manual 1934 vector from test_calmodels, fields 0 and 1 | `9e2fc2d11ff9ca91b19a6999c98ddfac4dc1bcad356ac5e8e0f472054b3f84e9` |
| polar | Manual 3C286 vector with V=.1, RM=20, field 1 | `fdfe5759e2f6ff5b61da1585a5c7690b09747fb484bc5fc247436a5515a59e98` |
| lin | Point (10,.5,−.25,.125), linear | `9abe037762fafe619cfe137c4a3f277e74b587e101aed6e42811e18cafed4325` |
| circ | Same point, circular | `63d05496b73289cb37bc4169e883ff3d466195aeb5fe5c6a9ea7d0a316a9d581` |
| stokes | Same point, direct Stokes | `ace9a84c228716cf9ba4aa298965ff787f506ef0161713f4bbbe3e77e156b589` |
| reverse | Same point, reversed linear order | `c0bb07a591d94171d4916b20070b4c43660ff26005fd056c484736efe6138051` |
| sky | Two-component I file on field 0 | `aeed2352d5545ab71810b84eef26a51a685175c9612073038b4a1d3529271410` |
| frame | 4 Jy at 1.4 GHz, index −.6, V=.04, field 1 | `6da0147dcc11116609ac0411a4fdb0b0bb2b0c148a5ce87fc48530de9ce50f7b` |
| shared1 | Session SR2016 field 0 | `686f93a75bacf9d0736017a457c1009727b3e7c201a47ce48dd3c96ca8e6d120` |
| shared2 | Same session then PB2010 field 1 | `f1aaecf896fb5f1183917ae3ddda583febbe8febbe7f0dc3a35ae7449f658305` |
| usescratch.false | SR2016 with usescratch False | `686f93a75bacf9d0736017a457c1009727b3e7c201a47ce48dd3c96ca8e6d120` |
| cli.manual | O01 input on the M fixture | `02dd7aa186b75d0f00a56b8578afafa1402153bcb014f9260a25c0bf477d906e` |
| existing | 1 Jy TGT over a 2−3i column | `9b44c47ac7b0cd5a599ebfa6ab866b90221c246a6da907bdefe86f4997e52609` |
| pb | B61 near 3 GHz on field 1 | `d64a1e841c301c7452cbec69bf952c1df9e25e2997ae57ca1127b0075048dbaf` |

## Pending probe · CASA 6.7.6

Glacier runs just A in CASA mode with its configured CASA Python and local
data tables. Use the same export mounted read-write. `CASA_PYTHON` below
stands for the container's Python executable with casatasks and casatools
installed. Return only the complete `M18 ` lines including the version,
errors and hex. No logs, task source or installed files are needed.

```bash
cd /mnt/d/rang/tmp/m18-spec/src
export PYTHONWARNINGS=ignore CARGO_BUILD_JOBS=4 RAYON_NUM_THREADS=4
"$CASA_PYTHON" -I -B -W ignore research/results/mit-spec-m18/oracle.py casa 2>/dev/null | grep '^M18 '
```

SM creates a fresh three-antenna, two-field MS for each case at the same
UTC reference epoch 2017-05-10 04:00:00. The coordinates are synthetic.
Standard sources are requested by name. The companion field is OTHER.
The probe uses five channels at 0.8 to 1.6 GHz in 0.2 GHz steps or 9 to 13 GHz
in 1 GHz steps for the high cases. TB reads back the actual grid, codes,
epoch, geometry, row IDs and visibilities, with an explicit transpose to
row × channel × product. If a scratch column already exists, prime it with
unit I. The default task call selects field 0 and SPW 0, usescratch and
scalebychan True. `virtual` and `averaged` deliberately change one switch
each. All cases except `topo` request LSRK. Only `circ` requests circular
feeds. Field names, spectra and overrides are in `cases()` in A.

In the next run pipe the returned output strings, one per line, on stdin
to the wheel command below with the same PowerShell environment as above.
Here `$records` means those returned lines in memory.

```powershell
$records | & $py -I -B -W ignore "$p\oracle.py" replay 2>$null
```

Replay reconstructs just the relevant MS inputs using the W1 builder and
calls `set_model`. It compares **all** rows against the returned little-endian
complex64 values. `para_equal`, `c3a_zero`, `c3a_cross` and `c3a_imag`
map to O14. `g1`, `real_equal`, `g2_imag` and `other_bytes` map to O15.
Equality on finite float32 reals is the zero-ULP test. Read `other_bytes`
for unpolarised cases too. Require version 6.7.6 and one outcome per case.
Classify validation differences separately from numerical comparisons.
A nonempty `missing_records`, task error, or unsupported wheel case needs
explicit disposition. For CASA-only successes inspect `data` in the original
records even if the wheel rejects the case. A `sample` value is not a CASA
observation. A synthetic replay smoke test gave zero differences on a 2 Jy
flat control, nonzero differences on intentionally mismatched TOPO and
circular controls, and a ValueError for a lone fraction. No CASA task was run here.

| ID | Pending probe | A case tags and the wheel result to compare |
|---|---|---|
| W01 | Does scratch setjy agree on scalar and single-index models? | `flat`, `one` → first I=2 and 2.338121119556553. Apply O14. |
| W02 | Does the higher-order log law agree through the chosen curvature terms? | `curve`, `man1934` → first I=2.3535361606692793 and 13.49833824707816. O14. |
| W03 | Are frequency-dependent fraction and angle sampled as in P08–09? | `pol` → first (Q,U)=(.105151720574021,.19676172264790115). O15. |
| W04 | Does the override retain both slopes with nonzero Q,U,V and negative RM? | `override` → first (Q,U,V)=(.1634101012,.5524357922,.1176669440). O15. |
| W05 | Does channel-zero scaling change with frame as B33 and B74–77 predict? | `rm` vs `topo` → same unshifted first I=2.338121119556553 in sample. Replay uses actual epoch and centroid. O15 for each, report any miss separately. |
| W06 | Is V fractional in both one-term and curved cases? | `v` and `pol286` → first V=.11690605598 and .12760737152. O15. |
| W07 | Does CASA use the circular signs and order of B44? | `circ` → first Q=−.3813838128, U=.4317806770. Compare all products by O15. |
| W08 | What does CASA write for incomplete series with zero linear reference flux? | `fraction_only`, `angle_only` → wheel ValueError. D warns of incorrect Q,U without both. The wheel's error message is not a CASA observation. |
| W09 | Does CASA ignore an orphan slope in the presence of Q, or accept a short flux vector? | `q_only`, `short` → wheel gives (.1176669440,0) for first Q,U in both. |
| W10 | What frequency default and whitespace does CASA accept? | `missing` → wheel ValueError. `space` → first I=2.338121119556553. D specifies 1GHz and shows no intervening space. |
| W11 | Does the SPW-only switch give a constant spectrum? | `averaged` → wheel NotImplementedError. D permits per-window scaling. |
| W12 | Does the virtual switch leave scratch unchanged? | `virtual` → B05 always writes. D specifies virtual storage for False. |
| W13 | How are zero and negative I interpreted by manual setjy? | `zero`, `negative` → wheel ValueError. D describes −1 as lookup. |
| W14 | Do both 1934 standards meet the point-source gate across their breaks? | `sr`, `sr_high`, `pb10_high` → B51–53. Compare channel values by O14, especially 10, 11 and 12 GHz. |
| W15 | How does CASA evaluate the two PB2017 standards on this date? | `pb286` → first I=19.50097358248926, O14. `pb138` → wheel refuses unverified standard. Record CASA separately from the manual factory O08. |
| W16 | Does an unknown standard source fall back to unity or fail? | `unknown` → wheel rejects M18. D describes unit fallback. |

## Differences and items for a later fix

The compatibility reference is the wheel where behaviour is measured.
The following are differences to retain in the record. No change to scientific
defaults is proposed here.

- D's signature defaults to Perley-Butler 2017 with a 1 GHz manual pivot.
  `Standard()` instead chooses SR2016, and the dictionary interface requires
  a standard or a file and an explicit manual pivot. D's no-space example is
  stricter than B13. The standard unit fallback and negative lookup convention
  are absent in B20 and B50. These interface choices have independent tests.
- **Potentially silent write** — D documents a virtual model when usescratch
  is false. The wheel accepts that key and still writes a physical column.
  M usescratch.false proves the write. No assumption about CASA's actual
  on-disk result until W12.
- **Ambiguous receipt** — two identically named fields both change, but the
  receipt reports only the last (B70). An empty field list raises IndexError.
  A polarised single-index spectrum also raises IndexError on an empty grid.
  A NaN-only band passes the PB2013 factory test. Keep those observed edges
  visible for separate validation decisions.
- D advises complete series. A lone slope can be lost with Q or U supplied
  (B35). The release accepts unphysical p and does not require V to be small.
  These observations do not establish what CASA accepts.
- B58–61 use the legacy pivot. The PB2017 tabulated coefficients refer to
  1 GHz. Main tests explicitly distinguish the curves. There is no evidence
  for the exact representation of a main-only model beyond the callers,
  the numerical requirements and the public catalogue. In particular the
  wheel's PB2013 3 GHz result cannot satisfy the main flux assertion.
- No direct result about the installed CASA task is inferred from CASAdocs,
  a wheel error message or the four older test anchors. Attach W01–16
  outputs and any documented disagreements before declaring a full freeze.

## Reading log

The URL table above lists all public documents used. SM and TB were used
only to plan public command calls. All web access was on 2026-12-28.
The Reynolds [unfragmented PDF](https://www.atnf.csiro.au/observers/memos/d96783~1.pdf)
and a direct page-one request failed on first access. The indexed page-one
result R subsequently returned the text including the cubic. One mistaken
paper identifier, [arXiv 1302.0825](https://arxiv.org/pdf/1302.0825), was
discarded on seeing its unrelated title. No model rule uses it.

For completeness, search previews also returned the [polarisation abstract](https://arxiv.org/abs/1302.6662),
[AT 39.3/015](https://www.atnf.csiro.au/observers/memos/d97b7f~1.pdf#page=7),
[AT 39.9/131](https://www.atnf.csiro.au/observers/memos/AT39.9_131.pdf#page=5),
[AT 39.3/039](https://www.atnf.csiro.au/observers/memos/d9678f~1.pdf#page=1),
[AT 39.3/124](https://www.atnf.csiro.au/observers/memos/AT39.3_124.pdf#page=3)
and [Foley et al.](https://arxiv.org/pdf/1606.02929#page=10). These previews
were not used for model values.

The local reading log covers the supplied owner brief and the following
sections, interface lines, tests and search matches in the export.

- `AGENTS.md`, `research/README.md` start and index matches, `research/STATE.md`
  current status and latest entries.
- `tests/test_calmodels.py`, `test_setjy_check.py`, `test_setjy_deferred.py`,
  `test_c6w_polwire.py`, `test_w2_commands.py` and `test_fluxstd.py` under
  `tests/`. The test names in the rules refer to these files. The
  `tests/data` directory was inventoried for fixtures.
- `examples/w1_writeback.py` (fixture), `c3a_models.py` and `c7a_polmodels.py`
  (calls and comparison criteria), `check_c6w.py`, `check_c2e.py` and
  `check_w2b.py` (call sites), all under `examples/`.
- `python/snel/fluxstd.py` for the retained standards API, `line_regrid.py`
  for the public frame convention and `core_writeback.py` for writeback
  methods and default initialisers. Stopped at the external fitting-routine
  attribution in the comments after `fluxstd.manual`. No recipe from those
  comments was used. The 1934 manual input here comes from the test fixture.
- Additional search hits only under `python/snel/` in `simtruth_ms.py`,
  `simtruth.py`, `caracal_config.py`, `core_campaign_fieldmodel.py`, under
  `tests/` in `test_config_check_ux.py`, `test_chunk_tasks.py`,
  `test_w4_unsupported.py`, `test_w4_5_release.py` (filename attribution
  hit only, not pursued), `test_e2a_rows.py`, `test_v030_fix.py`,
  `test_mcp_chain.py`, `test_msv4_calibrate.py`, and under `docs/` in
  `cli.md`, `licence.md`, `developer/index.md`, `howto/calibrate.md`.
  No installed source lines or tracebacks were used.

## For the coordinator

20 public, 94 probe, 20 own and 16 pending rows. Run A in CASA 6.7.6 and
return the 27 tagged outcomes plus version for replay. Confirm the intended
setjy fixture locations and the reference for the changed polarisation
factories. The later freeze needs those results and a decision on B61 vs
O12. No implementation, replacement tests, scientific claim, commit or CI
run is part of this spec-only hand-back.
