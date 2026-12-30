# SPDX-License-Identifier: MIT
"""One seven-place hold. Never score or select a setting inside it."""

import statistics

import arms
import campaign as c
import provenance as prov
import scoring
import search

ORDER = ("K", "U1", "A1", "A2", "U2", "U3", "A3")


def rounds():
    settings = search.frozen()
    c.require(
        prov.references() == c.load(c.ROOT / "references.json")["files"],
        "R0 reference drift",
    )
    attempts = {}
    for slot in ORDER:
        arm = slot[0]
        for i in range(1, 2 if arm == "K" else 4):
            c.budget(c.PAPER, 120 if arm == "A" else 140)
            root = c.PAPER / slot / str(i)
            if arm == "A":
                rec = arms.candidate(root)
            else:
                rec = arms.observation(
                    root, arm, arms.STOCK if arm == "K" else settings
                )
            prov.verify()
            if not rec["valid"]:
                rec["reason"] = "mean neighbour load > 4 cores"
            attempts.setdefault(slot, []).append(dict(path=root, **rec))
            c.receipt(c.PAPER / "rounds.json", order=ORDER, attempts=attempts)
            if rec["valid"]:
                break


def ratios(x, y):
    return {k: x[k] / y[k] for k in ("wall_s", "cpu_s", "peak_gb")}


def summary(records, scores):
    arms_data = {}
    for arm in ("U", "A"):
        values = [
            records[arm + str(i)] for i in range(1, 4) if records[arm + str(i)]["valid"]
        ]
        arms_data[arm] = {}
        for metric in ("wall_s", "cpu_s", "peak_gb", "peak_rss_gb", "tmpfs_gb"):
            v = [r[metric] for r in values]
            if v:
                arms_data[arm][metric] = {
                    "median": statistics.median(v),
                    "low": min(v),
                    "high": max(v),
                    "n": len(v),
                }
    pairs = [(records[f"U{i}"], records[f"A{i}"]) for i in range(1, 4)]
    paired = [ratios(u, a) if u["valid"] and a["valid"] else None for u, a in pairs]
    misses = [name for name, result in scores.items() if not result["comparable"]]
    k = records["K"]
    out = {
        "arms": arms_data,
        "paired_U_over_A": paired,
        "K_single": k,
        "valid_pairs": sum(bool(v) for v in paired),
        "misses": misses,
        "faster": None,
        "tag_rule": c.TAG_RULE,
        "descriptive_K_over": {
            name: ratios(k, rec) if k["valid"] and rec["valid"] else None
            for name, rec in records.items()
            if name != "K"
        },
    }
    if all(paired):
        u, a = arms_data["U"], arms_data["A"]
        out["U_over_A"] = {
            m: {
                "medians": u[m]["median"] / a[m]["median"],
                "min_over_max": u[m]["low"] / a[m]["high"],
                "max_over_min": u[m]["high"] / a[m]["low"],
            }
            for m in ("wall_s", "cpu_s", "peak_gb")
        }
        if not misses:
            for x, y in (("U", "A"), ("A", "U")):
                if arms_data[x]["wall_s"]["high"] < arms_data[y]["wall_s"]["low"]:
                    out["faster"] = x
    return out


def score():
    prov.verify()
    c.require(
        prov.references() == c.load(c.ROOT / "references.json")["files"],
        "reference drift",
    )
    post = c.PAPER / "post"
    c.budget(post, 80)
    old = prov.REF / "post"
    mask = post / "mask"
    for n in ("K.npz", "Q.npz"):
        c.copy(old / n, mask / n)
    for name in (
        "sources.json",
        "cat-K.json",
        "F-K.json",
        "N-K.json",
    ):
        c.copy(old / name, post / name.replace("-K.", "-old."))
    for name in ("sources.json", "F-old.json", "N-old.json"):
        path = post / name
        c.receipt(path, **c.read(path))
    c.copy(mask / "K.npz", post / "old.npz")
    c.receipt(post / "product-old.json", prefix=prov.last_k(prov.REF / "K"), source=old)
    floor = c.read(prov.FLOOR)["bounds"]
    runs = c.load(c.PAPER / "rounds.json")["attempts"]
    c.require(tuple(runs) == ORDER, "missing paper slots")
    records = {}
    flags = {}
    scores = {}
    for slot, attempts in runs.items():
        for i, rec in enumerate(attempts, 1):
            name = slot if i == len(attempts) else f"{slot}try{i}"
            arm = slot[0]
            root = c.PAPER / slot / str(i)
            run = root if arm == "A" else root / "K"
            flags[name] = run / "flags.npz"
            base = c.PRISTINE if arm == "A" else run / "target-flagged.ms"
            c.budget(post, 80)
            scoring.product(post, name, arm, run, base)
            scoring.q1(post, name, mask)
            if arm != "A":
                scores[f"{name}/old"] = scoring.pair(post, name, "old", floor)
            if arm == "U":
                scores[f"{name}/K"] = scoring.pair(post, name, "K", floor)
                scores[f"{name}/K"]["flags"] = arms.flag_diff(flags[name], flags["K"])
            if arm == "A":
                scores[f"{name}/K"] = scoring.pair(
                    post, name, "K", floor, report_m1=True
                )
                scores[f"{name}/K"]["flags"] = arms.flag_diff(flags[name], flags["K"])
            if name == slot:
                records[slot] = rec
    for i in range(1, 4):
        a, u = f"A{i}", f"U{i}"
        scores[f"{a}/{u}"] = scoring.pair(post, a, u, floor, report_m1=True)
        scores[f"{a}/{u}"]["flags"] = arms.flag_diff(flags[a], flags[u])
    c.receipt(
        c.PAPER / "summary.json",
        scores=scores,
        slots=records,
        **summary(records, scores),
    )
