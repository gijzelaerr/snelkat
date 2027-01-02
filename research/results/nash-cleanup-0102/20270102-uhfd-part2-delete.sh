#!/bin/bash
# The clean-up before the tuned CARACal rows (#605), 2 January 2027; Gijs's yes 2027-01-02 07:23Z.
# Start: (setsid nohup bash ~/rang-data/outputs/20270102-uhfd-part2-delete.sh &)
# It waits (at most 48 h) for the third uhf-d attempt to end, because nothing is deleted during the timing.
# Once no release_timing process runs it deletes parts 1 and 3 (the uhf-d smoke folders, 20261229-night)
# and the run outputs of 20261226-fsd674 (its K, the input of #596 and #534, and its small files stay),
# whatever the attempt's outcome. Part 2 follows only if that attempt succeeded
# (third log says "rows waiter re-armed"), timing.json holds all 30 stages with rc 0, the results folder is
# written, no release_timing or rows605 process is running, and the rows have not started. Then it packs
# the small text files of the eight folders below into one archive and deletes exactly these eight paths,
# the image and selfcal products of pairs 2 and 3 (about 104 GiB). Pair 1's products are kept.
# Anything unexpected in part 2: it logs why and deletes no more.
set -u
O2=/home/gijs/rang-data/outputs/20270102-0653-release-timing-0.8.0-uhfd
THIRD=/home/gijs/rang-data/outputs/20270101-uhfd-third.log
LOG=/home/gijs/rang-data/outputs/20270102-uhfd-part2-delete.log
PACK=$O2/pairs23-image-selfcal-small-files.tgz
log() { echo "$(date -Is) $*" >> "$LOG"; }
used() { quota -w | awk 'NR==3 && $2 ~ /^[0-9]+$/ {print int($2/1048576)}'; }
log "armed; waiting for the third uhf-d attempt to end (used $(used) GiB)"
end=$(( $(date +%s) + 172800 ))
OK=1
while :; do
  grep -q "rows waiter re-armed" "$THIRD" 2>/dev/null && break
  grep -qE "rows waiter NOT re-armed|stopped;|not started|dry-run failed" "$THIRD" 2>/dev/null && { OK=0; break; }
  [ "$(date +%s)" -ge "$end" ] && { log "48 h passed without an end; nothing deleted"; exit 1; }
  sleep 120
done
sleep 60
pgrep -f "[r]elease_timing.py run" > /dev/null && { log "release_timing still running; nothing deleted"; exit 1; }
pgrep -f "[r]ows605" > /dev/null && { log "rows605 is running; nothing deleted"; exit 1; }
u0=$(used)
rm -rf "/home/gijs/rang-data/outputs/20270101-uhfd-smoke90" \
       "/home/gijs/rang-data/outputs/20270101-uhfd-smoke90-failed-1" \
       "/home/gijs/rang-data/outputs/20270101-uhfd-smoke070" \
       "/home/gijs/rang-data/outputs/20261229-night" \
       "/home/gijs/rang-data/outputs/20261226-fsd674/R-1" "/home/gijs/rang-data/outputs/20261226-fsd674/R-2" \
       "/home/gijs/rang-data/outputs/20261226-fsd674/R-3" "/home/gijs/rang-data/outputs/20261226-fsd674/RF-1" \
       "/home/gijs/rang-data/outputs/20261226-fsd674/RF-2" "/home/gijs/rang-data/outputs/20261226-fsd674/RF-3" \
       "/home/gijs/rang-data/outputs/20261226-fsd674/post-R-1" "/home/gijs/rang-data/outputs/20261226-fsd674/post-RF-1" \
       "/home/gijs/rang-data/outputs/20261226-fsd674/pairs" "/home/gijs/rang-data/outputs/20261226-fsd674/venv-M674" \
       "/home/gijs/rang-data/outputs/20261226-fsd674/wheel-M674-c5f9e261" 2>> "$LOG"
log "parts 1 and 3 and fsd674's run outputs deleted; used $u0 -> $(used) GiB"
[ "$OK" = 1 ] || { log "third attempt did not succeed; part 2 not done"; exit 1; }
grep -q "start uhf-d into $O2 " "$THIRD" || { log "run folder is not $O2; part 2 not done"; exit 1; }
python3 - "$O2/timing.json" <<'EOF' >> "$LOG" 2>&1 || { log "timing.json check failed; part 2 not done"; exit 1; }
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
[ -n "$(ls -A "$O2/results" 2>/dev/null)" ] || { log "results folder empty; part 2 not done"; exit 1; }
cd "$O2" || exit 1
find 0.7.0-2/run/image 0.7.0-2/run/selfcal 0.8.0-2/run/image 0.8.0-2/run/selfcal \
     0.7.0-3/run/image 0.7.0-3/run/selfcal 0.8.0-3/run/image 0.8.0-3/run/selfcal \
     -type f -size -2M ! -name "*.fits" > "$O2/pairs23-small-files.txt" 2>> "$LOG"
tar czf "$PACK" -T "$O2/pairs23-small-files.txt" 2>> "$LOG" && tar tzf "$PACK" > /dev/null \
  || { log "packing the small files failed; part 2 not done"; exit 1; }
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
