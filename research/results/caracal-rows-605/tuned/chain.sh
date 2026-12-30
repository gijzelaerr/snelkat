#!/bin/bash
# SPDX-License-Identifier: MIT
# On nash, outside a hold, from the checkout containing this runner.
set -euo pipefail
[[ $(hostname -s) == nash && -z ${RANG_HEAVY_LOCK_HELD:-} ]]
if [[ $# -gt 1 || ( $# -eq 1 && ${1:-} != smoke ) ]]; then
  echo "usage: bash chain.sh [smoke]" >&2
  exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
sha=5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b
export TUNED_MODE=${1:-chain}
export ROOT="$HOME/rang-data/outputs/20261230-caracal-tuned/${1:+smoke-}$sha"
export PY="$HOME/rang-data/outputs/20261214-caracal-compare-S0/venv/bin/python"
export BPY="$HOME/rang-data/outputs/20261214-caracal-compare-S0/bdsf-venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
export RANG_HEAVY_LOCK=${RANG_HEAVY_LOCK:-$HOME/rang-data/locks/heavy}
[[ $RANG_HEAVY_LOCK == "$HOME/rang-data/locks/heavy" ]]
export OMP_NUM_THREADS=16 OPENBLAS_NUM_THREADS=16 MKL_NUM_THREADS=16 NUMBA_NUM_THREADS=16 RAYON_NUM_THREADS=16
unset PYTHONPATH PYTHONHOME FAIR_MS PDEC PREO TMPD AMN H CASA CARACAL CARACAL_IMAGES K_STOP K_PREP
unset APPTAINER_BIND APPTAINER_BINDPATH SINGULARITY_BIND SINGULARITY_BINDPATH
unset RESERVE_KIB BUDGET_DIR BUDGET_END TIME_BIN TAG
cd "$here"
if [[ $TUNED_MODE == smoke ]]; then
  bash quota.sh 100
else
  "$PY" -Bu driver.py clearance
  bash quota.sh 60
fi
mkdir -p "$(dirname "$ROOT")"
mkdir "$ROOT"
setsid nohup nice -n 19 ionice -c3 "$PY" -Bu driver.py chain </dev/null >"$ROOT/chain.log" 2>&1 &
echo "Queued pid $!   $ROOT/chain.log"
