#!/bin/bash
# research/clean-mgain1-222.md: make the MSs, run both tools, print the tables.
#   W=workdir PY=python-with-casacore+numba+astropy SNEL=gemclean WSC=wsclean SRC=2-channel.ms SRC8=8-channel.ms ./run.sh
# W must be a new directory: the script deletes the images it has scored. It needs about 10 GB there.
# The sources: examples/ts_p1_sim.py tsp1-noise DIR --ntime 450 --nchan 2 (and --nchan 8).
set -eu
H=$(cd "$(dirname "$0")" && pwd)
export OPENBLAS_NUM_THREADS=1
[ ! -e "$W" ] || { echo "$W exists: give a new directory" >&2; exit 1; }
mkdir -p "$W/o/w" "$W/o/s"
MASK="-auto-mask 10 -auto-threshold 0.5"
T="/usr/bin/time -f 'TIME wall %e user %U sys %S rss %M'"
one() { # tool ms name j options
  local t=$1 ms=$2 n=$3 j=$4; shift 4
  local cmd="$SNEL"; [ "$t" = w ] && cmd="$WSC -gridder wgridder -temp-dir $W/o"
  eval "$T" $cmd -size 1800 1800 -scale 2asec -weight briggs 0 -niter 1000000 -gain 0.1 -mgain 1 \
    -no-update-model-required -field 3 -channel-range 0 1 -j "$j" "$@" -name "$W/o/$t/$n" "$W/$ms.ms" > "$W/o/$t/$n.log" 2>&1
  rm -f "$W/o/$t/$n"-*dirty.fits "$W/o/$t/$n"-*psf.fits
}
regrid() { # ms name size: grid again what is left of the data after WSClean's own model of run `name`
  local o="-size $3 $3 -scale 2asec -field 3 -channel-range 0 1 -j 4 -gridder wgridder -temp-dir $W/o"
  $WSC -predict $o -name "$W/o/w/$2" "$W/$1.ms" > "$W/o/w/$2-predict.log" 2>&1
  $WSC -subtract-model -niter 0 -no-update-model-required -weight briggs 0 $o -name "$W/o/w/$2-regrid" "$W/$1.ms" \
    > "$W/o/w/$2-regrid.log" 2>&1
}
both() { one w "$@"; one s "$@"; }
mk() { "$PY" -I "$H/make_ms.py" "${S:-$SRC}" "$W/$1.ms" "${@:2}"; }
echo "== fields"
mk E --ext 3; mk E2 --ext 3 --seed 2; mk P; mk F --ext 3 --flat; mk C --ext 3 --gain 0.03
mk O --outside 0.5; mk M --ext 0.5 --scale 0.2 --noise 5; mk L --scale 0.02 --ext 0.1 --noise 2
mk R --ext 3 --stride 1; S=$SRC8 mk R8 --ext 3 --stride 2
for m in E E2 P F C O M L; do both $m $m-mg1 4 $MASK; both $m $m-mg.99999 4 $MASK -mgain 0.99999; done
for m in E F; do both $m $m-3600 4 $MASK -size 3600 3600; done
while read -r tag opts; do both E E-$tag 4 $MASK $opts; done <<'M'
mg.95 -mgain 0.95
mg.8 -mgain 0.8
masknmiter1 -auto-mask-nmiter 1
masknmiter4 -auto-mask-nmiter 4
single -major-iteration-mode single
threshold1.5 -auto-threshold 1.5
threshold3 -auto-threshold 3
mask5 -auto-mask 5
nmiter1 -nmiter 1
selfcal -mgain 0.9 -auto-mask 5 -auto-threshold 3
multiscale-mg1 -multiscale
multiscale-mg.9 -multiscale -mgain 0.9
joined-mg1 -channel-range 0 2 -channels-out 2 -join-channels
joined-mg.9 -channel-range 0 2 -channels-out 2 -join-channels -mgain 0.9
M
for g in 1 0.9; do both E E-nomask-mg$g 4 -auto-threshold 3 -mgain $g; done
echo "== logs (sigma and stop in mJy, beam in arcsec)"; for m in E E2 P F C O M L; do "$PY" "$H/logs.py" "$W" $m; done
echo "== truth"
for m in E E2 P F C O M L; do "$PY" "$H/truth.py" "$W" $m:w/$m-mg1 $m:w/$m-mg.99999 $m:s/$m-mg1; done
for g in 1 0.9; do "$PY" "$H/truth.py" "$W" E:w/E-nomask-mg$g E:s/E-nomask-mg$g; done
echo "== same model"
for m in E F; do
  regrid $m $m-mg1 1800; regrid $m $m-3600 3600
  "$PY" "$H/same_model.py" "$W" $m-mg1 $m-3600
done
rm -f "$W"/o/?/*.fits # about 10 GB
echo "== one thread"
CUBE="-channel-range 0 8 -channels-out 8"
for k in 1 2 3; do
  one w R8 cube-mg1-$k 1 $MASK $CUBE
  one w R8 cube-mg.99999-$k 1 $MASK $CUBE -mgain 0.99999
  one s R8 cube-$k 1 $MASK $CUBE
  rm -f "$W"/o/?/cube-*.fits
done
one s R8 one-R8 1 $MASK; one s R one-1 1 $MASK; one s R beam-no-w 1 $MASK -beam-no-w
grep -H TIME "$W"/o/?/cube-*.log "$W"/o/s/one-1.log "$W"/o/s/beam-no-w.log | sed "s#$W/o/##"
for f in cube-mg1-{1,2,3} cube-mg.99999-{1,2,3}; do echo "$f"; grep -A9 "Job timings" "$W/o/w/$f.log"; done
"$PY" "$H/seconds.py" "$W"/o/s/cube-[123]-report.json "$W"/o/s/{one-R8,one-1,beam-no-w}-report.json
grep -h "^beam\|major cycles" "$W"/o/s/one-1.log "$W"/o/s/beam-no-w.log
"$PY" "$H/truth.py" "$W" R:s/one-1 R:s/beam-no-w
