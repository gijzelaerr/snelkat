#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md, amendment 3): on sim394.py's images,
how often 0.7.0's uncorrected island sum is closer to the true flux than the
corrected one.

    python plain394.py ISL,PIX IMAGE [IMAGE ...]

Each IMAGE needs its .csv and PyBDSF's list at the same thresholds
(bdsf394.py), whose errors on the same sources are printed beside. Only sources without another within 16 arcsec, and
only those that are given a flux.
"""

import sys
from pathlib import Path

import numpy as np
from snel import qa

SCALE, BLEND_ARCSEC = 0.93, 16.0  # sim394.py's flux scale; two beams


def main(thresh, *images):
    isl, pix = map(float, thresh.split(","))
    tag = "" if (isl, pix) == (3, 5) else f".{isl:g}-{pix:g}"
    snr, ours, plain, bdsf, lost = [], [], [], [], 0
    for path in images:
        im = qa.read_image(path)
        rms = qa.robust_rms(im.data)
        cat = qa.read_catalogue(path.replace(".fits", ".csv"), "racs")
        src = qa.find_sources(im, rms, isl, pix)
        near = qa.separations_arcsec(cat.ra, cat.dec, cat.ra, cat.dec) < BLEND_ARCSEC
        a, b, _ = qa.crossmatch(src, cat, 10.0)
        one = near.sum(1)[b] == 1
        a, b = a[one], b[one]
        ratio = src.flux[a] / (SCALE * cat.flux[b])
        other = qa.read_pybdsf(Path(path + tag + ".srl.fits"), im.freq_hz)
        theirs = np.full(len(cat), np.nan)
        i, j, _ = qa.crossmatch(other, cat, 10.0)
        theirs[j] = other.flux[i] / (SCALE * cat.flux[j])
        ok = np.isfinite(ratio) & np.isfinite(theirs[b])
        lost += int((~np.isfinite(ratio)).sum())
        snr.append((src.peak[a] / rms)[ok])
        bdsf.append(np.abs(theirs[b] - 1)[ok])
        ours.append(np.abs(ratio - 1)[ok])
        plain.append(np.abs(ratio * (1 - isl * rms / src.peak[a]) - 1)[ok])
    snr, ours, plain, bdsf = map(np.concatenate, (snr, ours, plain, bdsf))
    worse = ours - plain
    print(f"thresholds {thresh}: {len(ours)} fluxes, {lost} without one")
    for lo, hi in ((0, 7), (7, 10), (10, 30), (30, np.inf), (0, np.inf)):
        k = (snr >= lo) & (snr < hi)
        if not k.any():
            continue
        print(
            f"  peak {lo}-{hi} sigma: {k.sum()}; error, median / 95th percentile / largest:"
        )
        for name, e in (("corrected", ours), ("uncorrected", plain), ("PyBDSF", bdsf)):
            a, b = np.percentile(e[k], [50, 95])
            print(f"    {name:12s} {a:.3f} {b:.3f} {e[k].max():.2f}")
        print(
            f"    uncorrected closer {(worse[k] > 0).mean():.1%}, by at most {worse[k].max():.2f}"
        )
        better = bdsf[k] - plain[k]
        print(
            f"    uncorrected closer than PyBDSF {(better > 0).mean():.1%}, by at most {better.max():.2f}"
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
