# SPDX-License-Identifier: MIT
"""Detached serial coordinator. Every subprocess.run waits for its hold to end."""

import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

import campaign as c
import paper
import provenance as prov
import rows
import search

LOCK = ["python3", Path.home() / "Github/rang/tools/heavy_lock.py"]
NICE = ["nice", "-n", "19", "ionice", "-c3"]
G7_LOG = c.G7 / "chain.log"
JOBS = {
    "prepare": prov.prepare,
    "verify": prov.seal,
    "S0-kt": search.smoke,
    "S": rows.saved,
    "smoke605": lambda: rows.calibration(True),
    "trial": search.trial,
    "check": search.check,
    "rounds": paper.rounds,
    "score": paper.score,
    "C": rows.calibration,
    "K": lambda: rows.phase("K"),
    "U": lambda: rows.phase("U"),
    "target": rows.target,
    "F": rows.own,
}


def wait_for_g7():
    start = time.monotonic()
    deadline = start + 86400
    while True:
        now = time.monotonic()
        if G7_LOG.is_file():
            lines = G7_LOG.read_text(errors="replace").splitlines()
            end = next((line for line in lines if "CHAIN-END" in line), None)
            if end:
                c.require(
                    c.SHA in end and "declared_version=0.7.0" in end,
                    "mixed §11 end marker",
                )
                c.receipt(
                    c.ROOT / "g7.json",
                    marker=end,
                    wait_s=now - start,
                    log=G7_LOG,
                    sha256=c.sha(G7_LOG),
                )
                return
        c.require(now < deadline, "no §11 CHAIN-END within 24 h")
        print("waiting outside holds", G7_LOG)
        time.sleep(min(300, deadline - now))


def capacity(mem):
    status = c.output(*LOCK, "status")
    match = re.search(r"shared: \d+/(\d+) slots, [\d.]+/([\d.]+) GB", status)
    c.require(
        match and int(match[1]) >= 16 and float(match[2]) >= mem,
        f"insufficient lock capacity for 16 slots, {mem} GB\n{status}",
    )
    return status


def book(job, mem=None, *args):
    name = "-".join((job, *args))
    out = c.ROOT / "holds" / name
    out.mkdir(parents=True)
    reservation = ["--slots", "16", "--mem", str(mem)] if mem else []
    cmd = [
        *LOCK,
        "run",
        *reservation,
        "--",
        *NICE,
        c.PY,
        "-Bu",
        c.HERE / "driver.py",
        job,
        *args,
    ]
    status = capacity(mem or (352 if job in ("rounds", "trial") else 0))
    c.receipt(out / "request.json", argv=cmd, status=status, mem=mem)
    print(time.strftime("%FT%T%z"), "queue", name)
    start = time.monotonic()
    with (out / "hold.log").open("w") as log:
        p = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=False)
    c.receipt(
        out / "end.json", rc=p.returncode, including_queue_s=time.monotonic() - start
    )
    print(time.strftime("%FT%T%z"), "ended", name, p.returncode)
    p.check_returncode()
    c.require(c.load(out / "finished.json")["success"], "missing completion receipt")


def chain():
    c.require(not os.environ.get("RANG_HEAVY_LOCK_HELD"), "nested coordinator")
    capacity(352)
    c.quota(60)
    # Refuse a stale run root even if driver.py is called directly.
    (c.ROOT / "holds").mkdir()
    c.receipt(
        c.ROOT / "start.json", harness=prov.harness(), root=c.ROOT, tag_rule=c.TAG_RULE
    )
    (c.ROOT / "bin").mkdir()
    guard = c.ROOT / "bin/cp"
    c.copy(c.HERE / "quota.sh", guard)
    guard.chmod(0o755)
    os.environ["PATH"] = str(guard.parent) + os.pathsep + os.environ["PATH"]
    book("prepare", 64)
    # Release the lock if §11 has not installed A yet.
    early_wait = not (c.G7 / "build.json").is_file()
    if early_wait:
        wait_for_g7()
    book("verify", 64)
    book("S0-kt", 64)
    book("S", 8)
    book("smoke605", 160)
    if not early_wait:
        wait_for_g7()
    for name in [*search.names(), "joint"]:
        book("trial", None, name)
        book("check", 160, name)
    frozen = c.sha(c.SEARCH / "frozen.json")
    c.receipt(c.ROOT / "freeze.json", digest=frozen)
    print("frozen U", frozen)
    c.require(
        all(Path(p).is_file() for p in c.load(c.ROOT / "references.json")["files"]),
        "missing R0 reference before booking paper hold",
    )
    book("rounds")
    book("score", 64)
    book("C", 160)
    book("K", 160)
    book("U", 352)
    book("target", 160)
    book("F", 140)


def run_job(job, args):
    c.require(os.environ.get("RANG_HEAVY_LOCK_HELD"), "not in a hold")
    out = c.ROOT / "holds" / "-".join((job, *args))
    req = c.load(out / "request.json")
    os.environ["TUNED_MEM_GB"] = str(req["mem"] or 352)
    for key in (
        "RAYON_NUM_THREADS",
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMBA_NUM_THREADS",
    ):
        c.require(os.environ.get(key) == "16", f"wrong thread limit for {key}")
    c.require(
        not (out / "finished.json").exists()
        and prov.harness() == c.load(c.ROOT / "start.json")["harness"],
        "stale job or runner drift",
    )
    c.quota(1)
    start = time.monotonic()
    JOBS[job](*args)
    if job in {"trial", "rounds", "target", "F"}:
        prov.verify()
    c.receipt(out / "finished.json", success=True, wall_s=time.monotonic() - start)


if __name__ == "__main__":
    job, *args = sys.argv[1:]
    c.require(
        os.uname().nodename.split(".")[0] == "nash"
        and c.ROOT == Path(os.environ["ROOT"]),
        "wrong host or SHA",
    )
    try:
        if job == "chain":
            chain()
            c.receipt(c.ROOT / "DONE", rc=0, tag_rule=c.TAG_RULE)
            print("CHAIN-END", c.IDENTITY)
        else:
            run_job(job, args)
    except BaseException as exc:
        c.receipt(
            c.ROOT / ("DONE" if job == "chain" else "failure.json"),
            job=job,
            args=args,
            rc=1,
            error=repr(exc),
            traceback=traceback.format_exc(),
        )
        raise
