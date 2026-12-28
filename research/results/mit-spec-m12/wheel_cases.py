# SPDX-License-Identifier: MIT
"""Feed the CASA probe's synthetic cases to the two public wheel solvers."""

import runpy
from pathlib import Path

import numpy as np
from snel import cal_bandpass, cal_gain

# Only load our adjacent synthetic inputs. The CASA entry point never runs here.
fixture = runpy.run_path(str(Path(__file__).with_name("casa_cases.py")), init_globals={"np": np})
na, nc = fixture["NA"], fixture["NC"]
positions = np.zeros((na, 3))
positions[:, 0] = fixture["X"]
p, q = np.triu_indices(na, 1)
t = np.repeat(np.arange(6), len(p))
a, b = np.tile(p, 6), np.tile(q, 6)


def solve(task, kind, refs, mode, k, cut=0.0):
    data, flag, row, weights = fixture["case_arrays"](kind, t, a, b)
    assert data.shape == flag.shape == (4, nc, 126)
    assert row.shape == (126,) and weights.shape == (4, 126)
    model = np.zeros_like(data)
    model[[0, 3]] = 1
    weights = np.broadcast_to(weights[:, None, :], data.shape)
    module = cal_gain if task == "G" else cal_bandpass
    return module.solve(
        data.T, model.T, weights.T, flag.T, row, a, b, t, nant=na,
        refant=refs, refantmode=mode, minblperant=k, minsnr=cut, positions=positions,
    )


def report(label, sol):
    print(label, sol.refant_used.tolist(), "alt", int(sol.used_alternate_refant))
    for c in sorted({0, sol.flags.shape[1] - 1}):
        masks = []
        for f in sol.flags[:, c]:
            assert np.array_equal(f[:, 0], f[:, 1])
            masks.append("".join(str(int(v)) for v in f[:, 0]))
        # Antenna 3 makes the phase offset visible, including when 0 drops out.
        phases = np.angle(sol.gains[:, c, 3], deg=True)
        trace = ["-" if bad else f"{r:.2f}/{l:.2f}"
                 for (r, l), bad in zip(phases, sol.flags[:, c, 3, 0])]
        print(" ", c, *masks, "ant3", *trace)


def threshold(task):
    args = (task, "noise", (0,), "flex", 2)
    sol = solve(*args)
    x, time, ant, h, c = min(
        (sol.snr[i, j, p, hand], i, p, hand, j)
        for i, j, p, hand in np.ndindex(sol.flags.shape)
        if p and not sol.flags[i, j, p, hand] and 0 < sol.snr[i, j, p, hand] < np.inf
    )
    for tag, cut in [("low", np.nextafter(x, np.float32(0))), ("equal", x),
                     ("high", np.nextafter(x, np.float32(np.inf)))]:
        result = solve(*args, cut=cut)
        print("SNR", task, tag, (time, ant, h, c), "base", float(x), "cut", float(cut),
              "returned", float(result.snr[time, c, ant, h]),
              "flags", result.flags[time, c, ant].astype(int).tolist())


def main():
    for task in ("G", "B"):
        for kind, refs, mode, k in fixture["cases_for"](task):
            label = f"{task}_{kind}_{''.join(map(str, refs))}_{mode}_{k}"
            if not refs:
                try:
                    solve(task, kind, refs, mode, k)
                except ValueError as exc:
                    print(label, "ERROR", str(exc))
                    continue
                raise AssertionError("Empty list unexpectedly accepted")
            report(label, solve(task, kind, refs, mode, k))
        threshold(task)


if __name__ == "__main__":
    main()
