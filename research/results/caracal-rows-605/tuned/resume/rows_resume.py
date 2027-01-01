# SPDX-License-Identifier: MIT
"""Book rows C, K, U, target and F in the tuned root after C's refusal on 2027-01-01.

The chain stopped when rows605.py's preflight refused C (9,084 GB used + 450 GB over its
9,500 GB guard). Nothing of C was made. This file lives outside the harness fingerprint
(provenance.harness() reads tuned/*.py|sh and the tree above tuned/, never tuned/resume/),
so the harness stays byte-identical. It only books jobs: every job still runs driver.py
under heavy_lock and checks the pinned harness itself. It renames, never deletes.

    rows_resume.py check   every precondition, changes nothing
    rows_resume.py run     the same checks, then the renames and the five bookings
"""

import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

TUNED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TUNED))

import campaign as c  # noqa: E402
import driver  # noqa: E402
import provenance as prov  # noqa: E402

ROWS = ("C", "K", "U", "target", "F")
HOLDS = c.ROOT / "holds"
MOVES = {
    c.ROOT / "DONE": c.ROOT / "DONE-chain-1",
    c.ROOT / "failure.json": c.ROOT / "failure-C-refused-1.json",
    HOLDS / "C": HOLDS / "C-refused-1",
}


def checks():
    c.require(not os.environ.get("RANG_HEAVY_LOCK_HELD"), "nested coordinator")
    c.require(
        not c.SMOKE
        and os.uname().nodename.split(".")[0] == "nash"
        and c.ROOT == Path(os.environ["ROOT"])
        and not c.ROOT.is_symlink(),
        "wrong host or root",
    )
    start = c.load(c.ROOT / "start.json")
    c.require(prov.harness() == start["harness"], "harness differs from the chain's")
    c.require(driver.clearance() is True, "no full smoke clearance")
    c.require(
        c.load(c.ROOT / "freeze.json")["digest"] == c.sha(c.SEARCH / "frozen.json"),
        "search freeze changed",
    )
    for job in ("rounds", "score"):
        c.require(
            c.load(HOLDS / job / "finished.json")["success"] is True, f"{job} unfinished"
        )
    done = c.load(c.ROOT / "DONE")
    c.require(done["job"] == "chain" and done["rc"] == 1, "chain marker is not the stop")
    fail = c.load(c.ROOT / "failure.json")
    c.require(
        fail["job"] == "C" and fail["rc"] == 1 and "preflight" in fail["error"],
        "failure is not C's preflight refusal",
    )
    c.require(c.load(HOLDS / "C/end.json")["rc"] == 1, "C hold did not end refused")
    c.require(
        re.search(
            r"^\d+ GB \+ 450 GB is over 9500 GB$",
            (HOLDS / "C/hold.log").read_text(errors="replace"),
            re.MULTILINE,
        ),
        "C's refusal is not the quota guard",
    )
    made = {p.name for p in c.ROWS.iterdir()}
    c.require(
        made <= {"S", "cfg", "build.json", "result.json", "reservation.json"},
        f"unexpected row products {sorted(made)}",
    )
    c.require(not (HOLDS / "C/finished.json").exists(), "C finished")
    for job in ROWS[1:]:
        c.require(not (HOLDS / job).exists(), f"{job} already booked")
    for p in ("K", "R", "post"):
        c.require(not (c.ROWS / p).exists(), f"C left {c.ROWS / p}")
    for src, dst in MOVES.items():
        c.require(src.exists() and not dst.exists(), f"cannot move {src}")
    c.require(not (c.ROOT / "resume.lock").exists(), "a resume already started")


def used_gib():
    """rows605.py's own reading (used_gb), for its 9,500 GB guard on C."""
    text = subprocess.run(["quota", "-w"], capture_output=True, text=True, check=False)
    for line in text.stdout.splitlines():
        if line.startswith("/"):
            return int(line.split()[1].rstrip("*")) // 1048576
    raise ValueError("no quota line")


def run(moved):
    guard = c.ROOT / "bin/cp"
    c.require(
        guard.is_file()
        and not guard.is_symlink()
        and os.access(guard, os.X_OK)
        and c.sha(guard) == c.sha(TUNED / "quota.sh"),
        "the chain's cp guard changed",
    )
    os.environ["PATH"] = str(guard.parent) + os.pathsep + os.environ["PATH"]
    driver.capacity()
    for job in ROWS:
        driver.capacity(driver.request(job)["mem"])
    c.quota(60)
    used = used_gib()
    c.require(used + 450 <= 9500, f"{used} GB + 450 GB is over rows605.py's 9500 GB")
    # One resume only, taken after the checks that can pass later and before any rename.
    os.close(os.open(c.ROOT / "resume.lock", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    for src, dst in MOVES.items():
        src.rename(dst)
        moved[str(src)] = str(dst)
    c.receipt(
        c.ROOT / "resume.json",
        reason="rows605.py preflight refused C at 9,084 GB used (guard 9,500 GB)",
        moved=moved,
        rows=ROWS,
        harness=c.digest(prov.harness()),
        script=c.sha(Path(__file__)),
        started=time.strftime("%FT%T%z"),
    )
    for job in ROWS:
        driver.book(job)


if __name__ == "__main__":
    (mode,) = sys.argv[1:]
    c.require(mode in ("check", "run"), "usage: rows_resume.py check|run")
    checks()  # a refusal here leaves the stop's own DONE in place
    if mode == "check":
        print("resume checks pass")
        sys.exit(0)
    moved = {}
    try:
        run(moved)
        c.receipt(c.ROOT / "DONE", rc=0, resumed=True, tag_rule=c.TAG_RULE)
        print("CHAIN-END", c.IDENTITY)
    except BaseException as exc:
        # DONE only once the stop's own DONE is archived; a partial rename is
        # recorded for recovery by hand, nothing is rolled back.
        archived = str(c.ROOT / "DONE") in moved
        c.receipt(
            c.ROOT / ("DONE" if archived else "resume-failure.json"),
            job="rows-resume",
            moved=moved,
            rc=1,
            error=repr(exc),
            traceback=traceback.format_exc(),
        )
        raise
