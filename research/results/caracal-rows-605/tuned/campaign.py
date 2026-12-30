# SPDX-License-Identifier: MIT
"""Paths, quota reservations, provenance and the common Linux sampler."""

import hashlib
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1]
H = RES / "caracal-compare-430"
S65 = RES / "selfcal-caracal-65"
CO = RES / "cubical-oracle"
FAIR = H / "R0s/fair"
sys.path[:0] = list(map(str, [H, H / "R0s/kt-fair", FAIR, S65]))
import fair
import kfair
import measure

SHA = "5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b"
IDENTITY = {"main_sha": SHA, "declared_version": "0.7.0"}
O = Path.home() / "rang-data/outputs"
CAMPAIGN = O / "20261230-caracal-tuned"
SMOKE_ROOT = CAMPAIGN / f"smoke-{SHA}"
SMOKE = os.environ.get("TUNED_MODE") == "smoke"
ROOT = SMOKE_ROOT if SMOKE else CAMPAIGN / SHA
SMOKE_MS = SMOKE_ROOT / "S0/K/target-flagged.ms"
G7 = O / "20261230-r0s-080"
A = G7 / "venv-A"
K = O.parent / "oracles/caracal-1.2.2"
U = ROOT / "caracal-1717"
WSC = "stimela_wsclean_1.8.0.sif"
CUB = "stimela_cubical_1.7.8-dev.sif"
Q38 = O.parent / "oracles/wsclean-native-nash-3.8/rang-wsclean-native-nash_3.8.sif"
SIF_SHA = "37924c2608873120824c7a7e74403d76ab5caa7608eaea4b19f045182fee7877"
PRISTINE = fair.T / "K/target-flagged.ms"
PY = os.environ["PY"]
BPY = os.environ["BPY"]
CPU = list(range(0, 36, 2))
# Register this campaign's masks for #430's stage and preread helpers too.
NODE0 = ["numactl", "--physcpubind=" + ",".join(map(str, CPU))]
fair.MASK["node0"] = [*NODE0, "--membind=0"]
fair.MASK["k0"] = [*NODE0, "--preferred=0"]
PEAK_GB = 352
PAPER = ROOT / "r0s"
ROWS = ROOT / "rows605"
SEARCH = ROOT / "search"
TAG_RULE = "Measured SHA only. Before attribution archive git diff against v0.8.0 and review G7 §11.1."
sha = fair.sha
cab_times = kfair.cabs


def require(condition, reason):
    if not condition:
        raise ValueError(str(reason))


def guard(condition, reason):
    """Campaign-wide stop, even in a conditional probe or a rejectable trial."""
    if not condition:
        raise RuntimeError(str(reason))


def read(path):
    return json.loads(path.read_text())


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(json.dumps(data, indent=1, allow_nan=False, default=str) + "\n")
    tmp.replace(path)


def receipt(path, /, **data):
    require(all(data.get(k, v) == v for k, v in IDENTITY.items()), path)
    atomic(path, {**data, **IDENTITY})


def load(path):
    value = read(path)
    require(all(value[k] == v for k, v in IDENTITY.items()), f"mixed receipt {path}")
    return value


def event(**data):
    with (ROOT / "events.jsonl").open("a") as f:
        print(
            json.dumps({**data, **IDENTITY, "epoch": time.time()}, default=str), file=f
        )


def digest(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, default=str).encode()
    ).hexdigest()


def output(*cmd):
    return subprocess.check_output(cmd, text=True).strip()


def quota(gb):
    guard(not (ROOT / "quota-stop").exists(), "a nested copy failed its quota check")
    result = subprocess.run(["bash", HERE / "quota.sh", str(gb)], check=False)
    guard(result.returncode == 0, "quota unavailable or over cap")


def budget(path, gb):
    """Used + remaining growth. A new phase counts everything retained so far."""
    path.mkdir(parents=True, exist_ok=True)
    os.environ.pop("BUDGET_DIR", None)
    quota(gb)
    start = int(output("du", "-sk", path).split()[0])
    os.environ.update(BUDGET_DIR=str(path), BUDGET_END=str(start + gb * 1048576))
    event(reservation_g=gb, scope=path, initial_kib=start)
    receipt(path / "reservation.json", end_kib=start + gb * 1048576, scope=path)


def continue_budget(path):
    reservation = load(path / "reservation.json")
    require(reservation["scope"] == str(path), "wrong quota reservation")
    os.environ.update(BUDGET_DIR=str(path), BUDGET_END=str(reservation["end_kib"]))
    quota(1)


def real(path):
    require(
        path.is_dir()
        and not path.is_symlink()
        and not any(p.is_symlink() for p in path.rglob("*")),
        f"missing or linked input {path}",
    )
    return path


def copy(source, target):
    require(not target.exists() and not target.is_symlink(), target)
    if source.is_dir():
        real(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    quota(1)
    subprocess.run(["cp", "-a", source, target], check=True)


def discard(*paths):
    import shutil

    for p in paths:
        require(
            p.name.endswith((".ms", ".ms.flagversions"))
            and ROOT.resolve() in p.resolve().parents
            and not p.is_symlink(),
            p,
        )
        if p.exists():
            shutil.rmtree(p)
            event(removed=p)


def drop_ms(ms):
    discard(ms, Path(str(ms) + ".flagversions"))


def binding(arm):
    return fair.MASK["node0" if arm in ("A", "Q") else "k0"]


def log_step(cmd, env, started, rc, log):
    cost = {} if SMOKE else {"wall_s": time.monotonic() - started}
    event(argv=cmd, env=env, rc=rc, log=log, **cost)


def run(*cmd, env=None, log=None, allowed=(0,), room=1):
    # Callers pass counts as ints (scoring.py: 120, 64); Popen takes only str or paths.
    cmd = tuple(
        str(x) if isinstance(x, int) and not isinstance(x, bool) else x for x in cmd
    )
    quota(room)
    start = time.monotonic()
    print(time.strftime("%FT%T%z"), *cmd, flush=True)
    stream = log.open("w") if log else None
    try:
        p = subprocess.Popen(
            cmd,
            cwd=ROOT,
            env={**os.environ, **(env or {})},
            stdout=stream,
            stderr=None if log and log.suffix == ".json" else subprocess.STDOUT,
            start_new_session=True,
        )
        limit = int(os.environ["TUNED_MEM_GB"])
        peak = 0
        try:
            while p.poll() is None:
                try:
                    p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    rss, _ = measure.sample(p.pid)
                    peak = max(peak, rss)
                    guard(peak <= limit * 1e9, f"{cmd} over {limit} GB")
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
            event(command=cmd, peak_rss_bytes=peak, limit_gb=limit, rc=p.returncode)
        log_step(cmd, env, start, p.returncode, log)
        guard(not (ROOT / "quota-stop").exists(), "copy rejected by quota")
        if p.returncode not in allowed:
            raise subprocess.CalledProcessError(p.returncode, cmd)
        return p.returncode
    finally:
        if stream:
            stream.close()


@contextmanager
def scratch(enabled):
    if not enabled:
        yield None
        return
    require(
        output("findmnt", "-no", "FSTYPE", "-T", "/dev/shm") == "tmpfs",
        "T4 needs tmpfs",
    )
    require(free_shm() >= 48e9, "T4 needs 48 GB free")
    if SMOKE:
        # WSClean owns its temporary files. Never recursively clean outside
        # the smoke root, including on a failed or interrupted invocation.
        d = Path(tempfile.mkdtemp(prefix="tuned-smoke-", dir="/dev/shm"))
        event(smoke_tmpfs=d)
        require(not any(d.iterdir()), "T4 scratch not empty")
        yield d
        return
    with tempfile.TemporaryDirectory(prefix="tuned-", dir="/dev/shm") as name:
        d = Path(name)
        require(not any(d.iterdir()), "T4 scratch not empty")
        yield d


def free_shm():
    s = os.statvfs("/dev/shm")
    return s.f_bavail * s.f_frsize


def scratch_bytes(path):
    # §11's tune.du maps both failure and a successful empty tmpfs to 0.
    result = subprocess.run(
        ["du", "-sb", path], capture_output=True, text=True, check=False
    )
    require(result.returncode == 0, f"cannot sample T4 directory: {result.stderr}")
    return int(result.stdout.split()[0])


def node_rows(stream):
    for i in (0, 1):
        vals = {}
        for line in (
            Path(f"/sys/devices/system/node/node{i}/meminfo").read_text().splitlines()
        ):
            fields = line.split()
            vals[fields[2].rstrip(":")] = int(fields[3]) // 1024
        print(
            time.time(),
            i,
            *(vals[k] for k in ("MemFree", "AnonPages", "Shmem", "FilePages")),
            sep="\t",
            file=stream,
            flush=True,
        )


def cubical_tasks(processes, pid, fields, argv, affinity):
    """Keep the last cumulative counters and mask changes, including exited threads."""
    parent = int(fields[1])
    if (
        pid not in processes
        and parent not in processes
        and not any("gocubical" in a for a in argv[:2])
    ):
        return
    p = processes.setdefault(pid, {"ppid": parent, "argv": argv, "tasks": {}})
    p.update(affinity=affinity, cpu_ticks=int(fields[11]) + int(fields[12]))
    try:
        tasks = list(Path(f"/proc/{pid}/task").iterdir())
    except OSError:
        return
    for task in tasks:
        try:
            status = (task / "status").read_text(errors="replace")
            mask = status.split("Cpus_allowed_list:", 1)[1].split()[0]
            stat = (task / "stat").read_bytes().rsplit(b")", 1)[1].split()
            ticks = int(stat[11]) + int(stat[12])
        except (OSError, IndexError, ValueError):
            continue  # A disappearing task must not fail the smoke.
        thread = p["tasks"].setdefault(task.name, {"Cpus_allowed_list": []})
        thread["cpu_ticks"] = ticks
        masks = thread["Cpus_allowed_list"]
        if not masks or masks[-1] != mask:
            masks.append(mask)


def sample(directory, cmd, env, limit, *, arm=None, tmp=None, allow_failure=False):
    """#65 process-group counter, plus live limits, per-node samples and exec evidence."""
    quota(1)
    directory.mkdir(parents=True, exist_ok=True)
    cmd = list(map(str, cmd))
    if arm:
        cmd = [*binding(arm), *cmd]
    event(start=directory, argv=cmd, env=env, limit_gb=limit)
    rec = {
        "command": cmd,
        "env": env,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": os.uname().nodename,
        "limit_gb": limit,
        "threads": {
            k: os.environ[k]
            for k in (
                "RAYON_NUM_THREADS",
                "OMP_NUM_THREADS",
                "OPENBLAS_NUM_THREADS",
                "MKL_NUM_THREADS",
                "NUMBA_NUM_THREADS",
            )
        },
        "mounts": output("findmnt", "-T", ROOT),
        "numa": output("numactl", "--hardware"),
        "samples": [],
        "execs": [],
        "start_epoch": time.time(),
    }
    seen = {}
    execs = set()
    if SMOKE and arm in ("K", "U"):
        rec["cubical"] = {"ticks_per_second": measure.TICK, "processes": {}}
    baseline = scratch_bytes(tmp) if tmp else 0
    peak = tmp_peak = 0
    if not SMOKE:
        last_busy, last_total = measure.host_busy()
    last_cpu = 0
    t0 = last = time.monotonic()
    rc = None
    next_node = next_tmp = 0
    tmp_bytes = 0
    with (
        (directory / "node-memory.tsv").open("w") as nodes,
        (directory / "command.log").open("w") as log,
    ):
        print("epoch\tnode\tMemFree\tAnonPages\tShmem\tFilePages", file=nodes)
        proc = subprocess.Popen(
            cmd,
            cwd=directory,
            env={**os.environ, **env},
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            while rc is None:
                time.sleep(1)
                rc = proc.poll()
                now = time.monotonic()
                if now >= next_node:
                    node_rows(nodes)
                    next_node = now + 10
                if tmp and now >= next_tmp:
                    tmp_bytes = scratch_bytes(tmp)
                    tmp_peak = max(tmp_peak, tmp_bytes)
                    next_tmp = now + 2
                    guard(tmp_bytes <= 48e9, "T4 exceeded 48 GB")
                rss, _ = measure.sample(proc.pid)
                peak = max(peak, rss)
                for pid, fields in measure.group_pids(proc.pid):
                    if not SMOKE:
                        seen[pid] = int(fields[11]) + int(fields[12])
                    try:
                        argv = (
                            Path(f"/proc/{pid}/cmdline")
                            .read_bytes()
                            .decode(errors="replace")
                            .strip("\0")
                            .split("\0")
                        )
                        affinity = sorted(os.sched_getaffinity(pid))
                    except (FileNotFoundError, ProcessLookupError, PermissionError):
                        continue
                    if "cubical" in rec:
                        cubical_tasks(
                            rec["cubical"]["processes"], pid, fields, argv, affinity
                        )
                    if arm:
                        guard(
                            set(affinity) <= set(CPU),
                            f"escaped CPU allocation {pid} {affinity}",
                        )
                        if pid == proc.pid:
                            guard(affinity == CPU, "wrong CPU allocation")
                            rec["affinity"] = affinity
                    if tmp and any("gocubical" in word for word in argv[:2]):
                        require(
                            not any(tmp.iterdir()),
                            "WSClean scratch remains during solve",
                        )
                    if (pid, argv[0]) not in execs and any(
                        x in " ".join(argv[:2])
                        for x in (
                            "apptainer",
                            "singularity",
                            "wsclean",
                            "gocubical",
                            "snel",
                            "caracal",
                        )
                    ):
                        binary = None
                        if Path(argv[0]).name == "wsclean":
                            try:
                                binary = sha(f"/proc/{pid}/exe")
                            except FileNotFoundError:
                                continue
                        execs.add((pid, argv[0]))
                        rec["execs"].append(
                            {
                                "pid": pid,
                                "binary": binary,
                                "argv": argv,
                                "affinity": affinity,
                                "epoch": time.time(),
                            }
                        )
                guard(rss + tmp_bytes <= limit * 1e9, f"over {limit} GB")
                if SMOKE:
                    continue
                busy, total = measure.host_busy()
                cpu = sum(seen.values())
                own = (cpu - last_cpu) / measure.TICK / (now - last)
                host = (busy - last_busy) * os.cpu_count() / max(1, total - last_total)
                rec["samples"].append([now - t0, rss, host, own, tmp_bytes])
                last_busy, last_total, last_cpu, last = busy, total, cpu, now
        except BaseException as exc:
            rec["error"] = repr(exc)
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
            rc = proc.wait()
            raise
        finally:
            rec["rc"] = rc
            if "cubical" in rec and (rc or "error" in rec):
                receipt(directory / "evidence.json", **rec)
            if not SMOKE:
                wall = time.monotonic() - t0
                others = sorted(max(0, h - o) for _, _, h, o, _ in rec["samples"])
                rec.update(
                    wall_s=wall,
                    cpu_s=sum(seen.values()) / measure.TICK,
                    peak_rss_gb=peak / 1e9,
                    tmpfs_gb=tmp_peak / 1e9,
                    peak_gb=(peak + tmp_peak) / 1e9,
                    neighbour_mean=sum(others) / len(others) if others else None,
                    neighbour_p95=others[int(0.95 * (len(others) - 1))]
                    if others
                    else None,
                )
                receipt(directory / "measure.json", **rec)
            if tmp:
                receipt(
                    directory / "tmpfs.json",
                    directory=tmp,
                    baseline_bytes=baseline,
                    peak_bytes=tmp_peak,
                    interval_s=2,
                )
            log_step(cmd, env, t0, rc, log.name)
    guard(not (ROOT / "quota-stop").exists(), "copy rejected by quota")
    require(rc == 0 or allow_failure, f"{directory} rc={rc}")
    if not rc:
        require(
            SMOKE
            or all(
                math.isfinite(rec[k]) and rec[k] > 0
                for k in ("wall_s", "peak_gb", "cpu_s")
            ),
            "missing measurement",
        )
        require(not arm or rec.get("affinity") == CPU, "missing affinity")
        require(not tmp or tmp_peak > baseline, "no T4 files observed")
    return rec
