# SPDX-License-Identifier: MIT
"""M6 tiny public-CLI fixtures. No observation or archive is used."""
import argparse
import importlib.util
import io
import math
import re
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from astropy.io import fits
from snel import core_ms_write, core_writeback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SEED = 20261228
SCALE = f"{math.degrees(1/2048):.17g}deg"
BASE = f"-size 64 64 -padding 1 -scale {SCALE} -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required"
POINTS = [
    (0, 0), (3, 4), (4, 3), (5, 0), (5.7, 0), (-5, 0), (-6, 0), (6, 0),
    (7, 0), (8, 0), (9, 0), (10, 0), (12, 0), (14, 0), (15, 0), (16, 0),
    (17, 0), (18, 0), (19, 0), (20, 0), (21, 0), (24, 0), (25, 0), (26, 0),
    (27, 0), (28, 0), (29, 0), (30, 0), (31, 0), (-30, 0), (-31, 0),
    (0, 26), (0, 30), (26, 26), (25, 27), (-27, 25), (0, -6),
    (28, 28), (27, 28), (1, 0), (2, 0), (3, 0), (4, 0),
]
ANCHORS = [(11, 1), (-10, 5), (0, 12), (8, 9)]
TAPERS = {
    "plain": "", "gauss": "-taper-gaussian 300", "gaussunit": "-taper-gaussian 5amin",
    "cuts": "-minuv-l 160 -maxuv-l 640",
    "outer": "-maxuv-l 640 -taper-tukey 128", "inner": "-minuv-l 160 -taper-inner-tukey 128",
    "both": "-minuv-l 160 -taper-inner-tukey 128 -maxuv-l 640 -taper-tukey 128 -taper-gaussian 300",
    "edge": "-taper-edge 64", "edgecos": "-taper-edge 64 -taper-edge-tukey 128",
    "onlyedgecos": "-taper-edge-tukey 128", "nomax": "-taper-tukey 128",
    "nomin": "-taper-inner-tukey 128",
    "overlap": "-minuv-l 160 -maxuv-l 480 -taper-inner-tukey 320 -taper-tukey 320",
    "nonint": "-taper-edge 75", "edgesub": "-super-weight 2 -taper-edge 64 -taper-edge-tukey 128",
    "gausssub": "-super-weight 2 -taper-gaussian 300",
}


def fixture(path, kind):
    spec = importlib.util.spec_from_file_location("w1", ROOT / "examples/w1_writeback.py")
    w1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w1)
    if kind == "scan":
        xy = ANCHORS + POINTS
        nc = 1 + len(POINTS)
    elif kind == "metres":
        xy = [(3, 4), (5, 12), (0, 5), (0, 0), (7, 24), (8, 15)]
        nc = 1
    elif kind == "rank":
        xy = [(i, 2) for i in range(4)]
        nc = 1
    else:
        xy = ANCHORS + [(6, 0), (6, 0), (15, 3), (16, 3)]
        nc = 4
    n = len(xy)
    ms = w1.make_ms(path, n, nc, nant=4, seed=SEED)
    with core_ms_write.open_table(ms / "ANTENNA", readonly=False) as t:
        t.addrows(4)
        t.putcol("POSITION", np.array([5109224., 2006790., -3239100.]) +
                 150 * np.arange(4)[:, None] * [1., 0.5, 0.2])
        t.putcol("NAME", [f"m{i:03d}" for i in range(4)])
    with core_ms_write.open_table(ms / "FIELD", readonly=False) as t:
        t.addrows(1)
        t.putcol("NAME", ["CAL"])
        t.putcol("PHASE_DIR", np.array([[[0., -1.]]]))
        t.putcol("DELAY_DIR", np.array([[[0., -1.]]]))
        t.putcol("REFERENCE_DIR", np.array([[[0., -1.]]]))
    with core_ms_write.open_table(ms / "OBSERVATION", readonly=False) as t:
        t.addrows(1)
        t.putcol("TELESCOPE_NAME", ["MeerKAT"])
        t.putcell("TIME_RANGE", 0, np.array([5e9, 5e9+64]))
    with core_ms_write.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
        freq = 4. * 299792458 + 1024. * np.arange(nc)
        t.putcell("CHAN_FREQ", 0, freq)
        t.putcol("REF_FREQUENCY", freq[:1])
        t.putcol("TOTAL_BANDWIDTH", np.array([1024. * nc]))
        for col in ("CHAN_WIDTH", "EFFECTIVE_BW", "RESOLUTION"):
            t.putcell(col, 0, np.full(nc, 1024.))
    with core_ms_write.open_table(ms, readonly=False) as t:
        uvw = np.column_stack((8. * (np.array(xy) + 0.125), np.zeros(n)))
        if kind == "metres":
            uvw = np.column_stack((xy, [12., 0., 0., 14., 0., 0.]))
        data = np.zeros((n, nc, 4), np.complex64)
        data[..., 0] = data[..., 3] = 1.
        flag = np.zeros_like(data, bool)
        if kind == "scan":
            flag[4:] = True
            for i in range(len(POINTS)):
                flag[4+i, 1+i] = False
        if kind == "cutend":
            flag[:-2, -1] = True
        if kind == "end":
            flag[:, -1, 0] = True
        if kind == "gap":
            flag[:, 1] = True
        t.putcol("FLAG_ROW", np.zeros(n, bool))
        t.putcol("FLAG", flag)
        t.putcol("DATA", data)
        t.putcol("UVW", uvw)
        t.putcol("WEIGHT", np.full((n, 4), 0.25, np.float32))
    with core_writeback.WriteBack(ms) as writer:
        writer.ensure_column("WEIGHT_SPECTRUM", init="weight")
    with core_ms_write.open_table(ms, readonly=False) as t:
        weights = t.getcol("WEIGHT_SPECTRUM")
        if kind == "rank":
            weights *= np.array([1, 10, 20, 10])[:, None, None]
        if kind == "metres":
            weights *= np.array([1, 2, 4, 8, 16, 32])[:, None, None]
        if kind in ("mf", "end", "gap", "cutend"):
            weights[-1, :, :] *= np.array([1, 2, 4, 8])[:, None]
        t.putcol("WEIGHT_SPECTRUM", weights)
    return ms


def jobs():
    yield "metres", "mlo", "-weight natural -minuvw-m 5 -maxuvw-m 13"
    yield "metres", "mhi", "-weight natural -minuvw-m 13 -maxuvw-m 17"
    for name, opt in TAPERS.items():
        yield "scan", name, f"-weight natural -channels-out {len(POINTS)+1} {opt}"
    for name, opt in {
        "r0": "-weighting-rank-filter 0", "r1": "-weighting-rank-filter 1",
        "r3": "", "r4": "-weighting-rank-filter 1 -weighting-rank-filter-size 4",
        "rs": "-super-weight 2 -weighting-rank-filter 0",
        "rg": "-weighting-rank-filter 1 -taper-gaussian 1500",
        "rc": "-weighting-rank-filter 1 -maxuv-l 96",
    }.items():
        yield "rank", name, "-weight uniform " + opt
    for name, opt in {
        "sep": "", "mf": "-mf-weighting", "join": "-join-channels",
        "off": "-join-channels -no-mf-weighting", "end": "-mf-weighting",
        "gap": "-mf-weighting", "sub": "-channel-range 0 3 -mf-weighting",
        "clip": "-minuvw-m 90 -maxuvw-m 100", "br": "-mf-weighting",
        "bcut": "-mf-weighting -maxuv-l 400", "last": "-mf-weighting -no-mf-weighting",
        "yy": "-mf-weighting", "switch": "-no-mf-weighting -join-channels",
        "pair": "", "pairmf": "-mf-weighting", "joint": "-mf-weighting",
        "rowbr": "-minuvw-m 90 -maxuvw-m 100",
    }.items():
        mode = "briggs 0.5" if name in ("br", "bcut", "rowbr") else "uniform"
        kind = "end" if name == "yy" else name if name in ("end", "gap") else "mf"
        count = {"sub": 3, "pair": 2, "pairmf": 2, "joint": 1}.get(name, 4)
        yield kind, name, f"-weight {mode} -channels-out {count} {opt}"
    for n, tag in [(4, "full"), (3, "trim")]:
        for k, variant in [(1, "one"), (n, "cube")]:
            yield "cutend", f"{tag}{variant}", (
                f"-weight briggs 0.5 -channels-out {k} -channel-range 0 {n} "
                "-mf-weighting -maxuv-l 400"
            )


def probe(d, names):
    expected_refusal = {"nomax": 0, "end": 3, "gap": 1, "fullcube": 3}
    unexpected = []
    observed = set()
    for kind, name, opts in jobs():
        if names and name not in names:
            continue
        observed.add(name)
        ms = d / (kind + ".ms")
        if not ms.exists():
            fixture(ms, kind)
        base = BASE.replace("-pol I", "-pol YY") if name == "yy" else BASE
        cmd = [sys.executable, "-I", "-B", "-W", "ignore", "-m", "snel.gemclean",
               "-name", str(d / name), *base.split(), *opts.split(), str(ms)]
        done = subprocess.run(cmd, text=True, capture_output=True, errors="replace")
        if done.returncode:
            print(name, "exit", done.returncode, [s for s in done.stderr.splitlines()
                  if "weighted" in s or "error:" in s.lower()][:2], flush=True)
            expected = f"output channel {expected_refusal.get(name)} has no weighted visibilities"
            if done.returncode != 2 or expected not in done.stderr:
                unexpected.append(name)
            continue
        if name in expected_refusal:
            unexpected.append(name)
        files = sorted(p for p in d.glob(name + "-*dirty.fits") if "MFS" not in p.name)
        requested = opts.split()
        nout = int(requested[requested.index("-channels-out") + 1]) if "-channels-out" in requested else 1
        if len(files) != nout:
            raise ValueError(f"{name} returned {len(files)} dirty planes, expected {nout}")
        h = [fits.getheader(f) for f in files]
        values = np.array([float(x["WSCIMGWG"]) for x in h])
        if kind == "scan":
            delta = values[1:] - values[0]
            if name in ("gauss", "gaussunit"):
                tests = [0, 1, 6, 9, 11, 12, 15, 19, 24, 29, 33, 36]
                print(name, "f32 hex", [f"{x:08x}" for x in delta[tests].astype("f4").view("u4")])
            print(name, values[0], np.round(delta, 8).tolist(), flush=True)
        else:
            print(name, values.tolist(), [x.get("WSCNVIS") for x in h],
                  [x.get("WSCVWSUM") for x in h], flush=True)
            if name == "rg":
                # Four known factors, single rounding vs two, tested against the header.
                val = [0.3125, 0.1, 0.05, 0.1]
                gains = np.array([math.exp(-(math.pi * math.radians(1500 / 3600) * 32)**2
                                           * (4+i*i) / (4*math.log(2))) for i in range(4)])
                f = np.float32(val * gains)
                q = np.array([1, 10, 20, 10], dtype="f4")
                print("rg header", values[0].hex(), "wide", (q.astype("f8") @ f).hex(),
                      "narrow", (q*f).sum(dtype="f8").hex())
    if set(names) - observed or unexpected:
        raise ValueError(f"missing {sorted(set(names) - observed)}, unexpected status {unexpected}")
    print("checked statuses and plane counts", len(observed))


def prepare(make_inputs):
    # Only the coordinator runs the emitted commands, in the container.
    root = HERE / "inputs"
    if make_inputs:
        root.mkdir()
    for kind, name, opts in jobs():
        d = root / name
        if make_inputs:
            d.mkdir()
            fixture(d / "x.ms", kind)
        base = BASE.replace("-pol I", "-pol YY") if name == "yy" else BASE
        print(f"(cd {name} && wsclean -gridder wgridder -no-min-grid-resolution "
              f"-make-psf -save-weights -store-imaging-weights -name w {base} {opts} "
              "x.ms >log 2>&1)")


def readback():
    """Read glacier's 3.7 products in place. Never run an imager in this mode."""
    root = HERE / "inputs"
    with redirect_stdout(io.StringIO()) as commands:
        prepare(False)
    lines = commands.getvalue().splitlines()
    assert lines == (HERE / "prepare-glacier.txt").read_text(encoding="utf-8-sig").splitlines()
    shell = (HERE / "wsclean37.sh").read_text().splitlines()
    assert lines == [s for s in shell if s.startswith("(cd ")]
    stdout = (HERE / "wsclean37-glacier-stdout.txt").read_text(encoding="utf8")
    assert "WSClean version 3.7 " in stdout and "Git commit hash: v3.7" in stdout
    assert [s for s in stdout.splitlines() if "\t" in s] == [f"{n}\t0" for _, n, _ in jobs()]
    assert not (HERE / "wsclean37-glacier-stderr.txt").read_bytes()
    planes = grids = columns = empty = 0
    saved = {}
    for kind, name, opts in jobs():
        d = root / name
        log = (d / "log").read_text(encoding="utf8", errors="replace")
        assert "WSClean version 3.7 " in log, name
        files = sorted(p for p in d.glob("w*-dirty.fits") if "MFS" not in p.name)
        requested = re.search(r"-channels-out (\d+)", opts)
        assert len(files) == (int(requested[1]) if requested else 1), name
        planes += len(files)
        headers = [fits.getheader(p) for p in files]
        w, count, q = np.array([[h[k] for h in headers] for k in ("WSCIMGWG", "WSCNVIS", "WSCVWSUM")])
        logged = re.findall(r"Gridded visibility count: (\d+)", log)
        assert list(map(int, logged)) == np.repeat(count, 2).tolist(), name
        for i in np.flatnonzero(count == 0):
            empty += 1
            assert w[i] == q[i] == 0 and all(headers[i][k] == 0 for k in ("BMAJ", "BMIN", "BPA"))
            for product in ("dirty", "image", "psf"):
                a = fits.getdata(d / files[i].name.replace("dirty", product))
                assert a.size == 4096
                assert (a == 0).all() if product == "psf" else np.isnan(a).all()

        with core_ms_write.open_table(d / "x.ms", readonly=True) as t:
            try:
                col = t.getcol("IMAGING_WEIGHT_SPECTRUM")
            except OSError as exc:
                if "column IMAGING_WEIGHT_SPECTRUM does not exist" not in str(exc):
                    raise
                col = None
            assert (col is None) == ("Reordering x.ms" in log) == (len(files) > 1), name
            if col is not None:
                columns += 1
                flags = t.getcol("FLAG")
                assert col.shape == flags.shape and col.dtype == np.float32
                assert col[..., 0].tobytes() == col[..., 3].tobytes()
                assert col[..., 1:3].tobytes() == bytes(col[..., 1:3].nbytes)
                print(name, col.shape, "XX", col[..., 0].T.tolist(),
                      "flagged XX", col[..., 0][flags[..., 0]].tolist())
                if kind == "rank":
                    weights = np.array([1, 10, 20, 10], dtype="f4")
                    for dtype in ("f4", "f8"):
                        print(name, dtype, (weights.astype(dtype) * col[:, 0, 0]).sum(dtype="f8"))

        g = [fits.getdata(p).squeeze() for p in sorted(d.glob("w*-weights.fits"))]
        assert len(g) == (1 if "Precalculating MF weights" in log else len(files)), name
        grids += len(g)
        for grid in g:
            assert grid.tobytes() == grid[::-1, ::-1].tobytes(), name
        if kind == "scan":
            # Coordinates are known from the fixture. Check the saved positive-v half
            # against the independent change in the dirty header, including cut cells.
            delta = w[1:] - w[0]
            factors = []
            for (x, y), grid in zip(POINTS, g[1:], strict=True):
                half = len(grid) // 2
                step = 32 // half
                sign = -1 if y + 0.125 < 0 else 1
                ix, iy = [math.floor(sign * (u + 0.125) / step) for u in (x, y)]
                factors.append(grid[half + iy, half + ix])
            np.testing.assert_allclose(factors, delta, rtol=0, atol=1e-12, err_msg=name)
            print(name, w[0], np.round(delta, 8).tolist(), "empty", int((count == 0).sum()))
        else:
            saved[name] = g
            print(name, w.tolist(), count.tolist(), q.tolist())
            print(name, "grid", [a[len(a) // 2:][a[len(a) // 2:] != 0].tolist() for a in g])

    for ref, cases in (("mf", ["join", "last", "joint", "pairmf"]), ("sep", ["off", "switch"]),
                       ("end", ["sub"]), ("fullone", ["fullcube"]), ("trimone", ["trimcube"])):
        for name in cases:
            assert all(a.tobytes() == b.tobytes()
                       for a, b in zip(saved[ref], saved[name], strict=True)), name
    for a, b in (("end", "sub"), ("fullcube", "trimcube")):
        for i in range(3):
            p = f"w-{i:04}-dirty.fits"
            x, y = (fits.getdata(root / n / p) for n in (a, b))
            print(a, b, i, "same pixel bytes", x.tobytes() == y.tobytes(),
                  "max absolute difference", float(np.max(np.abs(x - y))))
    print(len(lines), "commands", planes, "planes", grids, "grids", columns, "columns", empty, "empty")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--commands", action="store_true")
    parser.add_argument("--readback", action="store_true")
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    if args.readback:
        readback()
    elif args.prepare or args.commands:
        prepare(args.prepare)
    else:
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            try:
                probe(Path(tmp), args.names)
            except Exception as exc:
                print(type(exc).__name__, str(exc))
                sys.exit(1)
