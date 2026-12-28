# SPDX-License-Identifier: MIT
"""The script of research/lightcurve-floor-229.md: both noise estimates give the
noise and not the sky, its images are `snel lightcurve`'s, WSClean check reads the
corrected data, and the rule reads as frozen."""

import importlib.util
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits
from snel import core_model, core_ms, core_ms_write
from snel import lightcurve as lc

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


floor = _load("floor_229", "research/results/lightcurve-floor-229/floor.py")
writer = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
FIELD, NTIME = 3, 24


@pytest.fixture(scope="module")
def ms(tmp_path_factory):
    out = tmp_path_factory.mktemp("floor229")
    sim = _load("ts_p1_sim_229", "examples/ts_p1_sim.py")
    argv = ["tsp1-noise", str(out), "--ntime", str(NTIME), "--nant", "20", "--nchan"]
    return Path(sim.main([*argv, "24"]))


@pytest.fixture(scope="module")
def small():
    """256 pixels are enough for a robust rms."""
    old, floor.SIZE = floor.SIZE, 256
    yield
    floor.SIZE = old


@writer
def test_noise_only_has_no_excess(ms, small, tmp_path):
    out = tmp_path / "out"
    argv = [
        "nash",
        str(ms),
        "--field",
        str(FIELD),
        "--column",
        "DATA",
        "--out",
        str(out),
    ]
    argv += ["--model-column", "MODEL_DATA", "--integrations", str(NTIME)]
    assert floor.main(argv) == 0
    arms = json.loads((out / "result.json").read_text())["arms"]
    for name in ("R0", "U5"):
        arm = arms[name]
        assert arm["noise_jy"] == pytest.approx(arm["sigma_jy"], rel=0.12)
        assert arm["noise_channels_jy"] == pytest.approx(arm["sigma_jy"], rel=0.12)
    assert arms["U15"]["sigma_jy"] > arms["R0"]["sigma_jy"]
    want = []
    lc.light_curves(
        ms, _centre(ms), field=FIELD, column="DATA",
        size=256, on_snapshot=lambda k, image, header: want.append(image),
    )  # fmt: skip
    np.testing.assert_allclose(np.load(out / "R0.npy"), np.array(want), rtol=0,
                               atol=1e-6 * np.abs(want).max())  # fmt: skip


@writer
@pytest.mark.parametrize("which", ["XX", "time"])
def test_unequal_sampling_makes_no_excess(ms, small, tmp_path, which):
    """Noise only. XX flagged on 60 % of the rows costs Stokes I and not V; or
    every third integration has a tenth of its rows."""
    other = tmp_path / "other.ms"
    shutil.copytree(ms, other)
    rng = np.random.default_rng(3)
    _, sels, _ = floor.integrations(other, FIELD, NTIME)
    t = core_ms_write.open_table(str(other), readonly=False)
    flag = t.getcol("FLAG").astype(bool)
    if which == "XX":
        flag[..., 0] |= rng.random((len(flag), 1)) < 0.6
    for sel in sels[::3] if which == "time" else ():
        flag[sel] |= rng.random((len(sel), 1, 1)) < 0.9
    t.putcol("FLAG", flag)
    t.close()
    argv = ["nash", str(other), "--field", str(FIELD), "--column", "DATA"]
    argv += ["--model-column", "MODEL_DATA", "--integrations", str(NTIME)]
    assert floor.main([*argv, "--out", str(tmp_path / "out")]) == 0
    arms = json.loads((tmp_path / "out" / "result.json").read_text())["arms"]
    for name in ("R0", "U5"):
        arm = arms[name]
        assert arm["noise_jy"] == pytest.approx(arm["sigma_jy"], rel=0.12)
        assert arm["excess_jy"] <= floor.MOSTLY_NOISE * arm["noise_jy"]
        assert arm["matched_share"] == 1  # Stokes I lost nothing by it


@writer
def test_matching_that_drops_the_curves_samples_is_reported(ms, small, tmp_path):
    """XY flagged in a third of the samples: the noise is that of the matched
    samples, which are no longer those of the light curve."""
    other = tmp_path / "other.ms"
    shutil.copytree(ms, other)
    t = core_ms_write.open_table(str(other), readonly=False)
    flag = t.getcol("FLAG").astype(bool)
    flag[..., 1] |= np.random.default_rng(4).random(flag.shape[:2]) < 0.33
    t.putcol("FLAG", flag)
    t.close()
    argv = ["nash", str(other), "--field", str(FIELD), "--column", "DATA"]
    argv += ["--model-column", "MODEL_DATA", "--integrations", str(NTIME)]
    assert floor.main([*argv, "--out", str(tmp_path / "out")]) == 0
    arms = json.loads((tmp_path / "out" / "result.json").read_text())["arms"]
    assert arms["R0"]["matched_share"] == pytest.approx(0.67, abs=0.02)
    missing = floor.judge(arms, {"passes": True})["missing"]
    assert missing[0] == "R0: the noise needs samples that the curve has not"


def test_too_few_noise_images_give_no_noise(small, tmp_path):
    arm = floor.Arm("few", tmp_path, 20)
    good, null = np.arange(20), np.ones(arm.stokes_v.shape, np.float32)
    null += np.random.default_rng(5).normal(size=null.shape)
    null[0] = np.nan
    assert arm.noise(null, good) == pytest.approx(1, rel=0.1)
    null[:3] = np.nan
    assert arm.noise(null, good) is None


def test_the_noise_images_are_counted_over_all_integrations(small, tmp_path):
    """389 noise images are 93 % of the 420 integrations with data, and 86 % of
    all 450: too few."""
    arm = floor.Arm("part", tmp_path, 450)
    null = np.random.default_rng(9).normal(size=(450, 8, 8)).astype(np.float32)
    good = np.arange(420)
    null[405:] = np.nan
    assert arm.noise(null, good) == pytest.approx(1, rel=0.1)
    null[389:] = np.nan
    assert arm.noise(null, good) is None


@writer
def test_the_kept_share_is_each_cuts_own(ms, small, tmp_path):
    """XY flagged on 11.25 % of the samples beyond 1,500 wavelengths only: over 90 % is kept in all, but not in U15."""
    other = tmp_path / "other.ms"
    shutil.copytree(ms, other)
    freq, _, _ = core_model.band(ms, FIELD)
    t = core_ms_write.open_table(str(other), readonly=False)
    flag, uvw = t.getcol("FLAG").astype(bool), t.getcol("UVW")
    far = floor.keep_long(uvw, freq, np.ones(flag.shape[:2], "f4"), 1500.0) > 0
    flag[..., 1] |= far & (np.random.default_rng(10).random(far.shape) < 0.1125)
    t.putcol("FLAG", flag)
    t.close()
    argv = ["nash", str(other), "--field", str(FIELD), "--column", "DATA"]
    argv += ["--model-column", "MODEL_DATA", "--integrations", str(NTIME)]
    assert floor.main([*argv, "--out", str(tmp_path / "out")]) == 0
    arms = json.loads((tmp_path / "out" / "result.json").read_text())["arms"]
    assert arms["R0"]["matched_share"] > 0.9 > arms["U15"]["matched_share"]
    assert arms["U15"]["matched_share"] == pytest.approx(0.8875, abs=0.01)
    missing = floor.judge(arms, {"passes": True})["missing"]
    assert missing == ["U15: the noise needs samples that the curve has not"]


def _point(uvw, freq, el, em):
    """The visibilities of 1 Jy at (l, m)."""
    n1 = math.sqrt(1 - el * el - em * em) - 1
    path = uvw[:, 0] * el + uvw[:, 1] * em + uvw[:, 2] * n1
    return np.exp(2j * np.pi / 299_792_458.0 * path[:, None] * np.asarray(freq))


def _centre(ms):
    _, _, (ra, dec) = core_model.band(ms, FIELD)
    return [("a", math.degrees(ra), math.degrees(dec))]


@writer
def test_only_a_changing_sky_is_excess(ms, small, tmp_path):
    """Sources left in the residual: steady ones show across the image, only
    changing ones in a light curve, and the noise follows neither."""
    _, sels, when = floor.integrations(ms, FIELD, NTIME)
    freq, _, _ = core_model.band(ms, FIELD)
    rng = np.random.default_rng(1)
    sky = rng.uniform(-2e-3, 2e-3, (30, 2))
    change = rng.normal(size=(NTIME, len(sky)))
    arms = {}
    for name in ("empty", "steady", "changing"):
        arm = floor.Arm(name, tmp_path, len(sels))
        with core_ms.open_table(ms) as t:
            for k, sel in enumerate(sels):
                data = t.getcol_rows("DATA", sel) - t.getcol_rows("MODEL_DATA", sel)
                uvw = t.getcol_rows("UVW", sel)
                if name != "empty":
                    flux = np.ones(len(sky)) if name == "steady" else change[k]
                    wave = sum(
                        _point(uvw, freq, *p) * f
                        for p, f in zip(sky, flux, strict=True)
                    )
                    wave = 6 * arms["empty"]["sigma_jy"] * wave
                    data[..., 0] += wave
                    data[..., 3] += wave
                flags = t.getcol_rows("FLAG", sel), t.getcol_rows("FLAG_ROW", sel)
                uvw, vis, w = floor.stokes(data, *flags, uvw)
                _, vis_v, w_v = floor.stokes(data, *flags, uvw, "V")
                arm.add(k, when[k], uvw, freq, vis, w, vis_v, w_v)
        arms[name] = arm.result()
    empty, steady, changing = arms.values()
    plain = empty["sigma_jy"]
    assert steady["sigma_across_the_image_jy"] > 1.3 * plain
    assert steady["sigma_jy"] == pytest.approx(plain, rel=0.1)
    assert changing["sigma_jy"] > 1.3 * plain
    assert changing["excess_jy"] > 0.8 * plain
    for arm in (steady, changing):
        assert arm["noise_jy"] == pytest.approx(empty["noise_jy"])


def test_channel_noise_cancels_a_smooth_sky_and_keeps_the_noise():
    rng = np.random.default_rng(2)
    noise = rng.normal(size=(4000, 65)) + 1j * rng.normal(size=(4000, 65))
    weight = np.ones(noise.shape, np.float32)
    weight[:, 7] = 0
    vis, use, factor = floor.channel_noise(noise.astype(np.complex64), weight)
    # noise of a weighted mean: sqrt(sum w^2 var) / sum w
    plain = 1 / math.sqrt(weight.sum())
    got = math.sqrt(np.var(vis[use > 0].real)) / math.sqrt(use.sum()) * factor
    assert got == pytest.approx(plain, rel=0.02)
    turn = np.exp(1j * np.arange(65) * 0.1)[None].repeat(5, axis=0)
    vis, use, _ = floor.channel_noise(turn.astype(np.complex64), np.ones((5, 65), "f4"))
    assert np.abs(vis[use > 0]).max() == pytest.approx(
        2 * (1 - math.cos(0.1)), rel=1e-3
    )


def test_uv_cut_works_per_channel():
    uvw = np.array([[floor.LIGHT / 1e9 * 500, 0.0, 9e9]])
    kept = floor.keep_long(uvw, [0.99e9, 1.0e9, 1.1e9], np.ones((1, 3), "f4"), 500.0)
    assert kept.tolist() == [[0, 1, 1]]


@writer
def test_oracle_reads_the_corrected_data(ms, small, tmp_path, monkeypatch):
    """Our own images in WSClean's place pass, and a shifted one does not."""
    freq, _, _ = core_model.band(ms, FIELD)
    _, sels, _ = floor.integrations(ms, FIELD)
    names = []
    with core_ms.open_table(ms) as t:
        for k in (1, 5, 9):
            flags = t.getcol_rows("FLAG", sels[k]), t.getcol_rows("FLAG_ROW", sels[k])
            weight = t.getcol_rows("WEIGHT", sels[k])
            uvw, vis, w = lc._residual_from_arrays(
                t.getcol_rows("DATA", sels[k]), None, weight, *flags,
                t.getcol_rows("UVW", sels[k]), len(freq),
            )  # fmt: skip
            picture = lc.snapshot(uvw, freq, vis, w, 256, floor.SCALE)
            fits.PrimaryHDU(picture[None, None]).writeto(tmp_path / f"{k}.fits")
            names.append(f"{tmp_path / f'{k}.fits'}:{k}")
    argv = ["oracle", str(ms), *names, "--field", str(FIELD), "--column", "DATA"]
    assert floor.main([*argv, "--out", str(tmp_path / "a")]) == 0
    assert json.loads((tmp_path / "a" / "result.json").read_text())["passes"]
    fits.PrimaryHDU(np.roll(picture, 1)).writeto(tmp_path / "9.fits", overwrite=True)
    floor.main([*argv, "--out", str(tmp_path / "b")])
    assert not json.loads((tmp_path / "b" / "result.json").read_text())["passes"]


def _arm(sigma, noise):
    return {"sigma_jy": sigma, "noise_jy": noise, "noise_channels_jy": noise,
            "excess_jy": math.sqrt(sigma**2 - noise**2), "matched_share": 1.0}  # fmt: skip


def test_rule():
    ok = {"passes": True}
    arms = {"R0": _arm(5, 3), "U5": _arm(5, 3), "U15": _arm(5, 3.1)}
    assert floor.judge(arms, ok)["verdict"].startswith("null for the uv cuts")
    assert floor.judge(arms, {"passes": False})["verdict"] == "void"
    arms["U5"] = _arm(3.6, 3.1)  # excess 1.83 of 4
    read = floor.judge(arms, ok)
    assert read["verdict"] == "U5 accounts for the floor"
    assert read["arms"]["U5"]["advise"]
    arms["U5"] = _arm(4.8, 4.0)  # less excess, but the cut costs its gain in noise
    assert not floor.judge(arms, ok)["arms"]["U5"]["advise"]
    arms["R0"] = _arm(3.2, 3)
    assert floor.judge(arms, ok)["verdict"] == "the floor is mostly noise"
    arms["R0"]["noise_channels_jy"] = 2.0
    assert floor.judge(arms, ok)["verdict"] == "void"


@pytest.mark.parametrize("lost", [math.nan, None])
@pytest.mark.parametrize("name", ["R0", "U5", "U15"])
def test_a_missing_noise_is_undecided_not_null(name, lost):
    arms = {"R0": _arm(5, 3), "U5": _arm(5, 3), "U15": _arm(5, 3.1)}
    arms[name] |= {"noise_jy": lost, "excess_jy": lost}
    read = floor.judge(arms, {"passes": True})
    assert read["verdict"] == "undecided" and not read["arms"]
    assert read["missing"] == [f"{name}: no noise_jy", f"{name}: no excess_jy"]


def test_a_curve_that_lost_its_samples_is_undecided():
    arms = {"R0": _arm(5, 3), "U5": _arm(5, 3), "U15": _arm(5, 3.1)}
    arms["U5"]["matched_share"] = 0.89
    assert floor.judge(arms, {"passes": True})["verdict"] == "undecided"
    arms["U5"]["matched_share"] = 0.91
    arms["U15"]["noise_channels_jy"] = 2.0  # each arm has its own check
    assert floor.judge(arms, {"passes": True})["verdict"] == "void"
