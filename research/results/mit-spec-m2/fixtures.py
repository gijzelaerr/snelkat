# SPDX-License-Identifier: MIT
"""Read-only observations on small, labelled tables. No generic format reader."""

import hashlib
import json
import struct
from collections import Counter
from pathlib import Path

import numpy as np
from snel import core, core_ms
from snel.formats import _aipsio

DATA = Path("tests/data")
R = DATA / "msv2-removed-cols"
E = DATA / "msv2-edge"
S = DATA / "strarray/table"
MAGIC = b"\xbe" * 4


def words(b, at, count, order="<"):
    return struct.unpack_from(f"{order}{count}i", b, at)


def metadata():
    raw = (R / "r0-base/table.dat").read_bytes()
    assert raw[4:8] == (len(raw) - 4).to_bytes(4, "big")
    assert words(raw, 43, 2, ">") == (1761, 9)
    assert raw[51:60] == b"TableDesc" and words(raw, 60, 4, ">") == (2, 0, 0, 0)
    assert raw[76:129] == raw[129:182]
    assert words(raw, 76, 2, ">") == (53, 11)
    assert raw[84:95] == b"TableRecord"
    assert words(raw, 95, 3, ">") == (1, 26, 10)
    assert raw[107:117] == b"RecordDesc"
    assert words(raw, 170, 6, ">") == (2, 0, 1, 10, 1, 25)
    assert raw[194:219] == b"ScalarColumnDesc<Int     "
    assert words(raw, 266, 4, ">") == (5, 0, 0, 0)
    assert words(raw, 335, 2, ">") == (1, 0)
    assert raw[666:690] == b"ArrayColumnDesc<float   "
    assert words(raw, 737, 4, ">") == (7, 5, 1, 29)
    assert words(raw, 766, 4, ">") == (1, 1, 4, 0)
    assert raw[835:840] == bytes.fromhex("0000000100")
    assert words(raw, 1076, 4, ">") == (8, 0, 1, 25)
    assert words(raw, 1804, 4, ">") == (-2, 40, 1, 1)
    assert raw[1892:1910] == struct.pack(">IIcIIB", 2, 1, b"W", 1, 0, 1)
    assert raw[1956:1974] == struct.pack(">IIcIIB", 2, 1, b"V", 1, 0, 0)
    assert words(raw, 2042, 1, ">") == (148,)
    assert raw[2046:2050] == MAGIC
    assert words(raw, 2093, 10, ">") == (0, 28, 84, 85, 197, 281, 337, 393, 394, 422)
    assert words(raw, 2154, 10, ">") == (0,) * 10
    assert words((R / "r0-base/table.lock").read_bytes(), 284, 4, ">") == (40, 10, 1, 1)
    print("B r0 TableDesc 43..1804 records 76,129 ColumnSet 1804 SSM 2046")
    for case, at, n in [("r7-index2", 1923, 9), ("r8-index-gone", 456, 1)]:
        a = (R / case / "table.dat").read_bytes()
        assert a[at : at + 4] == MAGIC
        assert words(a, at + 43, 1, ">") == (11,)
        assert words(a, at + 108, 1, ">") == (11,)
        print("B", case, n, words(a, at + 47, 11, ">"), words(a, at + 112, 11, ">"))
    a = (S / "table.dat").read_bytes()
    assert words(a, 461, 4, ">") == (11, 0, -1, 25)
    assert a[2223:2226] == b"ssm" and a[2359:] == b"ism"
    assert words(a, 2247, 8, ">") == tuple(range(0, 480, 60))
    print("B strarray groups ssm/ism, rank -1, SSM offsets 0:60:420")


def buckets():
    b = (R / "r0-base/table.f0").read_bytes()
    assert words(b, 30, 11) == (512, 9, 2, 0, -1, 1, 8, 8, 7, 174, 1)
    assert words(b, 4640, 3) == (6, 7, 10)
    assert words(b, 4692, 2) == (450, 62)
    assert words(b, 4721, 6) == (6, 13, 20, 27, 34, 39)
    assert words(b, 4766, 6) == tuple(range(6))
    assert b[596] == 0x49
    assert struct.unpack_from("<4f", b, 597) == (0, 0.5, 1, 1.5)
    assert struct.unpack_from("<4f", b, 1109) == (7, 7.5, 8, 8.5)
    assert b[709:714] == b"row-0" and words(b, 717, 4) == (5, 6, 0, 10)
    assert words(b, 3584, 4, ">") == (0, 496, 0, -1)
    assert b[3600:3610] == b"row-1row-1"
    assert struct.unpack_from("<3Q", b, 793) == (16, 32, 56)
    v = (R / "r0-base/table.f0i").read_bytes()
    assert struct.unpack_from("<iQ", v) == (0, 968)
    assert struct.unpack_from("<ii2d", v, 32) == (1, 2, 1.0, 2.0)
    print("C r0 B=49hex W@597,1109 S@709 heap@3600 V@793 -> 16,32,56")
    b = (R / "r5-readd/table.f0").read_bytes()
    assert words(b, 58, 1) == (260,)
    assert (words(b, 4648, 1), words(b, 4900, 1)) == ((8,), (9,))
    b = (R / "r7-index2/table.f0").read_bytes()
    assert words(b, 50, 6) == (1, 10, 0, 7, 332, 2)
    assert b[5640:5644] == b[5830:5834] == MAGIC
    assert words(b, 5716, 6) == (28, 56, 394, 28, 450, 62)
    assert words(b, 5854, 3) == (2, 21, 1)
    assert words(b, 5935, 2) == (20, 39) and words(b, 5964, 2) == (8, 9)
    assert struct.unpack_from("<3d", b, 5088) == (30, 30.5, 31)
    assert struct.unpack_from("<3d", b, 5120) == (31.5, 32, 32.5)
    print("C r5 @4616/4868 8/9 columns, r7 @5640/5830 ends 20,39 -> 8,9")
    b = (E / "t07-strings/table.f0").read_bytes()
    assert words(b, 512, 9) == (1, 0, 22, 1, 22, 28, 0, 0, 0)
    assert words(b, 896, 6) == (0, 0, 0, 1, 66, 10)
    assert words(b, 1680, 4, ">") == (1, 2, 1, 1)
    assert b[1696:1702] == b"X\0\0\0\1Y"
    assert b[1746:1756] == b"\0\0\0\1a\0\0\0\1b"
    b = (S / "table.f0").read_bytes()
    assert words(b, 596, 3) == (4, 421, 76)
    assert words(b, 2560, 4, ">") == (0, 496, 0, 5)
    assert words(b, 2997, 4, ">") == (2, 3, 2, 1)
    assert b[3067:3072] + b[3088:3089] == b"r2c2x1"
    assert words(b, 608, 3) == (5, 470, 12)
    assert words(b, 3558, 3, ">") == (1, 0, 1)
    print("C t07 VAR 1,0,22 FIXED 1,66,10 strarray VAR2 spans buckets 4/5")
    b = (E / "t06-ism/table.f0").read_bytes()
    assert words(b, 512, 1) == (100,)
    for j, values in enumerate([(0, 32, 64), (4, 36, 68), (12, 44, 76),
                                (21, 45, 77), (13, 56, 88)]):
        assert words(b, 612 + 28 * j, 7) == (3, 0, 4, 7, *values)
    assert b[537:548] == b"\x0b\0\0\0value 1"
    assert struct.unpack_from("<Q", b, 529) == (16,)
    assert b[528] == b[592] == 1 and b[560] == 0
    a = (E / "t06-ism/table.f0i").read_bytes()
    assert struct.unpack_from("<3i3f", a, 16) == (1, 1, 3, 1.0, 1.0, 1.0)
    b = (E / "t07-strings/table.f1").read_bytes()
    assert words(b, 532, 5) == (2, 0, 3, 0, 8)
    a = (E / "t07-strings/table.f1i").read_bytes()
    assert words(a, 16, 5) == (1, 1, 2, 36, 41)
    assert a[36:46] == b"\1\0\0\0p\1\0\0\0q"
    print("D t06 runs 0,4,7 S@537 ARR@529 t07 ISM runs 0,3 p/q@36,41")


def compare(a, rec):
    code = rec.get("dtype", "str")
    dtype = {"str": object, "uint8": bool}.get(code, code)
    if code == "uint8":
        assert set(rec["values"]) <= {0, 1}
    b = np.asarray(rec["values"], dtype=dtype).reshape(rec["shape"])
    assert a.dtype == b.dtype and a.shape == (1, *b.shape)
    if dtype == object:
        assert [s.encode() for s in a.flat] == [s.encode() for s in b.flat]
    else:
        assert a.tobytes() == b.tobytes()


def cells():
    counts = Counter()
    paired = Path("research/results/mit-design-m2/casacore-endian/tables")
    controls = [E / "t05-tcellsm", *sorted(paired.glob("*.tab"))]
    assert len(controls) == 7
    for p in controls:
        assert _aipsio.table_keywords(p) == {}
        assert all(not d["keywords"] for d in _aipsio.column_descriptions(p).values())
    print("K additional empty keyword controls", len(controls))
    for group in [R, E, S.parent]:
        raw = (group / "oracle.json").read_bytes()
        print(group.name, hashlib.sha256(raw).hexdigest())
        oracle = json.loads(raw)
        for name, case in oracle.get("tables", {"table": oracle}).items():
            if name == "t05-tcellsm":
                continue
            p = group / name
            old = {f: f.read_bytes() for f in p.glob("table.*")}
            with core_ms.open_table(p) as t:
                assert t.nrows == case["nrows"]
                extra = {"INCR"} if p == S else set()
                assert set(t.columns) == set(case["columns"]) | extra
                assert _aipsio.table_keywords(p) == {}
                details = _aipsio.column_descriptions(p)
                assert list(details) == t.colnames()
                if p == S:
                    print("K INCR", t.columns["INCR"], details["INCR"])
                    assert t.getcol("INCR").tolist() == [["X", "Y"]] * 12
                for col, rec in case["columns"].items():
                    desc = details[col]
                    assert desc["keywords"] == {}
                    assert t.columns[col]["supported"]
                    if isinstance(rec, dict) and "cells" not in rec:
                        a = t.getcol(col)
                        compare(a[None], rec)
                        idx = [39, 0, 17, 0, 29]
                        got = t.getcol_rows(col, idx)
                        assert got.shape == a[idx].shape and got.dtype == a.dtype
                        if a.dtype == object:
                            assert [x.encode() for x in got.flat] == [
                                x.encode() for x in a[idx].flat
                            ]
                        else:
                            assert got.tobytes() == a[idx].tobytes()
                        counts["whole+list"] += 1
                        continue
                    items = rec if isinstance(rec, list) else rec["cells"]
                    for row, item in enumerate(items):
                        if item is None:
                            try:
                                t.getcol(col, row, 1)
                            except OSError as exc:
                                assert "has no array" in str(exc)
                            else:
                                raise AssertionError((name, col, row))
                            counts["undefined"] += 1
                        else:
                            compare(t.getcol(col, row, 1), item)
                            counts["cell"] += 1
            assert old == {f: f.read_bytes() for f in p.glob("table.*")}
            counts["tables"] += 1
    print("K", dict(counts))


def boundary():
    r = R / "r0-base"
    t = core.extension().MsTable(str(r))
    short = core.extension().MsTable(str(r), 2)
    assert json.loads(short.describe())["nrows"] == 2
    print("Q", t.describe()[:300])
    s = core.extension().MsTable(str(S))
    e = np.array([], np.uint64)
    for label, call in [
        ("W", lambda: t.read("W", 6, 3, [(1, 2)])),
        ("flags", lambda: t.read("B", 0, 7)),
        ("string", lambda: t.read("S", 0, 2)),
        ("end", lambda: t.read("W", 40, 0)),
        ("empty", lambda: t.read_rows("W", e)),
        ("emptyVar", lambda: t.read_rows("V", e)),
        ("endVar", lambda: t.read("V", 40, 0)),
        ("emptyIncr", lambda: s.read_rows("INCR", e)),
        ("emptyUnset", lambda: s.read_rows("UNSET_VAR", e)),
        ("zeroAxis", lambda: s.read_rows("VAR", np.array([3, 11], np.uint64))),
        ("blank", lambda: s.read("UNSET_FIXED", 0, 1)),
        ("range", lambda: t.read("I", 40, 1)),
        ("list", lambda: t.read_rows("W", np.array([40], np.uint64))),
        ("absent", lambda: t.read("NONE", 0, 1)),
        ("wide", lambda: t.read("W", 0, 1, [(1, 10)])),
        ("zero", lambda: t.read("W", 0, 1, [(0, 0)])),
        ("rank", lambda: t.read("I", 0, 1, [(0, 1)])),
        ("negative", lambda: t.read("W", 0, 1, [(1, -2)])),
        ("mixed", lambda: t.read("V", 0, 2, [(0, 1)])),
        ("axes", lambda: s.read("VAR", 2, 1)),
        ("one", lambda: s.read("VAR", 2, 1, [(1, 1)])),
        ("two", lambda: s.read("VAR", 2, 1, [(1, 2), (0, 1)])),
    ]:
        try:
            raw, *info = call()
            print("Q", label, info, raw.tobytes()[:24].hex())
        except OSError as err:
            print("Q", label, "OSError", err)
    with core_ms.open_table(r) as table:
        w = table.getcol("W", 6, 3, chans=slice(1, 3))
        try:
            table.iscelldefined("V", 1)
        except AttributeError:
            print("Q iscelldefined absent")
    assert w.tobytes() == np.array([[6.5, 7], [7.5, 8], [8.5, 9]], "f4").tobytes()


if __name__ == "__main__":
    metadata()
    buckets()
    cells()
    boundary()
