# SPDX-License-Identifier: MIT
"""Amendment 12's scorer with explicit roots, fixed masks and arbitrary pairs."""

import math
import sys
from pathlib import Path

import campaign as c
import numpy as np
import provenance as prov

sys.path.insert(0, str(c.CO))
import bounds
import compare

SCORE = c.S65 / "score.py"
FLUX = c.RES / "flux-gap-65/flux.py"
WSC = [
    "apptainer",
    "exec",
    c.O.parent / "oracle-images/rang-o-casa_6.7.6.14.sif",
    "wsclean",
]


def gains(post, name, arm, run, base, number=2):
    out = post / f"{name}.npz"
    if arm in ("U", "K"):
        (db,) = (run / "output").rglob(f"*g-delay-gains-{number}-*.parmdb")
        export = post / f"{name}-export.npz"
        image = (c.U if arm == "U" else c.K) / "images" / c.CUB
        c.run(
            "apptainer",
            "exec",
            image,
            "/opt/venv/bin/python",
            c.CO / "cubical_export.py",
            db,
            export,
        )
        c.run(c.PY, c.CO / "cubical_npz.py", export, 120, base, out)
    else:
        if arm == "Q":
            store = run / "out/gains-2.qc"
        else:
            (store,) = (run / "selfcal/selfcal").glob("*/round-2/gains.qc")
        c.run(c.PY, SCORE, "gains", "Q" if arm == "Q" else "R", store, 120, base, out)
    return out


def gain_diff(a, b):
    with np.load(a) as x, np.load(b) as y:
        freq = x["freq"]
        c.require(np.array_equal(freq, y["freq"]), "gain frequencies")
        amask = np.isin(np.arange(len(freq)) % 8, compare.A_MOD)
        ga, gb = [(z["gains"], z["valid"], None) for z in (x, y)]
        result = compare.compare(ga, gb, freq, amask)
        result["mask_differences"] = int((ga[1] != gb[1]).sum())
        return result


def prefix(arm, run):
    if arm in ("U", "K"):
        return prov.last_k(run)
    if arm == "Q":
        return str(run / "out/img-3")
    (image,) = (run / "selfcal/selfcal").glob("*/final/*-MFS-image.fits")
    return str(image).removesuffix("-MFS-image.fits")


def product(post, name, arm, run, base):
    pre = prefix(arm, run)
    cat = post / f"cat-{name}.json"
    c.run(c.BPY, FLUX, "bdsf", pre, cat, log=post / f"cat-{name}.log")
    gain = gains(post, name, arm, run, base)
    c.receipt(
        post / f"product-{name}.json",
        prefix=pre,
        base=base,
        gains=c.sha(gain),
        catalogue=c.sha(cat),
    )
    return pre


def q1(post, name, mask):
    data = c.load(post / f"product-{name}.json")
    pre, base = data["prefix"], Path(data["base"])
    sm = post / f"score-{name}.ms"
    model = post / f"m-{name}"
    c.real(base)
    c.run(c.PY, c.S65 / "prep.py", "score", base, sm)
    c.run(c.PY, SCORE, "mask", sm, mask / "K.npz", mask / "Q.npz")
    c.run(c.PY, SCORE, "expand", pre, model, 64, base)
    c.run(
        *WSC,
        "-predict",
        "-name",
        model,
        "-field",
        "0",
        "-channels-out",
        "64",
        "-j",
        "16",
        "-use-wgridder",
        sm,
        log=post / f"predict-{name}.log",
    )
    for f in post.glob(f"{model.name}-00*-model.fits"):
        f.unlink()
    for tag, gain in (("F", post / f"{name}.npz"), ("N", "none")):
        dest = post / f"{tag}-{name}"
        c.run(c.PY, SCORE, "resid", sm, gain)
        c.run(
            *WSC,
            "-name",
            dest,
            "-field",
            "0",
            "-data-column",
            "SCORE_DATA",
            "-pol",
            "I",
            "-size",
            "4096",
            "4096",
            "-scale",
            "2.0asec",
            "-weight",
            "briggs",
            "0",
            "-niter",
            "0",
            "-j",
            "16",
            "-use-wgridder",
            "-no-update-model-required",
            sm,
            log=dest.with_suffix(".log"),
        )
        path = dest.with_suffix(".json")
        c.run(c.PY, SCORE, "rms", f"{dest}-dirty.fits", "1.0", log=path)
        rms = c.read(path)
        c.require(rms["pixels"] > 0 and rms["robust"] > 0, path)
        c.receipt(path, **rms)
    c.drop_ms(sm)


def measure_pair(post, a, b):
    pa, pb = [c.load(post / f"product-{n}.json")["prefix"] for n in (a, b)]
    final = post / f"final-{a}-{b}.json"
    flux = post / f"flux-{a}-{b}.json"
    for command in (
        (SCORE, "final", pa, pb, post / "sources.json", final),
        (FLUX, "pair", pa, pb, final, flux),
        (
            FLUX,
            "bdsf-ratio",
            flux,
            post / f"cat-{a}.json",
            post / f"cat-{b}.json",
            post / f"bdsf-{a}-{b}.json",
        ),
        (c.CO / "imgdiff.py", pa, pb, post / f"diff-{a}-{b}.json"),
    ):
        c.run(c.PY, *command)
        c.receipt(command[-1], **c.read(command[-1]))
    m = bounds.measures(post, a, b)
    c.require(
        c.read(flux)["K1_max_rel"] <= 1e-9
        and set(m) == set(bounds.FLOOR)
        and all(math.isfinite(v) for v in m.values()),
        f"incomplete {a}/{b}",
    )
    return m


def pair(post, a, b, limits, *, report_m1=False, report_only=False):
    m = measure_pair(post, a, b)
    result = bounds.read_against(m, limits, "K" if report_m1 else None)
    result.update(
        arm=a,
        comparator=b,
        gains=gain_diff(post / f"{a}.npz", post / f"{b}.npz"),
        q1_n={k: c.read(post / f"N-{k}.json")["robust"] for k in (a, b)},
    )
    if report_only:
        result.pop("comparable")
        result.pop("missed")
        for row in result["measures"].values():
            row["gated"] = False
    c.receipt(post / f"read-{a}-{b}.json", **result)
    return result


def seal(post):
    """Use K and Q alone. Preserve the exact floor-only exception in bounds.py."""
    floor = c.read(prov.FLOOR)["bounds"]
    kq = measure_pair(post, "Q", "K")
    path = post / "bounds.json"
    c.receipt(path, kq=kq, floor=floor, bounds=bounds.freeze_from(kq, floor))
    files = {
        n: c.sha(post / n) for n in ("bounds.json", "sources.json", "K.npz", "Q.npz")
    }
    c.receipt(post / "frozen.json", files=files)
    print("T frozen before R", files, flush=True)
    c.event(frozen=files)
    for f in files:
        (post / f).chmod(0o444)


def limits(post):
    for f, digest in c.load(post / "frozen.json")["files"].items():
        c.require(c.sha(post / f) == digest, "T mask, sources or bounds changed")
    return c.load(post / "bounds.json")["bounds"]
