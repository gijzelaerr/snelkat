#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #540: the ten synthetic MSs of research/weights-sigma-540.md section 2.

python make540.py OUTDIR      (from the repository root; [meerkat] extra
                               and python-casacore, for mvftoms.py)
"""

import subprocess
import sys
from pathlib import Path

from snel import meerkat
from snel.core_cli import main as snel

sys.path.insert(0, "tests")
import test_sdp_cal_395 as archive

MVFTOMS = {"plain": [], "av": ["--dumptime", "32", "--chanbin", "4"], "cal": ["--applycal", "l1"]}  # fmt: skip
INGEST = {"snel": [], "snelav": ["--chanbin", "4"]}


def main(root):
    root = Path(root)
    for band in ("L", "UHF"):
        fx = meerkat.write_synthetic_mvf(
            root / band, n_ants=4, n_dumps=12, n_chans=24, dump_chunk=4,
            chan_chunk=8, band=band, cal_products=archive._spec(),
        )  # fmt: skip
        for name, args in MVFTOMS.items():
            out = str(root / f"{band}-{name}.ms")
            subprocess.run(
                ["mvftoms.py", fx["rdb"], "-o", out, "-f", *args], check=True
            )
        for name, args in INGEST.items():
            snel(["ingest", fx["rdb"], str(root / f"{band}-{name}.ms"), *args])


if __name__ == "__main__":
    main(sys.argv[1])
