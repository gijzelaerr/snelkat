# SPDX-License-Identifier: MIT
"""Additional f32 precision screen on the O105 seed. Outside the frozen ledger."""

import json
from dataclasses import replace

import _core
import gates
from products import declare_small, m4, products
from reference import direct
from test_contract import fixture


def probe(eps):
    case = fixture(eps=eps)
    case.z = case.z.astype("c8")
    case.kw["wgt"] = case.kw["wgt"].astype("f4")
    case.sky = case.sky.astype("f4")
    ref, _, _ = direct(case)
    small = declare_small(case, ref)
    rounded = {k: ref[k].astype("c8" if k == "V" else "f4") for k in "DPV"}

    def metrics(arrays):
        return {k: gates.error(ref[k], arrays[k], arrays[k].dtype) for k in "DPV"}

    report = {"seed": 3, "eps": eps, "rounded_direct": metrics(rounded)}
    for mode in ("control", "planned", "order", "simd"):
        _core.experiment(mode, 4)
        result, plan, _ = products(m4, case)
        err = metrics(result)
        report[mode] = {
            "plan": plan,
            "errors": err,
            "passed": all(gates.decide(e, eps)[0] == "passed" for e in err.values()),
            "dots": gates.adjoint(
                case.sky, result["pairedD"], result["V"], case.z, plan, small=small
            ),
            "hashes": [gates.digest(x) for x in result.values()],
        }
    assert report["order"]["hashes"] == report["simd"]["hashes"]
    p = report["simd"]["plan"]
    # Same rounded data, same row, same padding. Only change the working
    # precision, then restore the requested output type before scoring.
    wide = replace(
        case,
        sky=case.sky.astype("f8"),
        z=case.z.astype("c16"),
        kw=case.kw | {"kernel": (p["kernel_index"], p["nu"], p["nv"])},
    )
    data, plan, _ = products(m4, wide)
    assert plan == p
    report["double_rounded"] = metrics(
        {k: data[k].astype(rounded[k].dtype) for k in rounded}
    )
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    print("# SPDX-License-Identifier: MIT")
    for request in (1e-4, 1e-5, 1e-6, 1e-7, 1e-8):
        probe(request)
