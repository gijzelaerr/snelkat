# SPDX-License-Identifier: MIT
"""Run the frozen probes on an explicitly supplied pair of public interfaces."""

import contextlib
import io
import sys
from itertools import zip_longest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = HERE.parents[1] / "research" / "results" / "mit-spec-m13"
WORK = HERE / "target"


def load():
    sys.path.insert(0, str(SPEC))
    import gaps
    import precision
    import replay
    import solve

    WORK.mkdir(exist_ok=True)
    solve.HERE = WORK  # TemporaryDirectory for the W1 fixture
    return gaps, precision, solve, replay


def run(b, native):
    gaps, precision, solve, replay = load()
    gaps.b = solve.b = replay.b = b
    gaps._core = precision._core = native

    def solutions():
        solve.tables(solve.arrays())
        solve.paired_inputs()

    def casa():
        previous = sys.stdin
        try:
            with (SPEC / "casa-output-glacier-2.txt").open(
                encoding="utf-8-sig"
            ) as stream:
                sys.stdin = stream
                replay.main()
        finally:
            sys.stdin = previous

    groups = {
        "gaps": (
            gaps.api,
            gaps.buffers,
            gaps.edge,
            gaps.special,
            gaps.exceptional_words,
            gaps.random,
        ),
        "precision": (precision.order, precision.angles, precision.asymmetric),
        "solve": (solutions,),
        "replay": (casa,),
    }
    result = {}
    for group, checks in groups.items():
        with contextlib.redirect_stdout(io.StringIO()) as output:
            for check in checks:
                check()
        result[group] = output.getvalue().splitlines()
    return result


def saved():
    return {
        group: (SPEC / f"{group}-output-glacier-{suffix}.txt")
        .read_text(encoding="utf-8-sig")
        .splitlines()
        for group, suffix in (
            ("gaps", "windows"),
            ("precision", "windows"),
            ("solve", "windows"),
            ("replay", "2"),
        )
    }


def check(label, got, expected):
    for group, lines in got.items():
        differences = [
            n
            for n, (a, b) in enumerate(zip_longest(lines, expected[group]), 1)
            if a != b
        ]
        if differences:
            raise AssertionError(f"{label} {group} differs on lines {differences}")
        print(label, group, len(lines), "lines matched")


def baseline():
    from snel import _core, cal_bandpass

    result = run(cal_bandpass, _core)
    check("0.7.0 vs saved", result, saved())
    return result


if __name__ == "__main__":
    sys.tracebacklimit = 0
    try:
        baseline()
    except BaseException as exc:  # noqa: BLE001 - keep installed source out of errors
        print(type(exc).__name__, str(exc))
        sys.exit(1)
