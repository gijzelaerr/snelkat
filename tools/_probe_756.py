# SPDX-License-Identifier: MIT
"""Temporary (issue #756): does the simulated DATA depend on the machine, on
NumPy's SIMD level, on OpenBLAS's kernel, or change from run to run?

    python tools/_probe_756.py OUT [--repeat N]
    python tools/_probe_756.py --functions      # hashes of NumPy functions
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

LEVELS = {
    "default": {},
    "no-V4": {"NPY_DISABLE_CPU_FEATURES": "X86_V4 AVX512_ICL AVX512_SPR"},
    "no-V3": {"NPY_DISABLE_CPU_FEATURES": "X86_V3 X86_V4 AVX512_ICL AVX512_SPR"},
    "blas-Haswell": {"OPENBLAS_CORETYPE": "Haswell"},
    "blas-SkylakeX": {"OPENBLAS_CORETYPE": "SkylakeX"},
    "blas-Zen": {"OPENBLAS_CORETYPE": "Zen"},
}


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:12]


def functions():
    rng = np.random.default_rng(1)
    base = rng.uniform(-50, 50, 100_003)
    out = {}
    for shift in (0, 1, 2, 3):  # does the address of an array matter?
        room = np.empty(base.size + 8)
        x = room[shift : shift + base.size]
        x[:] = base
        z = np.exp(1j * x)
        m = z[:80_000].reshape(-1, 2, 2)
        b = x[:99_999].reshape(-1, 3)
        with np.errstate(all="ignore"):
            values = {
                "sin": np.sin(x),
                "cos": np.cos(x),
                "tan": np.tan(x),
                "exp": np.exp(x / 10),
                "log": np.log(np.abs(x)),
                "power": np.abs(x) ** 1.7,
                "arctan2": np.arctan2(x, x[::-1]),
                "complex exp": z,
                "complex multiply": z * z[::-1],
                "complex in place": np.multiply(z, z[::-1], out=z.copy()),
                "complex divide": z / (z[::-1] + 2),
                "conj multiply": z * np.conj(z[::-1]),
                "complex matmul": m @ np.conj(np.swapaxes(m, -1, -2)),
                "gemv": b @ np.array([0.1, 0.7, -0.3]),
                "gemm": b @ (np.arange(9.0) / 7).reshape(3, 3),
                "einsum": np.einsum("ij,ij->i", b, b[::-1]),
                "norm": np.linalg.norm(b, axis=1),
                "sum": np.add.reduce(x.reshape(-1, 1), axis=0),
            }
        for name, v in values.items():
            out.setdefault(name, []).append(sha(v))
    return out


def data_of(ms):
    from snel import core_ms

    with core_ms.open_table(ms) as t:
        return {c: np.asarray(t.getcol(c)) for c in ("DATA", "UVW")}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", nargs="?")
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--functions", action="store_true")
    a = p.parse_args()
    if a.functions:
        print(json.dumps(functions()))
        return
    sys.path.insert(0, str(Path(__file__).parent))
    import output_hash_gate as gate

    print("machine:", json.dumps(gate.machine()))
    out, first, kept = Path(a.out), None, {}
    for level, extra in LEVELS.items():
        env = {**os.environ, **extra}
        got = subprocess.run(
            [sys.executable, __file__, "--functions"],
            env=env, capture_output=True, text=True, check=True,
        )  # fmt: skip
        found = json.loads(got.stdout.splitlines()[-1])
        first = first or found
        print(level, "functions unlike default:",
              [k for k in found if found[k] != first[k]],
              "that depend on the address:",
              [k for k in found if len(set(found[k])) > 1])  # fmt: skip
        if level == "default":
            print("function hashes:", json.dumps({k: v[0] for k, v in found.items()}))
        for n in range(a.repeat):
            work = out / f"{level}-{n}"
            work.mkdir(parents=True)
            subprocess.run(
                [sys.executable, "-m", "snel.simtruth_ms", "generate", "small",
                 str(work), "--workers", "4"],
                env=env, check=True, stdout=subprocess.DEVNULL,
            )  # fmt: skip
            got = data_of(work / "a1-small.ms")
            name = sha(got["DATA"])
            print(level, n, "DATA", name, "UVW", sha(got["UVW"]), flush=True)
            if name not in kept:
                kept[name] = got["DATA"]
                np.save(out / f"data-{name}.npy", got["DATA"])
    names = list(kept)
    for other in names[1:]:
        x, y = (kept[k].view(np.float32) for k in (names[0], other))
        at = np.argwhere(x != y)
        ulps = np.abs(x[x != y] - y[x != y]) / np.spacing(np.abs(x[x != y]))
        print(names[0], "against", other, len(at), "values differ, at most",
              float(ulps.max()), "ulp; the first:", at[:8].tolist())  # fmt: skip


if __name__ == "__main__":
    main()
