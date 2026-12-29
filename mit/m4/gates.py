# SPDX-License-Identifier: MIT
"""Numerical decision rules. All comparison routines take results explicitly."""

import hashlib
import json
from decimal import Decimal as D
from decimal import localcontext
from math import log2, sqrt
from pathlib import Path

import numpy as np


def digest(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def bits(x, y):
    return x.shape == y.shape and x.dtype == y.dtype and x.tobytes() == y.tobytes()


def valid(x, y, dtype, mask=None):
    if (
        x.shape != y.shape
        or y.dtype != dtype
        or np.iscomplexobj(x) != np.iscomplexobj(y)
    ):
        raise ValueError("shape or dtype mismatch")
    if mask is not None and mask.shape != x.shape:
        raise ValueError("validity mask shape")
    for a, b in ((x.real, y.real), (x.imag, y.imag)):
        for which in (np.isnan, np.isposinf, np.isneginf):
            if not np.array_equal(which(a), which(b)):
                raise ValueError("different nonfinite locations")
    good = np.isfinite(x)
    return good if mask is None else good & mask


def norms(x):
    # Scale first so squaring a large, finite number does not overflow.
    a = np.abs(x.astype("c16" if np.iscomplexobj(x) else "f8", copy=False))
    peak = float(a.max(initial=0))
    return (peak * sqrt(float(np.mean((a / peak) ** 2))) if peak else 0.0, peak)


def ratio(a, b):
    return float(a / b) if b else (None if a else 0.0)


def error(x, y, dtype, *, normal=None, mask=None):
    good = valid(x, y, dtype, mask)
    rms, peak = norms(y[good].astype(x.dtype) - x[good])
    scale_rms, scale_peak = norms(x[good] if normal is None else normal)
    return {
        "rms": rms,
        "peak": peak,
        "relative_rms": ratio(rms, scale_rms),
        "relative_peak": ratio(peak, scale_peak),
    }


def decide(err, eps, *, bound=None, fallback=False, uncertainty=0.0):
    if bound is not None:
        if fallback:
            raise ValueError("cancellation needs a direct reference")
        scores = [ratio(err["peak"], 3 * eps * bound)]
    else:
        r, p = err["relative_rms"], err["relative_peak"]
        scale = eps * (2 if fallback else 1)
        scores = [
            None if r is None else r / scale,
            None if p is None else p / (3 * scale),
        ]
    if None in scores:
        return "failed", None
    worst = max(scores)
    if uncertainty > 0 and worst and abs(worst - 1) * eps <= uncertainty:
        return "unresolved", worst
    return ("passed" if worst <= 1 else "failed"), worst


def compare(
    x, y, old, eps, dtype, *, bound=None, normal=None, uncertainty=0.0, fallback=False
):
    a = error(x, y, dtype, normal=normal)
    b = error(x, old, dtype, normal=normal)
    use = np.isfinite(x)
    delta = norms(y[use].astype(x.dtype) - old[use].astype(x.dtype))
    ratios = [ratio(a[k], b[k]) for k in ("rms", "peak")]
    verdict = lambda e: decide(
        e, eps, bound=bound, uncertainty=uncertainty, fallback=fallback
    )
    return {
        "new": a,
        "old": b,
        "delta": delta,
        "ratios": ratios,
        "needs_cause": any(v is None or v > 2 for v in ratios),
        "new_gate": verdict(a),
        "old_gate": verdict(b),
    }


def empty(y, where=None):
    return bool(np.all((y if where is None else y[where]) == 0))


def dot(x, y):
    if x.shape != y.shape:
        raise ValueError("incompatible dots")
    return sum(
        (
            D(float(a)) * D(float(b))
            for a, b in zip(x.flat, y.flat, strict=True)
            if a and b
        ),
        D(0),
    )


def adjoint(x, d, v, z, plan, *, small=False):
    with localcontext() as ctx:
        ctx.prec = 60
        s = dot(x, d)
        t = dot(v.real, z.real) + dot(v.imag, z.imag)
        gap = abs(s - t)
        den = max(abs(s), abs(t))

        def l2(a):
            return (dot(a.real, a.real) + dot(a.imag, a.imag)).sqrt()

        vz = l2(v) * l2(z)
        scale = max(l2(x) * l2(d), vz)
        rel = ratio(gap, den)
        norm = ratio(gap, scale)
        fv = ratio(gap, vz)
        single = x.dtype == np.float32
        if small and den >= D("0.01") * scale and den:
            raise ValueError("predeclared low dot did not qualify")
        metric, limit = (
            (norm, 1e-5) if single else (norm, 1e-13) if small else (rel, 1e-12)
        )
        ndim = 3 if plan["nplanes"] > 1 else 2
        tol = (
            8
            * np.finfo(x.dtype).eps
            * (plan["supp"] ** ndim + log2(max(1, plan["nu"] * plan["nv"])))
        )
        return {
            "s": float(s),
            "t": float(t),
            "relative": rel,
            "normalized": norm,
            "vz": fv,
            "small": small,
            "limit": limit,
            "fraction": metric / limit,
            "passed": bool(metric <= limit),
            "metamorphic_limit": float(tol),
            "metamorphic": bool(fv is not None and fv <= tol),
        }


def aligned_fallback(metadata, checks, api, method, kw):
    required = {
        "operations",
        "reason",
        "versions",
        "host",
        "flags",
        "epsilon",
        "precision",
        "threads",
    }
    if (
        not required <= metadata.keys()
        or not metadata["reason"]
        or metadata["operations"] <= 0
    ):
        raise ValueError("missing reference provenance")
    if not {"corners", "long_baselines"} <= checks.keys() or not all(checks.values()):
        raise ValueError("missing or failed direct subset")
    options = dict(kw, flip_w=not kw.get("flip_w", False), nthreads=metadata["threads"])
    return getattr(api, method)(**options)


def same_order(x, y):
    if not np.any(x):
        return bits(x, y)
    e = error(x, y, x.dtype)
    return all(
        v is not None and v <= 1e-12 for v in (e["relative_rms"], e["relative_peak"])
    )


def order_envelope(original, proposed, correction, plan):
    if len(original) < 2 or len(proposed) != len(original):
        raise ValueError("need paired repeats")
    records = []
    for x, y in zip(original, proposed, strict=True):
        metrics = error(x, y, x.dtype)
        metrics["pixel"] = tuple(
            map(int, np.unravel_index(abs(y - x).argmax(), x.shape))
        )
        records.append(metrics)
    return {
        "repeats": records,
        "correction": correction,
        "plan": plan,
        "maxima": [max(r[k] for r in records) for k in ("rms", "peak")],
    }


def within_envelope(frozen, x, y, plan):
    if frozen["plan"] != plan:
        return False
    e = error(x, y, x.dtype)
    return all(
        e[k] <= limit
        for k, limit in zip(("rms", "peak"), frozen["maxima"], strict=True)
    )


def manifest(directory):
    root = Path(directory)
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
    }


def stable_receipt(arrays, metadata, status):
    return json.dumps(
        {
            "hashes": {name: digest(a) for name, a in arrays.items()},
            "metadata": metadata,
            "status": status,
        },
        sort_keys=True,
    )
