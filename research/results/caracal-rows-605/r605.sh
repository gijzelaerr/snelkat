#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# caracal-rows-605, arm R (snelkat): caracal-compare-430/r.sh in parts, so that calibrators and
# target can stand in two Measurement Sets and each part's copies can go before the next.
# Usage: r605.sh PART ROOT VENV ROW CONFIG_DIR
#   cal       CARACal's calibrator flags copied into ROOT/R/cal.ms, then calibrate and apply
#   own-flag  snelkat's own flag stage on ROOT/R/cal.ms and ROOT/R/raw.ms
#   own-cal   calibrate and apply on ROOT/R/cal.ms with those flags
#   target    snelkat's tables applied to ROOT/R/raw.ms, target split and averaged as r.sh does
#   k-flags   CARACal's target flags copied into the split target (not for its own flags)
#   selfcal   held-out channels flagged, then self-calibration and imaging
set -euo pipefail
export H=$(realpath "$(dirname "$(realpath "$0")")/../caracal-compare-430")
source "$H/common.sh"
part=$1; root=$(realpath "$2"); venv=$3; r=$4; cfg=$5
run=$root/R; out=$run/out; steps=$out/steps.tsv; mkdir -p "$out" "$run/models"
me=$(dirname "$(realpath "$0")"); snel=$venv/bin/snel; id=$(basename "$(row "$r" source_ms)" .ms)
target=$(row "$r" fields.target); cals=$(row "$r" fields.fcal),$(row "$r" fields.gcal)
case $part in
  cal|own-flag|own-cal)
    m=$(find "$CARACAL/venv" -name '1934-collapsed-uhf-cat.txt' | head -1)
    cp "$m" "$run/models/"; sha256sum "$run/models/1934-collapsed-uhf-cat.txt" > "$out/model.sha256"
    cp "$cfg"/*.yaml "$run/" ;;
esac
case $part in
  cal)
    step flags-cal "$PY" "$H/flagcopy.py" copy "$root/K/msdir/$id-cal.ms" "$run/cal.ms" "$out/flags-cal.json" --fields "$cals"
    step run "$snel" run --run-dir "$run/run" "$run/1gc.yaml" "$run/cal.ms" ;;
  own-flag)
    step flag-cal "$snel" run --run-dir "$run/run" "$run/own-flag.yaml" "$run/cal.ms"
    step flag-target "$snel" run --run-dir "$run/run-target" "$run/own-flag.yaml" "$run/raw.ms" ;;
  own-cal)
    step run "$snel" run --run-dir "$run/run" "$run/own-1gc.yaml" "$run/cal.ms" ;;
  target)
    step apply "$venv/bin/python" "$me/rows605.py" apply-target "$cfg/1gc.yaml" "$run/run/calibrate" "$run/raw.ms"
    avg=$(row "$r" chan_avg)
    step split casa "$run" "from casatasks import mstransform; mstransform(vis='$run/raw.ms', outputvis='$run/target.ms', field='$target', datacolumn='corrected', chanaverage=$([ "$avg" -gt 1 ] && echo True || echo False), chanbin=$avg, keepflags=True)"
    step weights casa "$run" "from casatasks import initweights; initweights(vis='$run/target.ms', wtmode='ones', dowtsp=True)" ;;
  k-flags)
    step flags-target "$PY" "$H/flagcopy.py" copy "$root/K/target-flagged.ms" "$run/target.ms" "$out/flags-target.json" --fields "$target" ;;
  selfcal)
    [ -d "$run/run.ms" ] || step heldout "$PY" "$S65/prep.py" arm "$run/target.ms" "$run/run.ms"
    cp "$cfg/selfcal.yaml" "$run/selfcal.yaml"
    step selfcal "$snel" selfcal --run-dir "$run/selfcal" "$run/selfcal.yaml" "$run/run.ms" ;;
  *) echo "part $part"; exit 2 ;;
esac
