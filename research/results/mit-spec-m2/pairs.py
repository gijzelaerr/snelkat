# SPDX-License-Identifier: MIT
"""Fingerprint only the six supplied tables, using known offsets and writer inputs."""

import hashlib
import json
import struct
from pathlib import Path

import numpy as np
from snel import core_ms

BASE = Path("research/results/mit-design-m2/casacore-endian/tables")
MAGIC = b"\xbe" * 4


def expected():
    # Input values in make_endian.py. Rebuild using integer words for special values.
    i = np.array([0x01020304, -0x0A0B0C0E, 0x7F000001, 1], "i4")
    f = np.array([0x3FC00000, 0xC0100000, 0x53A1, 0x40490FDB], "u4").view("f4")
    d = np.array(
        [0x3FF0000000000001, 1 << 63, 0x400921FB54442D18, 1], "u8"
    ).view("f8")
    c = np.empty((5, 4), "c8")
    for r in range(5):
        c[r].real = f
        c[r].imag = f[::-1] * (r + 1)
    return {
        "I": np.stack([i + r for r in range(5)]),
        "F": np.stack([f * k for k in range(1, 6)]),
        "D": np.stack([d * k for k in range(1, 6)]),
        "C": c,
        "S": np.arange(0x11223344, 0x11223349, dtype="i4"),
    }


def check(raw, pos, order, fmt, *values):
    target = struct.pack(order + fmt, *values)
    assert raw[pos : pos + len(target)] == target, (pos, fmt, values)


def frame(raw, pos, order, size, name, v):
    assert raw[pos : pos + 4] == MAGIC
    check(raw, pos + 4, order, f"II{len(name)}sI", size, len(name), name.encode(), v)


def fingerprint(entry, files, want):
    manager = entry["manager"]
    little = int(entry["endian_asked"] == "little")
    order = "<" if little else ">"
    data = files["table.dat"]
    assert data[:48].hex() == entry["table_dat_first_48_bytes_hex"]
    frame(data, 0, ">", len(data) - 4, "Table", 2)
    check(data, 21, ">", "III10s", 5, little, 10, b"PlainTable")
    lock = files["table.lock"]
    check(lock, 260, ">", "I", len(lock) - 264)
    frame(lock, 264, ">", len(lock) - 268, "sync", 1)
    check(lock, 284, ">", "II", 5, 5)
    tile = manager == "TiledColumnStMan"
    ism = manager == "IncrementalStMan"
    f = files["table.f1" if tile else "table.f0"]
    if ism:
        frame(data, 1275, ">", 20, "ISM", 3)
        frame(f, 0, order, 52 + little, manager, 4 + little)
        if little:
            assert f[32] == 0
        check(f, 32 + little, order, "6i", 32768, 1, 1, 4, 0, -1)
        check(f, 512, order, "I", 184)
        for j in range(5):
            offsets = [36 * r + 8 * j for r in range(5)]
            check(f, 696 + j * 44, order, "11I", 5, *range(5), *offsets)
        frame(f, 33280, order, 78, "ISMIndex", 1)
        check(f, 33304, order, "I", 1)
        check(f, 33308, order, "II5s4I", 29, 5, b"Block", 1, 2, 0, 5)
        check(f, 33337, order, "II5s3I", 25, 5, b"Block", 1, 1, 0)
        scalar = [548 + 36 * r for r in range(5)]
    else:
        frame(data, 1309 if tile else 1257, ">", 82 if tile else 102, "SSM", 2)
        frame(f, 0, order, 69 + little, "StandardStMan", 2 + little)
        if little:
            assert f[29] == 0
        header = (128, 3, 2, 0, -1, 2, 2, 0) if tile else (1152, 2, 2, 0, -1, 1, 1, 8)
        check(f, 29 + little, order, "11i", *header, -1, 126, 1)
        if tile:
            check(f, 768, ">", "ii", 1, 1)
            check(f, 640, ">", "ii", -1, -1)
            # 120 bytes then 6 after the two link words of bucket 1.
            index = f[776:896] + f[648:654]
        else:
            index = f[1672:1798]
            check(data, 1302, ">", "5I", 0, 256, 512, 768, 1024)
        frame(index, 0, order, 122, "SSMIndex", 1)
        check(index, 24, order, "III", 1, 32, 1 if tile else 5)
        check(index, 76, order, "II5s3I", 25, 5, b"Block", 1, 1, 4)
        check(index, 101, order, "II5s3I", 25, 5, b"Block", 1, 1, 0)
        scalar = [512 + (0 if tile else 1024) + 4 * r for r in range(5)]
    for r, off in enumerate(scalar):
        check(f, off, order, "I", 0x11223344 + r)
    payload = files["table.f0_TSM0" if tile else "table.f0i"]
    if not tile:
        check(payload, 0, order, "IQ", int(ism), len(payload))
    for j, col in enumerate("IFDC"):
        for r, row in enumerate(want[col]):
            if tile:
                pos = (160, 128, 64, 0)[j] + 192 * (r // 2) + row.nbytes * (r % 2)
            else:
                if ism:
                    pointer = 516 + 36 * r + 8 * j
                    target = (16, 48, 80, 128)[j] + 160 * r
                    check(payload, target, order, "I", 1)
                else:
                    pointer = 512 + 256 * j + 8 * r
                    target = (16, 136, 256, 456)[j] + (24 if j < 2 else 40) * r
                check(f, pointer, order, "Q", target)
                pos = target + (12 if ism else 8)
                check(payload, pos - 8, order, "II", 1, 4)
            raw = row.astype(row.dtype.newbyteorder(order)).tobytes()
            assert payload[pos : pos + len(raw)] == raw, (manager, col, r)
    return payload.index(struct.pack(order + "I", 0x01020304))


def main():
    manifest = (BASE / "manifest.json").read_bytes()
    print("manifest", hashlib.sha256(manifest).hexdigest())
    doc = json.loads(manifest)
    assert doc["python-casacore"] == "3.8.1" and len(doc["tables"]) == 6
    want = expected()
    baseline = {}
    for entry in doc["tables"]:
        path = BASE / entry["name"]
        assert entry["readback_ok"] and entry["rows"] == 5
        files = {n: (path / n).read_bytes() for n in entry["files"]}
        for name, b in files.items():
            stats = entry["sentinel_0x01020304"][name]
            assert len(b) == stats["bytes"]
            assert b.count(bytes.fromhex("01020304")) == stats["big"]
            assert b.count(bytes.fromhex("04030201")) == stats["little"]
        off = fingerprint(entry, files, want)
        a = files["table.dat"]
        other = baseline.setdefault(entry["manager"], a)
        if a is not other:
            assert [i for i in range(len(a)) if a[i] != other[i]] == [28]
        bad = []
        with core_ms.open_table(path) as table:
            assert table.description["little_endian"] == bool(a[28])
            for col, expected_array in want.items():
                got = table.getcol(col)
                assert got.shape == expected_array.shape and got.dtype == expected_array.dtype
                if got.tobytes() != expected_array.tobytes():
                    bad.append(col)
                    if col == "I":
                        print("I first word", got.tobytes()[:4].hex())
        assert files == {n: (path / n).read_bytes() for n in entry["files"]}
        print(path.name, len(a), a[28], off, "wheel mismatches", bad)


if __name__ == "__main__":
    main()
