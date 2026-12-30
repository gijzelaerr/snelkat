# SPDX-License-Identifier: MIT
"""Detached serial coordinator. Every subprocess.run waits for its hold to end."""

import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

import arms
import campaign as c
import paper
import provenance as prov
import qconv
import rows
import search

LOCK = ["python3", Path.home() / "Github/rang/tools/heavy_lock.py"]
NICE = ["nice", "-n", "19", "ionice", "-c3"]
G7_LOG = c.G7 / "chain.log"
# Every production job and every smoke probe goes through this table.
# None requests the whole host. Shared jobs always request 16 slots.
JOBS = {
    "prepare": (64, prov.prepare),
    "verify": (64, prov.seal),
    "S0-kt": (64, search.smoke),
    "S": (8, rows.saved),
    "smoke605": (160, lambda: rows.calibration(True)),
    "trial": (None, search.trial),
    "check": (160, search.check),
    "rounds": (None, paper.rounds),
    "score": (64, paper.score),
    "C": (160, rows.calibration),
    "K": (160, lambda: rows.phase("K")),
    "U": (None, lambda: rows.phase("U")),
    "target": (160, rows.target),
    "F": (140, rows.own),
}
SEARCH_PROBES = [
    ("prepare",),
    ("verify",),
    ("K",),
    ("S0-kt",),
    *((job, name) for name in arms.CANDIDATES for job in ("trial", "check")),
]
SMOKE_JOBS = [
    *SEARCH_PROBES,
    ("trial", "joint"),
    ("check", "joint"),
    ("S",),
    ("smoke605",),
    ("score",),
    ("C",),
    ("U",),
    ("F",),
    ("rounds",),
    ("target",),
]
SMOKE_ARMS = {"K": "K", "S0-kt": "U", "rounds": "A", "target": "Q"}


def request(job):
    mem = JOBS[job][0]
    return {
        "hold": "exclusive" if mem is None else "shared",
        "slots": None if mem is None else 16,
        "mem": mem,
    }


def smoke_job(job):
    """Other jobs only exercise the grant, child environment and release."""
    if job in ("prepare", "verify"):
        JOBS[job][1]()
    elif job in ("K", "S0-kt"):
        c.budget(c.ROOT, 40)
        arm = "K" if job == "K" else "U"
        settings = (48, 1, 1 if arm == "K" else 15, 16, 1, False)
        arms.observation(
            c.ROOT / ("S0" if arm == "K" else job), arm, settings, smoke=True
        )
        prov.verify()
    elif job == "rounds":
        c.budget(c.ROOT, 40)
        arms.candidate(c.ROOT / "A")
        prov.verify()
    elif job == "target":
        # Q last, on T's shared 16/160 grant. Real search preparation can
        # queue meanwhile, without nesting a hold or borrowing this one.
        c.budget(c.ROOT, 40)
        qconv.observe(c.ROOT / "Q")
        c.drop_ms(c.SMOKE_MS)
        prov.verify()


def process_start(pid):
    # A stale partial marker must not clear a second invocation after a crash.
    stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    c.require(stat[0] != "Z", "dead smoke coordinator")
    return [Path("/proc/sys/kernel/random/boot_id").read_text().strip(), stat[19]]


def smoke():
    passed = {}
    bookings = {}
    fingerprint = c.digest(c.load(c.ROOT / "start.json")["harness"])
    pid = os.getpid()
    started = process_start(pid)
    for job, *args in SMOKE_JOBS:
        book(job, *args)
        bookings["-".join((job, *args))] = request(job)
        if job in SMOKE_ARMS:
            passed[SMOKE_ARMS[job]] = True
        complete = len(bookings) == len(SMOKE_JOBS)
        c.receipt(
            c.ROOT / "DONE",
            rc=0 if complete else None,
            complete=complete,
            root=c.ROOT,
            harness=fingerprint,
            arms=passed,
            bookings=bookings,
            pid=pid,
            started=started,
        )


def clearance():
    """Only read the marker, never smoke measurements or products."""
    path = c.SMOKE_ROOT / "DONE"
    c.require(
        path.is_file() and not path.is_symlink() and not c.SMOKE_ROOT.is_symlink(),
        "missing smoke clearance, run chain.sh smoke first",
    )
    harness = c.digest(prov.harness())
    done = c.load(path)
    # The coordinator can publish the final marker and exit while we
    # inspect a partial marker. Never accept the partial one after exit.
    if done.get("complete") is False:
        try:
            active = process_start(done["pid"]) == done["started"]
        except (FileNotFoundError, ProcessLookupError, ValueError):
            active = False
        if not active:
            done = c.load(path)
            c.require(done.get("complete") is True, "stale smoke")
    c.require(
        done.get("root") == str(c.SMOKE_ROOT) and done["harness"] == harness,
        "failed smoke or runner drift",
    )
    full = done["complete"] is True
    if full:
        c.require(done["rc"] == 0, "smoke failed")
    else:
        c.require(done["complete"] is False and done["rc"] is None, "failed smoke")
    c.require(
        all(done["arms"].get(arm) is True for arm in ("KUAQ" if full else "KU")),
        "smoke arms incomplete",
    )
    for job, *args in SMOKE_JOBS if full else SEARCH_PROBES:
        name = "-".join((job, *args))
        c.require(
            done["bookings"].get(name) == request(job), f"missing smoke booking {name}"
        )
    return full


def wait_for_g7():
    start = time.monotonic()
    deadline = start + 86400
    while True:
        now = time.monotonic()
        if G7_LOG.is_file():
            lines = G7_LOG.read_text(errors="replace").splitlines()
            # §11's exclusive hold ending is enough: its scoring is a shared job, and
            # this chain's exclusive holds wait for it in heavy_lock anyway.
            end = next((line for line in lines if "exclusive ended" in line), None)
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
        c.require(now < deadline, "no end of §11's exclusive hold within 24 h")
        print("waiting outside holds", G7_LOG)
        time.sleep(min(300, deadline - now))


def capacity(mem=None):
    """Check a shared booking, or the host RAM for the plan's exclusive peak."""
    status = c.output(*LOCK, "status")
    match = re.search(r"shared: \d+/(\d+) slots, [\d.]+/([\d.]+) GB", status)
    c.require(match and int(match[1]) >= 16, f"need 16 lock slots\n{status}")
    if mem is not None:
        c.require(
            0 < mem <= float(match[2]),
            f"insufficient shared lock capacity for {mem} GB\n{status}",
        )
        return {"status": status, "expected_grant": [16, mem]}

    total = re.search(
        r"^MemTotal:\s+(\d+)\s+kB$", Path("/proc/meminfo").read_text(), re.MULTILINE
    )
    c.require(total, "missing MemTotal in /proc/meminfo")
    total_gb = int(total[1]) * 1024 / 1e9
    covers_peak = total_gb >= c.PEAK_GB
    c.require(
        covers_peak,
        f"host MemTotal {total_gb} GB below plan peak {c.PEAK_GB} GB",
    )
    return {
        "status": status,
        "expected_grant": [int(match[1]), float(match[2])],
        "mem_total_gb": total_gb,
        "plan_peak_gb": c.PEAK_GB,
        "mem_total_covers_peak": covers_peak,
    }


def authorize(job, args):
    if not c.SMOKE:
        c.require(
            clearance() or (job != "K" and (job, *args) in SEARCH_PROBES),
            "full smoke required",
        )


def book(job, *args):
    authorize(job, args)
    spec = request(job)
    mem = spec["mem"]
    name = "-".join((job, *args))
    out = c.ROOT / "holds" / name
    out.mkdir(parents=True)
    reservation = (
        [] if mem is None else ["--slots", str(spec["slots"]), "--mem", str(mem)]
    )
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
    c.receipt(
        out / "request.json",
        argv=cmd,
        **spec,
        **capacity(mem),
    )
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
    preflight = capacity()
    c.quota(60)
    # Refuse a stale run root even if driver.py is called directly.
    (c.ROOT / "holds").mkdir()
    c.receipt(
        c.ROOT / "start.json",
        harness=prov.harness(),
        root=c.ROOT,
        tag_rule=c.TAG_RULE,
        **preflight,
    )
    (c.ROOT / "bin").mkdir()
    guard = c.ROOT / "bin/cp"
    c.copy(c.HERE / "quota.sh", guard)
    guard.chmod(0o755)
    os.environ["PATH"] = str(guard.parent) + os.pathsep + os.environ["PATH"]
    if c.SMOKE:
        wait_for_g7()
        smoke()
        return
    book("prepare")
    wait_for_g7()
    book("verify")
    book("S0-kt")
    ready = clearance()
    if ready:
        book("S")
        book("smoke605")
    for name in search.names():
        book("trial", name)
        book("check", name)
    if not ready:
        while not clearance():
            print("waiting outside holds for the complete smoke")
            time.sleep(30)
        book("S")
        book("smoke605")
    book("trial", "joint")
    book("check", "joint")
    frozen = c.sha(c.SEARCH / "frozen.json")
    c.receipt(c.ROOT / "freeze.json", digest=frozen)
    print("frozen U", frozen)
    c.require(
        all(Path(p).is_file() for p in c.load(c.ROOT / "references.json")["files"]),
        "missing R0 reference before booking paper hold",
    )
    book("rounds")
    book("score")
    book("C")
    book("K")
    book("U")
    book("target")
    book("F")


def run_job(job, args):
    c.require(os.environ.get("RANG_HEAVY_LOCK_HELD"), "not in a hold")
    authorize(job, args)  # smoke may have failed while waiting in the queue
    out = c.ROOT / "holds" / "-".join((job, *args))
    req = c.load(out / "request.json")
    slots, mem = os.environ["RANG_HEAVY_LOCK_HELD"].split(":")
    grant = [int(slots), float(mem)]
    c.require(
        grant == req["expected_grant"]
        and all(req[k] == v for k, v in request(job).items()),
        "wrong lock grant",
    )
    os.environ["TUNED_MEM_GB"] = str(req["mem"] or c.PEAK_GB)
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
    if c.SMOKE:
        smoke_job(job)
    else:
        JOBS[job][1](*args)
        if job in {"trial", "rounds", "target", "F"}:
            prov.verify()
    c.receipt(
        out / "finished.json",
        success=True,
        grant=grant,
        wall_s=time.monotonic() - start,
    )


if __name__ == "__main__":
    job, *args = sys.argv[1:]
    c.require(
        os.uname().nodename.split(".")[0] == "nash"
        and c.ROOT == Path(os.environ["ROOT"]),
        "wrong host or SHA",
    )
    if job == "clearance":
        print("smoke passed" if clearance() else "smoke cleared singles only")
        sys.exit(0)
    try:
        if job == "chain":
            chain()
            if not c.SMOKE:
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
