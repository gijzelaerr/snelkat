# SPDX-License-Identifier: MIT
"""G7 §11. chain.sh passes the preflight SHA and declared version to each phase."""

import itertools
import json
import logging
import math
import os
import re
import shutil
import sys
import tempfile
import threading
from contextlib import contextmanager, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
G7 = Path.cwd() / "research/results/g7-nash"  # helpers from the clean candidate
sys.path[:0] = [str(HERE), str(G7 / "wsc38"), str(G7 / "wsc-tune")]
import q38
import tab38
import tune
import wheels
from q38 import C430, bounds, fair, scatter

logger = logging.getLogger(__name__)
W = Path.home() / "rang-data/outputs/20261230-r0s-080"
FAIR = C430 / "fair"
FROZEN = C430 / "post"
MS = W / "K/target-flagged.ms"
CACHE = W / "numba-cache"
CFG = W / fair.CFG.name
SIF_SHA = "37924c2608873120824c7a7e74403d76ab5caa7608eaea4b19f045182fee7877"
BOUNDS_SHA = "d70f8520710cf473464188afe67ffd652a68f5cc331a77da39dd48adb8987e26"
BPY = fair.O / "20261214-caracal-compare-S0/bdsf-venv/bin/python"
PREFIXES = {"A": "rWA", "B": "rWB", "Q": "q38"}
ARMS = tuple(PREFIXES)
RUNS = {arm: [f"{prefix}-{k}" for k in (1, 2, 3)] for arm, prefix in PREFIXES.items()}
ARM_OF = {name: arm for arm, names in RUNS.items() for name in names}
ORDER = [RUNS[arm][k] for k in range(3) for arm in ARMS[k:] + ARMS[:k]]
# q38.prefix recognises rW* and delegates Q to scatter.prefix. Keep fair.T pointing
# at the read-only amendment 14 reference for scatter.check, never at a timed MS.
q38.T = scatter.T = W
fair.PRISTINE = MS
fair.QUOTA = 9500


def read(path):
    return json.loads(path.read_text())


def check_source():
    if wheels.check_source(SHA) != CAMPAIGN["declared_version"]:
        raise ValueError("declared version changed since preflight")


def receipt(path, data):
    if any(data.get(k, v) != v for k, v in CAMPAIGN.items()):
        raise ValueError(f"mixed campaign receipts: {path}")
    fair.dump(path, {**CAMPAIGN, **data})


def load(path):
    data = read(path)
    if any(data[k] != v for k, v in CAMPAIGN.items()):
        raise ValueError(f"wrong campaign: {path}")
    return data


def failure(name, exc):
    with (W / "failed.txt").open("a") as log:
        print(SHA, CAMPAIGN["declared_version"], name, repr(exc), file=log)
    return repr(exc)


def check_input():
    expected = read(FAIR / "input-check.json")["sha256"]
    if MS.is_symlink() or any(p.is_symlink() for p in MS.rglob("*")):
        raise ValueError("symlink in R0s input")
    actual = fair.tree_sha(MS)
    if actual != expected:
        bad = sorted(
            k for k in set(actual) | set(expected) if actual.get(k) != expected.get(k)
        )
        raise ValueError(f"R0s input differs from amendment 14: {bad}")
    return actual


def check_references():
    """Fail before booking the exclusive hold if the historical scorer inputs are gone."""
    files = [
        Path(fair.PY),
        BPY,
        Path(fair.FMT),
        scatter.OLD / "sources.json",
        scatter.OLD / "K.npz",
        scatter.R_POST / "Q.npz",
        Path.home() / "rang-data/oracle-images/rang-o-casa_6.7.6.14.sif",
    ]
    for arm, tag in (("R", "R"), ("r1", "Q")):
        files.extend(scatter.R_POST / f"{key}-{tag}.json" for key in ("cat", "F", "N"))
        prefix = str(scatter.prefix(arm)).removesuffix("-MFS-image.fits")
        files.extend(
            Path(f"{prefix}-MFS-{k}.fits") for k in ("image", "model", "residual")
        )
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(path)
    if fair.sha(FROZEN / "bounds.json") != BOUNDS_SHA:
        raise ValueError("unexpected R0s bounds")
    if fair.sha(q38.SIF38) != SIF_SHA:
        raise ValueError("wrong WSClean 3.8 SIF")


def prepare():
    check_source()
    check_references()
    fair.need(90)
    (W / "K").mkdir()
    src = fair.T / "K/target-flagged.ms"
    fair.sh(["cp", "-a", src, MS])
    receipt(W / "input-check.json", {"source": str(src), "sha256": check_input()})
    shutil.copyfile(fair.CFG, CFG)
    fair.sh(["cp", "-a", fair.NC, CACHE])
    if CACHE.is_symlink() or not any(CACHE.iterdir()):
        raise ValueError("missing warm QuartiCal cache")
    # post.sh lists a K image even when K is already scored. Only its layout is used.
    image = next((fair.T / "K/output/continuum").glob("image_*/*-MFS-image.fits"))
    local = W / image.relative_to(fair.T)
    local.parent.mkdir(parents=True)
    shutil.copyfile(image, local)
    for p in (scatter.OLD / "K.npz", scatter.R_POST / "Q.npz"):
        shutil.copyfile(p, W / p.name)
    receipt(
        W / "build.json",
        {
            "wheels": wheels.install(W, SHA, FAIR, CFG),
            "wsclean_sif_sha256": SIF_SHA,
            "quartical_sif_sha256": fair.sha(fair.FMT),
            "config_sha256": fair.sha(CFG),
            "bounds_sha256": fair.sha(FROZEN / "bounds.json"),
            "input_check_sha256": fair.sha(FAIR / "input-check.json"),
        },
    )


@contextmanager
def tmpfs(root):
    """Section 9.5's T4 accounting, over all three Q images, outside the process group."""
    with tempfile.TemporaryDirectory(
        prefix=f"r0s-080-{root.name}-", dir="/dev/shm"
    ) as d:
        empty = tune.du(d)
        if not empty:
            raise ValueError("cannot sample T4 directory")
        stop = threading.Event()
        samples = []

        def poll():
            while not stop.wait(2):
                samples.append(tune.du(d))

        thread = threading.Thread(target=poll)
        thread.start()
        try:
            yield d
        finally:
            stop.set()
            thread.join()
            receipt(
                root / "tmpfs.json",
                {
                    "dir": d,
                    "peak_bytes": max(samples, default=0),
                    "sampled": "du -sb every 2 s",
                    "samples": len(samples),
                },
            )
        if max(samples, default=0) <= empty:
            raise ValueError("no WSClean T4 files observed on tmpfs")


def measure(name, root):
    mask = "node1"
    fair.need(60)
    fair.stage(MS, root, mask)
    arm = ARM_OF[name]
    if arm == "Q":
        winner = read(FAIR / "search.json")["winner"]
        env = fair.q_env(winner["settings"], winner["layout"])
        env.update(SIF=q38.SIF38, NC=str(CACHE), AMN=scatter.LIMIT)
        fair.preread(mask, root / "run.ms", q38.SIF38, fair.FMT, CACHE)
        cmd = ["bash", FAIR / "q-fair.sh", root, *scatter.STEPS]
        with tmpfs(root) as d:
            env.update(TMPD=d, APPTAINER_BINDPATH=f"{d}:{d}")
            result = fair.measured(name, root, mask, cmd, env)
    else:
        venv = W / f"venv-{arm}"
        fair.preread(mask, root / "run.ms", venv / "lib")
        cmd = ["bash", FAIR / "r-fair.sh", root, venv, CFG]
        result = fair.measured(name, root, mask, cmd)
        result["fits_sha256"] = {
            str(p.relative_to(root)): fair.sha(p)
            for p in sorted((root / "selfcal").rglob("*.fits"))
        }
    return result


def discard(path):
    """Only a scratch MS made in one of this invocation's new directories."""
    if path.exists():
        if path.resolve() != W.resolve() / path.relative_to(W) or path.name not in (
            "run.ms",
            "run.ms.flagversions",
            "score-R.ms",
            "score-Q.ms",
        ):
            raise ValueError(f"unexpected scratch path: {path}")
        shutil.rmtree(path)


def run_identity(name, build):
    arm = ARM_OF[name]
    if arm == "Q":
        return {
            "name": name,
            "arm": arm,
            "version": "3.8",
            "artifact": build["wsclean_sif_sha256"],
        }
    wheel = build["wheels"][arm]
    return {"name": name, "arm": arm, "version": wheel["version"], "artifact": wheel}


def one(name, build):
    root = W / name
    if root.exists() or root.is_symlink():
        raise FileExistsError(root)
    fair.log(SHA, "start", name)
    identity = run_identity(name, build)
    # Preserve the identity even if staging or the hold is interrupted.
    receipt(W / f"{name}.json", identity)
    result = {}
    try:
        result = measure(name, root)
        if not result["valid"]:
            raise ValueError(f"mean neighbour load {result['neighbour_mean']} cores")
        if not all(
            math.isfinite(result[k]) and result[k] > 0
            for k in ("wall_s", "cpu_s", "peak_rss_gb")
        ):
            raise ValueError("incomplete measurement")
        if read(root / "provenance.json")["harness"] != SHA:
            raise ValueError("harness moved")
    except (Exception, SystemExit) as exc:
        logger.exception("Measurement failed for %s", name)
        # fair.measured can exit after writing a partial set of receipts.
        root.mkdir(exist_ok=True)
        if (root / "result.json").exists():
            result = read(root / "result.json")
        result.update(valid=False, error=failure(name, exc))
    for file in ("measure.json", "provenance.json"):
        path = root / file
        if path.exists():
            raw = read(path)
            receipt(path, raw)
            if file == "measure.json":
                result.setdefault("rc", raw["exit_code"])
                for key in ("wall_s", "cpu_s", "peak_rss_gb"):
                    result.setdefault(key, raw[key])
    if (root / "out/image-3.log").exists():
        result["image3_end"] = q38.ended(root)
    result.update(identity)
    result.setdefault("rc", None)
    receipt(root / "result.json", result)
    fair.log(SHA, "end", name, result["rc"], result["valid"])
    discard(root / "run.ms")
    discard(root / "run.ms.flagversions")
    return result["valid"]


def rounds():
    capacity = f"{os.environ['RANG_HEAVY_SLOTS']}:{os.environ['RANG_HEAVY_MEM_GB']}"
    if os.environ["RANG_HEAVY_LOCK_HELD"] != capacity:
        raise ValueError("timed rounds require an exclusive hold")
    build = load(W / "build.json")
    if (
        wheels.verify(W, SHA) != build["wheels"]
        or fair.sha(CFG) != build["config_sha256"]
    ):
        raise ValueError("changed installation or R0s configuration")
    if (
        fair.sha(q38.SIF38) != SIF_SHA
        or fair.sha(fair.FMT) != build["quartical_sif_sha256"]
    ):
        raise ValueError("changed oracle SIF")
    if check_input() != load(W / "input-check.json")["sha256"]:
        raise ValueError("changed input")
    (W / "failed.txt").touch(exist_ok=False)
    valid = []
    for name in ORDER:
        check_source()
        valid.append(one(name, build))
    check_input()
    if wheels.verify(W, SHA) != build["wheels"]:
        raise ValueError("installation changed during timing")
    receipt(W / "rounds.json", {"order": ORDER, "valid": valid})
    return 0 if all(valid) else 1


def post(name):
    """wsc38/post-{q,rf}.sh's layout. post.sh computes only this run's scores."""
    fair.need(60)
    root = W / f"post-{name}"
    p = root / "post"
    p.mkdir(parents=True)
    tag = "Q" if ARM_OF[name] == "Q" else "R"
    (root / "K").symlink_to(W / "K")
    (root / tag).symlink_to(W / name)
    for file in ("cat-K.json", "sources.json", "bounds.json"):
        shutil.copyfile(FROZEN / file, p / file)
    shutil.copyfile(W / "K.npz", p / "K.npz")
    if tag == "R":
        shutil.copyfile(W / "Q.npz", p / "Q.npz")  # 16.3: amendment 14's r1-Q mask
        stage, skip = "r", ("pair-R-K", "pair-R-Q", "read-K", "read-Q")
    else:
        stage, skip = (
            "kq",
            ("cat-K", "sources", "gains-K", "q1-K", "pair-Q-K", "freeze"),
        )
    (p / "steps.tsv").write_text("".join(f"{s}\t0\t0\t0\n" for s in skip))
    try:
        fair.sh(
            ["bash", C430.parent / "post.sh", "R0s", root, stage],
            env=dict(os.environ, PY=fair.PY, BPY=str(BPY)),
        )
    finally:
        discard(p / f"score-{tag}.ms")
    for key in ("cat", "F", "N"):
        shutil.copyfile(p / f"{key}-{tag}.json", W / f"pairs/{key}-{name}.json")


def pairs():
    """All cross-arm products, plus later/earlier repeats within each arm."""
    for a, b in itertools.combinations(ARMS, 2):
        for x, y in itertools.product(RUNS[a], RUNS[b]):
            yield f"{a}/{b}", x, y
    for arm in ARMS:
        for earlier, later in itertools.combinations(RUNS[arm], 2):
            yield f"{arm}/{arm}", later, earlier


def score():
    build = load(W / "build.json")
    frozen = read(FROZEN / "bounds.json")["bounds"]
    (W / "pairs").mkdir()
    errors = {}
    runs = {}
    times = {arm: [] for arm in ARMS}
    for arm in ARMS:
        for name in RUNS[arm]:
            path = W / name / "result.json"
            timing = None
            try:
                r = load(path)
                identity = load(W / f"{name}.json")
                if identity != {**CAMPAIGN, **run_identity(name, build)} or any(
                    r[k] != val for k, val in identity.items()
                ):
                    raise ValueError("wrong run")
                if r["valid"]:
                    load(path.with_name("measure.json"))
                    load(path.with_name("provenance.json"))
                    if arm == "Q":
                        load(path.with_name("tmpfs.json"))
                    timing = tab38.load(path)
                    r = timing
                runs[name] = r
            except Exception as exc:
                logger.exception("Cannot read receipts for %s", name)
                errors[name] = failure(name, exc)
            times[arm].append(timing)

    # Preserve the timing table even if the reference check or a scorer fails.
    table = tab38.compare(times, ARMS)
    try:
        check_source()
        if fair.sha(FROZEN / "bounds.json") != build["bounds_sha256"]:
            raise ValueError("bounds changed")
        check_input()
        fair.need(2)
        try:
            q38.check()  # scatter.check exits with its status, including on success
        except SystemExit as status:
            if status.code != 0:
                raise ValueError("amendment 14 check differs") from status
        reference = bounds.measures(W / "check", "R", "r1")
        if not all(math.isfinite(x) for x in reference.values()):
            raise ValueError("non-finite amendment 14 reading")
        receipt(W / "check.json", {"measures": reference, "tolerance": 1e-9})
    except (Exception, SystemExit) as exc:
        logger.exception("Reference check failed")
        errors["check"] = failure("check", exc)

    scored = set()
    if "check" not in errors:
        for name in ORDER:
            if name not in runs:
                continue
            try:
                fair.log(SHA, "post", name)
                post(name)
                scored.add(name)
            except (Exception, SystemExit) as exc:
                logger.exception("Scoring failed for %s", name)
                errors[name] = failure(f"post-{name}", exc)

    readings = {}
    for comparison, a, b in pairs():
        key = f"{a}/{b}"
        row = {**CAMPAIGN, "comparison": comparison, "status": "unavailable"}
        readings[key] = row
        if a not in scored or b not in scored:
            continue
        try:
            fair.need(2)
            values = scatter.pair(W / "pairs", a, b)
            if not all(math.isfinite(x) for x in values.values()):
                raise ValueError("non-finite score")
            row.update(bounds.read_against(values, frozen))
            row["status"] = "pass" if row["comparable"] else "fail"
        except (Exception, SystemExit) as exc:
            logger.exception("Comparison failed for %s", key)
            errors[key] = failure(key, exc)
    receipt(W / "pairs.json", {"bounds": frozen, "pairs": readings, "errors": errors})
    provenance_ok = (W / "rounds.json").is_file() and load(W / "rounds.json")[
        "order"
    ] == ORDER
    if not provenance_ok:
        errors["rounds"] = "exclusive hold did not finish its provenance checks"
    for key, row in table["pairs"].items():
        rows = [r for r in readings.values() if r["comparison"] == key]
        complete = all(table["versions"][arm]["failed"] == 0 for arm in key.split("/"))
        row["wall_order"] = row.pop("wording", None) if complete else None
        row["matched"] = len(rows) == 9 and all(r["status"] == "pass" for r in rows)
        claim = row["matched"] and complete and provenance_ok
        row["wording"] = row["wall_order"] if claim else "no claim"
    receipt(
        W / "summary.json",
        {
            "build": build,
            "order": ORDER,
            "runs": runs,
            "timings": table,
            "bounds": frozen,
            "pairs": readings,
            "errors": errors,
        },
    )
    with (W / "tab.md").open("w") as out, redirect_stdout(out):
        tab38.show(
            f"#430 R0s, A at main {SHA} (declares {CAMPAIGN['declared_version']}), "
            "B from PyPI 0.7.0, Q with WSClean 3.8",
            table,
            ARMS,
        )
        for name in RUNS["Q"]:
            print(name, "image 3", runs.get(name, {}).get("image3_end", "unavailable"))
        print("\n| Image pair | Result | Missed |\n| --- | --- | --- |")
        for key, row in readings.items():
            print(f"| {key} | {row['status']} | {', '.join(row.get('missed', []))} |")
    return 1 if errors or any(r["failed"] for r in table["versions"].values()) else 0


if __name__ == "__main__":
    SHA, declared_version, action = sys.argv[1:]
    if not re.fullmatch("[0-9a-f]{40}", SHA) or not os.environ.get(
        "RANG_HEAVY_LOCK_HELD"
    ):
        sys.exit("use chain.sh FULL_MAIN_SHA outside a hold")
    CAMPAIGN = {"main_sha": SHA, "declared_version": declared_version}
    sys.exit({"prepare": prepare, "rounds": rounds, "score": score}[action]())
