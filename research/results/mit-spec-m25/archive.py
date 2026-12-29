# SPDX-License-Identifier: MIT
"""Stored NPZ fixture, ranges, bounds, layout, object refusal. Offline."""
import io
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np


def report(tag, fn, *args):
    try:
        value = fn(*args)
        if isinstance(value, np.ndarray):
            print(tag, value.dtype, value.shape, value.ravel()[:2])
        else:
            print(tag, value)
        return value
    except Exception as exc:
        print(tag, type(exc).__name__, str(exc))


class Reader:
    """Instrument the caller-provided byte source only."""

    def __init__(self, data):
        self.data = data
        self.size = len(data)
        self.calls = []

    def __call__(self, start, count):
        self.calls.append((start, count))
        return self.data[start : start + count]


def trial(b, read, cube):
    members = report("members", b.npz_members, read)
    print("requested", read.calls)
    if not members:
        return
    for name, entry in members.items():
        if name != "beam.npy":
            report(name, b.read_member, read, entry)
    meta = members["beam.npy"]
    read.calls.clear()
    whole = report("whole beam", b.read_member, read, meta)
    if whole is not None:
        print("whole array equality", np.array_equal(whole, cube), "write", whole.flags.writeable)
    print("whole requests", read.calls)
    for pos in ((0, 0, 0), (2, 1, 3), (3, 2, 4), (4, 0, 0), (0, 3, 0),
                (0, 0, 5), (-1, 0, 0), (0, -1, 0), (0, 0, -1)):
        report(("offset", pos), b.map_offset, meta, *pos)
    for pos in ((0, 0, 0, 1), (2, 1, 3, 1), (3, 2, 4, 1), (1, 2, 1, 3),
                (0, 0, 4, 2), (0, 0, 3, 0), (0, 0, 5, 0), (0, 0, -1, 1), (0, 0, 1, -1)):
        read.calls.clear()
        maps = report(("maps", pos), b.read_maps, read, meta, *pos)
        print("requested", read.calls)
        if maps is not None:
            pol, ant, start, count = pos
            ref = cube[pol, ant, start : start + count]
            print("array_equal", np.array_equal(maps, ref), "writable", maps.flags.writeable)


def run(b):
    if b is not None:
        path = Path("tests/data/core-backends-golden.npz")
        reader = b.file_reader(path)
        print("file reader", type(reader).__name__, reader.size)
        report("golden index", b.npz_members, reader)
        if isinstance(reader, tuple):
            print("reader tuple", [type(x).__name__ for x in reader])
            reader = next(x for x in reader if callable(x))
        for pair in ((0, 4), (1, 2), (3, 0), (path.stat().st_size - 2, 5)):
            report(("file", pair), reader, *pair)
        report("sha", b.sha256_file, path)
    rng = np.random.default_rng(3)
    cube = (rng.normal(size=(4, 3, 5, 8, 8)) + 1j * rng.normal(size=(4, 3, 5, 8, 8))).astype("c8")
    for label, save, beam in [
        ("stored", np.savez, cube),
        ("big", np.savez, cube.astype(">c8")),
        ("column-major", np.savez, np.asfortranarray(cube)),
        ("compressed", np.savez_compressed, cube),
    ]:
        output = io.BytesIO()
        save(output, beam=beam, freq_MHz=np.arange(5.0), antnames=np.array([b"a", b"b", b"c"]))
        print(label, len(output.getvalue()))
        if b is None:
            with ZipFile(output) as z:
                for info in z.infolist():
                    print((info.filename, info.header_offset, info.compress_type, info.file_size))
                with z.open("beam.npy") as member:
                    print("version", np.lib.format.read_magic(member))
                    print("array", np.lib.format.read_array_header_1_0(member), member.tell())
            continue
        if "--temporary-fixtures" in sys.argv:
            with TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
                path = Path(tmp) / "cube.npz"
                path.write_bytes(output.getvalue())
                read = b.file_reader(path)
                entries = report("file members", b.npz_members, read)
                if entries:
                    entry = entries["beam.npy"]
                    for pos in ((0, 0, 0, 1), (2, 1, 3, 1), (3, 2, 4, 1), (1, 2, 1, 3)):
                        values = report(("file maps", pos), b.read_maps, read, entry, *pos)
                        p, a, c, count = pos
                        print("array_equal", np.array_equal(values, beam[p, a, c : c + count]))
                    report("file freq", b.read_member, read, entries["freq_MHz.npy"])
                del read
        try:
            trial(b, Reader(output.getvalue()), beam)
        except Exception as exc:
            print(label, type(exc).__name__, str(exc))
    if b is None:
        for p, a, c in ((0, 0, 0), (2, 1, 3), (3, 2, 4), (1, 2, 1)):
            print("input", p, a, c, cube[p, a, c, 0, :2])
        return
    data = io.BytesIO()
    np.savez(data, names=np.array(["a", None], dtype=object))
    read = Reader(data.getvalue())
    members = report("object", b.npz_members, read)
    if members:
        report("object payload", b.read_member, read, members["names.npy"])
    buf = io.BytesIO()
    np.save(buf, cube)
    forced = io.BytesIO()
    with ZipFile(forced, "w") as z:
        with z.open("beam.npy", "w", force_zip64=True) as f:
            f.write(buf.getvalue())
    read = Reader(forced.getvalue())
    print("zip64 local size sentinel", forced.getvalue()[18:26].hex())
    entry = report("zip64", b.npz_members, read)
    if entry:
        report("zip64 last", b.read_maps, read, entry["beam.npy"], 3, 2, 4, 1)
    short = io.BytesIO()
    with ZipFile(short, "w") as z:
        z.writestr("beam.npy", buf.getvalue()[:-256])
    read = Reader(short.getvalue())
    entry = report("short payload", b.npz_members, read)
    if entry:
        report("short last", b.read_maps, read, entry["beam.npy"], 3, 2, 4, 1)
        report("short whole", b.read_member, read, entry["beam.npy"])
    for name, payload in (("text.txt", b"hello"), ("bad.npy", b"not an array")):
        data = io.BytesIO()
        with ZipFile(data, "w") as z:
            z.writestr(name, payload)
        report(name, b.npz_members, Reader(data.getvalue()))
    data = io.BytesIO()
    np.savez(data, beam=cube)
    payload = data.getvalue()
    for length in (186, 30700, 30906, len(payload) - 1):
        read = Reader(payload[:length])
        entries = report(("truncated", length), b.npz_members, read)
        print("requests", read.calls)
        if entries:
            report("last", b.read_maps, read, entries["beam.npy"], 3, 2, 4, 1)
    for data in (b"", b"no archive", output.getvalue()[:80]):
        report(("bad", len(data)), b.npz_members, Reader(data))


if __name__ == "__main__":
    try:
        run(None)
        from snel import beam_holography

        run(beam_holography)
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        raise SystemExit(1) from None
