# SPDX-License-Identifier: MIT
"""PR 706 against the version before it (issues #210 and #539): the same
commands on the same small MSs, run by each version's own Python, then the
two directories compared file by file.

    <python of a version> against_main.py run <work>/now <repository root>
    mv <work>/now <work>/<version>            (then the same for the other one)
    python against_main.py compare <work>/<old> <work>/<new> > against-main.json

Both run at the same place because a regridded MS's `table.dat` holds the
absolute path of the MS it came from. The small MSs come from the root's
tests."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

OPTS = [
    "-size", "64", "64", "-scale", "8asec", "-weight", "briggs", "0",
    "-niter", "50", "-gain", "0.1", "-mgain", "0.8", "-auto-threshold", "0.5",
    "-data-column", "DATA", "-no-update-model-required", "-j", "1",
]  # fmt: skip
MASK = ["-fits-mask", "plane.fits"]
THREE = ["-channel-range", "2", "5", "-channels-out", "3"]
CLI = ["-c", "import sys; from snel import core_cli; core_cli.dispatch(sys.argv[1:])"]
GEMCLEAN = {
    "one": ["-channel-range", "2", "3"],
    "one-mask": ["-channel-range", "2", "3", *MASK],
    "one-mask-multiscale": ["-channel-range", "2", "3", *MASK, "-multiscale"],
    "one-mask-auto": ["-channel-range", "2", "3", *MASK, "-auto-mask", "4"],
    "wide": [],
    "wide-mask": MASK,
    "three": THREE,
    "three-multiscale": [*THREE, "-multiscale"],
    "three-mask": [*THREE, *MASK],
    "three-mask-multiscale": [*THREE, *MASK, "-multiscale"],
    "three-mask-auto": [*THREE, *MASK, "-auto-mask", "4"],
    "three-mask-mf": [*THREE, *MASK, "-mf-weighting"],
    "three-mask-joined": [*THREE, *MASK, "-join-channels"],
    "three-mask-joined-multiscale": [*THREE, *MASK, "-join-channels", "-multiscale"],
}


def snel(*args):
    done = subprocess.run(
        [sys.executable, *map(str, args)], capture_output=True, text=True, check=False
    )
    if done.returncode:
        sys.exit(f"{args}: {done.stderr[-2000:]}")


def run(arm, root):
    sys.path.insert(0, str(Path(root).resolve() / "tests"))
    import test_g8_gemclean as g8
    import test_line_regrid as lr
    from astropy.io import fits

    work = Path(arm) / "w"
    work.mkdir(parents=True)
    os.chdir(work)
    g8.tiny_ms(Path("x.ms"))
    h = fits.Header()
    h["CTYPE3"], h["CRVAL3"], h["CDELT3"], h["CRPIX3"] = "FREQ", 1.28e9, 2e5, 1.0
    cube = np.zeros((3, 64, 64), np.float32)
    cube[0, 30:34, 30:34] = cube[1, 0:4, 0:4] = cube[2, 28:36, 28:36] = 1
    fits.PrimaryHDU(cube, h).writeto("cube.fits")
    fits.PrimaryHDU(cube[2:], h).writeto("plane.fits")
    for name, extra in GEMCLEAN.items():
        snel("-m", "snel.gemclean", "-name", f"g-{name}", *OPTS, *extra, "x.ms")
    for name, extra in {
        "cube": [],
        "cube-mask": ["--mask", "cube.fits"],
        "cube-mask-mf": ["--mask", "cube.fits"],
    }.items():
        more = ["-mf-weighting"] if name.endswith("-mf") else []
        snel(*CLI, "line", "image", "x.ms", "--name", f"l-{name}",
             "--channels", "2~4", *extra, "--", *OPTS, *more)  # fmt: skip
        snel(*CLI, "line", "cube", f"l-{name}")
    # The line stage with every doppler key at its default (changrid: auto).
    for name, doppler in {"nearest": "", "linear": "interpolation: linear"}.items():
        lr._chain_ms(Path(f"{name}.ms"), True)
        Path(f"{name}.yaml").write_text(
            "version: 1\nfields: {target: [COSMOS]}\nrun: {stages: [line]}\n"
            "line:\n  uvlin: {fitspw: '0~20;40~63'}\n"
            f"  doppler: {{{doppler}}}\n"
            "  cube: {enable: false}\n  qa: false\n",
            encoding="utf-8",
        )
        snel(*CLI, "--no-receipt", "run", f"{name}.yaml", f"{name}.ms",
             "--run-dir", f"run-{name}")  # fmt: skip


def _header(path):
    from astropy.io import fits

    with fits.open(path) as hdul:
        return {f"{c.keyword} {i if c.keyword in ('HISTORY', 'COMMENT') else ''}".strip():
                c.value for i, c in enumerate(hdul[0].header.cards)}, hashlib.sha256(
            np.asarray(hdul[0].data).tobytes()).hexdigest()  # fmt: skip


def compare(a, b):
    a, b = Path(a) / "w", Path(b) / "w"
    files = {
        p.relative_to(r).as_posix() for r in (a, b) for p in r.rglob("*") if p.is_file()
    }
    keep = [f for f in files if f.endswith(".fits") or ".ms.mst/" in f]
    out = {"identical": [], "missing": [], "different": {}}
    for f in sorted(keep):
        if not ((a / f).exists() and (b / f).exists()):
            out["missing"].append(f)
        elif (a / f).read_bytes() == (b / f).read_bytes():
            out["identical"].append(f)
        elif f.endswith(".fits"):
            (ha, da), (hb, db) = _header(a / f), _header(b / f)
            keys = [k for k in {**ha, **hb} if ha.get(k) != hb.get(k)]
            out["different"][f] = {
                "pixels_identical": da == db,
                "cards": {k: [ha.get(k), hb.get(k)] for k in keys},
            }
        else:
            out["different"][f] = {}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"run": run, "compare": compare}[sys.argv[1]](*sys.argv[2:])
