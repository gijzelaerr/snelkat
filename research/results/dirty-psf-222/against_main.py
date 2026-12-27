# SPDX-License-Identifier: MIT
"""research/dirty-psf-222.md: gemclean's files before and after, over many kinds of run.

    python against_main.py OUT.json MS WORKDIR -- OLD COMMAND ... -- NEW COMMAND ...

Reports, per run and kind of file, whether the pixels are byte-identical, else the largest
difference, and the largest relative difference of the fitted beam's axes.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits

BASE = [
    "-size",
    "512",
    "512",
    "-scale",
    "4asec",
    "-weight",
    "briggs",
    "0",
    "-no-update-model-required",
    "-j",
    "4",
]
CHANS = ["-channels-out", "4", "-channel-range", "0", "4"]
RUNS = {
    "dirty": ["-niter", "0"],
    "dirty 1e-6": ["-niter", "0", "-wgridder-accuracy", "1e-6"],
    "dirty channels": ["-niter", "0", *CHANS],
    "dirty joined": ["-niter", "0", *CHANS, "-join-channels"],
    "dirty IQUV": ["-niter", "0", "-pol", "IQUV"],
    "dirty IQUV joined channels": ["-niter", "0", "-pol", "IQUV", *CHANS, "-join-channels",
                                   "-join-polarizations"],
    "dirty IQUV -reorder": ["-niter", "0", "-pol", "IQUV", "-reorder"],
    "dirty multiscale": ["-niter", "0", "-multiscale"],
    "dirty certified": ["-niter", "0", "-stop-rule", "certified"],
    "clean": ["-niter", "300"],
    "clean channels": ["-niter", "300", *CHANS],
    "clean joined": ["-niter", "300", *CHANS, "-join-channels"],
    "clean IQUV": ["-niter", "300", "-pol", "IQUV"],
    "clean multiscale": ["-niter", "300", "-multiscale"],
    "clean automatic mask": ["-niter", "3000", "-mgain", "0.8", "-auto-mask", "5", "-auto-threshold", "3"],
    "empty mask": ["-niter", "300", "-fits-mask", "EMPTY"],
    "one empty mask plane": ["-niter", "300", *CHANS, "-fits-mask", "PLANES"],
    "empty planes, multiscale": ["-niter", "300", *CHANS, "-fits-mask", "PLANES", "-multiscale"],
}  # fmt: skip


def main():
    out, ms, work = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    rest = sys.argv[5:]
    cut = rest.index("--")
    tools = {"old": rest[:cut], "new": rest[cut + 1 :]}
    work.mkdir(parents=True, exist_ok=True)
    one = np.zeros((1, 1, 512, 512), np.uint8)
    fits.writeto(work / "EMPTY", one, overwrite=True)
    planes = np.ones((1, 4, 512, 512), np.uint8)
    planes[0, 2] = 0
    h = fits.Header({"CTYPE3": "FREQ", "CRVAL3": 1e9, "CDELT3": 1e6, "CRPIX3": 1.0})
    fits.writeto(work / "PLANES", planes, h, overwrite=True)
    record = {}
    for name, opts in RUNS.items():
        opts = [str(work / o) if o in ("EMPTY", "PLANES") else o for o in opts]
        for tool, command in tools.items():
            for p in work.glob(f"{tool}-*"):
                p.unlink()
            done = subprocess.run(
                [*command, "-name", str(work / tool), *BASE, *opts, ms],
                capture_output=True, text=True, check=False,
            )  # fmt: skip
            if done.returncode:
                sys.exit(f"{name}, {tool}: {done.stderr[-2000:]}")
        old = sorted(p.name[4:] for p in work.glob("old-*.fits"))
        assert old == sorted(p.name[4:] for p in work.glob("new-*.fits")), name
        r = {"files": len(old), "differ": {}, "largest": 0.0, "beam": 0.0}
        for f in old:
            (a, ha), (b, hb) = (
                fits.getdata(work / f"{t}-{f}", header=True, memmap=False)
                for t in tools
            )
            for key in ("BMAJ", "BMIN"):
                if ha.get(key):
                    r["beam"] = max(r["beam"], abs(hb[key] / ha[key] - 1))
            if a.tobytes() != b.tobytes():
                kind = f.removesuffix(".fits").rsplit("-", 1)[-1]
                r["differ"][kind] = r["differ"].get(kind, 0) + 1
                gap = float(np.abs(a.astype(float) - b).max() / np.abs(a).max())
                r["largest"] = max(r["largest"], gap)
        record[name] = r
        print(name, json.dumps(r), flush=True)
    Path(out).write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
