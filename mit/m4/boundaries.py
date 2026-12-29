# SPDX-License-Identifier: MIT
"""Additional public validation calls, without reading or matching table numbers."""

import core_wgridder as scalar
import numpy as np
from replay import limits

base = {
    "uvw": np.ones((1, 3)),
    "freq": np.array([1e9]),
    "vis": np.ones((1, 1), complex),
    "npix_x": 32,
    "npix_y": 24,
    "pixsize_x": 0.003,
    "pixsize_y": 0.002,
    "epsilon": 1e-9,
}


def outcome(api, kw):
    try:
        d = api.vis2dirty(**kw)
        return "finite" if np.isfinite(d).all() else "nonfinite"
    except (ValueError, TypeError, RuntimeError) as exc:
        return f"{type(exc).__name__} {exc}"


cases = {
    "narrow": {"sigma_min": 1.1, "sigma_max": 1.2},
    "narrow-loose": {"sigma_min": 1.1, "sigma_max": 1.2, "epsilon": 1e-4},
    "high": {"sigma_min": 3.0, "sigma_max": 4.0},
    "fixed": {"sigma_min": 2.0, "sigma_max": 2.0},
    "no-padding": {"kernel": (0, 32, 24)},
    "automatic": {"kernel": (-1, 3, 3)},
    "empty-override": {"kernel": (10**8, 3, 3), "wgt": np.zeros((1, 1))},
    "flat": {"do_wgridding": False, "epsilon": 1e-14},
    "empty": {"epsilon": 1e-14, "wgt": np.zeros((1, 1))},
    "forced": {"epsilon": 1e-14, "kernel": (0, 64, 64)},
    "bad-cell": {"pixsize_x": np.nan},
    "bad-epsilon": {"epsilon": np.nan},
    "infinite-cell": {"pixsize_x": np.inf},
    "infinite-center": {"center_x": np.inf},
    "nan-center": {"center_y": np.nan},
    "nan-freq": {"freq": np.array([np.nan])},
    "inf-freq": {"freq": np.array([np.inf])},
}

if __name__ == "__main__":
    print("# SPDX-License-Identifier: MIT")
    for name, patch in cases.items():
        print(
            name,
            *(outcome(api, base | patch) for api in (limits.wheel, scalar)),
            sep=" | ",
        )
