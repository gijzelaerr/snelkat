# Does a reference from the background nearby help a light curve? (#228)

Issue #228 (gijzelaerr/snelkat). Written 2026-12-27.

**Status: a gain on the development data (section 11); the held-out data are not read, nothing is built.**
The plan was committed before the script that measures it. Later changes are dated amendments in section 8, and are marked post hoc when they could have
seen a result.

## 1. The question

`snel lightcurve` reads the residual (data minus model) at a position. On a real track that
residual has a mean of its own there, which goes into the light curve as an offset
([ts-p2.md](ts-p2.md) 10.3). #228 proposes to subtract the mean of control positions nearby. Does that
make the offset smaller on real data, at a cost in noise worth paying?

- The offsets in the issue (-0.23 to -0.81 of the snapshot noise, limit 0.141) were read with the
  MS's weights. Unit weights are the default since TS-P4. With them the one other layout read gave
  +0.11, +0.11, -0.06, -0.16 and +0.01 ([ts-p3.md](ts-p3.md) 9.5). So there may be little left to correct.
- The answer depends on what the residual is made of. Calculated from the uv coverage alone, not measured
  ([beam.txt](results/background-228/beam.txt)): controls at 60" leave 0.90 of an offset that comes
  from errors with a flat spectrum over uv, and 0.18 to 0.37 of one that comes from extended flux. A
  simulation gives back the background put into it, so it tests the script and not the question.

**No product code is written unless both real data sets below pass.** No gain closes #228 as null.

## 2. The reference, corrected for the source's own flux

The controls hold part of the source's flux, through the beam of the track. For a source with flux
S(k) in integration k, on a background b common to it and its controls:

    f(k) = S(k) + b,    c(k) = L(k) S(k) + b

with f the reading at the position, c the mean over the controls, and L the mean of the beam at the
controls. L is computed from the UVW, flags and unit weights used. The issue's f - c gives
(1 - L) S, which is 19 % low for controls at 30" and 4 % at 60" in that calculation. Two estimates:

- **per integration (I):** S(k) = (f(k) - c(k)) / (1 - L(k)). It follows a background that varies in time and adds
  the noise of the controls.
- **per track (T):** S(k) = f(k) - b, with b = (mean c - L f̄) / (1 - L), means over the track (f̄ is the mean of f).
  It removes a constant background and adds almost no noise per integration.

The beam is taken at the offset from the phase centre. Its w term is ignored: at 0.3 deg and 30" that is a
phase of about 0.03 turns on the longest baselines, and further out L is close to 0.

## 3. What is measured

- **Rings.** 8 controls equally spaced on a circle, in units of r½, the radius where the beam of the
  track averaged over angle falls to one half: **1.25, 2.5, 5, 10 and 25 r½** (about 15", 30", 60",
  120" and 300" at L band). r½ makes a ring chosen at one band mean the same at another.
- **Positions.** 100, drawn uniformly from the disc within 0.3 deg of the phase centre, seed 20262281 on the
  development data and 20262282 on the held-out data.
- **Empty.** A position or control is empty when the final deep image of the field stays below 5 robust sigma, in absolute
  value, within r½ of it. A position must be empty, and each of its rings must have at least 5 empty controls;
  otherwise it is drawn again. Controls that are not empty are left out, as a product would.
- **Reading.** The light curve's own DFT, Stokes I, unit weights, CORRECTED_DATA minus the model that matches it
  (MODEL_DATA of the final image), for the first 450 integrations of the target. No source is injected: TS-P3
  showed that an injected source comes back within 1.6e-8 of the noise.
- **Per position p.** m = mean of f; s = 1.4826 x MAD of f over time; limit = 3 s / sqrt(N) (0.141 s at 450). This s
  stands in for the snapshot image's noise in TS-P2's limit. The same for each ring and estimate.

Over the positions, for each of the 10 combinations of ring and estimate:

| Name | Meaning |
| --- | --- |
| E0, E | rms over the positions of the mean, before and after the reference |
| gain ratio | E / E0, with the 97.5 % point of 10,000 bootstrap draws of the positions (seed 228) |
| out0, out | share of positions whose mean is outside its limit, before and after (the limit of f both times) |
| noise ratio | median over the positions of s after / s before |

## 4. The rule

1. **Nothing to correct:** if out0 is below 0.05, #228 closes as null.
2. A combination **counts as a gain** when all four hold: gain ratio <= 0.70; its 97.5 % point <= 0.85;
   out <= 0.5 x out0; noise ratio <= 1.10.
3. If none counts, #228 closes as **null**, without reading the held-out data.
4. Otherwise the ring with the smallest E among those that count is taken. If both estimates count for it, T is taken
   unless the noise ratio of I is <= 0.95.
5. That one combination is read once on the held-out data, with rules 1 and 2 unchanged. If it counts there,
   it is built as an option of `snel lightcurve`, off by default. If not, #228 closes as null.

The 0.70 is a choice: less than a 30 % smaller offset would not justify an option that users must
understand. It is not derived from data.

**Void, not null:** fewer than 450 integrations; more than 10 % of them without data; a model that the run
directory shows to be stale; 100 positions not found in 100,000 draws; a run stopped by the memory limit. A void run is
repeated after its cause is fixed, with the same seed.

Also reported, not used by the rule: E when each position takes the reference of another position (the next in the
list), which shows what an unrelated reference does; the rms offsets in Jy; L per ring; r½.

## 5. Data

- **Development:** one self-calibrated MeerKAT target track already on nash, chosen by glacier on what is
  there (UHF R0s, block 1752418159, or ESO 137-006). It is named in section 8 before it is read.
- **Held out, read once:** block 1752217944 (ACJ0343M3917, L band), only target scans that no run has used: 7, 11, 41 and
  46 ([caracal-compare-430.md](caracal-compare-430.md), amendment 5). Two of them are needed for 450 integrations of 4 s.
  The scans in the converted copy were read by #430's runs. If the copy holds none of the four, whether other scans can
  serve is decided in a dated amendment before any reading.

## 6. Simulations, for the script only

Three runs of [simulate.py](results/background-228/simulate.py) on TS-P1's noise simulation (64 antennas, 64 channels, 450
integrations of 8 s, exact model). Expected before running:

| Set | Put in | Expected |
| --- | --- | --- |
| S1 | nothing but noise | rule 1: out0 below 0.05 |
| S2 | extended flux that the model lacks: 300 Gaussians of 180" FWHM | the ring at 2.5 r½ counts, with a gain ratio <= 0.40 |
| S3 | constant gain errors per antenna on the modelled sky | no gain at 10 and 25 r½: gain ratio between 0.85 and 1.20 |

In S2 and S3 the size is set so that E0 is about half the noise of one integration. A unit test puts a variable source on a
constant background and asks for S(k) back within 1e-3 of its flux, for both estimates, and for the script's f to equal
`snel lightcurve`'s.

If a set does not do as expected, the script is not used on real data until the cause is known.

## 7. The run

[measure.py](results/background-228/measure.py) opens the MS for reading only and writes one JSON and one NPZ outside
it. It runs on **one shared slot with 8 GB**, both set in the script as well (one thread; the process is stopped above the memory limit).
Estimated from the kernel's speed in the cloud container (0.6e9 samples a second on one thread, not a speed claim): about
2 hours for 4,100 points, 450 integrations, 2,016 baselines and 1,024 channels, plus reading.

## 8. Amendments

**A1 (2026-12-27, before the script was written and before any reading).** The coordinator named the data, from metadata only.

- **Development:** `~/rang-data/outputs/20261222-batch/eso137-l/defaults/eso137-lband-B.ms` on nash, field ESO137-001, L band, 512
  channels, exactly 450 target integrations. It is the field of TS-P2 and TS-P3 and probably the same scan, so its offsets
  at 12 positions have been read before; that does not matter for development data. The field holds bright extended radio
  galaxies, which may favour a background reference. A gain here therefore says little about other fields, and rule 5 stands.
- **The model.** That chain ended in selfcal, whose final image writes no MODEL_DATA, so the column does not match the data
  and rule "void" would apply. The script predicts the final image's model in memory instead (`core_model.ModelRows`, as
  `gemclean -predict` would write it). The MS stays untouched.
- **Held out:** the copy of block 1752217944 numbers its 19 scans 1 to 19. Its target scans 7, 9 and 14 (375 integrations each)
  are the archive's scans 19, 23 and 33: the selection of #430's amendment 5 in order, and its scan 11 is the archive's
  27, J0408-6545. So they are the scans that #430 and the -fast-subminor runs imaged. Section 5 asked for scans that no run had
  used. **This is relaxed:** scans **7 and 9** of the copy are read. They are held out for this question only: no light curve,
  no residual offset and no background was read from them, and no choice in this plan rests on them. Those runs compared
  images, fluxes and timings. The self-calibrated copies were deleted, so the chain has to run again first, and only if
  the development data show a gain.

**Note (2026-12-30, a metadata read of the held-out block).** For #752's new dish table, glacier checked on nash that
all 64 rows of block 1752217944's ANTENNA subtable are real dishes. Besides the ANTENNA and OBSERVATION subtables, it ran
one TaQL `select distinct` on the main table's **ANTENNA1 and ANTENNA2** columns over every row, so the rows of held-out
scans 7 and 9 were included. Result: all 64 antenna indices occur. Only those two index columns were read; no
visibilities, flags, weights, UVW, times or results, and nothing from them enters this plan. Which antennas appear says
nothing about the light curves, residual offsets or backgrounds the scans are held out for. Later checks for #752 read
the subtables only.

**A2 (2026-12-27, post hoc, after the simulations, before any reading of real data).** S3 missed its expected range at 10 r½ (0.83, expected
0.85 to 1.20). Section 9 has the cause: the expectation was wrong, not the script. No rule, ring or limit changes. What
does change is the reading of a gain: it does not say that flux is missing from the model, because constant gain errors
give one as well.

The model predicted in memory uses the gridder at 1e-6, where gemclean writes its column at 1e-4. On a small simulation the
offsets differ by at most 1.2e-6 Jy between the two; at 1e-4 the prediction is the column, bit for bit.

## 9. Results of the simulations

2026-12-27, cloud container, `measure.py` with seed 20262281; r½ = 8.5", 100 positions, 4,100 points. The full tables are in
[S1.json](results/background-228/S1.json), [S2.json](results/background-228/S2.json) and
[S3.json](results/background-228/S3.json).

| Set | out0 | gain ratio T at 1.25, 2.5, 5, 10, 25 r½ | Verdict | As expected |
| --- | --- | --- | --- | --- |
| S1, noise | 0.00 | 1.33, 1.10, 1.10, 1.16, 1.09 | null: nothing to correct | yes |
| S2, extended flux | 0.70 | 0.09, 0.08, 0.13, 0.33, 0.97 | gain, T at 2.5 r½ | yes |
| S3, gain errors | 0.61 | 0.26, 0.29, 0.43, 0.83, 1.05 | gain, T at 1.25 r½ | **no**: 0.83 at 10 r½ is below 0.85 |

The noise ratio of I is 1.34 to 1.37 at 1.25 r½ and 1.19 to 1.21 at 2.5 r½, so there I never counts by the limit of 1.10; T keeps the
noise. The reference of another position gives 1.04 to 1.44 times the offset in all sets, so the gain is local.

**Why S3 missed.** First guess: the extended sources of the simulated sky (20" to 120"). Wrong: with its point sources alone the ratio
at 10 r½ is 0.83, 0.89 and 0.83 for three draws of the antenna errors ([s3_cause.txt](results/background-228/s3_cause.txt),
1,500 positions, no noise). The cause is that the errors are constant in time. Their visibilities add up where
the uv coverage is dense, at short spacings, while noise adds up as its root. Half of the power of the offsets lies within 570
wavelengths, so offsets are still partly shared 85" away. The uv spectrum alone, without any position or light curve,
predicts 0.75 at 10 r½ and 1.01 at 25 r½; with a random sign per row, which breaks the constancy and nothing else, half of the
power lies within 1,470 wavelengths and the ratio at 10 r½ is 0.99
([s3_power.txt](results/background-228/s3_power.txt)). The expected range had assumed that errors spread as noise does.

A run took 8 minutes on one thread at 64 channels, with 0.14 GB of memory, so 512 channels are about an hour plus the model's
prediction. That is an estimate from the cloud container, not a speed claim.

## 10. The command for the development data

`FINAL` is the final image's name in that run, `.../selfcal/ESO137-001/final/image`; `M` is its `-channels-out`, from the
command line in `final/gemclean.log`. First with `--check`, which reads the inputs and prints the memory of the prediction
but no visibility:

```sh
python research/results/background-228/measure.py ~/rang-data/outputs/20261222-batch/eso137-l/defaults/eso137-lband-B.ms \
    --field ESO137-001 --image FINAL-MFS-image.fits --model FINAL --channels-out M \
    --seed 20262281 --out OUT/check --check
```

Then the same with `--out OUT/dev` and without `--check`. Exit status 0 is a verdict, 2 is void. `OUT/dev/result.json` and
`curves.npz` hold everything; nothing is written into the MS.

## 11. The development data (2026-12-27)

nash, one shared slot, 5,655 s, 4.8 GB; all 450 integrations hold data, r½ = 8.8", the noise of one integration (s) is 0.414 mJy
([dev-eso137.json](results/background-228/dev-eso137.json)). Before the reference the rms offset is 0.117 mJy and 57 % of the
positions are outside their limit, so rule 1 does not close the issue.

| Ring, r½ | Gain ratio T (97.5 % point) | Outside, T | Noise ratio I | Counts |
| --- | --- | --- | --- | --- |
| 1.25 | 0.18 (0.21) | 0.01 | 0.52 | T and I |
| 2.5 | 0.34 (0.40) | 0.19 | 0.68 | T and I |
| 5 | 0.55 (0.62) | 0.39 | 0.82 | no: outside |
| 10 | 0.79 (0.87) | 0.53 | 0.95 | no |
| 25 | 0.91 (1.00) | 0.61 | 1.04 | no |

The gain ratio of I equals that of T within 0.002. Another position's reference makes the offsets 1.09 to 1.40 times larger.

**Verdict by section 4: a gain.** 1.25 r½ has the smallest E, and I is taken because its noise ratio is below 0.95. That
one combination is what the held-out reading would test. The held-out data have not been read and nothing is built.

**What the gain is made of (post hoc, decides nothing;** [dev_time.txt](results/background-228/dev_time.txt)**).** The caveat of A2
was that antenna gain errors that are constant in time give a gain too. They do not explain this one by themselves:

- Constant errors leave the noise ratio of I at 1.34 (S3). Here it is 0.52: most of the scatter in time is shared with the ring.
- The residual is correlated in time, 0.67 from one integration to the next and 0.34 over 4 minutes; in S3 it is 0.08 and 0.04.
- The rms of the means over half the track is 1.8 times that over the whole track, and the two halves are anticorrelated (-0.45;
  +0.95 in S2, +0.47 in S3). So the offset is mostly what is left of something that changes over minutes. The
  anticorrelation may be partly made by the selection: positions are empty in an image of the same track.

So it is a smooth background that varies over minutes. **Its cause is not known.** Gain errors that vary in time, on the field's
bright extended galaxies, and a changing uv coverage on flux that the model lacks would both look like this, and these data do not
separate them. The reference hides the background; it does not repair it. A lower limit on uv distance might do
the same more simply. That has not been tested.

One field that A1 already called favourable, with bright extended galaxies, says little about others.
