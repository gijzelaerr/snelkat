# snelkat 0.8.0: the changelog entries in full

The Unreleased section of `CHANGELOG.md` as it stood on main at `5bd1022bd` (2026-12-30, batch 82), unedited except for one correction marked as such (#534), before it was
condensed into the 0.8.0 section. It holds the reports, tests and details that the released section leaves out. Not in it, but
in the released section because they had no entry: #331, #325 and #364 (configuration checks), #642, #644, #645 and #716
(faults), #524, #623, #631, #632 and the shared transforms of #155 (speed), and the timings against 0.7.0.

### GeMClean is now SnelClean

snelkat's imager is renamed; the images do not change. What had the old name:

- the command `gemclean` is `snelclean`. `gemclean` and `python -m snel.gemclean` still run it, with one line on stderr.
  Without `-name`, `gemclean` still reads and writes `gemclean-*`, and `snelclean` reads and writes `snelclean-*`;
- the configuration key `image.gemclean` is `image.snelclean`, and `image.imager` takes `snelclean`. The old spellings are read,
  with a warning; stage hashes are as before, so a run of 0.7.0 resumes;
- `SNEL_GEMCLEAN_*` environment variables are `SNEL_CLEAN_*`. The old names are read, with a warning;
- `gemclean.log` in a run directory is `snelclean.log`, the keys `gemclean` and `gemclean_sha256` of its `summary.json` are
  `snelclean` and `snelclean_sha256`. Runs with the old names are read, and a model write that `gemclean` left unfinished is
  completed by the same command under either name;
- FITS images have `ORIGIN = 'snelclean (snelkat)'`, and the comments of two cards name snelclean: `SPECSYS` with
  `-doppler-factors` and `BTYPE` of a written mask. The other cards and the pixels do not change;
- the MCP tools `gemclean` and `gemclean_options` are `snelclean` and `snelclean_options`. The old names still work,
  also as methods of `snel.mcp_tools.Tools`;
- in JSON output without an old spelling: `snelclean` in `cpu.simd` and in the report of `snel line doppler-factors`, and `snelclean_cycle` in `snel watch --json`;
- in Python, the argument `gemclean_args` is `snelclean_args`, and `core_pipeline.find_gemclean` is `find_snelclean`, and so on for
  `gemclean_arguments` (`snelclean_arguments`) and `snel._core.GemcleanPredictor` (`SnelcleanPredictor`). The old names still work,
  but the private functions `snel._core.gemclean_*` are now `snelclean_*` without an alias;
- a source build's binary is `core/target/release/snelclean`, without an alias, and the Rust module is `snelkat_core::snelclean`.

The old names stop working in 0.10.0. Entries for 0.7.0 and earlier, and the research notes and results, keep the old name.

### Behaviour changes (changes results)

- **Columns of equal element size that share one tiled storage manager are read and written in casacore's order** (#747).
  0.7.0 and earlier could silently read or overwrite the wrong column when equal-size columns (for example DATA, MODEL_DATA and
  CORRECTED_DATA) shared a TiledColumnStMan, TiledShapeStMan or TiledCellStMan: a read returned another column's values, and a write to one
  column changed another. casacore stores equal sizes in reverse of the table description's order. Measurement Sets with one
  column per tiled manager, which is what CASA, the SARAO archive and snelkat write, were never affected; none of the 150 MSs
  checked on nash had a multi-column tiled manager. To check an MS, run `python tools/check_747.py MS` (needs python-casacore);
  it lists only the columns at risk, TiledCellStMan included. If the check lists columns: results that 0.7.0 or earlier made from that MS may come from
  the wrong column, and any step that wrote to it (apply, predict, flags, weights) may have overwritten another
  column, including DATA. Updating does not repair the file. Start again from an untouched copy. The same holds for
  tables made with snelkat's Python table writer (`snel.core_ms_write.create_table` with a `dminfo` that puts several
  equal-size columns in one tiled manager): 0.7.0 read them back in its own order, while 0.8.0 and casacore read their
  columns swapped. snelkat's own commands never make such tables.
- **Bandpass solves with `calibrate.average_time` now divide the data by the model before averaging** (#94), as CASA does:
  `calibrate.bandpass_model_divided` is on by default where `average_time` is. The bandpass no longer picks up the drift of
  K and G inside its interval. In simulation its error fell to as little as 0.37 of the old default's and was never higher
  (`research/k-b-defaults-94.md`; not measured on real data). `bandpass_model_divided: false` restores the old average. Runs
  without `average_time`, which is off by default, do not change.
- **SnelClean now uses fast Högbom sub-minor loops by default** when
  `-mgain` or `-minor-to-threshold` sets the stopping rule (#541). Each
  minor loop fixes its candidate pixels at the start, so even unmasked images
  can change. After an automatic mask is made, the fast loop allows 12 major
  cycles by default. Other routes, including multiscale, keep 2. An explicit
  `-auto-mask-nmiter` still wins.
  Use `-no-fast-subminor` to restore the full pixel search and the two-cycle
  default. Set `image.fast_subminor: false` for image and selfcal, or
  `line.cube.extra_args: [-no-fast-subminor]` for line cubes. From 0.8.0,
  resume reruns earlier images, selfcal and line cubes affected by this change.
  On **UHF R0s**, the earlier fast loop exhausted its two masked cycles
  and missed the model-flux bound. The whole-PSF loop (#674) passed all
  five image bounds with a limit of 12. With that limit on both routes,
  median wall time on nash was 1,260.1 s for full search (R) and 1,005.9 s
  for fast CLEAN (RF) across three pairs. RF/R was **0.798** for wall time
  and **0.684** for CPU time (`research/fast-subminor-674.md`, amendment 1).
  On **L-band R3** (WD40), the fast loop passed the frozen image bounds
  on `9a7c0288` with the previous two-cycle limit. Over three pairs on nash,
  median wall time was 3,414.4 s for R and 3,352.3 s for RF. RF/R was
  **0.983** for wall time and **0.963** for CPU time, with peak memory
  unchanged at 73.2 GB (`research/fast-subminor-r3.md`, run of 2026-12-26).
  The limit never came into play there. In all 12 RF images (RF-img and
  the three cost runs, two selfcal rounds and the final image each), the run
  stopped at Threshold in the second cycle after the mask was finished. The
  budget is checked only after a cycle's own stop, so 2 and 12 give the same
  run on these data.
- **Multiscale CLEAN of separate channels uses each channel's own beam.** This changes images made with `-multiscale`
  and `-channels-out` above 1 without `-join-channels`, including multiscale line cubes (`line.cube.multiscale`). The
  beam sets the automatic scales and the scale bias, so runs with their own `-multiscale-scales` change too. Until now
  every channel used the smallest beam of the run, that of the highest frequency. Each channel now equals the image of
  that channel made alone, as in WSClean. A line cube's scales no longer depend on `line.cube.batch`. The
  effect grows with the band. On a simulated 1 Jy Gaussian source in 8 channels over 0.9-1.6 GHz, the largest
  difference from WSClean 3.7 in the 0.9 GHz channel falls from 1.1 % of the peak to 2e-8 Jy, and its model flux goes
  from 1.005 to 0.959 Jy, WSClean's value. Over a line cube's narrow band the effect was about 1e-7 of the peak.
  Joined channels, single images and Högbom CLEAN do not change. From 0.8.0, resume reruns the earlier image, selfcal
  and line stages concerned.
- **3C 286 and 3C 138 follow the published flux scale** (#615): the `nrao` and `pb2013` polarisation-calibrator models now follow
  Perley and Butler (2017). They were copied from CARACal's `nrao_xcal.yml`, which gives those authors' coefficients, defined
  about 1 GHz, with a reference frequency of 1.47 GHz, so Stokes I was right only there. At 578 MHz 3C 286 is now 6.2 % and
  3C 138 4.7 % brighter; at 3.4 GHz both are 4 % fainter. The polarised fraction and angle are unchanged, so Q and U in Jy
  scale with I. MODEL_DATA on those fields changes and **no longer equals CARACal's**; solves against it can change too. Not
  measured on real data. 3C 138 varies, by up to a third between epochs: the model is one epoch (2017.0), whatever the date
  of the data. `nrao` now refuses channels outside the paper's range (3C 286 0.05-50 GHz, 3C 138 0.2-50 GHz). From the
  0.8.0 release on, a calibrate stage finished by an earlier version is stale and runs again on resume, with the stages after it.
- From 0.8.0, resume reruns an earlier image or selfcal stage if any image used an automatic mask and no automatic
  threshold (#675), also when no threshold was given at all, which is an absolute one of 0 Jy. This includes options in
  `extra_args` and the final selfcal image.
  The line cube has its own settings and always supplies an automatic threshold.
- An apply stage with a `gainfield` of `nearest` (#671) and a line stage with `line.imcontsub` (#646), finished by an earlier
  version, are stale too from 0.8.0 on; see Fixed below.
- A stage that an upgrade makes stale is first checked for edits, like any other: with a changed configuration or changed
  input files it is refused until `--force`. Until now calibrate, apply, image and selfcal stages from before 0.7.0 ran again
  with the edits. A default that a release changed does not count as an edit. One edit cannot be seen: `xf_calwt: false` written out
  under 0.4 to 0.6 and since changed to true, because those versions recorded the default the same way.

### Fixed

- The A1 simulation (`python -m snel.simtruth_ms`) projects a baseline on the direction of the simulated interference
  with the same rounding on every CPU (#756). That projection was a matrix-vector product, which OpenBLAS rounds by the kernel it picks for the CPU; with
  NumPy 2.6.0 on Windows, machines with and without AVX-512 gave different last bits in a few values. The recorded hashes are
  unchanged. The antenna positions it starts from still come from a matrix product, which some kernels round differently.
  `tools/output_hash_gate.py` now prints the CPU, NumPy's version and its SIMD levels.
- Shadow flagging (`snel flagdata MS mode=shadow`) computes a pair's separation with the same rounding on every CPU (#756). For a pair of antennas without a row at
  that time the separation came from the same kind of product, so a pair within 1e-9 m of the limit could be
  flagged on one machine and not on another. No flag changed in a simulated 8-hour track of MeerKAT.
- The Measurement Set reader no longer underflows on a cut IncrementalStMan data file: damaged buckets and indexes now raise an `OSError` that names the file (#751). 0.7.0 panicked inside `open_table` (a Rust capacity overflow raised as `OSError`); it returned no wrong values.
- Two SnelClean jobs with the same file name in `-name` and the same `-temp-dir` no longer share temporary files (#735; in 0.7.0
  too). In joined imaging of several polarisations, the dirty images and each cycle's residuals went to files named after
  `-name` only. In pairs of simulated IQUV jobs one always failed, and the other could finish with exit status 0 and wrong
  dirty images, models and restored images. Each job now makes new files with random names
  (`<name>-xxxx.tmp`, `<name>-xxxx.spill`), opens none that exists, writes them through the handles they were made with, and
  removes only its own. For Rust code that builds on the `snelkat-core` source (the crate is not published):
  `snelclean::scratch::temp_path` is now `temp_prefix(temp_dir, name)`, `TempFile::create` takes the start of the name
  (`&Path`) instead of the whole path, and so does the `spill` argument of `snelclean::joined::run_joined_spilling`.
- **Tiled managers that hold coordinate columns beside the data are refused** (#748). 0.7.0 counted coordinate columns (for example POL, CHAN or ROW in the same TiledColumnStMan or TiledShapeStMan as DATA) as part of the data tile: a whole-column read failed, and a partial read returned wrong values without an error. The reader, and the writer when it opens an existing table, now refuse such a manager with an error naming the table, the manager and the coordinate columns. CASA's default tables never have this layout.
- SnelClean now marks the model column in MAIN before the first write and clears the mark after the last, both for
  `-predict` and for the model update after imaging (#682). After an interruption, snelkat refuses to read the marked
  column until the same command finishes. With the original inputs, the rerun writes a model column byte-identical
  to that of an uninterrupted run. One read of the row identifiers serves both the row selection and the
  mark's digest of all rows (#698); `select_seconds` in the report's `written` record times it.
- `snel qa` reported fluxes too low, most of all for faint sources (#394, in 0.7.0). Its own source finder summed only the
  pixels above 3 sigma, which for a source at 5 sigma is 40 % of the flux. **This changes results:** each flux is now
  corrected for the part of a Gaussian below that edge. On twelve simulated images the median flux ratio is within 0.003 of
  PyBDSF 1.14.1's, and within 0.04 for sources below 10 sigma. Before, on three others, those read 0.3 to 0.5 too low.
  The median is what improves: a single faint source can still be far off, as in PyBDSF. A source gets no flux (`null`,
  counted in `sources.flux_not_measured`) when the image's edge or a masked pixel beside it cuts its island, when the beam is under 2 pixels
  wide, or when it peaks too close to the island threshold; the last is rare with a beam of 4 pixels or more.
  Positions, and results from a PyBDSF list (`--sources`), are unchanged. On two real
  MeerKAT images, isolated sources agree with PyBDSF's within 1.1 % in flux, in the median (`research/qa-oracle-394.md`).
- `snel qa` reads a VizieR export that holds several tables, such as a query for all of RACS-low. It used to stop on the
  second table's header. It takes the sources, each table in its own units, and leaves out their Gaussian components (#394).
- **Resuming a run sees edits that it missed** (#707). Some stages read a setting of another stage's section, and an edit of
  it did not refuse the finished stage. For calibrate these are `flag.static_masks` (with an A term) and, with
  `flag.residual`, `apply.targets`, `apply.parang` and `apply.parang_flags`. For selfcal they are `apply.column` and, where
  `selfcal.refant` leaves the choice to them, `calibrate.refant`, `refant_maxdist` and `refant_minbase`. `state.json` now
  records them per stage (`other_settings`), and an edit is refused until `--force`, like any other. The stage hashes do not
  change, so runs from 0.7.0 resume as before. An earlier version did not record these settings with the stage. What is known
  of them is the configuration of the run directory's last run (`config.resolved.json`), kept as `earlier_settings`; a
  difference gives a warning at each resume, not a refusal, because a later run may have written that file. An edit that
  an earlier version already resumed over cannot be seen.
- **`snel config from-caracal` warns where its calibration can be wrong** (#720). The translation has not changed. A `WARNING`
  in the file and on stderr now names each known fault and what to write instead: no `B` in `crosscal.secondary.apply` (where
  the primary's G has phases only, this corrects the antennas' amplitudes twice: 14 % on the gain calibrator's flux in a
  simulation); `G` in it; no G in `crosscal.primary.order`, or no gains in `crosscal.secondary.order`; gains with phases only
  in the place of a G that holds the amplitudes; and several primary fields. CARACal's default (`KGB`, `KGAF`, `apply: B`) has
  none of these. `snel config check` and `snel run` warn when an `apply.targets` entry has two tables that each hold the
  antennas' whole amplitudes, in any configuration. One fix: calibrators given by number are written as text, so the file is
  accepted.
- **CARACal's polcal strategies 2 and 3 run as whole chains** (#97), for a polarisation calibrator that also gives the
  leakages. The documented recipe stopped with `tuple.index(x): x not in tuple` in 0.7.0. New options, all off unless
  set: `calmode: ap` on Gpol, and `smodel` on Gpol, KCROSS and Xf with `poltype: Xfparang+QU`. `Dflls`,
  `Xfparang+QU` and a `Df` with `qu_from` now refuse data that are more than 5 % off the model's flux in a solution
  interval, or whose flux cannot be checked. Such data gave wrong leakages without an error. A configuration that already
  used these terms can be refused too.
  Compared with CASA 6.7.6 on simulations only (`research/polcal-chain-97.md`).
- `snel config from-caracal` translates CARACal's polcal strategies 2 and 3, which take the leakages from the polarised
  calibrator; it wrote strategy 1 instead, with a note. A polcal worker without a polarised calibrator is now refused
  (#97).
- **X/Y amplitudes for the target** (#97): Gpol takes `calmode: a` with `solnorm: true`, CARACal's `Gxyamp`, and KCROSS
  takes `scan_from`, which picks the scan as CARACal does. Where gain phases differ between scans CARACal's call loses
  amplitude; snelkat records and warns about that, and translated files take the phases out first, in a term
  `Gxyphase` that CARACal does not have. Compared with CASA 6.7.6 on simulations only (`research/polcal-target-97.md`).
- **Gains of several fields are no longer pooled for a polarisation calibrator without a word** (#714). A polcal term that
  pre-applied gains of, say, two primary calibrators, or the primary and the secondary, and none of its own field,
  interpolated between them in time: with phases of 0 and 20 degrees it took 10. **Such a configuration is now refused.**
  You can meet that on upgrading, when calibrate runs again: a hand-written or earlier translated file with two primary
  fields and a separate polarisation calibrator needs a `gainfield` on its polcal terms, a field, `nearest`, or `all` for
  what 0.7.0 did. `snel config from-caracal` writes `all` for several primary fields, with a note, so the results of a
  newly translated file do not change. The new entry does change the configuration, so finished calibrate and apply
  stages refuse a file that is translated again, or that `all` is added to, until `--force`.
- `qu_from` used the first field's Q and U for every field when an `Xfparang+QU` term was solved on several calibrators.
  Each field now has its own, and a field without a fit is refused (#97). A chain whose terms all have `smodel` or `qu_from`
  no longer needs a model column (#710).
- Checks no longer pass on missing evidence (#648). `snel check` fails when its options select no step.
  `tools/check_all.py` fails when it could not send the whole checkout to the Linux leg. `snel research compare` fails
  on: `backends` with a missing directory or nothing to compare; `weights` with any of the protocol's 21 WSClean runs
  missing; `injections` with a case that lacks one of its four checks; `flags` with different array shapes, no oracle
  stages or stages that only one side has. `weights` now also exits with 1 when a criterion fails; it printed the
  failure and exited 0 before. No calibration, flagging or imaging result changes.
- SnelClean warns when a major cycle loses more than 10 % of the misfit decrease its minor loop predicted, or more than
  6 % in a run with fast Högbom sub-minor loops and an automatic mask, also in its cycles before the mask is in use
  (#678). With w-gridding the minor loop uses the phase-centre PSF for every source, so a deep cycle on strong
  sidelobes can fit that error and end with wrong fluxes, exit status 0 and stop `Threshold`. One 8 s MeerKAT snapshot
  of a single 1 MHz channel came out up to 18 % too faint at the default settings. `snel image` and `snel selfcal`
  repeat the warning and keep it in their summaries; `snel line image` repeats it with the output planes of the cube.
  The report has `lost_share` and `over_lost_share` for each cycle, `major_cycles_over_lost_share`, and the limit as
  `lost_share_limit`. A `lost_share` of null means that the cycle predicted no decrease or, when `over_lost_share` is
  true, that the misfit or the share was too large to measure. The 10 % was chosen on simulated snapshots with the
  full pixel search. There it flagged all 31 bad images of 155 and gave 19 false alarms. Fast loops, the default since
  #659, take fewer components in a cycle and lose about 0.6 of that share for the same flux error, so with an
  automatic mask they have their own limit. On 100 simulated masked snapshots it flagged 24 of 25 bad images and gave
  11 false alarms; 10 % flagged 21 and gave 4. Silence does not mean the fluxes are right. Images, models and exit
  status are unchanged, and the warning does not cure the error.
  Without a mask the warning also advises one for short data with few channels, because shallower cycles do not cure
  the CLEAN bias there (#724, `docs/limits.md`).
- **`snel apply` on its own no longer applies the tables of an older calibrate configuration without a word** (#705). It is
  refused when the `calibrate` section, the calibrator fields or the contents of an input file of calibrate changed since
  calibrate ran, until calibrate runs again. The same holds for `snel run` with apply but not calibrate in `run.stages`.
  Any other edit since an earlier stage ran is one warning that names the settings and the stage to run again, also for
  image, selfcal and line. It can name a setting that makes no difference there. A stage finished by an earlier version
  has no record of its settings and gives the warning only. `state.json` now keeps the settings of each stage (`config`)
  and its calibrator fields (`calibrators`).
- `snel apply` warns when 3C 286 or 3C 138, corrected with another field's flux scale, is more than 10 % off its
  Perley and Butler (2017) flux density in any eighth of the band (#615). The ratios are in `flux_scale` of the apply
  summary, or the reason why there is no comparison. The check reads at most 5,000 rows per field and window from the
  data being written. It needs one of the two sources in `apply.targets` and changes no data. 3C 138 itself varies.
  The cause of the remaining difference between the PKS 1934-638 scale and Perley and Butler at the bottom of UHF is
  still not known.
- `snelclean -repeat-lost-cycles` reduces that error (#678). On simulated snapshots the brightest source came back to
  within 2.2 % of the truth in all 24 masked images that the warning found. Without a mask 26 of 31 did, and five
  stayed up to 5.9 % low; a fainter source can stay further off. A major cycle that loses more than that limit is
  taken back and repeated half as deep, up to eight times. A cycle that raises the misfit even then ends the run as
  `Diverged` with the model of the last good cycle. Cycles taken back count for `-nmiter`, and shallower cycles need
  more of them. So a cycle that lowered the misfit is kept, with the warning, when fewer than 8 are left, and with
  `-nmiter` 8 or less the option does nothing. If no cycle that cleans anything is good, the run adds no component (the
  model is empty, or the `-start-model` given) and ends as `Diverged` with a warning. The repeats can cost depth: of the 22 unmasked snapshots that ended on the default
  `-nmiter` 20, five had a higher residual rms than without the option, up to 2.37 times, though the bright sources
  were closer to the truth in all 22. Such a run warns. A larger `-nmiter` does not always help: with 40, one of the
  three worst came below the rms without the option and two stayed 1.6 and 1.8 times above it. It works with every CLEAN route, holds the residuals twice, and is
  off by default. On single-channel snapshots of two real MeerKAT observations it brought the brightest source within 3 %
  of a slower CLEAN in all 42 images without a mask, which were 9 % low to completely wrong before. Five of 42 masked
  images missed the frozen limit, so it did not become the default (`research/repeat-lost-678.md`). Off, and in runs without such a cycle, images are
  byte-identical. With the option the report lists the cycles taken back, and the work spent on them, under
  `rejected`; its other counts leave them out.
- SnelClean now reports `Diverged` when the multiscale loop detects divergence (#681).
  The log, run and final cycle previously could disagree. A warning gives the cycle, channel
  group and Q before and after the cycle. Exit status, images and models are unchanged.
- SnelClean now uses the final CLEAN threshold once the automatic mask is complete (#675). With `-auto-mask` or
  `-abs-auto-mask` and no `-auto-threshold`, whether or not an absolute `-threshold` (alias `-abs-threshold`) was
  given (without one the final threshold is 0 Jy), CLEAN could report
  `Threshold` with the final residual peak inside the mask still near the mask level. This affected `single` mode
  always and `dual` when the loop that finished the mask left no gain for a continuation, on every CLEAN route.
  The default `image.auto_threshold` of 3 protected `snel image` and `snel run`.
- `snelclean -fast-subminor` (off by default in 0.7.0) could diverge in a deep clean without a mask, and end with a wrong or negative
  model flux (#674, also in 0.7.0). Its picks read a residual from which only the image-sized part of the PSF had been
  subtracted, as in WSClean. It now subtracts the whole PSF. Results with the option change wherever two candidate pixels
  are more than half the image apart (`research/major-single-541.md`, section 10). From 0.8.0, resume makes image, selfcal
  and line images of earlier versions again when their `extra_args` have the option. Very wide fields can still diverge,
  with and without the option (#678).
- Selfcal copies the image stage's image for round 1 only when the same `snelclean` build made it (#674). A selfcal run by
  itself after an upgrade could solve on an image of the old version and record it as the new one's. When the `snelclean`
  build has changed, such a selfcal now makes that one image itself.
- The table writer now refuses a damaged tiled header with a duplicate file sequence number. A partial write to one
  hypercube could silently undo writes to another (#653).
- Four read errors that became a default without a word are now refused or reported (#646):
  - A FEED `POLARIZATION_TYPE` that cannot be read stops the polarisation steps. It used to pass as linear feeds. Unwritten
    cells are still accepted.
  - With `image.average_channels_max_loss`, writing the model stops when snelclean's report does not give the averaging factor
    it used. The configured factor used to be taken instead.
  - `snel line imcontsub` leaves NaN the channels where a spectrum's unmasked channels do not determine the continuum
    spline, for example under a wide mask, counts such spectra (`underdetermined`) and warns. **This changes results:** those
    channels used to get an arbitrary continuum. The spectrum's other channels keep their continuum. Spectra with
    such channels, for example with blank band edges, differ from 0.7.0 in the last digits elsewhere too (5e-14 of a 1 Jy
    continuum in a test). Where few channels are left, or the knots are about as dense as the channels, the solve could also
    lose the continuum in the good channels and put up to all of it into the line cube; it no longer does.
  - The products of `snel line imcontsub` on an integer cube are floating point: float32, or float64 from 32 bits on, which
    does not hold every 64-bit integer.
  - `snelclean -replay` refuses a dump with a channel missing, or with a dirty image or PSF of another dump or channel; it
    used to load the first channels only.
- Skipped work and unreadable run state no longer end with exit code 0 (#647):
  - `snel run` refuses an empty `run.stages`, a `--force` stage when the list is empty, and `--force average` when nothing
    would be averaged. Each used to be dropped without a word.
  - `snel flagversions` (save, restore) and `snel weightversions restore` hold the run directory's lock while they work, and
    refuse when another snelkat command holds it or when the run's `state.json` cannot be read, since a stage may then be
    running on the Measurement Set. On Windows a running stage was never seen. Two limits remain: without a run directory
    there is nothing to lock, and a run kept elsewhere with `--run-dir` is not seen.
  - `snel report` refuses a damaged `state.json` instead of writing an empty report, and lists a calibration table that it
    cannot read, with the error.
- Read errors no longer pass as missing data in three more places (#671):
  - `snel applycal` with `gainfield` `nearest` took the solutions of the table's first field for every field when one FIELD
    `PHASE_DIR` was unwritten or could not be read. An unreadable one is now an error. An unwritten one affects only its own
    field, for which `nearest` is refused when that field is to be corrected and has rows. The same field no longer stops
    `parang` on the others, and an apply that cannot get its angles stops before it adds or writes a column.
  - `snel listobs` stops at a cell it cannot read; it used to call it undefined or leave it out.
  - `snel report` lists the stage summaries and receipts it cannot read, in the report and on stderr. They used to be left out
    without a word.
- An apply inside a caller's own write session no longer drops that session's lock on the Measurement Set. The first
  apply with `calwt` saves the weights before it adds or writes a column, so weights that cannot be read for that backup stop
  it with nothing written. A step that stops in the middle of a column still leaves the rest of it as it was; see the limits
  page (#646).

### Options (unmeasured at full size)

- **`snel ingest --pols HH,VV --applycal l1`** (#194) writes only those correlation products and has katdal apply SDP's
  calibration while reading, also with `--channels`. On a synthetic archive the MS equals `mvftoms.py -C -p --applycal`
  column for column (`research/ingest-sdp-cal-194.md`); a real 32k archive has not been read. Both are off by default.
- Self-calibration Sd terms take `solver_step: least_squares` (issue #534), as Sp terms already do; off by default. The
  default step shrinks with the noise per visibility, so on noisy data the Sd solve stops unconverged at 50 iterations. In
  simulations started from `start: phase` the new step converges in 25 to 42 iterations, with a phase error 0.56 to 0.87
  times the default's. Use it with `start: phase`: from the zero start, large starting phases still end on a wrong delay
  (#535). Not measured on real data. [Corrected 2026-12-30: measured on a UHF cut on 2026-12-28. It was safe in
  both schedules, with a quality gain by the rule at 8 integrations only. At 120 it took 1.53 times the wall time and 1.95-1.98 times
  the memory. The default stays (`research/sd-step-real-534.md`).]
- SnelClean's `-fits-mask` takes a cube with one plane per output channel, with `-channels-out` and separate channels
  (#210). Channel k is cleaned inside plane k, byte-identical to the one-channel run with that plane. `snel line image
  --mask` now images masked channels in batches of `--batch`, as unmasked ones, instead of one process per channel; the
  images are the same. On two simulated line cubes model fluxes in the mask agree with WSClean 3.7's within 1.4 % (Högbom)
  and 2e-7 (multiscale), the same as for single masked channels (`research/mask-cube-210.md`). The channel files' `CDELT3`
  is now the channel width, as without a mask; it was 0. A cube
  whose planes are not along ascending frequency (Stokes, velocity) is refused.
- `line.doppler.changrid: auto-rms` (and `snel line doppler-factors --align rms`) places the common regrid grid closest
  to the rows' samples (#539). CARACal's grid, still the default `auto`, moves a nearest-regridded line by half the
  track's Doppler drift, up to 0.32 km/s in 12 simulated cases; with `auto-rms` it was at most 0.0005 km/s
  (`research/grid-align-539.md`). Not measured on real data. It needs evenly spaced channels and refuses others.
- `snel line imcontsub` warns when the continuum fitted under a mask is noisier than a single channel (issue #670). There the
  spline extrapolates, and the line flux can be far off. No pixel changes. `--blank-noise N` (`line.imcontsub.blank_noise`),
  off by default, makes such spectra NaN above `N` times the channel noise. Tested on synthetic spectra only.

### Memory

- The joined CLEAN needs less memory with the fast sub-minor loop, the default for Högbom with `-mgain` or
  `-minor-to-threshold` (issue #32). It held a working map per output channel and polarisation, and updated them all for
  every component without reading them again; they are gone. Every image is byte-identical. On simulated data at
  2,048² with 8 channels, peak memory went from 2.22 to 1.66 GB for joined IQUV; for Stokes I it stayed at 3.13 GB, since
  its peak lies outside the minor cycles. Not yet measured at full size.
  In `-report.json` the `resyncs` counts and `work.pixels_subtracted` of these runs are now 0, with `-eager-tiles` also
  `work.pixels_rescanned` and `work.tile_rescans`, and `work.full_scans` can be lower, because that work is no longer
  done, so compare them only between runs of one version. `-radler-residual` reads the maps and keeps them
  (`research/iquv-streamed-32.md`).
- Joined Stokes I needs less memory, and `-reorder` now works there (issue #157). The images are held as f32 where that keeps
  their bits, and the beams and visibilities are dropped once the clean ends: 3.13 to 2.83 GB on the same data. With `-reorder`
  the visibilities, PSF spectra and PSFs also wait in a temporary file: 1.24 GB. It acts on a Högbom clean with
  `-join-channels`, and stays off by default with one polarisation, because its cost in time is not measured yet; until now
  it was ignored there, with a warning. Every image is byte-identical (`research/joined-memory-157.md`).
  The help text of `-reorder` now gives the disk space of the image-sized parts too, with several polarisations as well
  (2.3 GB for 8 channels of 2048² in Stokes I), and `-replay` and `-predict` warn that they ignore it.
- Multiscale with the Fourier resync and f32 transforms (the default) keeps each scale's `2n` shape spectrum in f32, the
  precision its products were already rounded to: half the bytes per cached scale, every image byte-identical (issue #157;
  peak heap 5.07 to 4.87 GB on a 2,048² cut with 8 joined channels, `research/imaging-profile-157.md`).

### Fixes

- `snel line image` and `line.cube` with `-mf-weighting` no longer give images that depend on the batch (#709). The option
  makes one weight grid of all channels of a snelclean run, so each batch had its own. It is now taken only when one batch
  holds every channel, which gives WSClean's grid, and refused otherwise. With a mask the option had no effect before.
  Empty channels at either end of the cube are left out; an empty channel between others is refused too. The refusal comes
  before anything is written to the MS, except for a channel that only a regrid or the continuum fit's flags empty. The
  line stage makes a dirty cube first to find out, so snelclean's own rule decides which channels are empty. A resumed run makes a
  finished cube with the option again. It is off by default, and images without it do not change.
- An explicit gridder grid smaller than the image is refused (issue #655): it panicked, or let image rows overwrite each other.
- A model prediction the gridder refuses (accuracy, channel order, too many w-planes) no longer leaves a new, zero MODEL_DATA
  column or half a prediction in that MS: snelclean, `snel image` and the line transfer plan all its blocks before they write
  to it (issue #655). With several MSs, `snelclean` checks them all before it writes to the first, down
  to the shape of every model cell, room for cells kept in an IncrementalStMan's buckets, and read-only files
  (issue #669). A full disk, a damaged file, or a full bucket of a column whose arrays are kept in another file can still
  stop a later MS.
- **A failed write could make a column unreadable, also in 0.7.0** (issue #676): when a new value found no room in a bucket
  of an IncrementalStMan, the bucket was left empty in the table. A MODEL_DATA of 512 channels and 4 correlations kept in
  the default 32,768-byte buckets is large enough. A value without room is now refused before its bucket changes, so the
  column stays readable; rows of the same put before it stay written. An
  IncrementalStMan whose bucket cannot hold one row is refused at creation; it panicked.
- **`snelclean -predict -channel-range` could write the model to the wrong channels, in 0.7.0**: in a variable-shape model
  column whose cells have channels and correlations swapped. Such a column is refused (issue #669).
- `snelclean -predict` refuses `-scale inf`, `-scale 0` and `-size 0 0`; it took them for any model image (issue #669).
- A measurement takes over another's gridder plan only when their gridder options are equal (issue #663): with another grid or
  image size the residuals were wrong. No SnelClean run is known to have been affected.
- `RANG_*` environment variables keep working in 0.8.0, with a warning that now names 0.9.0 as the release that drops them.
  It said that they stop after 0.7.0.

### Speed

- **A plain dirty run makes its PSF at the image's size.** With `-niter 0`, snelclean, `snel image` and `snel line image` now write
  `-psf` pixels that differ from before in their last digits, and so do the fitted beam's keywords (BMAJ, BMIN, BPA) in **all** of
  the run's files. The dirty, residual, model and image pixels are byte-identical. Until now every run gridded the PSF on twice the
  image's size, which only CLEAN needs, and then built CLEAN's beam. WSClean also grids it at the image's size. At
  `-wgridder-accuracy 1e-4`, the default, the new PSF differs from the old by up to 2.3e-5 of the peak in the tests, and is further
  from a 1e-9 reference than the old one was (1.8e-5 against 5.1e-6); at 1e-6 both are within 1.2e-7 of it. The beam's axes move by
  less than 1e-5 of their length. The report has `null` for `f_outside_patch`, which is not measured. **`-niter 0` is
  snelclean's own default**, so a snelclean command without `-niter` changes too; `snel image`, self-calibration and the line cube clean
  by default. Runs that clean, and `-niter 0` with `-start-model`, `-replay`, `-replay-dump`, `-multiscale` or
  `-stop-rule certified`, keep every byte. Not timed on nash yet (`research/dirty-psf-222.md`).
- Writing a tiled column (MODEL_DATA, CORRECTED_DATA, FLAG) no longer reads each tile before overwriting it: a put of 1 MiB
  or more takes about a third of the time, the files byte-identical (issue #637). The selfcal apply took 0.56 s instead of
  0.69 s on a small synthetic cut with 4 threads; not measured at full size (`research/results/writer-637/README.md`).
  Such writes could hang in a child process forked after rayon's threads had started; children forked after `snel._core` is
  loaded now write on one thread.
- Reads of 8 MiB or more of a tiled column use up to four threads, with the same values (issue #637): 0.077 s instead of
  0.20 s for 630 MiB with 4 threads and the file in the page cache; not measured at full size
  (`research/results/reader-637/README.md`). A damaged table that claims huge tiles no longer takes the memory for them.
- Predicting a model with few nonzero pixels (at most 1 in 64) works from a list of those pixels instead of the dense image
  and w-screen, in CLEAN's major cycles and in the self-calibration solve (issue #620). Every visibility is bit-identical.
  About 30 % less time per prediction on a small cut at 4096² in a 4-core container; a full prediction gains less, since its
  degridding is unchanged. Not yet timed at full size (`research/sparse-predict-620.md`).
- New gridder work grids are zeroed on all threads instead of one (issue #654): 142 to 51 ms per pass on 4 threads for two
  6160² grids in a container. Every output is bit-identical. Peak memory was the same in that
  test, 891 MB. Not yet timed at full size.

### Documentation

- The documentation, tutorials and API reference moved to https://snelkat.github.io/docs/, beside the project's website
  https://snelkat.github.io/. Every page at the old address, https://pythonic.nl/snelkat/, redirects to the same page there
  (`tools/docs_redirects.py`). The site is built by the website repository from this repository's `main`.

### Measurements

- **#430, cost on R0s, fair rerun** ([report](https://github.com/gijzelaerr/snelkat/blob/main/research/caracal-compare-430.md#result-of-amendment-14-fair-cost-rerun-of-r0s-2026-12-21-nash-measured)): replaces the
  provisional snelkat and stand-in figures in 0.7.0's notes. On nash, 16 cores of one socket, medians of 3: snelkat's CI wheel
  1,517 s, WSClean 3.7 + QuartiCal 0.2.7 built and tuned for the host 1,627 s. The wall ratio is 1.07 (1.40 before), at
  2.0 times the CPU time and a third of the peak memory. **Not at equal quality**: against the tuned stand-in snelkat missed two of
  the five frozen bounds (model flux 1.0049, bound 0.002; held-out rms 0.9989, bound 0.001); snelkat's images are unchanged, the
  stand-in's changed. CARACal was not rerun.
