# SPDX-License-Identifier: MIT
"""Temporary (issue #756): which rounding does `b @ s` have under each kernel?"""

import itertools
import math

import numpy as np

r = np.random.default_rng(3)
b = r.uniform(-4000, 4000, (3000, 3))
s = r.normal(size=3)
got = b @ s
f = math.fma
seen = {}
for p in itertools.permutations(range(3)):
    n = "".join(map(str, p))
    rows = [[(float(v[q]), float(s[q])) for q in p] for v in b]
    ways = {
        "fused-fused": [f(*w[2], f(*w[1], w[0][0] * w[0][1])) for w in rows],
        "fused-plain": [f(*w[1], w[0][0] * w[0][1]) + w[2][0] * w[2][1] for w in rows],
        "plain-fused": [
            f(*w[2], w[0][0] * w[0][1] + w[1][0] * w[1][1]) for w in rows
        ],
        "plain": [w[0][0] * w[0][1] + w[1][0] * w[1][1] + w[2][0] * w[2][1] for w in rows],
    }
    for k, v in ways.items():
        seen[f"{k} {n}"] = int((np.array(v) != got).sum())
print("numpy", np.__version__, "b @ s is:", sorted((v, k) for k, v in seen.items())[:3])
