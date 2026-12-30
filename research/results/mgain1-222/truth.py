"""Error of each restored image against the true sky convolved with that image's own beam.

rms is the root mean square, so an offset counts; the mean is printed beside it.
"""

import sys

import numpy as np
from astropy.io import fits

A = np.pi / 180 / 3600


def sky(h, src):
    n = h["NAXIS1"]
    px = abs(h["CDELT2"]) * np.pi / 180
    bj, bn, pa = (
        h["BMAJ"] * np.pi / 180,
        h["BMIN"] * np.pi / 180,
        h["BPA"] * np.pi / 180,
    )
    k = 4 * np.log(2)
    s2 = 1 / (2 * k)  # sigma^2 = fwhm^2/(8 ln2)
    # covariance in (l,m); l east, m north, PA from north to east
    e = np.array([np.sin(pa), np.cos(pa)])
    q = np.array([np.cos(pa), -np.sin(pa)])
    Cb = (bj**2 * np.outer(e, e) + bn**2 * np.outer(q, q)) * s2
    x0, y0 = h["CRPIX1"] - 1, h["CRPIX2"] - 1
    out = np.zeros((n, n))
    for S, l, m, g in src:
        C = Cb + g * g * np.eye(2)
        I = np.linalg.inv(C)
        pk = S * np.sqrt(np.linalg.det(Cb) / np.linalg.det(C))
        x = x0 - l / px
        y = y0 + m / px
        R = int(6 * np.sqrt(C.max()) / px) + 3
        a, b = round(x), round(y)
        xs = np.arange(max(0, a - R), min(n, a + R + 1))
        ys = np.arange(max(0, b - R), min(n, b + R + 1))
        if len(xs) == 0 or len(ys) == 0:
            continue
        dl = -(xs - x) * px
        dm = ((ys - y) * px)[:, None]
        out[np.ix_(ys, xs)] += pk * np.exp(
            -0.5 * (I[0, 0] * dl**2 + 2 * I[0, 1] * dl * dm + I[1, 1] * dm**2)
        )
    return out


rms = lambda x: np.sqrt(np.mean(x**2))
mad = lambda x: 1.4826 * np.median(abs(x - np.median(x)))
W = sys.argv[1]
for a in sys.argv[2:]:
    ms, run = a.split(":")
    src = np.load(f"{W}/{ms}.ms.src.npy")
    d = f"{W}/o/{run}"
    f = fits.open(d + "-image.fits")[0]
    im = f.data.squeeze().astype(float)
    r = fits.getdata(d + "-residual.fits").squeeze().astype(float)
    t = sky(f.header, src)
    e = im - t
    pts = src[
        (src[:, 3] == 0)
        & (abs(src[:, 1]) < 850 * 2 * A)
        & (abs(src[:, 2]) < 850 * 2 * A)
    ]
    o = pts[np.argsort(-pts[:, 0])][:30]
    px = 2 * A
    h = f.header
    ix = np.round(h["CRPIX1"] - 1 - o[:, 1] / px).astype(int)
    iy = np.round(h["CRPIX2"] - 1 + o[:, 2] / px).astype(int)
    q = im[iy, ix] / t[iy, ix]
    print(
        f"{run:16s} resid rms {rms(r) * 1e3:.3f} mad {mad(r) * 1e3:.3f} | image-truth rms {rms(e) * 1e3:.3f} mean {e.mean() * 1e3:+.4f} mad {mad(e) * 1e3:.3f} mJy max {abs(e).max() * 1e3:.1f} | 30 brightest points peak ratio median {np.median(q):.4f} scatter {mad(q):.4f}"
    )
