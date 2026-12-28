#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# speed-main-vs-070 amendment 1, nash: main 72c1b796 against v0.7.0. The two parts are started
# apart, UHF first, since the L band uses its wheels and its room on disk:
#   setsid nohup nice -n 19 ionice -c3 bash chain72.sh uhf < /dev/null > /dev/null 2>&1 &
#   setsid nohup nice -n 19 ionice -c3 bash chain72.sh l   < /dev/null > /dev/null 2>&1 &
# Every timed run has one exclusive hold; the rest is shared. Deletes only this root's own
# copies: a run's MS after its run, a score MS after its post, the input after the scores.
set -u
part=${1:-}
[[ $part = uhf || $part = l ]] || { echo "usage: chain72.sh uhf|l"; exit 2; }
T=/home/gijs/rang-data/outputs/20261228-speed
LOCK="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
PY=/home/gijs/rang-data/outputs/20261214-caracal-compare-S0/venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd)
P="$PY -I $HERE/rerun72.py"
$P preflight || { echo "STOPPED at preflight: nothing was run"; exit 1; }
[[ ! -e $T || -e $T/chain-uhf.log ]] || { echo "$T is not this chain's"; exit 1; }
! grep -qs CHAIN-DONE "$T/DONE-$part" || { echo "$part is done"; exit 1; }  # after a stop: steps with a result are not repeated
[[ $part = uhf || -e $T/score.json ]] || { echo "the UHF part has no score.json"; exit 1; }
mkdir -p "$T/logs"
LOG=$T/chain-$part.log
log() { echo "$(date -Is) $*" >> "$LOG"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $part: $why" >> "$T/DONE-$part"' EXIT
step() { local t=$1 rc; shift; log "start $t"; "$@" >> "$T/logs/$t.log" 2>&1; rc=$?; log "end $t rc=$rc"; return $rc; }
stop() { why="STOPPED at $1"; log "$why"; exit 1; }
timed() {  # COMMAND DONE NAME: at most three tries; rc 5 (neighbour load) waits and repeats
  local try rc
  for try in 1 2 3; do
    $P "$2" "$3" && return 0
    step "$1-$3-try$try" $NI $LOCK -- timeout 9000 $P "$1" "$3"; rc=$?
    [ $rc -eq 0 ] && return 0
    [ $rc -eq 5 ] || return $rc
    sleep 600
  done
  return 5
}
log "START $part harness $(git -C "$HERE" rev-parse HEAD)"
if [ "$part" = uhf ]; then
  git -C /home/gijs/Github/rang fetch -q origin >> "$T/logs/fetch.log" 2>&1
  step prep $LOCK --slots 16 --mem 24 -- timeout 5400 $NI $P prep || stop prep
  step build $LOCK --slots 16 --mem 24 -- timeout 5400 $NI $P build || stop build
  for n in smoke-V smoke-M; do timed run done "$n" || stop "$n"; done
  $P compare smoke > "$T/compare-smoke.out" 2>&1 || stop "compare smoke"
  for n in V-r1 M-r1 M-r2 V-r2 V-r3 M-r3; do timed run done "$n" || stop "$n"; done
  step compare $LOCK --slots 4 --mem 16 -- $NI $P compare || stop compare
  for n in $($P to-score); do
    step "post-$n" $LOCK --slots 16 --mem 40 -- timeout 5400 $NI $P post "$n" || stop "post-$n"
  done
  step score $LOCK --slots 4 --mem 16 -- timeout 7200 $NI $P score || stop score
  step clean $P clean || stop clean
else
  step l-prep $LOCK --slots 2 --mem 8 -- $NI $P l-prep || stop l-prep
  step l-fp-before $LOCK --slots 4 --mem 16 -- $NI $P l-fingerprint before || stop l-fp-before
  for n in V M; do timed l-run l-done "$n" || stop "l-run $n"; done
  step l-fp-after $LOCK --slots 4 --mem 16 -- $NI $P l-fingerprint after || stop l-fp-after
  for n in V M; do
    step "l-post-$n" $LOCK --slots 16 --mem 64 -- timeout 14400 $NI $P l-post "$n" || stop "l-post $n"
  done
  step l-score $P l-score || stop l-score
fi
why="CHAIN-DONE"
