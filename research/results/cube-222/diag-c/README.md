# #222 job C, channel 0: where snelkat and WSClean part (2026-12-29)

Recorded as: **snelkat cleans deeper in the second major iteration; cause under investigation** (not a proven fault).
The 4x CPU of job C is not yet explained by this: 7,819 against 7,689 components is only 130 more.

Run root on nash (kept): `~/rang-data/outputs/20261229-cube222/` (rounds/, score.json, table.md), this rerun in `diag-c/`.
Input `input/line.ms`; build `wheel-222-864b3b1a` (main 864b3b1aa), WSClean 3.8 native (`rang-wsclean-native-nash_3.8.sif`).

## Commands

snelkat, channel 0 alone (4 shared slots, nice 19, ionice -c3), log `s0.log`:

    venv-222/bin/gemclean -size 1800 1800 -scale 2asec -padding 1.2 -weight briggs 0 -pol I -field 1 \
      -data-column DATA -no-update-model-required -niter 1000000 -gain 0.1 -mgain 1 -auto-mask 10 \
      -auto-threshold 0.5 -j 4 -channel-range 0 1 -name diag-c/s0 input/line.ms

WSClean, round `rounds/wsclean-C-T0-j16-r1` (all 94 channels; channel 0's part of its log is
`wsclean-C-j16-r1-channel0.log`, up to the second beam fit):

    wsclean -gridder wgridder -size 1800 1800 -scale 2asec -padding 1.2 -weight briggs 0 -pol I -field 1 \
      -data-column DATA -no-update-model-required -niter 1000000 -gain 0.1 -mgain 1 -auto-mask 10 \
      -auto-threshold 0.5 -j 16 -channel-range 0 94 -channels-out 94 -temp-dir ... -name ... input/line.ms

snelkat's job C ran the same arguments through `snel line image --batch 16 --channels 0~93`.

## Channel 0

| | snelkat | WSClean |
| --- | ---: | ---: |
| first sigma | 1.2688 mJy | (threshold implies the same) |
| stop, major iteration 1 | 634.4 µJy | 633.9 µJy |
| sigma, major iteration 2 | 0.794 mJy (measured again) | about 0.97 mJy (from its stop) |
| final stop | 396.8 µJy | 486.5 µJy |
| components | 7,819 | 7,689 |
| major iterations | 2 | 2 |

Over all channels snelkat's residual RMS is 0.64-0.87 of WSClean's (score.json, C-j16 and C-j1).
The products are therefore not equal under the plan's section 4, and S2 stays undecided.
