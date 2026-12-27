#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""PyBDSF 1.14.1 at its defaults (3 sigma islands, 5 sigma peaks) on each
IMAGE: writes IMAGE.srl.fits. Runs in PyBDSF's own environment.

    python bdsf394.py IMAGE [IMAGE ...]
"""

import sys

import bdsf

if __name__ == "__main__":
    for path in sys.argv[1:]:
        im = bdsf.process_image(path, thresh_isl=3.0, thresh_pix=5.0, quiet=True)
        im.write_catalog(
            outfile=path + ".srl.fits", format="fits", catalog_type="srl", clobber=True
        )
