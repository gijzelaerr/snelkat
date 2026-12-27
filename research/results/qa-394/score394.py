#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md section 3): `snel qa`'s own finder
against PyBDSF's source list, on the same image and reference catalogue.

    python score394.py CATALOGUE IMAGE [IMAGE ...] [--survey racs]

CATALOGUE is a file `snel qa` reads, or `sim` for each IMAGE's own .csv
(sim394.py). Each IMAGE needs IMAGE.srl.fits (bdsf394.py). JSON on stdout;
exit 1 when a gate fails.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from snel import qa

LIMITS = {"offset_arcsec": 0.05, "flux_ratio": 0.01, "faint_flux_ratio": 0.05}
FAINT = 10.0  # catalogue flux below this many sigma (the same split for both)


def read(image, cat, survey, sources):
    rec = qa.qa(image, sources=sources, catalogues=[(survey, cat)])
    c = rec["catalogues"][0]
    m = c["matches"]
    ratio = np.array([x["flux_ratio"] for x in m])
    flux = np.array([x["catalogue_flux_jy"] for x in m])
    return {
        "sources": rec["sources"]["count"],
        "matched": c["matched"],
        "ra": c["offset_ra_arcsec"]["median"],
        "dec": c["offset_dec_arcsec"]["median"],
        "ratio": c["flux_ratio"]["median"],
        "faint_n": int((flux < FAINT * rec["rms_jy"]).sum()),
        "faint_ratio": float(np.median(ratio[flux < FAINT * rec["rms_jy"]])),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("catalogue")
    p.add_argument("image", nargs="+", type=Path)
    p.add_argument("--survey", default="racs")
    a = p.parse_args()
    out, ok = [], True
    for im in a.image:
        cat = im.with_suffix(".csv") if a.catalogue == "sim" else a.catalogue
        own = read(im, cat, a.survey, None)
        ref = read(im, cat, a.survey, Path(str(im) + ".srl.fits"))
        gates = {
            "Q1_offsets": max(abs(own[k] - ref[k]) for k in ("ra", "dec"))
            <= LIMITS["offset_arcsec"],
            "Q2_flux": abs(own["ratio"] - ref["ratio"]) <= LIMITS["flux_ratio"],
            "Q3_faint": abs(own["faint_ratio"] - ref["faint_ratio"])
            <= LIMITS["faint_flux_ratio"],
        }
        ok &= all(gates.values())
        out.append({"image": im.name, "snel": own, "pybdsf": ref, "gates": gates})
    print(json.dumps({"limits": LIMITS, "images": out, "pass": bool(ok)}, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
