# SPDX-License-Identifier: MIT
"""Glacier only, public python-casacore interface. Use a fresh output directory."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np


def framed(tag, raw):
    return tag + struct.pack("<Q", len(raw)) + raw


def snapshot(x):
    """Independent encoding of Python observations, including scalar vs array."""
    if isinstance(x, dict):
        return framed(b"R", b"".join(snapshot(k) + snapshot(v) for k, v in x.items()))
    if isinstance(x, str):
        return framed(b"T", x.encode())
    if isinstance(x, bytes):
        return framed(b"B", x)
    if x is None:
        return framed(b"N", b"")
    if isinstance(x, (list, tuple)):
        return framed(b"L", b"".join(map(snapshot, x)))
    a = np.asarray(x)
    tag = b"A" if isinstance(x, np.ndarray) else b"S"
    desc = snapshot(a.dtype.str) + snapshot([str(d) for d in a.shape])
    if a.dtype.kind in "OUS":
        return framed(tag, desc + snapshot(a.ravel().tolist()))
    return framed(tag, desc + a.tobytes())


def exact(width):
    words = {
        4: [0, 0x80000000, 1, 0x3F800000, 0x3F800001, 0x7F800000,
            0xFF800000, 0x7FC00011, 0x7FC00300],
        8: [0, 1 << 63, 1, 0x3FF0000000000000, 0x3FF0000000000001,
            0x7FF0000000000000, 0xFFF0000000000000, 0x7FF8000000000011,
            0x7FF8000000000300],
    }
    return np.array(words[width], dtype=f"u{width}").view(f"f{width}")


def cases():
    for width in (4, 8):
        a = exact(width)
        c = np.empty(9, dtype=f"c{width * 2}")
        c.real = np.roll(a, 2)
        c.imag = a[::-1]
        yield f"bits{width}", 3, {
            "F": (("float" if width == 4 else "double"), [9], 1, lambda r: np.roll(a, r)),
            "C": (("complex" if width == 4 else "dcomplex"), [9], 0, lambda r: np.roll(c, r)),
        }
    yield "changes", 113, {
        "FLAT": ("int", None, 0, lambda r: 0x11223344),
        "ALT": ("int", None, 0, lambda r: 100 + r % 2),
        "STEP": ("int", None, 0, lambda r: 7 * (r // 5) - 3),
        "B": ("boolean", None, 0, lambda r: bool((r * 37 % 127) & 8)),
        "MASK": ("boolean", [3, 5], 1,
                 lambda r: ((r * 1531 + 317 * np.arange(15)) % 1013 < 501).reshape(3, 5)),
        "A": ("float", [2, 3], 1,
              lambda r: (np.arange(6, dtype="f4") + 10 * r).reshape(2, 3)),
    }
    yield "strings", 19, {
        "LABEL": ("string", None, 0, lambda r: "s" * r),
        "ONE": ("string", [1], 1, lambda r: [f"xy{r}"]),
        "THREE": ("string", [3], 1, lambda r: ["", "é", f"ab{r}"]),
    }
    yield "indirect", 13, {
        "V": ("double", [], 0, lambda r: np.arange(1 + r % 4, dtype="f8") + 13 * r),
        "SV": ("string", [], 0, lambda r: [f"{r}{i}" for i in range(1 + r % 3)]),
        "BV": ("boolean", [], 0, lambda r: np.arange(11 + r % 5) % 3 == r % 3),
    }
    yield "empty", 0, {"I": ("int", None, 0, int), "V": ("double", [], 0, list)}
    yield "keys", 1, {"I": ("int", None, 0, lambda r: 17)}
    yield "nested", 1, {"I": ("int", None, 0, lambda r: 17)}
    for kind in ["G", "B", "K"]:
        col = "FPARAM" if kind == "K" else "CPARAM"
        shape = [3 if kind == "B" else 1, 2]
        yield kind, 2, {
            col: ("float" if kind == "K" else "complex", shape, 0,
                  lambda r: np.full(shape, r + 1 if kind == "K" else r + 2j,
                                    "f4" if kind == "K" else "c8")),
            "FLAG": ("boolean", shape, 1, lambda r: np.full(shape, bool(r))),
            "SNR": ("float", shape, 1, lambda r: np.full(shape, r + 3, "f4")),
            "WEIGHT": ("float", shape, 1, lambda r: np.full(shape, r + 7, "f4")),
            "SPECTRAL_WINDOW_ID": ("int", None, 0, int),
        }


def write_case(T, path, kind, n, cols, mgr, endian, report):
    def desc(name, ty, shape, opt):
        args = dict(valuetype=ty, datamanagertype=mgr, datamanagergroup="M")
        if shape is None:
            return T.makescacoldesc(name, 0, **args)
        return T.makearrcoldesc(
            name, 0, ndim=len(shape) or 1, shape=shape, options=opt, **args
        )

    td = T.maketabdesc([desc(k, *v[:3]) for k, v in cols.items()])
    spec = {"BUCKETSIZE": 512} if kind in ("changes", "strings") else {}
    dm = {"*1": {"NAME": "M", "TYPE": mgr, "SPEC": spec, "COLUMNS": list(cols)}}
    kw = {}
    ck = {}
    if kind == "keys":
        kw = {"LABEL": "table", "B": True, "I": 12345678, "D": 7.25, "C": 3 - 2j}
        for dtype in ("u1", "i2", "i4", "u4", "i8", "f4", "f8", "c8", "c16", "?"):
            arr = np.arange(6).reshape(2, 3).astype(dtype)
            kw["A_" + dtype.replace("?", "bool")] = arr
        kw["NAMES"] = ["alpha", "beta"]
        ck = {"LABEL": "column", "QuantumUnits": ["s"]}
    elif kind == "nested":
        kw = {"SUB": "Table: " + str((path / "SUB").absolute()), "EMPTY": {},
              "GROUP": {"NAME": "outer", "DEEP": {"N": 1234}}}
        ck = {"MEASINFO": {"type": "epoch", "Ref": "UTC"}}
    elif kind in ("G", "B", "K"):
        kw = {"MSName": "known.ms", "VisCal": kind + " Jones",
              "ParType": "Float" if kind == "K" else "Complex"}
    t = T.table(str(path), td, nrow=n, dminfo=dm, endian=endian, ack=False)
    try:
        if kind == "nested":
            sub = T.table(str(path / "SUB"), td, nrow=1, endian=endian, ack=False)
            sub.close()
        for k, val in kw.items():
            try:
                t.putkeyword(k, val)
            except Exception as err:
                report.setdefault("key_errors", {})[k] = str(err)
        for k, val in ck.items():
            t.putcolkeyword("I", k, val)
        sent = {}
        for name, (_, _, _, value) in cols.items():
            sent[name] = []
            for r in range(n):
                if kind == "indirect" and r < 2:
                    sent[name].append(None)
                else:
                    x = value(r)
                    sent[name].append(x)
                    t.putcell(name, r, x)
        path.with_suffix(".input").write_bytes(snapshot([kw, ck, sent]))
    finally:
        t.close()
    t = T.table(str(path), ack=False)
    try:
        observed = {}
        report["rows"] = t.nrows()
        report["columns"] = t.colnames()
        report["dminfo"] = repr(t.getdminfo())
        for name in cols:
            observed[name] = [
                t.getcell(name, r) if t.iscelldefined(name, r) else None for r in range(n)
            ]
            if kind.startswith("bits"):
                report[name + "_exact"] = [
                    snapshot(x) == snapshot(y)
                    for x, y in zip(sent[name], observed[name], strict=True)
                ]
        meta = [t.getkeywords(), {k: t.getcolkeywords(k) for k in cols},
                {k: t.getcoldesc(k) for k in cols}, observed]
        path.with_suffix(".observed").write_bytes(snapshot(meta))
    finally:
        t.close()


def main(out):
    import casacore
    from casacore import tables as T

    out.mkdir(exist_ok=False)
    results = {"producer": casacore.__version__, "numpy": np.__version__, "tables": {}}
    for mgr in ["StandardStMan", "IncrementalStMan"]:
        for endian in ["big", "little"]:
            for kind, n, cols in cases():
                p = out / f"{mgr}-{endian}-{kind}.tab"
                report = results["tables"][p.name] = {}
                try:
                    write_case(T, p, kind, n, cols, mgr, endian, report)
                except Exception as err:
                    report["error"] = repr(err)
                print(p.name, report.get("error", report.get("key_errors", "read back")))
    results["sha256"] = {
        str(f.relative_to(out)): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(out.rglob("*")) if f.is_file()
    }
    (out / "manifest.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


def check_inputs():
    for kind, n, cols in cases():
        values = {k: [fn(r) for r in range(n)] for k, (_, _, _, fn) in cols.items()}
        encoded = snapshot(values)
        assert len(encoded) == 9 + struct.unpack_from("<Q", encoded, 1)[0]
        if kind.startswith("bits"):
            width = int(kind[-1])
            assert values["F"][0].tobytes() == exact(width).tobytes()
            assert values["C"][0].imag.tobytes() == exact(width)[::-1].tobytes()
        print(kind, n, len(encoded))


if __name__ == "__main__":
    if sys.argv[1:] == ["--check-inputs"]:
        check_inputs()
    elif len(sys.argv) == 2:
        main(Path(sys.argv[1]))
    else:
        raise SystemExit("Supply --check-inputs or a new output directory.")
