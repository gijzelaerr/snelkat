# SPDX-License-Identifier: MIT
"""Sensitivity of the wheel count slope to returned support at fixed precision."""

import os
import sys
from time import perf_counter_ns, process_time_ns

import gates
import numpy as np
import snel
from bench.probe6 import COUNT, emit, fingerprints, fixture, kwargs
from snel import core_wgridder as wheel


def run(raw, bits, eps, workers, repeats):
    w = np.abs(raw[:, 2])
    sub = np.unique(np.r_[np.arange(0, COUNT, 8), w.argmin(), w.argmax()])
    plan = None
    seen = {}
    for rep in range(repeats):
        labels = ["thin", "force", "twice"]
        if rep % 2:
            labels.reverse()
        for label in (["auto"] if not rep else []) + labels:
            kw = kwargs(raw[sub] if label == "thin" else raw, 1024, bits)
            kw["epsilon"] = eps
            if label == "twice":
                for k in ("uvw", "vis"):
                    kw[k] = np.concatenate([kw[k], kw[k]])
            if plan:
                kw["kernel"] = (plan["kernel_index"], plan["nu"], plan["nv"])
            inputs = fingerprints(kw)
            vis = kw.pop("vis")
            cpu = process_time_ns()
            start = perf_counter_ns()
            d, di = wheel.vis2dirty(**kw, vis=vis, npix_x=1024, npix_y=1024)
            mid = perf_counter_ns()
            mid_cpu = process_time_ns()
            v, vi = wheel.dirty2vis(**kw, dirty=d)
            end = perf_counter_ns()
            end_cpu = process_time_ns()
            if label == "auto":
                plan = di
            assert di == vi == {**plan, "nvis": len(vis)}
            assert np.isfinite(d).all() and np.isfinite(v).all()
            hashes = [gates.digest(a) for a in (d, v)]
            assert seen.setdefault(len(vis), hashes) == hashes
            emit(
                arm="support",
                workers=workers,
                size=1024,
                bits=bits,
                eps=eps,
                case=label,
                rep=rep,
                inputs=inputs,
                hashes=hashes,
                plan=di,
                ns=[mid - start, end - mid],
                cpu=[mid_cpu - cpu, end_cpu - mid_cpu],
            )


if __name__ == "__main__":
    assert snel.__version__ == "0.7.0"
    pool = int(os.environ["RAYON_NUM_THREADS"])
    raw = fixture()
    for bits, accuracies in [(32, (1e-3, 1e-5, 1e-6)), (64, (1e-4, 1e-7, 1e-9))]:
        for eps in accuracies:
            run(raw, bits, eps, pool, int(sys.argv[1]))
