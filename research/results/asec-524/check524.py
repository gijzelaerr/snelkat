# SPDX-License-Identifier: MIT
"""asec-524: are the products of the timing runs the same?

check524.py hash MS TABLES OUT     hash one run (OUT is written last)
check524.py compare DIR...         compare runs; DIR's name starts with its
                                   arm (`main-1`, `branch-2`) and it holds
                                   `rc` (calibrate's exit code) and `hash.json`

`hash` records the sha256 of every column's cells in row order, of every file
of the MS and its flag versions, and of the calibration tables. A column that
cannot be read is an error, unless none of its rows has a cell. `compare` exits
1 unless every run is complete and equal. Files whose bytes differ between the
main runs themselves are printed and left out of the byte comparison only.
"""

import hashlib
import json
import sys
from pathlib import Path

BLOCK = 16384
# the lock file holds the processes that opened the table
SKIP = ("table.lock",)


def _file(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _files(root):
    root = Path(root)
    if not root.is_dir():
        raise SystemExit(f"{root}: no such directory")
    return {
        str(p.relative_to(root)): _file(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.name not in SKIP
    }


def _columns(ms):
    import numpy as np
    from snel import core_ms

    out = {}
    with core_ms.open_table(ms) as t:
        n = len(t.getcol("ANTENNA1"))
        for name in sorted(t.colnames()):
            h, kind = hashlib.sha256(), None
            try:
                for start in range(0, n, BLOCK):
                    a = t.getcol(name, start, min(BLOCK, n - start))
                    if a.dtype == object:
                        h.update(repr(a.tolist()).encode())
                    else:
                        h.update(np.ascontiguousarray(a).tobytes())
                    kind = f"{a.dtype} {a.shape[1:]}"
            except Exception as error:
                if any(t.iscelldefined(name, r) for r in range(n)):
                    raise SystemExit(f"{ms}: {name} cannot be read: {error}") from error
                out[name] = "no cells"
                continue
            out[name] = f"{kind} {h.hexdigest()}"
    return {"rows": n, "columns": out}


def hash_run(ms, tables, out):
    record = {
        **_columns(ms),
        "ms": _files(ms),
        "flagversions": _files(str(ms) + ".flagversions"),
        "tables": _files(tables),
    }
    if not record["tables"]:
        raise SystemExit(f"{tables}: no calibration tables")
    Path(out).write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")


def _differences(a, b):
    return sorted(k for k in {*a, *b} if a.get(k) != b.get(k))


def compare(dirs):
    runs, bad = {}, []
    for d in map(Path, dirs):
        try:
            rc = (d / "rc").read_text().strip()
            runs[d.name] = json.loads((d / "hash.json").read_text())
        except (OSError, ValueError) as error:
            bad.append(f"{d.name}: incomplete ({error})")
            continue
        if rc != "0":
            bad.append(f"{d.name}: calibrate exited with {rc!r}")
    mains = [n for n in runs if n.startswith("main")]
    branches = [n for n in runs if n.startswith("branch")]
    if len(mains) < 2 or not branches:
        bad.append("needs at least two complete main runs and one branch run")
        print("\n".join(["DIFFERENT", *bad]))
        return 1
    ref = runs[mains[0]]
    for part in ("ms", "flagversions", "tables"):
        unstable = set()
        for n in mains[1:]:
            unstable.update(_differences(ref[part], runs[n][part]))
        for name in sorted(unstable):
            print(f"differs between main's own runs: {part}/{name}")
        for n, run in runs.items():
            for name in _differences(ref[part], run[part]):
                if name not in unstable or not (
                    name in ref[part] and name in run[part]
                ):
                    bad.append(f"{n}: {part}/{name}")
    for n, run in runs.items():
        if run["rows"] != ref["rows"]:
            bad.append(f"{n}: {run['rows']} rows, not {ref['rows']}")
        bad += [
            f"{n}: column {c}" for c in _differences(ref["columns"], run["columns"])
        ]
    print("\n".join(["DIFFERENT", *bad]) if bad else f"IDENTICAL: {' '.join(runs)}")
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["hash"] and len(sys.argv) == 5:
        hash_run(*sys.argv[2:])
    elif sys.argv[1:2] == ["compare"] and len(sys.argv) > 2:
        sys.exit(compare(sys.argv[2:]))
    else:
        sys.exit(__doc__)
