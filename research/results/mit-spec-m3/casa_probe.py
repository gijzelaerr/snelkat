"""Read the Windows probe tables and independent CASA examples via casatools.

Run under the specified CASA interpreter with -I while snel_probe.py --hold
is waiting. Only JSON lines starting with {"m3": are probe records. Return
all records, including negative results. No MS input or calibration solve
is needed. All CASA writes go into a fresh temporary working directory.
"""

import json
import os
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS = [p for p in HERE.glob("snel-tables-*") if p.is_dir() and p.resolve().parent == HERE]


def encode(value):
    if hasattr(value, "tolist"):
        return {"dtype": str(value.dtype), "shape": list(value.shape), "data": value.tolist()}
    if isinstance(value, complex):
        return {"complex": [value.real, value.imag]}
    if isinstance(value, bytes):
        return {"bytes": value.hex()}
    return {"type": type(value).__name__, "value": str(value)}


def emit(kind, **data):
    print(json.dumps({"m3": kind, **data}, default=encode, ensure_ascii=True), flush=True)


def error(exc):
    return [type(exc).__name__, str(exc)]


def attempt(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        return {"error": error(exc)}


def checked(fn, *args, **kwargs):
    if fn(*args, **kwargs) is False:
        raise RuntimeError("tool returned False")


def close(tool, label):
    try:
        checked(tool.close)
    except Exception as exc:
        emit("close_failed", case=label, error=error(exc))


def simulate(ct, path, populate):
    """One untouched MS and one minimal MS for the calibrater's open call."""
    sm = ct.simulator()
    stage = "open"
    try:
        checked(sm.open, str(path))
        if populate:
            me = ct.measures()
            stage = "setconfig"
            checked(
                sm.setconfig,
                telescopename="VLA",
                x=[0.0, 100.0, 0.0],
                y=[0.0, 0.0, 100.0],
                z=[0.0, 0.0, 0.0],
                dishdiameter=[25.0] * 3,
                mount=["alt-az"] * 3,
                antname=["A0", "A1", "A2"],
                coordsystem="local",
                referencelocation=me.observatory("VLA"),
            )
            stage = "setspwindow"
            checked(sm.setspwindow, spwname="p", freq="1.4GHz", deltafreq="1MHz",
                    freqresolution="1MHz", nchannels=2, stokes="RR LL")
            stage = "setfeed"
            checked(sm.setfeed, mode="perfect R L")
            stage = "setfield"
            checked(sm.setfield, sourcename="test",
                    sourcedirection=me.direction("J2000", "12h00m00s", "+34d00m00s"))
            stage = "settimes"
            checked(sm.settimes, integrationtime="1s", usehourangle=True,
                    referencetime=me.epoch("UTC", "2020/01/01/00:00:00"))
            stage = "observe"
            checked(sm.observe, sourcename="test", spwname="p", starttime="0s", stoptime="1s")
        emit("simulator", case=path.name, result="created")
    except Exception as exc:
        emit("simulator", case=path.name, stage=stage, error=error(exc))
    finally:
        close(sm, path.name)


def calibration(ct, root, ms):
    cb = ct.calibrater()
    opened = False
    try:
        try:
            checked(cb.open, str(ms))
            opened = True
            emit("calibrater_open", ms=ms.name, result="ok")
        except Exception as exc:
            emit("calibrater_open", ms=ms.name, error=error(exc))
        for kind, param, single in (("G", "Complex", True), ("B", "Complex", False),
                                    ("K", "Float", True)):
            label = kind + ".cal"
            try:
                checked(cb.createcaltable, str(root / label), param, kind, single)
                emit("calibrater_create", case=label, partype=param, caltype=kind,
                     singlechan=single, opened=opened, result="created")
            except Exception as exc:
                emit("calibrater_create", case=label, partype=param, caltype=kind,
                     singlechan=single, opened=opened, error=error(exc))
    finally:
        close(cb, "calibrater")


def column(tb, desc, name):
    """Preserve rank, shape, options, manager, unit and measure records."""
    spec = desc.get(name)
    if not isinstance(spec, dict):
        spec = attempt(tb.getcoldesc, name)
    spec = {k: v for k, v in spec.items() if k != "comment"}
    keys = attempt(tb.getcolkeywords, name)
    if "keywords" not in spec:
        spec["keywords"] = keys
    elif json.dumps(spec["keywords"], default=encode) != json.dumps(keys, default=encode):
        spec["getcolkeywords"] = keys
    return [name, attempt(tb.isscalarcol, name), spec]


def read_table(ct, path, label, seen):
    tb = ct.table()
    try:
        checked(tb.open, str(path), nomodify=True)
    except Exception as exc:
        emit("open_failed", table=label, error=error(exc))
        return False
    try:
        desc = attempt(tb.getdesc)
        info = attempt(tb.info)
        cols = [column(tb, desc, name) for name in tb.colnames()]
        schema = {
            "info": {k: v for k, v in info.items() if k.lower() != "readme"},
            "keywords": attempt(tb.getkeywords),
            "special": {k: v for k, v in desc.items()
                        if (k.startswith("_") and k != "_keywords_") or k == "error"},
            "columns": cols,
        }
        # Only coalesce exact repeats of the exported fields, including order.
        key = json.dumps(schema, default=encode)
        if key in seen:
            emit("table", table=label, rows=tb.nrows(), schema_like=seen[key])
        else:
            emit("table", table=label, rows=tb.nrows(), **schema)
            seen[key] = label
        return True
    except Exception as exc:
        emit("read_failed", table=label, error=error(exc))
        return False
    finally:
        close(tb, label)


def run(root):
    import casatools as ct

    emit("start", version=ct.version_string())
    parents = []
    if len(WINDOWS) == 1 and (WINDOWS[0] / "default.ms" / "table.dat").is_file():
        parents.append(("snel", WINDOWS[0]))
    else:
        emit("inputs_missing", candidates=len(WINDOWS))
    simulate(ct, root / "empty.ms", False)
    ms = root / "tiny.ms"
    simulate(ct, ms, True)
    calibration(ct, root, ms)
    seen = {}
    for origin, parent in parents + [("casa", root)]:
        count = ok = 0
        for dat in sorted(parent.rglob("table.dat")):
            label = origin + "/" + dat.parent.relative_to(parent).as_posix()
            count += 1
            ok += read_table(ct, dat.parent, label, seen)
        emit("summary", origin=origin, found=count, read=ok)
    emit("end", schemas=len(seen))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as scratch:
        os.chdir(scratch)
        try:
            run(Path(scratch))
        finally:
            os.chdir(HERE)
