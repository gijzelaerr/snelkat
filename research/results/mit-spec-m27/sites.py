# SPDX-License-Identifier: MIT
"""M27 site-catalogue comparison. The separate reference mode needs glacier."""

import hashlib
import json
import sys
from math import cos, sin, sqrt
from pathlib import Path

SOURCE = "casacore-data 20250826-160001-5, me.observatory() in rang-o-casa:6.7.6.14"


def document(rows):
    return (json.dumps({"source": SOURCE, "observatories": rows}, indent=1) + "\n").encode()


def reference():
    # Only for an independently authorised run of this exact data/image pair.
    from casatools import measures

    me = measures()
    records = []
    for name in me.obslist():
        site = me.observatory(name)
        coords = [site[k] for k in ("m0", "m1", "m2")]
        records.append(dict(name=str(name), refer=site["refer"],
                            m0=float(coords[0]["value"]), m1=float(coords[1]["value"]),
                            m2=float(coords[2]["value"]), units=[x["unit"] for x in coords]))
    sys.stdout.buffer.write(document(records))


def metric(row):
    lon, lat, h = (row[k] for k in ("m0", "m1", "m2"))
    f = 1 / 298.257223563
    e2 = f * (2 - f)
    n = 6378137 / sqrt(1 - e2 * sin(lat) ** 2)
    r = (n + h) * cos(lat)
    return r * cos(lon), r * sin(lon), (n * (1 - e2) + h) * sin(lat)


def probe(compare):
    import numpy as np
    from snel import cal_refant as ref

    root = Path(__file__).resolve().parents[3]
    frozen = (root / "python/snel/data/casacore_observatories.json").read_bytes()
    api = ref.observatories()
    rows = list(api.values())
    print(type(api).__name__, len(api), "keys", list(rows[0]))
    print("keys uppercase", list(api) == [r["name"].upper() for r in rows],
          "fresh mapping", api is not ref.observatories())
    print("units", sorted({tuple(r["units"]) for r in rows}))
    print("API fields and order equal fixture",
          rows == json.loads(frozen)["observatories"], "fixture hash", hashlib.sha256(frozen).hexdigest())
    print("API rows serialized with declared source == fixture", document(rows) == frozen)
    # Public CASAdocs measures.observatory example, ATCA. See the dated note.
    print("ATCA matches example", api["ATCA"] == dict(
        name="ATCA", refer="ITRF", m0=2.6101423190348916, m1=-0.5261379196128062,
        m2=6372960.2577234386, units=["rad", "rad", "m"]))
    for frame in ("WGS84", "ITRF"):
        subset = [r for r in rows if r["refer"] == frame]
        print(frame, len(subset), " ".join(r["name"].replace(" ", "/") for r in subset))
        errors = []
        labels = []
        for r in subset:
            xyz, text = ref.array_centre(telescope=r["name"].lower(), positions=None)
            labels.append(text == f"casacore {r['name']} ({frame})")
            errors.append(np.linalg.norm(np.subtract(xyz, metric(r))))
        print("label matches", sum(labels), "max height model difference m", float(max(errors)))
    print("MEERKAT degrees and m", *(float(np.rad2deg(api["MEERKAT"][k])) for k in ("m0", "m1")),
          api["MEERKAT"]["m2"])
    print("ITRF small m2", [(r["name"], r["m2"]) for r in rows
                            if r["refer"] == "ITRF" and r["m2"] < 1e5])
    positions = [[1, 2, 3], [2, 3, 4]]
    for name in ("meerkat", "VLA", "LOFAR", "EVN", " MeerKAT ", "MKAT", None, "unknown"):
        print(repr(name), ref.array_centre(name, positions))
    for pos in ([], None):
        try:
            print(ref.array_centre("unknown", pos))
        except Exception as exc:
            print(type(exc).__name__, str(exc))
    xy, tag = ref.array_centre("ALMA", None)
    print("centre types", type(xy).__name__, type(xy[0]).__name__, type(tag).__name__)
    origin = ref.wgs84_to_ecef(lon=0.0, lat=0.0, alt=0.0)
    print("ecef", type(origin).__name__, type(origin[0]).__name__, tuple(map(float, origin)))
    if compare:
        raw = sys.stdin.buffer.read()
        candidate = json.loads(raw)
        new = candidate["observatories"]
        print("source", candidate["source"], "same canonical bytes",
              candidate["source"] == SOURCE and document(new) == frozen)
        print("same order", [r["name"] for r in new] == [r["name"] for r in rows])
        other = {r["name"].upper(): r for r in new}
        if len(other) != len(new):
            raise ValueError("duplicate catalogue key")
        for key in sorted(api.keys() | other.keys()):
            if key not in api or key not in other:
                print("missing" if key in api else "extra", key)
            elif other[key] != api[key]:
                delta = np.linalg.norm(np.subtract(metric(other[key]), metric(api[key])))
                print("changed", key, "metres", float(delta),
                      {k: (api[key][k], other[key][k]) for k in api[key] if api[key][k] != other[key][k]})


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--reference"]:
            reference()
        elif sys.argv[1:] in ([], ["--compare"]):
            probe("--compare" in sys.argv)
        else:
            raise ValueError("choose --reference on glacier, --compare < reference JSON or no option")
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        sys.exit(1)
