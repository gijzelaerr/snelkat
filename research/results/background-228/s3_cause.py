# SPDX-License-Identifier: MIT
"""Why S3 gave a gain ratio of 0.83 at 10 r½ (background-228.md, section 9).

    python s3_cause.py S3/tsp1-noise.ms > s3_cause.txt

The noiseless background of S3 at 1,500 positions and their controls, from every
15th integration: with S3's own antenna errors and two other draws, for the whole
modelled sky, its point sources only and its extended sources only."""

import sys

import measure
import numpy as np
import simulate
from snel import core_model, core_ms
from snel import lightcurve as lc
from snel import simtruth as st

COUNT, STEP = 1500, 15
RING = (2, 3, 4)  # 5, 10 and 25 r½


def main(ms):
    freq, _, _ = core_model.band(ms, 3)
    _, sels = measure.selection(ms, 3)
    sim = simulate.ts_p1()
    comps = sim.static_sky(sim.design("tsp1-noise"))
    skies = {
        "whole sky": comps,
        "point sources": [c for c in comps if c["kind"] == "point"],
        "extended sources": [c for c in comps if c["kind"] != "point"],
    }
    # S3's draw comes first
    seeds = simulate.SEED["S3"], 1, 2
    errors = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        errors.append(rng.normal(size=64) + 1j * rng.normal(size=64))
    cells = {}
    with core_ms.open_table(ms) as t:
        some = np.concatenate(sels[::50])
        r_half = measure.half_radius(t.getcol_rows("UVW", some), freq)
        points, _, offsets = measure.layout(measure.Blank(), r_half, 7, COUNT)
        near = (points[:, None, None] + offsets[None, RING, :]).reshape(-1, 2)
        lm = np.concatenate([points, near])
        rows = np.concatenate(sels[::STEP])
        uvw = t.getcol_rows("UVW", rows)
        a, b = t.getcol_rows("ANTENNA1", rows), t.getcol_rows("ANTENNA2", rows)
    ones = np.ones((len(rows), len(freq)), np.float32)
    leak = measure.beam(uvw, freq, ones, offsets[list(RING)].reshape(-1, 2))
    leak = leak.reshape(len(RING), -1).mean(axis=1)
    for name, sky in skies.items():
        vis = st._predict(uvw, freq, st._component_arrays(sky))
        for k, error in enumerate(errors):
            wrong = (error[a] + error[b].conj())[:, None] * vis
            flux = lc.dft(uvw, freq, wrong.astype(np.complex64), ones, lm)[0]
            f = flux[:COUNT]
            c = flux[COUNT:].reshape(COUNT, len(RING), -1).mean(axis=2)
            ratio = measure.rms((f[:, None] - c) / (1 - leak), axis=0) / measure.rms(f)
            cells[name, k] = ratio
            print(f"{name:17s} errors {seeds[k]:<9d} gain ratio at 5, 10, 25 r½: "
                  + " ".join(f"{v:.3f}" for v in ratio), flush=True)  # fmt: skip


if __name__ == "__main__":
    main(sys.argv[1])
