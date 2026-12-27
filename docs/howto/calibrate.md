# Calibrate: CARACal's terms as a snelkat configuration

`snel calibrate` solves the terms of `calibrate.primary`,
`calibrate.secondary` and `calibrate.polcal` in order and writes one CASA
calibration table per term into `<run>/calibrate/<name>/`; `snel apply`
writes CORRECTED_DATA from them. The ports follow CASA's `gaincal`,
`bandpass`, `fluxscale`, `polcal` and `applycal` and are gated on CASA's
tables ({gh}`research/c2e-calibrate.md`, {gh}`research/c6w-polwire.md`).

## From a CARACal configuration

```sh
snel config from-caracal caracal.yml -o config.yaml --ms my.ms
snel config check config.yaml my.ms
```

writes a configuration from a CARACal one: `obsconf` into `fields` (CARACal's
`all`, `longest` and `nearest` are read from the MS's scan intents, so pass
`--ms` when the roles are not named), `prep.specweights` into `data.weights`,
Tricolour's strategy into `flag`, `crosscal` and `polcal` into the terms
below and `apply.targets`, and `selfcal` into `image` and `selfcal`. The file
starts with comments naming the choices it made and every CARACal key it did
not map, with the reason (the same list goes to stderr). CARACal's three
polarisation strategies that use a polarised calibrator (`pol_calib: xcal`) are
translated; without one the file is refused. On the three gates'
paired configurations it gives the hand-written calibration apart from listed
keys ({gh}`tests/test_caracal_config_353.py`).

## Terms

| Type | Solves | Where | Notes |
| --- | --- | --- | --- |
| `K` | antenna delay | primary | K offsets are not written to the table; G absorbs them ({doc}`../limits`). `estimator: casa` writes CASA's K table instead (FFT peak on the refant's baselines; issue #100, {gh}`research/k-casa-fft-100.md`) |
| `G` | complex gain (`calmode: ap` or `p`) | primary, secondary | |
| `B` | bandpass | primary | `fillgaps` (CARACal: 70), `combine: scan` |
| `A` | flags the corrected calibrator with a Tricolour `strategy` | secondary | CARACal's autoflag step |
| `F` | flux scale: the gain calibrator's G rescaled to the flux calibrator's scale, as `fluxscale` | secondary | `smodel: [1, 0, 0, 0]` |
| `Gpol` | gain on the polarised calibrator | polcal, `xcal` | |
| `KCROSS` | X–Y delay | polcal, `xcal` | `estimator: casa` (default) or `refined`; per scan unless `combine` is given |
| `Xf` | X–Y phase per channel | polcal, `xcal` | at `solint: inf` `combine: scan` unless given |
| `Df` | leakage per channel | polcal, `field: [fcal]` | `clip` (default CARACal's [−0.6, 0.6]) |
| `complex` | QuartiCal's full-Jones term into a QuartiCal store | primary | not mixed with the CASA terms; never transferred to a target |
| `Sp`, `Sa`, `Sd` | phase, amplitude, delay | `selfcal.terms` | one per round, the last repeating |

Every term takes `solint` (`inf`, `int`, N integrations or `Ns`), `combine`,
`preapply` (earlier terms by name) with one `interp` (`linear`, `nearest`) and
optionally one `gainfield` (a field, `nearest` or empty) per pre-applied term.
`refant`, `uvrange`, `minsnr` and `minblperant` override the section's.
Xf at `solint: inf` combines scans when `combine` is not given: one X–Y phase
spectrum over all the polarisation calibrator's scans, as CASA's polcal and
CARACal; `combine: ''` solves it per scan, as snelkat did before. KCROSS stays
per scan by default, as CASA's gaincal and CARACal. When the polarisation
calibrator's scans are hours apart, `combine: scan` is recommended for KCROSS
too: the X–Y delay is instrumental and constant over a track, and solved per
scan on one UHF block it came out 0.11 ns and 1.37 ns (issue #75;
{gh}`research/cal-select.md`).

B and K at `solint: inf` without `combine` are solved per scan: a bandpass
calibrator observed in two scans gives two bandpass tables, and the target
takes them interpolated in time. CASA's bandpass oracle combines the scans
(`combine='scan'`), and on UHF block D the bandpass moved between the two
1934-638 scans, so the two choices differ ({gh}`research/uhf-3b-diag.md`).
`snel config check CONFIG MS` names each such term and its field's scans
(issue #109); give `combine: scan` for one solution, or keep per-scan tables
when the bandpass is meant to follow time.

## Solving a term on some scans or times

A K, G, B, F, Gpol, KCROSS, Xf or Df term takes `scan` and `timerange`, CASA
`gaincal`'s selection: the term solves on those rows only, within
`data.scans`; the table is applied as any other. For example, Xf on the first
of two 3C 286 scans while Gpol and KCROSS keep both:

```yaml
      - {type: Xf, name: Xf, solint: inf, scan: "21", parang: true,
         preapply: [K, G, B, Gpol, Kcross], interp: [linear, linear, linear, linear, nearest]}
```

`scan`: `21`, `17,21~23` (ranges include both ends), `<N`, `<=N`, `>N`, `>=N`,
joined by commas, or a list of numbers. `timerange`: times
`YYYY/MM/DD/hh:mm:ss[.f]` or `hh:mm:ss[.f]` (the date of the first row; hours
of 24 or more run into the next day), as `T0~T1` (both ends included),
`T0+hh:mm:ss`, `>T`, `<T` (both exclude the bound) or a single `T` (within one
integration, the first row's EXPOSURE), joined by commas. These follow the
MeasurementSet selection syntax as casacore note 263 and casadocs document it
(`research/cal-select.md` section 7); `hh:mm` (which that syntax would read as
minutes and seconds), `&` between scan clauses, wildcards and other forms are
configuration errors.
Quote both in YAML: unquoted, `17,21~23` splits in a flow mapping, `>` and
`<` start a block scalar, `20:10:00` is read as the number 72600 (refused)
and `021` as octal 17 (accepted, scan 17). A selection that leaves no row of
a field the term solves on stops the stage, also when the term has other
fields with rows (CASA would solve those).

## The 1GC chain in Stokes I

The quickstart's configuration ({gh}`examples/ms-to-image/config.yaml`):

```yaml
calibrate:
  model: {source: setjy, standard: Stevens-Reynolds 2016}   # MODEL_DATA on fcal
  refant: m000            # null or auto: CARACal's choice; auto-quality: by the data
  uvrange: ">150"
  primary:
    field: [fcal]
    terms:
      - {type: K, name: K, solint: inf}
      - {type: G, name: G, solint: inf, calmode: ap, preapply: [K], interp: [linear]}
      - {type: B, name: B, solint: inf, combine: scan, fillgaps: 70,
         preapply: [K, G], interp: [linear, linear]}
  secondary:
    field: [gcal]
    terms:
      - {type: G, name: Gsec, solint: inf, calmode: ap, preapply: [K, B],
         interp: [linear, linear]}
      - {type: F, name: F, solint: inf, calmode: ap, smodel: [1, 0, 0, 0],
         preapply: [K, B], interp: [linear, linear]}
apply:
  calwt: false
  targets:
    - field: [fcal]
      tables: [K, G, B]
      interp: [linear, linear, linear]
    - field: [gcal, target]
      tables: [K, F, B]
      gainfield: [J1939-6342, nearest, J1939-6342]
      interp: [linear, linear, linear]
```

`refant: auto-quality` (issue #96, opt-in) chooses the reference antennas from
the calibrators' data before anything is written: per antenna, the share of
(scan, other antenna) baselines with unflagged data, the unflagged fraction
of its calibrator cells, and how steady its amplitudes are within a scan
(the robust scatter of each row's amplitude about its baseline's median);
ordered by the first two in bands of 5 % below the best antenna, then by the
scatter, with CARACal's choice breaking ties. The first three become the
refant list, and the calibrate summary records the whole ranking under
`refant_auto`. Its effect on the X-Y phase drift is not measured
({doc}`../limits`).

`interp` is CASA's time interpolation per table: `linear` (the default) or
`nearest`, optionally `<time>,<freq>`. As in CASA's `applycal`, `linear` flags
a sample when either solution around it in time is flagged, so a flagged
solution at the edge of a calibrator scan flags the target scan next to it
for that antenna. snelkat also has two modes that skip flagged solutions (not
CASA modes; neither is a default):

- `linearvalid`: linear between the nearest unflagged solutions in time, per
  antenna, solution channel and correlation; beyond the first or last unflagged
  solution it holds that solution. It equals CASA's `linear` on the table with
  the flagged rows deleted ({gh}`research/calinterp-edge.md`).
- `nearestvalid`: the nearest unflagged solution in time, per antenna, solution
  channel and correlation (the earlier one when two are equally near, as CASA's
  `nearest`). It equals snelkat's `nearest` on the table with the flagged rows
  deleted (issue #446; kernel tests, not a CASA comparison).

With either, a cell is flagged only where its antenna (and channel and
correlation) has no unflagged solution at all. Both are time modes and take a
frequency part as the others (`linearvalid,nearest`). Use them, or `solint:
inf` on the gain-calibrator terms, when short solution intervals leave flagged
solutions at scan edges. They are taken by `apply.targets[].interp`, by a
term's `interp` for its pre-applied tables, and by a `type: A` term, which
takes one entry for every table it applies:

```yaml
      - {type: A, name: A, interp: [linearvalid]}
```

An A term without `interp` takes the section's mode: when every table the
terms before it in the section pre-apply has the same `interp` (an empty
`interp` counts as `linear`), A applies with that one; otherwise, and in a
section that leaves `interp` at `linear`, with `linear`. A writes its flags
into the MS, so with `linear` it would flag, next to a flagged K, B or Gsec
solution, the rows that the later terms (F after Gsec) solve on, even though
those terms pre-apply with `linearvalid` (issue #493).

`calibrate.model.source` also takes `manual` (Stokes I, Q, U, V, spectral
index, polarisation fraction, angle and rotation measure at a reference
frequency), `lsm` (a Tigger sky model) or `column` (an existing model column).
Each source reads only its own keys: `standard` and `extrapolate` for `setjy`,
`flux_jy`, `reffreq_hz`, `spix`, `polindex`, `polangle` and `rotmeas` for
`manual`, `lsm` for `lsm` and `column` for `column`. `snel config check`
refuses a key the chosen source would ignore (such as `standard` with
`source: manual`), and an `lsm` file that does not exist; relative paths are
relative to the configuration file.

### setjy standards and their frequency range

`standard` (with `source: setjy`) is one of `Stevens-Reynolds 2016` (`SR2016`,
the default), `Perley-Butler 2010` (`PB2010`), `Perley-Butler 2017`
(`PB2017`), `Baars` or `CARACal 2016` (`caracal`, PKS 0408-65 only).
`snel config check` refuses any other name; CASA's
`setjy(standard='manual')` is `source: manual` with `flux_jy`, `reffreq_hz`
and `spix`, not a setjy standard (issue #76). Given the MS,
`snel config check config.yaml my.ms` also refuses a primary field that
the standard does not hold, a model not verified against CASA, and channels
of the MS's first spectral window outside the model's valid range: the run
would refuse each of these.

Each model has a valid frequency range: the CARACal 2016 cubic for PKS
0408-65 is valid from 843 MHz to 20 GHz (its catalogue's header), so it does
not cover MeerKAT UHF (544–1088 MHz). `extrapolate: true` evaluates the
polynomial outside the range anyway, as CASA does silently (issue #77):

```yaml
calibrate:
  model: {source: setjy, standard: caracal, extrapolate: true}
```

The run then logs a warning naming the field, the window and the
frequencies outside the range, and records them under `extrapolated` in the
model receipt (`models_written` in the calibrate receipt). The default,
`false`, refuses the out-of-range channels as before; a configuration
without the key has the same stage hash as before the key existed.
Extrapolating a polynomial is not validated: check the model against a
measured spectrum of the calibrator in that band.

### Check the transferred flux scale

An error in the flux scale cannot be seen in the corrected data of the flux
calibrator itself. When `apply.targets` also corrects 3C 286 or 3C 138 with
tables that carry another field's flux scale, `snel apply` compares their
corrected Stokes I with Perley and Butler (2017) in eight parts of the band. It
writes the ratios to `flux_scale` in the apply summary and warns when one is off
by more than 10 %: look at the flux calibrator's scans for RFI and saturated
gains, and at its model.

- The source is recognised by its phase centre, within 1 arcmin. The visibilities
  are phased to the catalogue position and their amplitudes are used, so a phase
  centre that is a little off, or phases left by the transfer, do not count as
  a flux error.
- `not_compared` in the summary gives the reason when there is no comparison: the
  tables do not carry the scale (for example only K), a table has no solution for
  the window, the band is outside the model, the field has no phase centre, or the
  chain of solves is too complex to judge whether its tables carry the scale.
- A part of the band has a ratio only when at least a tenth of the rows have half
  of its channels unflagged, and a signal-to-noise ratio of 10 or more per row.
  Noise makes amplitudes too high, so a noisier part says so in `not_compared`.
- An F term takes its scale from the primary's last G, whatever F's own `calmode`.
  With `calmode: p` on that G, the scale is in B. A phase-only F also leaves the
  antennas' own amplitudes in the data, so the ratio is then less exact.
- 3C 138 varies, so a warning on it can come from the source. 3C 286 is stable.
- Without 3C 286 or 3C 138 among the corrected fields there is no check.

At the bottom of UHF a scale from PKS 1934-638 was found about 9 % above Perley
and Butler on 3C 286, for a cause not yet known (issue #615). With a little
scatter that alone can cross the limit, and a ratio a little below the limit is
not proof of a good scale.

## Full polarisation

CARACal's polarisation strategy 1 (`xcal_model_fcal_leak`): Gpol, KCROSS and
Xf on the polarisation-angle calibrator against CARACal's NRAO model, Df on
the flux calibrator, P applied with `apply.parang: true`. The configuration
frozen for E2-B on LUNO, scans 17–20, is a complete example
({gh}`research/results/e2-acceptance-scripts/e2b.yaml`); its polcal section
follows. Its `feed_angle_rotation: -90` is CARACal's and suits stores whose
FEED holds −90 (ESO137); on LUNO's calibrator product the fitted angle is +8.2°,
which excludes −90, so leave the key unset there (FEED holds 0) ({gh}`research/chi-offset.md` section 11). E2-B keeps −90 as frozen.

```yaml
  polcal:
    field: [xcal]
    model: {source: nrao, name: 3C286}
    feed_angle_rotation: -90
    extendflags: true
    terms:
      - {type: Gpol, name: Gpol, solint: 60s, calmode: p, parang: true,
         preapply: [K, G, B], interp: [linear, linear, linear]}
      - {type: KCROSS, name: Kcross, solint: inf, parang: true,
         preapply: [K, G, B, Gpol], interp: [linear, linear, linear, linear]}
      - {type: Xf, name: Xf, solint: inf, combine: scan, parang: true,
         preapply: [K, G, B, Gpol, Kcross], interp: [linear, linear, linear, linear, nearest]}
      - {type: Df, name: Df, field: [fcal], solint: inf, combine: scan, parang: true,
         clip: [-0.6, 0.6], preapply: [K, G, B, Kcross, Xf],
         interp: [linear, linear, linear, nearest, nearest]}
```

```{warning}
- **Reference antenna.** Strategy 1 is kept with its limit: on A1's truth every
  reference antenna but m000 makes the X–Y phase drift 13–22° rms
  ({gh}`research/e2-acceptance.md`).
- **Parallactic angle in memory only.** `feed_angle_rotation` sets the
  receptor angle used for P in memory; FEED is not rewritten, so CASA applying
  `parang=True` to a snel-calibrated MS whose FEED holds 0 applies a different P
  ({gh}`research/c6w-polwire.md`, section 7).
- **Absolute polarisation angle** is under investigation. Do not take χ from
  snelkat as settled.
```

Joined IQUV images: `image.pol: IQUV`, `image.join_polarizations: true`;
model writing, multiscale and self-calibration are refused for polarisations
other than I ({gh}`research/g9-stokes.md`).

## Memory and pre-averaging

Each solve reads its field in chunks of whole solution intervals within
`data.memory_limit_gb` (8 GiB by default); a term is refused only when one
solution interval, or one channel of one, does not fit
({gh}`research/w3b-chainchunks.md`). Without pre-averaging, CARACal's solution
intervals need 145–333 GiB at 4096 channels ({gh}`research/finish-plan.md`,
item 33): `calibrate.average_time: true` (CASA's time
pre-averaging, off by default) brings them within it (the bandpass then divides
the data by the model before it averages, as CASA does, unless
`calibrate.bandpass_model_divided: false`), and
`calibrate.average_freq: true` adds CASA's frequency pre-averaging for G, F
and Gpol. With it, `calibrate.casa_phase_weights: true` makes the
phase-only solves (Gpol) weight as CASA does: data divided by the model per
channel, averaged, then normalised to unit amplitude with the weight times
the amplitude squared ({gh}`research/e2b-misses.md` 9.26). All three differ from CubiCal's estimator
({gh}`research/e2-acceptance.md`, {gh}`research/e2-average-freq.md`). The
polarisation solves average within one scan and 5° of parallactic angle, so
an Xf with `combine: scan` over several 3C 286 scans keeps its signal
({gh}`research/xf-avg-fix.md`).

## A delay near half a channel period

A K solution with |delay| of a quarter period or more from zero, that is
within 1/(4Δν) of ±1/(2Δν) (±2,392.5 ns at 4,096 channels over 856 MHz), is
the delay of data that alternate in sign channel to channel. snelkat warns
(`snel.cal_delay.HalfPeriodDelay`, naming the antenna, interval, scan and
value) and lists it under `half_period_delays` in that K solution's record in
the calibrate summary; the K table is unchanged. Such a K is right for its
own scan, but interpolating it to other scans is not: check the antenna with
`research/results/k-ambiguity/ka_scan.py` on the per-scan MSs, and solve K
per scan (`interp: nearest`) or flag the antenna where the step starts. One
case is on record, in one of eleven MeerKAT observations
({gh}`research/k-ambiguity.md`).

## An Xf that jumps by 180°

Xf's closed form (CASA's) picks the 180° branch of each channel separately.
Where the calibrator's polarised flux is weak, or its angle departs from the
model (3C 286 in UHF below about 750 MHz), a stretch of channels can land on
the other branch. Applied to a target, that stretch flips the sign of U and
V. snelkat warns (`snel.cal_pol.XfBranchJump`, naming the interval and the
frequency range) and lists the stretch under `branch_jumps` in that Xf
solution's record in the calibrate summary; the table is unchanged. Channels
with an Xf SNR below 3 are not warned, since their branch is noise.
Each `branch_jumps` entry is a run of channels: `interval`, `channels`
(`[first, last]`), `from_mhz` and `to_mhz`.

```yaml
calibrate:
  polcal:
    terms:
      - {type: Xf, name: Xf, solint: inf, combine: scan, branch: continuous}
```

`branch: continuous` (default `casa`) moves each channel to the branch that
continues its neighbours. The walk starts at the highest-SNR channel and
goes out both ways over the channels with SNR of 3 or more; the others
follow their nearest such channels. It assumes the instrument's X–Y phase is
smooth, so a jump is put down to the calibrator and not to the instrument.
Off by default and not yet read on real data (issue #527). With it,
`branch_jumps` lists every channel moved, low-SNR ones included, and each
run also has `low_snr` (how many of its channels are below SNR 3) and
`low_snr_channels` (their `[first, last]` runs); `branch_moved` is the
total. The warning gives each interval's whole moved span and the low-SNR
count (issue #598).

### The `nrao` model at UHF (3C 286, 3C 138)

The `nrao` polarisation model (`model: {source: nrao}`: CARACal's
`nrao_xcal.yml`, with Stokes I corrected, below) fixes the calibrator's polarisation angle at its L-band
value, with no Faraday rotation. At UHF that angle does not hold for 3C 286
or 3C 138: in five MeerKAT UHF blocks the measured angle departs from the
model's in the lower part of the band, and Xf lands half a turn off there
(below 680-850 MHz, depending on the block). CASA
6.7.6.14 polcal, solving against the same model and pre-applied tables,
gives the same half turn (median difference 0.007-0.022°), so it is a
limit of the model, not of snelkat's solver. Whether the cause is the
angle itself or a rotation measure that changes between scans is not yet
known; a straight angle-plus-λ² fit to the upper band does not predict the
lower band.

What to do:

- On a UHF Xf solve against `nrao`, look for `XfBranchJump` and do not
  trust Stokes U and V of the target below the reported frequency. The
  warning fired in three of the four blocks with visibilities; where the
  half turn is spread over a wide transition it stays silent, so plot the
  Xf phase against frequency as well.
- Try `branch: continuous` (above). On the four blocks it moved the lower
  band back on-branch in two and left it off-branch in two, so read the
  `branch_jumps` record and the target's V after applying it.

Measurements: {gh}`research/xf-527b.md` (issue #527).

Stokes I of the `nrao` and `pb2013` models is Perley and Butler (2017)'s.
Up to 0.7.0 it was CARACal's, which puts their coefficients, defined about
1 GHz, about 1.47 GHz: right only near 1.47 GHz, 6.2 % (3C 286) and 4.7 % (3C 138)
too faint at 578 MHz and about 4 % too bright at 3.4 GHz (issue #615). CARACal's
file as shipped stays available from Python as `snel.calmodels.caracal_xcal`.
The models give the polarised fraction, so Q and U in Jy scale with Stokes I.

3C 138 varies: CASA's epochs of it differ by up to 33 %. snelkat has one
epoch (2017.0) and does not follow the date of the data, so do not take an
absolute flux scale from it. 3C 286 is stable.

## A calibrator whose U changes sign in the band

The cross-hand solves assume that the calibrator's polarisation angle is the
model's. At UHF, and at the bottom of L band, it is not: the angle turns with
frequency and the ionosphere adds Faraday rotation. Where the calibrator's U in
the feed frame then has the opposite sign from the model's, two things go wrong
without any jump that has to look odd. snelkat reports both and changes no
solution (issue #608).

- **The KCROSS delay sits on a side peak** (`snel.cal_polcheck.KcrossDelayDoubt`).
  Parts of the band with opposite signs cancel at the true delay. snelkat also
  finds the delay of the squared spectrum, which has no sign, and warns when the
  two differ by 0.5 ns or more. Both are under `delay_check` in the KCROSS
  record. If no delay stands out of the noise the warning can appear too.
- **Xf is on the wrong half turn** (`snel.cal_polcheck.XfBranchDoubt`). For
  3C 286 and 3C 138, found by position and solved with a point model, snelkat
  compares each scan with the published polarisation angle turned by one fitted
  rotation measure. The record's `branch_check` holds a verdict per scan:
  `passed`, `mixed` (with the channels, `wrong_mhz`), `wrong_branch`,
  `undecided` or `model_failure`. Where it says wrong, the solution flips the
  sign of U and V on a target.

`undecided` is common: a scan with the calibrator near the feed axis, or one
that both signs fit, can't be judged. The delay check can't see a band that is
reversed as a whole. Neither check has been tested against a known answer on
real data; they are tested on simulations. The fitted rotation measure is what
makes the scan fit, not a measurement of the ionosphere.

## A polarisation calibrator with an unknown model

CASA's polcal strategies 2 and 3, as CARACal runs them, solve the leakages on the polarised calibrator itself
(issue #97). This is strategy 3, for a calibrator whose polarisation is not known:

```yaml
calibrate:
  polcal:
    model: {source: column}   # nothing is written for the calibrator; the terms bring their own models
    terms:
      - {type: Gpol, name: G1, calmode: ap, solint: inf, parang: false, refantmode: strict,
         smodel: [1, 0, 0, 0], preapply: [K, B]}
      - {type: KCROSS, name: Kc, scan_from: G1, parang: false, refantmode: strict,
         smodel: [1, 0, 1, 0], preapply: [K, B, G1]}
      - {type: Xf, name: Xfp, poltype: Xfparang+QU, combine: scan, smodel: [1, 0, 0, 0],
         preapply: [K, B, G1, Kc]}
      - {type: Gpol, name: G2, calmode: ap, solint: inf, refantmode: strict, qu_from: Xfp,
         preapply: [K, B]}
      - {type: Df, name: Dl, poltype: Dflls, reference: none, qu_from: Xfp, combine: scan,
         clip: [-0.9, 0.9], preapply: [K, B, G2, Kc, Xfp]}
      # for the other fields:
      - {type: Gpol, name: Gxyphase, calmode: p, solint: inf, refantmode: strict, qu_from: Xfp,
         preapply: [K, B]}
      - {type: Gpol, name: Gxyamp, calmode: a, solnorm: true, solint: inf, combine: scan,
         refantmode: strict, qu_from: Xfp, preapply: [K, B, Kc, Xfp, Dl, Gxyphase]}
```

Apply `G2` to the polarised calibrator only, and `Gxyamp` to the other fields only, next to K, B, `Kc`, `Xfp` and `Dl`.
`Gxyphase` is applied to nothing. `snel config from-caracal` writes such a configuration, with its `apply.targets`,
from a CARACal file.

The recipe on this page for 0.7.0 stopped at the last term with `tuple.index(x): x not in tuple`. 0.7.0 cannot run
this strategy.

- **`calmode: ap` (Gpol)** solves amplitude and phase. The default is phase only. Here the amplitudes are needed:
  they bring the calibrator's data to the flux of the model, 1 Jy in this recipe. The calibrator's corrected data
  are then in units of its own flux.
- **`smodel`** solves against a point model `[I, Q, U, V]` instead of the model column. `Gpol`, `KCROSS`, `F` and
  `Xf` with `poltype: Xfparang+QU` take it.
- **`scan_from: G1` (KCROSS)** solves on one scan of the calibrator: the one where the gain amplitudes of X and Y in the
  table `G1` are most alike, as CARACal does. The polarisation is not known yet at this point, and in that scan the signal
  in XY and YX is strongest. The summary records the `scan`. To choose one yourself, give `scan: 8` instead.
- **The flux check.** `Dflls`, `Xfparang+QU` and any `Df` with `qu_from` stop when the corrected data of a solution
  interval are more than 5 % off the model's flux (median over the channels), because the solutions would be wrong by
  that factor. They also stop when most channels have no usable XX or YY to check it with, and give the
  few channels without any no solution (`flux_unchecked_channels` in the summary). A plain `Df`, without
  `poltype: Dflls` or `qu_from`, is solved against the model column and is **not** checked. The calibrate summary keeps
  `flux_ratio`, of the interval furthest from 1, and its range over the channels. With a flat model the ratio follows the calibrator's spectrum, so
  the leakages at the band edges are off by that ratio, in CASA as well.
- **`calmode: a` with `solnorm: true` (Gpol)** gives the amplitudes for the other fields, CARACal's `Gxyamp`. The data are
  averaged over the whole solution interval, scans included, before the amplitude is taken. Every amplitude is divided by
  one number, their rms, so the table keeps the differences between X and Y and between antennas.
- **`Gxyphase` is not in CARACal's recipe.** Where the gain phases differ between the scans, that average loses amplitude,
  by another amount for each antenna and hand, and the table hands the loss to the target as false polarisation. A
  phase-only term first takes the phases out. On a simulation with phases that scatter by 31 degrees between scans, the
  largest error of X over Y was 5.3 % without it. Leave `Gxyphase` out of `Gxyamp`'s `preapply` for CARACal's own table
  (and its entry out of `interp` and `gainfield`, when they are there).
  snelkat then measures the loss, records it as `scan_phase_loss` in the calibrate summary, and warns above 0.1 % of
  Stokes I turned into Q, or 1 % of Stokes I. How large it is on real observations is not measured.
- **`gainfield`** is needed when a pre-applied gain table holds several fields and none of them is the calibrator being
  solved, such as an F table with the primary's and the secondary's gains. Give one entry per `preapply` entry: a field,
  `nearest`, or empty. Without it snelkat stops (issue #714). Up to 0.7.0 it interpolated in time between the
  fields without a word, which gives wrong phases where theirs differ. `all` asks for that, for instance when a drift
  common to the fields is what matters.

- **`poltype: Xfparang+QU` (Xf)** fits the X–Y phase per channel and the calibrator's fractional Q and U. It uses
  the way the parallactic angle turns the calibrator's polarisation through the cross hands, so the calibrator
  needs coverage in parallactic angle. The calibrate summary records `q`, `u`, `p` and `chi_deg`, and the table
  keeps Q and U in its `QU` keyword, as CASA's does.
- **`poltype: Dflls` (Df)** writes CASA's `DfLLS Jones`, which is applied by its full inverse.
- **`reference: none`** solves the absolute leakages, with no reference antenna. This only works on a polarised
  calibrator with parallactic coverage. An unpolarised one is refused.
- **`qu_from`** makes a Gpol or Df term solve against the point model `[1, Q, U, 0]`, using the Q and U fitted by
  the named Xfparang+QU term.
- **Strategy 2**, for a calibrator with a known model: one `Gpol` with `calmode: ap`, then `KCROSS`, `Xf` and
  `Dflls` without `smodel`, `scan` and `qu_from`. They solve against `calibrate.polcal.model`.
- **`exact: true`** (Df with `poltype: Dflls`, experimental) solves against the full Jones product instead of CASA's
  linear model. This only matters on a polarised calibrator with large leakages (|d| of several per cent). On an
  unpolarised calibrator, the linear solve is already exact (`research/df-exact-418.md`).

- **`snel polfromgain MS TABLE [--caltable OUT]`** is CASA's `polfromgain`, the first step of CARACal's
  strategy 3. It fits the X/Y amplitude ratio of a G table, solved against an unpolarised model, as it changes
  with parallactic angle, and prints the calibrator's fractional Q and U per field and window as JSON. With
  `--caltable`, it also writes a copy of the table with the polarisation divided out of the gains. `--minpacov`
  (default 30 degrees) sets the coverage each antenna needs. snelkat's Xfparang+QU needs no starting model, so the
  calibrate chain does not call it.

The solvers were measured against CASA 6.7.6 one at a time (`research/polcal-strategies-97.md`), and strategies 2 and 3
as whole chains (`research/polcal-chain-97.md`), on simulations only.

## Starting from SARAO's SDP solutions

SARAO's science data processor solves K, B and G while it observes and archives them with the MVF data (the
`sdp.cal` stream). katdal applies them on the fly. `snel sdp-cal` writes them as CASA tables for an MS
made from the same archive:

```console
$ snel ingest 1752418159_sdp_l0.rdb obs.ms
$ snel sdp-cal 1752418159_sdp_l0.rdb obs.ms sdp
wrote sdp.KB
wrote sdp.G
```

- `sdp.KB` is a `B Jones` table on the MS's channels: SDP's delay times its bandpass. A CASA `K Jones` turns its
  phase about a reference frequency and cannot hold katdal's absolute-frequency delay, so the delays sit in the
  bandpass table. `sdp.json` lists them in ns for comparison with snelkat's own K.
- `sdp.G` holds SDP's gains, scaled by the pipeline's measured flux as katdal scales them.
- Apply both with `interp: linear`. On a synthetic archive the result equals katdal's `applycal` to 5e-6
  relative (`tests/test_sdp_cal_395.py`). Two differences remain. katdal flags channels where SDP's bandpass is
  invalid, while a `linear` table bridges them; `sdp.json` lists those channels (`KB_flagged_channels`). And
  snelkat does not scale weights unless `calwt` is on.
- The MS must keep the archive's channels: a channel range (`--channels`) is fine, `--chanbin` is refused.

## Self-calibration

`snel selfcal` runs CARACal's rounds: image, predict the model, solve one
term, apply; a final image follows. The model is predicted in memory inside the
solve, so MODEL_DATA keeps calibrate's model unless `selfcal.write_model: true`. Defaults: two rounds, `Sp` then `Sa`,
solving `CORRECTED_1GC` (a copy of apply's output) into CORRECTED_DATA, gains
clipped to [0.5, 2.0]. Per-image `clean_cutoff`, `cleanmask_method` and
`cleanmask_thr` follow CARACal ({gh}`research/c5b-selfcal-masks.md`).

```{note}
On simulated truth the loop does not meet its limits: the CLEAN model absorbs
part of the gain error, and CARACal's masks do not lift it
({gh}`research/c5-selfcal.md`, {gh}`research/c5b-selfcal-masks.md`). Each
round's solve itself equals QuartiCal's on the same MODEL_DATA.
```

### Flags after each Sd solve

CARACal's shipped selfcal flags with CubiCal's madmax after every gain solve
(`flag_madmax: true`, `madmax_flag_thr [0, 10]`). snelkat's equivalent is on by
default when every selfcal term is Sd (CARACal's Fslope), since issue #436:

```yaml
selfcal:
  terms: [{type: Sd, solint: 120}]
  solver_flags:
    mode: auto        # auto (default) | quartical | off
    sigma: 10         # QuartiCal threshold_bl
    global_sigma: 10  # QuartiCal threshold_global
```

`auto` runs the pass when every term is Sd and nothing otherwise (the default
Sp, Sa terms, or a mix of Sd with Sp or Sa, which has not been measured).
`quartical` runs it and is refused unless every term is Sd. `off` turns it
off: `solver_flags: {mode: off}` gives the results of snelkat 0.6.0 and earlier
for an Sd selfcal, with the same stage hash.

After each round's Sd solve, QuartiCal 0.2.7's `mad_flags` rule runs once on
the residual d - g_p m g_q^* of the solve's unaveraged cells, per solution
interval (diagonal correlations, as `calibrate.solver_flags`). The new flags go
into FLAG (every correlation) before the apply, so the next image and solve
see them. There is no re-solve, as in QuartiCal. Only Sd terms take the pass.
On #65's cut (two Sd rounds, solint 120 s) it flags the same cells as
QuartiCal's `mad_flags` in CARACal's sequence (Jaccard 0.992, 0.26 % of the
cells), and the final image equals the one from QuartiCal's own gains and flags
to within a few µJy per source ({gh}`research/selfcal-madflags.md`). With
WSClean's `-padding 1.3` as well, snelkat's selfcal gives CARACal's final image
on that cut (Q3 1.0001, Q2 0.9997, Q1 1.0002;
{gh}`research/flux-gap-65-repeat.md`). The pass is folded into the Sd solve
(issue #435): about 15 s per round on that cut.

## Refused for now

`solnorm: true` and `calmode: a` on other terms than Gpol, `gainfield` on K, G, B
and F terms, `complex` mixed with K, G, B, A or F; `preavg` on Xf and Df is not ported. `snel config check
--all CONFIG` refuses those the configuration sets, for every stage.
