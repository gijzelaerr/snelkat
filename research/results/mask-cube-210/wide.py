# SPDX-License-Identifier: MIT
"""Multiscale scales of channels cleaned separately, no mask: GeMClean against
WSClean 3.7 on 0.9-1.6 GHz (research/mask-cube-210.md section 6). Run from the
repository root: python wide.py WSCLEAN"""

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "sim210", "research/results/mask-cube-210/sim210.py"
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
s = m.s226
s.NANT, s.DUMP, s.NDUMP = 64, 960.0, 16
uvw, a1, a2, t, xyz, ra = s.track()
f = 0.9e9 + 1e8 * np.arange(8)
d = Path("wide-210")
d.mkdir(exist_ok=True)
rng = np.random.default_rng(5)
n = 0.02 * (
    rng.standard_normal((len(uvw), 8, 2)) + 1j * rng.standard_normal((len(uvw), 8, 2))
)
q = (uvw[:, :2] ** 2).sum(1)[:, None] * (f / s.C) ** 2
sig = np.radians(30 / 3600) / 2.355
ms = s.write_ms(
    d / "x.ms",
    uvw,
    a1,
    a2,
    t,
    xyz,
    ra,
    f,
    1e8,
    (np.exp(-2 * (np.pi * sig) ** 2 * q))[..., None] + n,
)
c = [
    "-size",
    "512",
    "512",
    "-scale",
    "2asec",
    "-weight",
    "briggs",
    "0",
    "-niter",
    "2000",
    "-mgain",
    "0.8",
    "-abs-threshold",
    "0.005",
    "-multiscale",
    "-data-column",
    "DATA",
    "-no-update-model-required",
    "-wgridder-accuracy",
    "1e-6",
]
e = os.environ | {"OPENBLAS_NUM_THREADS": "1"}


def run(cmd):
    return subprocess.run(
        list(map(str, cmd)), capture_output=True, text=True, env=e, check=True
    ).stdout


g = [sys.executable, "-m", "snel.gemclean"]
w = [sys.argv[1], *m.WS]
L = lambda o: re.findall(r"cale (\d+)(?: px)?, bias", o)
print("g cube", L(run([*g, *c, "-channels-out", 8, "-name", d / "g", ms])))
for k in (0, 7):
    print(
        "g single",
        k,
        L(run([*g, *c, "-channel-range", k, k + 1, "-name", d / f"g{k}", ms])),
    )
o = run([*w, *c, "-channels-out", 8, "-name", d / "w", ms])
print("w cube", L(o))
from astropy.io import fits

R = lambda p: fits.getdata(p).squeeze().astype(float)
for k in (0, 7):
    a, b, x = (
        R(d / f"g-000{k}-image.fits"),
        R(d / f"g{k}-image.fits"),
        R(d / f"w-000{k}-image.fits"),
    )
    print(
        k,
        "peak",
        x.max(),
        "cube-ws",
        abs(a - x).max(),
        "single-ws",
        abs(b - x).max(),
        "model flux",
        R(d / f"g-000{k}-model.fits").sum(),
        R(d / f"g{k}-model.fits").sum(),
        R(d / f"w-000{k}-model.fits").sum(),
    )
