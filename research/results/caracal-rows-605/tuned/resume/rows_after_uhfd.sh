#!/bin/bash
# SPDX-License-Identifier: MIT
# 2027-01-01: on nash, detached, outside any hold. Waits for uhf-d to end in the
# after-rows sequencer (20261231-after-rows.sh), then for room for row C under
# rows605.py's own guard (used + 450 GB <= 9,500 GB), then starts rows_resume.py run.
# Reads only until then; deletes nothing. Checks every 30 min for at most 7 days.
set -u
[[ $(hostname -s) == nash && -z ${RANG_HEAVY_LOCK_HELD:-} ]] || exit 2
here=$(cd "$(dirname "$0")" && pwd)
sha=5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b
O=$HOME/rang-data/outputs
SEQ_LOG=$O/20261231-after-rows.log
export TUNED_MODE=chain
export ROOT="$O/20261230-caracal-tuned/$sha"
LOG=$ROOT/rows-waiter.log
export PY="$O/20261214-caracal-compare-S0/venv/bin/python"
export BPY="$O/20261214-caracal-compare-S0/bdsf-venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
export RANG_HEAVY_LOCK=$HOME/rang-data/locks/heavy
export OMP_NUM_THREADS=16 OPENBLAS_NUM_THREADS=16 MKL_NUM_THREADS=16 NUMBA_NUM_THREADS=16 RAYON_NUM_THREADS=16
unset PYTHONPATH PYTHONHOME FAIR_MS PDEC PREO TMPD AMN H CASA CARACAL CARACAL_IMAGES K_STOP K_PREP
unset APPTAINER_BIND APPTAINER_BINDPATH SINGULARITY_BIND SINGULARITY_BINDPATH
unset RESERVE_KIB BUDGET_DIR BUDGET_END TIME_BIN TAG
log() { echo "$(date -Is) $*" >> "$LOG"; }
used_gib() { quota -w | awk '/^\// {sub(/\*$/, "", $2); if ($2 ~ /^[0-9]+$/) print int($2 / 1048576); exit}'; }
# The sequencer started 2026-12-31 07:46 as this pid; its log holds that one run only.
SEQ_PID=448458
seq_alive() { [ -d /proc/$SEQ_PID ] && tr '\0' ' ' < /proc/$SEQ_PID/cmdline | grep -q "20261231-after-rows.sh"; }
log "waiting for uhf-d to end in $SEQ_LOG"
state=
for i in $(seq 1 336); do
  if ! seq_alive; then
    starts=$(grep -c "start uhf-d into" "$SEQ_LOG")
    last=$(tail -n 1 "$SEQ_LOG")
    if [ "$starts" = 1 ] && [[ $last == *" uhf-d rc=0" ]] && grep -A1000000 "start uhf-d into" "$SEQ_LOG" | grep -q "uhf-d rc=0"; then
      state=uhfd
    else
      log "sequencer ended without one clean uhf-d (starts=$starts, last: $last); not starting"; exit 3
    fi
    break
  fi
  sleep 1800
done
[ "$state" = uhfd ] || { log "uhf-d still running after 7 days; not starting"; exit 3; }
log "uhf-d ended: $last"
for i in $(seq 1 336); do
  used=$(used_gib)
  if [[ $used =~ ^[0-9]+$ ]] && (( used + 450 <= 9500 )); then break; fi
  [ "$used" = "${seen:-}" ] || log "used ${used:-unknown} GiB, row C needs at most 9050; waiting"
  seen=$used; used=
  sleep 1800
done
[ -n "$used" ] || { log "no room for row C after 7 days; not starting"; exit 4; }
cd "$here" || { log "no $here"; exit 5; }
nice -n 19 ionice -c3 "$PY" -Bu rows_resume.py check >> "$LOG" 2>&1 || { log "resume checks refused; not starting"; exit 5; }
log "used $used GiB; starting rows C, K, U, target, F"
setsid nohup nice -n 19 ionice -c3 "$PY" -Bu rows_resume.py run < /dev/null > "$ROOT/rows.log" 2>&1 &
log "rows pid $!, log $ROOT/rows.log"
