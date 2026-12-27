#!/bin/bash
# SPDX-License-Identifier: MIT
# caracal-rows-605 (research/caracal-rows-605.md) on nash. Usage:
#   setsid nohup nice -n 19 ionice -c3 bash chain.sh COMMIT ROW... < /dev/null > /dev/null 2>&1 &
# COMMIT: the snelkat commit to measure. ROW: S, C, T, F in any choice; T needs C, F needs T,
# in this call or an earlier one. `smoke` alone runs C and the first half of T on a short cut.
# Every hold is shared: no time measured here is used. Steps that finished are not run again.
# Deletes only its own temporary Measurement Sets, after what is read from them is saved.
set -u
COMMIT=${1:?COMMIT}; shift
ROWS=" ${*:?ROW} "
HERE=$(cd "$(dirname "$0")" && pwd)
O=/home/gijs/rang-data/outputs
export ROWS605_T=${ROWS605_T:-$O/20261229-rows605}
R=R1; CAL_PICKS="1:0 2:2 3:0 5:0 6:0 7:2 8:0 10:0"; TGT_PICKS="1:1 2:1 3:1 5:1 6:1 7:0 8:1 10:1"
if [ "$ROWS" = " smoke " ]; then
  export ROWS605_T=$O/20261229-rows605-smoke; ROWS=" C T "; R=X0; SMOKE=smoke
  CAL_PICKS="1:8 2:2 3:0 5:0 6:5 7:2 8:5 10:8"; TGT_PICKS="1:1 2:1 3:1 5:1 6:1 7:40 8:1 10:1"
fi
T=$ROWS605_T
H=$(realpath "$HERE/../caracal-compare-430")
S=$O/20261214-caracal-compare-S0
D=/home/gijs/rang-data/uhf-s/ms/1752418159.ms
R2=$O/20261216-caracal-compare-R2/runs
CARACAL=/home/gijs/rang-data/oracles/caracal-1.2.2
export PY=$S/venv/bin/python BPY=$S/bdsf-venv/bin/python CLEARCAL=1
V=$T/venv-R605; M="$V/bin/python -I $HERE/rows605.py"
LOCK="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
mkdir -p "$T/logs" "$T/cfg" "$T/post" "$T/S" "$T/done"
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
why="chain exited before its end"
trap 'echo "$(date -Is) $why" >> "$T/DONE"' EXIT
stop() { why="STOPPED: $*"; log "$why"; exit 1; }
want() { [[ $ROWS == *" $1 "* ]]; }
job() {  # NAME SLOTS MEM_GB COMMAND...: once, in a shared hold
  local n=$1 slots=$2 mem=$3 rc; shift 3
  [ -f "$T/done/$n" ] && return 0
  log "start $n"
  $LOCK --slots "$slots" --mem "$mem" -- $NI "$@" >> "$T/logs/$n.log" 2>&1; rc=$?
  log "end $n rc=$rc"; [ $rc = 0 ] && touch "$T/done/$n"
  return $rc
}
must() { job "$@" || stop "$1"; }
cut_ms() { rm -rf "$2.part"; "$PY" "$H/cut.py" "$D" "$2.part" $1 && mv "$2.part" "$2"; }
arm_k() { "$H/timed.sh" "$R" K "$T"; }
export -f cut_ms arm_k; export H D R T PY
id=$([ "$R" = X0 ] && echo d-cut || echo 1752418159)
log "ROWS605-START commit $COMMIT rows$ROWS harness $(git -C "$HERE" rev-parse HEAD)"
git -C /home/gijs/Github/rang fetch -q origin >> "$T/logs/fetch.log" 2>&1
must build 16 24 env SPEED_T="$T" "$PY" -I -c \
  "import sys; sys.path.insert(0, '$HERE/../speed-main-vs-070'); import speed; speed.build('R605', '$COMMIT')"
cp "$V/BUILD" "$T/build.json"
strategy=$(find "$CARACAL/venv" -name firstpass_UHF.yaml | head -1)
if want F; then
  [ -n "$strategy" ] || stop "no firstpass_UHF.yaml in CARACal's installation"
  cp "$strategy" "$T/cfg/"; sha256sum "$T/cfg/firstpass_UHF.yaml" > "$T/cfg/strategy.sha256"
fi
must configs 1 4 $M configs "$T/cfg" "$T/cfg/firstpass_UHF.yaml"

# ---- S: R2's saved solutions -------------------------------------------------------------------
if want S; then
  $M preflight S >> "$T/chain.log" 2>&1 || stop "preflight S"
  must S 1 8 $M solutions "$R2/K/output/caltables" "$R2/R/run/calibrate" "$T/S/solutions.json"
fi

# ---- C: calibration of block D -------------------------------------------------------------------
if want C && [ ! -f "$T/done/C" ]; then
  [ -f "$T/done/cut-cal" ] || $M preflight "${SMOKE:-C}" >> "$T/chain.log" 2>&1 || stop "preflight C"
  mkdir -p "$T/K/msdir" "$T/R"
  must cut-cal 1 16 bash -c "cut_ms '$CAL_PICKS' '$T/K/msdir/$id.ms'"
  # k.sh would copy the whole block over a missing input: its place is taken by the cut
  mkdir -p "$T/K/out"; [ -s "$T/K/out/steps.tsv" ] || printf 'stage\t0\t0\t0\n' > "$T/K/out/steps.tsv"
  must copy-cal 1 8 cp -a "$T/K/msdir/$id.ms" "$T/R/cal.ms"
  must K-cal 16 160 env K_STOP=B TAG=-cal bash -c arm_k
  must R-cal 16 140 bash "$HERE/r605.sh" cal "$T" "$V" "$R" "$T/cfg"
  job antennas 1 16 $M antennas "$T/K/msdir/$id-cal.ms" "$T/post/antennas.json" J1939-6342 J1609+2641
  [ -f "$T/post/antennas.json" ] || stop antennas
  must solutions 1 16 $M solutions "$T/K/output/caltables" "$T/R/run/calibrate" "$T/post/solutions.json"
  must calrows 4 32 $M calrows "$T/K/msdir/$id-cal.ms" "$T/R/cal.ms" "$T/post/calrows.json" J1939-6342 J1609+2641
  # CARACal's flags as its flag worker left them, for row F (the flag version, rows as in the MS)
  v=$(ls -d "$T/K/msdir/$id-cal.ms.flagversions"/flags.*_flag_after | head -1)
  must K-flags-cal 1 32 $M save-flags "$T/K/msdir/$id-cal.ms" "$T/post/K-flags-cal.npz" J1939-6342 J1609+2641 --table "$v"
  $M remove "$T/R/cal.ms" "$T/R/cal.ms.flagversions" "$T/K/msdir/$id.ms" >> "$T/chain.log" 2>&1
  touch "$T/done/C"; $M score >> "$T/chain.log" 2>&1
fi
enough() { grep -q '"enough": true' "$T/post/antennas.json"; }

# ---- T: scan 7 to the final image ------------------------------------------------------------------
if want T && [ ! -f "$T/done/T" ]; then
  [ -f "$T/done/C" ] || stop "T needs C"
  [ -n "${SMOKE:-}" ] || enough || stop "CARACal kept too few antennas (post/antennas.json)"
  [ -f "$T/done/cut-target" ] || $M preflight "${SMOKE:-T}" >> "$T/chain.log" 2>&1 || stop "preflight T"
  must cut-target 1 16 bash -c "cut_ms '$TGT_PICKS' '$T/K/msdir/$id.ms'"
  must K-split 16 160 env K_PREP=1 TAG=-split bash -c arm_k
  $M remove "$T/K/msdir/$id-cal.ms" "$T/K/msdir/$id-cal.ms.flagversions" >> "$T/chain.log" 2>&1
  # CARACal's obsconf reads its input again at self-calibration, so snelkat takes the cut after that
  if [ -z "${SMOKE:-}" ]; then
    must K-selfcal 16 160 bash -c arm_k
    $M remove "$T/K/msdir/$id-ILTJ153010-corr.ms" "$T/K/msdir/$id-ILTJ153010-corr.ms.flagversions" >> "$T/chain.log" 2>&1
  fi
  [ -d "$T/R/raw.ms" ] || [ -f "$T/done/R-target" ] || mv "$T/K/msdir/$id.ms" "$T/R/raw.ms"
  must R-target 16 64 bash "$HERE/r605.sh" target "$T" "$V" "$R" "$T/cfg"
  must R-k-flags 2 32 bash "$HERE/r605.sh" k-flags "$T" "$V" "$R" "$T/cfg"
  $M remove "$T/R/raw.ms" "$T/R/raw.ms.flagversions" >> "$T/chain.log" 2>&1
  if [ -n "${SMOKE:-}" ]; then
    $M remove "$T/R/target.ms" "$T/K/target-flagged.ms" "$T/K/msdir/$id-ILTJ153010-corr.ms" >> "$T/chain.log" 2>&1
    why="CHAIN-DONE: smoke"; log "$why"; exit 0
  fi
  must Q 16 110 "$H/timed.sh" "$R" Q "$T"
  must post-kq 16 64 env FLOOR="$H/R0s/post/bounds.json" "$H/post.sh" "$R" "$T" kq
  # Frozen before snelkat images anything: its hash is in the log ahead of R-selfcal's start.
  log "bounds $(sha256sum "$T/post/bounds.json")"
  $M remove "$T/Q/run.ms" "$T/post/score-K.ms" "$T/post/score-Q.ms" >> "$T/chain.log" 2>&1
  must R-selfcal 16 70 bash "$HERE/r605.sh" selfcal "$T" "$V" "$R" "$T/cfg"
  must post-r 16 64 "$H/post.sh" "$R" "$T" r
  must K-flags-target 1 16 $M save-flags "$T/K/target-flagged.ms" "$T/post/K-flags-target.npz" ILTJ153010
  $M remove "$T/R/run.ms" "$T/R/run.ms.flagversions" "$T/R/target.ms" "$T/post/score-R.ms" "$T/K/target-flagged.ms" >> "$T/chain.log" 2>&1
  touch "$T/done/T"; $M score >> "$T/chain.log" 2>&1
fi

# ---- F: snelkat's own flags -------------------------------------------------------------------------
if want F && [ ! -f "$T/done/F" ]; then
  [ -f "$T/done/T" ] || stop "F needs T"
  [ -f "$T/done/own-cut-cal" ] || $M preflight F >> "$T/chain.log" 2>&1 || stop "preflight F"
  W=$T/own; mkdir -p "$W/R" "$W/post"
  must own-cut-cal 1 16 bash -c "cut_ms '$CAL_PICKS' '$W/R/cal.ms'"
  must own-cut-target 1 16 bash -c "cut_ms '$TGT_PICKS' '$W/R/raw.ms'"
  must own-flag 16 140 bash "$HERE/r605.sh" own-flag "$W" "$V" "$R" "$T/cfg"
  must own-flags-cal 1 32 $M save-flags "$W/R/cal.ms" "$W/flags-cal.npz" J1939-6342 J1609+2641
  must own-compare-cal 1 16 $M flags "$T/post/K-flags-cal.npz" "$W/flags-cal.npz" "$W/flags-calibrators.json"
  must own-cal 16 140 bash "$HERE/r605.sh" own-cal "$W" "$V" "$R" "$T/cfg"
  $M remove "$W/R/cal.ms" "$W/R/cal.ms.flagversions" >> "$T/chain.log" 2>&1
  must own-target 16 64 bash "$HERE/r605.sh" target "$W" "$V" "$R" "$T/cfg"
  must own-flags-target 1 16 $M save-flags "$W/R/target.ms" "$W/flags-target.npz" ILTJ153010
  must own-compare-target 1 16 $M flags "$T/post/K-flags-target.npz" "$W/flags-target.npz" "$W/flags-target.json"
  $M remove "$W/R/raw.ms" "$W/R/raw.ms.flagversions" >> "$T/chain.log" 2>&1
  must own-selfcal 16 70 bash "$HERE/r605.sh" selfcal "$W" "$V" "$R" "$T/cfg"
  ln -sfn "$T/K" "$W/K"; ln -sfn "$T/Q" "$W/Q"
  for a in K Q; do cp "$T/post/$a.npz" "$T/post/"[FN]-$a.json "$T/post/cat-$a.json" "$W/post/"; done
  cp "$T/post/sources.json" "$T/post/bounds.json" "$W/post/"
  must own-post 16 64 "$H/post.sh" "$R" "$W" r
  $M remove "$W/R/run.ms" "$W/R/run.ms.flagversions" "$W/R/target.ms" "$W/post/score-R.ms" >> "$T/chain.log" 2>&1
  touch "$T/done/F"
fi
$M score >> "$T/chain.log" 2>&1 || stop score
why="CHAIN-DONE: result.json $(sha256sum "$T/result.json" | cut -c1-12)"; log "$why"
