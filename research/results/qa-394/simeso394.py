#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md, amendment 4): an image like the one of
ESO 137-006 that part C read, from the real RACS-low positions and fluxes.

    python simeso394.py RACS.tsv OUT.fits SEED

4,800 x 4,800 pixels of 1.5", a 6.7" x 4.1" beam, 19.9 uJy/beam of noise with the
beam's correlation, 1,284 MHz, not corrected for the nominal primary beam. RACS
sources below 1 Jy, half of them drawn as doubles 6-20" apart (one source in RACS's
25" beam)
3,000 fainter sources
three in ten resolved. All moved by +3.46" in RA
and +2.41" in Dec.
"""

import sys

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from snel import qa
from snel.dd_facets import mauch_power_beam

racs, out, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
rng = np.random.default_rng(seed)
N, P, F, NO = 4800, 1.5, 1284e6, 19.9e-6
BE = (6.7, 4.1)
S = 2 * np.sqrt(2 * np.log(2))
w = WCS(naxis=2)
w.wcs.ctype = ["RA---SIN", "DEC--SIN"]
w.wcs.crval = [243.79583, -60.90583]
w.wcs.crpix = [N / 2 + 1] * 2
w.wcs.cdelt = [-P / 3600, P / 3600]
c = qa.read_catalogue(racs, "racs")
x, y = w.world_to_pixel_values(c.ra, c.dec)
k = (x > 50) & (x < N - 50) & (y > 50) & (y < N - 50) & (c.flux < 1)
x, y, f = x[k], y[k], c.flux[k] * (F / 887.5e6) ** -0.7
# half of the survey's sources are doubles, 6-20" apart, in its 25" beam
d = rng.random(len(x)) < 0.5
t = rng.uniform(0, 2 * np.pi, len(x))
sep = rng.uniform(6, 20, len(x)) / P
g = rng.uniform(0.3, 0.7, len(x))
X = np.r_[np.where(d, x + sep * (1 - g) * np.cos(t), x), (x - sep * g * np.cos(t))[d]]
Y = np.r_[np.where(d, y + sep * (1 - g) * np.sin(t), y), (y - sep * g * np.sin(t))[d]]
f = np.r_[np.where(d, f * g, f), (f * (1 - g))[d]]
n = 3000
X = np.r_[X, rng.uniform(50, N - 50, n)]
Y = np.r_[Y, rng.uniform(50, N - 50, n)]
f = np.r_[f, 0.05e-3 * 30 ** rng.random(n)]
z = np.where(rng.random(len(X)) < 0.3, rng.uniform(2, 8, len(X)), 0)
f *= mauch_power_beam(np.hypot(X - N / 2, Y - N / 2) * P / 3600, F)
X = X - 3.46 / P
Y = Y + 2.41 / P
im = np.zeros((N, N), np.float32)
r = 30
for a, b, s, q in zip(X, Y, f, z):
    sx, sy = (np.hypot(e, q) / S / P for e in BE)
    cx, cy = round(a), round(b)
    ys = np.arange(max(cy - r, 0), min(cy + r + 1, N))
    xs = np.arange(max(cx - r, 0), min(cx + r + 1, N))
    im[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1] += (
        s
        * BE[0]
        * BE[1]
        / (sx * sy * (S * P) ** 2)
        * np.exp(-((ys[:, None] - b) ** 2) / 2 / sy**2)
        * np.exp(-((xs - a) ** 2) / 2 / sx**2)
    )
u, v = np.fft.rfftfreq(N), np.fft.fftfreq(N)
sx, sy = (e / S / P for e in BE)
no = np.fft.irfft2(
    np.fft.rfft2(rng.normal(size=(N, N)))
    * np.exp(-2 * np.pi**2 * ((u * sx) ** 2 + (v[:, None] * sy) ** 2)),
    s=(N, N),
)
im += no * NO / no.std()
h = w.to_header()
h["BUNIT"] = "JY/BEAM"
h["BMAJ"], h["BMIN"], h["BPA"] = BE[0] / 3600, BE[1] / 3600, 90.0
h["CTYPE3"], h["CRVAL3"], h["CRPIX3"], h["CDELT3"], h["CUNIT3"] = (
    "FREQ",
    F,
    1.0,
    1e6,
    "Hz",
)
h["CTYPE4"], h["CRVAL4"], h["CRPIX4"], h["CDELT4"] = "STOKES", 1.0, 1.0, 1.0
fits.writeto(out, im[None, None], h, overwrite=True)
