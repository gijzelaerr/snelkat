# SPDX-License-Identifier: MIT
"""Issue #724: without a mask, CLEAN on short data with few channels fits the
noise and makes every source too faint. snelclean measures the noise from the
half differences of the correlations and warns when the residual ends well
below it. Limit and measurements: research/wrong-results-090.md."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from snel import core_ms_write

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("g8", HERE / "test_g8_snelclean.py")
g8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g8)
WARNING = "CLEAN fitted the noise"
CLEAN = "-niter 20000 -auto-threshold 3"


def simulate(ms, nchan, fmax):
    """4 s of 64 dishes, half of the baselines flagged, 50 point sources."""
    command = [
        sys.executable,
        str(HERE.parent / "examples" / "gemclean_bench_simulate.py"),
    ]
    command += [
        str(ms),
        "--sky",
        "S1",
        "--hours",
        "0.0011",
        "--dt",
        "4",
        "--size",
        "1000",
    ]
    command += [
        "--scale",
        "3",
        "--nchan",
        str(nchan),
        "--fmin",
        "1.177e9",
        "--fmax",
        str(fmax),
    ]
    command += ["--noise-ujy", "4000", "--sky-seed", "5", "--noise-seed", "6"]
    subprocess.run(command, check=True, capture_output=True)
    with core_ms_write.open_table(ms, readonly=False) as t:
        pair = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
        flag = t.getcol("FLAG")
        flag[(np.random.default_rng(1).random((64, 64)) < 0.5)[pair]] = True
        t.putcol("FLAG", flag)
    return ms


@pytest.fixture(scope="module")
def narrow(tmp_path_factory):
    return simulate(tmp_path_factory.mktemp("narrow") / "t.ms", 2, 1.1787e9)


@pytest.fixture(scope="module")
def wide(tmp_path_factory):
    return simulate(tmp_path_factory.mktemp("wide") / "t.ms", 48, 1.68e9)


def image(ms, out, options):
    command = [
        sys.executable,
        "-m",
        "snel.snelclean",
        "-name",
        str(out / "g"),
        "-size",
        "1000",
        "1000",
    ]
    command += [
        "-scale",
        "3asec",
        "-weight",
        "briggs",
        "0",
        "-no-update-model-required",
    ]
    done = g8.run([*command, *options.split(), str(ms)])
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads((out / "g-report.json").read_text(encoding="utf-8")), done.stderr


def test_a_snapshot_without_a_mask_warns(narrow, tmp_path):
    report, err = image(narrow, tmp_path, CLEAN)
    assert report["residual_over_noise"] < 0.7
    assert err.count(WARNING) == 1


def test_a_mask_or_a_wide_band_does_not_warn(narrow, wide, tmp_path):
    report, err = image(narrow, tmp_path, CLEAN + " -mgain 0.8 -auto-mask 5")
    assert report["residual_over_noise"] is None and WARNING not in err
    report, err = image(wide, tmp_path, CLEAN)
    assert report["residual_over_noise"] > 0.7 and WARNING not in err


@pytest.mark.parametrize("options", ["", " -channel-range 1 2", " -average-channels 2"])
def test_the_noise_is_that_of_the_stokes_q_image(narrow, tmp_path, options):
    report, _ = image(narrow, tmp_path, CLEAN + options)
    q, _ = image(narrow, tmp_path, "-pol Q -niter 0" + options)
    assert report["visibility_noise"] == pytest.approx(
        q["run"]["residual_mad_sigma"], rel=0.1
    )


def test_polarised_signal_does_not_raise_the_noise(narrow, tmp_path):
    """A 0.5 Jy Stokes Q source: the cross hands still give the noise."""
    import shutil

    ms = tmp_path / "q.ms"
    shutil.copytree(narrow, ms)
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putcol("DATA", t.getcol("DATA") + np.array([0.5, 0, 0, -0.5], "c8"))
    want, _ = image(narrow, tmp_path, CLEAN)
    got, err = image(ms, tmp_path, CLEAN)
    assert got["visibility_noise"] == pytest.approx(want["visibility_noise"], rel=0.05)
    assert WARNING in err


def test_output_channels(narrow, tmp_path):
    _, err = image(narrow, tmp_path, CLEAN + " -channels-out 2")
    assert err.count(WARNING) == 1 and "2 of 2 groups" in err
    report, err = image(narrow, tmp_path, CLEAN + " -channels-out 2 -join-channels")
    assert 0 < report["residual_over_noise"] < 0.7 and report["visibility_noise"] > 0
    assert [c["clean_fitted_noise"] for c in report["channels"]] == [None, None]
    assert (
        err.count(WARNING) == 1
        and "groups" not in err.split(WARNING)[0].splitlines()[-1]
    )


def edited(ms, out, edit):
    """A copy of `ms` with `edit(table)` done on it."""
    import shutil

    shutil.copytree(ms, out)
    with core_ms_write.open_table(out, readonly=False) as t:
        edit(t)
    return out


def test_a_flagged_channel_of_an_average_takes_no_part(narrow, tmp_path):
    def edit(t):
        flag = t.getcol("FLAG")
        flag[:, 0] = True
        t.putcol("FLAG", flag)

    ms = edited(narrow, tmp_path / "f.ms", edit)
    want, _ = image(ms, tmp_path, CLEAN + " -channel-range 1 2")
    got, err = image(ms, tmp_path, CLEAN + " -average-channels 2")
    assert got["visibility_noise"] == pytest.approx(want["visibility_noise"], rel=0.01)
    assert WARNING in err


def test_the_cross_hands_have_their_own_weights(narrow, tmp_path):
    """Parallel hands with a polarised source, so the cross hands decide. Less
    noise there with the weights to match gives the same noise of Stokes I;
    cross hands without weight are left out."""

    def edit(cross_weight):
        def change(t):
            data = t.getcol("DATA")
            data[..., 1:3] /= 2
            t.putcol("DATA", data + np.array([0.5, 0, 0, -0.5], "c8"))
            for name in {"WEIGHT", "WEIGHT_SPECTRUM"} & set(t.colnames()):
                weight = t.getcol(name)
                weight[..., 1:3] *= cross_weight
                t.putcol(name, weight)

        return change

    want, _ = image(narrow, tmp_path, CLEAN)
    quiet = edited(narrow, tmp_path / "quiet.ms", edit(4))
    got, err = image(quiet, tmp_path, CLEAN)
    assert got["visibility_noise"] == pytest.approx(want["visibility_noise"], rel=0.05)
    assert WARNING in err
    zero = edited(narrow, tmp_path / "zero.ms", edit(0))
    got, _ = image(zero, tmp_path, CLEAN)
    assert got["visibility_noise"] > 1.5 * want["visibility_noise"]  # of Q alone


def test_a_broken_weight_takes_no_part(narrow, tmp_path):
    """One visibility with a NaN weight and a huge value, not gridded."""

    def edit(t):
        name = "WEIGHT_SPECTRUM" if "WEIGHT_SPECTRUM" in t.colnames() else "WEIGHT"
        row = int(np.flatnonzero(~t.getcol("FLAG").any(axis=(1, 2)))[0])
        weight, data = t.getcol(name), t.getcol("DATA")
        weight[row, ..., 3] = np.nan
        data[row, :, 0], data[row, :, 3] = 1e5, -1e5
        t.putcol(name, weight)
        t.putcol("DATA", data)

    want, _ = image(narrow, tmp_path, CLEAN)
    got, err = image(edited(narrow, tmp_path / "n.ms", edit), tmp_path, CLEAN)
    assert got["visibility_noise"] == pytest.approx(want["visibility_noise"], rel=0.01)
    assert WARNING in err


def test_a_cube_warns_for_the_planes_that_need_it(narrow, tmp_path):
    """Channel 1 has noise in the half differences and nothing in Stokes I, so
    CLEAN fits channel 0 only."""
    from snel import line_image

    def edit(t):
        data = t.getcol("DATA")
        data[:, 1, 3] = -data[:, 1, 0]
        t.putcol("DATA", data)

    ms = edited(narrow, tmp_path / "c.ms", edit)
    said = []
    options = ["-size", "1000", "1000", "-scale", "3asec", "-weight", "briggs", "0"]
    line_image.run(
        ms, tmp_path / "c", options + CLEAN.split(), (0, 2), 2, log=said.append
    )
    said = [line for line in said if WARNING in line]
    assert len(said) == 1 and said[0].endswith("output plane 0")
