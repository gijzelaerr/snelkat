# SPDX-License-Identifier: MIT
"""A dirty run grids its PSF at the image's size (#222, research/dirty-psf-222.md)."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "g8", ROOT / "tests/test_g8_snelclean.py"
)
g8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g8)

SIDE = ["-size", "64", "64", "-scale", "20asec", "-no-update-model-required"]


def _run(ms, name, *opts):
    done = subprocess.run(
        [sys.executable, "-m", "snel.snelclean", "-name", str(name), *SIDE, *opts, str(ms)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]
    report = name.with_name(f"{name.name}-report.json")
    return json.loads(report.read_text()) if "-replay" not in opts else None


def _image(name, kind):
    return np.squeeze(fits.getdata(f"{name}-{kind}.fits")).astype(float)


@pytest.mark.parametrize("accuracy", ["1e-4", "1e-6"])
@pytest.mark.parametrize("channels", [[], ["-channels-out", "2"]])
def test_a_dirty_run_makes_the_same_images(tmp_path, accuracy, channels):
    """The dirty image keeps its bytes; the PSF agrees within the accuracy."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    opts = ["-wgridder-accuracy", accuracy, *channels]
    dirty = _run(ms, tmp_path / "d", "-niter", "0", *opts)
    clean = _run(ms, tmp_path / "c", "-niter", "1", *opts)
    for k in ["-0000", "-0001"] if channels else [""]:
        d, c = tmp_path / f"d{k}", tmp_path / f"c{k}"
        assert _image(d, "dirty").tobytes() == _image(c, "dirty").tobytes()
        assert abs(_image(d, "psf") - _image(c, "psf")).max() < float(accuracy)
        a, b = (fits.getheader(f"{x}-psf.fits") for x in (d, c))
        assert a["BMAJ"] == pytest.approx(b["BMAJ"], rel=1e-3)
    # The proof that the beam was not made: the report has nothing to say on it.
    f = [r["channels"][0] if channels else r["beam"] for r in (dirty, clean)]
    assert f[0]["f_outside_patch"] is None
    assert f[1]["f_outside_patch"] is not None


JOINED = ["-channels-out", "2", "-join-channels"]


@pytest.mark.parametrize("opts", [JOINED, ["-pol", "IQUV"], ["-pol", "IQUV", *JOINED, "-join-polarizations"]])  # fmt: skip
def test_nothing_measured_is_null(tmp_path, opts):
    """The joined loop's largest `f` skips NaN, and once reported 0 for a beam that was not made."""

    def measured(report):
        if isinstance(report, dict):
            for k, v in report.items():
                yield from [v] if k == "f_outside_patch" else measured(v)
        elif isinstance(report, list):
            for v in report:
                yield from measured(v)

    ms = g8.tiny_ms(tmp_path / "x.ms")
    dirty = list(measured(_run(ms, tmp_path / "d", "-niter", "0", *opts)))
    clean = list(measured(_run(ms, tmp_path / "c", "-niter", "1", *opts)))
    assert len(dirty) == len(clean) > 0
    assert set(dirty) == {None}
    assert None not in clean


def _same_psf(a, b):
    """The PSF and the fitted beam, bit for bit."""
    assert _image(a, "psf").tobytes() == _image(b, "psf").tobytes()
    x, y = (fits.getheader(f"{p}-image.fits") for p in (a, b))
    assert [x[k] for k in ("BMAJ", "BMIN", "BPA")] == [y[k] for k in ("BMAJ", "BMIN", "BPA")]  # fmt: skip


def test_an_empty_mask_keeps_the_psf(tmp_path):
    """Nothing to clean, but -niter was given: the files and the report stay as they were."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    mask = tmp_path / "m.fits"
    fits.writeto(mask, np.zeros((1, 1, 64, 64), np.uint8))
    empty = _run(ms, tmp_path / "e", "-niter", "5", "-fits-mask", str(mask))
    clean = _run(ms, tmp_path / "c", "-niter", "5")
    _same_psf(tmp_path / "e", tmp_path / "c")
    assert empty["beam"]["f_outside_patch"] == clean["beam"]["f_outside_patch"]
    assert not _image(tmp_path / "e", "model").any()


def test_a_start_model_keeps_the_psf(tmp_path):
    """Its model is restored with the fitted beam, so the beam must not move."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    clean = _run(ms, tmp_path / "c", "-niter", "20")
    start = _run(ms, tmp_path / "s", "-niter", "0", "-start-model", str(tmp_path / "c"))
    _same_psf(tmp_path / "s", tmp_path / "c")
    assert start["beam"]["f_outside_patch"] == clean["beam"]["f_outside_patch"]
    assert _image(tmp_path / "s", "model").any()


def test_a_replay_of_no_components(tmp_path):
    """`-replay` convolves its models with the beam, also the empty one of `-niter 0`."""
    ms, dump = g8.tiny_ms(tmp_path / "x.ms"), tmp_path / "dump"
    _run(ms, tmp_path / "c", "-niter", "0", *JOINED, "-replay-dump", str(dump))
    _run(dump, tmp_path / "r", "-replay", "-niter", "0", "-join-channels")
    for k in ("0000", "0001"):
        assert not _image(tmp_path / f"r-{k}", "model").any()
        dirty = _image(tmp_path / f"c-{k}", "dirty")
        assert abs(_image(tmp_path / f"r-{k}", "residual") - dirty).max() < 1e-6
