# SPDX-License-Identifier: MIT
"""Repeat glacier's synthetic f32 cases with a direct sum on the rounded inputs."""

import argparse
import sys
from pathlib import Path

import ducc0
import numpy as np

import snel

EPS = 1e-4
CASES = {
    # Name, rows, width, height, dx, dy, cx, cy, divide, uv limit, w factor.
    "base": (512, 128, 128, 2e-4, 2e-4, 0, 0, False, 500, 4),
    "shift": (512, 256, 256, 2e-4, 2e-4, 0.012, -0.007, False, 500, 4),
    "unequal": (512, 384, 160, 1.5e-4, 3.1e-4, -0.004, 0.009, False, 500, 4),
    "divn": (512, 256, 256, 1.2e-3, 1.2e-3, 0, 0, True, 500, 4),
    "widew": (512, 256, 256, 1.2e-3, 1.2e-3, 0, 0, True, 2000, 40),
    "cancel": (512, 128, 128, 2e-4, 2e-4, 0, 0, False, 500, 4),
    "large": (1024, 1024, 768, 1e-4, 1e-4, 0.003, 0.002, False, 500, 4),
}


def probe(ref, name):
    nr, nx, ny, dx, dy, cx, cy, divide, uv, factor = CASES[name]
    rng = np.random.default_rng(259)
    uvw = rng.uniform(-uv, uv, (nr, 3))
    uvw[:, 2] *= factor
    freq = np.linspace(0.9e9, 1.2e9, 4)
    shape = (nr, 4)
    vis = (rng.normal(size=shape) + 1j * rng.normal(size=shape)).astype("c8")
    w = rng.uniform(0.2, 1, shape).astype("f4")
    mask = (rng.random(shape) > 0.2).astype("u1")
    sky = np.zeros((nx, ny), "f4")
    if name == "cancel":
        sky[nx // 3 : nx // 3 + 2, ny // 4] = [1, -1]
    else:
        indices = rng.integers(0, nx * ny, 40)
        sky.ravel()[indices] = rng.normal(size=40)

    # Widen the rounded arrays before forming products for the reference.
    geom = dx, dy, cx, cy, divide
    w64 = w.astype("f8")
    d0 = ref.direct_dirty(uvw, freq, vis.astype("c16"), w64, mask, nx, ny, *geom)
    v0 = ref.direct_vis(uvw, freq, sky.astype("f8"), w64, mask, *geom)
    kw = dict(
        uvw=uvw,
        freq=freq,
        wgt=w,
        mask=mask,
        pixsize_x=dx,
        pixsize_y=dy,
        center_x=cx,
        center_y=cy,
        epsilon=EPS,
        do_wgridding=True,
        divide_by_n=divide,
    )
    for tool, api, extra in (
        ("wheel", ref.wheel, {}),
        ("ducc", ref.ducc, dict(flip_w=True, nthreads=1)),
    ):
        d = api.vis2dirty(**kw, **extra, vis=vis, npix_x=nx, npix_y=ny)
        v = api.dirty2vis(**kw, **extra, dirty=sky)
        dl = vl = None
        if name == "cancel":
            dl = abs(vis.astype("c16") * w64 * mask).sum()
            vl = (w64 * mask).max() * abs(sky.astype("f8")).sum()
        ed = ref.errs(d.astype("f8"), d0, dl)
        ev = ref.errs(v.astype("c16"), v0, vl)
        metric = "max_rel_sumabs" if name == "cancel" else "max_rel_peak"
        values = [e[k] / EPS for e in (ed, ev) for k in ("rms_rel", metric)]
        print(name, tool, *(f"{x:.6g}" for x in values), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", choices=CASES, nargs="+")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).parent.parent / "mit-m4-limits"))
    import limits_probe

    print(snel.__version__, ducc0.__version__, np.__version__)
    for case in args.cases:
        probe(limits_probe, case)
