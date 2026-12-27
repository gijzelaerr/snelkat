#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md, amendment 4): `snel qa`'s own finder
against PyBDSF source by source, on the same image.

    python direct394.py IMAGE [IMAGE ...] [--racs CATALOGUE]

Each IMAGE needs IMAGE.srl.fits (bdsf394.py). No survey enters the gates. With
`--racs` the survey comparison is broken down (report only): the sources both
finders matched, the primary beam's share of the flux ratio, and the offsets by
position. JSON on stdout; exit 1 when a gate fails, 2 when one cannot be judged.
"""

import argparse
import json

import numpy as np
from astropy.io import fits
from astropy.wcs.utils import proj_plane_pixel_scales
from snel import qa
from snel.dd_facets import mauch_power_beam

LIMITS = {"R1_offset_arcsec": 0.05, "R2_flux": 0.02, "R3_faint_flux": 0.05}
FEWEST = 30  # sources a gate needs
FAINT = (5.0, 10.0)  # PyBDSF's peak over the image's rms


def nearest(a, b, block=500):
    """Per source of `a`: the nearest of `b` and its separation (arcsec)."""
    out = [
        qa.separations_arcsec(a.ra[i : i + block], a.dec[i : i + block], b.ra, b.dec)
        for i in range(0, len(a), block)
    ]
    sep = np.concatenate(out)
    return sep.argmin(1), sep.min(1), sep


def offsets(a, b):
    ra = (a.ra - b.ra + 180.0) % 360.0 - 180.0
    return ra * np.cos(np.radians(b.dec)) * 3600.0, (a.dec - b.dec) * 3600.0


def spread(x):
    x = np.asarray(x, float)
    return {"n": len(x), "p16_p50_p84": [float(v) for v in np.percentile(x, (16, 50, 84))]} if len(x) else {"n": 0}  # fmt: skip


def gate(x, centre, limit):
    """The median within `limit` of `centre`; None (cannot judge) when there are
    too few sources, or when the median is not known to within the limit."""
    x = np.asarray(x, float)
    if len(x) < FEWEST:
        return None
    draws = np.random.default_rng(394).choice(x, (2000, len(x)))
    if 2.0 * np.median(draws, 1).std() > limit:
        return None
    return bool(abs(np.median(x) - centre) <= limit)


def direct(img, rms, own, ref, srl):
    """Isolated sources PyBDSF fits with one Gaussian, and their counterparts."""
    bmaj = img.beam_deg[0] * 3600.0
    peak = np.asarray(srl["Peak_flux"], float) / rms
    _, _, among = nearest(ref, ref)
    alone = (among < 2.0 * bmaj).sum(1) == 1
    code = np.array([str(c).strip() for c in srl["S_Code"]])
    use = (code == "S") & alone & (peak >= FAINT[0])
    k, sep, _ = nearest(ref, own)
    found = use & (sep < 0.5 * bmaj)
    dra, ddec = offsets(own_at(own, k), ref)
    ratio = own.flux[k] / ref.flux
    given = found & np.isfinite(ratio)
    faint = peak < FAINT[1]
    gates = {
        "R1_ra": gate(dra[found], 0.0, LIMITS["R1_offset_arcsec"]),
        "R1_dec": gate(ddec[found], 0.0, LIMITS["R1_offset_arcsec"]),
        "R2_flux": gate(ratio[given & ~faint], 1.0, LIMITS["R2_flux"]),
        "R3_faint": gate(ratio[given & faint], 1.0, LIMITS["R3_faint_flux"]),
    }
    return gates, {
        "pybdsf_sources": len(ref),
        "own_sources": len(own),
        "compared": int(use.sum()),
        "found": int(found.sum()),
        "no_flux": int((found & ~given).sum()),
        "offset_ra_arcsec": spread(dra[found]),
        "offset_dec_arcsec": spread(ddec[found]),
        "flux_ratio": spread(ratio[given & ~faint]),
        "faint_flux_ratio": spread(ratio[given & faint]),
        "not_single_or_not_alone": spread(
            ratio[~use & (peak >= FAINT[0]) & (sep < 0.5 * bmaj) & np.isfinite(ratio)]
        ),
    }


def own_at(cat, k):
    return qa._subset(cat, k)


def survey(img, own, ref, path):
    """Why the medians against a survey differ, and what both finders share."""
    cat = qa.read_catalogue(path, "racs")
    cat = qa._subset(cat, qa.in_image(img, cat.ra, cat.dec))
    recs = {
        n: qa.compare(s, cat, img.freq_hz) for n, s in (("own", own), ("pybdsf", ref))
    }
    by = {
        n: {(m["catalogue_ra_deg"], m["catalogue_dec_deg"]): m for m in r["matches"]}
        for n, r in recs.items()
    }
    both = [
        k for k in by["own"]
        if k in by["pybdsf"] and by["own"][k]["flux_ratio"] is not None
    ]  # fmt: skip
    a, b = ([by[n][k] for k in both] for n in ("own", "pybdsf"))
    ny, nx = img.data.shape
    h = img.header
    x, y = img.wcs.world_to_pixel_values(*np.array(both).T)
    pix = proj_plane_pixel_scales(img.wcs)
    dx, dy = (x + 1 - h["CRPIX1"]) * pix[0], (y + 1 - h["CRPIX2"]) * pix[1]
    beam = mauch_power_beam(np.hypot(dx, dy), img.freq_hz)
    ratios = [np.array([m["flux_ratio"] for m in s]) for s in (a, b)]
    out = {
        "image": {"pixels": [ny, nx], "freq_hz": img.freq_hz, "beam_deg": img.beam_deg,
                  "centre_deg": [h["CRVAL1"], h["CRVAL2"]]},
        "catalogue_in_image": len(cat),
        "faintest_catalogue_jy": float(cat.flux.min()),
        "matched_by_both": len(both),
        "ratio_own": spread(ratios[0]), "ratio_pybdsf": spread(ratios[1]),
        "ratio_own_over_pybdsf": spread(ratios[0] / ratios[1]),
        "nominal_beam": spread(beam),
        "ratio_own_over_beam": spread(ratios[0] / beam),
    }  # fmt: skip
    for c, key in (("ra", "offset_ra_arcsec"), ("dec", "offset_dec_arcsec")):
        o = np.array([m[key] for m in b])
        out[f"pybdsf_offset_{c}"] = spread(o)
        out[f"pybdsf_offset_{c}_by_quadrant"] = {
            q: spread(o[s])
            for q, s in {
                "NE": (dx < 0) & (dy >= 0), "NW": (dx >= 0) & (dy >= 0),
                "SE": (dx < 0) & (dy < 0), "SW": (dx >= 0) & (dy < 0),
            }.items()
        }  # fmt: skip
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("image", nargs="+")
    p.add_argument("--racs")
    a = p.parse_args()
    out, all_gates = [], []
    for path in a.image:
        img = qa.read_image(path)
        rms = qa.robust_rms(img.data)
        own = qa.find_sources(img, rms)
        ref = qa.read_pybdsf(f"{path}.srl.fits", img.freq_hz)
        gates, rec = direct(img, rms, own, ref, fits.getdata(f"{path}.srl.fits", 1))
        all_gates += gates.values()
        rec = {"image": path, "rms_jy": rms, "gates": gates, "direct": rec}
        if a.racs:
            rec["survey"] = survey(img, own, ref, a.racs)
        out.append(rec)
    print(json.dumps({"limits": LIMITS, "images": out}, indent=1))
    return 1 if False in all_gates else 2 if None in all_gates else 0


if __name__ == "__main__":
    raise SystemExit(main())
