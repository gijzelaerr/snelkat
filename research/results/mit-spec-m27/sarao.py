# SPDX-License-Identifier: MIT
"""M27 public-fact probe. Feed the indicated public table on stdin, no files written."""

import re
import sys
from html.parser import HTMLParser
from math import cos, radians, sin, sqrt
from pathlib import Path

RFI = "https://skaafrica.atlassian.net/wiki/spaces/ESDKB/pages/305332225/Radio%2BFrequency%2BInterference%2BRFI"
SHEET = "https://docs.google.com/spreadsheets/d/1T6bqZBnEXMTFqMFCLs221qOvIOTSLHz_oxbI6RE4TrQ/edit?usp=sharing"


class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.current = []
        if self.current is not None and tag in ("td", "th", "br", "p"):
            self.current.append(" ")

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "tr" and self.current is not None:
            self.rows.append("".join(self.current))
            self.current = None


def read_table():
    raw = sys.stdin.buffer.read().decode("utf-8-sig")
    if "<tr" in raw.lower():
        parser = Rows()
        parser.feed(raw)
        raw = "\n".join(parser.rows)
    return re.sub(r"[\s|]+", " ", raw.replace("–", "-").replace("−", "-"))


def spectrum(text):
    # SARAO Table 1, with an explicit, separate set of compatibility choices (note R01-R18).
    from snel import meerkat as mk

    def ranges(start, stop, count):
        section = text.split(start, 1)[1].split(stop, 1)[0]
        pairs = re.findall(r"(\d{3,4})\s*-\s*(\d{3,4})", section)
        if len(pairs) != count:
            raise ValueError(f"check {start} in Table 1, found {pairs}")
        return [(int(a), int(b)) for a, b in pairs]

    uplink, downlink = ranges("GSM (Mobile phones)", "Aircraft transponders", 2)
    gps = ranges("GPS L1", "GLONASS", 4)
    glonass = ranges("GLONASS L1", "Galileo", 2)
    iridium = ranges("Iridium", "Inmarsat", 1)
    inmarsat = ranges("Inmarsat", "Globalstar", 1)
    print("Table 1", uplink, downlink, gps, glonass, iridium, inmarsat)

    # These exclusions and extra windows are measured preset policy, not SARAO advice.
    edges = [(850, 900), (1658, 1800), (1419.8, 1421.3)]
    local = [(max(edges[0][1], uplink[0]), uplink[1]), downlink, (1080, 1095)]
    local += gps + glonass + [(1191, 1217), (1260, 1300), (1453, 1490)]
    local += iridium + inmarsat
    every = tuple(f"{a}~{b}MHz" for a, b in edges)
    short = tuple(f"{a}MHz~{b}MHz" for a, b in local) + ("1600MHz",)
    for key, result in [("KNOWN_RFI_L_ALL", every), ("KNOWN_RFI_L_SHORT", short)]:
        old = getattr(mk, key)
        print(key, result)
        print("old type", type(old).__name__, "lengths", len(old), len(result))
        for i in range(max(len(result), len(old))):
            if result[i : i + 1] != old[i : i + 1]:
                print("difference", i, result[i : i + 1], old[i : i + 1])
        print("equal", old == result)


def geometry(text, emit):
    import numpy as np
    from snel import simtruth

    def dms(key, side):
        match = re.search(rf"{key}\s+(\d+)\D+(\d+)\D+([\d.]+)\D{{0,6}}{side}\b", text)
        deg, minute, sec = map(float, match.groups())
        return radians(deg + minute / 60 + sec / 3600)

    phi = -dms("Latitude", "S")
    lam = dms("Longitude", "E")
    h = float(re.search(r"Altitude\s+([\d.]+)\s+m\s*\(HAE\)", text)[1])
    rows = re.findall(r"\b(m\d{3})\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", text)
    if [r[0] for r in rows] != [f"m{i:03}" for i in range(64)]:
        raise ValueError("expected the full receptor table in name order")
    # EPSG 4978, ESA Navipedia equations 1 (ellipsoidal) and 3 (ENU).
    flattening = 1 / 298.257223563
    ecc2 = flattening * (2 - flattening)
    n = 6378137 / sqrt(1 - ecc2 * sin(phi) ** 2)
    east = np.array([-sin(lam), cos(lam), 0])
    north = np.array([-cos(lam) * sin(phi), -sin(lam) * sin(phi), cos(phi)])
    up = np.array([cos(lam) * cos(phi), sin(lam) * cos(phi), sin(phi)])
    origin = (n + h) * up
    origin[2] -= n * ecc2 * sin(phi)
    axes = np.array([east, north, up])
    candidate = origin + np.array([r[1:] for r in rows], dtype=float) @ axes
    if emit:
        for (name, *_), xyz in zip(rows, candidate):
            print(*(f"{v:.8f}" for v in xyz), 13.5, name.upper(), "ALT-AZ", sep="\t")
        return
    xyz, diam, names = simtruth.antenna_table()
    print("API", type(xyz).__name__, xyz.shape, xyz.dtype, diam.shape, diam.dtype,
          type(names).__name__, names == [r[0] for r in rows], "diameters", np.unique(diam))
    root = Path(__file__).resolve().parents[3]
    repo = (root / "data/meerkat.itrf.txt").read_bytes()
    package = (root / "python/snel/data/meerkat.itrf.txt").read_bytes()
    old = [r.split() for r in repo.decode().splitlines()]
    print("repo == package", repo == package, "xyz bytes == API",
          np.array([r[:3] for r in old], dtype=float).tobytes() == xyz.tobytes(),
          "metadata", all(r[3:] == ["13.5", f"M{i:03}", "ALT-AZ"] for i, r in enumerate(old)))
    delta = xyz - candidate
    dist = np.linalg.norm(delta, axis=1)
    print("origin", origin, "within 1 mm", int(sum(dist <= 0.001)), "of", len(rows))
    print("name  old minus public ENU (m)   distance (m)")
    for i in np.flatnonzero(dist > 0.001):
        print(names[i], *(f"{v:.5f}" for v in delta[i] @ axes.T), f"{dist[i]:.5f}")


if __name__ == "__main__":
    try:
        action, *options = sys.argv[1:]
        if action == "array":
            geometry(read_table(), "--emit" in options)
        elif action == "rfi":
            spectrum(read_table())
        else:
            raise ValueError(f"array [--emit] < {SHEET} or rfi < {RFI} (HTML or rendered rows)")
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        sys.exit(1)
