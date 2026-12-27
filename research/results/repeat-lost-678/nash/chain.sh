#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# #678, steps 1-3 as in amendment 4. No step 4 even if count says "tested".
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dry=0
if [[ ${1:-} == --dry-run ]]; then dry=1; shift; fi
root=${1:?usage: bash chain.sh ROOT [--dry-run] [rules from README.md]}
root=${root%/}
shift
if [[ ${1:-} == --dry-run ]]; then dry=1; shift; fi
rules=("$@")
commit=3ad97fdc568539d7c44698ad51437066ea6a43b8  # one build for everything, amendment 4
lock=(python3 "$HOME/Github/rang/tools/heavy_lock.py" run)
export LC_ALL=C UV_INDEX_URL=https://pypi.org/simple PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH UV_EXTRA_INDEX_URL UV_INDEX

# The builder is the same one used by e637. Check a reused source tree before building.
build='import subprocess, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import speed
commit = sys.argv[2]
src = Path.home() / "Worktrees/rang" / ("speed-src-" + commit[:8])
if src.exists():
    def git(*args):
        return subprocess.check_output(["git", "-C", src, *args], text=True).strip()
    if git("rev-parse", "HEAD") != commit or git("status", "--porcelain"):
        sys.exit(f"unexpected build source {src}")
speed.build("RL", commit)'

if (( dry )); then
    echo 'quota -s -w'
    echo "# write the build $commit and the harness's HEAD to $root/commits.json"
else
    [[ $root =~ ^/home/gijs/rang-data/outputs/[0-9]{8}-rl678$ ]] ||
        { echo "unsafe run root: $root" >&2; exit 2; }
    quota=$(quota -s -w)
    printf '%s\n' "$quota" | python3 -I -B -c '
import sys
sys.path.insert(0, sys.argv[1])
from plan import GROWTH, RULES, check_quota
check_quota(sys.stdin.read(), GROWTH["start"])
import argparse
p = argparse.ArgumentParser(description="Decisions in README.md")
for name, choices in RULES.items():
    p.add_argument("--" + name, choices=choices, required=True)
p.parse_args(sys.argv[2:])' "$here" "${rules[@]}"
    harness=$(git -C "$here" rev-parse --verify HEAD)
    mkdir "$root"  # never reuse a run or clobber a receipt
    printf '{"build":"%s","harness":"%s"}\n' "$commit" "$harness" > "$root/commits.json"
    printf '%s\n' "$quota" > "$root/quota.txt"
    exec >> "$root/chain.log" 2>&1
fi

step() {
    local slots=$1 mem=$2
    shift 2
    local cmd=("${lock[@]}" --slots "$slots" --mem "$mem" -- nice -n 19 ionice -c3 "$@")
    printf '%q ' "${cmd[@]}"
    printf '\n'
    if (( ! dry )); then "${cmd[@]}"; fi
}

plan() {
    local slots=$1 mem=$2
    shift 2
    step "$slots" "$mem" "$root/venv-RL/bin/python" -I "$here/plan.py" --root "$root" "${rules[@]}" "$@"
    if (( dry )); then
        # Git Bash would translate a preview of /home/gijs/... to a Windows path.
        MSYS2_ARG_CONV_EXCL="--root=" "${PYTHON:-python3}" -B "$here/plan.py" --dry-run --root="$root" "${rules[@]}" "$@"
    fi
}

step 16 24 env SPEED_T="$root" python3 -I -B -c "$build" "$here/../../speed-main-vs-070" "$commit"
plan 16 56 selfcal-uhf
plan 4 8 cuts uhf
plan 16 16 b-ref uhf
plan 16 16 b-off uhf
plan 1 1 delete-large uhf
# b-off writes stopped.json when too few cuts are left for B to be tested.
if [[ ! -e $root/stopped.json ]]; then
    plan 16 120 selfcal-l
    plan 4 8 cuts l
    plan 16 16 b-ref l
    plan 16 16 b-off l
fi
plan 2 4 count
plan 1 1 clean-up
