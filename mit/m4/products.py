# SPDX-License-Identifier: MIT
"""Produce raw, unnormalised products. A test can save these for independent scoring."""

import json
import sys
from pathlib import Path

import core_wgridder as m4
import numpy as np
from cases import GEOMETRIES, SETTINGS, controls, ledger, points, signs
from reference import direct, high
from replay import limits


def products(api, case):
    kw = dict(case.kw)
    if "wgt2" in kw:
        kw["wgt"] = kw["wgt"] * kw.pop("wgt2")
    d, di = api.vis2dirty(**kw, vis=case.z, **case.dims, return_info=True)
    p = api.vis2dirty(**kw, vis=np.ones_like(case.z), **case.dims)
    paired, psf, info = api.dirty_psf(
        **case.kw, vis=case.z, **case.dims, single=case.single, return_info=True
    )
    v = api.dirty2vis(**kw, dirty=case.sky)
    return {"D": d, "P": p, "pairedD": paired, "pairedP": psf, "V": v}, info, di


def group(which):
    if which.startswith("large-"):
        yield ledger("large", float(which[6:]))
    elif which == "T":
        yield from points()
    elif which == "I":
        yield from signs()
    elif which == "wide-ordinary":
        for eps in SETTINGS[:-1]:
            yield ledger("widew", eps)
    elif which == "H":
        yield ledger("widew", 1e-12)
    elif which.startswith("controls"):
        for eps in SETTINGS:
            if which == "controls" or float(which[9:]) == eps:
                yield from controls(eps)
    else:
        for name in GEOMETRIES if which == "L" else [which]:
            for eps in SETTINGS:
                if name != "large" or eps != 1e-12:
                    yield ledger(name, eps)


def measure(case):
    ref, bounds, uncertainty = direct(case)
    # Predeclare from the direct sum alone, before either implementation runs.
    small = declare_small(case, ref)
    data = {"small": small, "uncertainty": uncertainty, "bounds": json.dumps(bounds)}
    data.update({"ref" + key: arr for key, arr in ref.items()})
    if (case.name, case.eps) == ("widew", 1e-12):
        hp, index = high(case)
        for key in hp:
            data["hp" + key] = hp[key]
            data["idx" + key] = np.array(index[key])
    for name, api in (("new", m4), ("old", limits.wheel)):
        values, plan, dirty_plan = products(api, case)
        data.update({name + key: arr for key, arr in values.items()})
        data[name + "plan"] = json.dumps(plan)
        data[name + "dirty_plan"] = json.dumps(dirty_plan)
    return data


def declare_small(case, ref):
    d, v = ref["D"], ref["V"]
    z = np.where(case.kw.get("mask", 1) == 0, 0, case.z).astype("c16")
    scale = max(
        np.linalg.norm(d) * np.linalg.norm(case.sky.astype("f8")),
        np.linalg.norm(v) * np.linalg.norm(z),
    )
    return bool(abs(np.sum(d * case.sky)) < 0.01 * scale)


def path(case):
    return Path("target") / f"{case.name}-{case.eps}.npz"


if __name__ == "__main__":
    for item in sys.argv[1:]:
        for case in group(item):
            np.savez(path(case), **measure(case))
            print("saved", path(case), flush=True)
