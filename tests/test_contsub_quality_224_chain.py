# SPDX-License-Identifier: MIT
"""Run #224's chain in a private tree with stand-ins for the host and oracles."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/results/contsub-quality-224"
pytestmark = pytest.mark.skipif(
    os.name == "nt"
    or not all(
        map(shutil.which, ("flock", "ionice", "timeout", "sha256sum", "/usr/bin/time"))
    ),
    reason="the chain runs on Linux",
)

# Only the chain's validation code runs in Python. No wheel, data or network.
TOOL = """#!/bin/bash
set -e
if [ "$1" = - ]; then exec "$TEST_PY" "$@"; fi
echo "$(basename "$0") $*" >> "$TEST/calls.txt"
case "$*" in *"$(cat "$TEST/fail")"*) exit 1 ;; esac
case "$*" in
  *" contsub "*)
    [ -s "$4" ]
    echo "$CHECK" > "$3/contsub.json"
    exit 0 ;;
  *"smoke.py score"*) result=$TRIAL ;;
  *"recipes.py score"*) result=$FINAL ;;
  *) result='{}' ;;
esac
while [ $# -gt 0 ]; do
  if [ "$1" = --out ]; then
    mkdir "$2"
    echo "$result" > "$2/result.json"
    touch "$2/stamp.fits"
    if [ "$result" = "$FINAL" ]; then exit "$FINAL_RC"; fi
  fi
  shift
done
"""
CASA = """#!/bin/bash
echo "casa $*" >> "$TEST/calls.txt"
case "$*" in *"$(cat "$TEST/fail")"*) mkdir -p "$4"; exit 1 ;; esac
if [ "$1" = - ]; then cp -r "$2" "$3"; else cp -r "$3" "$4"; fi
"""
CONTSUB = """#!/bin/bash
echo "contsub $*" >> "$TEST/calls.txt"
[ ! -e "$T/smoke/contsub-line.fits" ] || [ -e "$T/done/smoke" ] || exit 1
echo line > "${10}-line.fits"
"""
GIT = """#!/bin/bash
echo "$*" >> "$TEST/git.txt"
case "$*" in
  "-C $TEST/harness rev-parse HEAD") echo deadbeef ;;
  "-C $TEST/checkout fetch -q origin") [ -z "$FAIL_FETCH" ] ;;
  "-C $TEST/checkout rev-parse "*) printf '%040d\\n' 0 | tr 0 a ;;
  *) exit 99 ;;
esac
"""
LOCK = """#!/bin/bash
echo "$*" >> "$TEST/holds.txt"
while [ "$1" != -- ]; do shift; done
shift
exec "$@"
"""
SPEED = """
import hashlib, json, os, shutil
from pathlib import Path
T = Path(os.environ["SPEED_T"])

def need(gb):
    assert gb == 60
    if os.getenv("OVER_QUOTA"):
        raise SystemExit("over quota")

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def build(arm, commit):
    v = T / f"venv-{arm}"
    (v / "bin").mkdir(parents=True, exist_ok=True)
    for name in ("python", "snel", "gemclean"):
        shutil.copy(Path(os.environ["TEST"]) / "tool", v / "bin" / name)
    wheel = T / "wheel-C224-aaaaaaaa/dist/test.whl"
    so = v / "lib/python3.12/site-packages/snel/_core.so"
    for f in (wheel, so):
        f.parent.mkdir(parents=True)
        f.write_bytes(b"built")
    (v / "BUILD").write_text(json.dumps({
        "commit": "a" * 40, "arm": arm, "wheel": str(wheel),
        "wheel_sha256": sha(wheel), "so_sha256": sha(so),
    }))
"""


@pytest.fixture
def host(tmp_path):
    def write(name, text):
        path = tmp_path / name
        path.write_text(text, newline="\n")
        path.chmod(0o755)
        return str(path)

    for folder in ("harness", "checkout", "speed-main-vs-070", "cut.ms", "bin"):
        (tmp_path / folder).mkdir()
    shutil.copy(HERE / "chain.sh", tmp_path / "harness")
    write("speed-main-vs-070/speed.py", SPEED)
    write("harness/recipes.py", "def within(ratio): return abs(ratio - 1) <= 0.01\n")
    write("tool", TOOL)
    write("fail", "no such call")
    write("bin/git", GIT)
    (tmp_path / "cut.ms/table.dat").write_text("visibilities")
    env = {
        **os.environ,
        "TEST": str(tmp_path),
        "TEST_PY": sys.executable,
        "PATH": str(tmp_path / "bin") + os.pathsep + os.environ["PATH"],
        "C224_T": str(tmp_path / "T"),
        "C224_CUT": str(tmp_path / "cut.ms"),
        "C224_GIT": str(tmp_path / "checkout"),
        "C224_CONTSUB": write("image.sif", ""),
        "C224_CASAPY": write("casapy", CASA),
        "C224_APPTAINER": write("apptainer", CONTSUB),
        "C224_BUILDPY": sys.executable,
        "C224_LOCK": write("lock", LOCK),
        "CHECK": '{"passes": true, "rms_ratio": 1.0}',
        "TRIAL": '{"casa_over_snel": 1.0, "verdict": "null"}',
        "FINAL": '{"verdict": "null"}',
        "FINAL_RC": "0",
    }

    def run(commit="aaaaaaaa"):
        for log in ("calls.txt", "holds.txt", "git.txt"):
            (tmp_path / log).write_text("")
        proc = subprocess.run(
            ["bash", tmp_path / "harness/chain.sh", commit],
            env=env,
            cwd=tmp_path,
            check=False,
        )
        run.rc = proc.returncode
        done = tmp_path / "T/DONE"
        end = (
            done.read_text().splitlines()[-1].split(" ", 1)[1] if done.exists() else ""
        )
        assert (run.rc == 0) == end.startswith("CHAIN-DONE"), end
        return end, (tmp_path / "calls.txt").read_text()

    run.root, run.env, run.write = tmp_path, env, write
    return run


def test_git_is_isolated(host):
    assert Path(host.env["C224_GIT"]).is_relative_to(host.root)
    assert Path(shutil.which("git", path=host.env["PATH"])).is_relative_to(host.root)
    assert host()[0].startswith("CHAIN-DONE")
    assert (
        f"-C {host.root}/checkout fetch -q origin"
        in (host.root / "git.txt").read_text()
    )


def test_the_whole_chain(host):
    end, calls = host()
    assert end.startswith("CHAIN-DONE: run/score/result.json")
    order = ["smoke.py casa", "contsub exec", "smoke.py contsub", "smoke.py simulate",
             "smoke.py score", "hold-out", "gemclean -size 4096", "recipes.py real",
             "line subtract", "uvcontsub", "recipes.py casa", "contsub exec",
             "recipes.py contsub", "recipes.py simulate", "recipes.py score"]  # fmt: skip
    at = 0
    for want in order:
        at = calls.index(want, at)
    for arm in ("smoke", "run"):
        folder = host.root / "T" / arm
        assert (
            f"casa_ops.py uvcontsub {folder}/sub.ms {folder}/casa.ms.part 0:0~36;46~59;70~95"
            in calls
        )
        (oracle,) = (
            line
            for line in calls.splitlines()
            if line.startswith("contsub exec ") and f" --bind {folder} " in line
        )
        assert f"{host.root}/image.sif /venv/bin/python" in oracle
        assert oracle.endswith(
            f"contsub_seeded.py {folder}/selfcal/stamp.fits {folder}/contsub 3 4000 0"
        )
    big = calls[calls.index("gemclean -size 4096") :]
    assert f"real {host.root}/cut.ms --field 1 --model {host.root}/T/run/model" in big
    assert "smoke.py" not in big
    assert not list((host.root / "T").rglob("*.ms*"))
    assert (host.root / "cut.ms/table.dat").read_text() == "visibilities"
    assert (host.root / "holds.txt").read_text().startswith("--slots 16 --mem 24 ")
    end, calls = host()
    assert end.startswith("CHAIN-DONE")
    assert [c.split()[1].split("/")[-1] for c in calls.splitlines()] == ["recipes.py"]
    # Verification and rescoring both use small shared holds on restart.
    holds = (host.root / "holds.txt").read_text()
    assert holds.count("--slots 1 --mem 4 --") == 2


def test_both_scores_are_shared_jobs(host):
    assert host()[0].startswith("CHAIN-DONE")
    holds = (host.root / "holds.txt").read_text().splitlines()
    for script in ("smoke.py", "recipes.py"):
        (score,) = [line for line in holds if f"{script} score " in line]
        assert score.startswith("--slots 1 --mem ") and " -- timeout 21600 " in score


@pytest.mark.parametrize("call, at", [
    ("smoke.py casa", "smoke-casa"), ("-size 4096", "clean"),
    ("recipes.py real", "blind"), ("run/casa.ms.part", "copy-casa"),
    ("line subtract", "smoke-copy-sub"), ("recipes.py simulate", "simulation"),
    ("smoke.py score", "smoke-score"), ("recipes.py score", "score"),
])  # fmt: skip
def test_a_failure_stops_it_and_the_same_command_resumes(host, call, at):
    host.write("fail", call)
    end, calls = host()
    assert end.startswith(f"STOPPED at {at}")
    assert call in calls.splitlines()[-1]
    host.write("fail", "no such call")
    end, calls = host()
    assert end.startswith("CHAIN-DONE")
    assert at.startswith("smoke") or "smoke.py" not in calls
    assert not list((host.root / "T").rglob("*.ms*"))


def test_a_void_score_is_an_answer_and_a_changed_input_is_not(host):
    host.env.update(FINAL='{"verdict": "void: a check failed"}', FINAL_RC="2")
    assert host()[0].startswith("CHAIN-DONE")
    assert host("bbbbbbbb")[0].startswith("STOPPED at start")
    (host.root / "cut.ms/table.dat").write_text("other")
    end, calls = host()
    assert end == "STOPPED at start: the cut has changed since the first start"
    assert not calls


def test_refuses_unclaimed_output_before_writing_anything(host):
    root = host.root / "T"
    files = [
        "smoke/blind.ms/keep",
        "smoke/casa.ms.part/keep",
        "smoke/contsub-line.fits",
    ]
    for name in files:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b"keep")
    end, calls = host()
    assert host.rc != 0 and not end and not calls
    assert sorted(p for p in root.rglob("*") if p.is_file()) == sorted(
        root / n for n in files
    )
    assert all((root / name).read_bytes() == b"keep" for name in files)


@pytest.mark.parametrize(
    "name", ["casa.ms.part/keep", "contsub-line.fits", "blind.ms/keep", "sub.ms.owner"]
)
def test_restart_does_not_take_over_foreign_outputs(host, name):
    host.write("fail", "smoke.py real")
    assert host()[0].startswith("STOPPED at smoke-blind")
    path = host.root / "T/smoke" / name
    if name.startswith("blind.ms"):
        path.parent.rename(host.root / "original")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"keep")
    host.write("fail", "no such call")
    assert host()[0].startswith("STOPPED")
    assert path.read_bytes() == b"keep"


@pytest.mark.parametrize("key, value", [
    ("CHECK", '{"passes": null, "rms_ratio": NaN}'),
    ("CHECK", '{"passes": true}'),
    ("CHECK", '{"rms_ratio": 1.0}'),
    ("CHECK", '{"passes": false, "rms_ratio": 1.0}'),
    ("CHECK", '{"passes": true, "rms_ratio": NaN}'),
    ("TRIAL", '{"verdict": "undecided: a figure is missing"}'),
    ("TRIAL", '{"casa_over_snel": NaN, "verdict": "undecided: a figure is missing"}'),
    ("TRIAL", '{"casa_over_snel": 1.02}'),
])  # fmt: skip
def test_zero_exit_is_insufficient_for_the_trial(host, key, value):
    host.env[key] = value
    end, calls = host()
    assert "smoke.py score" in calls
    assert end.startswith("STOPPED at smoke-score")
    assert not (host.root / "T/done/smoke").exists()
    assert "-size 4096" not in calls


def test_failed_find_never_records_an_empty_digest(host):
    host.write("bin/find", "#!/bin/bash\nexit 1\n")
    end, calls = host()
    assert end.startswith("STOPPED at start") and not calls
    assert not (host.root / "T/cut.sha256").exists()
    (host.root / "cut.ms/table.dat").write_text("other")
    assert host()[0].startswith("STOPPED at start")


def test_failed_fetch_stops_before_build(host):
    host.env["FAIL_FETCH"] = "1"
    end, calls = host()
    assert end.startswith("STOPPED at start") and not calls
    assert not (host.root / "holds.txt").read_text()


def test_failed_drop_stops_without_logging_success(host):
    host.write(
        "bin/rm",
        '#!/bin/bash\ncase "$*" in *blind.ms) exit 1 ;; esac\nexec /bin/rm "$@"\n',
    )
    end, calls = host()
    assert end.startswith("STOPPED at drop")
    assert (host.root / "T/smoke/blind.ms").is_dir()
    assert "deleted" not in (host.root / "T/chain.log").read_text()
    assert "smoke.py real" in calls and "smoke.py casa" not in calls


@pytest.mark.parametrize("broken", ["quota", "wheel", "extension", "receipt", "python"])
def test_restart_rechecks_the_build_and_quota(host, broken):
    host.write("fail", "hold-out")
    assert host()[0].startswith("STOPPED at smoke-copy-blind")
    root = host.root / "T"
    venv = root / "venv-C224"
    if broken == "quota":
        host.env["OVER_QUOTA"] = "1"
    elif broken == "wheel":
        (root / "wheel-C224-aaaaaaaa/dist/test.whl").write_bytes(b"changed")
    elif broken == "extension":
        (venv / "lib/python3.12/site-packages/snel/_core.so").write_bytes(b"changed")
    elif broken == "receipt":
        receipt = venv / "BUILD"
        receipt.write_text(
            json.dumps({**json.loads(receipt.read_text()), "commit": "b" * 40})
        )
    else:
        (venv / "bin/python").unlink()
    host.write("fail", "no such call")
    end, calls = host()
    assert end.startswith("STOPPED at build") and not calls
