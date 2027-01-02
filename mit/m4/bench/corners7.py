# SPDX-License-Identifier: MIT
"""Post hoc O69 diagnostic on test 2's dirty pixel subset. No timed calls."""

import json
import math
import sys
from pathlib import Path

import _core
import gates
import numpy as np
from bench.run import candidate
from bench.sizes7 import CASES, CELL, C, digest, generate, read


def probe(name):
    rows = read(Path(f"target/sizes7-{name}-0.0001-4.txt"))
    wheel, active = rows[:2]
    n = CASES[name][0]
    assert _core.experiment("simd", 4) == 4
    data = generate(name, 1e-4, active["nvis"])
    assert [digest(x) for x in data.values() if x is not None] == active["inputs"]
    plan = active["plans"][0]
    index, nu, nv = (plan[k] for k in ("kernel_index", "nu", "nv"))
    xyz = data["uvw"][:, None, :] * (data["freq"] / C)[None, :, None]
    u, v, w = xyz.reshape(-1, 3).T
    z = data["vis"].astype("c16").ravel()
    points = [(i, j) for i in (0, n - 1) for j in (0, n - 1)]
    points += [(n // 2, n // 2), (n // 3, n // 4)]
    reference = []
    for i, j in points:
        x, y = (i - n // 2) * CELL, -(j - n // 2) * CELL
        r = x**2 + y**2
        turns = u * x + v * y + w * (r / (1 + np.sqrt(1 - r)))
        reference.append(math.fsum((z * np.exp(2j * np.pi * turns)).real))
    ref = np.asarray(reference)
    del xyz, u, v, w, z, turns
    print(
        json.dumps(
            {
                "name": name,
                "points": points,
                "reference": reference,
                "wheel": wheel["subset"]["D"],
                "inputs": active["inputs"],
            }
        )
    )
    for label, shape, precision in (
        ("same", (nu, nv), "c8"),
        ("wide", (nu, nv), "c16"),
        ("extra_uv", (2 * n, 2 * n), "c8"),
    ):
        result, actual = candidate.vis2dirty(
            **(data | {"vis": data["vis"].astype(precision, copy=False)}),
            pixsize_x=CELL,
            pixsize_y=CELL,
            npix_x=n,
            npix_y=n,
            flip_v=True,
            flip_w=True,
            epsilon=1e-4,
            kernel=(index, *shape),
            return_info=True,
        )
        if label != "extra_uv":
            assert actual == plan
        samples = np.array([result[i, j] for i, j in points]).astype("f8")
        metrics = gates.error(ref, samples, ref.dtype)
        if label == "same":
            assert digest(result) == active["hashes"][0]
            assert metrics == active["subset"]["D"]
        report = {
            "arm": label,
            "plan": actual,
            "diagnostic": _core.diagnostics(),
            "hash": digest(result),
            "delta": (samples - ref).tolist(),
            "metrics": metrics,
        }
        if label == "wide":
            report["rounded"] = gates.error(
                ref, samples.astype("f4").astype("f8"), ref.dtype
            )
        print(json.dumps(report, allow_nan=False), flush=True)
        del result


if __name__ == "__main__":
    print("# SPDX-License-Identifier: MIT")
    probe(sys.argv[1])
