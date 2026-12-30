#!/usr/bin/env bash
# #157 diagnostic: main 3e3cedac3, joined Stokes I on dev-img-3k, with and without -reorder, stage trace and w-gridder phase timings. Exclusive -j16. Not a timing claim.
set -u
P=/home/gijs/rang-data/outputs/20261229-pairs32
T=/home/gijs/rang-data/outputs/20261230-prof157
L="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
MS=/home/gijs/rang-data/dev-fixtures/dev-img-3k/dev-img-3k.ms
COMMON="-size 3072 3072 -scale 3asec -field 3 -data-column CORRECTED_DATA -no-update-model-required -channels-out 8 -join-channels -mgain 0.9 -auto-mask 5 -auto-threshold 3 -niter 20000 -j 16 -pol I"
log() { echo "$(date -Is) $*" >> $T/chain.log; }
log start
for arm in plain reorder; do
  R=$T/$arm; mkdir -p $R/tmp; X=""; [ $arm = reorder ] && X="-reorder"
  SNEL_GEMCLEAN_TRACE=1 SNEL_WGRIDDER_TIMING=1 $L -- /usr/bin/time -v $NI $P/venv-main/bin/gemclean $COMMON $X -temp-dir $R/tmp -name $R/g $MS > $R/log.txt 2> $R/stderr.txt; rc=$?
  log "run $arm rc=$rc wall=$(grep "Elapsed (wall" $R/stderr.txt | awk "{print \$NF}")"
done
log DONE
