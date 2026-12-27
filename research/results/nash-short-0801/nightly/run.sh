#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# #406. As tools/bench_nightly.sh, with an idle check, per-copy quota
# checks and a private repository so no checkout or ref in ~/Github moves.
set -euo pipefail
umask 077
export PATH="/home/gijs/.local/bin:/home/gijs/.cargo/bin:/usr/local/bin:/usr/bin:/bin"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1 GIT_TERMINAL_PROMPT=0
export RANG_HEAVY_LOCK=/home/gijs/rang-data/locks/heavy
unset PYTHONPATH UV_INDEX UV_INDEX_URL UV_EXTRA_INDEX_URL
unset RAYON_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS OMP_NUM_THREADS
export repo=/home/gijs/Github/rang root=/home/gijs/rang-data/outputs/bench-nightly
export tree="$root/main" guard="$repo/research/results/nash-short-0801/nightly/guard.py"
[[ $(realpath -m "$root") == "$root" ]]
mkdir -p "$root"
cd "$root"
exec 3>&2 >>nightly.log 2>&1
skip() { echo "$(date -Is) SKIP $*"; exit 0; }
exec 9>>nightly.lock
flock -n 9 || skip "previous nightly still running"
lock=(python3 "$repo/tools/heavy_lock.py")
idle() {
    local status
    status=$("${lock[@]}" status) || skip "heavy_lock status unavailable"
    echo "$status"
    python3 -I -B "$guard" idle <<<"$status" || skip "host busy or queued before $1"
}
idle build
export weekday run
weekday=$(date +%u)
run=$(mktemp -d "$root/$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
echo "$(date -Is) start $run"
exec >>"$run/nightly.log" 2>&1
finish() {
    local rc=$?
    echo "$(date -Is) finished status=$rc" | tee -a "$root/nightly.log"
    if (( rc )); then
        echo "bench-nightly: status $rc, see $run/nightly.log" >&3
        if [[ -s $run/report.md ]]; then cat "$run/report.md" >&3; fi
    fi
}
trap finish EXIT
export TMPDIR="$run" CARGO_HOME="$root/cargo" RUSTUP_HOME=/home/gijs/.rustup
export UV_DEFAULT_INDEX=https://pypi.org/simple UV_CACHE_DIR="$root/uv" UV_NO_CONFIG=1
export UV_PYTHON_INSTALL_DIR="$root/python" XDG_CACHE_HOME="$root/cache"
build_main() {
    echo 'nash, shared'
    python3 -I -B "$guard" 32
    if [[ ! -e $tree ]]; then git init -q "$tree"; fi
    [[ $(realpath "$tree") == "$tree" && -d $tree/.git && ! -L $tree/.git ]]
    cd "$tree"
    if git rev-parse -q --verify HEAD; then
        git diff --quiet HEAD --
        if git symbolic-ref -q HEAD; then exit 2; fi
    fi
    git fetch --no-tags --depth=1 "$(git -C "$repo" remote get-url origin)" refs/heads/main
    python3 -I -B "$guard" 32
    git switch --detach FETCH_HEAD
    git rev-parse HEAD >"$run/commit"
    export HOME="$root" VIRTUAL_ENV="$tree/.venv" CARGO_BUILD_JOBS=4 RUSTUP_TOOLCHAIN=1.100.1
    if [[ ! -x .venv/bin/python ]]; then uv venv -p 3.12 .venv; fi
    uv pip install --python .venv/bin/python -r pyproject.toml maturin==1.16.0
    .venv/bin/python -m maturin develop --release --locked --uv
}
measure_main() {
    echo 'nash, exclusive'
    cd "$tree"
    [[ $(git rev-parse HEAD) == "$(<"$run/commit")" ]]
    git diff --quiet HEAD --
    export HOME="$root" PATH="$tree/.venv/bin:$PATH"
    export RAYON_NUM_THREADS=8 OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8
    local fixtures=(dev-smoke) fixture out rc status=0
    local history=(.venv/bin/python tools/bench_history.py --history "$root/history.jsonl")
    if [[ $weekday == 7 ]]; then fixtures+=(dev-cal dev-img-3k); fi
    for fixture in "${fixtures[@]}"; do
        out="$run/$fixture"
        rc=0
        python3 -I -B "$guard" 80 "$fixture"
        .venv/bin/python tools/dev_bench.py "$fixture" --threads 8 --out "$out" \
            --fixtures /home/gijs/rang-data/dev-fixtures \
            --d-cfg /home/gijs/rang-data/outputs/uhf-gate-20261126/D/cfg \
            --snel-cli "$tree/.venv/bin/snel" || rc=$?
        "${history[@]}" record "$out/bench.json" --host nash || rc=2
        if (( rc )); then status=2; fi
    done
    "${history[@]}" report >"$run/report.md" || {
        rc=$?
        if (( ! status )); then status=$rc; fi
    }
    exit "$status"
}
export -f build_main measure_main
timeout --kill-after=1m 2h "${lock[@]}" run --slots 4 --mem 8 -- \
    nice -n 19 ionice -c3 bash -euo pipefail -c build_main
idle timing
timeout --kill-after=1m 4h "${lock[@]}" run -- \
    nice -n 19 ionice -c3 bash -euo pipefail -c measure_main
