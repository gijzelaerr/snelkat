# SPDX-License-Identifier: MIT
"""Compare public reads with fixture oracles. Run at the repo root."""

import json
import struct
from pathlib import Path

import numpy as np
from snel import core_ms

ROOT = Path("tests/data")
counts = {}


def expect(case, got, want):
    assert got.shape == want.shape and got.dtype == want.dtype, case
    if want.dtype == object:
        assert [s.encode() for s in got.flat] == [s.encode() for s in want.flat], case
    else:
        assert got.tobytes() == want.tobytes(), case
    counts[case] = counts.get(case, 0) + 1


def array(rec):
    dtype = rec.get("dtype", "str")
    if dtype == "uint8":  # The edge oracle records the Boolean column as 0 and 1.
        assert set(rec["values"]) <= {0, 1}
    kind = {"str": object, "uint8": bool}.get(dtype, dtype)
    return np.asarray(rec["values"], dtype=kind).reshape(rec["shape"])


def cells(table, name, entries):
    for row, rec in enumerate(entries):
        if rec is None:
            try:
                table.getcol(name, row, 1)
            except OSError as exc:
                assert "has no array" in str(exc), (name, row, str(exc))
                counts["refusal"] = counts.get("refusal", 0) + 1
                continue
            raise AssertionError((name, row))
        expect("cell", table.getcol(name, row, 1), array(rec)[None, ...])


def offsets(raw, parts):
    found = [raw.index(part) for part in parts]
    for i, part in zip(found, parts, strict=True):
        assert raw.find(part, i + 1) == -1
    return found


def marker(name, version, order=">"):
    # Length, label and version only. These are fixture fingerprints, not a decoder.
    return struct.pack(f"{order}I{len(name)}sI", len(name), name.encode(), version)


def known_cell(kind, row, shape):
    i, j = np.indices(shape)
    if kind == "boolean":
        return (row + i + j) % 3 == 0
    values = row * 1000 + i * 10 + j
    if kind in ("complex", "dcomplex"):
        values = values - 1j * values
    dtype = {"complex": "<c8", "dcomplex": "<c16", "float": "<f4", "double": "<f8"}
    return values.astype(dtype[kind])


def check_payload(path, file_id, rows, tile, depth):
    """Test the proposed placement of every live value, ignoring padding."""
    raw = (path / f"table.f0_TSM{file_id}").read_bytes()
    n, width = rows[0].shape
    across = (width + tile - 1) // tile
    slots = ((len(rows) + depth - 1) // depth) * across * depth * n * tile
    if rows[0].dtype == np.dtype(bool):
        words = np.unpackbits(np.frombuffer(raw, "u1"), bitorder="little")
    else:
        words = np.frombuffer(raw, rows[0].dtype)
    assert words.size == slots, (path, file_id, words.size, slots)
    # In these examples each tile spans the entire first Python cell dimension.
    blocks = words.reshape(-1, across, depth, n, tile)
    for r, expected in enumerate(rows):
        strips = blocks[r // depth, :, r % depth]
        cell = np.concatenate(strips, axis=1)[:, :width]
        assert cell.tobytes() == expected.tobytes(), (path, file_id, r)
    live = sum(x.size for x in rows)
    print(path.name, file_id, len(raw), "bytes,", live, "live values")


def tiled():
    base = Path(__file__).with_name("casacore-tiled")
    doc = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    # Hypotheses specific to the supplied files, in fast-axis and row units.
    placement = {
        "tcol-c8.tab": (4, 5),
        "tcol-f4.tab": (2, 3),
        "tcol-b.tab": (4, 4),
        "tcol-c16.tab": (2, 4),
        "tshape-c8.tab": (4, 4),
        "tcell-f8.tab": (3, 1),
        "tshape-f4-fixed.tab": (4, 2),
    }
    assert {d["name"] for d in doc["tables"]} == placement.keys()
    for d in doc["tables"]:
        path = base / d["name"]
        assert d["readback_ok"] and d["rows"] == len(d["row_shapes"])
        assert sorted(p.name for p in path.iterdir()) == sorted(d["files"])
        samples = [
            known_cell(d["dtype"], r, shape) for r, shape in enumerate(d["row_shapes"])
        ]
        tile, depth = placement[path.name]
        dat = (path / "table.dat").read_bytes()
        header = (path / "table.f0").read_bytes()
        table = marker("Table", 2) + struct.pack(">II", len(samples), 1)
        assert dat[8:].startswith(table)
        start = dat.index(marker("TableDesc", 2)) - 4
        end = start + struct.unpack_from(">I", dat, start)[0]
        assert dat[end:].startswith(struct.pack(">iI", -2, len(samples)))
        assert marker("TableRecord", 1) in dat and marker("RecordDesc", 2) in dat
        assert dat.count(b"\x00\x00\x00\x04NOTE") == 1
        assert dat.count(b"\x00\x00\x00\x15values: see README.md") == 1
        assert header[8:].startswith(marker(d["manager"], 1))
        assert marker("TiledStMan", 2) in header
        assert (path / "table.lock").read_bytes()[272:].startswith(marker("sync", 1))
        positions = [tuple(d["tile_shape"])]
        by_shape = {}
        for cell in samples:
            by_shape.setdefault(cell.shape, []).append(cell)
        per_cell = d["manager"] == "TiledCellStMan"
        first = int(d["manager"] == "TiledShapeStMan")
        for file_id, ((n, width), rows) in enumerate(by_shape.items(), first):
            check_payload(path, file_id, rows, tile, depth)
            if per_cell:
                positions.extend([(width, n), (tile, n)])
            else:
                positions.extend([(width, n, len(rows)), (tile, n, depth)])
        for pos in positions:
            body = struct.pack(f">I{len(pos)}I", len(pos), *pos)
            assert marker("IPosition", 1) + body in header
        with core_ms.open_table(path) as t:
            assert t.nrows == len(samples) and t.colnames() == ["DATA"]
            assert t.description["little_endian"]
            col = t.description["columns"][0]
            assert col["manager_type"] == d["manager"]
            for r, cell in enumerate(samples):
                expect("tiled cell", t.getcol("DATA", r, 1), cell[None])
            if len(by_shape) == 1:
                assert col["shape"] == list(reversed(samples[0].shape))
                expect("tiled whole", t.getcol("DATA"), np.stack(samples))
            if path.name == "tcol-c8.tab":
                a = np.stack(samples)
                raw = (path / "table.f0_TSM0").read_bytes()
                assert raw[: a[0].nbytes] != a[0].tobytes()
                assert raw[32:40] == a[0, 1, 0].tobytes()
                assert raw[640:648] == a[0, 0, 4].tobytes()
                idx = [11, 0, 5, 5, 4]
                expect("tiled gather", t.getcol_rows("DATA", idx), a[idx])
                for r in (4, 9):
                    expect("tiled range", t.getcol("DATA", r, 3), a[r : r + 3])
                value = t.getcol("DATA", 4, 3, chans=slice(1, 3))
                expect("tiled slice", value, a[4:7, 1:3])
        assert (path / "table.dat").read_bytes() == dat


def probe():
    for group in ("msv2-removed-cols", "msv2-edge", "strarray"):
        base = ROOT / group
        doc = json.loads((base / "oracle.json").read_text(encoding="utf-8"))
        for case, oracle in doc.get("tables", {"table": doc}).items():
            path = base / case
            with core_ms.open_table(path) as t:
                assert t.nrows == oracle["nrows"]
                for name, rec in oracle["columns"].items():
                    if isinstance(rec, list):
                        cells(t, name, rec)
                    elif "cells" in rec:
                        cells(t, name, rec["cells"])
                    else:
                        a = array(rec)
                        expect("whole", t.getcol(name), a)
                        expect("range", t.getcol(name, 5, 12), a[5:17])
                        block = t.getcol_rows(name, list(range(5, 17)))
                        expect("list", block, a[5:17])
                        rows = [39, 0, 17, 0, 29]
                        expect("gather", t.getcol_rows(name, rows), a[rows])
                if case == "r0-base":
                    w = array(oracle["columns"]["W"])
                    expect("slice", t.getcol("W", 6, 3, chans=slice(1, 3)), w[6:9, 1:3])
                    raw = (path / "table.f0").read_bytes()
                    assert raw[8:].startswith(marker("StandardStMan", 3, "<"))
                    assert marker("SSMIndex", 1, "<") in raw
                    parts = [r.tobytes() for r in w.astype("<f4")]
                    print("W row offsets", offsets(raw, parts))
                if case == "t06-ism":
                    raw = (path / "table.f0").read_bytes()
                    assert raw[8:].startswith(marker("IncrementalStMan", 5, "<"))
                    assert marker("ISMIndex", 1, "<") in raw
                if case == "t05-tcellsm":
                    a = array(oracle["columns"]["F32"][2])
                    tile = t.getcol("F32", 2, 1, chans=slice(1, 3))
                    expect("slice", tile, a[None, 1:3])
                    raw = (path / "table.f0_TSM0").read_bytes()
                    words = a.astype("<f4").tobytes()
                    parts = [words[i : i + 4] for i in range(0, len(words), 4)]
                    print("F32 row 2 offsets", offsets(raw, parts))
    tiled()
    print(counts)


if __name__ == "__main__":
    probe()
