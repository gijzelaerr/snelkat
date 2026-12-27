#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
here=$(cd "$(dirname "$0")" && pwd -P)
dry=0
if [[ ${1:-} == --dry-run ]]; then dry=1; shift; fi
root=${1:-}
if (( $# )); then shift; fi
if [[ ${1:-} == --dry-run ]]; then dry=1; shift; fi
if (( $# )) || [[ ! $root =~ ^/home/gijs/rang-data/outputs/[0-9]{8}-short$ ]]; then
    echo "usage: bash chain.sh [--dry-run] /home/gijs/rang-data/outputs/YYYYMMDD-short" >&2
    exit 2
fi

export RANG_HEAVY_LOCK=/home/gijs/rang-data/locks/heavy
export PATH="/home/gijs/.local/bin:/home/gijs/.cargo/bin:$PATH"
unset PYTHONPATH UV_EXTRA_INDEX_URL UV_INDEX RAYON_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS OMP_NUM_THREADS
lock=(nice -n 19 ionice -c3 python3 /home/gijs/Github/rang/tools/heavy_lock.py run)
job() {
    local name=$1 py=$2
    shift 2
    local args=(-I -B "$here/plan.py" "$root" "$name")
    local cmd=("${lock[@]}" "$@" -- nice -n 19 ionice -c3 "$py" "${args[@]}")
    printf '%q ' "${cmd[@]}"
    printf '\n'
    if (( dry )); then
        MSYS2_ARG_CONV_EXCL="$root" "${PYTHON:-python3}" "${args[@]}" --dry-run
    else
        "${cmd[@]}"
    fi
}

# Only setup is fatal. A failed baseline build affects #155 alone.
job init python3 --slots 1 --mem 1
if (( ! dry )); then
    cd "$root"
    exec >>chain.log 2>&1
fi
failed=0
step() {
    local rc=0
    echo "$(date -Is) start $1"
    job "$@" || rc=$?
    echo "$(date -Is) end $1 rc=$rc"
    if (( rc )); then failed=1; fi
}
step build-main python3 --slots 16 --mem 24
step build-parent python3 --slots 16 --mem 24
py=$root/venv-main/bin/python
step 670 "$py" --slots 4 --mem 32
step 221 "$py"
step 155 "$py"
step 134 "$py"
echo "$(date -Is) chain finished status=$failed"
exit "$failed"
