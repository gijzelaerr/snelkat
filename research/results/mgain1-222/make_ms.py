"""Simulated MSs for research/clean-mgain1-222.md. The UVW comes from examples/ts_p1_sim.py (tsp1-noise, 64 antennas, one hour);
the sky is 1,500 off-pixel points, with optional Gaussians, sources outside the image, gain errors and noise.

    python make_ms.py SOURCE.ms OUT.ms [options]

--ext is nominal: the tapered chains add up to 13/12 of it (3 gives 3.25 Jy). It prints the rows and the fluxes in Jy.
"""

import argparse

import numpy as np
from casacore.tables import table

p = argparse.ArgumentParser()
p.add_argument("src")
p.add_argument("out")
p.add_argument("--ext", type=float, default=0)
p.add_argument("--outside", type=float, default=0)
p.add_argument("--gain", type=float, default=0)
p.add_argument("--noise", type=float, default=1.0)
p.add_argument("--seed", type=int, default=1)
p.add_argument("--flat", action="store_true")
p.add_argument("--scale", type=float, default=1.0)
p.add_argument("--stride", type=int, default=4)
a = p.parse_args()
t = table(a.src, ack=False)
sel = t.query(
    f"ROWNUMBER() % 1 == 0 and int((TIME-{t.getcell('TIME', 0)})/8+0.5) % {a.stride} == 0"
)
sel.copy(a.out, deep=True).close()
sel.close()
t.close()
t = table(a.out, readonly=False, ack=False)
s = table(a.out + "/SPECTRAL_WINDOW", readonly=False, ack=False)
nc = s.getcol("CHAN_FREQ").shape[1]
f = 1.30e9 + 1.67e6 * np.arange(nc)
s.putcol("CHAN_FREQ", f[None])
s.putcol("CHAN_WIDTH", np.full((1, nc), 1.67e6))
s.close()
uvw = t.getcol("UVW")
n = len(uvw)
if a.flat:
    uvw[:, 2] = 0
    t.putcol("UVW", uvw)
r = np.random.default_rng(a.seed)
A = np.pi / 180 / 3600
N = 1500
S = 0.0003 * (1 - r.random(N)) ** (-1 / 1.0)
S = np.minimum(S, 0.3) * a.scale
half = 0.95 * 1800 * A  # +-0.475 deg
l = r.uniform(-half, half, N) * 0.98
m = r.uniform(-half, half, N) * 0.98
src = [(S[i], l[i], m[i], 0) for i in range(N)]
if a.ext:  # tailed galaxies: chains of Gaussians
    for k in range(6):
        l0, m0 = r.uniform(-600, 600, 2) * A
        th = r.uniform(0, 2 * np.pi)
        tot = a.ext / 6
        for j in range(12):
            d = (20 * j) * A
            src.append(
                (
                    tot / 12 * 2 * (1 - j / 12),
                    l0 + d * np.cos(th),
                    m0 + d * np.sin(th),
                    (8 + 4 * j) * A,
                )
            )
if a.outside:
    for k in range(4):
        rr = r.uniform(2400, 3600) * A
        th = r.uniform(0, 2 * np.pi)
        src.append((a.outside / 4, rr * np.cos(th), rr * np.sin(th), 0))
src = np.array(src)
import numba


@numba.njit(parallel=True, fastmath=True)
def dft(uvw, src, f):
    o = np.zeros((len(uvw), len(f)), np.complex128)
    for i in numba.prange(len(uvw)):
        for q in range(len(f)):
            u, v, w = uvw[i] * f[q] / 299792458.0
            re = 0.0
            im = 0.0
            for k in range(src.shape[0]):
                S, l, m, g = src[k]
                nn = np.sqrt(1 - l * l - m * m)
                ph = 2 * np.pi * (u * l + v * m + w * (nn - 1))
                e = (
                    S * np.exp(-2 * (np.pi * g) ** 2 * (u * u + v * v) * 1.0)
                    if g > 0
                    else S
                )
                re += e * np.cos(ph)
                im += e * np.sin(ph)
            o[i, q] = re + 1j * im
    return o


V = dft(uvw, src, f)
if a.gain:
    a1 = t.getcol("ANTENNA1")
    a2 = t.getcol("ANTENNA2")
    g = 1 + a.gain * (r.normal(size=64) + 1j * r.normal(size=64))
    V *= (g[a1] * g[a2].conj())[:, None]
# noise per visibility such that natural Stokes I image noise = noise*0.1 mJy
sig = a.noise * 1e-4 * np.sqrt(n * 2)
D = np.zeros((n, len(f), 4), np.complex64)
for cor in (0, 3):
    D[:, :, cor] = V + sig * (r.normal(size=V.shape) + 1j * r.normal(size=V.shape))
t.putcol("DATA", D)
t.close()
np.save(a.out + ".src.npy", src)
ext = src[src[:, 3] > 0, 0].sum()
print(
    f"{a.out}: {n} rows; points {S.sum():.3f} Jy, extended {ext:.3f}, "
    f"outside {a.outside:.3f}, all {src[:, 0].sum():.3f}"
)
