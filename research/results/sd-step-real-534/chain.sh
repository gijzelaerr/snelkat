#!/bin/bash
# SPDX-License-Identifier: MIT
# sd-step-real-534 (research/sd-step-real-534.md) on nash. Usage:
#   setsid nohup nice -n 19 ionice -c3 bash chain.sh COMMIT < /dev/null > /dev/null 2>&1 &
# COMMIT: the main commit to measure (8 characters or more), recorded in build.json. The build,
# prep, the untimed runs, posts and score hold shared slots; every timed run holds the machine.
# Deletes only its own temporary Measurement Sets, after their results are saved.
set -u
export SD534_COMMIT=${1:?COMMIT}
T=/home/gijs/rang-data/outputs/20261228-sd534
HERE=$(cd "$(dirname "$0")" && pwd)
PY=/home/gijs/rang-data/outputs/20261214-caracal-compare-S0/venv/bin/python
LOCK="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
SPEED=$HERE/../speed-main-vs-070
M="$PY -I $HERE/sd534.py"
mkdir -p "$T/logs"
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $why" >> "$T/DONE"' EXIT
step() { local t=$1 rc; shift; log "start $t"; "$@" >> "$T/logs/$t.log" 2>&1; rc=$?; log "end $t rc=$rc"; return $rc; }
shared() { local t=$1 slots=$2 mem=$3; shift 3; step "$t" $LOCK --slots "$slots" --mem "$mem" -- timeout 7200 $NI "$@"; }
exclusive() {  # DONE-NAME COMMAND...: up to 3 tries; rc 5 (neighbour load) waits and repeats
  local n=$1 rc; shift
  for try in 1 2 3; do
    $M done "$n" && return 0
    step "$n-try$try" $LOCK -- timeout 9000 $NI "$@"; rc=$?
    [ $rc = 0 ] && return 0
    [ $rc = 5 ] && { sleep 600; continue; }
    return $rc
  done
  return 5
}
log "SD534-START commit $SD534_COMMIT harness $(git -C "$HERE" rev-parse HEAD)"
git -C /home/gijs/Github/rang fetch -q origin >> "$T/logs/fetch.log" 2>&1
shared build 16 24 env SPEED_T="$T" $PY -I -c \
  "import sys; sys.path.insert(0, '$SPEED'); import speed; speed.build('SD534', '$SD534_COMMIT')" \
  || { why="STOPPED: build failed"; exit 1; }
shared prep 4 16 $M prep || { why="STOPPED at prep"; exit 1; }
for n in D-1 B-1 B-2 D-2; do exclusive "$n" $M run "$n" || log "$n: no valid run"; done
if $M third; then for n in D-3 B-3; do exclusive "$n" $M run "$n" || log "$n: no valid run"; done; fi
for n in L-1 D8-1 B8-1 L8-1; do
  $M done "$n" || shared "$n" 16 60 $M run "$n" || { why="STOPPED: $n failed"; exit 1; }
done
shared gains 4 32 $M gains || { why="STOPPED at gains"; exit 1; }
for a in D B L D8 B8 L8; do shared "post-$a" 16 40 $M post "$a" || { why="STOPPED at post $a"; exit 1; }; done
shared pairs 4 16 $M pairs
shared score 1 4 $M score
why="CHAIN-DONE: result.json $([ -f "$T/result.json" ] && sha256sum "$T/result.json" | cut -c1-12 || echo missing)"
log "$why"
