#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Issue #530, on nash: collects the calibration tables and per-source reports of the
# UHF gate's runs D and H. Reads only; no visibilities, flags or images are copied.
#   bash fetch530.sh OUT        writes OUT/530-inputs.tar.gz, .sha256 and 530-listing.txt
set -euo pipefail
OUT=${1:?output directory}
ROOT=${ROOT:-$HOME/rang-data/outputs/uhf-gate-20261126}
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
LIST=$OUT/530-listing.txt
: >"$LIST"
cd "$ROOT"
WANT=()
for b in D H; do
  for t in K G B Gsec F Gpol Kcross Xf Df summary.json; do WANT+=("$b/R/rang-run/calibrate/$t" "$b/R/rang-run-moved/calibrate/$t"); done
  for t in K G B Gsec Gapp F Gpol Kcross Xf Df; do WANT+=("$b/R/casa/tables/$t"); done
  WANT+=("$b/R/g3c.json" "$b/R/row-target.json" "$b/R/applycal-spec.json")
  for f in "$b"/R/*applycal*.json; do [ -e "$f" ] && WANT+=("$f"); done
done
HAVE=()
while IFS= read -r p; do
  if [ -e "$p" ]; then
    HAVE+=("$p")
    echo "have $(du -sk "$p" | cut -f1) KiB $p" >>"$LIST"
  else
    echo "missing $p" >>"$LIST"
  fi
done < <(printf '%s\n' "${WANT[@]}" | sort -u)
# Listed only, never copied: the images that would give WSClean's scatter against itself,
# and H's CARACal arm.
for d in H/R/ws3c H/R/oracle-c3 H/oracle/R/oracle-c3 H/R/c3/rang-run/image H/caracal; do
  if [ -d "$d" ]; then
    echo "directory $d: $(find "$d" -name '*MFS-image.fits' | wc -l) MFS images, $(du -sk "$d" | cut -f1) KiB" >>"$LIST"
  else echo "missing directory $d" >>"$LIST"; fi
done
if [ ${#HAVE[@]} -eq 0 ]; then
  echo "nothing found under $ROOT" >&2
  exit 3
fi
tar -czf "$OUT/530-inputs.tar.gz" "${HAVE[@]}"
(cd "$OUT" && sha256sum 530-inputs.tar.gz >530-inputs.tar.gz.sha256)
cat "$LIST"
ls -l "$OUT/530-inputs.tar.gz"
