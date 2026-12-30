#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# G7 §12. From the clean candidate checkout, outside a hold. Keep r0s-080/ beside s12/.
set -euo pipefail
if [[ $# -ne 2 || ! $1 =~ ^(smoke|run)$ || ! $2 =~ ^[0-9]{8}$ ]]; then
    echo "usage: bash chain.sh {smoke|run} YYYYMMDD" >&2
    exit 2
fi
[[ $(hostname -s) == nash && -z ${RANG_HEAVY_LOCK_HELD:-} ]] || exit 2
here=$(cd "$(dirname "$0")" && pwd)
cd "$(git rev-parse --show-toplevel)"
[[ $(git rev-parse HEAD) == 5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b ]]
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV APPTAINER_BIND APPTAINER_BINDPATH
unset SINGULARITY_BIND SINGULARITY_BINDPATH TMPD
export PYTHONDONTWRITEBYTECODE=1
. "$PWD/research/results/g7-nash/wsc38/env.sh"
export CR SIF38 WHEEL_SHA
export OMP_NUM_THREADS=16 RAYON_NUM_THREADS=16 OPENBLAS_NUM_THREADS=16
export MKL_NUM_THREADS=16 NUMBA_NUM_THREADS=16

driver=(python3 -IBu "$here/driver.py" "$1" "$2")
root=$HOME/rang-data/outputs/$2-g7s12
if [[ $1 == smoke ]]; then root+=-smoke; fi
"${driver[@]}" preflight
# Atomic claim, even for smoke. Never resume a partial set of rounds.
mkdir "$root"
setsid nohup nice -n 19 ionice -c3 "${driver[@]}" chain </dev/null >"$root/chain.log" 2>&1 &
echo "Started pid $!   $root/chain.log"
