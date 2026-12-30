# SPDX-License-Identifier: MIT
"""recipes.py on small images, for the trial run of chain.sh:

    python smoke.py RECIPES-ARGUMENTS...

Everything is recipes.py's own except the sizes: discs of 1' instead of 5',
images of 1024 instead of 4096 pixels, and a simulation of 120 channels and
6 integrations. Its figures decide nothing and are not a reading."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipes

recipes.RADIUS, recipes.APART = 60.0, 130.0
recipes.REAL = {**recipes.REAL, "size": 1024}
full = recipes.simulate


def simulate(args):
    return full(args, 120, 6, {**recipes.SIM, "size": 640})


recipes.simulate = simulate

if __name__ == "__main__":
    sys.exit(recipes.main())
