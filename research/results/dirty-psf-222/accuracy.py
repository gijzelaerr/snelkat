# SPDX-License-Identifier: MIT
"""research/dirty-psf-222.md: each PSF's largest error against a run at 1e-9, as a share of its peak.

    python accuracy.py OUT.json BIG_MS SMALL_MS WORKDIR -- OLD COMMAND ... -- NEW COMMAND ... -- WSCLEAN ...

The reference is the OLD command at `-wgridder-accuracy 1e-9` in double precision, on the 2n grid.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits


def main():
    out, big, small, work = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])  # fmt: skip
    tools, rest = [], sys.argv[5:]
    for word in rest:
        if word == "--":
            tools.append([])
        else:
            tools[-1].append(word)
    old, new, wsclean = tools
    work.mkdir(parents=True, exist_ok=True)

    def psf(command, side, scale, ms, accuracy, *opts):
        name = work / "p"
        for p in work.glob("p-*.fits"):
            p.unlink()
        subprocess.run(
            [*command, "-name", str(name), "-size", side, side, "-scale", scale, "-weight", "briggs",
             "0", "-niter", "0", "-no-update-model-required", "-j", "4",
             "-wgridder-accuracy", accuracy, *opts, ms],
            check=True, capture_output=True,
        )  # fmt: skip
        return np.squeeze(fits.getdata(f"{name}-psf.fits")).astype(float)

    record = {}
    for side, scale, ms, one in (
        ("1800", "2asec", big, ["-channel-range", "0", "1"]),
        ("512", "4asec", small, []),
    ):
        ref = psf(old, side, scale, ms, "1e-9", "-double", *one)
        for accuracy in ("1e-6", "1e-4"):
            made = {
                "before (2n)": psf(old, side, scale, ms, accuracy, *one),
                "now (n)": psf(new, side, scale, ms, accuracy, *one),
                "WSClean": psf(wsclean, side, scale, ms, accuracy, "-gridder", "wgridder",
                               "-make-psf", "-no-min-grid-resolution", *one),
            }  # fmt: skip
            errors = {k: float(np.abs(v - ref).max() / ref.max()) for k, v in made.items()}  # fmt: skip
            errors["now against before"] = float(
                np.abs(made["now (n)"] - made["before (2n)"]).max() / ref.max()
            )
            record[f"{side} x {scale}, {accuracy}"] = errors
            print(side, accuracy, json.dumps(errors), flush=True)
    out.write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
