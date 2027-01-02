#!/bin/bash
# Part 2 of the clean-up before the tuned CARACal rows (#605), 2 January 2027.
# NOT ARMED. Start only after Gijs's own yes:  (setsid nohup bash ~/rang-data/outputs/20270102-uhfd-part2-delete.sh &)
# It waits (at most 48 h) for the third uhf-d attempt to end. It deletes only if that attempt succeeded
# (third log says "rows waiter re-armed"), timing.json holds all 30 stages with rc 0, the results folder is
# written, no release_timing or rows605 process is running, and the rows have not started. Then it packs
# the small text files of the eight folders below into one archive and deletes exactly these eight paths,
# the image and selfcal products of pairs 2 and 3 (about 104 GiB). Pair 1's products are kept.
# Anything unexpected: it logs why and deletes nothing.
set -u
O2=/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd
THIRD=/home/gijs/rang-data/outputs/20270101-uhfd-third.log
LOG=/home/gijs/rang-data/outputs/20270102-uhfd-part2-delete.log
PACK=$O2/pairs23-image-selfcal-small-files.tgz
log() { echo "$(date -Is) $*" >> "$LOG"; }
used() { quota -w | awk 'NR==3 && $2 ~ /^[0-9]+$/ {print int($2/1048576)}'; }
log "armed; waiting for the third uhf-d attempt to end (used $(used) GiB)"
end=$(( $(date +%s) + 172800 ))
while :; do
  grep -q "rows waiter re-armed" "$THIRD" 2>/dev/null && break
  if grep -qE "rows waiter NOT re-armed|stopping:|not started|dry-run failed" "$THIRD" 2>/dev/null; then
    log "third attempt did not succeed; nothing deleted"; exit 1; fi
  [ "$(date +%s)" -ge "$end" ] && { log "48 h passed without an end; nothing deleted"; exit 1; }
  sleep 120
done
grep -q "start uhf-d into $O2 " "$THIRD" || { log "run folder is not $O2; nothing deleted"; exit 1; }
pgrep -f "[r]elease_timing.py run" > /dev/null && { log "release_timing still running; nothing deleted"; exit 1; }
pgrep -f "[r]ows605" > /dev/null && { log "rows605 is running; nothing deleted"; exit 1; }
python3 - "$O2/timing.json" <<'EOF' >> "$LOG" 2>&1 || { log "timing.json check failed; nothing deleted"; exit 1; }
import json, sys
d = json.load(open(sys.argv[1]))
runs = d["runs"]
want = [f"{v}-{i}" for v in ("0.7.0", "0.8.0") for i in (1, 2, 3)]
n = 0
for k in want:
    st = runs[k]["result"]["stages"]
    for s in ("flag", "calibrate", "apply", "image", "selfcal"):
        assert st[s]["rc"] == 0, (k, s, st[s]["rc"])
        n += 1
assert n == 30
print("timing.json: 30 stages rc 0")
EOF
[ -n "$(ls -A "$O2/results" 2>/dev/null)" ] || { log "results folder empty; nothing deleted"; exit 1; }
cd "$O2" || exit 1
find 0.7.0-2/run/image 0.7.0-2/run/selfcal 0.8.0-2/run/image 0.8.0-2/run/selfcal \
     0.7.0-3/run/image 0.7.0-3/run/selfcal 0.8.0-3/run/image 0.8.0-3/run/selfcal \
     -type f -size -2M ! -name "*.fits" > "$O2/pairs23-small-files.txt" 2>> "$LOG"
tar czf "$PACK" -T "$O2/pairs23-small-files.txt" 2>> "$LOG" && tar tzf "$PACK" > /dev/null \
  || { log "packing the small files failed; nothing deleted"; exit 1; }
log "packed $(wc -l < "$O2/pairs23-small-files.txt") small files into $PACK"
log "sizes before: $(du -s --block-size=1G 0.7.0-2/run/image 0.7.0-2/run/selfcal 0.8.0-2/run/image 0.8.0-2/run/selfcal 0.7.0-3/run/image 0.7.0-3/run/selfcal 0.8.0-3/run/image 0.8.0-3/run/selfcal | tr '\n' ' ')"
u0=$(used)
rm -rf "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.7.0-2/run/image" \
       "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.7.0-2/run/selfcal" \
       "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.8.0-2/run/image" \
       "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.8.0-2/run/selfcal" \
       "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.7.0-3/run/image" \
       "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.7.0-3/run/selfcal" \
       "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.8.0-3/run/image" \
       "/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd/0.8.0-3/run/selfcal" 2>> "$LOG"
log "deleted the eight folders; used $u0 -> $(used) GiB"
