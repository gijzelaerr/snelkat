# SPDX-License-Identifier: MIT
"""research/cube-throughput-222.md section 8: where the dirty images of the two tools differ, and why.

    python alias.py OUT.json MS MODEL.fits WORKDIR GEMCLEAN WSCLEAN

MS: a simulated MS, of which channel 0 is used. MODEL.fits: gemclean's CLEAN model of its whole field at
2 arcsec, to take the sources outside the small image away. Copies of the MS are made in WORKDIR.
Needs snel, NumPy and astropy.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits
from snel import core_ms, core_ms_write

CELL = 2.0  # arcsec
LIGHT = 299792458.0


def column(ms, name):
    with core_ms.open_table(ms) as t:
        return np.asarray(t.getcol(name))


def main():
    out, ms, model, work, gemclean, wsclean = sys.argv[1:]
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)

    def dirty(tool, side, accuracy, source, *opts, weight=("briggs", "0")):
        name = work / tool
        cmd = [gemclean if tool == "snelkat" else wsclean, "-name", str(name), "-size", str(side),
               str(side), "-scale", f"{CELL}asec", "-padding", "1.2", "-weight", *weight, "-field", "0",
               "-data-column", "DATA", "-no-update-model-required", "-niter", "0", "-j", "4",
               "-channel-range", "0", "1", "-wgridder-accuracy", accuracy, *opts]  # fmt: skip
        if tool == "wsclean":
            cmd += ["-gridder", "wgridder", "-no-min-grid-resolution"]
        subprocess.run([*cmd, str(source)], check=True, capture_output=True)
        return np.squeeze(fits.getdata(f"{name}-dirty.fits")).astype(float)

    def errors(side, accuracy, source):
        ref = dirty("snelkat", side, "1e-10", source, "-double")
        peak = float(np.abs(ref).max())
        r = {"peak_jy": peak}
        for tool in ("snelkat", "wsclean"):
            gap = np.abs(dirty(tool, side, accuracy, source) - ref)
            y, x = np.unravel_index(gap.argmax(), gap.shape)
            r[tool] = {"largest_jy": float(gap.max()), "over_peak": float(gap.max() / peak),
                       "at_y_x": [int(y) - side // 2, int(x) - side // 2],
                       "rms_over_peak": float(gap.std() / peak)}  # fmt: skip
        return r

    record = {"sizes": {}}
    for side in (512, 768, 1024):
        for accuracy in ("1e-5", "1e-6", "1e-7", "1e-8"):
            record["sizes"][f"{side}, {accuracy}"] = errors(side, accuracy, ms)

    # The same visibilities without the sources outside the 512-pixel image, and one such source alone.
    copy = work / "copy.ms"
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(ms, copy)
    image, header = fits.getdata(model, header=True)
    n = image.shape[-1]
    y, x = np.indices((n, n)) - n // 2
    outside = np.where((abs(y) < 256) & (abs(x) < 256), 0, image.squeeze())
    one = np.where((y == -799) & (x == 130), 1.0, 0.0)
    data = column(ms, "DATA")
    for name, sky, base in (
        ("outside sources subtracted", outside, data),
        ("1 Jy at (-799, 130) alone", -one, 0 * data),
    ):
        fits.writeto(
            work / "p-model.fits", sky.reshape(image.shape).astype("f4"), header, overwrite=True
        )  # fmt: skip
        subprocess.run(
            [gemclean, "-predict", "-name", str(work / "p"), "-wgridder-accuracy", "1e-9", "-double",
             "-channel-range", "0", "1", "-field", "0", str(copy)], check=True, capture_output=True,
        )  # fmt: skip
        changed = base.copy()
        changed[:, 0] -= column(copy, "MODEL_DATA")[:, 0]
        with core_ms_write.open_table(copy, readonly=False) as t:
            t.putcol("DATA", changed.astype("c8"))
        record[f"512, 1e-6, {name}"] = errors(512, "1e-6", copy)

    # Direct sums over the visibilities, natural weights, at the two aliases and six other pixels.
    with core_ms.open_table(Path(ms) / "SPECTRAL_WINDOW") as t:
        freq = float(np.asarray(t.getcol("CHAN_FREQ"))[0, 0])
    if column(ms, "FLAG")[:, 0].any() or np.ptp(column(ms, "WEIGHT")):
        sys.exit("the direct sum needs unflagged data of equal weight")
    vis = 0.5 * (data[:, 0, 0] + data[:, 0, 3]).astype(complex)
    u, v, w = column(ms, "UVW").T * freq / LIGHT
    images = {
        "reference": dirty("snelkat", 512, "1e-10", ms, "-double", weight=("natural",)),
        "snelkat": dirty("snelkat", 512, "1e-6", ms, weight=("natural",)),
        "wsclean": dirty("wsclean", 512, "1e-6", ms, weight=("natural",)),
    }
    peak = np.abs(images["reference"]).max()
    cell = np.deg2rad(CELL / 3600)
    record["direct sum, over the peak"] = {}
    for py, px in ((101, 130), (125, 130), (46, 115), (-1, -206), (-17, 207), (0, 0), (200, -200), (-240, 90)):  # fmt: skip
        l, m = -px * cell, py * cell
        n1 = np.sqrt(1 - l * l - m * m) - 1
        exact = (vis * np.exp(-2j * np.pi * (u * l + v * m + w * n1))).real.mean()
        record["direct sum, over the peak"][f"{py}, {px}"] = {
            k: float((d[py + 256, px + 256] - exact) / peak) for k, d in images.items()
        }
    Path(out).write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
