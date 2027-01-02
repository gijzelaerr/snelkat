# SPDX-License-Identifier: MIT
"""Forced 1.5 rows. Score every dirty pixel against rounded-input direct D."""

import json

import _core
import core_wgridder as api
import numpy as np


def fixture(seed, i):
    rng = np.random.default_rng([seed, i])
    nx, ny = map(int, rng.integers(10, 51, 2) * 2)
    count = (1, 4, 1, 2)[i % 4]
    dx, dy = rng.uniform(0.01, 0.2, 2) / [nx, ny]
    u, v, w = (
        rng.uniform(-1, 1, (3, count)) * np.array([0.45 / dx, 0.45 / dy, 700])[:, None]
    )
    vis = (rng.normal(size=count) + 1j * rng.normal(size=count)).astype("c8")
    x = ((np.arange(nx) - nx // 2) * dx)[:, None]
    y = ((np.arange(ny) - ny // 2) * dy)[None, :]
    r = x**2 + y**2
    q = -r / (1 + np.sqrt(1 - r))
    ref = sum(
        (z * np.exp(2j * np.pi * (a * x + b * y + c * q))).real
        for a, b, c, z in zip(u, v, w, vis, strict=True)
    )
    kw = {
        "uvw": np.stack([u, v, w], axis=1),
        "freq": np.array([299792458.0]),
        "npix_x": nx,
        "npix_y": ny,
        "pixsize_x": dx,
        "pixsize_y": dy,
    }
    return kw, vis[:, None], ref


def scan(seed, count):
    for index in (18, 22, 3, 26):
        width, pad, eps, *_ = api.kernel_row(index)
        assert pad == 1.5
        errors = []
        worst = {}
        for i in range(count):
            kw, z, ref = fixture(seed, i)
            nu, nv = [2 * ((3 * n + 3) // 4) for n in ref.shape]
            kw.update(epsilon=eps, kernel=(index, nu, nv))
            scale = np.abs(z.astype("c16")).sum()
            delta = abs(api.vis2dirty(**kw, vis=z) - ref) / scale
            peak = float(delta.max())
            if not errors or peak > max(errors):
                diag = _core.diagnostics()
                wide = api.vis2dirty(**kw, vis=z.astype("c16"))
                worst = {
                    "case": i,
                    "shape": ref.shape,
                    "nvis": z.size,
                    "pixel": list(
                        map(int, np.unravel_index(delta.argmax(), delta.shape))
                    ),
                    "peak": peak,
                    "wide_peak": float(abs(wide - ref).max() / scale),
                    "field_inverse": diag["field_inverse"],
                }
            errors.append(peak)
        print(
            json.dumps(
                {
                    "seed": seed,
                    "count": count,
                    "width": width,
                    "index": index,
                    "nominal": eps,
                    "above": int((np.array(errors) > eps).sum()),
                    "p99": np.quantile(errors, 0.99),
                    "worst": worst,
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    print("# SPDX-License-Identifier: MIT")
    assert _core.experiment("simd", 1) == 1
    for seed in (259, 7259):
        scan(seed, 1024)
