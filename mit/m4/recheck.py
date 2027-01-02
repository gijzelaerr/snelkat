# SPDX-License-Identifier: MIT
"""Final build, ordinary-domain replay against the frozen plane-order products."""

import json

import _core
import gates
import numpy as np
import order
from products import m4, path, products

if __name__ == "__main__":
    assert _core.experiment("simd", 4) == 4
    cases = sorted(
        order.inventory(), key=lambda a: (a.name != "widew", a.name == "large")
    )
    print("# SPDX-License-Identifier: MIT", flush=True)
    for case in cases:
        if (case.name, case.eps) == ("widew", 1e-12):
            continue  # separately calibrated H screen
        frozen = order.ROOT / ("limits-" + path(case).stem + ".txt")
        record = json.loads(frozen.read_text())
        arrays, p, d = products(m4, case)
        assert (p, d) == (record["proposed"]["plan"], record["proposed"]["dirty"])
        with np.load(order.result(case, "order")) as src:
            for k, x in arrays.items():
                assert gates.bits(src[k], x), (k, case.name, case.eps)
                assert gates.digest(x) == record["limits"][k]["hashes"][1]
        print(case.name, case.eps, "matched D P pairedD pairedP V", flush=True)
