# SPDX-License-Identifier: MIT
"""How the offsets behave over the track (research/background-228.md section 11).
Post hoc: decides nothing.

    python dev_time.py curves.npz [curves.npz ...]
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import measure

for path in sys.argv[1:]:
    z = np.load(path)
    f = z["f"]
    s = measure.referenced(f, z["controls"], z["beams"], z["use"])[0, "I"]
    half = len(f) // 2
    print(path)
    for name, x in (("before", f), ("after", s)):
        a, b = x[:half].mean(axis=0), x[half:].mean(axis=0)
        y = x - x.mean(axis=0)
        lags = [
            np.median((y[k:] * y[:-k]).mean(axis=0) / np.square(y).mean(axis=0))
            for k in (1, 8, 30, 60)
        ]
        print(
            f"  {name:7s} spread {np.median(measure.spread(x)) * 1e3:.3f} mJy;"
            f" rms of the means: track {measure.rms(x.mean(axis=0)) * 1e3:.4f},"
            f" halves {measure.rms(np.r_[a, b]) * 1e3:.4f} mJy;"
            f" correlation of the halves {np.corrcoef(a, b)[0, 1]:.2f};"
            f" autocorrelation at 1, 8, 30, 60 integrations"
            f" {' '.join(f'{v:.2f}' for v in lags)}"
        )
