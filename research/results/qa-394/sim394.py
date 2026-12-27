#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md): a restored image with known errors
against a known catalogue.

    python sim394.py OUT SEED

Writes OUT.fits (1,500 x 1,500 pixels of 2", an 8" x 7" beam, noise with the
beam's correlation, 50 uJy/beam), and OUT.csv, the reference catalogue in
RACS's column names. 300 sources, S^-1 counts from 0.25 mJy to 100 mJy, a
fifth of them resolved (3-10"). The image's sources are the catalogue's moved
by +0.60" in RA and -0.40" in Dec, with fluxes times 0.93.
"""

import csv
import sys

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

N, PIX, BEAM, NOISE, FREQ = 1500, 2.0, (8.0, 7.0), 50e-6, 887.5e6
OFFSET, SCALE = (0.60, -0.40), 0.93
S = 2 * np.sqrt(2 * np.log(2))


def main(out, seed):
    rng = np.random.default_rng(int(seed))
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---SIN", "DEC--SIN"]
    w.wcs.crval, w.wcs.crpix = [243.8, -60.91], [N / 2, N / 2]
    w.wcs.cdelt = [-PIX / 3600, PIX / 3600]
    n = 300
    x, y = rng.uniform(40, N - 40, (2, n))
    flux = 0.25e-3 * (100e-3 / 0.25e-3) ** rng.random(n)
    size = np.where(rng.random(n) < 0.2, rng.uniform(3, 10, n), 0.0)
    ra, dec = w.pixel_to_world_values(x, y)
    # +RA is -x here; the catalogue is where the image's source is not.
    ix, iy = x - OFFSET[0] / PIX, y + OFFSET[1] / PIX
    im = np.zeros((N, N))
    r = 40
    for k in range(n):
        sx, sy = (np.hypot(b, size[k]) / S / PIX for b in BEAM)
        cx, cy = round(ix[k]), round(iy[k])
        ys = np.arange(max(cy - r, 0), min(cy + r + 1, N))
        xs = np.arange(max(cx - r, 0), min(cx + r + 1, N))
        g = np.exp(-((ys[:, None] - iy[k]) ** 2) / (2 * sy**2)) * np.exp(
            -((xs - ix[k]) ** 2) / (2 * sx**2)
        )
        peak = SCALE * flux[k] * np.prod(BEAM) / (sx * sy * (S * PIX) ** 2)
        im[np.ix_(ys, xs)] += peak * g
    # noise with the beam's correlation: white noise times the beam's transform
    u, v = np.fft.rfftfreq(N), np.fft.fftfreq(N)
    sx, sy = (b / S / PIX for b in BEAM)
    kern = np.exp(-2 * np.pi**2 * ((u * sx) ** 2 + (v[:, None] * sy) ** 2))
    noise = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(N, N))) * kern, s=(N, N))
    im += noise * NOISE / noise.std()
    h = w.to_header()
    h["BUNIT"], h["BMAJ"], h["BMIN"] = "JY/BEAM", BEAM[0] / 3600, BEAM[1] / 3600
    h["BPA"] = 90.0  # the major axis lies along x (east-west)
    h["CTYPE3"], h["CRVAL3"], h["CRPIX3"], h["CDELT3"] = "FREQ", FREQ, 1.0, 1e6
    h["CTYPE4"], h["CRVAL4"], h["CRPIX4"], h["CDELT4"] = "STOKES", 1.0, 1.0, 1.0
    h["CUNIT3"] = "Hz"
    fits.writeto(out + ".fits", im.astype(np.float32)[None, None], h, overwrite=True)
    with open(out + ".csv", "w", newline="", encoding="utf-8") as f:
        c = csv.writer(f)
        c.writerow(["RA", "Dec", "Total_flux", "E_Total_flux"])
        for k in range(n):
            c.writerow(
                [f"{ra[k]:.8f}", f"{dec[k]:.8f}", f"{flux[k] * 1e3:.6f}", "0.01"]
            )


if __name__ == "__main__":
    main(*sys.argv[1:])
