<!-- SPDX-License-Identifier: MIT -->
# Real-data checks for #181, #395, #394 and #540

Status: **frozen 2026-12-27; B passes, C passes with the gates of its
amendment (the first ones could not judge), A and D not read yet.** The code of #181, #395 and #394 is on
`main`; each issue waits for one read on real data. The scripts below ran on
synthetic data in a cloud container. None needs an archive token. `R` is the
run root, `S` this checkout's `research/results`. All inputs are read only.
Results go under "Measured result"; nothing above it changes except by a dated,
labelled amendment.

Environment: this branch's build with the `[meerkat]` extra and
python-casacore. Part C also needs its own environment with `bdsf==1.14.1` and
`aimfast==1.5.3`. Shared slots, nothing here is a timing.

## A. #181: `input_flags: missing` on real calibrators

    python $S/cal-avg-flag/extract.py $R cal-native
    python $S/cal-avg-flag/extract.py $R e2n-native
    python $S/input-flags-181/real181.py run $R/cal-native.ms UHF.yaml N $R/d-N.json      # N = 1 2 3 5 10
    python $S/input-flags-181/real181.py run $R/e2n-native.ms L.yaml N $R/e-N.json        # N = 1 2 3 4 14
    python $S/input-flags-181/real181.py score $R/d-*.json $R/e-*.json

UHF.yaml is run D's `D/cfg/firstpass_UHF.yaml`, L.yaml is
`$S/e2-acceptance-scripts/mk_rfi_flagging_calibrator_fields_firstpass.yaml`.
The two extracts may still be in `20261205-cal-avg-flag`. Same strategy in both
arms, only `input_flags` differs.

| Gate | Limit |
| --- | --- |
| F1 kept | flagged fraction falls by at least 5 points in the median over scans (the issue's lower expectation), and rises by at most 1 on any |
| F2 recall | injected RFI recall minus chance falls by at most 0.05 pooled and 0.10 for any of the four kinds (cal-avg-flag's margins) |
| F3 antennas | no scan has more antennas failing the survival proxy |
| F4 amplitude | the median calibrator amplitude, channel by channel, moves by at most 1 % |

All pass: the option stays off by default and goes to the owner and the batch
list as a candidate default. F1 fails: null, #181 closes and the option stays as
it is. F2, F3 or F4 fails: the same, and the howto says what it costs.

## B. #395: SDP's own solutions on a real block

    python $S/sdp-cal-real-395/real395.py RDB D.ms $R/sdp --scans 1,2,3,5,10 --own own.json

RDB is `~/rang-data/uhf-s/mvf/1752418159/1752418159_sdp_l0.full.rdb`, D.ms run D's MS.
The `.rdb` holds the solutions; the script sets DATA to 1, so what `applycal`
writes is the correction itself. This removes the need for visibilities, which
on 19 December was thought to need a fresh archive token. own.json names run D's
K, G and B tables (`uhf-gate-20261126/D/R/rang-run/calibrate`) and reference
antenna.

- **P1 (gate):** 99.9 % of compared cells within 1e-5 of katdal's own correction,
  the largest within 1e-4. The issue's 1e-6 is met in the median only: tables are
  complex64 and time interpolation is float32 (synthetic: median 2e-7, largest
  2e-6 to 5e-6). A miss is explained before anything else.
- **P2 (report):** snelkat's own calibration against SDP's, per antenna and hand:
  delay, phase scatter, amplitude ratio. No limit: the two use different models,
  solution intervals and flags, so a difference is information, not a fault.

P1 passes and P2 is recorded: #395 closes, and `docs/limits.md` drops its line.

## C. #394: `snel qa` on real images

    python $S/qa-394/bdsf394.py IMAGE                      # PyBDSF's environment
    python $S/qa-394/score394.py CATALOGUE IMAGE --survey racs

Restored images of ESO 137-006 and E2-N, not corrected for the beam or both
corrected, whichever exist (the comparison is between two finders on one image).
ESO's catalogue is `$S/dd4-eso137/catalogue/racs-low.tsv`; E2-N's needs the same
VizieR query at its field centre. Limits: [qa-oracle-394.md](qa-oracle-394.md)
section 3; for real images Q2 is read as 0.02 from the JSON, where the script
prints its verdict for 0.01.

## Amendment 1 (2026-12-27, before parts B and C ran; coordinator's call)

- **B:** run without `--own`. P2 has no limit and only reports; P1 decides #395. P2 is dropped.
  katdal comes from its own environment beside this build (`katdal==0.24`,
  `katsdptelstate[rdb]==1.0.0`), not from the build's own one.
- **C:** the ESO 137-006 image only: `selfcal/ESO137-001/final/image-MFS-image.fits` of the
  22 December weekly run (defaults arm), with `$S/dd4-eso137/catalogue/racs-low.tsv`. E2-N is
  dropped, because its catalogue would need a new query. PyBDSF 1.14.1 from an existing environment.
- **A:** run on the `cal-native.ms` and `e2n-native.ms` that `extract.py` wrote on 2026-12-05
  (`20261205-cal-avg-flag`), not extracted again; started 11:31 UTC, before this amendment.
- All parts run on the merged candidate `b8be5cdd`, which holds this branch.

## D. #540: weights against SIGMA_SPECTRUM

    python $S/weights-sigma-540/measure540.py find ROOT [ROOT ...]
    python $S/weights-sigma-540/measure540.py measure MS [MS ...]

`find` lists MSs with both columns. Run D's MS and E2-N's had no SIGMA_SPECTRUM
when `calwt-l0-48.md` read them; the four UHF splits in `/home/oms/rang-527b`
came with katdal's weights and are the first candidates. For L band use whatever
`find` shows, or the first L-band block fetched for #608. Rule:
[weights-sigma-540.md](weights-sigma-540.md) section 4.

## Amendments

**2026-12-27, part B, before its numbers were read: P2 is left out.** `--own` is not given.
P2 has no limit and cannot change P1's outcome: it compares two calibrations that use
different models, solution intervals and flags.

**2026-12-27, part C, after its first read: new gates.** Q1-Q3 could not judge the
finder on a real image. Reasons and new limits:
[qa-oracle-394.md](qa-oracle-394.md), amendment 4. The PyBDSF list of ESO 137-006
is reused:

    python $S/qa-394/direct394.py ESO.fits --racs $S/dd4-eso137/catalogue/racs-low.tsv
    python $S/qa-394/bdsf394.py E2N.fits        # PyBDSF's environment
    python $S/qa-394/direct394.py E2N.fits

## Measured result

**A, #181 (2026-12-27, nash, read 2026-12-29): null. F2 and F4 fail; the option stays as it is, off by default.**
Ten scans (D scans 1, 2, 3, 5, 10 of `cal-native.ms`; E2-N scans 1, 2, 3, 4, 14 of `e2n-native.ms`), `values` against `missing`, all runs rc 0;
run root `~/rang-data/outputs/20261227-r701` (`a-score.json`, `d-*.json`, `e-*.json`, `record.txt`), candidate `b8be5cdd`.
- F1 passes: the flagged fraction falls by 14.5 points in the median (limit at least 5); the smallest fall is 6.8.
- F2 fails: injected-RFI recall minus chance changes by -0.129 pooled (limit -0.05); narrowband -0.351, antenna-local -0.106 and
  single-baseline -0.209 (limit -0.10 each); time-burst +0.092.
- F3 passes: no scan has more failing antennas.
- F4 fails: D scan 3's median calibrator amplitude moves by +1.019 % (limit 1 %).
Read by Codex (read only) and checked by the coordinator against the copied JSON. The howto now says what the option costs.

**B, #395 (2026-12-27, nash): P1 passes.** Block 1752418159, 15 scan times of run D's MS, SDP's
K, B and G; `results/sdp-cal-real-395/b395.json`. 419,603,676 cells compared with katdal's own
correction: relative error 1.2e-7 in the median, 4.7e-7 at 99.9 %, 9.5e-7 at most.
None is above 1e-5, so the issue's own 1e-6 is met by every cell too. The other 60,365,604 of
479,969,280 cells have no valid katdal correction and are not compared. One UHF
block; not L band.

**C, #394 (2026-12-27, nash): Q1, Q2 and Q3 fail on ESO 137-006**, and could not judge
the finder there (amendment above). **The new check passes, R1 to R3, on ESO 137-006 and
E2-N**: positions within 0.025" of PyBDSF's and fluxes within 1.1 %, in the median. Numbers and
what they do not show: [qa-oracle-394.md](qa-oracle-394.md), "Real images". The offset
of ESO 137-006 from RACS is a separate question, most of it unexplained.
