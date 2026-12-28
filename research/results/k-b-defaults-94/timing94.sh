#!/bin/bash
# SPDX-License-Identifier: MIT
# k_zero_start timing (research/k-b-defaults-94.md section 11) on nash. Usage:
#   setsid nohup nice -n 19 ionice -c3 bash timing94.sh COMMIT < /dev/null > /dev/null 2>&1 &
# COMMIT: the main commit to measure (8 characters or more). The build and the score hold shared
# slots; each chain's runs hold the machine once. dev_bench.py removes its own copies of the
# fixture; nothing else is deleted.
set -u
COMMIT=${1:?COMMIT}
export K94_COMMIT=$COMMIT  # timing94.py refuses another commit's build and runs
T=/home/gijs/rang-data/outputs/20261228-kzero94
HERE=$(cd "$(dirname "$0")" && pwd)
PY=/home/gijs/rang-data/outputs/20261214-caracal-compare-S0/venv/bin/python
LOCK="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
mkdir -p "$T/logs"
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $why" >> "$T/DONE"' EXIT
step() { local t=$1 rc; shift; log "start $t"; "$@" >> "$T/logs/$t.log" 2>&1; rc=$?; log "end $t rc=$rc"; return $rc; }
log "KZERO94-START commit $COMMIT harness $(git -C "$HERE" rev-parse HEAD)"
git -C /home/gijs/Github/rang fetch -q origin >> "$T/logs/fetch.log" 2>&1
[ -x /usr/bin/time ] || { why="STOPPED: no /usr/bin/time, so no peak memory"; exit 1; }
step build $LOCK --slots 16 --mem 24 -- timeout 7200 $NI env SPEED_T="$T" $PY -I -c \
  "import sys; sys.path.insert(0, '$HERE/../speed-main-vs-070'); import speed; speed.need(70); speed.build('K94', '$COMMIT')" \
  || { why="STOPPED: build failed"; exit 1; }
RUN="$T/venv-K94/bin/python $HERE/timing94.py"
for c in avg full; do
  step "run-$c" $LOCK -- timeout 10800 $NI $RUN run "$T" "$c" || { why="STOPPED: chain $c failed"; exit 1; }
done
step score $LOCK --slots 1 --mem 4 -- timeout 600 $NI $RUN score "$T" || { why="STOPPED at score"; exit 1; }
why="CHAIN-DONE: result.json $(sha256sum "$T/result.json" | cut -c1-12)"
log "$why"
