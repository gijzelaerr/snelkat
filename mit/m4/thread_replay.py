# SPDX-License-Identifier: MIT
"""O75–77 fresh-process checks on five raw products in both precisions."""

import json
import sys

import _core
import core_wgridder as op
import gates
import numpy as np
from products import declare_small, products
from reference import direct
from test_contract import fixture


def trial(single, flat, workers):
    a = fixture(seed=8, eps=1e-4 if single else 1e-9, wmax=55.0)
    if single:
        a.z = a.z.astype("c8")
        a.sky = a.sky.astype("f4")
        a.kw["wgt"] = a.kw["wgt"].astype("f4")
    a.kw.update(
        center_x=0.003,
        center_y=-0.012,
        flip_v=True,
        flip_w=True,
        do_wgridding=not flat,
        divide_by_n=True,
    )
    a.kw["uvw"][::3, :2] = 0
    a.kw["mask"] = np.resize(np.array([2, 0, 1, 3, 1], "u1"), a.z.shape)
    ref, _, _ = direct(a)
    small = declare_small(a, ref)
    result = {}
    baseline = {}

    def evaluate(mode):
        n = _core.experiment(mode, workers)
        assert n == (workers if mode in ("tiles", "simd") else 1)
        values, plan, di = products(op, a)
        dots = gates.adjoint(
            a.sky, values["pairedD"], values["V"], a.z, plan, small=small
        )
        assert dots["passed"] and dots["metamorphic"]
        result[mode] = {
            "plan": plan,
            "dirty": di,
            "diagnostic": _core.diagnostics(),
            "status": 0,
            "dot": dots,
            "hashes": {k: gates.digest(x) for k, x in values.items()},
        }
        return values

    for mode in ("planned", "order"):
        baseline[mode] = [evaluate(mode), evaluate(mode)]
        first, second = baseline[mode]
        assert all(gates.bits(x, second[k]) for k, x in first.items())
    plan = result["order"]["plan"]
    assert plan == result["planned"]["plan"]
    frozen = {
        k: gates.order_envelope(
            [x[k] for x in baseline["planned"]],
            [x[k] for x in baseline["order"]],
            result["order"]["diagnostic"],
            plan,
        )
        for k in baseline["order"][0]
    }
    for mode in ("tiles", "simd"):
        for k, value in evaluate(mode).items():
            assert gates.bits(value, baseline["order"][0][k])
            assert gates.within_envelope(
                frozen[k], baseline["planned"][0][k], value, plan
            )
            assert (
                gates.decide(gates.error(ref[k[-1]], value, value.dtype), a.eps)[0]
                == "passed"
            )
        assert result[mode]["plan"] == plan
    return result


if __name__ == "__main__":
    n = int(sys.argv[1])
    print(
        json.dumps(
            [trial(s, f, n) for s in (False, True) for f in (False, True)],
            sort_keys=True,
            allow_nan=False,
            separators=(",", ":"),
        )
    )
