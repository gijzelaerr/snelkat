#!/bin/bash
# SPDX-License-Identifier: MIT
# Amendment 12's build, scoped to this run. Keep the stock cab's runscript,
# Python entry point and libraries. Compile in a separate writable sandbox.
set -euo pipefail
here=$(cd "$(dirname "$(realpath "$0")")" && pwd)
old=$HOME/rang-data/oracles/caracal-1.2.2
pr=c2e268b323e0ede545d94cd2d7b5ff36e1b777fd
cd "$ROOT/caracal-1717"
mkdir images src
export UV_NO_CONFIG=1 UV_INDEX_URL=https://pypi.org/simple
unset UV_DEFAULT_INDEX UV_EXTRA_INDEX_URL UV_INDEX UV_FIND_LINKS PIP_INDEX_URL PIP_EXTRA_INDEX_URL
git -C "$HOME/Github/caracal" archive "$pr" | tar -x -C src
echo "$pr" > source-commit.txt
grep -v '^caracal' "$old/venv.freeze.txt" > constraints.txt
uv venv --python /usr/bin/python3.12 venv
uv pip install --python venv/bin/python -r constraints.txt
# U only. Extend #1717 in the private archive, in both calibrate and restore.
venv/bin/python - <<'PY'
import re
from pathlib import Path

schema = Path("src/caracal/schema/selfcal_schema.yml")
worker = Path("src/caracal/workers/selfcal_worker.py")
spec, keys = re.subn(
    r"""(?m)^( +)['"]?dist_nthread['"]?:""",
    r"\1dist_pin: {type: str, required: false, example: '0', desc: 'Empty disables CubiCal pinning.'}\n\g<0>",
    schema.read_text(),
)


def forward(match):
    # Use CubiCal's explicit None token so the empty value survives the cab.
    line = match[0].rstrip().removesuffix(",")
    line = line.replace("dist-nthread", "dist-pin").replace("dist_nthread", "dist_pin")
    comma = "," if line.lstrip().startswith(("'", '"')) else ""
    return line + ' or "None"' + comma + "\n" + match[0]


code, calls = re.subn(
    r"""(?m)^ +[^\n#]*['"]dist-nthread['"]\]?\s*[:=]\s*[^\n#]*dist_nthread[^\n#]*""",
    forward,
    worker.read_text(),
)
if (keys, calls) != (1, 2):
    raise ValueError(f"unexpected #1717 schema/worker matches: {keys}, {calls}")
compile(code, str(worker), "exec")
schema.write_text(spec)
worker.write_text(code)
PY
uv pip install --python venv/bin/python --no-deps ./src
# U only. Stimela 1.8.4's cubical cab types dist-pin as int, which cannot carry CubiCal's
# "None" (no pinning; cubical/tools/parsets.py maps the string "None" to None). Allow str too.
venv/bin/python - <<'PY'
import hashlib
import json
from pathlib import Path

import stimela

cab = Path(stimela.__file__).parent / "cargo/cab/cubical/parameters.json"
before = hashlib.sha256(cab.read_bytes()).hexdigest()
# uv hardlinks site-packages to its cache and to every other venv, the K oracle's included:
# require the stock bytes, then replace this venv's link with its own file, never write through it.
if before != "07daf143e4d743631dfb767888ef69453a314c0b0aba063a6cb50603f029ffa6":
    raise ValueError(f"cubical cab is not stimela 1.8.4's: {before}")
spec = json.loads(cab.read_text())
hits = [p for p in spec["parameters"] if p["name"] == "dist-pin"]
if len(hits) != 1 or hits[0]["dtype"] != "int":
    raise ValueError(f"unexpected dist-pin entry: {hits}")
hits[0]["dtype"] = ["int", "str"]
tmp = cab.with_name(cab.name + ".u")
tmp.write_text(json.dumps(spec, indent=4) + "\n")
tmp.replace(cab)  # a new inode for U only
after = hashlib.sha256(cab.read_bytes()).hexdigest()
Path("cab-dist-pin.json").write_text(json.dumps({"cab": str(cab), "before": before, "after": after}) + "\n")
PY
uv pip freeze --python venv/bin/python > venv.freeze.txt
diff -u constraints.txt <(grep -v '^caracal' venv.freeze.txt)
for img in "$old"/images/*.sif; do
  case $img in *stimela_cubical_*|*stimela_wsclean_*) continue;; esac
  ln -s "$img" images/
done
cub=stimela_cubical_1.7.8-dev.sif
wsc=stimela_wsclean_1.8.0.sif
need() { bash "$here/quota.sh" 1; }
need
apptainer build --fakeroot --sandbox cub "$old/images/$cub"
apptainer exec --fakeroot --writable cub /opt/venv/bin/pip install --no-cache-dir --index-url https://pypi.org/simple tbb==2021.6.0
need
apptainer build --fakeroot "images/$cub" cub
apptainer exec "images/$cub" /opt/venv/bin/python -c '
from importlib.metadata import version
from numba import config, njit, prange, threading_layer
config.THREADING_LAYER="safe"
@njit(parallel=True)
def f(n):
    s=0
    for j in prange(n):
        s+=j
    return s
assert f(100)==4950 and version("tbb")=="2021.6.0" and threading_layer()=="tbb"
print("threading layer", threading_layer())'
# Demand a traceable upstream source revision, not just a matching banner.
stock="$old/images/$wsc"
[[ $(sha256sum "$stock") == "845225caaa685b50f9f72fffbbe10b77d4f8c66574f775239f7b55fd47f4a72a  $stock" ]]  # full digest from caracal-1.2.2/pull.log (2026-12-09)
need
apptainer build --fakeroot --sandbox compiler "$stock"
mkdir native
apptainer exec --fakeroot --writable --bind "$PWD/native:/mnt" compiler bash -eu -o pipefail <<'BUILD'
cd /mnt
exe=$(readlink -f "$(command -v wsclean)")
echo "$exe" > executable
wsclean -version 2>&1 | tee stock.version
grep -F 'WSClean version 3.6 ' stock.version
dpkg-query -W > stock.packages
if dpkg-query -S "$exe" | grep '^wsclean:'; then
  version=$(dpkg-query -W -f '${Version}' wsclean)
  echo "wsclean=$version" > revision
  for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.list; do
    [[ -f $f ]] || continue
    sed -n 's/^deb /deb-src /p' "$f" >> /etc/apt/sources.list.d/native-src.list
  done
  for f in /etc/apt/sources.list.d/*.sources; do
    [[ -f $f ]] && sed -i 's/^Types: deb$/Types: deb deb-src/' "$f"
  done
  apt-get update
  export DEBIAN_FRONTEND=noninteractive
  apt-get install -y --no-install-recommends dpkg-dev build-essential cmake
  apt-get source "wsclean=$version"
  apt-get build-dep -y --no-install-recommends "wsclean=$version"
  src=$(realpath wsclean-*/)
  sha256sum ./*.dsc ./*.tar.* > source.sha256
else
  # Only accept an unpackaged binary with a retained, clean release checkout.
  # The stock cab keeps its v3.6 checkout (5fdad9bf) in /wscleandir, checked 2026-12-30.
  src=$(find /wscleandir /opt /usr/local/src /src /build -maxdepth 0 -type d -print 2>/dev/null | while read -r p; do
    if [[ -d $p/.git ]]; then echo "$p"; fi
  done || true)
  [[ -d $src/.git && -z $(git -C "$src" status --porcelain) ]]
  git -C "$src" rev-parse HEAD > revision
  [[ $(git -C "$src" describe --tags --exact-match) =~ ^v?3\.6$ ]]
  git -C "$src" submodule status --recursive > submodules
  if grep -Eq '^[-+U]' submodules; then exit 1; fi
  tar -C "$src" -cf source.tar .
  sha256sum source.tar > source.sha256
fi
g++ --version | tee compiler.txt
cmake -S "$src" -B build -DPORTABLE=OFF -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS_RELEASE="-O3 -march=native -DNDEBUG" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
cmake --build build --target wsclean -j 16
grep -q -- '-O3 -march=native' build/compile_commands.json
dpkg-query -W > build.packages
# Compare the actual libraries used for linking with the unmodified cab below.
ldd build/wsclean | awk '$2=="=>" && $3 ~ /^\// {print $3}' | LC_ALL=C sort -u | xargs -r sha256sum > linked.sha256
test -s linked.sha256
BUILD
need
apptainer build --fakeroot --sandbox runtime "$stock"
exe=$(cat native/executable)
[[ $exe == /*/wsclean ]]
need
apptainer exec --fakeroot --writable --bind "$PWD/native:/mnt" runtime install -m755 /mnt/build/wsclean "$exe"
need
apptainer build --fakeroot "images/$wsc" runtime
apptainer exec --bind "$PWD/native:/mnt:ro" "images/$wsc" sha256sum -c /mnt/linked.sha256
for label in stock native; do
  img="$stock"
  if [[ $label == native ]]; then img="images/$wsc"; fi
  apptainer exec "$img" sha256sum "$exe" | cut -d' ' -f1 > "native/$label.binary"
  apptainer exec "$img" bash -eu -o pipefail -c '
    wsclean -version 2>&1
    sha256sum /.singularity.d/runscript
    dpkg-query -W
    ldd "$(command -v wsclean)" | sed -E "s/ \\(0x[0-9a-f]+\\)//g" | LC_ALL=C sort' > "native/$label.check"
done
diff -u native/stock.check native/native.check
if grep -q 'not found' native/native.check; then exit 1; fi
test "$(cat native/native.binary)" = "$(sha256sum native/build/wsclean | cut -d' ' -f1)"
test "$(cat native/native.binary)" != "$(cat native/stock.binary)"
sha256sum "$old/images/$cub" "images/$cub" "$stock" "images/$wsc" | tee sif.sha256
# Remove only these three disposable fakeroot sandboxes, keeping sources and manifests.
apptainer exec --fakeroot --bind "$PWD:/mnt" "$stock" rm -rf -- /mnt/cub /mnt/compiler /mnt/runtime
