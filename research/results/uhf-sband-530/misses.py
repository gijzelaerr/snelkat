# SPDX-License-Identifier: MIT
"""Issue #530 from the archived gate receipts only: Q/U differences behind the chi
misses, compact-source scatter against S/N, and the S-band flux transfer against the
atmosphere's zenith opacity (ITU-R P.676, `pip install itur==0.5.1`).

    python misses.py            writes misses.json beside this file
"""

import json
import math
from pathlib import Path

import numpy as np
from itur.models.itu676 import gamma0_exact, gammaw_exact

HERE = Path(__file__).resolve().parent
UHF, SBAND = HERE.parent / "uhf-gate", HERE.parent / "sband-gate"
LAT, LON = -30.7130, 21.4430  # MeerKAT, degrees
SITE_KM = 1.05
PRIMARY = {"J1939-6342": (294.85428, -63.71267), "PKS0408-658": (62.08491, -65.75252)}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def qu(p, chi_deg):
    return p * np.exp(2j * np.radians(chi_deg))


def pol_rows(path):
    """Per bin: |d(Q + iU)| / I between the arms, and what the chi limit asks for."""
    out = {}
    for row, rec in load(path).items():
        if row not in ("parity", "secondary"):
            continue
        limit = math.radians(rec["limits"]["dchi_deg"])
        out[row] = [
            {
                "lo_mhz": b["lo_hz"] / 1e6,
                "p_casa": b["p_casa"],
                "dchi_deg": b["dchi_deg"],
                "dI_rel": b["dI_rel"],
                "dQU_over_I": abs(
                    qu(b["p_rang"], b["chi_deg_rang"])
                    - qu(b["p_casa"], b["chi_deg_casa"])
                ),
                "dQU_that_chi_limit_allows": 2 * b["p_casa"] * limit,
            }
            for b in rec["bins"]
        ]
    return out


def robust(x):
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


def compact(path):
    """Scatter of the flux ratio by S/N, as a fraction and in units of the noise."""
    rec = load(path)["compact"]
    src = [s for s in rec["sources"] if s["radius_deg"] <= 0.4]
    ratio, snr = (np.array([s[k] for s in src]) for k in ("ratio", "snr"))
    d, out = ratio - np.median(ratio), []
    for lo, hi in ((0, 15), (15, 25), (25, 50), (50, 100), (100, np.inf), (0, np.inf)):
        m = (snr >= lo) & (snr < hi)
        out.append(
            {
                "snr": [lo, None if hi == np.inf else hi],
                "n": int(m.sum()),
                "scatter": robust(ratio[m]),
                "scatter_in_sigma": robust((d * snr)[m]),
            }
        )
    return out


def airmass(time_s, ra, dec):
    d = time_s / 86400 - 51544.5
    hour = math.radians(280.46061837 + 360.98564736629 * d + LON - ra)
    a, b = math.radians(LAT), math.radians(dec)
    s = math.sin(a) * math.sin(b) + math.cos(a) * math.cos(b) * math.cos(hour)
    return 1 / s, math.degrees(math.asin(s))


def zenith_opacity(ghz, temperature=285.0, vapour=7.0):
    """Nepers: ITU-R P.676 gas attenuation summed upwards from the site through a
    standard lapse rate (scale heights 7.8 km dry, 2 km water vapour)."""
    total, dz = np.zeros(len(ghz)), 0.25
    for z in np.arange(SITE_KM + dz / 2, 40, dz):
        h = z - SITE_KM
        t = temperature - 6.5 * h if z < 11 else 216.65
        rho = vapour * math.exp(-h / 2)
        dry = 895 * math.exp(-h / 7.8) - rho * t / 216.7
        total += (
            np.array(gamma0_exact(ghz, dry, rho, t).value)
            + np.array(gammaw_exact(ghz, dry, rho, t).value)
        ) * dz
    return total / (10 / math.log(10))


def primary_scans(path):
    return [
        (s["scan"], (s["time_first"] + s["time_last"]) / 2, PRIMARY[s["field"][0]])
        for s in load(path)["scans"]
        if s["field"][0] in PRIMARY
    ]


def transfer(block, capture):
    """Excess of the held-out primary's flux over the model: read, and what a gain
    solved at the development scan's elevation gives without an opacity correction."""
    heldout = SBAND / f"{block}-heldout-rows"
    ((_, t0, pos),) = primary_scans(SBAND / capture / "ms-map.json")
    x0, e0 = airmass(t0, *pos)
    scored, out = load(heldout / "heldout.json")["scans"], []
    for scan, t, pos in primary_scans(heldout / "ms-map.json"):
        x, e = airmass(t, *pos)
        bins = scored[str(scan)]["flux"]["bins"]
        ghz = np.array([b["lo_hz"] / 1e9 + 0.05 for b in bins])
        read = np.array([b["rang_over_model"] for b in bins])
        rec = {
            "scan": scan,
            "elevation_deg": [e0, e],
            "airmass": [x0, x],
            "centre_ghz": ghz.round(5).tolist(),
            "read": read.tolist(),
        }
        for name, air in (
            ("dry_cold", (270.0, 2.0)),
            ("typical", (285.0, 7.0)),
            ("wet_warm", (300.0, 15.0)),
        ):
            pred = np.exp(zenith_opacity(ghz, *air) * (x0 - x)) - 1
            rec[f"opacity_{name}"] = pred.tolist()
            rec[f"left_{name}"] = ((1 + read) / (1 + pred) - 1).tolist()
        out.append(rec)
    return out


if __name__ == "__main__":
    res = {
        "polarisation": {
            "D": pol_rows(UHF / "D-rows" / "rows.json"),
            "H": pol_rows(UHF / "H-rows" / "serial-R_rows.json"),
        },
        "compact": {
            f"{b}-{f}": compact(SBAND / f"{b}-rows" / f"{f}.json")
            for b in ("S0", "S1")
            for f in ("g3c", "row-target")
        },
        "transfer": {
            "S0": transfer("S0", "1747682474"),
            "S1": transfer("S1", "1680455600"),
        },
    }
    (HERE / "misses.json").write_text(
        json.dumps(res, indent=1) + "\n", encoding="utf-8"
    )
