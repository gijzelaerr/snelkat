# SPDX-License-Identifier: MIT
"""Frozen synthetic inputs. Never consult a measured output to choose a case."""

import itertools
from dataclasses import dataclass, replace

import numpy as np
from replay import load

SETTINGS = (1e-4, 1e-6, 1e-9, 1e-12)
GEOMETRIES = load("rounded")["CASES"]


@dataclass
class Case:
    name: str
    kw: dict
    z: np.ndarray
    sky: np.ndarray
    cancel: tuple = ()

    @property
    def dims(self):
        return {"npix_x": self.sky.shape[0], "npix_y": self.sky.shape[1]}

    @property
    def single(self):
        return self.sky.dtype == np.float32

    @property
    def eps(self):
        return self.kw["epsilon"]


def ledger(name, eps):
    nr, nx, ny, dx, dy, cx, cy, divide, limit, factor = GEOMETRIES[name]
    rng = np.random.default_rng(259)
    u = rng.uniform(-limit, limit, (nr, 3))
    u[:, 2] *= factor
    shape = (nr, 4)
    z = rng.normal(size=shape) + 1j * rng.normal(size=shape)
    w = rng.uniform(0.2, 1, shape)
    m = (rng.random(shape) > 0.2).astype("u1")
    x = np.zeros((nx, ny))
    if name == "cancel":
        x[nx // 3 : nx // 3 + 2, ny // 4] = [1, -1]
    else:
        ix = rng.integers(0, x.size, 40)
        x.flat[ix] = rng.normal(size=40)
    if eps == 1e-4:
        z, w, x = z.astype("c8"), w.astype("f4"), x.astype("f4")
    kw = {
        "uvw": u,
        "freq": np.linspace(0.9e9, 1.2e9, 4),
        "pixsize_x": dx,
        "pixsize_y": dy,
        "center_x": cx,
        "center_y": cy,
        "divide_by_n": divide,
        "wgt": w,
        "mask": m,
        "epsilon": eps,
    }
    return Case(name, kw, z, x, ("D", "V") if name == "cancel" else ())


def points():
    for mult, eps in itertools.product((1, 32), (1e-4, 1e-6, 1e-10, 1e-12)):
        if mult == 32 and eps == 1e-12:
            continue
        a = ledger("base", eps)
        a.kw["uvw"][:, 2] *= mult
        a.sky.fill(0)
        a.sky[7, 18] = 1
        yield replace(a, name=f"T{mult}")


def signs():
    g = load("interface")
    for bits in itertools.product((False, True), repeat=5):
        kw = dict(
            g["base"],
            center_x=g["CX"],
            center_y=g["CY"],
            mask=g["mask"],
            wgt=g["weights"],
        )
        kw.update(
            zip(
                ("do_wgridding", "divide_by_n", "flip_u", "flip_v", "flip_w"),
                bits,
                strict=True,
            )
        )
        yield Case("I" + "".join(str(int(b)) for b in bits), kw, g["data"], g["sky"])


def controls(eps):
    a = ledger("base", eps)
    for i, j in [(64, 64), (0, 0), (0, 127), (127, 0), (127, 127), (7, 18)]:
        x = np.zeros_like(a.sky)
        x[i, j] = 1
        yield replace(a, name=f"source-{i}-{j}", sky=x)
    x = np.random.default_rng(259).normal(size=a.sky.shape).astype(a.sky.dtype)
    yield replace(a, name="dense", sky=x)
    yield replace(a, name="zero-sky", sky=x * 0)

    def change(label, **kw):
        return replace(a, name=label, kw=a.kw | kw)

    for factor in (0, 1, -1):
        u = a.kw["uvw"].copy()
        u[:, 2] = factor * abs(u[:, 2])
        yield change(f"w{factor}", uvw=u)
    yield change("flat", do_wgridding=False)
    for axis in "uvw":
        yield change("flip-" + axis, **{"flip_" + axis: True})
    yield change("shifted", center_x=0.012, center_y=-0.007)
    yield change("no-shift", allow_nshift=False)
    for v in (-1, 0):
        w = a.kw["wgt"].copy()
        w[::2] *= v
        yield change(f"weights-{v}", wgt=w)
    yield change("blank", wgt=np.zeros_like(w))
    m = a.kw["mask"]
    yield change("mask2", mask=m * 2)
    yield change("empty", mask=m * 0)
    for v in (0, np.nan):
        z = a.z.copy()
        z[tuple(np.argwhere(m == int(v == 0))[0])] = v
        yield replace(a, name=f"data-{v}", z=z)
    for fu, fv, fw in itertools.product((False, True), repeat=3):
        if sum((fu, fv, fw)) >= 2:
            yield change(
                f"combined-{int(fu)}{int(fv)}{int(fw)}", flip_u=fu, flip_v=fv, flip_w=fw
            )
