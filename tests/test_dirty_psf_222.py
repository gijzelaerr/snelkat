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
_spec = importlib.util.spec_from_file_location("g8", ROOT / "tests/test_g8_gemclean.py")
g8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g8)

SIDE = ["-size", "64", "64", "-scale", "20asec", "-no-update-model-required"]


def _run(ms, name, *opts):
    done = subprocess.run(
        [sys.executable, "-m", "snel.gemclean", "-name", str(name), *SIDE, *opts, str(ms)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(name.with_name(f"{name.name}-report.json").read_text())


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


def test_an_empty_mask_keeps_the_psf(tmp_path):
    """Nothing to clean, but -niter was given: the files stay as they were."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    mask = tmp_path / "m.fits"
    fits.writeto(mask, np.zeros((1, 1, 64, 64), np.uint8))
    empty = _run(ms, tmp_path / "e", "-niter", "5", "-fits-mask", str(mask))
    _run(ms, tmp_path / "c", "-niter", "5")
    for kind in ("dirty", "psf"):
        a, b = _image(tmp_path / "e", kind), _image(tmp_path / "c", kind)
        assert a.tobytes() == b.tobytes()
    assert empty["beam"]["f_outside_patch"] is None
    assert not _image(tmp_path / "e", "model").any()
