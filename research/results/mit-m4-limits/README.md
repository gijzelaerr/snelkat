# M4 accuracy limits: snelkat 0.7.0 and ducc0 0.42.0 against a direct Fourier sum

Measured on glacier (Windows 11, Python 3.12, NumPy 2.5.5), 2026-12-28, with the PyPI wheels of snelkat 0.7.0
and ducc0 0.42.0 as black boxes (`limits_probe.py`, public APIs only; n-1 in the stable form). Seed 259.
Run: `python -I limits_probe.py` (about 4 minutes; the 1024x768 direct sum takes 70 s). Records in
`glacier-20261228.jsonl`, one line per case.

Errors are given in units of eps, the accuracy asked for; the proposed limits are rms <= 1, largest <= 3
(of the direct peak, or of the summed absolute input for the cancelling case). D is the dirty image
(`vis2dirty`), V the prediction (`dirty2vis`) of a sky of 40 random point sources.

| Case | w turns | eps (f4 1e-4, f8 1e-6, 1e-9, 1e-12): largest error / eps, D and V, 0.7.0 | Limits met |
| --- | ---: | --- | --- |
| base 128x128 | 1.3 | 0.10/0.09, 0.31/0.16, 0.17/0.12, 0.20/0.20 | all |
| shifted centre 256x256 | 9.8 | 0.11/0.06, 0.20/0.06, 0.05/0.02, 0.14/0.10 | all |
| unequal axes 384x160, unequal pixels | 8.8 | 0.09/0.08, 0.14/0.07, 0.11/0.04, 0.14/0.10 | all |
| divide_by_n, wide field (r 0.22) | 190 | 0.11/0.07, 0.16/0.07, 0.05/0.02, 0.20/0.15 | all |
| wide w (r 0.22, w x40) | 7,616 | 0.12/0.06, 0.15/0.05, 0.07/0.03, **5.7/4.4** | all but 1e-12 |
| cancelling pair, 128x128 | 1.3 | 0.01/0.08, 0.03/0.13, 0.02/0.04, 0.02/0.16 | all |
| large 1024x768, shifted | 18 | 0.10/0.10, 0.14/0.04, 0.06/0.02 (1e-12 not run) | all |

ducc0 gives the same figures to two digits in every case but two: at 1e-6 on the base and cancelling cases it is
about half of 0.7.0's error (its plan differs there; see the M4 review), and at 1e-9 on the unequal case it is
about twice 0.7.0's. rms errors are 0.02 to 0.17 eps everywhere except the wide-w 1e-12 case (2.5 and 2.7 eps).

Reading: both tools meet the proposed limits with a margin of about 10 at every accuracy down to 1e-9. At 1e-12
with thousands of w turns both miss by the same amount, which points to the reference: the direct sum's phase
reaches about 5e4 radians there, so its own rounding (about 1e-16 x 5e4 = 5e-12 relative) is above the target.
That case needs a reference in higher precision, or a stated rounding floor, before it can gate.

**2026-12-28, later the same day: the reading above was wrong.** A 50-digit reference
([`widew_hp.py`](widew_hp.py), [`widew_hp.json`](widew_hp.json): decimal arithmetic on 64 pixels, corners
included, and 240 visibilities of the wide-w case) puts the float64 direct sum itself within 1.21 eps (image) and
1.28 eps (visibilities) at 1e-12. Against it, both snelkat 0.7.0 and ducc0 0.42.0 still miss at 1e-12: largest
error 3.33 eps (image) and 3.23 eps (visibilities), rms 3.52 eps and 3.02 eps on that subset, the same for both
tools. So the miss is real for both, not the reference's. Its cause is not known (issue #744). In the same case
1e-9, 1e-6 and 1e-4 pass (at 1e-9: 0.07 and 0.03 eps largest). For cases with thousands of w turns at 1e-10 and
below, the gate uses the 50-digit reference, and the new gridder's miss is reported against 0.7.0's.
