# SPDX-License-Identifier: MIT
"""Run the supplied S cases with a provided probe module.

As a script, use only the approved interpreter with -I -B -W ignore.
stdout is a single JSON result for test_replay.py. Never print a traceback.
"""

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT.parents[1] / "research" / "results" / "mit-spec-m3"


def load_probe(name):
    spec = importlib.util.spec_from_file_location(name, EVIDENCE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def standalone_inputs(events):
    accepted = {e["case"] for e in events if e.get("result") == "closed"}
    return [
        (e["case"], e["ms_subtable"])
        for e in events
        if "ms_subtable" in e and e["case"] in accepted
    ]


def supplemental(s):
    """Review 3 and positive wrapper calls omitted by S. Use fresh paths."""
    w, ext = s.writer, s.ext
    columns = [
        w.makearrcoldesc("DATA", 0, ndim=2, valuetype=t) for t in ("complex", "float")
    ]
    s.create("conflict", w.default_ms, "conflict", columns)
    s.create("three", ext.ms_caltable_subtable, "three", "ANTENNA", 3)
    for label, vis, ms, basis, version in [
        ("no-vis", "", "a.ms", "Linear", "v"),
        ("no-ms", "G", "", "Linear", "v"),
        ("no-basis", "G", "a.ms", "", "v"),
        ("no-version", "G", "a.ms", "Linear", ""),
        ("only-vis", "G", "", "", ""),
    ]:
        s.create(label, ext.ms_caltable_main, label, vis, False, ms, basis, version, 0)
    with w.default_ms("no-args"):
        pass
    with w.default_ms("empty-args", [], {}):
        pass
    rest = w.makearrcoldesc("REST_FREQUENCY", 0, ndim=1, valuetype="double")
    with w.default_ms_subtable("SOURCE", "one-extra", tabdesc=[rest]):
        pass
    for label in (
        "conflict",
        "three",
        "no-ms",
        "no-basis",
        "no-version",
        "only-vis",
        "no-args",
        "empty-args",
        "one-extra",
    ):
        rows, cols = ext.ms_describe(label)
        s.emit(table=label, rows=rows, columns=cols)


def capture(s, directory, *, live):
    events = []
    s.emit = lambda **entry: events.append(entry)
    start = perf_counter_ns()
    s.run(directory)
    elapsed = perf_counter_ns() - start
    extra = []
    samples = []
    s.emit = lambda **entry: extra.append(entry)
    os.chdir(directory)
    try:
        if live:
            labels = [label for label, _ in standalone_inputs(events)]
            for _ in range(7):
                start = perf_counter_ns()
                for label in labels:
                    s.ext.ms_describe(label)
                samples.append(perf_counter_ns() - start)
        supplemental(s)
    finally:
        os.chdir(ROOT)
    return {
        "events": events,
        "extra": extra,
        "probe_ns": elapsed,
        "describe_ns": samples,
    }


def baseline():
    if (
        not sys.flags.isolated
        or not sys.dont_write_bytecode
        or "ignore" not in sys.warnoptions
        or os.environ.get("PYTHONWARNINGS") != "ignore"
    ):
        raise RuntimeError("set PYTHONWARNINGS=ignore and run with -I -B -W ignore")
    s = load_probe("snel_probe")
    # Retain S's guard when invoking run() directly so scratch stays in target.
    release = s.version("snelkat")
    if release != "0.7.0":
        raise SystemExit("Use the approved 0.7.0 environment")
    s.HERE = ROOT
    (ROOT / "target").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "target", prefix="snel-tables-") as tmp:
        result = capture(s, tmp, live=True)
        # O14's short form has no specified default keyword values. Check
        # only the public call and its columns, without inventing those values.
        short = str(Path(tmp) / "short-cal")
        _, columns = s.ext.ms_describe(str(Path(tmp) / "linked-g"))
        s.writer.create_caltable(
            short, "G Jones", {c[0]: [] for c in columns}, {}, "target.ms"
        )
        result["short_cal"] = s.ext.ms_describe(short)
    print(json.dumps(dict(snelkat=release, **result), allow_nan=False))


if __name__ == "__main__":
    try:
        baseline()
    except BaseException as exc:  # noqa: BLE001 - never expose interpreter tracebacks
        print(type(exc).__name__, str(exc))
        sys.exit(1)
