# Tables with known content written by python-casacore (black box), for the M2 spec: tiled storage managers.
# Every value is a formula of (row, i, j) given in README.md, so a reader can be checked cell by cell.
import json, os, shutil, sys
import numpy as np
import casacore
from casacore import tables as T
out = sys.argv[1]
def val(shape, row, dtype):
    idx = np.indices(shape)
    base = row * 1000.0 + sum(k * 10.0 ** (len(shape) - 1 - a) for a, k in enumerate(idx))
    if np.issubdtype(dtype, np.complexfloating): return (base + 1j * -base).astype(dtype)
    if dtype == bool: return ((idx.sum(0) + row) % 3 == 0)
    return base.astype(dtype)
cases = [
 # name, manager, shape per row or None for variable, tile shape, dtype, rows
 ("tcol-c8",  "TiledColumnStMan", (4, 16), (4, 8, 5), np.complex64, 12),
 ("tcol-f4",  "TiledColumnStMan", (4, 16), (2, 16, 3), np.float32, 12),
 ("tcol-b",   "TiledColumnStMan", (4, 16), (4, 16, 4), bool, 12),
 ("tcol-c16", "TiledColumnStMan", (2, 7), (2, 7, 4), np.complex128, 9),
 ("tshape-c8","TiledShapeStMan", None, (4, 8, 4), np.complex64, 10),
 ("tcell-f8", "TiledCellStMan", (3, 5), (3, 5), np.float64, 6),
 ("tshape-f4-fixed","TiledShapeStMan", (4, 32), (4, 32, 2), np.float32, 7),
]
info = {"python-casacore": casacore.__version__, "tables": []}
os.makedirs(out, exist_ok=True)
for name, mgr, shape, tile, dt, nrow in cases:
    p = os.path.join(out, name + ".tab")
    if os.path.exists(p): shutil.rmtree(p)
    kind = {np.complex64: "complex", np.complex128: "dcomplex", np.float32: "float", np.float64: "double", bool: "boolean"}[dt]
    if shape is None:
        cd = T.makearrcoldesc("DATA", 0, valuetype=kind, ndim=2, datamanagertype=mgr, datamanagergroup="G")
    else:
        cd = T.makearrcoldesc("DATA", 0, valuetype=kind, shape=list(shape), datamanagertype=mgr, datamanagergroup="G")
    td = T.maketabdesc([cd])
    dm = {"*1": {"TYPE": mgr, "NAME": "G", "SPEC": {"DEFAULTTILESHAPE": np.array(tile, dtype=np.int32)}, "COLUMNS": np.array(["DATA"])}}
    t = T.table(p, td, nrow=nrow, dminfo=dm, ack=False)
    shapes = []
    for r in range(nrow):
        s = shape if shape is not None else (4, 8 + 4 * (r % 3))
        t.putcell("DATA", r, val(s, r, dt)); shapes.append(list(s))
    t.putkeyword("NOTE", "values: see README.md")
    t.close()
    t = T.table(p, ack=False); back = [t.getcell("DATA", r) for r in range(nrow)]; dmi = t.getdminfo(); t.close()
    ok = all(np.array_equal(b, val(tuple(s), r, dt)) for r, (b, s) in enumerate(zip(back, shapes)))
    info["tables"].append({"name": name + ".tab", "manager": mgr, "dtype": kind, "rows": nrow, "row_shapes": shapes, "tile_shape": list(tile), "readback_ok": ok,
                           "files": sorted(os.listdir(p))})
json.dump(info, open(os.path.join(out, "manifest.json"), "w"), indent=1)
print(json.dumps([(x["name"], x["readback_ok"], x["files"]) for x in info["tables"]]))
