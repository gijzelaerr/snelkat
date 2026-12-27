#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md section 3): `snel qa`'s own finder
against PyBDSF's source list, on the same image and reference catalogue.

    python score394.py CATALOGUE IMAGE [IMAGE ...] [--survey racs]
        [--thresh ISL,PIX]

CATALOGUE is a file `snel qa` reads, or `sim` for each IMAGE's own .csv
(sim394.py). Each IMAGE needs IMAGE.srl.fits (bdsf394.py), or
IMAGE.ISL-PIX.srl.fits with `--thresh` (amendment 1: gate Q3 is then reported
only, and Q4, for simulated images, is added). JSON on stdout; exit 1 when a gate fails.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from snel import qa

LIMITS = {"offset_arcsec": 0.05, "flux_ratio": 0.01, "faint_flux_ratio": 0.05}
RA_DEC = ("catalogue_ra_deg", "catalogue_dec_deg")
LARGEST, BLEND_ARCSEC = 3.0, 16.0  # Q4; two beams
FAINT = 10.0  # catalogue flux below this many sigma (the same split for both)


def alone(m, cat, survey):
    """Whether a match's catalogue source has no other within BLEND_ARCSEC."""
    c = qa.read_catalogue(cat, survey)
    ra, dec = (np.array([x[k] for x in m]) for k in RA_DEC)
    return (qa.separations_arcsec(ra, dec, c.ra, c.dec) < BLEND_ARCSEC).sum(1) == 1


def read(image, cat, survey, sources, thresh):
    rec = qa.qa(
        image, sources=sources, catalogues=[(survey, cat)],
        thresh_isl=thresh[0], thresh_pix=thresh[1],
    )  # fmt: skip
    c = rec["catalogues"][0]
    found = c["matches"]
    single = alone(found, cat, survey)
    m = [x for x in found if x["flux_ratio"] is not None]
    single = single[[x["flux_ratio"] is not None for x in found]]
    ratio = np.array([x["flux_ratio"] for x in m])
    flux = np.array([x["catalogue_flux_jy"] for x in m])
    return {
        "sources": rec["sources"]["count"],
        "matched": c["matched"],
        "no_flux": len(found) - len(m),
        "largest_ratio_unblended": float(ratio[single].max()),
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
    p.add_argument("--thresh", default="3,5")
    a = p.parse_args()
    thresh = tuple(map(float, a.thresh.split(",")))
    default = thresh == (3.0, 5.0)
    tag = "" if default else ".{:g}-{:g}".format(*thresh)
    out, ok = [], True
    for im in a.image:
        cat = im.with_suffix(".csv") if a.catalogue == "sim" else a.catalogue
        own = read(im, cat, a.survey, None, thresh)
        ref = read(im, cat, a.survey, Path(str(im) + tag + ".srl.fits"), thresh)
        gates = {
            "Q1_offsets": max(abs(own[k] - ref[k]) for k in ("ra", "dec"))
            <= LIMITS["offset_arcsec"],
            "Q2_flux": abs(own["ratio"] - ref["ratio"]) <= LIMITS["flux_ratio"],
            "Q3_faint": abs(own["faint_ratio"] - ref["faint_ratio"])
            <= LIMITS["faint_flux_ratio"],
        }
        if a.catalogue == "sim":
            gates["Q4_largest"] = own["largest_ratio_unblended"] <= LARGEST
        if not default:
            del gates["Q3_faint"]
        ok &= all(gates.values())
        out.append({"image": im.name, "snel": own, "pybdsf": ref, "gates": gates})
    print(
        json.dumps(
            {"thresh": thresh, "limits": LIMITS, "images": out, "pass": bool(ok)},
            indent=1,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
