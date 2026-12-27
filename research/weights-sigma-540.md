<!-- SPDX-License-Identifier: MIT -->
# WEIGHT_SPECTRUM against SIGMA_SPECTRUM on MeerKAT data (issue #540, step 1)

Status: **source read and measured on synthetic archives 2026-12-27; the read on
real blocks has not run.** The rebuild step is not written: the issue asks for
the measurement first.

## 1. The relation, from the code that writes the columns

katdal 0.24, `ms_extra.populate_main_dict`, which `mvftoms.py` calls for every
row it writes, after any averaging and after any `--applycal`:

    WEIGHT_SPECTRUM = w
    SIGMA_SPECTRUM  = w ** -0.5
    WEIGHT          = mean over channels of w
    SIGMA           = WEIGHT ** -0.5

So SIGMA_SPECTRUM is not a second measurement. It is a copy of the weights, and
1/SIGMA_SPECTRUM^2 gives them back to float32 rounding, per channel and per
baseline. `snel ingest` writes the same (0 for the sigma of a zero weight when
it averages, infinity otherwise; both give weight 0 back).

SIGMA alone does not: it holds the channel mean. On UHF block 1752418159 the
weights within one row differ by up to 6e7 (`calwt-l0-48.md` section 1).

## 2. Measured on synthetic archives

`results/weights-sigma-540/measure540.py` on MSs made by SARAO's own
`mvftoms.py` 0.24 and by `snel ingest`, from `meerkat.write_synthetic_mvf`
archives, L and UHF, five ways: plain, averaged to 32 s and 4 channels,
`--applycal l1`, `snel ingest`, `snel ingest --chanbin 4`.

r = WEIGHT_SPECTRUM x SIGMA_SPECTRUM^2 lies within 2.1e-7 of 1 on every usable
cell of all ten, and no channel, baseline or field is off by 1e-6. The 280
cells of each `--applycal` MS with neither a weight nor a finite sigma are the
channel whose bandpass is invalid.

## 3. The 76 and 80 of the issue

Not known, and not explained by the relation: within one MS written by katdal,
r is 1. The two numbers come from two MSs, 1/SIGMA_SPECTRUM^2 of the old one
(about 80) and WEIGHT_SPECTRUM of one fetched again (about 76), and the report
does not say which cells, averaging or flags each summary covers. It would take
the old MS to settle. What can be checked is whether r = 1 inside the one
fetched again, which is on nash.

## 4. What the real read must show (frozen 2026-12-27)

Part D of [real-data-checks.md](real-data-checks.md), on at least one L-band and
one UHF block whose weights nothing has rewritten:

- **R1:** at least 99.99 % of usable cells within 1e-6 of r = 1, and every
  channel and baseline within 1e-5. Then the step is written, with the measured
  error in its help text, refusing an MS without SIGMA_SPECTRUM.
- **R2:** otherwise the cells that differ are explained first. No step before.

A limit to state in either case: the step can only undo a tool that changed
WEIGHT_SPECTRUM and left SIGMA_SPECTRUM alone (`apply.reweight` and `calwt` of
rang-core 0.6.0 and earlier do). CASA's `initweights` and `statwt` can remove or
rewrite SIGMA_SPECTRUM, and then nothing is left to rebuild from.
