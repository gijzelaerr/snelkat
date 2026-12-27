# SPDX-License-Identifier: MIT
"""Issue #194: `snel ingest --pols --applycal` with a channel range, against
katdal 0.24's `mvftoms.py -C -p --applycal` on a synthetic archive. The cases
and limits were frozen in research/ingest-sdp-cal-194.md before the options
were run. Skipped without the `[meerkat]` extra; the comparisons also need
python-casacore (for mvftoms.py itself)."""

import importlib.util
import subprocess
import sys

import numpy as np
import pytest
from snel import meerkat, split
from snel.core_cli import main
from test_ingest_262 import MAIN, SUBTABLES, read

NA, NCH, NCAL = 4, 24, 12
C1 = ["--channels", "5:19", "--pols", "HH,VV", "--applycal", "l1"]


def _cal():
    """K, a two-part B on half the data's channels that changes once, G at
    three times; one B input without its first channels (katdal does not
    extrapolate) and one G input without its second solution."""
    rng = np.random.default_rng(194)

    def cg(*shape):
        amp = rng.uniform(0.5, 2.0, shape)
        return (amp * np.exp(1j * rng.uniform(-3, 3, shape))).astype(np.complex64)

    b0 = cg(NCAL // 2, 2, NA)
    b0[:4, 0, 2] = np.nan
    g1 = cg(2, NA)
    g1[1, 1] = np.nan
    return {
        "n_chans": NCAL,
        "products": {
            "K": [(1, rng.normal(0, 2e-9, (2, NA)))],
            "B0": [(1, b0), (7, cg(NCAL // 2, 2, NA))],
            "B1": [(1, cg(NCAL // 2, 2, NA)), (7, cg(NCAL // 2, 2, NA))],
            "G": [(1, cg(2, NA)), (5, g1), (9, cg(2, NA))],
        },
        "measured_flux": {"J1331+3030": 14.9},
    }


def _archive(root, **kwargs):
    return meerkat.write_synthetic_mvf(
        root, n_ants=NA, n_dumps=12, n_chans=NCH, dump_chunk=4, chan_chunk=8, **kwargs
    )["rdb"]


@pytest.fixture(scope="module")
def archives(tmp_path_factory):
    pytest.importorskip("katdal", reason="needs the [meerkat] extra")
    root = tmp_path_factory.mktemp("mvf194")
    return {
        "full": _archive(root / "full", cal_products=_cal()),
        "two": _archive(root / "two", pols="HH,VV"),
    }


def differences(theirs, ours):
    """Names of the columns that are not exactly equal, rows matched by
    (TIME, ANTENNA1, ANTENNA2)."""
    a, b = read(theirs, MAIN), read(ours, MAIN)
    ka = list(zip(a["TIME"], a["ANTENNA1"], a["ANTENNA2"]))
    kb = {k: n for n, k in enumerate(zip(b["TIME"], b["ANTENNA1"], b["ANTENNA2"]))}
    assert set(ka) == set(kb) and len(ka) == len(kb)
    order = [kb[k] for k in ka]
    bad = [
        n
        for n in MAIN
        if not np.array_equal(
            a[n], b[n][order], equal_nan=n not in ("FLAG", "FLAG_ROW")
        )
    ]
    for sub, names in SUBTABLES.items():
        x, y = read(theirs, names, sub), read(ours, names, sub)
        bad += [f"{sub}.{n}" for n in names if not np.array_equal(x[n], y[n])]
    return bad


def mvftoms(rdb, out, *args):
    subprocess.run(
        [sys.executable, "-m", "katdal.scripts.mvftoms", *args, "-o", str(out), rdb],
        check=True,
        capture_output=True,
    )
    return out


needs_mvftoms = pytest.mark.skipif(
    importlib.util.find_spec("casacore") is None
    or importlib.util.find_spec("katdal") is None,
    reason="mvftoms needs the [meerkat] extra and python-casacore",
)


@needs_mvftoms
@pytest.mark.parametrize(
    ("which", "ours", "theirs"),
    [
        pytest.param("full", ["--pols", "HH,VV"], ["-p", "HH,VV"], id="P1"),
        pytest.param("full", ["--pols", "VV"], ["-p", "VV"], id="P2"),
        pytest.param("full", ["--pols", "VV,HV,HH"], ["-p", "VV,HV,HH"], id="P3"),
        pytest.param("full", ["--applycal", "l1"], ["-f", "--applycal", "l1"], id="A1"),
        pytest.param(
            "full", ["--applycal", "K,B"], ["-f", "--applycal", "K,B"], id="A2"
        ),
        pytest.param(
            "full", C1, ["-C", "5,18", "-p", "HH,VV", "--applycal", "l1"], id="C1"
        ),
        pytest.param(
            "full",
            [*C1, "--no-auto"],
            ["-C", "5,18", "-p", "HH,VV", "--applycal", "l1", "--no-auto"],
            id="C2",
        ),
        pytest.param("two", ["--pols", "HH,VV"], ["-p", "HH,VV"], id="M1"),
    ],
)
def test_equals_mvftoms(archives, tmp_path, which, ours, theirs):
    ref = mvftoms(archives[which], tmp_path / "mvftoms.ms", *theirs)
    main(["ingest", archives[which], str(tmp_path / "snel.ms"), *ours])
    assert differences(ref, tmp_path / "snel.ms") == []


@needs_mvftoms
def test_the_comparison_sees_a_shifted_channel_range(archives, tmp_path):
    ref = mvftoms(archives["full"], tmp_path / "mvftoms.ms",
                  "-C", "6,19", "-p", "HH,VV", "--applycal", "l1")  # fmt: skip
    main(["ingest", archives["full"], str(tmp_path / "snel.ms"), *C1])
    bad = differences(ref, tmp_path / "snel.ms")
    assert {"DATA", "WEIGHT_SPECTRUM", "FLAG", "SPECTRAL_WINDOW.CHAN_FREQ"} <= set(bad)


@pytest.mark.parametrize("extra", [[], C1[:4]], ids=["A1", "C1"])
def test_calibration_changes_data_and_flags_invalid_samples(archives, tmp_path, extra):
    names = ("DATA", "FLAG", "WEIGHT_SPECTRUM")
    raw, cal = tmp_path / "raw.ms", tmp_path / "cal.ms"
    main(["ingest", archives["full"], str(raw), *extra])
    main(["ingest", archives["full"], str(cal), *extra, "--applycal", "l1"])
    a, b = read(raw, names), read(cal, names)
    invalid = b["FLAG"] & ~a["FLAG"]
    assert invalid.any() and not (a["FLAG"] & ~b["FLAG"]).any()
    assert (b["WEIGHT_SPECTRUM"][invalid] == 0).all()
    assert np.array_equal(a["DATA"][invalid], b["DATA"][invalid])
    ok = ~b["FLAG"] & (a["DATA"] != 0)
    assert (a["DATA"][ok] != b["DATA"][ok]).mean() > 0.99
    # A shorter flag list, or the L0 flags, must not let those samples through.
    for n, flags in enumerate((["--flags", "static,cam"], ["--native-flags"])):
        out = tmp_path / f"f{n}.ms"
        main(["ingest", archives["full"], str(out), *extra, "--applycal", "l1", *flags])
        assert read(out, ("FLAG",))["FLAG"][invalid].all()


def test_averaging_equals_ingest_then_split(archives, tmp_path):
    rdb = archives["full"]
    dump = float(meerkat.open_mvf(rdb).dataset.dump_period)
    args = [*C1, "--no-auto"]
    main(["ingest", rdb, str(tmp_path / "a.ms"), *args, "--chanbin", "5",
          "--timebin", str(2 * dump)])  # fmt: skip
    main(["ingest", rdb, str(tmp_path / "n.ms"), *args])
    split.split(tmp_path / "n.ms", tmp_path / "s.ms", chanbin=5, timebin=2 * dump)
    names = [n for n in MAIN if n != "SIGMA_SPECTRUM"]
    a, s = read(tmp_path / "a.ms", names), read(tmp_path / "s.ms", names)
    for name in names:
        assert np.array_equal(a[name], s[name]), name


@pytest.mark.parametrize(
    ("which", "args", "message"),
    [
        ("two", ["--pols", "HH,HV"], "no HV"),
        ("full", ["--pols", "HH,XX"], "unknown product XX"),
        ("full", ["--pols", ","], "no products"),
        ("full", ["--applycal", "nope"], "nope"),
        ("two", ["--applycal", "l1"], "l1"),
        ("two", ["--applycal", "K,B,G"], "K,B,G"),
        ("full", ["--applycal", "l2.G"], "l2.G"),
    ],
)
def test_refusals(archives, tmp_path, capsys, which, args, message):
    out = tmp_path / "x.ms"
    with pytest.raises(SystemExit) as exc:
        main(["ingest", archives[which], str(out), *args])
    assert exc.value.code == 2
    assert message in capsys.readouterr().err
    assert not out.exists()
