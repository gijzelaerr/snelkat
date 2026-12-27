# SPDX-License-Identifier: MIT
"""The three simulations of research/background-228.md section 6.

    python simulate.py S1|S2|S3 DIR

TS-P1's noise simulation (`examples/ts_p1_sim.py tsp1-noise`, 64 antennas, 64
channels, 450 integrations, exact MODEL_DATA) with a constant background added
to DATA: S1 nothing, S2 extended flux, S3 gain errors on the modelled sky."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
from snel import core_ms_write as tables
from snel import lightcurve as lc
from snel import simtruth as st

ROOT = Path(__file__).resolve().parents[3]
SIZE = 0.5  # the background's rms over the noise of one integration
SEED = {"S2": 20262291, "S3": 20262292}


def ts_p1():
    path = ROOT / "examples" / "ts_p1_sim.py"
    spec = importlib.util.spec_from_file_location("ts_p1_sim", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extended(rng):
    """300 Gaussians of 180 arcsec FWHM within 0.5 deg, fluxes of either sign."""
    r = 0.5 * st.DEG * np.sqrt(rng.uniform(size=300))
    a = rng.uniform(0, 2 * math.pi, 300)
    return [
        {"kind": "gaussian", "l": float(x), "m": float(y), "flux": float(f),
         "alpha": 0.0, "fwhm_arcsec": 180.0, "ref_freq_hz": 1.284e9, "p": 0.0}
        for x, y, f in zip(r * np.sin(a), r * np.cos(a), rng.normal(size=300))
    ]  # fmt: skip


def add(ms, which, sigma_snap):
    """Adds the background to DATA; returns its scale."""
    rng = np.random.default_rng(SEED[which])
    with tables.table(str(ms / "SPECTRAL_WINDOW")) as t:
        freq = t.getcol("CHAN_FREQ")[0]
    if which == "S2":
        arrays = st._component_arrays(extended(rng))
    else:
        error = rng.normal(size=64) + 1j * rng.normal(size=64)

    def background(t, start, n):
        uvw = t.getcol("UVW", start, n)
        if which == "S2":
            return st._predict(uvw, freq, arrays)
        a, b = t.getcol("ANTENNA1", start, n), t.getcol("ANTENNA2", start, n)
        return (error[a] + error[b].conj())[:, None] * t.getcol("MODEL_DATA", start, n)[
            ..., 0
        ]

    angle, r = rng.uniform(0, 2 * math.pi, 200), 0.3 * st.DEG
    lm = r * np.sqrt(rng.uniform(size=200)) * np.stack([np.sin(angle), np.cos(angle)])
    t = tables.table(str(ms), readonly=False)
    nbl = 2016
    middle = nbl * (t.nrows() // nbl // 2)
    vis = background(t, middle, nbl).astype(np.complex64)
    uvw = t.getcol("UVW", middle, nbl)
    flux = lc.dft(uvw, freq, vis, np.ones(vis.shape, np.float32), lm.T)[0]
    scale = SIZE * sigma_snap / float(np.sqrt(np.mean(flux**2)))
    for start in range(0, t.nrows(), 8 * nbl):
        n = min(8 * nbl, t.nrows() - start)
        data = t.getcol("DATA", start, n)
        extra = (scale * background(t, start, n)).astype(np.complex64)
        data[..., 0] += extra
        data[..., 3] += extra
        t.putcol("DATA", data, start, n)
    t.close()
    return scale


def main(which, out):
    sim = ts_p1()
    args = type("Args", (), {"case": "tsp1-noise", "outdir": out, "ntime": sim.NTIME,
                                 "nant": None, "nchan": sim.NCHAN, "noiseless": False})  # fmt: skip
    ms = sim.generate(args)
    if which != "S1":
        print("scale", add(ms, which, sim.sigma_snap(sim.design("tsp1-noise"))))


if __name__ == "__main__":
    main(*sys.argv[1:])
