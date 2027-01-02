# SPDX-License-Identifier: MIT
"""Stage clocks and periodic worker occupancy samples, M4 only."""

import argparse
import ctypes as ct
import importlib.util
import random
import threading
import time
from collections import Counter
from time import perf_counter_ns, process_time_ns, thread_time_ns

import _core
import core_wgridder as api
import gates
import numpy as np
from bench.instrument6 import ROOT, STAGES
from bench.probe6 import SETTINGS, emit, fingerprints, fixture, kwargs, prior


class Sampler:
    def __init__(self, core, workers):
        self.done = threading.Event()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.workers = workers
        self.sample = core._lib.m4_sample
        self.sample.argtypes = []
        self.sample.restype = ct.c_uint64
        self.read = core._lib.m4_read
        self.read.argtypes = [ct.c_size_t] * 3
        self.read.restype = ct.c_uint64
        self.load = core._lib.m4_load
        self.load.argtypes = [ct.c_size_t]
        self.load.restype = ct.c_uint64
        self.bins = Counter()

    def run(self):
        rng = random.Random(259)
        cpu = thread_time_ns()
        self.ready.set()
        while not self.done.is_set():
            self.bins[self.sample()] += 1
            time.sleep(rng.uniform(0.00055, 0.00135))
        self.cpu = thread_time_ns() - cpu

    def __enter__(self):
        self.thread.start()
        self.ready.wait()
        return self

    def __exit__(self, *exc):
        self.done.set()
        self.thread.join()

    def result(self):
        stats = []
        for slot in range(self.workers + 1):
            vals = {}
            for i, name in enumerate(STAGES):
                ns, count, longest = [self.read(slot, i, j) for j in range(3)]
                if count:
                    vals[name] = [ns, count, longest]
            stats.append(vals)
        samples = {}
        for word, count in self.bins.items():
            name = STAGES[word & 255]
            bucket = samples.setdefault(name, [0, Counter(), Counter()])
            tags = [STAGES[(word >> (8 * (j + 1))) & 255] for j in range(self.workers)]
            bucket[0] += count
            bucket[1][self.workers - tags.count("outside")] += count
            for tag in tags:
                bucket[2][tag] += count
        return {
            "wall": stats[0],
            "tasks": stats[1:],
            "samples": samples,
            "profiler_cpu": self.cpu,
            "load": [self.load(i) for i in range(3)],
        }


def load():
    spec = importlib.util.spec_from_file_location("observe6", ROOT / "_core.py")
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    return core


def stamp(fn, stamps):
    def boundary(*args):
        stamps.append(perf_counter_ns())
        status = fn(*args)
        stamps.append(perf_counter_ns())
        return status

    return boundary


def call(core, workers, bits, op, kw, timed):
    fn = "vis2dirty" if op == "D" else "dirty2vis"
    key = f"wgridder_{fn}_f{bits}"
    method = getattr(api, fn)
    orig = getattr(core, key)
    stamps = []
    if timed:
        sampler = Sampler(core, workers)
        setattr(core, key, stamp(orig, stamps))
    try:
        if timed:
            with sampler:
                cpu = process_time_ns()
                start = perf_counter_ns()
                out, plan = method(**kw)
                end = perf_counter_ns()
                used = process_time_ns() - cpu
        else:
            cpu = process_time_ns()
            start = perf_counter_ns()
            out, plan = method(**kw)
            end = perf_counter_ns()
            used = process_time_ns() - cpu
    finally:
        if timed:
            setattr(core, key, orig)
    extra = {}
    if timed:
        a, b = stamps
        extra = dict(before=a - start, after=end - b, **sampler.result())
        assert bool(extra["wall"].get("dispatch")) and core.diagnostics()["avx2"]
        assert any("packet" in t for t in extra["tasks"])
        assert extra["load"][0] == plan["nvis"] * plan["supp"]
    assert np.isfinite(out).all()
    return out, dict(
        plan=plan, ns=end - start, cpu=used, digest=gates.digest(out), **extra
    )


def run(raw, size, bits, workers, timers, repeats, positive, fixed):
    old = prior("simd", size, bits)
    cores = [_core] + ([load()] if timers else [])
    assert not hasattr(_core._lib, "m4_sample")
    pool_ns = {}
    for i, core in enumerate(cores):
        start = perf_counter_ns()
        assert core.experiment("simd", workers) == workers
        pool_ns[i] = perf_counter_ns() - start
        assert core.engine() == 4
    kw = kwargs(raw, size, bits)
    inputs = fingerprints(kw)
    assert inputs == old["inputs"]
    if fixed:
        p = old["plans"][0]
        kw["kernel"] = (p["kernel_index"], p["nu"], p["nv"])
    if positive:
        kw["uvw"][:, 2] = np.abs(kw["uvw"][:, 2])
        inputs = fingerprints(kw)
    vis = kw.pop("vis")
    refs = {}
    for rep in range(repeats + 1):
        for i in list(range(len(cores)))[::-1] if rep % 2 else range(len(cores)):
            core = cores[i]
            api._core = core
            d = None
            for j, op in enumerate("DV"):
                args = (
                    dict(kw, vis=vis, npix_x=size, npix_y=size)
                    if not j
                    else dict(kw, dirty=d)
                )
                out, data = call(core, workers, bits, op, args, bool(i))
                if positive:
                    for field in ("nvis", "wmin_d", "wmax_d"):
                        assert data["plan"][field] == old["plans"][j][field]
                else:
                    assert data["plan"] == old["plans"][j]
                    assert data["digest"] == old["hashes"][j]
                assert gates.bits(refs.setdefault(op, out), out)
                if not j:
                    d = out
                if i:
                    assert ("build" in data["wall"]) == (rep == 0 and not j)
                emit(
                    arm="clock" if i else "off",
                    positive=positive,
                    fixed=fixed,
                    size=size,
                    bits=bits,
                    workers=workers,
                    pool_ns=pool_ns[i],
                    op=op,
                    rep=rep,
                    inputs=inputs,
                    bytes_equal=True,
                    **data,
                )
    api._core = _core


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--timers", action="store_true")
    parser.add_argument("--positive", action="store_true")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--stop", type=int, default=4)
    parser.add_argument("--workers", type=int, required=True, choices=(1, 4))
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    raw = fixture()
    for n, b in SETTINGS[args.first : args.stop]:
        run(
            raw,
            n,
            b,
            args.workers,
            args.timers,
            args.repeats,
            args.positive,
            args.fixed,
        )
