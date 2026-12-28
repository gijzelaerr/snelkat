# SPDX-License-Identifier: MIT
"""research/results/contsub-quality-224/chain.sh with stand-ins for every program
it starts: the order, the stop at a failure, the restart, and what it deletes."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/results/contsub-quality-224"
pytestmark = pytest.mark.skipif(
    os.name == "nt"
    or not all(map(shutil.which, ("ionice", "timeout", "sha256sum", "/usr/bin/time"))),
    reason="the chain runs on Linux",
)

# A wheel's python and commands: each call is one line in calls.txt.
TOOL = """#!/bin/bash
echo "$(basename "$0") $*" >> "$TEST/calls.txt"
case "$*" in *"$(cat "$TEST/fail")"*) exit "${RC:-1}" ;; esac
while [ $# -gt 0 ]; do
  case $1 in
    contsub) echo '{"passes": true}' > "$2/contsub.json" ;;
    --out) mkdir "$2" && echo '{}' > "$2/result.json" && touch "$2/stamp.fits" ;;
  esac
  shift
done
"""
CASA = """#!/bin/bash
echo "casa $*" >> "$TEST/calls.txt"
case "$*" in *"$(cat "$TEST/fail")"*) mkdir -p "$3"; exit 1 ;; esac
if [ "$1" = - ]; then cp -r "$2" "$3"; else cp -r "$3" "$4"; fi
"""
CONTSUB = """#!/bin/bash
echo "contsub $*" >> "$TEST/calls.txt"
[ ! -e "$T/smoke/contsub-line.fits" ] || [ -e "$T/done/smoke" ] || exit 1
touch "${10}-line.fits"
"""


@pytest.fixture
def host(tmp_path):
    def write(name, text):
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
        return str(tmp_path / name)

    lock = 'while [ "$1" != -- ]; do shift; done; shift; exec "$@"\n'
    build = 'mkdir -p "$SPEED_T/venv-C224/bin"\nfor n in python snel gemclean; do '
    build += 'cp "$TEST/tool" "$SPEED_T/venv-C224/bin/$n"; done\n'
    write("tool", TOOL)
    write("fail", "no such call")
    (tmp_path / "cut.ms").mkdir()
    (tmp_path / "cut.ms/table.dat").write_text("visibilities")
    env = {
        **os.environ, "TEST": str(tmp_path), "C224_T": str(tmp_path / "T"),
        "C224_CUT": str(tmp_path / "cut.ms"), "C224_GIT": str(HERE),
        "C224_CONTSUB": write("image.sif", ""), "C224_CASAPY": write("casapy", CASA),
        "C224_APPTAINER": write("apptainer", CONTSUB),
        "C224_BUILDPY": write("buildpy", "#!/bin/bash\n" + build),
        "C224_LOCK": write("lock", "#!/bin/bash\n" + lock),
    }  # fmt: skip

    def run(commit="aaaaaaaa"):
        (tmp_path / "calls.txt").write_text("")
        subprocess.run(["bash", HERE / "chain.sh", commit], env=env, check=False)
        done = (tmp_path / "T/DONE").read_text().splitlines()[-1]
        return done.split(" ", 1)[1], (tmp_path / "calls.txt").read_text()

    run.root, run.env = tmp_path, env
    return run


def test_the_whole_chain(host):
    end, calls = host()
    assert end.startswith("CHAIN-DONE: run/score/result.json")
    order = ["smoke.py score", "hold-out", "gemclean -size 4096", "recipes.py real",
             "line subtract", "uvcontsub", "recipes.py casa", "contsub exec",
             "recipes.py contsub", "recipes.py simulate", "recipes.py score"]  # fmt: skip
    at = 0
    for want in order:
        at = calls.index(want, at)
    big = calls[calls.index("gemclean -size 4096") :]
    assert f"real {host.root}/cut.ms --field 1 --model {host.root}/T/run/model" in big
    assert "smoke.py" not in big
    # its own copies are gone, the cut is as it was
    assert not list((host.root / "T").rglob("*.ms*"))
    assert (host.root / "cut.ms/table.dat").read_text() == "visibilities"
    # once more: nothing but the score runs again
    end, calls = host()
    assert end.startswith("CHAIN-DONE")
    assert [c.split()[1].split("/")[-1] for c in calls.splitlines()] == ["recipes.py"]


@pytest.mark.parametrize("call, at", [
    ("smoke.py casa", "smoke-casa"), ("gemclean -size 4096", None),
    ("recipes.py real", "blind"), ("run/casa.ms.part", "copy-casa"),
    ("line subtract", "smoke-copy-sub"), ("recipes.py simulate", "simulation"),
    ("smoke.py score", "smoke-score"), ("recipes.py score", "score"),
])  # fmt: skip
def test_a_failure_stops_it_and_the_same_command_resumes(host, call, at):
    if at is None:
        call, at = "-size 4096", "clean"
    (host.root / "fail").write_text(call)
    end, calls = host()
    assert end.startswith(f"STOPPED at {at}")
    assert call in calls.splitlines()[-1]
    (host.root / "fail").write_text("no such call")
    end, calls = host()
    assert end.startswith("CHAIN-DONE")
    assert at.startswith("smoke") or "smoke.py" not in calls
    assert not list((host.root / "T").rglob("*.ms*"))


def test_a_void_score_is_an_answer_and_a_changed_input_is_not(host):
    (host.root / "tool").write_text(
        TOOL.replace("shift\ndone\n", "shift\ndone\n[ $voided ] && exit 2\nexit 0\n")
        .replace('case "$*" in', 'case "$*" in *"recipes.py score"*) voided=1 ;; esac\ncase "$*" in', 1)
    )  # fmt: skip
    assert host()[0].startswith("CHAIN-DONE")
    assert host("bbbbbbbb")[0].startswith("STOPPED at start")
    (host.root / "cut.ms/table.dat").write_text("other")
    end, calls = host()
    assert end == "STOPPED at start: the cut has changed since the first start"
    assert not calls
