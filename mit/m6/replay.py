# SPDX-License-Identifier: MIT
"""Compare standalone M6 with the frozen probes and fresh wheel calls.

Run with -I -B -W ignore and PYTHONWARNINGS=ignore. Only the supplied
synthetic probe constructs MSs. Temporary products stay under target.
"""

import ast
import contextlib
import functools
import importlib.util
import io
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
PROBES = HERE.parents[1] / "research/results/mit-spec-m6"


def load_probe(name):
    spec = importlib.util.spec_from_file_location(name, PROBES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def receipt(name):
    return (
        (PROBES / f"{name}-output-glacier-windows.txt")
        .read_text(encoding="utf-8-sig")
        .splitlines()
    )


def compare_lines(label, got, expected):
    for i, (a, b) in enumerate(zip(got, expected, strict=True), 1):
        if a != b:
            raise AssertionError(f"{label} line {i}: got {a!r}, expected {b!r}")
    print(label, len(got), "lines matched")


def bytes_equal(label, got, expected):
    import numpy as np

    if got.shape != expected.shape or got.dtype != expected.dtype:
        raise AssertionError(f"{label} incompatible shapes or dtypes")
    if got.tobytes() != expected.tobytes():
        words = f"u{min(got.itemsize, 8)}"
        x, y = (np.ascontiguousarray(a).ravel().view(words) for a in (got, expected))
        diff = np.flatnonzero(x != y)
        i = diff[0]
        raise AssertionError(
            f"{label} first word {i}: {x[i]:x} vs {y[i]:x}, {len(diff)} unequal"
        )


def array_replay():
    a = load_probe("array_probe")
    frozen = receipt("array_probe")
    wheel = a.w

    def run(api):
        results = []

        def record(fn):
            @functools.wraps(fn)
            def call(*args, **kw):
                result = fn(*args, **kw)
                if fn.__name__ == "imaging_weights":
                    results.extend(
                        [result["weights"], np.array(list(result["sums"].values()))]
                    )
                    if "grid" in result:
                        results.append(result["grid"])
                elif fn.__name__ == "stokes_i":
                    results.extend(result)
                elif fn.__name__ == "weight_sums":
                    results.append(np.array(list(result.values())))
                else:
                    results.append(result)
                return result

            return call

        a.w = SimpleNamespace(
            CLASSES=api.CLASSES,
            SPEED_OF_LIGHT=api.SPEED_OF_LIGHT,
            DEFAULT_PADDING=api.DEFAULT_PADDING,
            DEFAULT_RANK_FILTER=api.DEFAULT_RANK_FILTER,
            padded_size=api.padded_size,
            grid_shape=api.grid_shape,
            pixel_scale_radians=api.pixel_scale_radians,
            wsclean_wavelengths=record(api.wsclean_wavelengths),
            stokes_i=record(api.stokes_i),
            imaging_weights=record(api.imaging_weights),
            weight_sums=record(api.weight_sums),
        )
        with contextlib.redirect_stdout(io.StringIO()) as out:
            a.api()
            a.stokes()
            a.cells()
            a.rank()
            a.rounding()
            a.golden()
        compare_lines(api.__name__, out.getvalue().splitlines(), frozen)
        return results

    reference = run(wheel)
    candidate = run(w)
    for i, (got, ref) in enumerate(zip(candidate, reference, strict=True)):
        bytes_equal(f"array result {i}", got, ref)
    print(
        "Array buffers including packed sums", len(candidate), "matched byte for byte"
    )
    wavelengths(wheel)
    hand_controls(wheel)
    sum_controls(wheel)
    differential(wheel)


def sum_controls(wheel):
    """A21. Separate the reduction of the selected weights from that of all products."""
    rng = np.random.default_rng(263)
    for i in range(100):
        n = rng.integers(17000, 300000)
        q = rng.uniform(0, 10, n).astype("f4")
        f = rng.uniform(0, 1, n).astype("f4")
        f[rng.random(n) < 0.25] = 0
        if i % 2 == 0:
            q[:2] = [2**54, 1]
            f[:2] = 1
        got = w.weight_sums(q, f)
        expected = wheel.weight_sums(q, f)
        bytes_equal(
            f"A21 case {i}",
            np.array(list(got.values())),
            np.array(list(expected.values())),
        )
    print("A21 matched 100 large standalone sums")


def hand_controls(wheel):
    """Exercise the asymmetric A08 rule, including signed zero and NaN."""
    data = np.ones((6, 5, 4), "c8")
    q = np.ones(data.shape, "f4")
    flags = np.zeros(data.shape, "u1")
    q[..., 0] = [-1, np.nan, -0.0, -np.inf, 1]
    flags[0, :, 3] = 2
    data[1, :, 3] = np.nan
    data[2, :, 3] = complex(1, np.inf)
    data[3, :, 3] = complex(-np.inf, 1)
    flags[4, :, 0] = 1
    q[4, :, 3] = -1
    q[5, :, 3] = np.nan
    got = w.stokes_i(data, q, flags)
    ref = wheel.stokes_i(data, q, flags)
    for a, b in zip(got, ref, strict=True):
        bytes_equal("A08", a, b)
    bytes_equal("unusable YY", got[1][:4], np.zeros((4, 5), "f4"))
    bytes_equal("flagged XX", got[1][4], np.full(5, -4, "f4"))
    print("A08 matched", got[1].size, "hand pairs")


def wavelengths(wheel):
    """A05 can run independently of the Windows-specific transcript on Linux."""
    hz = np.linspace(856e6, 1711791015.625, 4097)
    wave = w.wsclean_wavelengths(hz)
    bytes_equal("A05", wave, wheel.wsclean_wavelengths(hz))
    print(
        "A05",
        len(hz),
        "frequencies matched, plain f64 differences",
        (wave != 299792458 / hz).sum(),
    )


def differential(wheel):
    """Cover varying rectangular dimensions, occupancy and rank windows."""
    rng = np.random.default_rng(263)
    filters = (None, (1, 5), (3, 16), (1.01, 2), (1, 1), (0.999, 8), (1, 30))
    for i in range(252):
        n = int(rng.integers(1, 90))
        c = int(rng.integers(1, 20))
        large = i >= 240
        if large:
            # Cross the parallel threshold, tile ends and partial mask words.
            n, c = [(7003, 39), (137, 2048), (65, 4097)][i % 3]
        uvw = rng.uniform(-15, 15, (n, 3))
        wave = rng.uniform(0.15, 0.35, c)
        q = rng.uniform(0, 10, (n, c)).astype("f4")
        q[rng.random(q.shape) < 0.2] = 0
        selected = rng.integers(0, 5, n, dtype="u1")
        args = (
            uvw,
            wave,
            q,
            selected,
            ("natural", "uniform", "briggs")[i % 3],
            (-0.9, 0.5, 0.0, 0.125)[i % 4],
            (510 if large else 14) + i % 5,
            (302 if large else 28) + i % 7,
            0.01,
            (0.75, 1.0, 1.1, 2.0, 3.0)[i % 5],
            filters[i % 7],
        )
        new, old = (api.imaging_weights(*args) for api in (w, wheel))
        for key in ("weights", "grid"):
            bytes_equal(f"case {i} {key}", new[key], old[key])
        for key, left, right in [
            ("sums", new["sums"], old["sums"]),
            (
                "weight_sums",
                w.weight_sums(q, new["weights"]),
                wheel.weight_sums(q, old["weights"]),
            ),
        ]:
            bytes_equal(
                f"case {i} {key}",
                np.array(list(left.values())),
                np.array(list(right.values())),
            )
    print("240 small and 12 multi-tile seeded array comparisons passed")


def read_fixture(sky, directory, kind):
    def table(part):
        return sky.core_ms_write.open_table(
            directory / (kind + ".ms") / part, readonly=True
        )

    with table("SPECTRAL_WINDOW") as t:
        wave = w.wsclean_wavelengths(t.getcol("CHAN_FREQ")[0])
    with table("") as t:
        uvw, data, weights, flags = (
            t.getcol(k) for k in ("UVW", "DATA", "WEIGHT_SPECTRUM", "FLAG")
        )
    _, q = w.stokes_i(data, weights, flags)
    return uvw, wave, q, weights, flags


def sky_weights(fixture, name, options):
    """Test double for the CLI's selection, channel grouping and header dot.

    Only the grid, Stokes I and factors come from the candidate. No imaging
    or line workflow is implemented here.
    """
    uvw, wave, q, weights, flags = fixture
    opts = options.split()

    def arg(flag, default, cast=float):
        return cast(opts[opts.index(flag) + 1]) if flag in opts else default

    def angle(s):
        return w.pixel_scale_radians(
            float(s[:-4]) * 60 if s.endswith("amin") else float(s)
        )

    mode = arg("-weight", "uniform", str)
    robust = arg("briggs", 0.5)
    scale = 1 / 2048
    super_weight = arg("-super-weight", 1.0)
    level = arg("-weighting-rank-filter", 3.0)
    size = arg("-weighting-rank-filter-size", 16, int)
    tapers = [
        arg("-taper-gaussian", 0, angle),
        arg("-minuv-l", 0),
        arg("-maxuv-l", 0),
        arg("-taper-tukey", 0),
        arg("-taper-inner-tukey", 0),
        arg("-taper-edge", 0),
        arg("-taper-edge-tukey", 0),
    ]
    length = np.sqrt((uvw**2).sum(axis=1))
    selected = (
        (arg("-minuvw-m", 0) <= length) & (length <= arg("-maxuvw-m", np.inf))
    ).astype("u1")
    if name == "yy":
        q = np.where(flags[..., 3], 0, weights[..., 3])
    start, end = 0, len(wave)
    if "-channel-range" in opts:
        i = opts.index("-channel-range")
        start, end = map(int, opts[i + 1 : i + 3])
    nout = arg("-channels-out", 1, int)
    assert (end - start) % nout == 0
    step = (end - start) // nout
    groups = [slice(i, i + step) for i in range(start, end, step)]
    shared = "-join-channels" in opts
    for flag in opts:
        if flag in ("-no-mf-weighting", "-mf-weighting"):
            shared = flag == "-mf-weighting"

    grids = []
    factors = np.zeros_like(q)
    gw, gh = w.grid_shape(64, 64, super_weight)
    for group in [slice(start, end)] if shared else groups:
        batch = np.ascontiguousarray(q[:, group])
        grid = np.empty((gh // 2, gw))
        out = np.empty_like(batch)
        status = core.imaging_weights(
            *batch.shape,
            uvw,
            wave[group],
            batch,
            selected,
            w.CLASSES[mode],
            robust,
            64,
            64,
            scale,
            scale,
            super_weight,
            level,
            size,
            out,
            grid,
            None,
            tapers=tapers,
        )
        assert status == 0, (name, status)
        grids.append(grid[grid != 0].astype("f4").tolist())
        factors[:, group] = out

    headers = []
    for group in groups:
        p = q[:, group].astype("f8") * factors[:, group]
        headers.append(
            [p.sum(), np.count_nonzero(p), q[:, group][p != 0].sum(dtype="f8")]
        )
    return np.array(headers).T, grids, factors, flags


def fits_values(headers):
    # The wheel's FITS cards have 15 digits after the leading digit in
    # scientific notation. Compare the same serialization and readback,
    # retaining the original wide dot for the independent W01 check.
    return np.array([[float(f"{x:.15E}") for x in col] for col in headers])


def format_sky(kind, name, result):
    headers, _, factors, _ = result
    values, counts, sums = fits_values(headers)
    empty = np.flatnonzero(counts == 0)
    if len(empty):
        print(
            name,
            "exit",
            2,
            [f"gemclean: output channel {empty[0]} has no weighted visibilities"],
        )
    elif kind == "scan":
        delta = values[1:] - values[0]
        if name in ("gauss", "gaussunit"):
            idx = [0, 1, 6, 9, 11, 12, 15, 19, 24, 29, 33, 36]
            print(
                name,
                "f32 hex",
                [f"{x:08x}" for x in delta[idx].astype("f4").view("u4")],
            )
        print(name, values[0], np.round(delta, 8).tolist())
    else:
        print(name, values.tolist(), counts.tolist(), sums.tolist())
        if name == "rg":
            q = np.array([1, 10, 20, 10], "f4")
            f = factors[:, 0]
            print(
                "rg header",
                values[0].hex(),
                "wide",
                (q.astype("f8") @ f).hex(),
                "narrow",
                (q * f).sum(dtype="f8").hex(),
            )


def readback(results):
    """Test against the available printed 3.7 observations, including W04's divergence."""
    scans = grids = columns = planes = empty = 0
    for line in receipt("sky_probe-readback"):
        name, _, rest = line.partition(" ")
        if name not in results or "same pixel bytes" in line:
            continue
        # 3.7 used the shared grid for 'last'. The wheel chose 'sep'.
        (values, counts, sums), cells, factors, flags = results[
            "mf" if name == "last" else name
        ]
        if " flagged XX " in rest:
            col, flagged = rest.split(" XX ", 1)[1].split(" flagged XX ")
            bytes_equal(name, factors.T, np.array(ast.literal_eval(col), "f4"))
            bytes_equal(
                name, factors[flags[..., 0]], np.array(ast.literal_eval(flagged), "f4")
            )
            columns += 1
        elif rest.startswith("grid "):
            assert cells == ast.literal_eval(rest[5:]), name
            grids += len(cells)
        elif " empty " in rest:
            base, seq = rest.split(" ", 1)
            seq, n = seq.split(" empty ")
            assert abs(values[0] - float(base)) <= 1e-12, name
            assert np.round(values[1:] - values[0], 8).tolist() == ast.literal_eval(
                seq
            ), name
            assert (counts == 0).sum() == int(n), name
            scans += 1
            planes += len(values)
            grids += len(values)
            empty += int(n)
        elif rest.startswith("f"):
            dtype, expected = rest.split()
            q = np.array([1, 10, 20, 10], dtype)
            assert (q * factors[:, 0]).sum(dtype="f8") == float(expected), name
        elif rest.startswith("["):
            expected = np.array(ast.literal_eval(rest.replace("] [", "], [")))
            if len(factors) == 4:  # 3.7 rank headers use a narrow product
                values = (np.array([1, 10, 20, 10], "f4") * factors[:, 0]).sum(
                    dtype="f8"
                )
            assert np.all(np.abs(values - expected[0]) <= 1e-12), name
            assert np.array_equal(counts, expected[1]) and np.array_equal(
                sums, expected[2]
            ), name
            planes += len(counts)
            empty += int((counts == 0).sum())
    assert (scans, grids, columns, planes, empty) == (16, 750, 12, 782, 46)
    print(
        "3.7 receipt",
        scans,
        "scans,",
        grids,
        "grids,",
        columns,
        "XX columns,",
        planes,
        "planes,",
        empty,
        "empty",
    )


def outer_controls(sky, directory, fixture):
    for lo, hi in [(0, 44), (1, 2), (0, 1), (2, 44), (40, 41)]:
        opts = (
            f"-weight natural -channels-out 1 -taper-tukey 128 -channel-range {lo} {hi}"
        )
        name = f"control{lo}_{hi}"
        cmd = [
            sys.executable,
            "-I",
            "-B",
            "-W",
            "ignore",
            "-m",
            "snel.gemclean",
            "-name",
            str(directory / name),
            *sky.BASE.split(),
            *opts.split(),
            str(directory / "scan.ms"),
        ]
        done = subprocess.run(
            cmd, capture_output=True, text=True, errors="replace", check=False
        )
        header = sky_weights(fixture, name, opts)[0][:, 0]
        if lo <= 1 < hi:
            assert done.returncode == 0, name
            h = sky.fits.getheader(directory / f"{name}-dirty.fits")
            assert (
                [h[k] for k in ("WSCIMGWG", "WSCNVIS", "WSCVWSUM")]
                == header.tolist()
                == [1.0, 1.0, 1.0]
            )
        else:
            assert (
                done.returncode == 2
                and "weights must have a positive sum" in done.stderr
            ), name
            assert not header.any(), name
    print("T09 single-output controls matched", 5)


def check_headers(sky, directory, name, headers):
    paths = sorted(
        p for p in directory.glob(name + "-*dirty.fits") if "MFS" not in p.name
    )
    returned = [sky.fits.getheader(p) for p in paths]
    raw = np.array(
        [[h[k] for h in returned] for k in ("WSCIMGWG", "WSCNVIS", "WSCVWSUM")],
        "f8",
    )
    bytes_equal(name, fits_values(headers), raw)
    return raw


def wide_taper_controls(directory):
    """T08. Keep anchors inside all cuts so the CLI returns every plane."""
    sky = load_probe("sky_probe")
    sky.ANCHORS = [(0, 0), (-1, 0), (0, 1), (1, 0)]
    sky.POINTS = [(i, 0) for i in range(15)]
    cases = [(256, 288), (256, 384), (400, 464), (256, 500), (256, 512), (256, 640)]
    sky.TAPERS = {f"wide{b}_{d}": f"-maxuv-l {b} -taper-tukey {d}" for b, d in cases}
    wide = directory / "wide"
    wide.mkdir()
    with contextlib.redirect_stdout(io.StringIO()):
        sky.probe(wide, list(sky.TAPERS))
    fixture = read_fixture(sky, wide, "scan")
    for _, name, opts in sky.jobs():
        if name not in sky.TAPERS:
            continue
        headers, _, _, _ = sky_weights(fixture, name, opts)
        raw = check_headers(sky, wide, name, headers)
        b, d = map(int, name.removeprefix("wide").split("_"))
        if d - b <= b and (d - b) % 32 == 0:
            assert raw[0, 1 + (d - b) // 32] - raw[0, 0] == 1.0
    print(
        "T08 wide tapers matched", len(cases), "scans of", len(sky.POINTS) + 1, "planes"
    )


def sky_replay():
    sky = load_probe("sky_probe")
    frozen = receipt("sky_probe")
    with tempfile.TemporaryDirectory(dir=HERE / "target") as tmp:
        directory = Path(tmp)
        start = perf_counter()
        with contextlib.redirect_stdout(io.StringIO()) as fresh:
            sky.probe(directory, [])
        print("Synthetic wheel probe seconds", round(perf_counter() - start, 3))
        compare_lines("wheel sky", fresh.getvalue().splitlines(), frozen)
        fixtures = {
            kind: read_fixture(sky, directory, kind)
            for kind in sorted({j[0] for j in sky.jobs()})
        }
        results = {}
        nplanes = 0
        with contextlib.redirect_stdout(io.StringIO()) as candidate:
            for kind, name, opts in sky.jobs():
                result = sky_weights(fixtures[kind], name, opts)
                results[name] = result
                format_sky(kind, name, result)
                if np.all(result[0][1] > 0):
                    nplanes += check_headers(sky, directory, name, result[0]).shape[1]
            print("checked statuses and plane counts", len(results))
        compare_lines(
            "standalone sky adapter", candidate.getvalue().splitlines(), frozen
        )
        print("Full precision header triples matched", nplanes)
        readback(results)
        outer_controls(sky, directory, fixtures["scan"])
        wide_taper_controls(directory)


if __name__ == "__main__":
    try:
        import numpy as np

        sys.path.insert(0, str(HERE.parent))
        from m6 import core
        from m6 import core_weights as w

        if not sys.flags.isolated or not sys.dont_write_bytecode:
            raise ValueError("use -I -B -W ignore")
        if "wavelengths" in sys.argv:
            from snel import core_weights as wheel

            wavelengths(wheel)
        if len(sys.argv) == 1 or "array" in sys.argv:
            array_replay()
        if len(sys.argv) == 1 or "sky" in sys.argv:
            sky_replay()
    except BaseException as exc:  # noqa: BLE001 - never emit a wheel traceback
        print(type(exc).__name__, str(exc))
        sys.exit(1)
