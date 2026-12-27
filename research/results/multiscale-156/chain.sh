#!/bin/bash
# SPDX-License-Identifier: MIT
# multiscale-156 (research/multiscale-wsclean38-156.md) on nash. Usage:
#   setsid nohup nice -n 19 ionice -c3 bash chain.sh COMMIT [no-one] < /dev/null > /dev/null 2>&1 &
# COMMIT: the main commit to measure (8 characters or more), recorded in build.json. `no-one`
# leaves out the one-thread pair, which is reported only and takes about 3 h.
# Build, prep, smoke, pick and score hold shared slots; every timed run holds the machine.
# Deletes only its own input copies, after result.json is written.
set -u
export MS156_COMMIT=${1:?COMMIT}
ONE=${2:-one}
export T=/home/gijs/rang-data/outputs/20261228-ms156
export MS156_T=$T
HERE=$(cd "$(dirname "$0")" && pwd)
PY=$T/venv-M156/bin/python
LOCK="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
SPEED=$HERE/../speed-main-vs-070
M="$PY $HERE/ms156.py"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
mkdir -p "$T/logs" "$T/runs"
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $why" >> "$T/DONE"' EXIT
stop() { why="STOPPED: $*"; log "$why"; exit 1; }
step() { local t=$1 rc; shift; log "start $t"; "$@" >> "$T/logs/$t.log" 2>&1; rc=$?; log "end $t rc=$rc"; return $rc; }
shared() { local t=$1 slots=$2 mem=$3; shift 3; step "$t" $LOCK --slots "$slots" --mem "$mem" -- $NI "$@"; }
exclusive() {  # NAME: up to 3 tries when the neighbour load is too high (rc 5); any other failure counts
  local n=$1 rc
  for try in 1 2 3; do
    $M done "$n" && return 0
    step "$n-try$try" $LOCK -- $NI $M run "$n"; rc=$?
    [ $rc = 0 ] && return 0
    [ $rc = 5 ] || { log "$n FAILED rc=$rc"; return $rc; }
    sleep 600
  done
  return 5
}
log "MS156-START commit $MS156_COMMIT harness $(git -C "$HERE" rev-parse HEAD)"
git -C /home/gijs/Github/rang fetch -q origin >> "$T/logs/fetch.log" 2>&1
shared build 16 24 env SPEED_T="$T" python3 -c \
  "import sys; sys.path.insert(0, '$SPEED'); import speed; speed.build('M156', '$MS156_COMMIT')" \
  || stop "build failed"
shared prep 4 16 $M prep || stop "prep failed"
shared smoke 8 48 $M smoke || stop "a command line failed on the small cut"
for c in P E; do
  for k in base pd2048 pd1024 pg3 both; do
    shared "wanted-$c-w-$k" 4 32 $M wanted "$c-w-$k" && exclusive "$c-w-$k"  # may compare images
  done
  shared "pick-$c" 4 32 $M pick "$c" || { log "$c: no settings, case left out"; continue; }
  for n in S-1 W-1 W-2 S-2 S-3 W-3; do exclusive "$c-$n"; done
  shared "score-$c" 4 32 $M score
done
if [ "$ONE" != no-one ]; then
  for n in S-one W-one; do exclusive "P-$n"; done
fi
shared score 4 32 $M score && shared clean 1 4 $M clean
why="CHAIN-DONE: result.json $([ -f "$T/result.json" ] && sha256sum "$T/result.json" | cut -c1-12 || echo missing)"
log "$why"
