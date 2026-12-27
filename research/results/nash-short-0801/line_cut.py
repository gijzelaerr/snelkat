# SPDX-License-Identifier: MIT
"""#221 commands. Each interpreter imports only its installed package."""

import inspect
import json
import re
import sys
from pathlib import Path

FIT = "0:0~36;46~95"
GRID = {
    "nchan": 94,
    "start": "1353.2783203125MHz",
    "width": "1.671875MHz",
    "interpolation": "nearest",
}


def fused(folder):
    from snel import line, line_regrid

    ms = folder / "one.ms"
    prepare, steps = line.one_pass(ms, subtract=True, uvlin={"fitspw": FIT, "order": 1})
    if not all(steps[key].get("one_pass") for key in ("subtract_model", "uvlin")):
        raise ValueError(f"expected fresh L5 + L7: {steps}")
    result = line_regrid.regrid(
        ms,
        folder / "one-out.ms",
        frame="BARY",
        datacolumn="corrected",
        prepare=prepare,
        **GRID,
    )
    print(json.dumps({"steps": steps, "regrid": result}))


def sumcols_args(function, ms):
    """Require the installed sumcols to expose explicit subtraction controls."""
    sig = inspect.signature(function)
    print("MSUtils.sumcols", sig, flush=True)
    columns = ["CORRECTED_DATA", "MODEL_DATA", "CORRECTED_DATA"]
    params = list(sig.parameters)
    if len(params) < 5 or "out" not in params[3].lower():
        raise ValueError(f"unsupported sumcols columns: {sig}")
    for key, value in (("subtract", True), ("sub", True), ("sign", -1)):
        if key in params:
            return sig.bind(str(ms), *columns, **{key: value})
    raise ValueError(f"unsupported sumcols subtraction: {sig}")


def casa_options(folder):
    return dict(
        vis=str(folder / "casa.ms"),
        outputvis=str(folder / "casa-out.ms"),
        datacolumn="corrected",
        douvcontsub=True,
        fitspw=FIT,
        fitorder=1,
        regridms=True,
        mode="frequency",
        outframe="BARY",
        **GRID,
    )


def oracle(folder, verb):
    probe = verb.startswith("probe-")
    ms = folder / "casa.ms"
    if verb.endswith("sumcols"):
        from MSUtils import msutils

        args = sumcols_args(msutils.sumcols, ms)
        if not probe:
            msutils.sumcols(*args.args, **args.kwargs)
    else:
        from casatasks import mstransform, version_string

        print("CASA", version_string(), inspect.signature(mstransform), flush=True)
        options = casa_options(folder)
        inspect.signature(mstransform).bind(**options)
        if not probe and mstransform(**options) is False:
            raise RuntimeError("mstransform failed")


def check_output(folder, arm):
    """Outside the timed command. Check work and grid, not science parity."""
    import numpy as np
    from casacore.tables import table

    out = folder / (arm + "-out.ms")
    # The MSUtils image can carry an older Python. Keep this file parseable there.
    with table(str(out), ack=False) as result:
        rows = result.nrows()
    with table(str(folder / "one.ms"), ack=False) as src:
        if rows != src.nrows() or not rows:
            raise ValueError(f"{arm}: row count changed")
        if arm == "casa":
            # A wrong sign or a no-op sumcols must never earn a timing.
            with table(str(folder / "casa.ms"), ack=False) as changed:
                for start in range(0, rows, 4096):
                    count = min(4096, rows - start)
                    expected = src.getcol("CORRECTED_DATA", start, count) - src.getcol(
                        "MODEL_DATA", start, count
                    )
                    actual = changed.getcol("CORRECTED_DATA", start, count)
                    if not np.array_equal(actual, expected, equal_nan=True):
                        raise ValueError(f"sumcols mismatch starting at row {start}")
    with table(str(out / "SPECTRAL_WINDOW"), ack=False) as spw:
        freq = spw.getcell("CHAN_FREQ", 0)
        target = 1353278320.3125 + 1671875 * np.arange(GRID["nchan"])
        if (
            spw.nrows() != 1
            or len(freq) != len(target)
            or not np.allclose(freq, target, rtol=0, atol=1)
        ):
            raise ValueError(f"{arm}: unexpected frequency grid")
    return {
        "rows": rows,
        "channels": len(freq),
        "start_hz": float(freq[0]),
        "end_hz": float(freq[-1]),
        "output_bytes": sum(p.stat().st_size for p in out.rglob("*") if p.is_file()),
    }


if __name__ == "__main__":
    action, directory = sys.argv[1:]
    if not re.fullmatch(r"/home/gijs/rang-data/outputs/[0-9]{8}-short/221", directory):
        raise SystemExit("unsafe line directory")
    base = Path(directory)
    if base.resolve(strict=True) != base:
        raise SystemExit("linked line directory")
    if action == "one":
        fused(base)
    else:
        oracle(base, action)
