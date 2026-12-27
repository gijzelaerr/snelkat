# SPDX-License-Identifier: MIT
"""The exploratory numbers of research/polcal-target-97.md section 2, from the
amplitudes of CASA's tables in `explore_casa.json` (made by `explore_casa.py`,
a script with the paths of the container it ran in):

    python explore_check.py
"""

import json
from pathlib import Path

import numpy as np

d = json.loads(Path(__file__).with_name("explore_casa.json").read_text())
gain = (np.array(d["gpol2_real"]) + 1j * np.array(d["gpol2_imag"])).reshape(4, 16, 2)
weight = np.array(d["weight"]).reshape(4, 120, 2)
P, Q = np.triu_indices(16, 1)


def normed(a):
    return a / np.sqrt((a**2).mean())


def solve(r, w):
    """Weighted least squares a_p a_q = r over the baselines, by Gauss-Newton."""
    a = np.ones(16)
    for _ in range(100):
        jac = np.zeros((len(P), 16))
        jac[np.arange(len(P)), P], jac[np.arange(len(P)), Q] = a[Q], a[P]
        s = np.sqrt(w / w.max())
        a = a + np.linalg.lstsq(jac * s[:, None], (r - a[P] * a[Q]) * s, rcond=None)[0]
    return a


truth = normed(np.abs(gain).mean(0))
caracal = normed(np.array(d["gxyamp_caracal"]))
first = normed(np.array(d["gxyamp_phase_first_solnorm_false"]))
v = gain[:, P] * np.conj(gain[:, Q])
mean = np.abs((weight * v).sum(0)) / weight.sum(0)
predicted = normed(
    np.stack([solve(mean[:, h], weight.sum(0)[:, h]) for h in (0, 1)], 1)
)
for name, a, b in (
    ("CARACal's call against Gpol2", caracal, truth),
    ("phase-only Gpol first, against Gpol2", first, truth),
    ("CARACal's call against the prediction from the scan phases", caracal, predicted),
):
    xy = np.abs((a[:, 0] / a[:, 1]) / (b[:, 0] / b[:, 1]) - 1)
    print(f"{name}: X/Y median {np.median(xy):.2e}, largest {xy.max():.2e}; "
          f"amplitude largest {np.abs(a / b - 1).max():.2e}")  # fmt: skip
