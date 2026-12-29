# SPDX-License-Identifier: MIT
"""Run in isolation with the supplied Python executable or collect with pytest."""

import contextlib
import io
import sys
from pathlib import Path

sys.tracebacklimit = 0
sys.path.insert(0, str(Path(__file__).resolve().parent))

import compare
import probes


def test_candidate():
    """Compare both the printed observations and the complete result arrays."""
    from stub import native

    from python.snel import cal_bandpass as b

    wheel = probes.baseline()
    ref = compare.baseline()
    got = compare.Capture(b, native).replay()
    compare.compare(got, ref)
    output = probes.run(b, native)
    probes.check("M13 vs saved", output, probes.saved())
    probes.check("M13 vs fresh", output, wheel)


def test_division():
    """O08. Run V4 unchanged except for the B interface and scratch directory."""
    import numpy as np
    import snel
    from snel import cal_apply, cal_bandpass, cal_delay, cal_gain, core_ms

    from python.snel import cal_bandpass as candidate

    _, _, solve, _ = probes.load()
    import division as v4

    v4.np, v4.snel = np, snel
    v4.cal_apply, v4.cal_delay, v4.cal_gain = cal_apply, cal_delay, cal_gain
    v4.core_ms, v4.build_ms, v4.HERE = core_ms, solve.build_ms, probes.WORK

    def run(mod):
        results = []

        class Trial:
            solve = staticmethod(mod.solve)

            @staticmethod
            def bandpass(*args, **kwargs):
                result = mod.bandpass(*args, **kwargs)
                table, solution, info = result
                results.append((v4.table_bytes(table), solution, v4.packed(info)))
                return result

        v4.b = Trial
        v4.OUT.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            v4.main()
        assert v4.OUT == v4.EXPECTED.splitlines()
        assert len(results) == 49  # 24 pairs and the averaging control
        return list(v4.OUT), results

    expected, wheel = run(cal_bandpass)
    lines, got = run(candidate)
    assert lines == expected
    for i, ((table, solution, info), (ref, fit, labels)) in enumerate(
        zip(got, wheel, strict=True)
    ):
        assert table == ref, f"V4 table {i}"
        assert info == labels and solution.settings == fit.settings, f"V4 metadata {i}"
        v4.compare(solution, fit)
    assert sum(line.startswith("H ") for line in lines) == 3
    print(next(line for line in lines if line.startswith("B KG one ")))
    print(
        "V4", len(lines), "lines, 6 saved hashes and", len(got), "fresh tables matched"
    )


def test_non_casa():
    """P32/P37. With CASA rules off only the integer setting remains."""
    import numpy as np
    from bench import inputs
    from snel import cal_bandpass

    from python.snel import cal_bandpass as candidate

    _, _, args, options, _ = list(inputs())[-1]
    for gap in (0, 2, 1.5, True):
        kw = dict(options, casa_rules=False, fillgaps=gap)
        x, y = (mod.solve(*args, **kw) for mod in (candidate, cal_bandpass))
        assert x.settings == y.settings and x.settings["fillgaps"] == int(gap)
        assert not x.filled.any() and np.any(x.flags)
        for key in ("gains", "flags", "filled", "snr", "err", "kernel_flags"):
            compare.same(key, getattr(x, key), getattr(y, key))
    print("P32/P37 non-CASA settings and output arrays matched")


if __name__ == "__main__":
    try:
        test_candidate()
        test_division()
        test_non_casa()
    except BaseException as exc:  # noqa: BLE001 - no installed source in errors
        print(type(exc).__name__, str(exc))
        sys.exit(1)
