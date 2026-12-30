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
set -euo pipefail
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

# Claim only a newly created directory. Never write even a log into an
# unrelated tree. Bind each marker to its directory, including on resume.
claim() {
  local dir=$1 marker=$1/.chain-224 id
  if mkdir -m 700 -- "$dir" 2>/dev/null; then
    stat -c 'chain-224 %d:%i' -- "$dir" > "$marker"
  else
    [[ -d $dir && ! -L $dir && -f $marker && ! -L $marker ]] || return 1
    id=$(stat -c 'chain-224 %d:%i' -- "$dir") || return 1
    [[ $(<"$marker") == "$id" ]]
  fi
}
claim "$T" || { echo "refusing unclaimed output: $T" >&2; exit 1; }
exec 9< "$T/.chain-224"
flock -n 9 || { echo "cannot lock $T" >&2; exit 1; }
claim "$T/logs"
claim "$T/done"
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
why="STOPPED at start"
trap 'echo "$(date -Is) $why" >> "$T/DONE"' EXIT
stop() { why="STOPPED at $1"; log "$why"; exit 1; }

job() {  # NAME SLOTS MEM_GB COMMAND...: shared hold, 6 h at most
  local n=$1 slots=$2 mem=$3 rc=0; shift 3
  case $n in
    build) if [ -e "$T/done/build" ]; then slots=1; mem=4; fi ;;  # verify only
    score|smoke-score) ;;  # always rescore
    *) [ ! -e "$T/done/$n" ] || return 0 ;;
  esac
  why="STOPPED at $n"
  log "start $n"
  $LOCK --slots "$slots" --mem "$mem" -- timeout 21600 $NI /usr/bin/time -v "$@" >> "$T/logs/$n.log" 2>&1 || rc=$?
  log "end $n rc=$rc$(awk -F': ' '/Elapsed/{w=$2} /Maximum resident/{m=$2} END{printf " wall=%s maxrss_kB=%s", w, m}' "$T/logs/$n.log")"
  # Only the full run may report a void result.
  if [[ $n == score && $rc == 2 && -s $D/score/result.json ]]; then return 0; fi
  [ "$rc" = 0 ] || stop "$n (rc $rc, logs/$n.log)"
  case $n in score|smoke-score) return 0 ;; esac
  touch "$T/done/$n"
}

# A retry keeps earlier products out of the way. On the first attempt
# none of these names may already exist.
prepare() {
  local n=$1 p previous; shift
  [[ $n == score || $n == smoke-score || ! -e $T/done/$n ]] || return 0
  for p in "$@"; do
    [[ ! -L $p ]] || stop "$n: link at $p"
    [ -e "$p" ] || continue
    [ -f "$T/done/$n.started" ] || stop "$n: unclaimed $p"
    previous=$(mktemp -d "$D/$n.previous-XXXXXXXX")
    mv -T -- "$p" "$previous/${p##*/}"
  done
  touch "$T/done/$n.started"
}
reads() {  # NAME SLOTS MEM_GB COMMAND...: recipes.py wants a fresh directory
  local n=$1 slots=$2 mem=$3; shift 3
  prepare "$P$n" "$D/$n"
  job "$P$n" "$slots" "$mem" "$PY" "$HERE/$R" "$@" --out "$D/$n"
}

# Record the directory's identity before publishing a complete copy. Only
# this attempt's new scratch paths can need cleanup, even if a command fails.
make_copy() {
  local operation=$1 src=$2 dst=$3 part=$3.part p rc=0
  for p in "$dst" "$dst.owner" "$part" "$part.flagversions"; do
    [[ ! -e $p && ! -L $p ]] || { echo "refusing existing $p" >&2; return 1; }
  done
  "$operation" "$src" "$part" || rc=$?
  if [ -e "$part.flagversions" ]; then rm -r -- "$part.flagversions"; fi
  if [ "$rc" != 0 ]; then
    if [ -e "$part" ]; then rm -r -- "$part"; fi
    return "$rc"
  fi
  [[ -d $part && ! -L $part ]]
  stat -c '%d:%i' -- "$part" > "$dst.owner"
  mv -T -- "$part" "$dst"
}
drop() {
  local p=$1 n id; shift
  for n in "$@"; do [ -s "$D/$n/result.json" ] || stop "drop: no $D/$n/result.json"; done
  case $p in "$D/blind.ms"|"$D/sub.ms"|"$D/casa.ms"|"$T/smoke/cut.ms") ;; *) stop "drop: $p" ;; esac
  [[ -e $p || -L $p ]] || return 0
  id=$(stat -c '%d:%i' -- "$p")
  [[ -d $p && ! -L $p && -f $p.owner && ! -L $p.owner && $(<"$p.owner") == "$id" ]] ||
    stop "drop: unclaimed $p"
  rm -r -- "$p" || stop "drop: cannot delete $p"
  rm -- "$p.owner" || stop "drop: cannot remove $p.owner"
  log "deleted $p"
}

copy_blind() { cp -a "$1" "$2" && "$PY" "$HERE/recipes.py" hold-out "$2"; }
copy_sub() { cp -a "$1" "$2" && "$V/bin/snel" line subtract "$2"; }
copy_casa() {
  cd "$T/logs" &&  # casatasks logs where it stands
    "$CASAPY" "$L1S/casa_ops.py" uvcontsub "$1" "$2" "$FIT"
}
copy_few() { "$CASAPY" - "$1" "$2" "$FIELD" <<'PY'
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
}
export -f make_copy copy_blind copy_sub copy_casa copy_few
export HERE PY V CASAPY L1S FIT T FIELD

arm() {  # CUT, with D, P (prefix of the step names), R (script) and the clean's size and depth set
  local cut=$1
  # the run that decides: a model that has not seen the held-out channels
  if [ ! -e "$T/done/${P}blind" ]; then
    job "${P}copy-blind" 1 8 bash -euc 'make_copy copy_blind "$@"' _ "$cut" "$D/blind.ms"
    job "${P}clean" 8 32 "$V/bin/gemclean" -size "$SIZE" "$SIZE" -scale 1.5asec -weight briggs 0.5 \
      -pol I -field "$FIELD" -data-column CORRECTED_DATA -channels-out 4 -niter "$NITER" -mgain 0.8 \
      -auto-mask 5 -auto-threshold 1.5 -j 8 -name "$D/model" "$D/blind.ms"
    reads blind 8 24 real "$cut" --field "$FIELD" --model "$D/model" --channels-out 4
  fi
  drop "$D/blind.ms" blind
  # the checks: MODEL_DATA, with snelkat's steps, CASA's and contsub's
  reads selfcal 8 24 real "$cut" --field "$FIELD"
  if [ ! -e "$T/done/${P}casa" ]; then
    job "${P}copy-sub" 2 8 bash -euc 'make_copy copy_sub "$@"' _ "$cut" "$D/sub.ms"
    job "${P}copy-casa" 4 24 bash -euc 'make_copy copy_casa "$@"' _ "$D/sub.ms" "$D/casa.ms"
    reads casa 8 24 casa "$cut" "$D/casa.ms" --field "$FIELD"
  fi
  drop "$D/sub.ms" casa
  drop "$D/casa.ms" casa
  prepare "${P}contsub-run" "$D/contsub-cont.fits" "$D/contsub-line.fits"
  job "${P}contsub-run" 1 32 "$APPTAINER" exec --bind "$D" --bind "$L1S" "$CONTSUB" /venv/bin/python \
    "$L1S/contsub_seeded.py" "$D/selfcal/stamp.fits" "$D/contsub" 3 4000 0
  prepare "${P}contsub" "$D/selfcal/stamp-snel-"{line,cont}.fits "$D/selfcal/contsub.json"
  job "${P}contsub" 1 16 "$PY" "$HERE/$R" contsub "$D/selfcal" "$D/contsub-line.fits"
  # what the recipes do to a line
  reads simulation 8 24 simulate
}

trial_score() {  # run the scorer and read both checks in the same hold
  local dir=$1; shift
  "$@"
  # An undecided verdict also exits zero. Only the two oracle checks
  # decide whether to proceed, using the frozen comparison in recipes.py.
  "$PY" - "$HERE" "$dir" <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from recipes import within

trial = Path(sys.argv[2])
score = json.loads((trial / "score/result.json").read_text())
contsub = json.loads((trial / "selfcal/contsub.json").read_text())
for name, ratio in (("CASA", score.get("casa_over_snel")), ("contsub", contsub.get("rms_ratio"))):
    if type(ratio) not in (int, float) or within(ratio) is not True:
        sys.exit(f"{name} ratio did not pass: {ratio}")
if contsub.get("passes") is not True:
    sys.exit("contsub did not pass")
PY
}
export -f trial_score

score() {
  local -a wrapper=()
  if [ "$P" = smoke- ]; then wrapper=(bash -euc 'trial_score "$@"' _ "$D"); fi
  prepare "${P}score" "$D/score"
  job "${P}score" 1 4 "${wrapper[@]}" "$PY" "$HERE/$R" score "$D/blind" "$D/simulation" \
    --selfcal "$D/selfcal" --casa "$D/casa" --contsub "$D/selfcal/contsub.json" --out "$D/score"
  [ -s "$D/score/result.json" ] || stop "${P}score: missing result"
}

# Names, sizes and times of the cut's files; readers may touch table.lock.
state() { (cd "$CUT" && find . -type f ! -name table.lock -printf '%P %s %T@\n' | sort | sha256sum | cut -c1-64); }

harness=$(git -C "$HERE" rev-parse HEAD)
log "C224-START commit $COMMIT harness $harness"
[[ $COMMIT =~ ^[[:xdigit:]]{8,40}$ ]] || stop "start: expected a commit ID"
[[ -d $CUT && ! -L $CUT ]] || stop "start: expected a cut directory at $CUT"
for p in "$CASAPY" "$CONTSUB" "$BUILDPY"; do [ -e "$p" ] || stop "start: no $p"; done
command -v "$APPTAINER" > /dev/null || stop "start: no $APPTAINER"
[ -x /usr/bin/time ] || stop "start: no /usr/bin/time"
digest=$(state) || stop "start: cannot read cut"
if [ -e "$T/started" ]; then
  [[ $(<"$T/started") == "$COMMIT $harness" ]] || stop "start: $T was begun by another commit or harness"
  [[ $(<"$T/cut.sha256") == "$digest" ]] || stop "start: the cut has changed since the first start"
else
  printf '%s\n' "$digest" > "$T/cut.sha256"
  printf '%s\n' "$COMMIT $harness" > "$T/started"
fi
git -C "$GIT" fetch -q origin >> "$T/logs/fetch.log" 2>&1 || stop "start: fetch failed (logs/fetch.log)"
full=$(git -C "$GIT" rev-parse --verify "$COMMIT^{commit}") || stop "start: cannot resolve $COMMIT"
# speed.build reuses a venv by commit alone. Check its receipt against
# the actual files and recheck available quota on every invocation.
job build 16 24 env SPEED_T="$T" "$BUILDPY" -I -c '
import json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import speed

speed.GIT = Path(sys.argv[2])
commit = sys.argv[3]
speed.need(60)
if not (speed.T / "done/build").exists():
    speed.build("C224", commit)
v = speed.T / "venv-C224"
info = json.loads((v / "BUILD").read_text())
if info["arm"] != "C224" or info["commit"] != commit:
    sys.exit("wrong build receipt")
so, = v.glob("lib/python3.12/site-packages/snel/_core*.so")
if speed.sha(info["wheel"]) != info["wheel_sha256"] or speed.sha(so) != info["so_sha256"]:
    sys.exit("wheel or installed extension changed")
for name in ("python", "gemclean", "snel"):
    path = v / "bin" / name
    if not path.is_file() or not os.access(path, os.X_OK):
        sys.exit(f"missing executable: {path}")
' "$HERE/../speed-main-vs-070" "$GIT" "$full"

D=$T/smoke; P=smoke-; R=smoke.py; SIZE=1024; NITER=2000
if [ ! -e "$T/done/smoke" ]; then
  claim "$D" || stop "smoke: unclaimed $D"
  job smoke-cut 1 8 bash -euc 'make_copy copy_few "$@"' _ "$CUT" "$D/cut.ms"
  arm "$D/cut.ms"
  score
  drop "$D/cut.ms" blind selfcal casa score
  touch "$T/done/smoke"; log "the trial passed"
fi

D=$T/run; P=""; R=recipes.py; SIZE=4096; NITER=200000
claim "$D" || stop "run: unclaimed $D"
arm "$CUT"
final=$(state) || stop "end: cannot read cut"
[ "$final" = "$digest" ] || stop "end: the cut has changed"
score
result=$(sha256sum "$D/score/result.json" | cut -c1-12)
why="CHAIN-DONE: run/score/result.json $result"
log "$why"
