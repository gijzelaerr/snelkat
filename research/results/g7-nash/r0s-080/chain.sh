#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# g7-nash §11. From clean main on nash, outside a hold: bash /path/to/chain.sh FULL_MAIN_SHA
set -euo pipefail
[[ $# == 1 && $1 =~ ^[0-9a-f]{40}$ ]] || { echo "usage: bash chain.sh FULL_MAIN_SHA"; exit 2; }
[[ $(hostname -s) == nash && -z ${RANG_HEAVY_LOCK_HELD:-} ]] || exit 2
here=$(cd "$(dirname "$0")" && pwd)
cd "$(git rev-parse --show-toplevel)"

# Check clean HEAD and local main, then the 90 G preparation allowance, before
# sourcing the checkout's scripts, claiming the run directory or queuing a hold.
declared=$(python3 -IB "$here/wheels.py" "$1")
used=$(quota -w | awk '/^\// && !seen++ { sub(/\*$/, "", $2); print $2 }')
[[ $used =~ ^[0-9]+$ ]] || { echo "missing quota usage"; exit 3; }
(( used + 90 * 1048576 <= 9500 * 1048576 )) || { echo "quota plus 90 G exceeds 9,500 G"; exit 3; }

. "$PWD/research/results/g7-nash/wsc38/env.sh"   # main checkout's LOCK, NICE, WHEEL_SHA
W=$HOME/rang-data/outputs/20261230-r0s-080
unset PYTHONPATH PYTHONHOME FAIR_MS PDEC PREO TMPD AMN H CASA
export PYTHONDONTWRITEBYTECODE=1 WHEEL_SHA
driver=(python3 -IBu "$here/r0s.py" "$1" "$declared")

# mkdir is the campaign claim. Never resume a partially timed set or reuse a wheel.
mkdir "$W"
exec > >(tee "$W/chain.log") 2>&1
echo "$(date -Is) main $1 declared_version=$declared"
shared() {
  $LOCK run --slots 16 --mem 64 -- $NICE "${driver[@]}" "$1"
}
shared prepare
timed=0
$LOCK run -- $NICE "${driver[@]}" rounds || timed=$?
echo "$(date -Is) $1 declared_version=$declared exclusive ended rc=$timed" | tee "$W/DONE"
# Even after a failed arm, score what exists and account for all nine places.
scored=0
shared score || scored=$?
echo "$(date -Is) $1 declared_version=$declared CHAIN-END rounds=$timed score=$scored"
(( timed == 0 && scored == 0 ))
