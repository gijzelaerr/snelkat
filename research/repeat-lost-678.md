# Repeating the major cycles that fit the beam error (issue #678)

2026-12-26, cloud. Simulated data measured here. The real-data runs of section 4
(nash, 2026-12-27) are read at its end: **B failed, C passed, A was not run**. So
`-repeat-lost-cycles` stays **off** by default.

## 1. Cause

The minor loop subtracts the PSF of the phase centre for every component. With
w-gridding, the PSF of a source away from the centre has other far sidelobes.
The error of one component is small, but a cycle adds it up over everything it
cleans. A deep cycle on the strong sidelobes of a snapshot then cleans the
error itself. The major cycle after it is exact, so the damage shows in the
misfit: the cycle lowers it by less than its own steps predicted. The share it
lost is `gap / |dq_predicted|` (`lost_share` in the report). Above a limit
gemclean warns: 10 %, or 6 % with both the fast sub-minor loops
(`-fast-subminor`, the default for Högbom loops with `-mgain`) and an automatic
mask. The 10 % comes from 155 simulated images without them (31 of 31 bad ones
found, 19 false alarms in 124 good ones).

**Why the masked fast loops have their own limit.** They became the default
after the 10 % was chosen, and with it two of 14 masked images were no longer
caught. On the same data a fast loop takes fewer components in a cycle (158
against 205 in case 16, 130 against 172 in case 1004), so it cleans less of the
beam error and the share is about 0.6 of that of the full search (median of the
19 snapshots where the full search lost over 3 %). The flux error is nearly the
same. The mask budget of 12 has no part in it: 2 gives the same figures in both
cases. All runs below are with the option off; an image is bad when one of the
three brightest sources is over 5 % off in the model.

| fast loops, snapshots | bad | found at 6 % | at 10 % | false alarms at 6 % | at 10 % |
|---|---|---|---|---|---|
| masked, mgain 0.9, the 52 known | 10 | 9 | 7 | 4 of 42 | 1 of 42 |
| masked, 48 new | 15 | 15 | 14 | 7 of 33 | 3 of 33 |
| 2 joined channels, masked, 33 of these | 2 | 2 | 2 | 6 of 31 | 3 of 31 |
| no mask, mgain 0.9, all 100 | 31 | 31 | 31 | 27 of 69 | 12 of 69 |

Without a mask a fast loop cleans deep enough to show the error, and 6 % would
only add false alarms, so 10 % stays there. It also stays for a run with only a
FITS mask, which was not measured, and for multiscale. The joined rows hold
only two bad images; they follow the masked limit because the loop is the same.

The 6 % was fixed after the first row and before the 48 new snapshots were
simulated. A false alarm costs a repeat, and the repeated cycle is right too,
only shallower; "How many cycles a repeat needs" below measures what that
costs. With 6 % and the option on, 65 masked
snapshots (the 48 new ones and 17 of the known) were run. All 24 bad images
that it finds come back, the brightest source within 2.2 %. What is left:

- *Case 12* is missed. Its brightest two sources are 4 and 5 % too bright at a
  lost share of 0.4 %, so neither limit finds it. The cause is not known.
- *Case 3022*: the third source stays 8 % low after the repeat (25 % without).

Without a mask, 10 % finds every bad image, but the repeat at 10 % does not
cure each one fully. On the 31 bad ones the brightest source ends within 2 % in
26 and 2.0 to 5.9 % low in five (cases 23, 37, 1010, 3016 and 3019). Cases 24
and 3022 keep a third source 6 and 10 % low. The five have kept cycles that
lost 7 to 10 %. A lower limit may cure more of them at more repeats; that was
not tested. In nine of the 31 (18, 24, 3015, 3021, 3024, 3041, 3046, 3047, 3048) a
cycle over the limit came when fewer than 8 were left and was kept, with the
warning; it lost 10 to 38 %, and the brightest source moved by at most 0.2 %
against the build that repeated it.
The 31 runs took 0.41 of the wall time of those without the option,
because the latter often run on to the component limit.

**Without a mask, 22 of the 31 bad images end on `-nmiter` 20.** Taking cycles back
costs cycles, and some of these end with a higher misfit than without the option.
Error: the largest of the three brightest sources in the restored image.
Residual rms in mJy/beam over the whole image. Final build; off, on:

| case | stop, off | error off, % | on, % | rms off | rms on | rms ratio | misfit ratio |
|---|---|---|---|---|---|---|---|
| 17 | Components | 10.8 | 0.4 | 8.07 | 0.234 | 0.03 | 0.01 |
| 18 | MajorCycles | 8.6 | 1.9 | 0.0465 | 0.11 | 2.37 | 1.05 |
| 19 | Components | 85.7 | 2.2 | 241 | 0.96 | 0.00 | 0.00 |
| 22 | Components | 67.9 | 1.5 | 73 | 0.47 | 0.01 | 0.00 |
| 23 | Components | 5.7 | 3.0 | 0.459 | 0.177 | 0.39 | 0.89 |
| 24 | Components | 430.8 | 4.2 | 289 | 0.159 | 0.00 | 0.00 |
| 3012 | Components | 6.8 | 0.4 | 17.1 | 0.183 | 0.01 | 0.01 |
| 3014 | MajorCycles | 3.8 | 1.6 | 0.385 | 0.39 | 1.01 | 1.00 |
| 3015 | Components | 37.3 | 0.7 | 32 | 0.202 | 0.01 | 0.00 |
| 3016 | Threshold | 17.5 | 2.8 | 0.468 | 0.496 | 1.06 | 1.09 |
| 3020 | MajorCycles | 12.3 | 0.6 | 0.154 | 0.317 | 2.06 | 1.23 |
| 3021 | Components | 15.6 | 0.3 | 6.14 | 0.213 | 0.03 | 0.06 |
| 3022 | Components | 90.4 | 9.3 | 31 | 0.314 | 0.01 | 0.00 |
| 3023 | Components | 8.9 | 0.9 | 0.775 | 0.293 | 0.38 | 0.66 |
| 3024 | Components | 16.5 | 3.2 | 2.9 | 0.143 | 0.05 | 0.11 |
| 3036 | Components | 7.4 | 0.5 | 9.11 | 0.184 | 0.02 | 0.03 |
| 3041 | Components | 8.8 | 1.6 | 0.0645 | 0.111 | 1.71 | 1.15 |
| 3042 | Components | 46.8 | 0.7 | 14.1 | 0.128 | 0.01 | 0.01 |
| 3045 | Components | 27.5 | 0.2 | 4.61 | 0.224 | 0.05 | 0.10 |
| 3046 | Components | 71.8 | 0.9 | 103 | 0.347 | 0.00 | 0.00 |
| 3047 | Components | 10.1 | 1.1 | 0.38 | 0.207 | 0.54 | 1.05 |
| 3048 | Components | 15.9 | 4.5 | 0.466 | 0.0649 | 0.14 | 0.85 |

The bright sources are closer to the truth in all 22. The rms is lower in 17,
where most `off` images had run on to the component limit, and higher in five: 1.01 (3014),
1.06 (3016), 1.7 (3041), 2.1 (3020) and 2.4 times (18). In the last three `on`
is cleaned less deeply, while `off` has a source 9 to 12 % wrong. With `-nmiter 40`
the ratio is 0.94 for case 3020, 1.6 for case 18 and still 1.8 for case 3041, and all
three still end on `-nmiter`: more cycles do not always make up for it. So
these three have better bright sources and a noisier residual, and the run says
in a warning that it can be cleaned less deeply.

**How many cycles a repeat needs.** A cycle that is taken back counts for
`-nmiter`, and the shallower ones after it need more cycles for the same depth.
Fast loops, `-mgain 0.9`; the table gives the residual rms with the option over
that without it, when every cycle over the limit is taken back:

| `-nmiter` | with a mask, 7 false alarms | with a mask, 7 bad | no mask, 8 images |
|---|---|---|---|
| 1 | 1.0 to 5.6 | 2.7 to 5.1 | |
| 2 | 4.5 to 8.2 | 1.9 to 5.9 | 1.6 to 5.7 |
| 3 | 1.8 to 5.5 | 1.0 to 2.8 | |
| 4 | 1.0 to 1.3 | 0.8 to 1.1 | 1.7 to 2.5 |
| 5 | 0.8 to 1.0 | 0.8 to 0.9 | |
| 6 | | | 1.2 to 2.5 |
| 8 | | | 1.0 to 2.7 |
| 10 | | | 0.9 to 2.9 |
| 14 | | | 0.8 to 2.3 |

At `-nmiter 1` the only cycle was taken back and the model was empty. Without a
mask no `-nmiter` up to 14 is enough, because a cycle taken back late leaves
too few whatever the total is. So the rule counts the cycles that are left. On
the 8 images at `-nmiter 10`:

| taken back while at least ... are left | 1 | 4 | 6 or 8 | 12 (never, here) |
|---|---|---|---|---|
| largest rms ratio | 2.06 | 1.41 | 1.14 | 1 |
| largest error of the three brightest (9.0 % without) | 3.8 % | 3.8 % | 4.2 % | 9.0 % |

At `-nmiter 12`, 6 gives 1.22 and 8 or 10 give 1.07, so 8 was fixed. A limit on
`-nmiter` alone would act as the first column. At the default of 20 the values
from 1 to 8 give the same images, with a largest ratio of 1.24. The default route
gains at `-nmiter 10` too: on 7 images the error falls from 4.4 to 22 % to at most
2.8 %, and the rms to 0.27 to 0.89 of that without.

Then 16 snapshots that had no part in the choice:

| fast loops | `-nmiter` | repeated | error of the three brightest, off | on | rms ratio |
|---|---|---|---|---|---|
| with a mask | 9, 10 | 14 of 16 | 0.7 to 10.9 % | 0.7 to 2.9 % | 0.42 to 0.94 |
| with a mask | 14 | 14 of 16 | 0.7 to 10.9 % | 0.3 to 2.6 % | 0.33 to 0.94 |
| no mask | 9 | 9 of 16 | 6.1 to 46.8 % | 0.4 to 16.7 % | 0.01 to 1.00 |
| no mask | 10 | 15 of 16 | 2.3 to 46.8 % | 0.5 to 6.0 % | 0.01 to 1.39 |

The images without a repeat are the same as with the option off. In 65 of the
66 runs with a repeat the bright sources are as close to the
truth or closer. The exception is case 3048 at `-nmiter 9`, 16.7 % against 15.9 %: its last
cycle raised the misfit, so the run ends as `Diverged` with the model before
it. The largest rms ratio, 1.39 (case 3018), is higher than the 1.14 of the
snapshots that fixed the rule; its three sources go from 2.5 to 0.6 % off. The very
low ratios are images that run to the component limit without the option.

The price of the rule is that with a mask it leaves images uncured at
`-nmiter` 5 to 8, where a repeat would pay; the warning stays.

## 2. Rule

First: with `-nmiter` 8 or less the option does nothing (`Repeats::new` turns
all of it off). No cycle is taken back, no runaway loop is cut off, no copies are
held or counted by `-memory-limit`, and the images, the run's report and its warnings are
those of the option off. The warning of a lost cycle adds that the option
needs `-nmiter` 9. The code asks one function for this, `gemclean::repeats_lost`.

With 9 or more, when a major cycle loses more than its limit (section 1):

1. everything the cycle changed goes back: model, residual, masks, scale state,
   the forcing fraction, the measured stale level and the run's counts;
2. the cycle runs again, at most half as deep (depth: the part of its first
   peak that a cycle cleans away) and with at most half the components;
3. this repeats up to 8 times. If the last try still lowers the misfit it is
   kept, with the warning. If not, the run ends as `Diverged` with the model of
   the last good cycle.

The depth limit stays for the next cycles. After a cycle that lost less than a
quarter of the limit it moves halfway back to the depth that failed last. Going
straight back failed again at every second cycle (10 of 20 on one snapshot).
The component limit doubles with each cycle that is kept. It is needed because
a peak that does not fall has no depth to halve: on fields of 3 to 8.5° in a
tiny array the same cycle was repeated unchanged. A minor loop whose peak
passes four times its first value is cut off and counted as lost.

A cycle that is taken back counts for `-nmiter`. One that lowered the misfit is
taken back only while at least 8 cycles are left (section 1), and is kept with
the warning when fewer are. One that raised the misfit is never kept, so it is
repeated while any cycle is left, and as the last one it ends the run with the
model before it. A cycle whose minor loop ran away counts as one that raised the
misfit, also when its misfit fell. The warning says which of the two it was,
and whether it was repeated at all.

If no cycle that cleaned anything is good, the first included, the run adds no
component: every try made the fit worse or ran away, so there is nothing right to
give. The model is then empty, or the `-start-model` that was given. With `-nmiter 9`
that is up to nine tries: a try of one component ends them sooner, and otherwise the
shallowest can still hold more than one. A cycle that found nothing to clean
may be kept before it, for example when `-abs-auto-mask` is above the first
peak. The run ends as `Diverged`, never as `Threshold` or `MajorCycles`, and
the warning says that nothing was cleaned. The exit status is 0, as for every
diverged run (#681). No simulated snapshot did this; a unit test forces it.

A run that ends on `-nmiter` with a cycle taken back warns that the image can be cleaned less
deeply, and that a larger `-nmiter` can help.

`-auto-mask-nmiter` limits the
*complete* cycles inside the mask. A cycle is complete when it began inside the
finished mask and an ordinary rule ended it: peak fraction, threshold, or the
run's budget of components or loops. That holds too when a limit of the repeat
was met at the same step. Not complete are a cycle that only such a limit
ended, a cycle that was taken back, and the cycle that finished the mask,
whether its continued loop was cut or not. A cycle that a limit cut short never
ends the run. The component limit covers the whole cycle, with the loop that
continues in the mask. The rule works in the plain, fast, joined and multiscale
loops. It holds a second copy of the residuals, plus the models in multiscale,
and a second set of the automatic masks. `-memory-limit` counts them for
multiscale with several channels. Its other estimate, one image without a mask,
holds nothing more with the option. For joined channels without multiscale and
for masked single images there is no estimate, as before.

How a cycle can end, and what happens when a limit of the repeat (depth or
components) is met at the same step. "Högbom" is the plain and the joined
loop, each with and without the fast one; "multiscale" has one or several
channels.

| ending | Högbom | multiscale | together with a limit |
|---|---|---|---|
| peak fraction | before the limits | `LoopState::ended` | complete |
| measured stale level | before the limits | `LoopState::ended` | not applicable |
| certified level | before the limits | does not exist | not applicable |
| threshold | before the limits | `LoopState::ended` | complete |
| `-niter` | before the limits | `LoopState::ended` | complete |
| loop budget | does not exist | `LoopState::ended` | complete |
| misfit fraction | after each component | does not exist | not applicable |
| no candidate left | before the limits | found by starting a loop | multiscale: the limit comes first, the next cycle finds it |
| no positive pixel (`-no-negative`) | does not exist | the same as no candidate | the same |
| divergence | before the limits | leaves the loop at once | the cycle is taken back, never complete |
| only a limit | last test | after `LoopState::ended` | cut short, not complete |

"Complete" matters only with `-auto-mask`, and that accepts only a peak
fraction or a threshold, in all six routes. The rows marked not applicable
therefore cannot meet it.

The number of cycles (`-nmiter`) and the time to stop are decided between
cycles, so a limit cannot meet them. In multiscale all ordinary endings of a
running loop are decided in one function, before the limits. Until 26 December
the loop budget was tested after them, so a cycle that had used its loops
did not count when its peak was also at the depth limit.

The loop budget is `max(8, floor(3 × retained_scales / 2))` for each stage of a
cycle: it starts again for the loop that continues in the mask. It counts
sub-minor loops that clean to the level in force, and that includes the depth
of a repeat. Such a loop is one where that level is strictly above
`peak × (1 − sub_minor_gain)`; at or below it the loop stops at its own gain and
is not counted. A loop that the component limit breaks off has not cleaned to
the level and is not counted either.

With the option the report has a `rejected` section: the cycles taken back, with
their components, resyncs, work and seconds. `cycles` and the run's counts hold
the kept cycles only; `seconds.total` is the whole wall time. Convolvers and
PSFs that multiscale built in such a cycle stay in its counts, because the next
cycles use them. `target_threshold` and the largest error of `-audit` cover
the cycles taken back too. Without the option the report is as it was.

## 3. Simulated results

MeerKAT snapshots with 1,500 sources and primary beam, one or four 1 MHz
channels, 8 s to 2 min, 2 threads in a 4-core container. They were chosen
because the default route fails on them. The rule was changed twice, after
case 34 and after a tiny array; cases 9, 25 and 35 had also run with its first
form. The others (15, 17, 19, 22, 24 and 37) ran only with the rule as it is now.
Ratio: model flux of the brightest source over the truth.

| case | band, field | route | off: ratio, worst lost share, stop | on: ratio, worst share kept, stop | taken back | wall off, on |
|---|---|---|---|---|---|---|
| 34 | L 1.5° | default | 0.733, 0.85, Threshold | 1.009, 0.08, Threshold | 1 of 14 | 33, 28 s |
| 34 | L 1.5° | fast | 0.677, 1.80, Components | 1.005, 0.08, Threshold | 2 of 16 | 96, 13 s |
| 34 | L 1.5° | mask, mgain 0.9 | 0.832, 0.56, Threshold | 1.014, 0.00, Threshold | 1 of 6 | 10, 10 s |
| 34 | L 1.5° | multiscale | 0.958, 0.65, CycleBudget | 0.981, 0.10, CycleBudget | 3 of 11 | 15, 53 s |
| 9 | UHF 1.5° | default | 0.895, 0.48, MajorCycles | 1.004, 0.07, Threshold | 1 of 17 | 27, 23 s |
| 9 | UHF 1.5° | fast | 1.045, 2.04, Components | 1.002, 0.09, Threshold | 2 of 18 | 95, 12 s |
| 35 | L 1.5° | default | 0.731, 0.61, MajorCycles | 1.002, 0.09, MajorCycles | 2 of 20 | 44, 51 s |
| 35 | L 1.5° | fast | 0.876, 1.91, Components | 1.001, 0.08, MajorCycles | 4 of 20 | 86, 18 s |
| 35 | L 1.5° | 2 channels joined | 0.697, 0.62, MajorCycles | 1.003, 0.10, MajorCycles | 1 of 20 | 119, 138 s |
| 37 | UHF 2.0° | default | 0.518, 0.61, Threshold † | 0.997, 0.05, Threshold | 1 of 12 | |
| 17 | L 2.0° | default | 0.642, 1.49, Components † | 1.003, 0.07, MajorCycles | 3 of 20 | |
| 15 | UHF 2.0° | default | 0.825, 0.46, MajorCycles † | 1.005, 0.10, MajorCycles | 2 of 20 | |
| 24 | L 2.8° | default | 1.038, 1.84, Components † | 0.999, 0.09, MajorCycles | 5 of 20 | |
| 22 | L 2.8° | default | 0.558, 1.70, Components † | 0.995, 0.08, MajorCycles | 3 of 20 | |
| 19 | UHF 2.8° | default | 0.844, 1.71, Components † | 0.994, 0.07, Threshold | 2 of 16 | |

† an earlier run at `-niter 15000`; the others have `-niter 60000`.

Every run below had a cycle over 10 % with the option off. "Cured" is: no kept
cycle over 10 %, and the brightest source within 2 % of the truth in the model.
The last column is the summed wall time, on over off, where both ran at the same
settings (number of cases).

| route | cured | a fainter source still over 5 % off | time |
|---|---|---|---|
| default | 20 of 20 | 22, 23, 24 | 0.88 (10) |
| mask, mgain 0.9 | 11 of 11 | 22, 24 | 1.10 (5) |
| first cycle 0.8 | 1 of 1 | 24 | |
| fast, mgain 0.95 | 3 of 3 | none | 0.15 (3); off runs away to 60,000 components |
| fast with mask | 2 of 2 | none | 1.24 (2) |
| 2 channels joined | 2 of 2 | none | 1.10 (2) |
| multiscale, mgain 0.9 | 2 of 2 | none | 3.1 (2) |
| multiscale with mask | 0 of 1 | none | 1.4 (1) |

The first three rows hold all 31 bad images of issue #678's 155 (one of the
three brightest sources over 5 % off): 19 default, 11 with a mask and 1 with a
first cycle of 0.8. All 31 are cured. Default case 25 is extra: its cycles are
over 10 % but its fluxes were within 5 %.
Joined multiscale was run on two snapshots, but neither goes wrong with the
option off, so that route has no cure case beyond the small-array test. The
extra time of the 2.0° and 2.8° cases is not known, because there is no off run at the
same settings.

**What is still off, and why.** Each case was run again on the same sky and noise
with every baseline's w set to 0, and with shallower cycles.

- *Multiscale with a mask, case 34* (model 0.953 with the option, 0.961 without).
  The restored peak is right, 0.998 both times. The model holds 1.05 times the
  flux in a box of 25 pixels instead of 11, so larger scales took part of it.
  With w at 0 the 11-pixel box gives 0.995, and with the w-term at mgain 0.8, 0.6 and
  0.3 it gives 0.997 to 1.007. So the w-term causes it, in cycles that lose up to
  7 %: the 10 % limit does not see this part. It moves flux between scales in the
  model and does not change the restored peak here. One case only.
- *Faint sources at 2.8°* (cases 22 and 24; signal-to-noise 27 and 60). Mostly not the
  w-term. CLEAN stops at 3 sigma and leaves the rest in the residual. With w at
  0, case 24's source is lower still (0.81 against 0.94), and its restored
  peak is 0.99 to 1.00 in every run. Case 22's gives 0.83 in the model with the w-term, 0.91
  without it and 0.79 at mgain 0.3; cleaning to 1 sigma lifts it to 0.92. Its restored
  peak is 0.94, 1.7 sigma low. Whether that rest is more than noise is not known.
- *Case 23*, fifth source, 7 % low at signal-to-noise 42 in the model: the
  same size as the 3 sigma stop, not checked further.

- With a mask at 5 sigma and mgain 0.9, cases 37, 17, 22, 24 and 19 went from
  0.90, 0.91, 0.66, -0.17 and 0.58 to 1.00, 1.01, 0.99, 1.00 and 1.00.
- Runs often reach the default of 20 major cycles, where the cycles taken back
  count.
- The deep noiseless field of issue #681 with its original multiscale settings: off,
  the last cycle lost 1.31 and Q/Q0 ended at 2.5e-3; on, 4 of 19 cycles are taken
  back and Q/Q0 ends at 4.2e-5, in 658 s against 288 s.
- Option off: FITS data byte-identical to main in 7 runs (Högbom, masked, fast,
  multiscale, 2 channels, joined). In 14 runs over the routes, with memory and
  cycle limits, the report (seconds and memory aside), the mask file and stderr
  are the same as those of the build without the option.
- All of the runs above were made again after a review changed what a cycle taken
  back restores and when a repeat may end the run: the fluxes, stops, cycles and
  components were the same in all 49. The 23 masked and multiscale runs were
  made once more after the definition of a complete cycle in section 2, again
  with the same results.
- The tables above are from before the fast loops became the default. On main
  7acd5f63 with the limits of section 1 the 49 runs were made again. The 14 with
  a mask now take the fast loops, and the brightest source of each is within
  2 %. The other 35 gave the same figures.
- With the rule on the cycles left, all 49 runs and the 48 new masked snapshots were
  made again. The fluxes, components and repeats are the same in all but
  four without a mask: default cases 17, 18 and 24, and case 24 with a first cycle of 0.8.
  These now keep a late cycle that lost 10.1 to 16 %, with the warning, so they no longer
  meet "cured" above to the letter. None of their five sources moved by more than 0.5 %,
  and the misfit is 3 to 12 % lower.
- On the build with that rule, option off: images, masks and reports are the same as main's in
  18 kinds of run, apart from the new report keys and the warning.
- Option on, eleven images that are right today (UHF and L band, 8 s to 8 h, 2.0° and
  3.4°, one channel or 8 to 32), made on the final build. At the default route no cycle
  loses over 10 % (worst 0.095), none is taken back, and all five FITS arrays of
  each are byte-identical to the option off. With `-mgain 0.9 -auto-mask 5` the
  same holds for ten. The eleventh (UHF, 15 min, 32 channels, 2.0°) loses 0.17 and
  0.42 in its last two deep cycles, below 1 mJy, so either limit repeats it: 1 cycle taken
  back, worst share kept 0.002. Its five brightest sources do not change: each is within
  0.4 % of the option off in the model, and the restored peaks agree to 0.1 %. Two images
  ran at a time, so their times are not a speed test.
- The dev-smoke cut (real data, nash, 27 December; not used to choose a limit): its
  two cycles lose 0.570 and 0.643 with w-gridding, about 0 with `-no-wgridding`, and 0.273
  and 0.093 with `-mgain 0.5`. So nearly all of the loss there comes with
  w-gridding. Source: `nash:~/rang-data/outputs/20261227-ds678/lost.txt`.
- Not done: real data, Windows, more than 4 cores, memory at full size.

## 4. Nash runs that decide the default (frozen 2026-12-26, before any of them)

No image of real data has been made with the option. The default changes only if
A, B and C all pass. A failed or missing run counts as not passed. Use one
build of this commit; `off` and `on` differ only in `-repeat-lost-cycles`.

**A. Images that are right today.** The full-band images of the UHF R0s run and
the L-band R3 run, final `gemclean` command of each as recorded, with three
routes: as recorded; with `-fast-subminor -auto-mask-nmiter 12`; and with
`-multiscale`. Per route: `off` and `on`, three interleaved pairs for the
recorded route and one pair for the others.

- Where `off` reports `major_cycles_over_lost_share` 0, every FITS data array
  of `on` is byte-identical to `off`, and the median `on`/`off` wall ratio of
  the three pairs is at most 1.03.
- Where it is above 0, `on` must meet B's flux rule against its reference.
- Peak memory of `on` is at most that of `off` plus one float64 image per
  channel group and polarization (models included in multiscale) plus 5 %.

**B. Snapshots.** From the same two calibrated MeasurementSets, 12 cuts each: one
channel at 1/8, 3/8, 5/8 and 7/8 of the band (the nearest with under 50 % of
its rows flagged), at the first scan that starts after 1/6, 1/2 and 5/6 of the
track. A cut is that scan's first integration for the first and third time,
and its first 2 minutes for the second. Image 2 x 2 degrees, 3 arcsec pixels
in L band and 4 arcsec in UHF, briggs 0, `-auto-threshold 3 -niter 60000`.
Arms: the default route, `-fast-subminor -mgain 0.95`, and `-mgain 0.9
-auto-mask 5`; each `off` and `on`. The reference is the default route with
`-mgain 0.3 -nmiter 200`. A cut whose reference has a cycle over 10 % is
dropped and named.

- Flux rule: take the five brightest islands of the reference's restored image.
  Restored peak in `on` over that in the reference is within 3 %, or within
  three times the reference's residual rms, for each one.
- `on` is nowhere worse: the largest of the five errors is at most that of `off`
  plus the larger of 1 % and one residual rms.
- At least three `off` images must have a cycle over 10 %. With fewer, B has
  not tested the repeat and does not pass; more cuts need an amendment first.
- No `on` run ends as `Diverged`.

**C. Cost.** Over all of B, the summed wall time of `on` is at most 1.1 times
that of `off`. The major cycles taken back are reported per run.

Report per run: stop, cycles, cycles taken back, worst `lost_share`, wall, CPU,
peak memory, the five ratios. If A passes and B or C fails, the option stays
opt-in and the failing cases go to the issue.

### Amendment 1 (2026-12-26, before any run)

Glacier read the plan and found that it could not run as written. This changes
what is run, in which order, and when a cut counts. The pass limits of A, B and C
are as above.

**Data.** No calibrated MeasurementSet is left on nash, only the inputs of the
selfcal: UHF `K/target-flagged.ms` (R0s) and L band `R/target.ms` (R3). One
selfcal per band makes them again, with the configurations of arms R-1 (UHF,
`research/results/fast-subminor-depth/receipts/cfg-R.yaml`) and R-img (L,
`research/results/fast-subminor-r3/receipts/selfcal-R.yaml`). Build: the main
commit that this patch is rebased on, in the normal route (`-no-fast-subminor`
and an automatic mask budget of 2 in every image). "As recorded" in A therefore
means the final gemclean command of that arm on the new MS, not the archived
images byte for byte.

**Routes in A.** From that final command, with any `-fast-subminor`,
`-no-fast-subminor` and `-auto-mask-nmiter` taken out, then added:

| route | flags | pairs |
|---|---|---|
| normal | `-no-fast-subminor -auto-mask-nmiter 2` | 3 |
| fast | `-fast-subminor -auto-mask-nmiter 12` | 1 |
| multiscale | `-no-fast-subminor -auto-mask-nmiter 2 -multiscale` | 1 |

**Arms in B.** Every run has `-data-column CORRECTED_DATA -no-update-model-required`
and the options of B above. The default arm, the mask arm and the reference also
get `-no-fast-subminor`, so that the new default does not change them. Each cut
is written to its own small MS right after the selfcal, so B does not need the
large one.

**Cuts with few sources.** A cut with fewer than five islands above 10 times the
residual rms in the reference's restored image is dropped and named, also when
an `off` image of it has a cycle over 10 %. At least 12 of the 24 cuts must
remain, and at least 4 in each band. The three `off` images with a cycle over
10 % must come from the cuts that remain. Otherwise B is "not tested", which is
not a pass.

**Order.** One large MS on disk at a time.

1. UHF: selfcal, the 12 cuts, delete the large MS; the references and the `off`
   arms of B.
2. L band: selfcal, the 12 cuts; the references and the `off` arms of B.
3. Count. If B is "not tested", stop: the option stays off by default, and the
   shares and the dropped cuts are reported.
4. Otherwise L band A, then delete its MS; the UHF selfcal again and UHF A; the
   `on` arms of B. For C, the `off` arms of B are run again, alternating with the
   `on` arms, so that both see the same load; their images must match step 1's.

Estimate from glacier for the whole plan: 9 to 10 h alone on nash, about 5 h of it
for B, and 250 GB at peak. Steps 1 to 3 are a part of that.

### Amendment 2 (2026-12-27, before any run)

**The limit.** The fast sub-minor loops became the default after the 10 % was
chosen. In them, with an automatic mask, the same flux error shows as about 0.6 of the lost share, and
10 % missed bad masked images. The limit is now 6 % there and 10 %
elsewhere (section 1), for the warning and the repeat. Counts, masked: on the 52
known snapshots 6 % finds 9 of 10 bad ones with 4 false alarms in 42 (10 %: 7,
with 1); on 48 new ones, simulated after the 6 % was fixed, 15 of 15 with 7 false
alarms in 33 (10 %: 14, with 3).

**What it changes here.** Where the plan says "over 10 %", read "over the run's
limit", which the report gives as `lost_share_limit`. That is 6 % for the fast
route of A, if its command has an automatic mask, and for the arm added below. It
is 10 % for everything else: the unmasked fast arm of B, where 10 % found all 31
bad ones of 100 simulated snapshots, and the reference included.

**One arm more in B.** The mask arm has `-no-fast-subminor`, so the masked fast
route, for which the limit was changed and which users get by default, was not
in B. It is added: `-mgain 0.9 -auto-mask 5`, `off` and `on`, under the same
rules. The pass limits of A, B and C are as above.

### Amendment 3 (2026-12-27, before any run)

**The rule.** The build has the rule on the cycles left (sections 1 and 2): a
cycle that lowered the misfit is taken back only while at least 8 of `-nmiter`
are left, and with `-nmiter` 8 or less `on` cleans exactly as `off`.

**What it changes here.** B and C keep gemclean's default of 20, and the
reference 200. The two configurations of A set no `-nmiter`, so 20 holds there
too. Check it in each recorded final command before the run:

- *`-nmiter` of 9 or more:* run as recorded, and state the value with the row.
- *`-nmiter` of 8 or less:* the recorded row is still run and every FITS data
  array of `on` must be byte-identical to `off`, whatever `off` reports, because
  the option does nothing there. It is no test of the repeat, so the same command
  with `-nmiter 20` is added, three interleaved pairs, and is judged by A's
  rules, the median wall ratio of the three included. If either fails, A fails.

**What to report.** Per `on` run also: whether it ended on `-nmiter`, and the
residual rms of `on` and `off`. These are not gated.

The pass limits of A, B and C are as above.

### Amendment 4 (2026-12-27, before any run)

The harness of steps 1 to 3
([results/repeat-lost-678/nash](results/repeat-lost-678/nash/README.md)) showed
that the plan could not run as written, and left seven words open. This settles
both, before any snapshot of either field exists. The pass limits of A, B and C
and the counts for "tested" are as above.

**The three times.** "The first scan that starts after" a mark assumed many scans.
The UHF data are one scan of 30 minutes, so no scan starts after any mark. The L
data are three scans, and the last one starts before 5/6 of the track. A cut now
begins at the **first integration that begins at or after the mark**, whatever the
scan. Where the mark is in a gap that is the start of the next scan, as before.
B needs snapshots at three separate times, and nothing in it depends on the start
of a scan. By the archive's listing the L marks fall in scans 19, 23 and 33, so the
cuts now come from all three scans; the old rule would have taken only the last
two. The second time keeps its two minutes: the integrations of that scan that
begin less than 120 s after the first one. The scan must last at least that long
after the cut begins. By the listing it does in both bands (about 8 s to spare in
L). The harness checks this on the copy, before the selfcal, and stops otherwise.

**Held-out channels.** They are flagged before the selfcal, as in both recorded
arms, with the same script (`selfcal-caracal-65/prep.py`: channel c is flagged
where c mod 8 is 3, 4, 5 or 6). A rests on those two arms being right, and they
had these flags. The cuts of B avoid the channels by the 50 % rule.

**One build.** `3ad97fdc` for everything, the selfcals included. This replaces
amendment 1's "main commit that this patch is rebased on". Section 4 asked for one
build, and the selfcals do not use the option. The harness's own commit is
recorded beside it.

**Seven definitions**, for both bands and for every later step:

| switch | value | why |
|---|---|---|
| `--track` | `edges` | the track is the time in which data were taken, and does not depend on the integration length |
| `--scope` | `cut` | the 50 % rule is there so that the image has data; only the cut's own rows are imaged |
| `--flag` | `stokes-i` | gemclean gives Stokes I no weight when either parallel hand is flagged |
| `--grid` | `index` | the marks are then channels, not the edge between two |
| `--tie` | `lower` | arbitrary, and fixed here |
| `--rms` | `mad` | gemclean's own noise estimate (1.4826 MAD) for `-auto-threshold`; sources and sidelobes left in the residual hardly raise it, so they cannot loosen the flux rule |
| `--connectivity` | `8` | pixels that touch at a corner are one source; with 4, a narrow slanted beam could count as several of the five |

"Residual rms" in the flux rule and in "nowhere worse" is this `mad` too, of the
reference's residual, and the five brightest islands are those of the count. The
number is the one that gemclean wrote: `residual_mad_sigma` under `run` in the
image's report. It is there for every image of A and B, and in A's joined images it
is that of the integrated residual. It is not computed again: `snel.qa` averages
the two middle values where gemclean takes the upper one.

**A second reference.** A cut is dropped when its reference has a cycle over the
limit. A rehearsal of the harness on simulated data showed that this can drop
good references. All four snapshots of a simulated UHF field (2°, 30 s, one
channel) had one or more cycles over 10 % in the reference (worst 0.11 to 0.26).
In the two of them that were compared with the truth, the five brightest sources
were within 1 % at 3 arcsec. So were they in case 15 of section 3, dropped for one
cycle at 0.115. With `-mgain 0.15` all five references stay under the limit (worst
0.06 to 0.10), with those sources within 1.1 % of the truth. Six other
cases of up to 2° pass with 0.3. One, a 2° L field, has eight cycles over it
and ends on `-niter`; it was not tried with 0.15.

So a cut whose reference (`-mgain 0.3`) has a cycle over the limit is imaged once
more with `-mgain 0.15`, all else the same, and that image is then its reference.
The cut is dropped only if that one has a cycle over the limit too. This is
decided on the references alone. Without it B could end as "not tested" for want
of a reference.

B's results are reported for all cuts, and also apart for the cuts with a
reference at 0.3 and at 0.15: the cuts, the images over their limit, the flux
errors and the verdicts. The second reference and the repeat both make cycles
shallower, so their flux errors may be alike, and agreement with a 0.15 reference
may be weaker evidence. The pass rule uses all cuts together, as before.

**Less time on nash, with the same images judged.**

- *Four images of B at once*, with 4 threads each, instead of one with 16. B's
  rules read pixels and reports, not time.
- *The reference first.* The `off` arms, and later the `on` arms, are run only for
  the cuts that their reference keeps. The others could not count.
- *Stop as soon as B cannot be tested.* With fewer than four UHF cuts kept, no
  `off` arm is run and the L band is not calibrated. The same holds for the L `off`
  arms with fewer than four L cuts, or twelve in all. The answer is "not tested"
  either way.
- *One UHF selfcal instead of two*, where there is room: its MS stays for A if the
  L band's 260 GB still fit beside it in the quota's 9,500 G, and is deleted
  otherwise. Then two large MSs are on disk, about 300 GB. After the count both
  stay if B is "tested". If it is "not tested", both are deleted, unless evidence is
  missing, because then the count can still change.
- *C in the same four lanes.* The `off` and `on` run of one cut and arm follow each
  other in one lane. Which one is first alternates from cut to cut within each arm
  and band, starting with `off` in the first and third arm and with `on` in the
  others, so that each arm and band has as many of one as of the other, or one more. C stays the summed wall
  time of `on` over that of `off`, now at 4 threads. Every `off` image must be
  byte-identical to the one of steps 1 and 2.

The quota is checked against what is still to come, not only what is used: 300 GB
at the start, 75 before the UHF copy and 260 before the L copy must fit in 9,500 G.
Images that the rules leave out are listed as skipped, apart from missing ones.

A stays as it is, one image at a time on 16 cores, because its rule is on wall
time.

### First run (2026-12-27): B not tested

Steps 1 to 3 ran on nash by amendment 4. UHF kept 9 of 12 cuts and L band 3 of 12,
one short of the four that amendment 1 asks for. By the frozen rule the option
stays off by default. A, C and every `on` arm did not run. In UHF, 24 of the 36
`off` images had a cycle over their limit: default 9 of 9, `-fast-subminor -mgain
0.95` 9 of 9, masked 2 of 9, masked fast 4 of 9.

**Why the references failed.** They cleaned the noise. A snapshot of one
integration has about 1,000 to 2,000 unflagged visibilities and an image of 3 to 6
million pixels, so CLEAN can fit any noise if it is allowed to go on.
`-auto-threshold 3` allows it: it is 3 times the noise *of the residual*, measured
again in every major cycle. As noise is cleaned the residual falls, and the
stopping level falls with it. By the radiometer equation, with a system noise
assumed here (426 Jy per dish in L band, 550 Jy in UHF), the noise of an L cut of
one integration is 2.6 to 3.6 mJy. The reference of L 1132 MHz stopped on
`Threshold` with a residual of 0.006 mJy, some 500 times less, after 14,791
components, and "found" 1,913 islands at `-mgain 0.15`. With `-mgain 0.15` six of
the twelve L references ended below a tenth of that noise.

The budget and the depth of a cycle are only how it shows. The component budget was
spent on noise. At `-mgain 0.15`, most cycles over the limit started from a peak
under 5 times the expected noise, where only noise is left. L band is worse than UHF
because it has more beams in the 2° field, half its rows flagged at 1132 and 1611 MHz,
and fainter sources: at 1611 MHz and one integration no peak passes 7 times the noise.

**Simulated**, with a sky like it (L band, one integration of 4 s, half the baselines
flagged, `-mgain 0.3`), the residual ended at 0.04 to 0.18 of the noise, and the
sources came out too faint, because the fitted noise takes their flux:

| channel | brightest source over truth, `-auto-threshold 3` | with a floor of 3 times the Stokes Q noise |
|---|---|---|
| 963 MHz | 0.98 | 1.03 |
| 1177 MHz | 0.98 | 1.06 |
| 1391 MHz | 0.87 | 0.96 |
| 1605 MHz | 0.79 | 0.88 |

One noise realization each; one unit of noise is about 0.02 to 0.04 in these ratios. With
the floor, cleaning took 5 to 7 cycles and 400 to 550 components instead of 22 to 32
and 3,000 to 5,500. So a reference of the first run could be wrong even where no cycle
was over the limit, and a deeper or a shallower one would not have helped.

### Amendment 5 (2026-12-27, before any run of it)

No image with the option on exists for real data, from the first run or any other.
This was written after seeing which references failed, the reports of the `off`
images and simulated pairs, but no flux of a real image. So the rule below is **post
hoc**, and `b5.json` and `b5.txt` carry that label.

**Data.** The 24 cuts of the first run, which are still on nash. No selfcal is
needed for B and C. Build: `3ad97fdc`, the same wheel. The harness is
[snapshots.py](results/repeat-lost-678/nash/snapshots.py).

**A floor under every image.** Per cut, one dirty image of Stokes Q (`-pol Q -niter
0`), with the cut's own weights and flags. Sources are almost unpolarized, so its
`residual_mad_sigma` is the noise, known before any cleaning. Every image of that cut,
the reference, `off` and `on`, gets `-threshold` at 3 times that number beside
`-auto-threshold 3`; gemclean stops at the higher of the two. Leakage can only make
the floor too high, which ends an image sooner.

*Why it cannot favour the option:* it comes from the data alone, and `off` and `on` get
the same number. It changes no cycle that ends above it. The first run's reports show
that all nine default and all nine fast UHF images have a cycle over the limit well
above it. That was read from cycles of runs *without* the floor. How many images are
over the limit *with* it is not verified; the run counts them, and B is "not tested"
below three.

*What it hides:* a cycle that would have failed below the floor. B no longer asks
whether the option copes with cleaning noise, and a pass says nothing about runs with
`-auto-threshold` alone that go below 3 times the noise. That such runs clean noise on
short snapshots is a fault with the option and without it, and has to be solved there.

**The reference.** `-mgain 0.3`, then 0.15, and now 0.075 for a cut that is still over
the limit. The first of them with no cycle over it is used; a cut without one is
dropped. The other rules on dropping cuts, and 12 cuts with 4 per band, are as
before.

**The flux rule applies where the option acts.** It was asked of every `on` image. In
simulation it fails for pairs in which `on` is byte-identical to `off`: the masked arms clean
less deep than the reference, and are up to 5 % from it for the three brightest sources.
No repeat could change that, so B could not have passed. Now, as in A:

- *`off` has no cycle over its limit:* every FITS array of `on` must have the shape,
  type and bytes of `off`. This is stricter for the option.
- *`off` has one:* the flux rule and "nowhere worse" as frozen, with the same limits.

This does make a pass possible that was not possible before. It removes only failures
that `off` has in the same bytes, but it also says less: a pass no longer means that
every `on` image is within 3 % of its reference. So each pair is also judged by the
rule as it was, and `failed_old_rule` lists those failures beside the new ones. They
decide nothing. No `on` may end as `Diverged`, at least three
`off` images must be over the limit, and one failed pair fails B, as before.

**Measured how.** The five brightest islands are those of the reference (above 10 times
its `residual_mad_sigma`, 8-connected). A peak is the highest pixel of an image inside
the reference's island.

**The reference is itself a little low.** CLEAN without a mask down to 3 times the noise
takes flux from every source, whatever its brightness (the known CLEAN bias). Against a
masked image of the same data, two simulated L snapshots with this reference lost 0.9 to
2.2 times the noise per source. Masked arms do not lose it, so they read 2 to 8 % above
the reference in simulation. The limit of 3 times the reference's residual, about 2 times
the noise, only just allows for that. A masked pair can therefore fail by the reference
alone. That works against the option, and the rule stays as it is.

**C** is taken from the same pairs: `off` and `on` one after the other in one lane, in
the balanced order of amendment 4. The `off` arms are not run twice.

**What the warning means to users.** The script also reads the 36 `off` images of the
first run, made as users make them, against the new references: the five errors of each,
with its cycles over the limit. An image whose cut has no good reference now is listed
with the reason. This is post hoc too; it is reported and gates nothing.

**Order and cost.**

1. Noise images, references, count of the cuts, and the reading of the first run's
   images. If fewer than 12 cuts or 4 in a band are left, stop there.
2. The pairs, B and C. Steps 1 and 2 take 16 cores, 5 GB of memory and up to 25 GB
   of disk. From the first run's times: 30 to 60 minutes.
3. Only if B and C pass: A as in amendments 1 and 4. The two selfcals took 22 and 56
   minutes and a final image 5 and 7.5 minutes, so A takes 3.5 to 5 hours, with
   multiscale as the unknown.

So one night settles it. If B or C fails, the answer is there in about an hour, and the
option stays opt-in without A. If B is "not tested" again, there is no third round:
the warning and the optional repeat are what these data support.

**What simulation predicts.** Six simulated snapshots with the same floor (2°, half the baselines
flagged, L band 120 s at three channels, UHF 8 s at three), 20 pairs; the masked arm
without the fast loop was simulated on three of the six, and UHF default at the third
channel was not finished. In 14 pairs `off` was over its limit. With the option, 12 pass:
errors of `off` from 4 % to a factor of 40 fall within 3 % or 3 times the noise. Two
**fail**, both `-fast-subminor -mgain 0.95` without a mask in L band, by a little: -4.1 %
on the fourth source (0.1 mJy over the limit) and -3.4 % on the brightest. In the other
six `on` is identical to `off`.

One failed pair fails B, and nash has up to 24 pairs of that arm. **So B is more likely
to fail than to pass**, on that arm. The 3 % stays where it was frozen: moving it now,
knowing this, would favour the option. The run is still worth the hour, for the errors of
real images with the warning, and with the option.

### Result of amendment 5 (2026-12-27, nash, post hoc): B fails, C passes

Run on `73091e02` with build `3ad97fdc`. Kept: 12 UHF and 9 L-band cuts. Dropped: two L cuts
with fewer than five islands and one whose reference stayed over the limit. Receipts:
[b5.txt](results/repeat-lost-678/nash/receipts/b5.txt) and
[b5.json](results/repeat-lost-678/nash/receipts/b5.json).

By the frozen rule the option stays off by default. A is not run, and there is no third round.

| Arm | Pairs | `off` over its limit | Failed | `on` with all five sources within 3 % |
| --- | ---: | ---: | ---: | ---: |
| default route, no mask | 21 | 21 | 0 | 18 |
| `-fast-subminor -mgain 0.95`, no mask | 21 | 21 | 0 | 17 |
| `-mgain 0.9 -auto-mask 5`, no fast loop | 21 | 9 | 2 | 2 |
| `-mgain 0.9 -auto-mask 5` | 21 | 13 | 3 | 4 |

- **C:** the summed wall time of `on` is 0.84 of that of `off`.
- In the 20 pairs with `off` within its limit, `on` has the bytes of `off`. No `on` ended as `Diverged`.
- Under the rule from before amendment 5, 14 pairs fail, all of them masked.

**Without a mask the option repaired every image.** All 42 `off` images were over the limit. In 18 a
source was wrong by more than its own flux, up to a factor of 10⁹; these ended on the component limit. In
the other 24 the brightest source was 9 to 44 % low and the worst of the five 16 to 52 % off; these
ended as `Threshold`, like a good image. With the option the brightest source is within 3 % of the
reference in all 42. All five are in 35. The worst source is 11 % low (l/t1-c5,
`-fast-subminor`), at 9 times the noise.

**What this does not show.** The reference is also CLEAN without a mask, with the same stopping level. It
shares the CLEAN bias (#724), so agreement with it is not agreement with the true flux. And every image
here had the floor of 3 times the Stokes Q noise, which users do not have. **The option without that floor
was not run on real data.** In simulation unmasked CLEAN then loses 3 to 4 times the noise per source.

**The five failures are all masked.** The table gives the sources over the limit.

| Pair | Error of `on` | Limit | Excess in units of the noise |
| --- | --- | --- | --- |
| uhf/t3-c7 mask | +4.4 % | 4.4 % | under 0.1 |
| l/t3-c3 masked-fast | +3.5, +4.6 % | 3.0, 4.4 % | 0.4, 0.1 |
| l/t5-c1 masked-fast | +8.7 % | 8.5 % | 0.1 |
| l/t3-c1 mask | +3.9, +3.9, +6.5 % | 3.0 % | 1.4, 1.0, 3.7 |
| l/t3-c1 masked-fast | +3.7, +6.1 % | 3.0 % | 1.1, 3.3 |

Three are at the edge of the limit. The two of l/t3-c1 are not. Its fast one is also further
from the reference with the option than without (6.1 against 3.0 %) and so breaks "nowhere worse". l/t5-c5 masked-fast
is further too (7.9 against 4.8 %), within the limits.

**Why masked images read high: likely causes, not proven.** They do so without the option too. In
units of the noise (a third of the floor) the median offset of a masked `on` image is +0.3 (normal loop) and
+0.9 (fast) in UHF, and +1.4 and +1.6 in L band.

1. *The reference is low.* The loss is about the same for every source in units of the noise, so it is a large
   share of a faint one. Simulation gave 0.9 to 2.2 times the noise for this reference. This is enough for the L-band
   median, and for l/t1-c5: its +3 to +28 % is 1.0 to 3.2 times the noise, on sources at 29 to 9 times
   the noise. That image was never over its limit, so the option did not touch it.
2. *A masked image is noisier.* It leaves what is outside the mask uncleaned. Its residual is 1.1 to 5.4 times
   the noise, against 0.7 to 2.7 without a mask. That moves peaks both ways: errors go from -9 to +7
   times the noise. The peak of an island is its highest pixel, which favours high values.

These data have no true flux, so they cannot separate the two, and cannot say whether the masked or the
unmasked image is right. The offsets of l/t3-c1 (3 to 7 times the noise on every source) are more than the first
cause gives in simulation. Their cause is not known.

**What the warning is worth on real images.** Among the 84 `off` images:

| | Images | Brightest source more than 5 % off | Any of the five more than 10 % off |
| --- | ---: | ---: | ---: |
| no mask, warned | 42 | 42 | 42 |
| no mask, silent | 0 | | |
| mask, warned | 22 | 14 | 13 |
| mask, silent | 20 | 0 | 10 |

The ten silent ones have a faint source high or low against a reference that is itself low, so they are not
known to be wrong. With a mask the option brought the worst error down in 20 of the 22 warned images.

The first run's images, made without a floor as users make them, agree (UHF, nine cuts). All 18
without a mask were warned. In 15 the brightest source was 9 to 46 % low, in 3 it was more than six times too
bright. With a mask the brightest source was within 5 % in the 12 silent images, and 4 to 10 % low in the 6
warned ones.

**An idea these data suggest, and do not support yet.** Turning the option on by default only when no mask is
active would have passed B. That rule was chosen after seeing the result, on the same images, with a floor that
users do not have. It would need its own frozen test:

- *New snapshots:* 12 cuts at other channels and times (6 per band), the two unmasked arms, `off` and `on`,
  **without** the floor, against a reference with it. Same limits; one failure fails.
- *Normal images:* the full-band UHF and L images without a mask, both arms, `off` and `on`. Where no
  cycle of `off` is over its limit, `on` must have the same bytes; elsewhere the flux rule applies.

Estimated from the times above: 1.3 h for the two selfcals, since the calibrated data were deleted, and 1 to 1.5 h
of images. The cuts come from the same two fields, so a pass would still say nothing about other fields.
