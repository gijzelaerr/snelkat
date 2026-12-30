# SPDX-License-Identifier: MIT
"""asec-524: are the products of the timing runs the same?

check524.py hash MS TABLES OUT     hash one run (OUT is written last)
check524.py compare DIR...         compare runs; DIR's name starts with its
                                   arm (`main-1`, `branch-2`) and it holds
                                   `rc` (calibrate's exit code) and `hash.json`
check524.py compare2 DIR...        Amendment 1: the three mains alone (control)
                                   or all six. Also reads DIR/bench.json and
                                   DIR/run/calibrate/summary.json.

`hash` records the sha256 of every column's cells in row order, of every file
of the MS and its flag versions, and of the calibration tables. A column that
cannot be read is an error, unless none of its rows has a cell. `compare` exits
1 unless every run is complete and equal. Files whose bytes differ between the
main runs themselves are printed and left out of the byte comparison only.
"""

import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath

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


# Amendment 1. These are the two saves of a fresh dev-cal calibrate, in
# FLAG_VERSION_LIST order. Check the recorded list before pairing any files:
# simply stripping timestamps would alias two saves of the same stage.
CALIBRATE = "snel_calibrate_<time>"
VERSION_FILES = ("table.dat", "table.f0", "table.f0_TSM1", "table.f1", "table.info")


def _version_list(name):
    text = (
        "snel_original : snelkat: flags before the first write\n"
        f"{name} : snelkat: flags before calibrate\n"
    )
    return hashlib.sha256(text.encode()).hexdigest()


def _versions(raw, saved, name):
    """Use hash.json's raw file hashes, including the FLAG tiles and FLAG_ROW.

    dev_bench also took hashes at the time of the run, with the name
    normalised *inside* table.dat and the write-back journal. A raw digest
    alone cannot tell us whether only the timestamp in a file changed.
    """
    if not re.fullmatch(r"snel_calibrate_[0-9]{8}T[0-9]{6}Z", name):
        raise ValueError(f"unexpected flag_version {name!r}")
    if raw["FLAG_VERSION_LIST"] != _version_list(name):
        raise ValueError("FLAG_VERSION_LIST: expected original, then calibrate")
    result = {"FLAG_VERSION_LIST": _version_list(CALIBRATE)}
    for version, key in (("snel_original", "snel_original"), (name, CALIBRATE)):
        for file in VERSION_FILES:
            path = f"flags.{key}/{file}"
            digest = raw[f"flags.{version}/{file}"]
            if key == CALIBRATE and file == "table.dat":
                digest = saved[path]
            result[path] = digest
    result["snel-writeback.json"] = saved["snel-writeback.json"]
    if (
        "snel-writeback.json" not in raw
        or len(raw) != len(result)
        or saved.keys() != result.keys()
    ):
        raise ValueError("unexpected flagversions inventory")
    differences = _differences(result, saved)
    if differences:
        raise ValueError(f"flagversions disagree with bench.json: {differences}")
    return result


def _summary(summary, root):
    """Only the named fields of a calibrate chain summary, never a recursive
    filter on key names. Keep the rest of each path, even the table name."""

    def relative(item, *keys):
        for k in keys:
            if k in item and item[k].startswith(root + "/"):
                item[k] = "<out>" + item[k][len(root) :]

    version = summary["flag_version"]
    summary["flag_version"] = CALIBRATE
    models = summary.get("models_written")
    if models:
        if models["flag_version"] != version:
            raise ValueError("models_written.flag_version disagrees with flag_version")
        models["flag_version"] = CALIBRATE
        if "receipt" in models:
            relative(models["receipt"], "ms")
        for model in models.get("polcal", []):
            relative(model["receipt"], "ms")
    for table in summary["tables"]:
        relative(table, "path")
    for step in summary["steps"]:
        step.pop("seconds", None)
        step.pop("io", None)
        relative(step, "path", "append_table", "filled_mask", "strategy")
        if "applied" in step:
            relative(step["applied"], "ms")
    return hashlib.sha256(json.dumps(summary, sort_keys=True).encode()).hexdigest()


def _amend(d, run):
    bench = json.loads((d / "bench.json").read_bytes())
    stage = bench["stages"]["calibrate"]
    root = PurePosixPath(bench["config"]).parent
    if root.name != d.name or bench["fixture"] != "dev-cal" or stage["rc"] != 0:
        raise ValueError("wrong run or failed calibrate in bench.json")
    if run["rows"] <= 0 or not {"FLAG", "FLAG_ROW"} <= run["columns"].keys():
        raise ValueError("incomplete MS column record")
    if len(run["tables"]) < 2:
        raise ValueError("no calibration tables")
    for part, hashes in (
        ("ms", run["ms"]),
        ("tables", run["tables"]),
        ("flagversions", run["flagversions"]),
        ("bench flagversions", stage["flagversions_sha256"]),
    ):
        if not hashes or not all(
            re.fullmatch("[0-9a-f]{64}", digest) for digest in hashes.values()
        ):
            raise ValueError(f"incomplete {part} hashes")
    data = (d / "run/calibrate/summary.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != run["tables"]["summary.json"]:
        raise ValueError("summary.json disagrees with hash.json")
    summary = json.loads(data)
    run["flagversions"] = _versions(
        run["flagversions"], stage["flagversions_sha256"], summary["flag_version"]
    )
    run["tables"]["summary.json"] = _summary(summary, str(root))


def compare(dirs, *, amended=False):
    runs, bad = {}, []
    for d in map(Path, dirs):
        try:
            rc = (d / "rc").read_text().strip()
            run = json.loads((d / "hash.json").read_text())
            if amended:
                if d.name in runs:
                    raise ValueError("duplicate run")
                _amend(d, run)
            runs[d.name] = run
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            bad.append(f"{d.name}: incomplete ({error})")
            continue
        if rc != "0":
            bad.append(f"{d.name}: calibrate exited with {rc!r}")
    mains = [n for n in runs if n.startswith("main")]
    branches = [n for n in runs if n.startswith("branch")]
    if amended:
        control = {"main-1", "main-2", "main-3"}
        if set(runs) not in (control, control | {"branch-1", "branch-2", "branch-3"}):
            bad.append("needs all three mains alone or all six timing runs")
        if bad:
            print("\n".join(["DIFFERENT", *bad]))
            return 1
    elif len(mains) < 2 or not branches:
        bad.append("needs at least two complete main runs and one branch run")
        print("\n".join(["DIFFERENT", *bad]))
        return 1
    ref = runs[mains[0]]
    for part in ("ms", "flagversions", "tables"):
        unstable = set()
        if not amended or part == "ms":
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
    elif sys.argv[1:2] == ["compare2"] and len(sys.argv) > 2:
        sys.exit(compare(sys.argv[2:], amended=True))
    else:
        sys.exit(__doc__)
