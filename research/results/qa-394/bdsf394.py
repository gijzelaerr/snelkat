#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""PyBDSF 1.14.1 at its defaults (3 sigma islands, 5 sigma peaks) on each
IMAGE: writes IMAGE.srl.fits. Runs in PyBDSF's own environment. With
`--thresh ISL,PIX` other thresholds, written to IMAGE.ISL-PIX.srl.fits.

    python bdsf394.py [--thresh ISL,PIX] IMAGE [IMAGE ...]
"""

import sys

import bdsf

if __name__ == "__main__":
    paths, isl, pix, tag = sys.argv[1:], 3.0, 5.0, ""
    if paths[0] == "--thresh":
        isl, pix = map(float, paths[1].split(","))
        paths, tag = paths[2:], f".{isl:g}-{pix:g}"
    for path in paths:
        im = bdsf.process_image(path, thresh_isl=isl, thresh_pix=pix, quiet=True)
        im.write_catalog(
            outfile=path + tag + ".srl.fits",
            format="fits",
            catalog_type="srl",
            clobber=True,
        )
