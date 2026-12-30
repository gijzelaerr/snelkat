#!/bin/bash
# SPDX-License-Identifier: MIT
# Also installed as ROOT/bin/cp for the copies inside k.sh, prep.py and r605.sh.
set -euo pipefail
if [[ ${0##*/} == cp ]]; then
  trap 'touch "$ROOT/quota-stop"' EXIT
fi
used=$(quota -w | awk '/^\// {sub(/\*$/, "", $2); print $2}')
[[ $used =~ ^[0-9]+$ ]] || { echo "Unknown or ambiguous quota" >&2; exit 3; }
room=${RESERVE_KIB:-0}
if [[ ${0##*/} != cp ]]; then
  room=$(( $1 * 1048576 ))
fi
if [[ -n ${BUDGET_DIR:-} ]]; then
  # Subuid-owned compiler and container sandboxes cannot be walked by
  # the host user. Charge their full allowance until build.sh releases them.
  current=$(du -sk --exclude="$ROOT/caracal-1717/cub" --exclude="$ROOT/caracal-1717/compiler" --exclude="$ROOT/caracal-1717/runtime" -- "$BUDGET_DIR" | cut -f1)
  outstanding=$((BUDGET_END - current))
  if (( outstanding > room )); then room=$outstanding; fi
fi
if [[ ${0##*/} == cp ]]; then
  # #430 and #65 pass one or more sources followed by a destination.
  required=0
  for src in "${@:1:$#-1}"; do
    [[ $src == -* ]] && continue
    size=$(du -sk --apparent-size -- "$src" | cut -f1)
    required=$((required+size))
  done
  if (( required > room )); then room=$required; fi
fi
echo "quota $used + $room KiB" >&2
# Gijs 2026-12-30: up to 9,700 G for this chain until #605 is done (his standing limit is 9,500 G).
(( used + room <= 9700 * 1048576 )) || { echo "Quota cap 9700 G" >&2; exit 3; }
if [[ ${0##*/} == cp ]]; then
  trap - EXIT
  exec /usr/bin/cp "$@"
fi
