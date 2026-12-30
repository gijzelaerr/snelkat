#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# speed-main-vs-070 amendment 2. From the clean candidate checkout on nash.
set -euo pipefail
if [[ $# != 2 || ! $1 =~ ^(smoke|run)$ || ! $2 =~ ^[0-9]{8}$ ]]; then
    echo "usage: bash chain080.sh {smoke|run} YYYYMMDD" >&2
    exit 2
fi
[[ $(hostname -s) == nash && -z ${RANG_HEAVY_LOCK_HELD:-} ]] || exit 2
here=$(cd "$(dirname "$0")" && pwd)
cd "$(git rev-parse --show-toplevel)"
[[ $(git rev-parse HEAD) == 5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b ]]
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV H TIME_BIN CASA FMT PY BPY
unset APPTAINER_BIND APPTAINER_BINDPATH SINGULARITY_BIND SINGULARITY_BINDPATH
. "$PWD/research/results/g7-nash/env.sh"  # main checkout's LOCK, NICE, nash capacity
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=16 OPENBLAS_NUM_THREADS=16 MKL_NUM_THREADS=16 RAYON_NUM_THREADS=16
driver=(python3 -IBu "$here/l080.py" "$1" "$2")
root=$HOME/rang-data/outputs/$2-l080
if [[ $1 == smoke ]]; then root+=-smoke; fi
"${driver[@]}" check
mkdir "$root"  # atomic claim, never resume
exec >>"$root/chain.log" 2>&1
phase=start
trap 'rc=$?; echo "$(date -Is) $phase rc=$rc" >"$root/DONE"' EXIT
# Coordinator 2026-12-30: prepare during the tuned paper scores; the arm's exclusive hold is
# critical and queues right behind §12's, so rows C, T and F wait behind both. Each hold has
# a time limit, so a failed or stuck step releases the lock and the rows still start.
declare -A limit=([prepare]=7200 [arm]=10800 [score]=10800)
# Coordinator 2026-12-31: the tuned chain stopped before its paper hold, so this run no
# longer waits for it (order only). The arm still queues behind §12's critical hold.
for phase in prepare arm score; do
    booking=(--slots 16 --mem 64)
    if [[ $phase == arm ]]; then
        booking=(--priority critical)
        if [[ $1 == run ]]; then $NICE "${driver[@]}" wait12; fi
    fi
    echo "$(date -Is) booking $phase ${booking[*]}"
    $LOCK run "${booking[@]}" -- timeout --kill-after=300 "${limit[$phase]}" $NICE "${driver[@]}" "$phase"
    echo "$(date -Is) released $phase"
done
phase=CHAIN-END
