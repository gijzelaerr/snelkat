# SPDX-License-Identifier: MIT
"""Load the supplied probes unchanged and substitute only the public API bindings."""

import contextlib
import io
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import core_grid
import core_wgridder as m4

RESULTS = Path(__file__).resolve().parents[2] / "research" / "results"
PROBES = RESULTS / "mit-spec-m4"
sys.path.insert(1, str(RESULTS / "mit-m4-limits"))
import limits_probe as limits


def load(name):
    return runpy.run_path(str(PROBES / f"{name}.py"))


def interface():
    probe = load("interface")
    env = probe["geometry"].__globals__
    env.update(grid=m4, driver=core_grid)
    print(
        probe["snel"].__version__,
        probe["ducc0"].__version__,
        probe["np"].__version__,
        m4.backend(),
        probe["os"].getenv("RAYON_NUM_THREADS"),
    )
    for name in (
        "geometry",
        "selection",
        "mixed",
        "validation",
        "cancellation",
        "boundary",
    ):
        probe[name]()


def rounded(cases):
    probe = load("rounded")
    print(
        probe["snel"].__version__,
        probe["ducc0"].__version__,
        probe["np"].__version__,
        m4.backend(),
    )
    ref = SimpleNamespace(
        wheel=m4,
        ducc=limits.ducc,
        direct_dirty=limits.direct_dirty,
        direct_vis=limits.direct_vis,
        errs=limits.errs,
    )
    for case in cases or probe["CASES"]:
        with contextlib.redirect_stdout(io.StringIO()) as capture:
            probe["probe"](ref, case)
        print(capture.getvalue().replace(" wheel ", " m4 "), end="", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "interface":
        interface()
    else:
        rounded(sys.argv[2:])
