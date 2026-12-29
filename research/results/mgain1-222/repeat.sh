#!/bin/bash
# research/clean-mgain1-222.md, section 9: the same command again and again on field E.
#   W=new-directory PY=... SNEL=gemclean WSC=wsclean SRC=2-channel.ms ./repeat.sh   (as run.sh; about 2 GB)
set -eu
H=$(cd "$(dirname "$0")" && pwd)
export OPENBLAS_NUM_THREADS=1
[ ! -e "$W" ] || { echo "$W exists: give a new directory" >&2; exit 1; }
mkdir -p "$W/o/w" "$W/o/s"
"$PY" -I "$H/make_ms.py" "$SRC" "$W/E.ms" --ext 3
DEEP="-auto-threshold 3 -mgain 0.9"
MASK="-auto-mask 10 -auto-threshold 0.5"
one() { # tool arm repeat threads options
  local t=$1 n=$2-$3 j=$4; shift 4
  local cmd="$SNEL"; [ "$t" = w ] && cmd="$WSC -gridder wgridder -temp-dir $W/o"
  $cmd -size 1800 1800 -scale 2asec -weight briggs 0 -niter 1000000 -gain 0.1 -no-update-model-required -field 3 \
    -channel-range 0 1 -j "$j" "$@" -name "$W/o/$t/$n" "$W/E.ms" > "$W/o/$t/$n.log" 2>&1
  rm -f "$W/o/$t/$n"-psf.fits
}
score() { "$PY" "$H/repeat.py" "$W" "$1" "$2"; rm -f "$W/o/$1/$2"-*.fits; }
for j in 1 2 4; do
  for k in 1 2 3; do one s deep-j$j $k $j $DEEP; done; score s deep-j$j
done
for k in 1 2 3; do one w deep-j1 $k 1 $DEEP; done; score w deep-j1
for k in 1 2 3; do one w deep-j2 $k 2 $DEEP; done; score w deep-j2
for k in 1 2 3; do one w deep-j4-one-clean-thread $k 4 $DEEP -deconvolution-threads 1; done; score w deep-j4-one-clean-thread
for k in $(seq 40); do one w deep-j4 $k 4 $DEEP; done; score w deep-j4
for k in 1 2 3 4 5 6; do one w mask-mg1-j4 $k 4 $MASK -mgain 1; done; score w mask-mg1-j4
for k in 1 2 3 4 5 6; do one w mask-mg.99999-j4 $k 4 $MASK -mgain 0.99999; done; score w mask-mg.99999-j4
