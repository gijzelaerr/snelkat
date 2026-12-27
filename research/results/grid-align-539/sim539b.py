# SPDX-License-Identifier: MIT
"""Issue #539, amendment 1 (research/grid-align-539.md section 6): the rms
alignment on fresh tracks, with sim539.py's arms and metrics.

    python sim539b.py case TRACK W RUN    # one of TRACKS, one of WIDTHS
    python sim539b.py score RUN OUT.json
"""

import importlib
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import snel

# The archived scripts are from before the rename: rang is snel.
for _name in ("core_cli", "gemclean", "line_regrid", "core_ms_write"):
    importlib.import_module(f"snel.{_name}")
sys.modules.setdefault("rang", snel)
_spec = importlib.util.spec_from_file_location(
    "sim539", Path(__file__).with_name("sim539.py")
)
s539 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s539)
s226 = s539.s226

# Declination (deg), first and last hour angle (h).
TRACKS = {
    "a": (-60.0, -4.0, 4.0),
    "b": (-10.0, -2.0, 2.0),
    "c": (-30.0, 0.0, 6.0),
    "d": (-45.0, -5.0, 5.0),
}
WIDTHS = {"26123": 26123.046875, "6531": 6530.76171875, "3265": 3265.380859375}
FWHM = 3
_track = s226.track


def track(dec, first, last):
    """sim226's track of the hours either side of transit, cut to the range."""
    s226.DEC, s226.DUMP = math.radians(dec), 120.0
    half = max(abs(first), abs(last))
    s226.NDUMP = 2 * round(half * 3600 / s226.DUMP) + 1
    uvw, a1, a2, times, xyz, ra = _track()
    hours = (times - s226.T_MID) / 3600
    keep = (hours >= first - 1e-6) & (hours <= last + 1e-6)
    return uvw[keep], a1[keep], a2[keep], times[keep], xyz, ra


def case(name, wkey, run):
    s226.WIDTHS.update(WIDTHS)
    s226.track = lambda: track(*TRACKS[name])
    out = Path(run) / name
    s539.case(wkey, FWHM, out)
    c = json.loads((out / f"case-w{wkey}-f{FWHM}.json").read_text())
    drift = (c["factor_max"] - c["factor_min"]) * c["f_line_hz"] / c["width_in_hz"]
    print(f"{name} {wkey}: drift {drift:.3f} channel")


def score(run, out):
    result = {}
    for name, wkey in ((n, w) for n in TRACKS for w in WIDTHS):
        path = Path(run) / name / f"case-w{wkey}-f{FWHM}.json"
        tmp = path.with_name(f"score-w{wkey}.json")
        s539.score([path], tmp)
        c, s = json.loads(path.read_text()), json.loads(tmp.read_text())
        row = s["cases"][f"w{wkey}-f{FWHM}"]
        result[f"{name}-{wkey}"] = {
            "drift_channels": (c["factor_max"] - c["factor_min"])
            * c["f_line_hz"]
            / c["width_in_hz"],
            "grids": c["grids"],
            "arms": row,
            "rule": s["R_post_hoc"],
        }
    verdict = all(r["rule"]["pass_1_2"] for r in result.values())
    Path(out).write_text(
        json.dumps({"pass": verdict, "cases": result}, indent=1) + "\n"
    )
    for name, r in result.items():
        a, x = r["arms"]["A"], r["arms"]["R"]
        print(
            f"{name:8s} drift {r['drift_channels']:.2f}",
            *(
                f"{k} {a[k]:.4f} {x[k]:.4f}"
                for k in ("E_prof", "centroid_err_kms", "width_err_kms")
            ),
            f"noise {x['noise_mean'] / a['noise_mean'] - 1:+.4f}",
            f"corr {np.subtract(x['noise_adjacent_corr'], a['noise_adjacent_corr']):+.4f}",
            "pass" if r["rule"]["pass_1_2"] else "FAIL",
        )
    print("PASS" if verdict else "FAIL")


if __name__ == "__main__":
    if sys.argv[1] == "case":
        case(*sys.argv[2:5])
    elif sys.argv[1] == "score":
        score(*sys.argv[2:4])
    else:
        raise SystemExit(__doc__)
