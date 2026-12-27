# SPDX-License-Identifier: MIT
"""The script of research/background-228.md: its flux is `snel lightcurve`'s,
both estimates give a variable source back, and the rule reads as frozen."""

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest
from snel import core_model, core_ms, core_ms_write, simtruth
from snel import lightcurve as lc

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


measure = _load("measure_228", "research/results/background-228/measure.py")
writer = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
FIELD, NTIME = 3, 40


@pytest.fixture(scope="module")
def ms(tmp_path_factory):
    out = tmp_path_factory.mktemp("bg228")
    sim = _load("ts_p1_sim_228", "examples/ts_p1_sim.py")
    argv = ["tsp1-noise", str(out), "--ntime", str(NTIME), "--nant", "16", "--nchan"]
    return Path(sim.main([*argv, "8"]))


@writer
def test_the_flux_is_that_of_snel_lightcurve(ms):
    _, _, centre = core_model.band(ms, FIELD)
    points = np.array([[1e-3, -2e-3], [-4e-3, 5e-4]])
    named = []
    for k, (el, em) in enumerate(points):
        ra, dec = simtruth.radec(el, em, *centre)
        named.append((f"p{k}", math.degrees(ra), math.degrees(dec)))
    offsets = np.stack([measure.ring(1e-4)])
    f, controls, beams, valid = measure.curves(
        ms,
        FIELD,
        points,
        offsets,
        model="MODEL_DATA",
        column="DATA",
        log=lambda _: None,
    )
    want = lc.light_curves(ms, named, field=FIELD, column="DATA", images=False)
    assert f.shape == (NTIME, 2) and valid.all()
    assert controls.shape == (NTIME, 2, 1, 8) and beams.shape == (NTIME, 1, 8)
    np.testing.assert_allclose(
        f, np.reshape(want["flux_jy"], f.shape), rtol=1e-6, atol=1e-9
    )


@writer
@pytest.mark.parametrize("ring", range(len(measure.RINGS)))
def test_a_variable_source_on_a_constant_background_comes_back(ms, ring):
    freq, _, _ = core_model.band(ms, FIELD)
    rows, sels = measure.selection(ms, FIELD)
    point = np.array([1e-3, -2e-3])
    one = {"kind": "point", "l": point[0], "m": point[1], "flux": 1.0, "alpha": 0.0}
    source = simtruth._component_arrays(
        [{**one, "fwhm_arcsec": 0.0, "ref_freq_hz": 1e9}]
    )
    truth = 1.0 + 0.5 * np.sin(np.arange(NTIME))
    background = 0.3
    f, controls, beams = [], [], []
    with core_ms.open_table(ms) as t:
        r_half = measure.half_radius(t.getcol_rows("UVW", rows), freq)
        offsets = measure.ring(measure.RINGS[ring] * r_half)
        for flux, sel in zip(truth, sels, strict=True):
            uvw = t.getcol_rows("UVW", sel)
            phase = simtruth._predict(uvw, freq, source)
            weight = np.ones(phase.shape, np.float32)
            vis = (flux * phase).astype(np.complex64)
            got = lc.dft(uvw, freq, vis, weight, np.vstack([point, point + offsets]))[0]
            f.append([got[0] + background])
            controls.append((got[1:] + background)[None, None])
            beams.append(measure.beam(uvw, freq, weight, offsets)[None])
    use = np.ones((1, 1, 8), bool)
    got = measure.referenced(np.array(f), np.array(controls), np.array(beams), use)
    for estimate in measure.ESTIMATES:
        error = np.abs(got[0, estimate][:, 0] - truth) / truth
        assert error.max() < 1e-3, (estimate, error.max())


# -- the rule --------------------------------------------------------------------------


def _data(background, noise=1.0, n=450, count=100, seed=1, shared=1.0):
    """f and controls: noise, and a constant offset per position of which the
    controls see the share `shared`."""
    rng = np.random.default_rng(seed)
    b = background * rng.normal(size=count)
    f = noise * rng.normal(size=(n, count)) + b
    c = noise * rng.normal(size=(n, count, 5, 8)) + shared * b[None, :, None, None]
    return f, c, np.zeros((n, 5, 8)), np.ones((count, 5, 8), bool)


def test_rule_nothing_to_correct_is_null():
    found = measure.judge(*_data(0.0))
    assert found["outside_before"] < 0.05
    assert found["verdict"].startswith("null: nothing")


def test_rule_a_shared_background_is_a_gain_and_T_is_preferred():
    found = measure.judge(*_data(0.5))
    assert found["verdict"] == "gain"
    assert found["chosen"]["estimate"] == "T"
    assert all(row["gain_ratio"] < 0.3 for row in found["combinations"])


def test_rule_a_background_the_controls_do_not_see_is_null():
    found = measure.judge(*_data(0.5, shared=0.0))
    assert found["verdict"].startswith("null: no combination")


def test_rule_I_wins_only_when_it_removes_scatter():
    f, c, beams, use = _data(0.5)
    wander = 2 * np.random.default_rng(3).normal(size=(len(f), 1))
    found = measure.judge(f + wander, c + wander[:, :, None, None], beams, use)
    assert found["chosen"]["estimate"] == "I"


def test_held_out_reading_gives_one_combination():
    found = measure.judge(*_data(0.5), only=(2.5, "T"))
    assert len(found["combinations"]) == 1
    assert found["chosen"] == {"ring_in_half_radii": 2.5, "estimate": "T"}


def test_controls_on_sources_are_left_out():
    f, c, beams, use = _data(0.5)
    c[:, 0, :, 0] += 100.0
    use[0, :, 0] = False
    assert measure.judge(f, c, beams, use)["verdict"] == "gain"


def test_layout_needs_five_empty_controls_and_repeats():
    class Half:
        def empty(self, point, radius):
            return point[0] > 0

    r = 7 * lc.ARCSEC
    points, use, offsets = measure.layout(Half(), r, 5, count=10)
    again = measure.layout(Half(), r, 5, count=10)
    assert np.array_equal(points, again[0]) and np.array_equal(use, again[1])
    assert (points[:, 0] > 0).all() and (use.sum(axis=2) >= 5).all()
    assert np.hypot(*points.T).max() <= math.radians(measure.RADIUS_DEG)
    np.testing.assert_allclose(np.hypot(*offsets[1].T), 2.5 * r)


def test_deep_image_reads_the_position_it_is_asked_for(tmp_path):
    fits = pytest.importorskip("astropy.io.fits")
    data = np.random.default_rng(2).normal(size=(1, 1, 200, 220)).astype(np.float32)
    data[0, 0, 120, 60] = 100.0  # row, column
    header = fits.Header()
    header["CTYPE1"], header["CTYPE2"] = "RA---SIN", "DEC--SIN"
    header["CRVAL1"], header["CRVAL2"] = 40.0, -30.0
    header["CDELT1"], header["CDELT2"] = -2 / 3600, 2 / 3600
    header["CRPIX1"], header["CRPIX2"] = 111.0, 101.0
    fits.writeto(tmp_path / "i.fits", data, header)
    sky = measure.DeepImage(tmp_path / "i.fits", np.radians([40.0, -30.0]))
    source = np.array([(60 - 110) * -2, (120 - 100) * 2]) * lc.ARCSEC
    assert not sky.empty(source, 6 * lc.ARCSEC)
    assert not sky.empty(source + [5 * lc.ARCSEC, 0], 6 * lc.ARCSEC)
    assert sky.empty(source + [20 * lc.ARCSEC, 0], 6 * lc.ARCSEC)
    assert sky.empty(source * [-1, 1], 6 * lc.ARCSEC)
    with pytest.raises(ValueError, match="phase centre"):
        measure.DeepImage(tmp_path / "i.fits", np.radians([40.1, -30.0]))


@writer
def test_a_short_block_is_void_and_the_ms_is_left_alone(ms, tmp_path):
    def state():
        return {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in ms.rglob("*")}

    before = state()
    argv = [str(ms), "--image", "none", "--model-column", "MODEL_DATA", "--field"]
    argv += [str(FIELD), "--seed", "1", "--column", "DATA"]
    # a process of its own: the memory limit is for good
    import subprocess
    import sys

    done = subprocess.run(
        [sys.executable, measure.__file__, *argv, "--out", str(tmp_path / "o")],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 2, done.stderr
    assert "void: 40 integrations, 450 are needed" in done.stdout
    assert state() == before
    with pytest.raises(SystemExit):
        measure.main([*argv, "--out", str(ms / "o")])
