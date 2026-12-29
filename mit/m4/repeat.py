# SPDX-License-Identifier: MIT
"""Verify a new scalar build against its earlier saved raw arrays, if present."""

import core_wgridder as op
import numpy as np
from cases import ledger
from gates import bits
from products import group, path, products


def compare(case):
    with np.load(path(case)) as data:
        arrays, _, _ = products(op, case)
        for name, y in arrays.items():
            if not bits(y, data["new" + name]):
                raise AssertionError((case.name, case.eps, name))


if __name__ == "__main__":
    print("# SPDX-License-Identifier: MIT")
    picked = [*group("I"), *group("T"), ledger("widew", 1e-12)]
    for case in picked:
        compare(case)
        print(case.name, case.eps, "matched D P pairedD pairedP V", flush=True)
