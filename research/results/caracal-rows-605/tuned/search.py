# SPDX-License-Identifier: MIT
"""One exclusive trial at a time, then a shared check on its own corrected MS."""

import math
import shlex
import subprocess
from pathlib import Path

import arms
import campaign as c
import provenance as prov
import scoring

BASE = c.SEARCH / "U0"


def smoke():
    info = c.load(c.ROOT / "build.json")["installation"]["schema"]
    t4 = info["eligible"]
    cfg = (48, 1, 15, 16, 1, t4)
    root = c.ROOT / "S0-kt"
    c.budget(c.ROOT, 60)
    if t4:
        try:
            arms.observation(root, "U", cfg, smoke=True)
        except (ValueError, subprocess.CalledProcessError) as exc:
            # Admission needs affirmative evidence. Keep the failed probe. Still
            # require an independently successful smoke with disk before U0.
            info["skip"] = repr(exc)
            t4 = False
            root = c.ROOT / "S0-kt-disk"
    if not t4:
        arms.observation(root, "U", (*cfg[:-1], False), smoke=True)
    c.receipt(c.SEARCH / "admission.json", schema=info, t4=t4, smoke=root)


def names():
    return [
        n
        for n in arms.CANDIDATES
        if n != "T4" or c.load(c.SEARCH / "admission.json")["t4"]
    ]


def trial(name):
    c.budget(c.SEARCH, 180)
    cfg = (
        arms.CANDIDATES[name]
        if name != "joint"
        else c.load(c.SEARCH / "selection.json")["joint"]
    )
    arms.observation(c.SEARCH / name, "U", cfg, trial=True)


def view(root, i, prefix):
    target = root / f"check-{i}"
    target.mkdir()
    for tag in ("MFS", "0000", "0001", "0002"):
        for kind in ("image", "model", "residual"):
            suffix = f"-{tag}-{kind}.fits"
            src = Path(prefix + suffix)
            c.require(src.is_file(), src)
            (target / ("img" + suffix)).symlink_to(src)


def validate(root, trial):
    k = root / "K"
    (ms,) = (k / "msdir").glob("*-corr.ms")
    view(root, 1, prov.last_k(k, 1))
    # cal_niter=1 produces a closing image outside the paired span. It is a
    # valid control image only for U0 imaging. Otherwise use U0's recorded
    # second command on this trial's corrected column, never its MODEL_DATA.
    if tuple(trial["settings"][3:]) == arms.CONTROL[3:]:
        second = prov.last_k(k, 2)
    else:
        argv = shlex.split(c.load(BASE / "result.json")["images"][1])
        second = str(root / "control-2")
        argv[argv.index("-name") + 1] = second
        argv[-1] = str(ms)
        control = root / "control-2"
        rec = c.sample(
            control,
            ["apptainer", "exec", c.U / "images" / c.WSC, *argv],
            {},
            160,
            arm="U",
        )
        expected = c.load(c.ROOT / "build.json")["installation"]["executables"][
            "native"
        ]
        c.guard(
            "WSClean version 3.6 " in (control / "command.log").read_text()
            and any(
                x["binary"] == expected and x["argv"][1:] == argv[1:]
                for x in rec["execs"]
            ),
            "wrong control build",
        )
    view(root, 2, second)
    scoring.gains(root, "trial", "U", k, ms, 1)
    flags = arms.flag_diff(k / "flags.npz", BASE / "K/flags.npz")
    gains = scoring.gain_diff(root / "trial.npz", BASE / "trial.npz")
    images = []
    for i in (1, 2):
        path = root / f"image-{i}.json"
        c.run(
            c.PY,
            c.RES / "native-oracles/compare.py",
            "wsclean",
            BASE / f"check-{i}",
            root / f"check-{i}",
            "clean",
            log=path,
        )
        data = c.read(path)
        c.require(
            set(data["planes"]) == {"MFS", "0000", "0001", "0002"}
            and all(
                math.isfinite(x) for p in data["planes"].values() for x in p.values()
            ),
            "missing or non-finite plane",
        )
        c.receipt(path, **data)
        images.append(data)
    return {
        "images": images,
        "gains": gains,
        "flags": flags,
        "quality": all(i["pass"] for i in images),
    }


def check(name):
    c.continue_budget(c.SEARCH)
    root = c.SEARCH / name
    rec = c.load(root / "result.json")
    c.quota(5)
    result = {"valid": False, "reason": rec.get("reason", "neighbour load")}
    if rec["valid"]:
        try:
            result = validate(root, rec)
            result.update(
                valid=result["quality"],
                reason=None if result["quality"] else "image bounds",
            )
            result.update({key: rec[key] for key in ("pair_s", "image_s", "solve_s")})
        except (
            ValueError,
            LookupError,
            FileNotFoundError,
            ArithmeticError,
            subprocess.CalledProcessError,
        ) as exc:
            result["reason"] = repr(exc)
    c.receipt(root / "check.json", **result)
    for ms in (root / "K/msdir").glob("*-corr.ms"):
        c.drop_ms(ms)
    c.require(name != "U0" or result["valid"], "invalid U0")
    if name == names()[-1]:
        select()
    elif name == "joint":
        freeze(result)


def select():
    u = c.load(BASE / "check.json")
    eligible = []
    decisions = {}
    for n in names()[1:]:
        r = c.load(c.SEARCH / n / "check.json")
        step = "solve_s" if n.startswith("B") else "image_s"
        ok = r["valid"] and r["pair_s"] <= u["pair_s"] and r[step] <= 0.98 * u[step]
        decisions[n] = {"qualifies": ok, "step": step, "control": u, "check": r}
        if ok:
            eligible.append((n, r["pair_s"]))
    eligible.sort(key=lambda item: item[1])  # stable table order
    b = next((n for n, _ in eligible if n.startswith("B")), "U0")
    w = next((n for n, _ in eligible if not n.startswith("B")), "U0")
    fallback, wall = eligible[0] if eligible else ("U0", u["pair_s"])
    joint = arms.CANDIDATES[b][:3] + arms.CANDIDATES[w][3:]
    c.receipt(
        c.SEARCH / "selection.json",
        decisions=decisions,
        b=b,
        w=w,
        joint=joint,
        fallback=fallback,
        best_s=wall,
    )


def freeze(check):
    plan = c.load(c.SEARCH / "selection.json")
    fallback = arms.CANDIDATES[plan["fallback"]]
    c.require(
        check["valid"] or tuple(plan["joint"]) != fallback,
        "repeated fallback failed validation",
    )
    keep = check["valid"] and check["pair_s"] <= plan["best_s"]
    winner = "joint" if keep else plan["fallback"]
    selected = c.load(c.SEARCH / winner / "result.json")
    settings = selected["settings"]
    build = prov.verify()
    c.receipt(
        c.SEARCH / "frozen.json",
        settings=settings,
        winner=winner,
        sha256=c.digest(settings),
        build=build,
        joint=check,
        decision="kept" if keep else check["reason"] or "joint slower",
        selection=c.sha(c.SEARCH / "selection.json"),
        trial_config=selected["config"],
    )


def frozen():
    rec = c.load(c.SEARCH / "frozen.json")
    c.require(
        rec["sha256"] == c.digest(rec["settings"])
        and rec["build"] == prov.verify()
        and c.sha(c.SEARCH / "frozen.json") == c.load(c.ROOT / "freeze.json")["digest"],
        "frozen configuration changed",
    )
    return tuple(rec["settings"])
