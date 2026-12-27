#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# #678, amendment 1 steps 1-3. No step 4 even if count says "tested".
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dry=0
if [[ ${1:-} == --dry-run ]]; then dry=1; shift; fi
root=${1:?usage: bash chain.sh ROOT [--dry-run] [rules from README.md]}
root=${root%/}
shift
if [[ ${1:-} == --dry-run ]]; then dry=1; shift; fi
rules=("$@")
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
    commit='<checked-out-HEAD>'
    echo 'quota -s -w'
    echo "# read git rev-parse HEAD and write $root/commits.json"
else
    [[ $root =~ ^/home/gijs/rang-data/outputs/[0-9]{8}-rl678$ ]] ||
        { echo "unsafe run root: $root" >&2; exit 2; }
    quota=$(quota -s -w)
    printf '%s\n' "$quota" | python3 -I -B -c '
import sys
sys.path.insert(0, sys.argv[1])
from plan import RULES, check_quota
check_quota(sys.stdin.read())
import argparse
p = argparse.ArgumentParser(description="Decisions in README.md")
for name, choices in RULES.items():
    p.add_argument("--" + name, choices=choices, required=True)
p.parse_args(sys.argv[2:])' "$here" "${rules[@]}"
    commit=$(git -C "$here" rev-parse --verify HEAD)
    mkdir "$root"  # never reuse a run or clobber a receipt
    printf '{"build":"%s","harness":"%s"}\n' "$commit" "$commit" > "$root/commits.json"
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
plan 1 1 delete-large uhf
plan 16 8 b-off uhf
plan 16 120 selfcal-l
plan 4 8 cuts l
plan 16 8 b-off l
plan 2 4 count
