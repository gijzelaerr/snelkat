# Paired big- and little-endian tables written by python-casacore (black box), for the M2 spec (review 2, M2-R2).
# Within each pair only the writer's endian option differs. Values are asymmetric words (README.md).
import json, os, shutil, sys
import numpy as np
import casacore
from casacore import tables as T
out = sys.argv[1]
I32 = np.array([0x01020304, -0x0A0B0C0E, 0x7F000001, 1], np.int32)
F4 = np.array([1.5, -2.25, 3.0e-41, np.float32(np.pi)], np.float32)   # 3e-41: subnormal
F8 = np.array([1.0 + 2**-52, -0.0, np.pi, 5e-324], np.float64)
def row_vals(r):
    return {"I": I32 + r, "F": F4 * (r + 1), "D": F8 * (r + 1), "C": (F4 + 1j * F4[::-1] * (r + 1)).astype(np.complex64)}
cols = [("I", "int"), ("F", "float"), ("D", "double"), ("C", "complex")]
mgrs = ["StandardStMan", "IncrementalStMan", "TiledColumnStMan"]
nrow = 5
info = {"python-casacore": casacore.__version__, "tables": []}
os.makedirs(out, exist_ok=True)
for mgr in mgrs:
    for endian in ("big", "little"):
        name = f"{mgr}-{endian}.tab"; p = os.path.join(out, name)
        if os.path.exists(p): shutil.rmtree(p)
        cds = [T.makearrcoldesc(c, 0, valuetype=k, shape=[4], datamanagertype=mgr, datamanagergroup="G") for c, k in cols]
        cds.append(T.makescacoldesc("S", 0, valuetype="int", datamanagertype=mgr, datamanagergroup="G"))
        td = T.maketabdesc(cds)
        spec = {"DEFAULTTILESHAPE": np.array([4, 2], np.int32)} if mgr.startswith("Tiled") else {}
        dm = {"*1": {"TYPE": mgr, "NAME": "G", "SPEC": spec, "COLUMNS": np.array([c for c, _ in cols] + ([] if mgr.startswith("Tiled") else ["S"]))}}
        if mgr.startswith("Tiled"):
            cds[-1] = T.makescacoldesc("S", 0, valuetype="int")
            td = T.maketabdesc(cds)
        t = T.table(p, td, nrow=nrow, dminfo=dm, endian=endian, ack=False)
        for r in range(nrow):
            for c, v in row_vals(r).items(): t.putcell(c, r, v)
            t.putcell("S", r, 0x11223344 + r)
        t.close()
        t = T.table(p, ack=False)
        ok = all(np.array_equal(t.getcell(c, r), v) for r in range(nrow) for c, v in row_vals(r).items()) and all(t.getcell("S", r) == 0x11223344 + r for r in range(nrow))
        dmi = t.getdminfo(); t.close()
        # Which byte order the payload has: look for the sentinel 0x01020304 (row 0, I[0]) in every file.
        found = {}
        for f in sorted(os.listdir(p)):
            b = open(os.path.join(p, f), "rb").read()
            found[f] = {"big": b.count(np.array([0x01020304], ">i4").tobytes()), "little": b.count(np.array([0x01020304], "<i4").tobytes()), "bytes": len(b)}
        info["tables"].append({"name": name, "manager": mgr, "endian_asked": endian, "rows": nrow, "readback_ok": bool(ok),
                               "dminfo_types": sorted(v["TYPE"] for v in dmi.values()), "sentinel_0x01020304": found})
json.dump(info, open(os.path.join(out, "manifest.json"), "w"), indent=1)
for x in info["tables"]:
    print(x["name"], x["readback_ok"], {f: (v["big"], v["little"]) for f, v in x["sentinel_0x01020304"].items() if v["big"] or v["little"]})
