# SPDX-License-Identifier: MIT
"""Issue #530, parts A and C of the reading rule: what the difference between the two
arms' saved UHF calibration tables does to the corrected calibrators. No visibility
is read: a made-up sky is corrupted with CASA's tables and corrected with snelkat's.

    python tables530.py INPUTS OUT.json      INPUTS holds {D,H}/R/ of 530-inputs.tar.gz
"""

import json
import sys
from pathlib import Path

import numpy as np
from snel import cal_apply, cal_pol, core_ms
from snel.formats import caltable

HERE = Path(__file__).resolve().parent
RES = HERE.parent
EDGES = [(544e6 + 100e6 * k, 644e6 + 100e6 * k) for k in range(5)]
FREQ = 544e6 + 132812.5 * np.arange(4096)
RECEPTOR = np.radians(-90.0)  # both arms: feed_angle_rotation / the FEED copy
CAPTURE = {"D": "1752418159", "H": "1726220298"}
ROWS = {"D": "D-rows/rows.json", "H": "H-rows/serial-R_rows.json"}
G3B = {"D": "D-rows/g3b.json", "H": "H-rows/serial-R_g3b.json"}
GCAL = {"D": "J1609+2641", "H": "J1605-1734"}
XCAL, FCAL = "J1331+3030", "J1939-6342"
XCHAIN = ("K", "G", "B", "Gpol", "Kcross", "Xf", "Df")
SCHAIN = ("K", "F", "B", "Kcross", "Xf", "Df")
POOLED = cal_apply.POOLED


class Block:
    def __init__(self, root, name):
        self.name = name
        r = Path(root) / name / "R"
        self.tab = {
            arm: {
                n: caltable.read(r / d / n)
                for n in ("K", "G", "B", "F", "Gpol", "Kcross", "Xf", "Df")
            }
            for arm, d in (("snel", "rang-run/calibrate"), ("casa", "casa/tables"))
        }
        sub = r / "casa" / "tables" / "B"
        with core_ms.open_table(sub / "ANTENNA") as t:
            self.xyz = np.asarray(t.getcol("POSITION"), float)
        with core_ms.open_table(sub / "FIELD") as t:
            self.fields = [str(n) for n in t.getcol("NAME")]
            self.dir = np.asarray(t.getcol("PHASE_DIR"), float).reshape(-1, 2)
        self.nant = len(self.xyz)
        m = json.loads(
            (RES / "uhf-s-fetch" / CAPTURE[name] / "ms-map.json").read_text("utf-8")
        )
        self.scans = [
            (s["scan"], s["field"][0], s["time_first"], s["time_last"], s["dumps"])
            for s in m["scans"]
        ]
        self.a1, self.a2 = np.triu_indices(self.nant, 1)

    def times(self, field, per_scan):
        """(scan, time) at `per_scan` dumps spread evenly through each scan."""
        out = []
        for scan, f, t0, t1, n in self.scans:
            if f == field:
                k = np.unique(np.linspace(0, n - 1, per_scan).round())
                out += [(scan, t0 + (t1 - t0) * i / (n - 1)) for i in k]
        return out

    def angles(self, field, t):
        ra, dec = self.dir[self.fields.index(field)]
        q = np.array(
            [cal_pol.parallactic_angle_casa(np.array([t]), ra, dec, x)[0]
             for x in self.xyz]
        ) + RECEPTOR  # fmt: skip
        return q[self.a1], q[self.a2]

    def table_fields(self, chain):
        f = self.fields.index
        if chain is SCHAIN:
            return [f(FCAL), f(GCAL[self.name]), f(FCAL), POOLED, POOLED, POOLED]
        return [POOLED] * len(chain)

    def arm(self, chain, swapped=None):
        """CASA's tables with those in `swapped` from snelkat (None: all)."""
        pick = chain if swapped is None else swapped
        return [self.tab["snel" if n in pick else "casa"][n] for n in chain]


def interp_of(chain):
    return ["nearest" if n in ("Kcross", "Xf", "Df") else "linear" for n in chain]


def sky(block, row):
    """Per channel I, Q, U from CASA's own reading, bin by bin."""
    bins = json.loads((RES / "uhf-gate" / ROWS[block.name]).read_text("utf-8"))[row][
        "bins"
    ]
    iqu, which = np.zeros((3, FREQ.size)), np.full(FREQ.size, -1)
    for k, b in enumerate(bins):
        m = (FREQ >= b["lo_hz"]) & (FREQ < b["hi_hz"])
        z = b["p_casa"] * np.exp(2j * np.radians(b["chi_deg_casa"]))
        iqu[:, m] = (b["I_casa"] * np.array([1, z.real, z.imag]))[:, None]
        which[m] = k
    return iqu, which, bins


def predict(block, row, field, chain, swaps, per_scan=4):
    iqu, which, bins = sky(block, row)
    i, q, u = iqu
    one = np.stack([i + q, u, u, i - q], -1).astype(np.complex64)
    nbl = block.a1.size
    data = np.broadcast_to(one, (nbl, *one.shape)).copy()
    zero = np.zeros(data.shape, bool)
    kw = {"interp": interp_of(chain), "table_fields": block.table_fields(chain),
          "nant": block.nant}  # fmt: skip
    solved = ~block.tab["snel"]["B"].flags.all(axis=(0, 2)) & ~block.tab["casa"][
        "B"
    ].flags.all(axis=(0, 2))
    acc = {
        s: {c: np.zeros((4, FREQ.size), complex) for c in ("sum", "ref")} for s in swaps
    }
    num = {s: np.zeros(FREQ.size) for s in swaps}
    times = block.times(field, per_scan)
    for _, t in times:
        ang = block.angles(field, t)
        tt = np.full(nbl, t)
        raw, _ = cal_pol.apply(
            data, zero, tt, block.a1, block.a2, FREQ, block.arm(chain, ()),
            angles=ang, direction="corrupt", **kw,
        )  # fmt: skip
        _, fc = cal_pol.apply(
            raw, zero, tt, block.a1, block.a2, FREQ, block.arm(chain, ()),
            angles=ang, **kw,
        )  # fmt: skip
        for s, names in swaps.items():
            v, f = cal_pol.apply(
                raw, zero, tt, block.a1, block.a2, FREQ, block.arm(chain, names),
                angles=ang, **kw,
            )  # fmt: skip
            ok = ~(f | fc).any(-1)
            acc[s]["sum"] += np.where(ok[..., None], v, 0).sum(0).T
            num[s] += ok.sum(0)
    out = {}
    for s in swaps:
        rec = []
        for part, chan in (("all", np.ones(FREQ.size, bool)), ("with_B", solved)):
            for k, b in enumerate(bins):
                m = (which == k) & chan
                n = num[s][m].sum()
                if not n:
                    continue
                x = acc[s]["sum"][:, m].sum(1) / n
                ref = (one[m] * num[s][m][:, None]).sum(0) / n
                iv, ir = (x[0] + x[3]).real / 2, (ref[0] + ref[3]).real / 2
                z = ((x[0] - x[3]).real + 1j * (x[1] + x[2]).real) / 2 / iv
                zr = ((ref[0] - ref[3]).real + 1j * (ref[1] + ref[2]).real) / 2 / ir
                read = b["p_rang"] * np.exp(2j * np.radians(b["chi_deg_rang"])) - b[
                    "p_casa"
                ] * np.exp(2j * np.radians(b["chi_deg_casa"]))
                d = z - zr
                rec.append(
                    {
                        "channels": part,
                        "lo_mhz": b["lo_hz"] / 1e6,
                        "unflagged_by_tables": float(
                            n / (nbl * len(times) * (which == k).sum())
                        ),
                        "unflagged_in_gate": b["frac_unflagged"][0],
                        "dI_pred": float(iv / ir - 1),
                        "dI_read": b["dI_rel"],
                        "dQU_pred": [d.real, d.imag],
                        "dQU_read": [read.real, read.imag],
                        "miss_over_read": float(abs(d - read) / abs(read)),
                        "covered": float((d * read.conjugate()).real / abs(read) ** 2),
                    }
                )
        out[s] = rec
    return out


SWAPS = {
    "all": XCHAIN,
    "K G B Gpol": ("K", "G", "B", "Gpol"),
    "G": ("G",),
    "Kcross Xf": ("Kcross", "Xf"),
    "Df": ("Df",),
}


def show(title, out):
    print(f"\n== {title}")
    for s, rec in out.items():
        for r in rec:
            print(
                f"{s:10s} {r['channels']:7s} {r['lo_mhz']:5.0f} "
                f"unfl {r['unflagged_by_tables']:.2f}/{r['unflagged_in_gate']:.2f} "
                f"dI {100 * r['dI_pred']:+.3f}/{100 * r['dI_read']:+.3f} % "
                f"dQU ({1e4 * r['dQU_pred'][0]:+.2f},{1e4 * r['dQU_pred'][1]:+.2f}) / "
                f"({1e4 * r['dQU_read'][0]:+.2f},{1e4 * r['dQU_read'][1]:+.2f}) e-4 "
                f"covered {r['covered']:+.2f} miss {r['miss_over_read']:.2f}"
            )


if __name__ == "__main__":
    root, dest = sys.argv[1:3]
    res = {}
    for name in ("H", "D"):
        b = Block(root, name)
        res[name] = {
            "parity": predict(b, "parity", XCAL, XCHAIN, SWAPS),
            "secondary": predict(
                b, "secondary", GCAL[name], SCHAIN, {"all": SCHAIN}, per_scan=2
            ),
        }
        for k, v in res[name].items():
            show(f"{name} {k}: predicted / read", v)
    Path(dest).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
