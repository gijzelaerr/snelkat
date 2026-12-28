"""Probe only the public snelkat 0.7.0 writers and the reopened tables.

Use the specified Windows interpreter with -I -B. Pass --hold on glacier
to keep the temporary tables open for a second shell running casa_probe.py.
Press Enter after CASA exits to clean up. Omit --hold for a preflight. Output is JSON Lines on stdout.
"""

import argparse
import json
import os
import tempfile
from importlib.metadata import version
from pathlib import Path

from snel import _core as ext
from snel import core_ms_write as writer

HERE = Path(__file__).resolve().parent
MS_NAMES = (
    "ANTENNA DATA_DESCRIPTION DOPPLER FEED FIELD FLAG_CMD FREQ_OFFSET "
    "HISTORY OBSERVATION POINTING POLARIZATION PROCESSOR SOURCE "
    "SPECTRAL_WINDOW STATE SYSCAL WEATHER"
).split()
ODD_NAMES = ("MAIN", "antenna", "Antenna", "ANTENNA ", "NOT_A_TABLE", "")


def emit(**record):
    print(json.dumps(record, ensure_ascii=True, allow_nan=False), flush=True)


def error(exc):
    return [type(exc).__name__, str(exc)]


def create(label, fn, *args):
    """A rejected request is also an observation. Never reuse its path."""
    try:
        table = fn(*args)
        if table is not None:
            table.close()
    except Exception as exc:
        emit(case=label, result="failed", error=error(exc))
        return
    emit(case=label, result="closed")


def run(root):
    os.chdir(root)
    try:
        create("default.ms", ext.ms_default_ms, "default.ms", [], [])
        for i, name in enumerate(MS_NAMES + list(ODD_NAMES)):
            label = f"ms-{i:02}-{name.strip() or 'empty'}"
            emit(case=label, ms_subtable=name)
            create(label, ext.ms_default_ms_subtable, name, label, [], [])
        create("lower-via-python", writer.default_ms_subtable, "antenna", "lower-via-python")

        def arr(name, dtype, ndim):
            return writer.makearrcoldesc(name, 0, ndim=ndim, valuetype=dtype)

        for label, columns in (
            ("vis.ms", [arr(n, "complex", 2) for n in ("DATA", "CORRECTED_DATA", "MODEL_DATA")]
             + [arr("WEIGHT_SPECTRUM", "float", 2), arr("FLOAT_DATA", "float", 2)]),
            ("extra.ms", [writer.makescacoldesc("PROBE", 0, valuetype="int")]),
            ("time.ms", [writer.makescacoldesc("TIME", 0.0, valuetype="double")]),
            ("collision.ms", [writer.makescacoldesc("TIME", 0, valuetype="int")]),
            ("repeat.ms", [arr("DATA", "complex", 2), arr("DATA", "complex", 2)]),
        ):
            create(label, writer.default_ms, label, columns)
        create("source-extra", writer.default_ms_subtable, "SOURCE", "source-extra",
               [arr("REST_FREQUENCY", "double", 1), arr("TRANSITION", "string", 1),
                arr("SYSVEL", "double", 1)])

        for i, name in enumerate([*MS_NAMES, *ODD_NAMES]):
            label = f"ct-{i:02}-{name.strip() or 'empty'}"
            emit(case=label, cal_subtable=name)
            create(label, ext.ms_caltable_subtable, label, name, 0)
        for label, vis, floating, ms, pol, casa, nrows in (
            ("raw-g", "G Jones", False, "target.ms", "Linear", "6.7.6-14", 0),
            ("raw-k", "K Jones", True, "other.ms", "Circular", "probe-version", 1),
            ("raw-b", "B Jones", False, "dir/a.ms", "unknown", "v2", 1),
            ("raw-g-float", "G Jones", True, "target.ms", "Linear", "6.7.6-14", 0),
            ("raw-k-complex", "K Jones", False, "other.ms", "Circular", "probe-version", 0),
            ("raw-custom", "probe", False, "dir/b.ms", "basis", "test", 0),
            ("raw-empty", "", True, "", "", "", 0),
        ):
            args = (vis, floating, ms, pol, casa, nrows)
            emit(case=label, cal_main=args)
            create(label, ext.ms_caltable_main, label, *args)
        for label, vis, floating in (("linked-g", "G Jones", False), ("linked-k", "K Jones", True)):
            columns = {k: [] for k in ("TIME", "ANTENNA1", "ANTENNA2", "FIELD_ID",
                                       "SPECTRAL_WINDOW_ID", "SCAN_NUMBER", "OBSERVATION_ID",
                                       "INTERVAL", "FLAG", "PARAMERR", "SNR", "WEIGHT")}
            columns["FPARAM" if floating else "CPARAM"] = []
            create(label, writer.create_caltable, label, vis, columns, {},
                   "target.ms", "Linear", "6.7.6-14", floating)

        # Keep the ordered descriptor once per distinct ms_describe result.
        seen = {}
        for dat in sorted(Path(".").rglob("table.dat")):
            label = dat.parent.as_posix()
            try:
                rows, cols = ext.ms_describe(label)
                key = json.dumps(cols)
                if key in seen:
                    emit(table=label, rows=rows, columns_like=seen[key])
                else:
                    emit(table=label, rows=rows, columns=cols)
                    seen[key] = label
            except Exception as exc:
                emit(table=label, describe_error=error(exc))
        emit(end="snel", descriptions=len(seen))
    finally:
        os.chdir(HERE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hold", action="store_true")
    args = parser.parse_args()
    release = version("snelkat")
    emit(snelkat=release, hold=args.hold)
    if release != "0.7.0":
        raise SystemExit("Use the approved 0.7.0 environment")
    with tempfile.TemporaryDirectory(prefix="snel-tables-", dir=HERE) as directory:
        run(directory)
        if args.hold:
            emit(ready="Run casa_probe.py now. Press Enter here after CASA exits.")
            input()
