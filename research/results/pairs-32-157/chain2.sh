#!/usr/bin/env bash
# #32 and #157 time and memory pairs on nash: main 3e3cedac3 against 72c1b796 (before both), dev-img-3k, exclusive -j16, 3 rounds, arm order rotated.
set -u
T=/home/gijs/rang-data/outputs/20261229-pairs32
MS=/home/gijs/rang-data/dev-fixtures/dev-img-3k/dev-img-3k.ms
L="python3 /home/gijs/Github/rang/tools/heavy_lock.py run"
NI="nice -n 19 ionice -c3"
cd "$T"; mkdir -p logs runs2
log() { echo "$(date -Is) $*" >> "$T/chain.log"; }
build() { # name commit
  local n=$1 c=$2; local W=$T/src-$n
  [ -e $T/venv-$n/bin/gemclean ] && return 0
  git -C /home/gijs/Github/rang fetch -q origin && git -C /home/gijs/Github/rang worktree add --detach $W $c >> logs/build-$n.log 2>&1 || return 1
  ( cd $W && $L --slots 8 --mem 16 -- $NI env RUSTFLAGS="-C target-cpu=x86-64" uv tool run --from maturin==1.16.0 maturin build --release --locked --out $T/wheel-$n --interpreter /usr/bin/python3 ) >> logs/build-$n.log 2>&1 || return 1
  uv venv -q -p /usr/bin/python3 $T/venv-$n >> logs/build-$n.log 2>&1 && uv pip install -q -p $T/venv-$n/bin/python --index-url https://pypi.org/simple $T/wheel-$n/*.whl >> logs/build-$n.log 2>&1
}
log "try2 (try1: field 0 has no rows and IQUV needs -no-update-model-required) start quota $(quota -w | awk '/^\//{print int($2/1048576)}') G"
build main 3e3cedac3; log "built main rc=$?"
build base 72c1b796; log "built base rc=$?"
COMMON="-size 3072 3072 -scale 3asec -field 3 -data-column CORRECTED_DATA -no-update-model-required -channels-out 8 -join-channels -mgain 0.9 -auto-mask 5 -auto-threshold 3 -niter 20000 -j 16"
declare -A ARG=( [I]="-pol I" [Ir]="-pol I -reorder" [Q]="-pol IQUV -join-polarizations" )
ARMS=("base I" "main I" "main Ir" "base Q" "main Q")
for r in 1 2 3; do
  n=${#ARMS[@]}
  for k in $(seq 0 $((n-1))); do
    set -- ${ARMS[$(( (k + r - 1) % n ))]}; b=$1; a=$2; R=runs2/$b-$a-r$r; mkdir -p $R/tmp
    s=$(date +%s.%N)
    $L -- /usr/bin/time -v $NI $T/venv-$b/bin/gemclean $COMMON ${ARG[$a]} -temp-dir $T/$R/tmp -name $T/$R/g $MS > $R/log.txt 2> $R/time.txt; rc=$?
    w=$(grep "Elapsed (wall" $R/time.txt | awk '{print $NF}'); m=$(grep "Maximum resident" $R/time.txt | awk '{print $NF}'); u=$(grep -E "^\s+(User|System) time" $R/time.txt | awk '{s+=$NF} END {print s}')
    ( cd $R && sha256sum g-*.fits > sha256.txt 2>/dev/null ); rmdir $R/tmp 2>/dev/null
    log "run $b $a r$r rc=$rc wall=$w cpu=${u}s maxrss_kB=$m"
  done
done
log "CHAIN-DONE"
