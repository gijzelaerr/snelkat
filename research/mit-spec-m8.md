# M8 · GeMClean masks and joined deconvolution

**Behavioural contract for snelkat 0.7.0 · 2026-12-28 · #267**  
This is the specification role only. The reason for the rewrite is the licence boundary identified by the owner. This export omits the two implementations. It cannot establish the internal causes of the discrepancies below. Preserve the measured behaviour, including the surprising cases, until an owner decision changes it.

The reference is the Windows 0.7.0 program on the fixtures below. A more specific measured rule overrides a general description. IDs beginning with P use a public sentence (paraphrased, locator in the same row), B use a black-box observation, O mean **own** (including constraints from surviving callers), and X mean **pending probe**. Only numbered rows are rules. The proposed private M7 interface is a design decision, not a claim about unseen Rust identifiers. The coordinator supplies the gate numbers separately.

**206 rules** · 15 public · 138 probe · 48 own · 5 pending. For implementation start with O02–O35 for the interface, B34–B68 for the joined operations and B69–B131 for the mask state. B132–B137 add trace, binding and edge fixtures. The last sections separate 0.8.0 integration from the 0.7.0 gates.

## Sources and read log

Every URL in this table was opened on **2026-12-28**. A source key in a P row includes this date and the URL here.

| Key | Document and location |
| --- | --- |
| OS | Offringa & Smirnov (2017), MNRAS **471**, 301, [An optimized algorithm for multi-scale wideband deconvolution of radio astronomical images](https://arxiv.org/pdf/1706.06786). §3.4 and §3.5 are tests. The corresponding algorithm descriptions are in §2.2.3, §2.1 and the end of §2.2. |
| MA | WSClean, [Masks and auto-masking](https://wsclean.readthedocs.io/en/latest/masking.html) |
| BC | WSClean, [Basic cleaning](https://wsclean.readthedocs.io/en/latest/basic_cleaning.html) |
| WB | WSClean, [Wideband deconvolution](https://wsclean.readthedocs.io/en/latest/wideband_deconvolution.html) |
| PO | WSClean, [Polarimetric deconvolution](https://wsclean.readthedocs.io/en/latest/polarimetric_deconvolution.html) |
| V37 | WSClean, [Version 3.7](https://wsclean.readthedocs.io/en/v3.7/changelogs/v3.7.html), feature list. No detailed counting convention in MA or this announcement. |

A documentation-only search for the iteration option also returned excerpts from [Diverging clean](https://wsclean.readthedocs.io/en/latest/diverging_clean.html), [Combining pointings](https://wsclean.readthedocs.io/en/latest/combining_pointings.html), its [v3.2 page](https://wsclean.readthedocs.io/en/v3.2/combining_pointings.html) and the v3.0 manual [p. 90](https://wsclean.readthedocs.io/_/downloads/en/v3.0/pdf/#page=90) and [p. 71](https://wsclean.readthedocs.io/_/downloads/en/v3.0/pdf/#page=71). These were search excerpts only and supply no rules. The normal MAD conversion is standard statistics, rounded in the task to 1.4826.

Local reading on the same date (paths relative to the supplied main export, including partial reads and matching lines):

- Owner brief, `AGENTS.md`, `CHANGELOG.md` (#36 release history only).
- `core/py/src/{multiscale_image,gemclean_cli,lib}.rs`, `core/src/clean_certified.rs`, `core/src/gemclean/{measure,narrow,scratch,fits,replay,kernels,memlimit}.rs`. `core/src/gemclean/joined/resync_tests.rs` appeared in a call-site search. I stopped reading it when the search exposed a reference helper and excluded it as algorithm evidence.
- `core/examples/{gemclean_sim,sim57,stack57}.rs`, `core/src/bin/{stage0_bench,p10_bench}.rs`, `core/tests/gemclean_memory.rs`.
- `examples/w1_writeback.py`, `tests/{test_g8_gemclean,test_gemclean_start_model,test_lost_cycles_joined_32}.py`. Other file-name matches were inventory only.
- Public black boxes `gemclean.exe -version`, `--help`, fixture writes via `snel.core_ms_write`, the reported package version and callable names/signatures of `snel._core`, and the invocations below. No installed source, issue text or history used.

## Reproduction and notation

[probe.py](results/mit-spec-m8/probe.py) is the only probe. From the export root, in PowerShell:

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe' -I -B -W ignore research/results/mit-spec-m8/probe.py
```

Append group names to run a subset. The first word of a B citation is a group or a previously named case. The third column gives the relevant output, rounded for display. The script captures command output, creates a disposable fixture and products under its own directory and removes them. The CLI is the sibling executable, with model updates disabled. No timing comparison or equivalence claim. Common inputs are G8 `tiny_ms`, seed 20261180, 840 rows, 8 channels, centre source I=1 Jy, 64 × 64, 4 arcsec, natural, 64-bit FITS, four workers, no restore. `polar` and `spectra` replace only fixture DATA. `replay` varies dirty pixels, PSFs and headers of the fixture's public replay dump. Within a case the last occurrence of a repeated numeric option is the intended override.

- J means two joined output channels. MS means multiscale with explicit scales 0 and 4. C is the centre. In replay, B is grid index (19,43), hence FITS array [43,19]. In FITS-input tests B means FITS array [19,43].
- For the state sweeps, `nP@t`, `nT@t`, `nB@t` denote n picks and cycle stop PeakRule, Threshold or Budget at reported threshold t. The mask sequence is `phase2:threshold/achieved/continued_gain/continued_threshold`, with a dash for null. Finish is one-based. Report cycles are zero-based.
- Symbols below are component gain g, requested major reduction m, absolute final threshold F, final sigma multiplier s, mask floor A, mask sigma multiplier a, post-finish allowance L, major ordinal j starting at 1, component limit N and major limit K. Absent threshold terms contribute zero unless stated otherwise.

## Public basis

| ID | Rule | Public sentence and locator |
| --- | --- | --- |
| P01 | Discover support first and then clean more deeply on that support. | OS §2.2.3, first and second threshold paragraph, describes discovery followed by a constrained pass. §3.4 tests a 3σ to 0.3σ example. |
| P02 | Högbom support represents detected component locations. | OS §2.2.3 says the first-stage components define the second-stage mask. |
| P03 | A multiscale pick admits its centre on that scale alone. | MA Auto-masking and OS §2.2.3 explain why filling a large footprint would over-admit small components. |
| P04 | Ordinarily restrict discovery to the user mask. | MA Combining auto-masking with a regular mask says automatic support takes over after constrained discovery. |
| P05 | Combine relative and absolute discovery thresholds by maximum. | MA Specifying an absolute auto-masking threshold says the higher one ends discovery first. |
| P06 | Estimate noise before each major iteration on the integrated residual. | BC Automatic threshold specifies a robust deviation for wideband and polarised imaging. |
| P07 | Use the more restrictive of the final absolute and noise thresholds. | BC Manual threshold says either stopping criterion suffices. |
| P08 | Treat major gain as fractional peak reduction. | BC Using Cotton-Schwab illustrates a reduction of 80 percent at 0.8. |
| P09 | Provide a separate limit on masked iterations. | V37 feature list introduces `-auto-mask-nmiter` and separately identifies the iteration strategy option. |
| P10 | Use full-band significance for position and scale, with per-channel strengths. | OS §2.2 last paragraph applies the same principle in minor and subminor iterations. §3.5 evaluates a multi-frequency simulation. |
| P11 | Keep channel models separate and stop on the integrated image. | OS §2.1 explicitly distinguishes the output model planes from the stopping image. |
| P12 | Subtract the response in each participating plane. | WB opening paragraph describes separate PSF subtraction after common peak finding. |
| P13 | Fit a spectrum per component when requested. | WB spectral fitting example describes four terms as cubic and using the fitted values for both model and subtraction. |
| P14 | In a polarisation join choose one shape and position but measure a strength per polarisation. | PO opening paragraph separates integrated search from individual amplitudes. |
| P15 | Enable multifrequency weighting by default for joined channels. | WB Usage note says joining switches it on. |

## Input, dispatch and validation

Here and below a case name is the printed label in the linked script. H means the `contract` group's captured 0.7.0 help, which exits 2. Other refusals below also exit 2. Validation and file I/O may live in the CLI adapter. They are observable requirements at the M8 boundary.

| ID | Rule | Probe → output |
| --- | --- | --- |
| B01 | Defaults are I, one output, g=0.1, N=0, K=20. Zero N requests dirty imaging. | H option defaults. `phases zero` → Components, zero cycles, zero model. |
| B02 | Use the effective last value of repeated numeric options. | `phases above` overrides A=0.6 with 2 → recorded 2. `phases zero` overrides 40 with 0. |
| B03 | Split ascending channels at floor(k × input count / output count) for equal-width fixture channels. | `stats mad3` → [0,1], [2,3,4], [5,6,7]. `mad` → 4+4. H gives half-open channel range. |
| B04 | Use one weight grid for a channel join unless overridden, otherwise per output by default. | H `-mf-weighting`, `-no-mf-weighting`. `spectra sp4/sp9` last-pol weights start 0.25078039/0.24751458. |
| B05 | Canonicalise requested polarisations and remove duplicates. | `polar vI` → I,V. `uq` → Q,U. `ii` with join rejected as singleton. H accepts I,Q,U,V,XX,YY. |
| B06 | Require at least two distinct polarisations to join polarisations. | `polar I` → single-polarisation refusal. `I,XX` accepted. |
| B07 | A joined axis is contained within one clean. Each unjoined index on the other axis has its own clean and budget. | `polar iquv` → 8 entries, one run. `iqU` → two channel runs. `uq` → two polarisation runs. `contract ctind` → 2 × 15 picks. |
| B08 | Order report entries channel first, then polarisation within it. | `polar iquv` → 0 I,Q,U,V then 1 I,Q,U,V. |
| B09 | A single output accepts the channel join flag. | `stats valnj` → one pick. |
| B10 | Require a positive term count and a channel join of at least two outputs for polynomial fitting. | `stats statfit/valfit` → minimum one term / requires joined channels. |
| B11 | Refuse logarithmic fitting, squared-channel joining, channel interpolation, gap or custom frequency divisions and linked polarisations. | H unimplemented list. `stats valnofit/valnonlin` → not implemented. |
| B12 | Refuse a multiscale clean requesting several polarisations. | `polar iV` → one at a time. This narrows PO's combinations. |
| B13 | Restrict user FITS masks to one polarisation. | `spectra sp13` → refused even for joined IQ, unlike PO's general masked mode. |
| B14 | Automatic masking accepts one or joined polarisations. | `stats valnpol` → unjoined IQ refused. `contract ctboth` → joined IQ in two independent channels, two automatic records. |
| B15 | Neither mask form takes a Gram operator, audit or certified stop. | `spectra sp13` refusal lists all three. |
| B16 | Multiple output channels additionally exclude floor iterations. | `stats stataudit/valcert` → channels-out exclusion list. |
| B17 | Automatic masking requires a peak-fraction stop or minor-to-threshold, including with MS. | `phases default/stale/single`, `contract ctmm/ctmultimask` refused. `phases one/to` both 40 picks. |
| B18 | A nonzero stop tolerance is unavailable for either join, MS and automasking. | `stats valbad`, `contract ctstop` refused. `statstop/cttol` accept explicit zero. |
| B19 | Require 0 < g < 2 on the point path. | `stats statzero` gives interval. `statdown` accepts 1.5. |
| B20 | Do not clamp or newly reject m outside [0,1] in the observed point cases. | `edges g0/g101` → one pick per first pass / continued gain 1.169351. `contract ctneg` → continued gain −0.1. |
| B21 | Presence of either automatic option enables the state machine even for value zero. Reject negative values. | `limits A0/N/AN`, `phases none` → active zero schedules, negative values refused. |
| B22 | With both sigma options require a > s. | `limits Z`, `edges ej` → reversed and equal values refused. `limits Y2` accepts 3 and 2. |
| B23 | Parse absolute mask values as plain Jy numbers. | `edges mjy` → cannot read 600mJy, despite MA's unit suffix example. |
| B24 | Parse L as a nonnegative integer, default 2. | H, `masks vempty` rejects −1. `phases nm0` accepts zero. |
| B25 | Accept only dual (default) and single for major iteration mode. | H, `masks vbad` → mode X refused. `vnum/vmode` succeed without automatic masking and have no mask sidecar. |
| B26 | Require both user FITS and automatic masking for `-fits-mask-after-auto`. | `masks vafter1/vafter2/vafter3` → each missing prerequisite refused. |
| B27 | Require MS for `-fits-mask-scales`. | `masks vbounds` → refused. `stats valmask` accepts the flag on MS even without a FITS input. |
| B28 | Fast subminor is a point-only option with m or minor-to-threshold. | `masks vfastM/vfast` refused. `contract ctmissing` accepts fast joined IQ. |
| B29 | Restrict `-radler-residual` to dual, automatic, point runs. | `masks vrc/vrcS/vrcM` refused. `spectra sp14` accepts IQ in this mode. |
| B30 | Refuse unsupported local RMS options, CASA and horizon masks, and a clean border. | H exclusions, `stats vallocal` refused. OS §2.2.3 describes a local extension beyond this contract. |
| B31 | Saving masks requires automatic masking and one polarisation. | `masks vsave`, `polar YY,XX` refused. `stats valps` saves on Q. |
| B32 | Save only one mask set, hence require joining when there are multiple output channels. | `stats valnjs` refused. `valnja` without save runs both channels. |
| B33 | Exclude save with prediction-only or replay. | H and `replay noSave` (fixture replay with `-save-masks` → refuses predict or replay). |

## Joined image, picks and exact cycles

Let entry (k,p) have residual R, model X and beam H with central sample h. Define c[k] from the **first polarisation of this group** by dividing its channel weight sum by the sum over its channels. Let b be the polarisation factor. A single participating channel has c=1. All sums below run only over the group.

| ID | Rule | Probe → output |
| --- | --- | --- |
| B34 | Require positive channel weights. | `replay zeroW/badW/both0` → every joined channel needs positive weight. |
| B35 | Require positive PSF peaks. | `replay badP` → zero peak refused, even in just one plane. |
| B36 | For a joined polarisation group containing I or mixing any Stokes parameters with XX or YY use b=1. | `factors` tested all 57 distinct subsets of size ≥2, including Q+XX and Q+XX+YY, both 1. `polar IQ/IV/IQU/IQUV/I,XX` report 1, with peaks 3.003420, 3.996544, 4.005599, 4.503942 and 6.498414. |
| B37 | For a subset of Q,U,V alone or exactly XX,YY use b=1/(participating polarisation count). A singleton run uses 1. | `polar QU/UV/XX,YY` → 0.5, `QUV` → 1/3. Independent `uq` runs pick full 0.4947815 and 1.001493 despite top-level factor 0.5. |
| B38 | The search image is J(R)=b Σk c[k] Σp R[k,p]. Use the first polarisation's weights for every p even if flags differ. | `spectra sp4/sp6/sp7` errors against that formula ≤9e−16 at the peak. sp4 first weights [0.24956402,0.375342,0.37509398], last [0.25078039,0.37102230,0.37819731]. |
| B39 | Sum signed values before taking magnitudes. | `replay signed` at weights 1:3, (9,−3) loses to (−1,0). `spectra can1` opposite I,Q → zero peak, zero picks. |
| B40 | Search the largest eligible absolute value, retaining the sign in the plane updates. | `replay neg` −2 beats threshold 1.9 → model −1 in each plane. `masks fitoff` finds a negative off-axis component. |
| B41 | Resolve the tested equal-magnitude tie in favour of the earlier grid index. | `replay tie/avg` → B before C, including B negative and C positive. |
| B42 | Point candidates at the absolute threshold are still eligible. Zero is never a component. | `replay eq/eq2` → one at 1 and two at 0.5 starting from 1 with g=0.5. `unsigned` → one at gain 1 then no more. |
| B43 | The point fraction test also permits equality. | `replay strict` m=g=0.5, K=1 → two picks leaving 0.25. |
| B44 | For a nonzero point pick at x form each plane's candidate flux from g R[k,p](x)/h[k,p], including weak or opposite-signed planes. | `replay psf` R=(8,−4), h=(2,4), g=0.5 → (2,−0.5), residuals (4,−2). `polar iquv` → signed vector (0.3,0.1,−0.1,0.2,0.4000003,−0.2000001,0.3,−0.1). |
| B45 | Count a simultaneous vector update as one component even if individual entries are zero. | `polar iquv` one run, one pick across eight models. `replay signed` one pick, second plane zero. |
| B46 | For t terms use the weighted mean of channel centres as νref and powers 0 through t−1 of ν/νref−1. | H fit option and `spectra sp2` → reported and calculated 1283895794.514209 Hz. |
| B47 | Apply a weighted least-squares projection to the **normalised** point flux vector before subtraction. Use c as squared-error weights. | `replay psffit` → both 0.125. `spectra sp2` matches normalise-first [0.29372870,0.34045457,0.39652561], versus [0.29372762,0.34045601,0.39652495] fitting raw residuals first. |
| B48 | Fit each polarisation separately using the shared channel weights. | `polar iq` one term → I=0.3498265, Q=−0.04947904 in both channels. `spectra sp5` U constant 0.09954858 with I weights. |
| B49 | Permit excess terms and rank loss in the tested cases. | `replay line/over` 2/3 terms on two distinct centres give (4,−2). `rank` same centres gives (−0.5,−0.5), like `flat`. `slope` returns (0.1333333,−0.06666667,−0.4666667). |
| B50 | At MS scale zero use the **integrated** PSF peak for the common scale gain. | `replay psfms/psfmsfit` weighted peak 3.5 → (1.142857,−0.5714286) or constant −0.1428571. The point rule gives different answers. |
| B51 | Pass each plane's own response into the minor loop where the beams differ. | `polar IQUV` flags beam-of-first true,true,false,false. `replay psf` subtracts 2×2 and 4×(−0.5). |
| B52 | Keep the exact major residual distinct from the minor approximation and refresh it even on component exhaustion. | `stats statno` cycle 1 peak 0.999982237, absolute flux 0.52170335, nonzero stale error 8.95e−6, next exact peak 0.47829735. `sky sky0` final Q and residual recorded on Budget. |
| B53 | Without automasking, test the exact residual against the current final threshold before spending another cycle. A positive threshold already above the initial peak can stop without a cycle. | `precision less2` → Threshold, no cycles. `check ck14` same even for N=0. `stats statauto` recalculates 0.6128278 then 0.3618722 rather than terminating at the previous value. |
| B54 | At zero threshold a vanishing plain point image can consume all K without a further pick. | `replay cancel` 0 picks/20 cycles, `unsigned` 1/3. `boundary bz0` 0/3 MajorCycles. |
| B55 | In the plain point path exact threshold has priority over coincident limits, otherwise report the exhausted limit. | `check ck11/12/13` → 7T Threshold, 7B Components, 7T Threshold. `stats statno` → MajorCycles after 7P,7P. |
| B56 | Retain the other joined stopping options without automasking. | `stats statstale/statmisfit` → 7P,11B with stale rule and 4M,4M with misfit 0.5. H gives first m=0.95 by default, subsequent measured rule, ratio 1, floor 0.01. |
| B57 | For point resynchronisation honour drift, tau, periodic and threshold triggers and count them separately. | H defaults 0.1 relative picked-pixel drift, 0.5 weak-greedy limit, 2000 picks. `sky sky5` → (2,2,0,1). `stats statfix` every=1 → 18 periodic for 18 picks. |
| B58 | Patch width can affect point selection. Correct accumulated out-of-patch contributions and recheck at threshold. | `replay patch` B outside patch rises past 0.5 and is cleaned, 3 picks vs `slow` 4. `sky sky9` patch 2 → 2000 correction terms, 5 threshold resyncs. |
| B59 | For each run keep the integrated signed model and absolute component work distinct. | `spectra sp4` model flux 0.4502327 vs cycle absolute flux 0.7252012. `sp5` 0.4502327 vs 0.5491915. |
| B60 | Integrate per-plane misfits with the group coefficients. | `polar IQ` Q0=7.491316 ≈ 6.243922+1.247395 from `Qi`. `UV` Q0=1.875472 at b=0.5. `stats statno` unit point Q0≈0.5. |
| B61 | Keep exact change, predicted change and gap per major cycle. | `stats statno` cycle 0 ΔQ=−0.3856117503, prediction −0.3856093717, gap −2.37866e−6, relative gap −4.75733e−6 (gap/Q before). |
| B62 | Preserve channel-specific FITS and MFS products, with polarisation suffixes for several polarisations and one PSF per channel. | `check check` → 0000/0001/MFS × dirty,model,residual,psf. `polar iquv` → each prefix has I,Q,U,V products and one psf. |
| B63 | For the multi-pol FITS MFS dirty, model, residual and PSF products use the **last** polarisation's weights in the observed joins, distinct from the first-pol search. | `spectra sp4` I max error 0.001685785 with first vs 4.44e−16 with last. `sp7` XX first error 0.002175275. `details mf0/1` last-weight errors zero on these four products for I and XX respectively. |
| B64 | Reorder must preserve fixture FITS contents. | `sky sky12/13` default joined IQUV vs no-reorder → byte comparison True for 39/39 products. H describes temporary visibility and dirty storage. |

### The #36 regression

| ID | Rule | Probe → output |
| --- | --- | --- |
| B65 | Default to the unrestricted point search over allowed pixels, including pixels lifted above threshold by subtraction. | `sky sky0/2` default vs explicit no-fast → 12/12 FITS byte comparison True. `replay slow` includes B after its value rises from 0.45. |
| B66 | When fast is requested, freeze the minor pass candidate set at entry using magnitude ≥ max(pass threshold, (1−m) × opening peak) within the active mask. | H fast option. `replay guard` leaves B=0.825 after two picks. `fastEq` admits B initially at 0.5, giving 4 picks in one cycle. |
| B67 | Rebuild that set for a new pass. | `replay fast` reaches B on a second major (3 picks total), `slow` 4 in one. `check ck2` continues below the old discovery threshold. |
| B68 | Do not backfill omitted discoveries after transition. | `replay outside` fast+auto leaves B=0.91875 and reports Threshold. `inside` unrestricted has B model 0.9324585 at budget. |
| O01 | Keep the comparison protocol for #36 separate from the user option. | **own**, `CHANGELOG.md` #36 says closed null and specifies no-fast on the comparison side when judging cycle counts or residual excess. No recreation of the historical observation here. |

## Noise and thresholds

For an even sample count the upper median is order statistic n/2 with zero-based indices. The ordinary median averages the two middle values. MAD uses the same median convention for the image centre and for the absolute deviations about that centre. Use the **whole** joined residual for noise, including disallowed pixels. Restrict the peak search separately.

| ID | Rule | Probe → output |
| --- | --- | --- |
| B69 | Plain joined Högbom uses double upper-median MAD × 1.4826. | `precision math0` plain threshold/22 = 0.02785580788087695. Upper gives 0.027855807880876948, averaged gives 0.027833909364164435, uncentred gives 0.027911326778389516. |
| B70 | The plain residual MAD field follows that convention too. | `precision math0` final 0.025070269397486206 matches upper, averaged gives 0.025050612893162683. |
| B71 | With automatic masking, cast integrated residual samples to f32, take ordinary MAD in f32 and multiply by f32(1.482602218505602), then widen. | `precision math0–7` all match f32 multiplication. math0 gives 0.027833953499794006. math5 rules out f32 division by the rounded normal quartile and math7 separates f64 multiplication. `stats mad` rounded factor 1.4826 gives 0.027833910658955574. |
| B72 | Use this automatic estimator even with double gridding, MS and a static mask. | `stats mad4` double 0.027833936735987663. `phases m0` MS 0.027833953499794006. `boundary be3` one permitted pixel still yields 5σ=0.1391698. |
| B73 | For joined polarisations use J(R) for automatic noise, not the disk MFS image. | `spectra sp10` direct joined 0.12078002, sidecar 0.12078002095222473. `stats mad5` disk I gives 0.0278444774 vs recorded 0.0278339535. |
| B74 | Compute D=max(F,sσ,A,aσ) on each discovery entry. | `phases both/higher` → 0.6 and 0.8. `limits sabs` → 0.612347 over A=0.6. `transitions ts15` → 0.612347,0.3615933,0.2135239,0.1260895,0.1. |
| B75 | On the transition continuation use T=max(F,sσ) with that major's opening σ. | `limits Y` uses 2×0.0278339535=0.055667907 while the next major uses 0.026626773. `phases both` floor 0.2 wins. |
| B76 | In a new phase-two major with s present recompute T, even for explicit s=0. | `edges singleB` floor 0.1. `transitions ts13` explicit zero → 0.2. `contract ctsigma0` → 0. |
| B77 | Without s, phase two inherits the last pass threshold. If no transition continuation ran, it retains D even with a lower F. | `edges singleF` D=0.6, F=0.2 → 5T@0.6,0T@0.6. `phases gain` same carry in dual. `limits T` after continuation → 0.04 on all three report cycles. |

## State machine and budgets

One state per clean group. A **pass** is a single minor-loop invocation. A **major** contains its first pass and at most one continuation followed by a measurement update. An opening in phase two means discovery finished in an earlier major. The continuation itself is constrained but belongs to its original major. Read these tables in order.

| ID | Rule | Probe → output |
| --- | --- | --- |
| B78 | Start in discovery with no finish index, even with a saved seed. | `warm wcontinued` phase2 false, finishes at 1, all 12 picks constrained. `wdisabled` finish null. |
| B79 | Enter the mask schedule before testing zero budgets. | `phases zero` N=0 → Components, zero report cycles, one mask row. `limits ze` K=0 → MajorCycles, one row. `precision trial10` both zero → Components. |
| B80 | In discovery start a pass even when the allowed peak is below D. | `phases above` D=2 → zero-pick finish at 1, then a second zero cycle. `boundary bd22` K=1 → only the first. Empty FITS input has its own exit below. |
| B81 | Use g for the first pass and m for the requested major reduction. Minor-to-threshold acts as m=1 in the transition. | `phases one/to` achieved 0.40951, continued gain 1. `check check` first four 0.1 updates give 0.343899965. |
| B82 | Determine discovery completion from the **first** pass. Point Threshold ends discovery even if the fractional goal was also crossed. | `boundary bd0/bd3` after four picks ≈0.656. D=0.67 finishes at 1. D=0.65 has not finished, although its continuation reaches D. |
| B83 | A first-pass Budget also marks discovery finished, even above D. | `transitions ts16` N=4, D=0.01 → 4B, finish 1, residual 0.6560943. `check ck5` MS also finishes on 4B. |
| B84 | A first-pass PeakRule leaves discovery open. A continuation cannot change that major's finish decision. | `check check` 5T at 0.6 in cycle one, finish **2**. `sky sky14` third report cycle 9T, finish **4**. |
| B85 | MS must supply its own major-request flag, including a fraction-limited first pass when the last pick also crosses D. | `boundary bd7` same D=0.67 as bd0, MS 4T but continued at 0.67 and finished at 2. `replay mseq` threshold equality at entry → no MS pick. `details dt9–12` finish 1 at m=0.39,0.40,0.41 but still open at 0.38 with D≈0.612347, unlike point dt13. See O39. |
| B86 | Preserve the zero-image distinction. | `boundary bz1/4` Q with D=0 → point finishes 1, two zero cycles. MS does not finish within three cycles. `bz2/5` positive D=0.1 → both finish 1. |
| B87 | Store the first finishing j permanently. Only subsequent major openings have phase2=true. | `check check` finish 2, phase flags false,false,true,true. |
| B88 | In single mode return for a major update after the first pass. Leave achieved zero and both continuation fields null. | `check ck0/1` point and MS → 4P,1T,2P,2P with no continuation. |
| B89 | Do not attempt continuation if no further major is allowed, or the first pass exhausted N. Leave achieved zero in those cases. | `limits n1/f0`, `edges last` → 5T, achieved 0. `phases end` K=1 before finish → 4P, achieved 0. |
| B90 | When L=0, dual may still continue **before** discovery finishes. | `edges noA` 5T,0T, finish 2, one masked pick. `transitions ts10` finish 1 → no continuation. |
| B91 | In eligible dual discovery, use achieved reduction u≈1−end_peak/open_peak, on magnitudes of the first pass, prior to the exact major. | `limits Y` gives 0.4095100164413452 after five picks, `check check` 0.3438999652862549 after four. The script's f32 end/start estimates reproduce both figures. `contract ctgrow` g=1.25 → 0.75. `sky sky5` 0.6073407 vs a different post-major reduction in sky8. |
| B92 | If discovery stays open, continue at m and D even when u exceeds m, for nonzero m. | `check check` u=0.3439 > 0.3 → continuation 0.3 at 0.6. `limits A0` repeats 7+7. `contract ctneg` continues at −0.1. |
| B93 | If discovery finishes with u < m, use remaining fraction 1−(1−m)/(1−u) and T for the continuation. | `phases mid/hi` same u≈0.40951 → 0.1532456/0.6612982. `phases fraction` u=0.19,m=0.3 → 0.1358025. |
| B94 | Skip a zero or exhausted remaining reduction. Preserve the measured u when the decision was evaluated. | `boundary bd8/9` m=0.40951 and 0.40951001 → no continuation, bd10 m=0.40951002 → 6.026613e−9 and one additional pick. bd20 m=0 → none. |
| B95 | The continuation uses the same component gain g. The adjusted gain in the log controls the peak fraction. | `precision trial2` five discovery plus two continuation picks → 0.5217033 total flux, consistent with seven 0.1 updates. |
| B96 | Begin the default continuation from the beam-corrected minor residual of the first pass. Only the completed major returns to the measurement. | H residual option, `sky sky5/8` 98 initial picks and 12 continued in one cycle vs 98 then a new cycle. `stats statfix` single combined ΔQ. |
| B97 | The comparison switch uses the first-pass model and image-sized PSF with circular convolution on a 1.1× grid for this handoff. | H `-radler-residual`. `sky sky5/7` same u, gain and 55 support pixels, model flux 0.7686057 vs 0.9998638. |
| B98 | Use at most one pass on a phase-two opening, at original m and component gain min(2g,1). | `precision trial2/6/7` phase-two drops 0.4782974→0.1959154 in four, 0.1680813→0.0268954 in two, 0.1600115→2.77e−6 in one. `check ck15/17` g=1.5/0.3 → capped point update / MS ratio ≈0.4. |
| B99 | Count L complete majors after finish, bounded by K. Do not charge the transition continuation to L. | `phases nm1/nm3` finish 2 → 3/5 cycles. `limits n2/n3` finish 1 → 2/3. `boundary bd25` single L=1 → 2. |
| B100 | If budgets allow, perform the first phase-two opening even if the transition continuation already reached T. | `transitions ts9` → 7T@0.5,0T@0.5. `edges tight` → 6T,0T. |
| B101 | Stop phase two on its own threshold exit without filling unused L. | `transitions ts22` L=7 → 7P@0.4,1T@0.4. `phases above` second zero cycle is last. |
| B102 | Preserve the automatic run's Threshold label on terminal first passes, including K or L truncation and first-pass Budget. | `transitions ts11/ts16/ts21/ts7` → Threshold on 2B,4B,final 4P and phase-two 1B respectively. |
| B103 | When the continuation spends the remaining N and another major would be requested, record Components plus an extra mask opening without a report cycle. | `transitions ts17/ts3` → one cycle, two mask rows, finish null/1 respectively. `check ck6/ck9` MS reproduces both forms. |
| B104 | Report one major record for both passes together, with first peak, combined picks and last pass threshold and stop. | `check check` sidecar first two openings at 0.6. Report 5T@0.6 then 4P@0, cumulative 5,9,11,13. |
| B105 | Keep the automatic accounting independent of the report's terminal reason. | `phases budget` finish 1 with residual 0.8099888 > 0.6 and run Threshold. `phases b5` finish null on Components with residual 0.5904866 < 0.6. |

## Support, continuation files and diagnostics

Use grid index x×n+y internally. For a FITS image the array element is [y,x]. A support plane is a set of eligible centres. Keep user input U, carried planes S, newly detected support Dₖ and the active search restriction distinct. In this section k indexes **scale**. Plain Högbom has one scale at 0 px.

| ID | Rule | Probe → output |
| --- | --- | --- |
| B106 | A FITS user mask is a single matching spatial plane. Singleton higher axes work. | `masks fitone` accepted. `fitshort/fitcube` rejected for 32×32 / NAXIS3=2. MA also permits frequency cubes outside this implementation. |
| B107 | Treat any value unequal to zero as selected, including negative, tiny and tested non-finite floats. | `masks fitneg/fittiny/fitnan/fitinf` each → 1 selected and 1 pick. `fitint/fitbyte/fitoff` exercise i16, u8 and f64. |
| B108 | Apply the pixel transpose once at the boundary and do not impose an extra point-source border. | `masks fitoff/fitedge` ⇒ only [19,43] / [0,0] in the output model. |
| B109 | An explicitly empty FITS search has a distinct no-work exit. | `masks fitempty/ea` → Components, 0 picks, no cycles, unmasked residual peak 0.9999822. ea saves zero support and finish null. |
| B110 | With no automatic option use U throughout. Report full residual peak outside that restriction too. | `boundary be2` → 4P,2B in a one-pixel mask. `masks fitoff` opening 0.01185091, final global peak 0.999966. |
| B111 | With ordinary automatic masking, discovery is limited by U if present. Subsequent constrained passes use the automatic support including S. | `masks oa/na` → 0 vs 15 picks when U excludes/includes C. `warm wconflict` S at C overrides disjoint U in constrained pass. |
| B112 | With `-fits-mask-after-auto` search without U during discovery and admit U in union with automatic support in the constrained pass. | `masks or` 15 outside U and 10 masked. `or2` D=2, no discovery, 15 picks solely at B. `os` exercises single. |
| B113 | Save the union of per-channel nonzero cumulative point models from this run, plus carried point support, for the saved point plane. Include centres first cleaned in a constrained pass. | `sky sky5/6/9/14` model-union XOR mask = 0. `masks or2` saved B. `warm wdisabled` retains S. |
| B114 | Do not save every pixel of U merely because the union was available. | `masks or/or1` disjoint U, only C saved even on early exhaustion. |
| B115 | For MS retain per-scale **discovery** support separately from U. Constrained-only FITS picks do not automatically populate saved scale planes. | `warm scaleA/limitA` constrained pick in each case, saved counts [0,0]. `masks offneg` two negative discovery picks at B → [0,1]. |
| B116 | Unless scale bounds are requested, test U at the centre only. With bounds require the shape support to fit inside U. | H. `warm scaled/limited` U={B}: [0,1] vs [1,0], nonzero model counts 4095 (including transform roundoff) vs 1. `scaleA/limitA` show the same choice for the deferred user mask. |
| B117 | Save support even on an early exit. | `phases zero/budget/m3` → [0], [1], [1,0]. `warm wdisabled` → [1] with zero new picks. |
| B118 | The file is `<prefix>-masks.fits`, BITPIX=8, NAXIS=3, axes n,n,number of scales, matching celestial WCS, CTYPE3=SCALE, BTYPE=Mask, NSCALES and zero-based SCALE000 etc in px. | `warm seed/seedM` headers → [0] and [0,4] and pixel counts from `masks na/mscen`. |
| B119 | Use the actual ordered scale list, including repeated scales. Do not force a point plane into an explicit MS list. | `check ck18/ck19` input 4,0,4 → 0,4,4 and input 4 → 4. |
| B120 | On an automatic start from a previous model, carry available mask planes separately from that model. If absent warn and start with empty support. | H. `warm wcontinued/wnoseed` same initial dirty centre 0.8999858, 12 vs 0 picks, masks_continued true vs false. |
| B121 | Treat the start image as fixed during solving, report and write its sum with the newly fitted model. | `warm wcontinued` start flux 0.10000005, dirty 0.8999858, final 0.745815, residual 0.2541936. `wnoseed` retains 0.1. |
| B122 | Reject a mismatched scale list, including changing point to MS or vice versa. | `warm wbad/wbadlist/wmtop` refuse [0]→[0,4], [0,4]→[0,6], [0,4]→[0]. |
| B123 | Require numeric scale metadata consistent with plane count, byte mask planes and matching phase centre. | `warm wmissing/wns/wpix/woffset` rejected. `wbyte` value 255 at B → one saved centre. |
| B124 | Preserve observed permissiveness of the seed-mask header for the tested changes. | `warm wsize/waxis/wtype/wgrid` changed CDELT1, CRPIX1, CTYPE3 or CTYPE1 individually accepted, support at B. Do not extrapolate to model headers. |
| B125 | Enforce start-model grid and channel matching in the adapter. | H requires I, same size, scale, phase centre, frequencies within 1 kHz and excludes predict, replay/dump, certified, Gram, floor and audit. |
| B126 | Put aggregate `picks`, `fits_mask_pixels`, `fits_outside_picks` and an ordered `auto` array in `<prefix>-mask.json`. Missing FITS counters are null. | `check check` null,null,13 with one automatic record. `contract ctboth` total 30 and two groups. `masks or` 1,15,15. |
| B127 | Count masked picks whenever the pass has a mask, including discovery under U. Compare FITS-outside counts to original U even when deferred. | `masks na/or` 15 vs 10 masked of 15. FITS-outside 0 vs 15, automatic outside 0 in both. |
| B128 | Each automatic record carries optional `auto_mask_sigma`, `abs_auto_mask`, integer `auto_mask_nmiter`, nullable `finishing_iteration`, `masked_picks`, `outside_picks` and `cycles`. | `check check` null,0.6,2,2,9,0 and four rows. `limits un` finish null. |
| B129 | Each opening carries `index`, `sigma`, `threshold`, `phase2`, `achieved`, `continued_gain` and `continued_threshold`. Use null for absent continuation, distinct from threshold 0. | `check check` row 2 → 2,0.0164360572,0.6,false,0,0.30000000000000004,0. Row 3 is in-mask with two nulls. |
| B130 | Retain report structure for single-pol joined, separate channel runs, multiple polarisations and replay. | `check check` top-level run and channels. `stats valnja` per-channel runs. `polar iquv` entries and runs. `replay slow` replay JSON with scalar cycles and components. |
| B131 | Preserve progress lines with one cumulative pick count per major, plus the mask decision log and finish index when available. | `check check` CLI 5,9,11,13 and “threshold reached in major iteration 2”. |

## Rust boundary to retain

These are local compatibility requirements (**own**). Visibility is from the surviving caller. Where the caller supplies only `None`, or only consumes a field, its private concrete type cannot be recovered. Keep the named access and infer no private ABI. The adapter choices in the next section pin down those gaps for the two fresh writers.

| ID | Rule | Local constraint |
| --- | --- | --- |
| O02 | Provide public `gemclean::mask::Masking` with exactly the four constructible fields `seed`, `fits`, `auto`, `fits_after_auto`. | `core/py/src/multiscale_image.rs` imports it and constructs None, Some(collection of bool), None, false without struct update syntax. |
| O03 | Retain `gemclean::multiscale::run_multiscale_masked` with positional inputs: borrowed slice of (measurement ref, beam ref, cropped f64 PSF slice), f64 weight slice, optional fit, settings ref, MS settings ref, f64 beam pixels, optional Masking ref. Return Result with String error. | Same caller passes one tuple, [1.0], None and Some(&masking) inside a detached call. Its measurement borrows its inputs. No static lifetime required. |
| O04 | Accept `gemclean::Settings` with gain, `cycle_stop: CycleStop::Threshold`, threshold, auto_threshold=None, max_components and max_major plus Default. | Same binding uses f64 gain/threshold and usize limits. |
| O05 | Accept `MultiscaleSettings` literal with scales `Vec<f64>`, max_scales usize, scale_bias f64, shape Shape, sub_minor_gain and divergence_limit f64, allow_negative bool, positive_from `Option<ScaleBound>`, cache, fourier_resync, budget, trace, single and mask_bounds_scales. | Binding uses Shape::TaperedQuadratic, divergence_limit 4, ScaleBound::parse(&str), FourierResync::Off, cache/budget/trace None and last two booleans false. |
| O06 | Accept a borrowed `clean_certified::Measurement` with `side() → usize`, `residual(&[f64]) → Result<(Vec<f64>,f64),String>`, `gram_apply(&[f64]) → Result<Vec<f64>,String>`, `release() → Result<(),String>`, `shares_parked(&Self) → bool` for sized types. | `clean_certified.rs` trait, `measure.rs` implementations, Python binding's minimal implementation. Keep the trait's existing defaults. |
| O07 | Accept `gemclean::Beam::from_double(n,psf2n,patch)?` and `beam.convolve(&[f64])` yielding a dense f64 vector. | `multiscale_image.rs` checks n≥2, n² for dirty/mask/model/residual and 4n² for psf2n. Cropped PSF (i,j) comes from (i+n/2,j+n/2) in side 2n. |
| O08 | Leave the image-only residual and objective to Measurement. | Binding and `replay.rs` supply dirty−beam(model) and Σ model×(beam(model)−2 dirty). This objective can be negative. Do not substitute the visibility objective. |
| O09 | Keep `out.joined.integrated` as a `gemclean::Outcome`-compatible common result. | Binding copies model and residual slices, reads steps.len(), cycles.len(), stop, residual_peak_abs(), target_threshold, timings.total and q_final. Each cycle exposes (peak_start f64, threshold f64, components usize). |
| O10 | Preserve the exhaustive `StopReason` variants Threshold, Components, MajorCycles, CycleBudget, Diverged. | Binding maps them to threshold, components, major cycles, cycle budget, diverged. In the exported binding on non-Threshold include residual_peak_abs and target_threshold in Python. |
| O11 | Preserve MS result fields end, sub_minor_loops, convolutions, beam_pixels, scales and cloneable dropped. | Binding matches `MultiscaleEnd::{Normal,Stalled,Diverged}`, returns lower-case names, and reads each scale's (scale f64, kernel_side usize, bias f64, psf_peak f64, gain f64, components usize, flux f64). |
| O12 | Keep the surrounding MS entry points separate from the pass protocol. | `core/py/src/multiscale_image.rs`, `lib.rs`, `stack57.rs`, `stage0_bench.rs` and `p10_bench.rs` reference `theoretic_beam(uvw,freq,weights,n,pixel) → Option<f64>`, level_name(), Shape and shape_function. M7 owns these. |
| O13 | Retain common Outcome access for point callers. | `core/examples/gemclean_sim.rs` uses gemclean::run(&measurement,&beam,&settings,None), steps with pixel/peak, cycle gap_relative/dq_predicted, q0/q_final, resyncs counters and total(), correction_terms, work, timings, tau_quantiles() and to_json(None). No surviving external joined function call identified. |
| O14 | Expose the CLI through its existing boundary. | `core/py/src/gemclean_cli.rs` calls gemclean::cli::main(&args). The joins, mask lifecycle and reporting must remain reachable there even though that caller's downstream Rust file is absent. |
| O15 | Use the existing FITS and grid conversion layer for plane order. | `core/src/gemclean/fits.rs` has read, read_planes_u8, write_planes_u8 and gridder_to_fits. Its transpose maps grid[x×n+y] to FITS[y×n+x]. |

## M7 ↔ M8 minor-loop contract

**Own interface choice where callers are absent.** The following is a typed protocol, not recovered source. It fixes data, ownership and sequencing. The private names can be adapted together. Inputs named “borrow” live through the call only. All fallible operations return Result with String error and abort on failure. No extra operation may silently consume a component or a major. Use the same protocol for one channel and the image-only binding.

| ID | Type or call | Owner and effect |
| --- | --- | --- |
| O16 | `Plane = Vec<f64>`, `Planes = Vec<Plane>`, `Bits = Vec<bool>`, `Support = Vec<Bits>`. | M8 logical storage. Planes are entry-major, each n² in grid order. Support is scale-major, each n². None means unrestricted, Some(all false) means no pixel. Preserve precision at public boundaries. |
| O17 | `Seed {scales: Vec<f64>, planes: Support}`, `Auto {sigma: Option<f64>, absolute: Option<f64>, after: usize, mode: Single or Dual, approximate: bool}`. | M8 owns decoded state. For O02 use `Option<Seed>`, `Option<Bits>`, `Option<Auto>`, `bool` respectively. Keep seed support distinct from the optional fixed model provided through Started. |
| O18 | `Group<M>` borrows entries `&[(&M,&Beam,&[f64])]`, normalised coefficients `&[f64]`, optional `&Fit`, `&Settings`, optional `&Masking`. | M8 validates nonempty group, equal sides and lengths, finite positive weights and compatible input grids before work. MS accepts one polarisation and one entry per channel. For O03 normalise supplied raw weights once. |
| O19 | `Fit` borrows channel frequencies and weights and carries term count and reference frequency. `integrate(planes) → Plane` and `project(values: &mut [f64]) → ()`. | M8 supplies J and the spectral projection to both kernels. Project one spectrum at a time in entry order, identity if no fit. Use stable weighted least squares and restrict to identifiable terms for deficient rank. |
| O20 | `prepare(group, &MultiscaleSettings, beam_pixels: f64) → Engine`. | M7 once per run. Own resolved ordered scales, shape kernels, gain factors, borders, convolver/cache/trace state, scale counters and dropped list. Return scale metadata to M8 **before** validating carried scales. No new masks per major. |
| O21 | `user_support(&Bits, bound_shapes: bool) → Support`. | M7 expands a user plane into one centre eligibility plane per resolved scale, applying shape containment only when requested. Apply native scale borders independently on every search. M8 supplies one identity plane for point cleaning. |
| O22 | `initial(group) → (Planes, Vec<f64>)`. | M8 starts zero incremental models, obtains residual and Q per entry via Measurement, retains initial dirty and Q0, and releases parked resources when safe. In `measure.rs`, Started adds the initial model in residual(). Never add it again before a measurement. |
| O23 | `open(j, residuals, remaining) → Pass`. | M8 integrates exact opening residuals, computes noise and threshold, records a mask opening if enabled, checks limits, chooses support and sets stage 0. In a plain run check exact stop before invoking the minor. |
| O24 | `Pass` contains n, one-based major, stage 0 or 1 and remaining N (usize), phase2, masked, discover (bool), threshold and component_gain (f64), cycle stop and its parameters, optional borrowed support, group and borrowed opening residual planes. | M8 owns the pass description. Stage, phase2 and masked are independent. Discovery with U is masked. Stage 1 is masked even in phase one. Pass the effective g and m separately. Define remaining as N minus all accepted picks, including earlier stages. |
| O25 | `minor(&mut Engine,&Pass) → PassResult`. | M7 owns scale selection, subminor iterations and temporary residuals. Restrict each scale's candidates before selecting a peak. Read every channel at the common location, apply the per-scale gain and shared projection, update every plane and record one event per accepted component. M8 supplies an equivalent point operator. |
| O26 | `Pick {pixel: usize, scale: usize, peak: f64, flux: Vec<f64>}`. | A grid index, resolved scale index, signed pre-update search value and signed, projected entry increments. M7 supplies these in selection order or streams them to an M8 sink. Preserve repeated, negative and zero-in-some-entries picks. Do not infer MS centres from the rendered model. |
| O27 | `PassResult` returns per-entry model delta, end residual view or a way to materialise it, picks, opening and end search magnitudes, exit, wants_major, and work/ΔQ counters. | M7 owns accurate scale-peak and stop decisions. Exits distinguish threshold, fraction, budget, stale/misfit rule, stall and divergence. Expose whether the **first** pass requests another major independently from the displayed stop of the combined cycle. Return no stale cache view after next mutation. |
| O28 | `accept(result)` consumes one pass result. | M8 appends picks once, sums deltas and work, accumulates absolute flux and predicted ΔQ, counts mask violations at selection time, and accumulates newly discovered centres before deciding on continuation. For deferred Fourier rendering M7 must make the equivalent entry delta available by the handoff. |
| O29 | `decide(first) → Option<Pass>`. | M8 records finish if discovery no longer requests a major, then tests continuation eligibility in B88–B94. Construct stage 1 from the updated support and remaining budget. Reset the local peak reference and candidate set. Keep the same j, opening noise, measurement state and total budget. |
| O30 | `handoff(first) → Planes`. | M7 or the point engine provides current beam-corrected residuals for a second pass. For the comparison switch M8 substitutes B97. Subtract only the current pass delta from its own opening residual, never the cumulative model from an already updated residual. |
| O31 | `minor` then `accept` for stage 1 if requested. | M7 reuses immutable convolvers and scale metadata. Re-evaluate peaks against the new support and residuals. There is no second discovery decision, no second mask row and no third pass. |
| O32 | `close_major() → (Planes, Vec<f64>)`. | M8 commits both deltas to each cumulative incremental model, then calls residual(&model) once per participating measurement, obtains exact Q, computes integrated residual, staleness, change and progress, and emits a single cycle. Release parked plans after their last shared use including on errors. |
| O33 | `advance() → Open or Stop`. | M8 applies B99–B105. A first-pass request for another major survives a stage-1 threshold stop. After finish, request the next masked opening if allowed. A phase-two request stops at the earlier of K and finish+L. Compare j−finish with L after finish is set to avoid unsigned addition overflow. Preserve extra openings on continuation exhaustion. |
| O34 | `finish() → JoinedResult` with entry models and residuals, integrated Outcome and optional mask report/support. | M8 owns the common result and CLI handoff. Add fixed start models exactly once to returned models for output. M7 wraps it as field joined alongside O11. Finish outstanding trace writes and discard working buffers. |
| O35 | Store support and deltas independently from PSF/convolution caches. | M7 may evict computed spectra and reconstruct them. An eviction or stage change cannot reset accumulated centres, model, counts, remaining budget or the order of the entry sums. |
| O36 | For the point path keep a beam-corrected residual baseline plus cumulative increments since refresh. | **own** computational prescription for B44/B57/B58. Use shifted responses clipped at field boundaries. Maintain a patch-updated search map and correct the selected plane values by missing beam terms before taking flux. For a peak-rule pass the local cut is max(pass threshold, (1−effective m) × opening magnitude). Test threshold before fraction when both are crossed. On resync materialise baseline minus each full beam applied to its delta, rebuild J and masked maxima, and restart correction accounting. |
| O37 | Track objective change from all entries, including fitted updates. | **own** consistent with B60–61. For a half-squared visibility loss, accumulate b c[k] times (½ h δ²−δ R at the pick) per point entry. Use the measurement's own Q for exact differences. Keep absolute work as Σ b c[k] abs(δ), separately from J(model). |
| O38 | Do not convert a stalled or divergent MS pass into an ordinary successful mask transition. | **own** preserve end and available stop diagnostics through O10–11. Return an error for invalid input rather than leaving partial planes. Terminal precedence for forced divergence needs X04. |
| B132 | In MS trace numbering stage resets each major and loop numbers continue across passes. | `check ck20` → j1 unmasked stage 0 loops 1,2 (3+2 picks), masked stage 1 loop 3 (2), j2 masked stage 0 loops 4,5 (2+2), j3 masked stage 0 loops 6,7 (2+2). One run, 15 components. |
| B133 | The public image-only MS call must honour a nonzero byte mask including 255 and keep the ineligible residual unchanged for a delta beam. | `details binding 0` allowed B=−1, excluded C=2, g=0.5, N=1 → B model −0.5, residual −0.5, C model 0, residual 2, Q=−0.75, components stop. |
| B134 | On this image-only path an all-false mask with positive threshold exits cleanly without a cycle. | `details binding 1` → normal, threshold, zero picks and cycles. Distinguish the CLI point case B109. |
| B135 | Count MS subminor loops separately from majors and use the eligible initial peak for this binding. | `details binding 2` → 3 loops, cycles [(1.0,0.2,3)], residual at B −0.125, C unchanged at 2. |
| B136 | Reject zero outputs and more output channels than selected input channels. | `details dt0/dt1` → 9 exceeds 8, 0 below 1. |
| B137 | Fail a joined run with a wholly unweighted output instead of dropping the entry or interpolating it. | `details flag0–3` flag the last four inputs. Point, IQ, MS and fitted joins reject output 1. IQ identifies I. |
| O39 | For first-pass MS fraction decisions use the controlling target at entry as the ordinary-case discriminator. A fraction floor above D requests another major even if the batch overshoots D. Give an exhausted first-pass budget precedence. | **own**, operational interpretation of B83, B85, B86 and dt9–14. Leave the exact-boundary case to X04. |
| O40 | For the nonzero dual peak calculation use f32(1) minus f32(end)/f32(start), widened before the remaining-fraction comparison. If there is no meaningful nonzero opening peak use u=0 and the engine's stop decision. | **own**, precision choice constrained by B91, B94 and bz1/4. The black box does not expose every intermediate peak. |
| O41 | Derive ordinary joined per-entry shape and amplitude arrays in fixed channel-major order and keep the exact measurement and the minor convolution separate in storage. | **own**, avoid dependence on worker scheduling. The input or its owning object must outlive any borrowed plane. |

## Differences and items for a later fix

These observations explain the exceptions above. None is a proposed behaviour change in M8. Internal causes are unknown unless the public outputs distinguish them.

- MA's mask cubes, unit suffix example and separate per-scale bit selection are broader than the tested single-plane, numeric-Jy interface. The local shape-containment switch has different semantics from bit selection. PO's multiscale and static-mask combinations are also broader. WB's interpolation and log fitting are unsupported. B11–B14, B23 and B106 govern.
- BC describes returning to visibility data as optional when m is one or omitted. H instead advertises a measured default, and replay and the visibility runner are distinct. Never infer program or model-column defaults from BC. H says model update is normally on. All probes disabled it.
- **For a later fix**, B77 can stop a single-mode or skipped-continuation run at the discovery threshold despite an explicitly lower absolute target. The decisive observation is the difference between `singleF` and `ts13` with s absent vs present as zero. This departs from the two-depth description in MA and OS.
- **For a later fix**, B83 and B102–B105 make a finish index or Threshold label insufficient evidence of numerical convergence. Both the phase log and the residual are needed.
- **For a later fix**, B63 uses different weights for output and search in mixed-response runs. WB promises a weighted average but does not specify the multi-pol weight source. Review whether the last polarisation should govern all MFS files.
- **For a later fix**, B115 has no saved MS centre after a deferred-FITS-only constrained pick, unlike the point case. B124 also accepts some inconsistent seed WCS cards. Preserve these observations pending an owner decision.
- **For a later fix**, H's rounded noise factor alone cannot reproduce both B69 and B71. Document the estimator distinction. Preserve #36 as a comparison convention, not evidence of a scientific win.

## 0.8.0 boundary and gates

| ID | Rule | Evidence or status |
| --- | --- | --- |
| B138 | Do not infer a retry mechanism from the 0.7.0 CLI. | `stats statlost` → unknown option `-repeat-lost-cycles`. |
| O42 | **0.8.0-dependent.** Retain a rollback boundary outside the accepted major state. Coordinate rejected cycles, masks and counters with the post-release caller. | **own**, `tests/test_lost_cycles_joined_32.py` expects rejected major counts and compares accepted cycles and FITS across reorder modes. That option is absent in B138. No retry predicate inferred. |
| O43 | **0.8.0-dependent.** Allow narrow, wide and filed backing stores without changing the logical plane contract. Keep scratch lifetime private to each invocation. | **own**, exported `narrow.rs` exposes Image, values, band, dense, integrate and weighted_mean. `measure.rs` provides release and shares_parked. `scratch.rs` and `core/tests/gemclean_memory.rs` constrain spill ownership and cleanup. Reconcile concrete types after release. |
| O44 | Retain **g4-masks S**. | **own**, owner brief. Inspect the static selection, FITS pixel and outside-pick counts, accepted support and masked model/residual products as exposed in `masks`. Exact S case definition and numbers **pending from the reviewer**. |
| O45 | Retain **g4-masks M**. | **own**, owner brief. Inspect automatic thresholds, finish and masked counts, outside picks and final products as exposed by `phases`, `masks`, `warm` and `sky`. Exact M case definition and numbers **pending from the reviewer**. |
| O46 | Joined-channel runs must remain within **g3** tolerances. | **own**, owner brief. Observable comparison surfaces are channel groupings, fitted component spectra, channel and MFS model/residual images. Exact metrics and numbers **pending from the reviewer**. |
| O47 | Joined-channel runs must remain within **g6** tolerances. | **own**, owner brief. Check channel model → predicted visibility/model-column behaviour, including the summed start model. This run measured only model images. Exact metrics and numbers **pending from the reviewer**. |
| O48 | Retain **#36** using O01 and B65–68. | **own**, check the deliberately raised second peak as well as the three-source no-fast fixture. Historical case and any numbers **pending from the reviewer**. |

The S and M surfaces above are a working mapping, not recovered definitions of the letters. No gate was run or passed by this exercise.

## Pending probes for glacier

These need a reference build with diagnostics or a post-release caller unavailable in this export. They do not override observable 0.7.0 outputs. Request numeric or typed interface receipts only.

| ID | Pending probe | Required observation |
| --- | --- | --- |
| X01 | **Pending probe** for the exact point refresh and stopping order. | On `sky0/3/4/5` and `replay patch`, supply pick index, corrected peak, error bound, tau, effective stale/misfit limit and trigger per step, especially coincident triggers. Totals are observable here. Per-step bound updates, exact tie precedence across tiles and reduction order are not. |
| X02 | **Pending probe** for dual residual precision. | On `sky5/6/7`, report the first-pass end peak, eligible set, stage-1 starting planes at selected coordinates and circular padding dimensions. This distinguishes peak rounding, fast empty-set handling, default resync precision and the optional 1.1× rounding/crop convention. |
| X03 | **Pending probe** for degenerate spectra and cancellation. | With a diagnostic reference, return fitted vectors for nearly coincident centres at several ranks and support after exactly cancelling repeated point picks in one plane vs all planes. Equal frequencies and ordinary nonzero union are measured in B49 and B113. No numerical rank cutoff inferred. |
| X04 | **Pending probe** for M7 terminal edge precedence. | On a fixture with equal biased scale peak, fraction floor and D, and with deliberate MS stall or divergence at a stage boundary, supply wants-major, pass exit, end, stop, accepted counts and saved planes. Include one zero-peak masked pass and a dropped-scale seed. |
| X05 | **Pending probe, 0.8.0-dependent.** Confirm integration on the release caller. | Have the reviewer supply the callable type surface for removed callers, then exercise lost-cycle retry, state restoration and filed/narrow paths on the release fixture. Report the accepted and rejected cycle arrays, mask counts and FITS byte comparisons. Do not substitute their results for the 0.7.0 rows. |

## Coordinator handoff

Observations were collected on the supplied Windows black box on 2026-12-28. The combined run of `phases limits edges polar replay masks stats warm precision spectra contract transitions boundary sky check` completed in 171.55 s. The added `details` and `factors` groups completed separately in 10.22 s and 27.02 s including setup. These are script wall times, not performance measurements. The two direct file comparisons are B64 and B65. No raw outputs retained. Earlier exploratory attempts exposed the replay-specific report name and save refusal, an open FITS memory map during temporary cleanup and a console encoding error on help text. The final reader disables memory mapping and escapes unencodable output. All affected groups were rerun and scratch removed.

This export has no git metadata. No commit, build, pytest, CI, external oracle, model-column update, release gate, independent review or implementation was performed. The coordinator adds the index entry and obtains gate definitions and X01–X05 receipts. Keep this author out of the later M8 roles.

## Amendments from review 5 (2026-12-29), binding

Copied from the fifth clean-room review as written. Where it says "paste", the text below is the rule; it wins over the rows above.

What I ran:

- `probe.py` on Linux: all byte comparisons are True (12 of 12 and 39 of 39). Of the 114 long numbers quoted in the B rules, 111 appear in my output. The other 3 are rejected alternatives or a constant.
- A throwaway model of the mask state machine, written only from B74 to B105. In 73 of 77 single-point runs it gives the same picks, stop reasons, thresholds, finish and number of mask rows. The other 4 (`step9`, `bd8`, `bd9`, `bd18`) sit exactly on a threshold, where my model rounds differently. It did not try multiscale or local-noise runs.

Add before code:

1. **State the order of stop reasons once.** "When several stop conditions hold at the same point, report Threshold before the pick budget, and the pick budget before the peak rule. A constrained pass with an empty support makes no picks and ends as Threshold." Now it must be collected from B55, B80 and B102.
2. **Say how to treat runs that end exactly on a threshold.** "Compare in the precision stated for that rule. The four cases `step9`, `bd8`, `bd9` and `bd18` must be in the gate."
3. **O44 to O48 ask me for gate numbers. I can't supply them.** They are in notes that I and the writers may not open. The coordinator or glacier must paste only the case definitions and numbers of g4-masks S and M, g3, g6 and #36, without the text around them. Code can start without them, acceptance can't.
4. **Do not make diagnostic builds of the old code for X01 to X04.** They ask for internal steps, and a build that prints those is a reading of the GPL file by another route. Use instead: "X01 to X04 are not part of the contract. The new unit follows O36 to O41, and its final images, components and stop reasons must pass the gate."
5. **X05, O42 and O43 wait for the 0.8.0 release**, because the lost-cycle retry changes there. Mark them "after 0.8.0", not "before code".
6. **Add the missing gate line:** "No slower than the released version on nash, for one auto-masked single image and one joined-channel image."
7. Keep B63, B77 and B83 as they are. The spec lists them as oddities for later, and that is right.
