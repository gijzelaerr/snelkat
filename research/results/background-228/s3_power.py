# SPDX-License-Identifier: MIT
"""The gain ratios of S3 from the uv spectrum of its residual alone
(background-228.md, section 9): no positions, no light curves.

    python s3_power.py S3/tsp1-noise.ms > s3_power.txt

The background's visibilities are summed in uv cells of 45 wavelengths. With P
the power of the sums, a ring reference leaves sum(P |1 - r(u)|^2) / sum(P) /
(1 - L)^2 of the offsets' power, r(u) = the mean phase factor of the 8 controls.
"constant errors" is S3; "a random sign per row" has the same visibilities with
the errors no longer constant in time."""

import sys

import measure
import numpy as np
import simulate
from snel import core_model, core_ms
from snel import simtruth as st

CELL = 45.0
STEP = 15


def spectrum(uvw, freq, vis):
    """(uv of the filled cells, power of the summed visibilities)."""
    uv = (uvw[:, None, :2] * (freq / st.C)[None, :, None]).reshape(-1, 2)
    v = vis.ravel()
    k = np.rint(uv / CELL).astype(np.int64)
    flip = k[:, 0] < 0  # a real image: V(-u) = conj V(u)
    k[flip], v = -k[flip], np.where(flip, v.conj(), v)
    code = k[:, 0] * 100_000 + k[:, 1] + 50_000
    cells, index = np.unique(code, return_inverse=True)
    total = np.bincount(index, v.real) + 1j * np.bincount(index, v.imag)
    u = np.stack([cells // 100_000, cells % 100_000 - 50_000], axis=1) * CELL
    return u, np.abs(total) ** 2


def main(ms):
    freq, _, _ = core_model.band(ms, 3)
    _, sels = measure.selection(ms, 3)
    sim = simulate.ts_p1()
    sky = sim.static_sky(sim.design("tsp1-noise"))
    rng = np.random.default_rng(simulate.SEED["S3"])
    error = rng.normal(size=64) + 1j * rng.normal(size=64)
    with core_ms.open_table(ms) as t:
        some = np.concatenate(sels[::50])
        r_half = measure.half_radius(t.getcol_rows("UVW", some), freq)
        rows = np.concatenate(sels[::STEP])
        uvw = t.getcol_rows("UVW", rows)
        a, b = t.getcol_rows("ANTENNA1", rows), t.getcol_rows("ANTENNA2", rows)
    vis = st._predict(uvw, freq, st._component_arrays(sky))
    wrong = (error[a] + error[b].conj())[:, None] * vis
    sign = np.random.default_rng(5).choice([-1.0, 1.0], len(rows))[:, None]
    ones = np.ones(vis.shape, np.float32)
    for name, v in (
        ("constant errors", wrong),
        ("a random sign per row", sign * wrong),
    ):
        u, power = spectrum(uvw, freq, v)
        order = np.argsort(np.hypot(*u.T))
        half = np.hypot(*u[order].T)[
            np.searchsorted(np.cumsum(power[order]), power.sum() / 2)
        ]
        out = []
        for f in measure.RINGS:
            offsets = measure.ring(f * r_half)
            leak = measure.beam(uvw, freq, ones, offsets).mean()
            # averaged over the direction of the uv vector, as over the sky
            r = np.exp(2j * np.pi * (u @ offsets.T)).mean(axis=1)
            left = (power * np.abs(1 - r) ** 2).sum() / power.sum()
            out.append(np.sqrt(left) / (1 - leak))
        print(
            f"{name:22s} half of the power within {half:6.0f} wavelengths; gain ratio "
            f"at {measure.RINGS}: " + " ".join(f"{x:.3f}" for x in out),
            flush=True,
        )


if __name__ == "__main__":
    main(sys.argv[1])
