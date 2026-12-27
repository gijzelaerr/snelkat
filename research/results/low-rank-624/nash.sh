#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The real MeerKAT case of research/low-rank-beam-624.md: ESO 137-006 on nash.
#   ROOT624=<new run root> heavy_lock.py run --slots 16 --mem 64 -- nice -n 19 ionice -c3 bash nash.sh
# Not timed, so a shared hold will do. Reads the MS and never writes it. SNELPY: a python with
# NumPy, SciPy and astropy. It leaves score.json and gemclean's log and report; the trace, the PSFs
# and the images (about 25 GB) are removed when the score has been written.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
: "${ROOT624:?a new run root}" "${SNELPY:?python with scipy and astropy}"
MS=${MS624:-$HOME/rang-data/outputs/dev-img-eso-src/eso137-lband-B.ms}
[ -d "$MS" ] || MS=$HOME/rang-data/batch-set/eso137-l/eso137-lband-B.ms
[ -d "$MS" ] || { echo "no ESO 137-006 MS; give MS624" >&2; exit 1; }
J=${J624:-16}
mkdir "$ROOT624" "$ROOT624/trace" "$ROOT624/replay"
export CARGO_TARGET_DIR=$ROOT624/target
git -C "$H" worktree add --detach "$ROOT624/src" HEAD
git -C "$ROOT624/src" apply "$H/trace.patch"
(cd "$ROOT624/src/core" && cargo build --release --bin gemclean)
LOWRANK_DIR=$ROOT624/trace "$CARGO_TARGET_DIR/release/gemclean" -name "$ROOT624/img" \
  -size 4096 4096 -scale 1.5asec -weight briggs 0.5 -data-column CORRECTED_DATA -field 1 \
  -niter 1000000 -mgain 0.8 -auto-mask 5 -auto-threshold 3 -multiscale -channels-out 8 -join-channels \
  -fit-spectral-pol 2 -no-update-model-required -j "$J" -replay-dump "$ROOT624/replay" "$MS" \
  > "$ROOT624/gemclean.log" 2>&1
LOOPS=$(find "$ROOT624/trace" -name 'loop*' | wc -l)
EVERY=$(((LOOPS + 79) / 80)) # about 80 loops
OMP_NUM_THREADS=$J taskset -c "$(seq -s, 5 2 35)" "$SNELPY" "$H/score.py" "$ROOT624/trace" \
  "$ROOT624/replay" "$ROOT624/score.json" "$EVERY" > "$ROOT624/score.log"
tail -1 "$ROOT624/score.log"
git -C "$H" worktree remove --force "$ROOT624/src"
rm -r "$ROOT624/trace" "$ROOT624/replay" "$ROOT624/target"
rm "$ROOT624"/img-*.fits
