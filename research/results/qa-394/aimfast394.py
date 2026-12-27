#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""aimfast's own cross-match (1.5.3, run as a tool in PyBDSF's environment) of
IMAGE.srl.fits with a reference catalogue: median offsets (image minus
catalogue, arcsec) and flux ratio, for score394.py's PyBDSF arm.

    python aimfast394.py REFERENCE.csv IMAGE [RADIUS]

REFERENCE has the columns RA, Dec (deg) and Total_flux (mJy).
"""

import csv
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from aimfast import aimfast
from astropy.table import Table


def main(reference, image, radius=10.0):
    srl = Table.read(image + ".srl.fits")
    with open(reference, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    # the reference in PyBDSF's own columns, so that aimfast reads it as it
    # reads the image's list: point sources, no errors
    ref = Table()
    n = len(rows)
    for name in srl.colnames:
        col = srl[name]
        kind = col.dtype.kind
        ref[name] = np.zeros(n, col.dtype) if kind in "if" else np.full(n, "S")
        ref[name].unit = col.unit
    ref["Source_id"] = np.arange(n)
    ref["RA"] = [float(r["RA"]) for r in rows]
    ref["DEC"] = [float(r["Dec"]) for r in rows]
    ref["Total_flux"] = [float(r["Total_flux"]) / 1e3 for r in rows]
    ref["Peak_flux"] = ref["Total_flux"]
    with tempfile.TemporaryDirectory() as d:
        path = str(Path(d) / "ref.fits")
        ref.write(path)
        flux, _, pos = aimfast.get_detected_sources_properties(
            path, image + ".srl.fits", tolerance=float(radius), all_sources=True
        )[:3]
    ratio = [float(v[0]) / float(v[2]) for v in flux.values()]
    ra, dec = zip(*((float(v[1]), float(v[2])) for v in pos.values()))
    rec = {"matched": len(ratio), "ra": float(np.median(ra))}
    rec |= {"dec": float(np.median(dec)), "ratio": float(np.median(ratio))}
    print("AIMFAST", json.dumps(rec))


if __name__ == "__main__":
    main(*sys.argv[1:])
