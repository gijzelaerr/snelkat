#!/bin/bash
# SPDX-License-Identifier: MIT
# model-expand-637 amendment 1, nash: build A (main) and B (#637), then the L-band RF pairs
# AB BA AB, each run exclusive on node 1. Deletes nothing but the arms' own staged copies.
#   setsid nohup nice -n 19 ionice -c3 bash chain.sh A_COMMIT B_COMMIT < /dev/null > /dev/null 2>&1 &
set -u
R=/home/gijs/rang-data/outputs/20261227-e637
mkdir -p "$R/logs"
LOG=$R/chain.log
LOCK="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
PY=/home/gijs/rang-data/outputs/20261214-caracal-compare-S0/venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd)
E="python3 $HERE/e637.py"
SPEED=/home/gijs/Worktrees/rang/speed-main-vs-070/research/results/speed-main-vs-070
log() { echo "$(date -Is) $*" >> "$LOG"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $why" >> "$R/DONE"' EXIT
step() { local t=$1 rc; shift; log "start $t"; "$@" >> "$R/logs/$t.log" 2>&1; rc=$?; log "end $t rc=$rc"; return $rc; }
exclusive() {
  local n=$1 rc
  for try in 1 2 3; do
    $E done "$n" && return 0
    step "$n-try$try" $NI $LOCK -- $E run "$n"; rc=$?
    [ $rc -eq 0 ] && return 0
    [ $rc -eq 5 ] && { sleep 600; continue; }
    return $rc
  done
  return 0
}
log "E637-START harness $(git -C "$HERE" rev-parse HEAD) A=$1 B=$2"
printf '{"A": "%s", "B": "%s"}\n' "$1" "$2" > "$R/commits.json"
git -C /home/gijs/Github/rang fetch -q origin >> "$R/logs/fetch.log" 2>&1
for a in A B; do
  c=$([ $a = A ] && echo "$1" || echo "$2")
  step build-$a $LOCK --slots 16 --mem 24 -- timeout 5400 $NI env SPEED_T="$R" \
    $PY -I -c "import sys; sys.path.insert(0, '$SPEED'); import speed; speed.build('$a', '$c')" \
    || { why="STOPPED: build $a failed"; exit 1; }
done
step prep $LOCK --slots 2 --mem 8 -- $NI $E prep || { why="STOPPED at prep"; exit 1; }
step fp-before $LOCK --slots 4 --mem 16 -- $NI $E fingerprint before || { why="STOPPED: target fingerprint differs"; exit 1; }
for n in A-1 B-1 B-2 A-2 A-3 B-3; do exclusive "$n" || log "$n failed (a result, recorded)"; done
$E score > "$R/score.out" 2>&1; log "score rc=$?"
step fp-after $LOCK --slots 4 --mem 16 -- $NI $E fingerprint after || log "target fingerprint differs after the arms"
why="CHAIN-DONE: e637 finished"
