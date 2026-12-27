#!/bin/bash
# SPDX-License-Identifier: MIT
# sd-step-real-534 (research/sd-step-real-534.md) on nash. Usage:
#   setsid nohup nice -n 19 ionice -c3 bash chain.sh COMMIT < /dev/null > /dev/null 2>&1 &
# COMMIT: the main commit to measure (8 characters or more), recorded in build.json. The build,
# prep, the untimed runs, posts and score hold shared slots; every timed run holds the machine.
# Deletes only its own temporary Measurement Sets, after their results are saved. Any step that
# fails, or finds results of another build or setting (exit 6), stops the chain: DONE says where.
# The same command resumes it.
set -u
export SD534_COMMIT=${1:?COMMIT}
export SD534_T=${SD534_T:-/home/gijs/rang-data/outputs/20261228-sd534}
T=$SD534_T
HERE=$(cd "$(dirname "$0")" && pwd)
# SD534_T, SD534_PY and SD534_LOCK are for the test of this script; unset on nash.
PY=${SD534_PY:-/home/gijs/rang-data/outputs/20261214-caracal-compare-S0/venv/bin/python}
LOCK=${SD534_LOCK:-"python3 /home/gijs/Github/rang/tools/heavy_lock.py run"}
NI="nice -n 19 ionice -c3"
SPEED=$HERE/../speed-main-vs-070
M="$PY -I $HERE/sd534.py"
mkdir -p "$T/logs"
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $why" >> "$T/DONE"' EXIT
step() { local t=$1 rc; shift; log "start $t"; "$@" >> "$T/logs/$t.log" 2>&1; rc=$?; log "end $t rc=$rc"; return $rc; }
shared() { local t=$1 slots=$2 mem=$3; shift 3; step "$t" $LOCK --slots "$slots" --mem "$mem" -- timeout 7200 $NI "$@"; }
stop() { why="STOPPED at $1"; log "$why"; exit 1; }
have() {  # NAME: 0 it has a valid result, 10 it has none; anything else stops the chain
  $M done "$1" >> "$T/logs/done.log" 2>&1; local rc=$?
  [ $rc = 0 ] || [ $rc = 10 ] || stop "$1: its result is refused or unreadable (rc $rc, logs/done.log)"
  return $rc
}
exclusive() {  # NAME: up to 3 tries; rc 5 (neighbour load) waits and repeats
  local n=$1 rc
  for try in 1 2 3; do
    have "$n" && return 0
    step "$n-try$try" $LOCK -- timeout 9000 $NI $M run "$n"; rc=$?
    [ $rc = 0 ] && return 0
    [ $rc = 5 ] || return $rc
    sleep "${SD534_WAIT:-600}"
  done
  return 5
}
log "SD534-START commit $SD534_COMMIT harness $(git -C "$HERE" rev-parse HEAD)"
git -C /home/gijs/Github/rang fetch -q origin >> "$T/logs/fetch.log" 2>&1
shared build 16 24 env SPEED_T="$T" $PY -I -c \
  "import sys; sys.path.insert(0, '$SPEED'); import speed; speed.build('SD534', '$SD534_COMMIT')" \
  || stop build
shared prep 8 16 $M prep || stop prep  # hashes the input with 8 threads
for n in D-1 B-1 B-2 D-2; do exclusive "$n" || stop "$n: no valid run"; done
$M third >> "$T/logs/third.log" 2>&1; third=$?
case $third in
  0) for n in D-3 B-3; do exclusive "$n" || stop "$n: no valid run"; done ;;
  10) log "no third pair needed" ;;
  *) stop "third (rc $third)" ;;
esac
for n in L-1 D8-1 B8-1 L8-1; do
  have "$n" || shared "$n" 16 60 $M run "$n" || stop "$n"
done
shared gains 4 32 $M gains || stop gains
scored=$($M scored 2>> "$T/logs/scored.log") && [ -n "$scored" ] || stop scored
for n in $scored; do shared "post-$n" 16 40 $M post "$n" || stop "post $n"; done
shared pairs 4 16 $M pairs || stop pairs
shared score 1 4 $M score || stop score
why="CHAIN-DONE: result.json $(sha256sum "$T/result.json" | cut -c1-12)"
log "$why"
