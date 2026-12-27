# #678 on nash, steps 1–3 only

**Proposed runs, no measurements.** The harness of
[section 4 with amendments 1–4](../../../repeat-lost-678.md#4-nash-runs-that-decide-the-default-frozen-2026-12-26-before-any-of-them).
It asks whether enough eligible snapshots exercise the repeat. Even `tested`
does not settle the default. This chain ends at the count in either case.
It never enables `-repeat-lost-cycles`, reruns an arm, or starts A or C.

## Rules

[Amendment 4](../../../repeat-lost-678.md#amendment-4-2026-12-27-before-any-run)
settled the questions that this harness raised, with the reason for each. A cut
begins at the first integration that begins at or after its mark. The held-out
channels are flagged before the selfcal. One build, `3ad97fdc`, does everything;
`chain.sh` pins it, and records the harness's own commit beside it.

The seven definitions stay switches without a default, so that a run states them:

| Question | Argument and meaning | Value |
| --- | --- | --- |
| Where does the elapsed track start and end? | `--track centres` uses first and last TIME, `edges` uses TIME ± INTERVAL/2. Both include gaps. | `edges` |
| Which rows determine the fraction flagged? | `--scope track` across the calibrated MS, or `cut` within each selected time window. | `cut` |
| Which correlations flag a row? | `--flag any`, `all`, or `stokes-i` (either parallel hand). FLAG_ROW always counts. | `stokes-i` |
| Where is each band fraction f? | `--grid index` targets zero-based N × f, or `band` targets the frequency between the outside channel edges using CHAN_FREQ and CHAN_WIDTH. | `index` |
| Which equidistant eligible channel? | `--tie lower` or `upper` by channel index. | `lower` |
| Which residual rms? | `--rms rms` uses √mean(residual²), or `mad` takes gemclean's `residual_mad_sigma` (1.4826 × MAD) from the image's report. Both are of the entire residual plane. | `mad` |
| Which restored pixels join an island? | `--connectivity 4` joins edges, `8` joins corners too. Positive pixels strictly above 10 × rms only. | `8` |

## Commands

From the checkout root, preview all steps or one subcommand. Preview uses
the standard library and does not query quota, reserve slots, create the
root, build, open an MS or invoke an imager. Angle brackets stand for MS
paths. On glacier set `PYTHON` to the repo venv's Python for Git Bash.

```bash
H=research/results/repeat-lost-678/nash
R="$HOME/rang-data/outputs/$(date +%Y%m%d)-rl678"
bash "$H/chain.sh" "$R" --dry-run
python3 "$H/plan.py" --dry-run --root "$R" b-ref l
```

Use a fresh root. The chain refuses unparseable quota, or usage in
`quota -s -w` that would pass 9,500 G with the growth still to come: 300 G at the
start, 75 G before the UHF copy, 260 G before the L copy. It runs the build and each row under
`python3 ~/Github/rang/tools/heavy_lock.py run --slots N --mem G -- nice -n 19 ionice -c3`.
It records both commits before building with the checkout's
[`speed.build("RL", commit)`](../../speed-main-vs-070/speed.py).
The wheel, `venv-RL` and its `BUILD` receipt (hashes and pins) stay in R.
The builder uses its standard detached source worktree in
`~/Worktrees/rang/speed-src-<short-sha>`. No fetch is performed.

```bash
rules=(--track edges --scope cut --flag stokes-i --grid index --tie lower
       --rms mad --connectivity 8)
bash "$H/chain.sh" "$R" "${rules[@]}"
```

For inspection, these are the steps the wrapper issues after the build.
Running them again over an existing run is unsupported.

```bash
step() {
    local slots=$1 mem=$2
    shift 2
    python3 ~/Github/rang/tools/heavy_lock.py run --slots "$slots" --mem "$mem" -- \
        nice -n 19 ionice -c3 "$R/venv-RL/bin/python" -I "$H/plan.py" --root "$R" "${rules[@]}" "$@"
}
step 16 56 selfcal-uhf
step 4 8 cuts uhf
step 16 16 b-ref uhf
step 16 16 b-off uhf
step 1 1 delete-large uhf
# The next four only where $R/stopped.json does not exist.
step 16 120 selfcal-l
step 4 8 cuts l
step 16 16 b-ref l
step 16 16 b-off l
step 2 4 count
step 1 1 clean-up
```

## Outputs and estimates

Approximate additional space and elapsed time on nash without queueing. Based on [the R0s reader run](../../../reader-667-nash.md),
[the R3 replay](../../../fast-subminor-r3.md) and amendment 1's estimate
of five hours for all of B, for one image at a time with 16 threads. Four at
once with 4 threads, and no `off` arms for dropped cuts, should take less; how
much is not measured on nash. The later paired runs are outside this round.
Allow extra space for retained products beyond the plan's rough 250 GB peak.

| Step | Time estimate | Space estimate |
| --- | ---: | ---: |
| Wheel and venv, 16 slots / 24 GB | 10–30 min | 3–10 GB |
| 1, UHF copy and selfcal | 20–35 min | 50–65 GB including products |
| 1, UHF cuts, and deletion where the quota needs it | 1–5 min | <1 GB for cuts, 45–55 GB released or kept |
| 1, UHF reference and off | at most 35–70 min | 4–6 GB |
| 2, L copy and selfcal | 60–85 min | 215–250 GB including products |
| 2, L cuts | 2–10 min | <1 GB |
| 2, L reference and off | at most 50–100 min | 7–10 GB |
| 3, count | 1–3 min | <1 MB |

* `selfcal-uhf` and `selfcal-l` copy
  `/home/gijs/rang-data/outputs/20261226-r667/K/target-flagged.ms` and
  `/home/gijs/rang-data/outputs/20261224-r3rf/R/target.ms` respectively.
  Only the copy at `R/BAND/run.ms` is made writable. The held-out channels
  are flagged there with [prep.py](../../selfcal-caracal-65/prep.py), the
  script of both recorded arms (`R/BAND/held-out.json` has the count). Each band gets a
  `selfcal.yaml` from [cfg-R.yaml](../../fast-subminor-depth/receipts/cfg-R.yaml)
  or [selfcal-R.yaml](../../fast-subminor-r3/receipts/selfcal-R.yaml).
  Both rounds and the final image use `-no-fast-subminor -auto-mask-nmiter 2`.
  The UHF receipt's 12 is replaced. The recorded commands are checked,
  including the effective `-nmiter` (absent means 20).
* `cuts` writes twelve unaveraged one-channel MSs under `R/BAND/cuts/`.
  In `t3-c5`, for example, the mark is 3/6 and the channel target 5/8.
  Use the first integration that begins at or after each mark: that one
  alone at 1/6 and 5/6, and at 3/6 all of its scan that begin less than 120 s
  after it. The scan must reach that far, checked before the selfcal.
  Only channels with strictly fewer than half their rows flagged qualify.
  `R/BAND/cuts.json` records scan, times, row and integration counts, channel
  index, frequency, flag counts, ties and rules. The writer checks corrected
  data, flags and weights on readback. `delete-large` checks all twelve
  paths and the recorded copy's path, device and inode. It keeps UHF's
  `run.ms` for step 4 when 260 G more fit in 9,500 G and B can still be
  tested, and deletes it otherwise.
* `clean-up` runs after the count. It keeps the large copies when B is `tested`
  or when evidence is missing, and deletes both otherwise. A chain that fails
  earlier leaves them in place.
* `b-ref` images the reference of all twelve cuts, and then `reference-2`
  (`-mgain 0.15`) of those whose reference has a cycle over its limit; that one
  then counts in its place. `b-off` images the four off arms of the cuts that
  their reference keeps. With fewer than four of them in the
  band, or twelve in all after L, `b-off` runs nothing and writes
  `R/stopped.json`: the chain goes to the count, which is `not tested`.
* Both write to `R/BAND/b/CUT/ARM/`, four images at once. Their wall times are
  not for C. All commands (at most 72 per band) use
  `-j 4 -data-column CORRECTED_DATA -no-update-model-required -weight briggs 0 -auto-threshold 3 -niter 60000`.
  The square is 1800 × 1800 at 4 arcsec in UHF or 2400 × 2400 at 3 arcsec
  in L. The reference adds `-no-fast-subminor -mgain 0.3 -nmiter 200`.
  The four off arms add `-no-fast-subminor`, `-fast-subminor -mgain 0.95`,
  `-mgain 0.9 -auto-mask 5 -no-fast-subminor` and `-mgain 0.9 -auto-mask 5`
  respectively. They leave `-nmiter` at 20.
* `R/runs.jsonl` holds one record per timed command. Wall and user + system
  seconds and peak RSS in KiB come from GNU time. Selfcal resources cover the
  entire command, with final-image metrics and all three image commands,
  reports and stops nested in `images`. A null share with the over-limit
  flag is an infinite loss. A failed command records its error and stops
  the chain. See `chain.log`, `time.txt` and `run.log`.
* `count` writes `R/count.json`. Drop and name cuts with any reference cycle
  over its reported limit, in `reference-2` where there is one, or fewer than
  five reference islands. Require
  12 remaining, at least four per band, and three remaining off **images**
  over their own limits (normally 0.06 masked fast, 0.10 otherwise).
  Several cycles in one image count once. Missing evidence (`invalid`) cannot
  produce `tested`. Images that the rules leave out are under `skipped` with the
  reason. `by_reference` gives the cuts and their over-limit images apart for
  reference gains 0.3 and 0.15. No flux, speed, memory or default verdict is made here.

## The second run

The first run left B `not tested`: L band kept 3 cuts and needs 4.
[Amendment 5](../../../repeat-lost-678.md#amendment-5-2026-12-27-before-any-run-of-it)
gives the cause and the new rules. [snapshots.py](snapshots.py) does B and C on the
24 stored cuts, without a selfcal, with the first run's wheel. Run it from the checkout:

```bash
H=research/results/repeat-lost-678/nash
R=/home/gijs/rang-data/outputs/20261227-rl678
"$R/venv-RL/bin/python" -I "$H/snapshots.py" --root "$R" --dry-run
python3 ~/Github/rang/tools/heavy_lock.py run --slots 16 --mem 16 -- \
    nice -n 19 ionice -c3 "$R/venv-RL/bin/python" -I "$H/snapshots.py" --root "$R"
```

It stops unless its Python is that venv's, both receipts name `3ad97fdc`, and the
installed extension has the hash in `BUILD`. It needs `R/{uhf,l}/cuts`, the images under `R/{uhf,l}/b`, `R/runs.jsonl`,
`R/commits.json` and `R/venv-RL`. It writes only to `R/b5`, which must not exist, and
deletes nothing. Four images at once with four threads each, about 5 GB of memory in
all, up to 25 GB of disk (it refuses unless 30 G fit under 9,500 G), 30 to 60 minutes.

1. `noise`: the Stokes Q image of each cut. Its floor is 3 times that noise.
2. `reference`, and `-2` and `-3` for a cut still over the limit. Count of the cuts.
3. The first run's images against the new references. Read only, no rule.
4. If 12 cuts are kept and 4 per band: `off` and `on` of each arm, in pairs.

`b5.json` has everything and `b5.txt` the table. Only these two need to come back;
they hold numbers, and the pixel positions of sources are left out. `B` is `pass`,
`fail` or `not tested`, by the post hoc rule of amendment 5, and `failed_old_rule` has the
pairs that the rule before it would have failed. `C` compares the summed wall times. `chain.sh` does not
start this, and neither starts A.

## Checks

Cloud container, 2026-12-27, the second run: 57 synthetic tests pass (13 of them for
`snapshots.py`). A rehearsal of the whole script on four simulated snapshots (two UHF,
two L band, one thread per image, lower minimum counts, the imager at 20500d55) gave
33 images, dropped one cut with too few sources, and scored 12 pairs: B `fail` on
the unmasked fast arm in L band, C `pass`. Not run: the quota and wheel checks of
`main`, anything on nash or on real data.

Cloud container, 2026-12-27, with amendment 4: 44 synthetic tests pass. A
rehearsal on a simulated MS (UHF, 32 channels, one scan of 15 min) flagged the
held-out channels, wrote and read back the twelve cuts through casacore, and
imaged four of them with `b-ref`, `b-off` and `count`. For two other snapshots all five arms gave
the same bytes in all five images with four at once on one thread each as with one
at a time on four. Not run: a selfcal, `chain.sh` other than as a preview, the
quota check, anything on nash or on real data.

Glacier, 2026-12-27, the harness before amendment 4: at `3ad97fdc` plus these
then uncommitted files, 26 synthetic tests passed.
The first test pass exposed a dependency on an unbuilt extension in the
test of the configurations, and a Windows quoting assumption in the command
test. The tests now validate the three resolved settings per band and parse
shell arguments. The full dry run printed one build, two selfcals, 24
references and 96 off images in the order above, with no MS paths.
No real data, wheel build, casacore write or nash execution was tested.

```powershell
$d = 'research/results/repeat-lost-678/nash'
$py = 'C:\Users\gijsm\Github\rang\.venv\Scripts\python.exe'
$env:TEMP = $env:TMP = 'D:\rang\tmp\codex-678h'
$env:PYTHON = $py.Replace('\','/')
& $py -X pycache_prefix=D:\rang\tmp\codex-678h\pycache -m py_compile "$d/plan.py" "$d/test_plan.py"
bash -n "$d/chain.sh"
bash "$d/chain.sh" /home/gijs/rang-data/outputs/20261227-rl678 --dry-run
& $py C:\Users\gijsm\Github\rang\tools\heavy_lock.py run --slots 2 --mem 4 -- $py -B -m pytest -q -p no:cacheprovider "$d/test_plan.py"
```
