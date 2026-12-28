#!/bin/bash
# SPDX-License-Identifier: MIT
# contsub-quality-224 (research/contsub-quality-224.md) on nash. Usage:
#   setsid nohup nice -n 19 ionice -c3 bash chain.sh COMMIT < /dev/null > /dev/null 2>&1 &
# COMMIT: the main commit whose wheel is measured (8 characters or more). A trial on ten
# integrations and small images goes first ($T/smoke); then the frozen run ($T/run).
# Every hold is shared: no time measured here is used. Any step that fails stops the chain, and
# $T/DONE says where. The same command starts it again: finished steps are not repeated, and what
# an unfinished one left is moved aside or, for its own copies of the MS, made again.
# The cut is only read. Deletes only the copies it made of it, after their results are saved.
set -u
COMMIT=${1:?COMMIT}
HERE=$(cd "$(dirname "$0")" && pwd)
# ---- the host: every path that is not in this repository. A test may set them -----------------
O=${C224_O:-/home/gijs/rang-data/outputs}
L1=${C224_L1:-$O/20261214-l1-oracle}                      # gate L-1's run root
CUT=${C224_CUT:-$L1/in/cut.ms}                            # read only
CASAPY=${C224_CASAPY:-$L1/venv-casa/bin/python}           # casatasks 6.7.6.14, python-casacore
CONTSUB=${C224_CONTSUB:-/home/gijs/rang-data/oracles/contsub-1.0.5/contsub_1.0.5.sif}
APPTAINER=${C224_APPTAINER:-apptainer}
BUILDPY=${C224_BUILDPY:-$O/20261214-caracal-compare-S0/venv/bin/python}  # runs speed.build
GIT=${C224_GIT:-/home/gijs/Github/rang}
LOCK=${C224_LOCK:-"python3 $GIT/tools/heavy_lock.py run"}
FIELD=${C224_FIELD:-1}                                    # ESO137-001 in the cut
T=${C224_T:-$O/20261229-contsub224}
# ------------------------------------------------------------------------------------------------
NI="nice -n 19 ionice -c3"
V=$T/venv-C224; PY=$V/bin/python
L1S=$(realpath "$HERE/../l1-line-gate")
FIT='0:0~36;46~59;70~95'  # recipes.py's FIT: without the line and the held-out channels
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
mkdir -p "$T/logs" "$T/done"
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $why" >> "$T/DONE"' EXIT
stop() { why="STOPPED at $1"; log "$why"; exit 1; }

job() {  # NAME SLOTS MEM_GB COMMAND...: once, in a shared hold, 6 h at most
  local n=$1 slots=$2 mem=$3 rc; shift 3
  [ -e "$T/done/$n" ] && return 0
  log "start $n"
  $LOCK --slots "$slots" --mem "$mem" -- timeout 21600 $NI /usr/bin/time -v "$@" >> "$T/logs/$n.log" 2>&1; rc=$?
  log "end $n rc=$rc$(awk -F': ' '/Elapsed/{w=$2} /Maximum resident/{m=$2} END{printf " wall=%s maxrss_kB=%s", w, m}' "$T/logs/$n.log")"
  [ $rc = 0 ] || stop "$n (rc $rc, logs/$n.log)"
  touch "$T/done/$n"
}
reads() {  # NAME SLOTS MEM_GB COMMAND...: recipes.py makes the directory $D/NAME and wants it new
  local n=$1 slots=$2 mem=$3; shift 3
  [ -e "$T/done/$P$n" ] && return 0
  [ ! -e "$D/$n" ] || mv "$D/$n" "$D/$n.failed-$(date +%s)" || stop "$P$n: cannot move $D/$n"
  job "$P$n" "$slots" "$mem" "$PY" "$HERE/$R" "$@" --out "$D/$n"
}
drop() {  # a copy that this chain made, by its exact path, if what was read from it is saved
  local p=$1 n; shift
  for n in "$@"; do [ -s "$D/$n/result.json" ] || stop "drop: no $D/$n/result.json"; done
  [ -e "$p" ] || return 0
  case $p in "$D/blind.ms"|"$D/sub.ms"|"$D/casa.ms"|"$T/smoke/cut.ms") rm -r -- "$p" && rm -rf -- "$p.part.flagversions" ;; *) stop "drop: $p" ;; esac
  log "deleted $p"
}

# A copy appears under its name only when it is whole.
made() { rm -rf -- "$1.part" "$1.part.flagversions" && shift && "$@"; }
copy_blind() { made "$2" cp -a "$1" "$2.part" && "$PY" "$HERE/recipes.py" hold-out "$2.part" && mv "$2.part" "$2"; }
copy_sub() { made "$2" cp -a "$1" "$2.part" && "$V/bin/snel" line subtract "$2.part" && mv "$2.part" "$2"; }
copy_casa() {
  made "$2" cd "$T/logs" &&  # casatasks logs where it stands
    "$CASAPY" "$L1S/casa_ops.py" uvcontsub "$1" "$2.part" "$FIT" && mv "$2.part" "$2"
}
copy_few() { made "$2" "$CASAPY" - "$1" "$2.part" "$FIELD" <<'PY' && mv "$2.part" "$2"; }
import sys
import numpy as np
from casacore.tables import table
src, out, field = sys.argv[1], sys.argv[2], int(sys.argv[3])
with table(src, ack=False) as t:
    ids, when = t.getcol("FIELD_ID"), t.getcol("TIME")
    times = np.unique(when[ids == field])[:10]
    rows = np.flatnonzero((ids == field) & np.isin(when, times))
    part = t.selectrows(rows)
    part.copy(out, deep=True).close()
    print(len(times), "integrations,", len(rows), "rows")
PY
export -f made copy_blind copy_sub copy_casa copy_few
export HERE PY V CASAPY L1S FIT T FIELD

arm() {  # CUT, with D, P (prefix of the step names), R (script) and the clean's size and depth set
  local cut=$1
  mkdir -p "$D"
  # the run that decides: a model that has not seen the held-out channels
  if [ ! -e "$T/done/${P}blind" ]; then
    job "${P}copy-blind" 1 8 bash -c "copy_blind '$cut' '$D/blind.ms'"
    job "${P}clean" 8 32 "$V/bin/gemclean" -size "$SIZE" "$SIZE" -scale 1.5asec -weight briggs 0.5 \
      -pol I -field "$FIELD" -data-column CORRECTED_DATA -channels-out 4 -niter "$NITER" -mgain 0.8 \
      -auto-mask 5 -auto-threshold 1.5 -j 8 -name "$D/model" "$D/blind.ms"
    reads blind 8 24 real "$cut" --field "$FIELD" --model "$D/model" --channels-out 4
  fi
  drop "$D/blind.ms" blind
  # the checks: MODEL_DATA, with snelkat's steps, CASA's and contsub's
  reads selfcal 8 24 real "$cut" --field "$FIELD"
  if [ ! -e "$T/done/${P}casa" ]; then
    job "${P}copy-sub" 2 8 bash -c "copy_sub '$cut' '$D/sub.ms'"
    job "${P}copy-casa" 4 24 bash -c "copy_casa '$D/sub.ms' '$D/casa.ms'"
    reads casa 8 24 casa "$cut" "$D/casa.ms" --field "$FIELD"
  fi
  drop "$D/sub.ms" casa
  drop "$D/casa.ms" casa
  if [ ! -e "$T/done/${P}contsub-run" ]; then rm -f -- "$D/contsub-cont.fits" "$D/contsub-line.fits"; fi
  job "${P}contsub-run" 1 32 "$APPTAINER" exec --bind "$D" --bind "$L1S" "$CONTSUB" /venv/bin/python \
    "$L1S/contsub_seeded.py" "$D/selfcal/stamp.fits" "$D/contsub" 3 4000 0
  job "${P}contsub" 1 16 bash -c "rm -f -- '$D'/selfcal/stamp-snel-{line,cont}.fits && \
    '$PY' '$HERE/$R' contsub '$D/selfcal' '$D/contsub-line.fits'"
  # what the recipes do to a line
  reads simulation 8 24 simulate
}
score() {
  [ ! -e "$D/score" ] || mv "$D/score" "$D/score.failed-$(date +%s)" || stop "${P}score"
  "$PY" "$HERE/$R" score "$D/blind" "$D/simulation" --selfcal "$D/selfcal" --casa "$D/casa" \
    --contsub "$D/selfcal/contsub.json" --out "$D/score" >> "$T/logs/${P}score.log" 2>&1
}
# names, sizes and times of the cut's files; readers may touch table.lock
state() { (cd "$CUT" && find . -type f ! -name table.lock -printf '%P %s %T@\n' | sort | sha256sum | cut -c1-64); }

harness=$(git -C "$HERE" rev-parse HEAD)
log "C224-START commit $COMMIT harness $harness"
for p in "$CUT" "$CASAPY" "$CONTSUB" "$BUILDPY"; do [ -e "$p" ] || stop "start: no $p"; done
command -v "$APPTAINER" > /dev/null || stop "start: no $APPTAINER"
[ -x /usr/bin/time ] || stop "start: no /usr/bin/time"
printf '%s\n' "$COMMIT $harness" > "$T/started.new"
if [ -e "$T/started" ]; then
  cmp -s "$T/started" "$T/started.new" || stop "start: $T was begun by another commit or harness ($(cat "$T/started"))"
else
  mv "$T/started.new" "$T/started"; state > "$T/cut.sha256"
fi
[ "$(state)" = "$(cat "$T/cut.sha256")" ] || stop "start: the cut has changed since the first start"
git -C "$GIT" fetch -q origin >> "$T/logs/fetch.log" 2>&1
job build 16 24 env SPEED_T="$T" "$BUILDPY" -I -c \
  "import sys; sys.path.insert(0, '$HERE/../speed-main-vs-070'); import speed; speed.need(60); speed.build('C224', '$COMMIT')"

D=$T/smoke; P=smoke-; R=smoke.py; SIZE=1024; NITER=2000
if [ ! -e "$T/done/smoke" ]; then
  mkdir -p "$D"
  job smoke-cut 1 8 bash -c "copy_few '$CUT' '$D/cut.ms'"
  arm "$D/cut.ms"
  score || stop "smoke-score: a check failed on the trial (logs/smoke-score.log)"
  drop "$D/cut.ms" blind selfcal casa score
  touch "$T/done/smoke"; log "the trial passed"
fi

D=$T/run; P=""; R=recipes.py; SIZE=4096; NITER=200000
arm "$CUT"
[ "$(state)" = "$(cat "$T/cut.sha256")" ] || stop "end: the cut has changed"
score; rc=$?  # 2: the frozen rule says void, which is an answer
[ -s "$D/score/result.json" ] && { [ $rc = 0 ] || [ $rc = 2 ]; } || stop "score (rc $rc, logs/score.log)"
why="CHAIN-DONE: run/score/result.json $(sha256sum "$D/score/result.json" | cut -c1-12)"
log "$why"
