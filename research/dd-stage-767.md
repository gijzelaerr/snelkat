# Design: direction-dependent calibration and facet images in snelkat (#767, with #89)

2027-01-02, cloud. **Design note, written before any code. Nothing here is
built or measured on real data.** The checks of section 8 become frozen when
the first code commit cites this note; until then they may still change.

Target: release 0.9.0. Nothing of this may reach `main` before 0.8.0 is
tagged, and nothing of it runs on nash or glacier before then.

## 1. Short answer

- The first version is a new pipeline stage, `dd`, that runs after
  self-calibration and only when the user lists it. It is off by default.
- The user gives the directions. The stage solves one gain per direction, and
  SnelClean makes one image in facets, each corrected with its own gains.
- **It can be built on today's gridder.** Small synthetic tests pass (section
  3), so this work does not wait for the new gridder (#259).
- The solver of DD16 is used as it is. It gets a version that works through
  the data in pieces (#89), with the same bytes as the whole solve.
- The largest scientific risk is the loop: DD16's good result came from twelve
  cycles of one solve and one minor cycle each. A cheaper loop, with a full
  CLEAN between solves, is not covered by that evidence and needs its own
  test (section 7).

## 2. Decided and proposed

**Decided by Gijs**

- Direction-dependent calibration and facets are wanted in 0.9.0, and
  preparation may start now as long as 0.8.0 is not affected (2027-01-02).
- The primary beam is part of the model, and facets keep their flux pins. A
  facet where the nominal beam is below half power is reported as
  uncalibrated or left out of the solutions (2026-11-28,
  [DD15 section 12](dd15-beam-gate.md)).
- No workaround ships without an understood cause (2026-12-15), and speed is
  compared only on a fast Linux system (2026-12-19).

**Proposed here, not decided by Gijs:** everything else, including the
separate stage, the configuration keys, the defaults, the checks and their
limits, and the choice of second field. The scope written in #767 is also Claude's.

## 3. What was checked for this note

All of it is synthetic and ran in a cloud container. The scripts and outputs
are in [results/dd-stage-767](results/dd-stage-767/). They use only the public
functions of `snel.core_wgridder`.

Four Voronoi facets of a 2880 x 2880 image were each gridded and predicted on
their own smaller box with a shifted centre, and compared with the full image
(2.58 million visibilities, 64 antennas, 4 threads):

| Check | single, 1e-4 | double, 1e-7 |
|---|---|---|
| Prediction against a direct sum, full image (relative rms) | 6.6e-6 | 1.2e-8 |
| Prediction against a direct sum, sum of facets (relative rms) | 2.6e-5 | 2.5e-8 |
| Stitched facet image against the full image (largest difference over peak) | 1.4e-5 | 1.4e-8 |
| Time of four facets over one full image, predicting | 2.2 | 2.9 |
| Time of four facets over one full image, gridding | 2.7 | 2.8 |

The times come from one run each in a shared container. They show the order of
the extra cost and are not a speed claim.

- **Adjoint.** With different gains per facet and per hand, predicting and
  imaging are each other's adjoint to 1e-17 of the product of the norms. The
  CLEAN loop relies on this.
- **Sign trap.** With `flip_v=True` the gridder negates `center_y` internally.
  An offset measured along the image axis must be passed as `-center_y`. The
  first probe missed this and had a relative error of 1.35. The code needs a
  test that fails when the sign is wrong.
- **One PSF for all facets is an approximation.** Gains change the weights, so
  each facet has a slightly different PSF. The largest difference from the
  gain-free PSF was 0.002, 0.004, 0.012 and 0.014 of the peak for amplitude
  scatter of 2, 5, 10 and 20 %. Major cycles correct this, because they
  compute the residual with the true gains.

Not checked: real data, the full CLEAN loop on facets, and more than four
facets.

## 4. What the user sees

### A separate stage

`dd` runs only when it stands in `run.stages`, as `line` does today. The
alternative was a switch inside `selfcal`. A separate stage leaves the
settings, hashes and outputs of `selfcal` untouched, and the slow part can be
run again alone. The stage has receipts and resume, and `snel config check`
knows it.

```yaml
run:
  stages: [flag, calibrate, apply, image, selfcal, dd]
dd:
  directions:            # the phase centre is always added as d0
    - {name: d1, ra: ..., dec: ..., pin: {flux_jy: ..., freq_mhz: ..., spectral_index: ...}}
    - {name: d2, ra: ..., dec: ..., pin: none}
  # or: region: facets.reg   (DS9 polygons and points, WSClean's convention)
  solint: 4              # integrations per solution
  freqint_mhz: 26        # bandwidth per solution, as in DD16
  rounds: ...            # set by the simulation of section 7
  update: gauss-seidel   # or jacobi
  low_beam: report       # or exclude
```

- **Facets.** A list of directions gives Voronoi facets. A region file is
  used as written.
- **Pins.** A pin is a catalogue flux with its frequency and spectral index.
  The stage multiplies it by the nominal beam in each channel. The user must
  write either a pin or `pin: none`; a missing key is an error. Without a pin,
  gain and flux can trade off: in [DD3](dd3-selfcal-loop.md) one facet took
  +2.5 % in amplitude and lost 2.2 % in flux. Facets with `pin: none` are
  labelled uncalibrated.
- **Solver update.** The default is Gauss-Seidel, the arm that DD16 scored.
  Jacobi was three times cheaper there with equal quality (115 against 361 s),
  but it was linearly unstable in 56 of 113 simulated intervals
  ([DD9](dd9-solver.md)). The joint update of
  [DD17](dd17-joint-lm.md) is not offered: its frozen answer was "No speed-up".
- **CLEAN.** Högbom only. Multi-scale made this loop worse in
  [DD12](dd12-msclean.md).
- **Solution length in frequency.** The default is about 26 MHz, which is all
  the bandwidth DD16 had. One solution over a full L band of 856 MHz would be
  a poor default, because the primary beam, and with it the error far from the
  centre, changes much over that range. Independent solutions per 26 MHz have
  not been tested side by side; the simulation must include them. Averaged
  channels may not cross the edge
  of a gain solution. `snel config check` refuses that.
- **Beam.** The nominal beam comes from the models the image stage already
  has. Only L band has been tested with DD; other bands warn.

### Input and products

The stage reads the column that self-calibration wrote and starts from its
final model. It writes **no column to the Measurement Set**, because no single
column can hold data corrected for several directions. The products are:

- the restored, residual and model images in facets;
- the gains per direction, in snelkat's own store and as H5parm;
- `facets.reg`, which WSClean can read;
- a summary with, per facet, the pin, the nominal beam, the flux label
  (calibrated or uncalibrated), the share of untrusted gains and whether the
  solve stopped at its iteration limit.

## 5. Facets in SnelClean

The CLEAN loops are generic over the `Measurement` trait in
`core/src/clean_certified.rs`: residual, prediction and misfit. Facets become
a second implementation, `FacetMeasurement`, in a new file
`core/src/snelclean/facets.rs`. The minor loops do not change.

- **Residual.** V − Σ_f G_f M_f G_f^H, computed for XX and YY apart because
  the gains of the two hands differ. Both are then corrected per facet and
  averaged to Stokes I.
- **Normalisation.** WSClean's convention, which
  [DD2b](dd2b-facet-coupling.md) matched to 7.5e-8. A facet has
  c = Σw·½(|g_px|²|g_qx|² + |g_py|²|g_qy|²)/Σw, and its flat-gain image is
  divided by c.
- **Edges.** Facets join without blending, as in DD2b.
- **Gains.** The first two cycles use the solved phases with unit amplitude;
  later cycles use the full gains. Flagged gains and amplitudes outside
  1/3 to 3 count as one. These are the rules of `snel.dd_facets`.
- **PSF.** One PSF for the whole image (section 3). It keeps the known
  weakness of the phase-centre PSF (#678), and its warning.

**Gridder boundary.** `facets.rs` calls the gridder only through its public
functions, and `wgridder.rs` is not edited. The new gridder must keep what the
facets need: a shifted centre, unequal axes, both flips, any weights, and
predicting as well as gridding. Its specification names these cases already;
the harness still misses the row for a shifted centre.

**Memory.** About 52 bytes per visibility of the output channel being worked
on: 16 for data, 16 for residuals, 8 for a prediction, the rest for weights.
Each facet's gridding plan adds 8 bytes per visibility while it is in use.
Plans are therefore made one facet at a time. `-memory-limit` must count all
of this before the run starts.

## 6. Solving in pieces (#89)

Today `solve_dd` holds the whole field: 11 to 12 GB for DD16's 52.7 million
cells. A full field is 20 to 60 times larger.

Each solution interval is solved on its own. Only one thing couples them: the
solve stops when a given share of **all** intervals has converged. The plan
follows `cal_chunks.replayed`, which does this for ordinary solves:

1. Pass 1 solves each chunk of whole intervals up to the iteration limit and
   records when each interval converged.
2. The records together give the iteration at which the whole solve would have
   stopped.
3. If the whole solve would have run to its limit, the gains of pass 1 are the
   answer. All solves of DD16 ended this way. Otherwise pass 2 solves again up
   to that iteration, which at most doubles the solve time.

This needs a DD kernel that returns its convergence record, as
`cal_gain_trace` does for ordinary solves. The model is predicted per chunk
and per direction.

**Smaller models.** The kernel stores four complex numbers per cell and
direction. Unpolarised models need one, which the ordinary self-calibration
solve already supports. At four directions this cuts a cell from 180 to 84
bytes. One interval of 4 integrations with 64 antennas then needs:

| Channels | Cells | At 180 bytes | At 84 bytes |
|---|---|---|---|
| 1,024 | 8.3 million | 1.4 GiB | 0.65 GiB |
| 4,096 | 33 million | 5.5 GiB | 2.6 GiB |

These are array sizes from the formats, not measured memory. One interval is
the smallest chunk, so this is the lower limit for `data.memory_limit_gb`; a
smaller limit is refused with the size needed. The table is for one solution
over the whole band; solving per 26 MHz lowers it about 33 times.

**Time.** Scaled by cells from DD16, one Gauss-Seidel solve of a full field
takes about 2 to 6 hours and one Jacobi solve 0.6 to 2 hours. Twelve cycles
with Gauss-Seidel would take one to three days for the solves alone. This is
an estimate from one field, and the main practical risk of this version.

## 7. The loop, and what DD16 does not show

On ESO 137-006, DD16 reached the level of QuartiCal with WSClean: residual
ratios of 0.994 and 0.997 in its two scored directions, with snelkat's gains
in WSClean's facets ([dd16-real.md](dd16-real.md)). Each of its twelve cycles was one solve
followed by one minor cycle. That is one field, one hour, 64 channels, four
directions chosen by hand and 145 bad baselines flagged by hand.

Twelve solves of a full field may cost too much. The cheaper loop is a few
rounds with a full CLEAN between solves. It is a **different algorithm**: a
deeper CLEAN on poorer gains can put artefacts into the model, and the next
solve then keeps them. Direction-dependent gains can also absorb real flux
that the model misses.

So the simulation runs both loops with the same data:

- **L12:** 12 solves, each followed by one minor cycle (DD16's loop).
- **L3:** 3 solves, each followed by a full CLEAN.

L3 becomes the default only if it passes every limit of check S in section 8
and its residual rms in every off-axis facet is at most 1.05 times that of
L12. Otherwise the default is L12, with its cost stated in the documentation.

## 8. Checks

**Engineering, on synthetic data, before any merge**

| Check | Limit |
|---|---|
| E1. Without `dd` in `run.stages`: outputs and hashes | byte-identical |
| E2. Facets with unit gains against the plain image, same model | 1e-4 of peak in single, 1e-6 in double |
| E3. Adjoint of the facet operator, in double | 1e-10 |
| E4. Facet image against WSClean 3.7 with the same gains (DD2b's comparison) | 1e-3 |
| E5. Solve in pieces against the whole solve, several chunk sizes | byte-identical |
| E6. One-number model against the stored model with equal values | byte-identical |
| E7. Resume after a stop at each step | byte-identical |
| E8. Peak memory under the stated limit | no higher than the limit |

If E6 cannot be byte-identical because the order of the arithmetic differs,
the cause is shown and a limit is set by amendment before the result is used.

**S. Simulation, through `snel run`.** The simulated field and limits are
those of [DD3c](dd3c-catalogue-pin.md), plus one case with a wide band and
several solutions in frequency: gain error at most 3.72e-3; bright
fluxes within 2 % and sources of 30 mJy or more within 10 %; false flux at
most 1 %. Both loops of section 7 run. If neither passes, the stage does not
merge.

**Real data, on the hosts, after the 0.8.0 tag**

- **R1. DD16 again, from a configuration.** One solve and one facet image at
  DD16's fixed final model. The residual rms in d1, d2 and d3 must equal
  DD16's arm R within 1e-3, and lie within 0.95 to 1.05 of QuartiCal with
  WSClean in d1 and d2. The final model is lost and must first be rebuilt with
  [the recipe](dd16-rebuild.md), about 4.6 hours on glacier. If the rebuilt
  scores differ by more than 1e-3, R1 does not run as written; an amendment
  then names another fixed model and a fresh QuartiCal with WSClean arm,
  before any result is read.
- **R2. The whole stage on the same field**, from its own self-calibration.
  The median residual rms over d1 to d3 must be at most 0.90 of that after
  ordinary self-calibration. A lower residual alone is not enough, because
  absorbed flux also lowers it. The stage therefore runs a second time with
  ten sources of 2 mJy added to the data and left out of the starting model.
  The median flux recovered, as the difference of the two runs, must be within
  3 % of what was added. The 168 held-out baselines of DD16 are read as well.
- **R3. A second, full-size field.** Time, memory and the residuals around the
  off-axis sources are recorded beside ordinary self-calibration. The rule of
  R2 is read again. Directions are fixed from the ordinary image before any
  DD solve.

Passing R1 to R3 supports "works on two fields". It does not support "better
than other packages", and facet fluxes stay unclaimed (#99).

**Second field (updated 2027-01-02, proposed, not yet confirmed by Gijs).**
The first choice is capture block 1680041776 (PKS 1718-649, L band, full
track). A user of snelkat who images MeerKAT data was asked for fields with
off-axis artefacts and named it as the worst of three in L band. The trouble
comes from a source of 1.4 Jy (apparent) 0.65° from the centre. The reserve is
1696659796 (NGC 3628), with a source of 0.56 Jy at 0.76°. Cutouts of both
images were looked at for this note and show strong rings around these
sources. The data themselves have not been downloaded. This replaces block 1752217944, which was
proposed only because it is on nash.

Three points follow from this choice:

- **The source is below half power over most of the band.** The nominal
  L-band beam at 0.65° is 0.54 at 1,043 MHz, 0.50 at 1,106 MHz and 0.39 at
  1,284 MHz. For the reserve it is 0.26 at 1,284 MHz. By the convention of
  section 2 the facet counts as uncalibrated, so R3 must use
  `low_beam: report`. With `exclude` the source would get no gains of its own
  and nothing would be tested. R3 can show fewer artefacts; it cannot show a
  correct flux in that facet.
- **Ordinary self-calibration comes first.** The artefacts survived one
  direction-independent round that solved a delay and a phase per antenna
  every 32 s, with one solution over the whole band. Amplitudes and changes
  over frequency were not solved. Snelkat's own self-calibration must include
  both, and DD is compared with that result, not with the earlier image. If
  the artefacts are gone after it, the reserve is used.
- **Data.** Both blocks are public in the archive and may be used for the
  test. Whether existing images of them may be shown is still being asked.
  The data must be fetched first, and room on nash is needed for that. The
  size is not known here.

## 9. Order of work

| Piece | Content | Needs |
|---|---|---|
| A | Solve in pieces and one-number models (E5, E6) | nothing else |
| B | `FacetMeasurement` and facet images in SnelClean (E2, E3, E4) | nothing else |
| C | Stage, configuration, products, resume, documentation (E1, E7, E8) | A and B |
| D | Simulation S and the choice of loop | C |
| E | R1, R2, R3 on the hosts | D, and the 0.8.0 tag |

A and B can be written at the same time. Each stays on its own branch until
0.8.0 is out. The writer of a piece does not approve it.

**Overlap with the MIT rewrite.** `facets.rs` and the solver are MIT. Small
changes are needed in two files that the rewrite will replace: `input.rs`
(reading gains per direction) and `cli.rs` (the new options). They stay as
thin calls into new MIT files. Whoever writes piece B has to stay out of the
gridder rewrite if they have read today's `wgridder.rs`; the author of this
note has read parts of it.

`docs/limits.md` will say that DD is an option, that it was tested on two
fields at most, and that fluxes in facets below half of the primary beam are
not calibrated.

## 10. Not in this version

Peeling, finding directions automatically, smooth gains over frequency (#98),
faster convergence (#88), facet fluxes against RACS (#99), and a comparison
with DDFacet and killMS (#396). Also no polarised facet images, no multi-scale
CLEAN with facets and no PSF per facet.

## 11. Question for Gijs

Is 1680041776 the second field for R3, with 1696659796 as the reserve
(section 8)?
