# SPDX-License-Identifier: MIT
"""model-expand-637 amendment 1: the L-band RF pairs on nash. fast-subminor-r3's r3rf.py,
unchanged, with arms A (main) and B (main + #637 compact Stokes I), both RF. Inputs and the
environment are fast-subminor-r3m's, read only. Commands: prep, fingerprint TAG, run NAME,
done NAME, score."""

import json
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fast-subminor-r3"))
import r3rf as r

O = Path("/home/gijs/rang-data/outputs")
R = O / "20261227-e637"
SRC = O / "20261226-r3m/l"
r.T = R / "l"
r.ENV = SRC / "env"  # read only: sifs and the python venvs of r3m
r.PY = r.ENV / "venv-py/bin/python"
r.BPY = r.ENV / "venv-bdsf/bin/python"
r.TARGET = r.T / "R/target.ms"
PAIRS = [
    ("A-1", "B-1"),
    ("B-2", "A-2"),
    ("A-3", "B-3"),
]  # AB BA AB, fixed before any run
r.COST = [n for p in PAIRS for n in p]
r.NAMES = list(r.COST)
r.IMG = []
COMMITS = (
    json.loads((R / "commits.json").read_text())
    if (R / "commits.json").exists()
    else {}
)
VENV = {"A": R / "venv-A", "B": R / "venv-B"}
_cfg = r.write_cfg
r.write_cfg = lambda arm, p: _cfg("RF", p)


def prep():
    (r.T / "logs").mkdir(parents=True, exist_ok=True)
    (r.T / "R").mkdir(exist_ok=True)
    (r.T / "arms").mkdir(exist_ok=True)
    if not r.TARGET.exists():  # hard links: no space; nothing writes to it
        subprocess.run(
            ["cp", "-al", str(SRC / "R/target.ms"), str(r.TARGET)], check=True
        )
    builds = {}
    for arm, v in VENV.items():
        b = json.loads((v / "BUILD").read_text())
        assert b["commit"].startswith(COMMITS[arm]), (arm, b["commit"])
        builds[arm] = b
        p = r.T / f"selfcal-{arm}.yaml"
        _cfg("RF", p)
        subprocess.run([str(v / "bin/snel"), "config", "check", str(p)], check=True)
    r.dump(r.T / "build.json", builds)
    r.log("prep ok", json.dumps(COMMITS))


def fingerprint(tag):
    ref = json.loads((SRC / "ref/target-fingerprint-recheck.json").read_text())
    out = r.T / f"target-fingerprint-{tag}.json"
    subprocess.run(
        [
            str(r.PY),
            str(Path(r.__file__).parent / "fingerprint.py"),
            str(r.TARGET),
            str(out),
        ],
        check=True,
    )
    ok = json.loads(out.read_text()) == ref
    r.log("fingerprint", tag, "equal" if ok else "DIFFERS")
    sys.exit(0 if ok else 4)


def run(name):
    r.V70 = VENV[r.arm_of(name)]
    r.run(name)


def score():
    res = {n: (r.jl(p) if (p := r.T / "arms" / n / "result.json").exists() else {"rc": None})
           for n in r.NAMES}  # fmt: skip
    valid = {n: bool(res[n].get("valid")) for n in r.NAMES}
    out = {"commits": COMMITS, "pairs": PAIRS, "valid": valid,
           "runs": {n: {k: v for k, v in x.items() if k != "attrib_info"} for n, x in res.items()}}  # fmt: skip
    ok = [n for n in r.NAMES if valid[n]]
    files = {n: res[n].get("files") for n in ok}
    work = {n: {k: (i.get("work"), i.get("major_cycles"), i.get("components"))
                for k, i in res[n].get("images", {}).items()} for n in ok}  # fmt: skip
    first = ok[0] if ok else None
    out["identical_products"] = bool(ok) and all(files[n] == files[first] for n in ok)
    out["identical_work"] = bool(ok) and all(work[n] == work[first] for n in ok)
    pv = [(a, b) for a, b in PAIRS if valid[a] and valid[b]]
    bya = lambda a, b: (a, b) if a.startswith("A") else (b, a)
    out["ratios"] = {}
    for k in ("wall_s", "cpu_s", "peak_rss_gb"):
        rs = [res[bya(a, b)[1]][k] / res[bya(a, b)[0]][k] for a, b in pv]
        out["ratios"][k] = {"B_over_A": [round(x, 4) for x in rs],
                            "median": round(statistics.median(rs), 4) if rs else None}  # fmt: skip
    w = out["ratios"]["wall_s"]
    decided = len(pv) == 3
    passed = (
        decided
        and out["identical_products"]
        and out["identical_work"]
        and w["median"] <= 0.980
        and all(x < 1 for x in w["B_over_A"])
    )
    out["verdict"] = ("Pass" if passed else "Fail") if decided else "Not decided"
    r.dump(r.T / "score.json", out)
    print(
        json.dumps(
            {
                k: out[k]
                for k in ("verdict", "identical_products", "identical_work", "ratios")
            }
        )
    )


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "prep":
        prep()
    elif what == "fingerprint":
        fingerprint(sys.argv[2])
    elif what == "run":
        run(sys.argv[2])
    elif what == "done":
        sys.exit(0 if r.done(sys.argv[2]) else 1)
    elif what == "score":
        score()
    else:
        sys.exit(__doc__)
