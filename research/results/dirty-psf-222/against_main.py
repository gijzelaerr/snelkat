# SPDX-License-Identifier: MIT
"""research/dirty-psf-222.md: gemclean's files before and after, over many kinds of run.

    python against_main.py OUT.json MS WORKDIR -- OLD COMMAND ... -- NEW COMMAND ...

Reports, per run: the kinds of file whose pixels differ and the largest difference as a share of the
file's peak; the header cards that differ, per kind of file; the largest relative difference of the
fitted beam's axes; and the reports' `f_outside_patch` values where they differ. The runs that need an earlier
one (`-start-model`, `-replay`) take it from the OLD command, both tools the same.
"""

import json
import shutil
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
    "dirty start model": ["-niter", "0", "-start-model", "MODEL"],
    "dirty replay dump": ["-niter", "0", *CHANS, "-join-channels", "-replay-dump", "NEWDUMP"],
    "dirty replay": ["-replay", "-niter", "0", "-join-channels"],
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

# Cards that name the time or the command of a run.
OWN = {"DATE", "HISTORY", "COMMENT", "CHECKSUM", "DATASUM", ""}


def cards(a, b):
    """The names of the header cards that differ."""
    return sorted(k for k in {*a, *b} - OWN if a.get(k) != b.get(k))


def unmeasured(report):
    """Every `f_outside_patch` of a report, in order."""
    if isinstance(report, dict):
        return [x for k, v in report.items()
                for x in ([v] if k == "f_outside_patch" else unmeasured(v))]  # fmt: skip
    return (
        [x for v in report for x in unmeasured(v)] if isinstance(report, list) else []
    )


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

    def gemclean(command, *opts, what):
        done = subprocess.run(
            [*command, *BASE, *opts], capture_output=True, text=True, check=False
        )
        if done.returncode:
            sys.exit(f"{what}: {done.stderr[-2000:]}")

    gemclean(
        tools["old"], "-niter", "300", "-name", str(work / "MODEL"), ms, what="model"
    )
    gemclean(tools["old"], "-niter", "0", *CHANS, "-join-channels", "-name", str(work / "x"),
             "-replay-dump", str(work / "DUMP"), ms, what="dump")  # fmt: skip
    record = {}
    for name, opts in RUNS.items():
        opts = [str(work / o) if o in ("EMPTY", "PLANES", "MODEL") else o for o in opts]
        source = str(work / "DUMP") if "-replay" in opts else ms
        for tool, command in tools.items():
            for p in work.glob(f"{tool}-*"):
                shutil.rmtree(p) if p.is_dir() else p.unlink()
            mine = [str(work / f"{tool}-dump") if o == "NEWDUMP" else o for o in opts]
            gemclean(
                command,
                "-name",
                str(work / tool),
                *mine,
                source,
                what=f"{name}, {tool}",
            )
        old = sorted(p.name[4:] for p in work.glob("old-*.fits")) + sorted(
            f"dump/{p.name}" for p in work.glob("old-dump/*.fits")
        )
        new = sorted(p.name[4:] for p in work.glob("new-*.fits")) + sorted(
            f"dump/{p.name}" for p in work.glob("new-dump/*.fits")
        )
        assert old == new and old, name
        r = {"files": len(old), "differ": {}, "cards": {}, "largest": 0.0, "beam": 0.0}
        for f in old:
            (a, ha), (b, hb) = (
                fits.getdata(work / f"{t}-{f}", header=True, memmap=False)
                for t in tools
            )
            kind = f.removesuffix(".fits").rsplit("-", 1)[-1]
            if changed := cards(ha, hb):
                r["cards"][kind] = sorted({*r["cards"].get(kind, []), *changed})
            for key in ("BMAJ", "BMIN"):
                if ha.get(key):
                    r["beam"] = max(r["beam"], abs(hb[key] / ha[key] - 1))
            if a.tobytes() != b.tobytes():
                r["differ"][kind] = r["differ"].get(kind, 0) + 1
                gap = float(np.abs(a.astype(float) - b).max() / np.abs(a).max())
                r["largest"] = max(r["largest"], gap)
        if "-replay" not in opts:
            f_old, f_new = (
                unmeasured(json.loads((work / f"{t}-report.json").read_text()))
                for t in tools
            )
            if f_old != f_new:
                r["f_outside_patch"] = {"old": f_old, "new": f_new}
        record[name] = r
        print(name, json.dumps(r), flush=True)
    Path(out).write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
