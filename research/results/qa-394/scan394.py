#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md, amendment 2): every flux that
`qa.find_sources` reports for a noiseless Gaussian, against the truth.

    python scan394.py [SEED]

Random beams (FWHM 1.5-14 pixels, axis ratio up to 2, any angle), widths (the
beam's size to 4 times it), peaks (1.001 to 40 times the island threshold),
sub-pixel positions and threshold pairs, 100 sources to an image. Half of the
positions are the symmetric ones (a pixel's centre, edge or corner), where many
pixels cross the edge at once. Prints the worst reported error per beam size
and the worst cases; exit 1 if any is above MAX_FLUX_ERROR.
"""

import sys

import numpy as np
from astropy.wcs import WCS
from snel import qa

IMAGES, SIDE, FREQ = 600, 10, 1.284e9
S = 2 * np.sqrt(2 * np.log(2))


def main(seed=1):
    rng = np.random.default_rng(int(seed))
    rows, kept, refused = [], 0, 0
    for _ in range(IMAGES):
        fmin = 1.5 * (14 / 1.5) ** rng.random()
        fmaj = min(fmin * rng.choice([1.0, rng.uniform(1, 2)]), 14.0)
        pa = rng.choice([0.0, 45.0, 90.0, rng.uniform(0, 180)])
        wide = rng.choice([1.0, 1.0, rng.uniform(1, 4)])
        t_isl = rng.choice([0.5, 2.0, 3.0, 4.0, 5.0, 8.0])
        t_pix = rng.choice([t_isl, max(t_isl, 5.0)])
        cell = int(np.ceil(3.0 * fmaj * wide)) + 4
        n = cell * SIDE
        w = WCS(naxis=2)
        w.wcs.ctype, w.wcs.crval = ["RA---SIN", "DEC--SIN"], [150.0, -30.0]
        w.wcs.cdelt, w.wcs.crpix = [-1 / 3600, 1 / 3600], [n / 2, n / 2]
        head = {"BMAJ": fmaj / 3600, "BMIN": fmin / 3600, "BPA": pa}
        k = SIDE * SIDE
        off = rng.uniform(-0.5, 0.5, (k, 2))
        off[: k // 2] = rng.choice([0.0, 0.5], (k // 2, 2))
        amp = t_isl * (1 + np.geomspace(1e-3, 39, 4096)[rng.integers(0, 4096, k)])
        # x grows to the west; position angles run from north to east
        a = np.radians(pa)
        major, minor = (-np.sin(a), np.cos(a)), (np.cos(a), np.sin(a))
        grid = np.arange(cell) - cell // 2
        gy, gx = np.meshgrid(grid, grid, indexing="ij")
        im = np.zeros((n, n))
        for i in range(k):
            r, c = divmod(i, SIDE)
            dx, dy = gx - off[i, 0], gy - off[i, 1]
            u = (dx * major[0] + dy * major[1]) / (fmaj * wide)
            v = (dx * minor[0] + dy * minor[1]) / (fmin * wide)
            g = amp[i] * np.exp(-4 * np.log(2) * (u**2 + v**2))
            im[r * cell : (r + 1) * cell, c * cell : (c + 1) * cell] = g
        src = qa.find_sources(qa.Image(im, w, head, FREQ, "scan"), 1.0, t_isl, t_pix)
        if not len(src):
            continue
        x, y = w.world_to_pixel_values(src.ra, src.dec)
        i = (y // cell).astype(int) * SIDE + (x // cell).astype(int)
        ratio = src.flux / (amp[i] * wide**2)
        ok = np.isfinite(ratio)
        kept, refused = kept + ok.sum(), refused + (~ok).sum()
        for j in np.flatnonzero(ok):
            rows.append((abs(ratio[j] - 1), ratio[j], fmin, fmaj, pa, wide, t_isl,
                         src.peak[j] / t_isl, amp[i[j]] / t_isl, *off[i[j]], src.npix[j]))  # fmt: skip
    rows = np.array(rows)
    print(f"seed {seed}: {kept} fluxes reported, {refused} islands without one")
    for lo, hi in ((1.5, 2), (2, 3), (3, 4), (4, 6), (6, 10), (10, 14.01)):
        e = rows[(rows[:, 2] >= lo) & (rows[:, 2] < hi), 0]
        print(f"beam {lo}-{hi:.0f} px: {len(e)}, worst {e.max():.3f}, "
              f"99th percentile {np.percentile(e, 99):.3f}")  # fmt: skip
    print(f"largest error {rows[:, 0].max():.4f}, limit {qa.MAX_FLUX_ERROR:.4f}")
    print("error flux/truth FWHMmin FWHMmaj PA width t_isl P/t true_P/t dx dy npix")
    for r in rows[np.argsort(-rows[:, 0])[:8]]:
        print(" ".join(f"{x:.3f}" for x in r))
    return int(rows[:, 0].max() > qa.MAX_FLUX_ERROR)


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
