"""WSClean's written residual against the residual gridded again from the same model, weights and all.

Their difference is the error of a residual that never went back to the data. A 3600 pixel image is read on its
inner 1800 pixels, where the PSF reaches from every source to every pixel.
"""

import sys

import numpy as np
from astropy.io import fits

W = sys.argv[1]


def rms(x):
    return 1e3 * np.sqrt(np.mean(x**2))


def sigma(x):
    return 1e3 * 1.4826 * np.median(abs(x - np.median(x)))


for name in sys.argv[2:]:
    a, b = (
        fits.getdata(f"{W}/o/w/{name}-{k}.fits").squeeze().astype(float)
        for k in ("residual", "regrid-image")
    )
    if len(a) == 3600:
        a, b = a[900:2700, 900:2700], b[900:2700, 900:2700]
    print(
        f"{name:8s} written: rms {rms(a):.4f} MAD sigma {sigma(a):.4f} | gridded again: rms {rms(b):.4f} "
        f"MAD sigma {sigma(b):.4f} | difference: rms {rms(a - b):.4f} mJy"
    )
