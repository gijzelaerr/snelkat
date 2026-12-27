# #678 on nash, steps 1–3 only

**Proposed runs, no measurements. Do not launch until the scan rule is resolved.**
[Section 4 and amendments 1–3](../../../repeat-lost-678.md#4-nash-runs-that-decide-the-default-frozen-2026-12-26-before-any-of-them)
ask whether enough eligible snapshots exercise the repeat. Even `tested`
does not settle the default. This chain ends at the count in either case.
It never enables `-repeat-lost-cycles`, reruns an arm, or starts A or C.

## Questions for the coordinator

1. **Which scans can meet B?** [R0 and R0s, amendment 7.2](../../../caracal-compare-430.md)
   use [one UHF target scan](../../../selfcal-caracal-65.md), so there is no
   later scan start at any of the three marks. R3 amendment 5 selected only
   [19, 23 and 33](../../caracal-compare-430/r3-1752217944-scans.txt).
   Using the listed target times, the last starts at 10:14:21, before 5/6
   of 08:58:27–10:39:16 (about 10:22:28). These are archival indications,
   without inspecting either MS. What input or amended time rule should
   supply the missing starts? The harness checks the staged copy before
   selfcal, names missing fractions and stops. It never substitutes a dump,
   wraps to an earlier scan or deletes a large copy without its cuts.
2. **Which flags enter selfcal?** The named inputs are used as supplied.
   Both historical arms also staged held-out flags before selfcal
   ([R-1](../../../fast-subminor-depth.md), [R-img](../../../fast-subminor-r3.md)).
   Does #678 require that separate operation too? It is absent from
   amendment 1's instructions and from these commands.
3. **Which commit?** Amendment 1 mentions the main base (`b196bac5` here).
   Section 4 asks for one build and amendments 2 and 3 need the new report
   keys and rule. The task specifies the checked-out commit, currently
   `3ad97fdc568539d7c44698ad51437066ea6a43b8` on `claude/678-nash-harness`.
   Is this single build also intended for selfcal? The chain records and
   builds its actual HEAD once, with no checkout of a second revision.

The following definitions can affect eligibility. Decide them **once before
running**. The switches have no defaults and select one interpretation for
both bands. They do not add comparison arms.

| Question | Argument and meaning |
| --- | --- |
| Where does the elapsed track start and end? | `--track centres` uses first and last TIME, `edges` uses TIME ± INTERVAL/2 and scan leading edges. Both include gaps. |
| Which rows determine the fraction flagged? | `--scope track` across the calibrated MS, or `cut` within each selected time window. |
| Which correlations flag a row? | `--flag any`, `all`, or `stokes-i` (either parallel hand). FLAG_ROW always counts. |
| Where is each band fraction f? | `--grid index` targets zero-based N × f, or `band` targets the frequency between the outside channel edges using CHAN_FREQ and CHAN_WIDTH. |
| Which equidistant eligible channel? | `--tie lower` or `upper` by channel index. |
| Which residual rms? | `--rms rms` uses √mean(residual²), or `mad` uses snel.qa's 1.4826 × MAD. Both use the entire residual plane. |
| Which restored pixels join an island? | `--connectivity 4` joins edges, `8` joins corners too. Positive pixels strictly above 10 × rms only. |

## Commands

From the checkout root, preview all steps or one subcommand. Preview uses
the standard library and does not query quota, reserve slots, create the
root, build, open an MS or invoke an imager. Angle brackets stand for MS
paths. On glacier set `PYTHON` to the repo venv's Python for Git Bash.

```bash
H=research/results/repeat-lost-678/nash
R="$HOME/rang-data/outputs/$(date +%Y%m%d)-rl678"
bash "$H/chain.sh" "$R" --dry-run
python3 "$H/plan.py" --dry-run --root "$R" b-off l
```

After resolution, the host coordinator supplies the agreed values as shell
variables. Use a fresh root. The chain refuses unparseable quota or usage
over 9,500 G in `quota -s -w`. It runs the build and each row under
`python3 ~/Github/rang/tools/heavy_lock.py run --slots N --mem G -- nice -n 19 ionice -c3`.
It records the commit before building with the checkout's
[`speed.build("RL", commit)`](../../speed-main-vs-070/speed.py).
The wheel, `venv-RL` and its `BUILD` receipt (hashes and pins) stay in R.
The builder uses its standard detached source worktree in
`~/Worktrees/rang/speed-src-<short-sha>`. No fetch is performed.

```bash
rules=(--track "${TRACK:?}" --scope "${SCOPE:?}" --flag "${FLAG:?}"
       --grid "${GRID:?}" --tie "${TIE:?}" --rms "${RMS:?}" --connectivity "${CONNECTIVITY:?}")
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
step 1 1 delete-large uhf
step 16 8 b-off uhf
step 16 120 selfcal-l
step 4 8 cuts l
step 16 8 b-off l
step 2 4 count
```

## Outputs and estimates

Approximate additional space and elapsed time on nash without queueing,
assuming eligible scans. Based on [the R0s reader run](../../../reader-667-nash.md),
[the R3 replay](../../../fast-subminor-r3.md) and amendment 1's estimate
of five hours for all of B. The later paired runs are outside this round.
Allow extra space for retained products beyond the plan's rough 250 GB peak.

| Step | Time estimate | Space estimate |
| --- | ---: | ---: |
| Wheel and venv, 16 slots / 24 GB | 10–30 min | 3–10 GB |
| 1, UHF copy and selfcal | 20–35 min | 50–65 GB including products |
| 1, UHF cuts and deletion | 1–5 min | <1 GB for cuts, releases roughly 45–55 GB |
| 1, UHF reference and off | 35–70 min | 4–6 GB |
| 2, L copy and selfcal | 60–85 min | 215–250 GB including products |
| 2, L cuts | 2–10 min | <1 GB |
| 2, L reference and off | 50–100 min | 7–10 GB |
| 3, count | 1–3 min | <1 MB |

* `selfcal-uhf` and `selfcal-l` copy
  `/home/gijs/rang-data/outputs/20261226-r667/K/target-flagged.ms` and
  `/home/gijs/rang-data/outputs/20261224-r3rf/R/target.ms` respectively.
  Only the copy at `R/BAND/run.ms` is made writable. Each band gets a
  `selfcal.yaml` from [cfg-R.yaml](../../fast-subminor-depth/receipts/cfg-R.yaml)
  or [selfcal-R.yaml](../../fast-subminor-r3/receipts/selfcal-R.yaml).
  Both rounds and the final image use `-no-fast-subminor -auto-mask-nmiter 2`.
  The UHF receipt's 12 is replaced. The recorded commands are checked,
  including the effective `-nmiter` (absent means 20).
* `cuts` writes twelve unaveraged one-channel MSs under `R/BAND/cuts/`.
  In `t3-c5`, for example, the mark is 3/6 and the channel target 5/8.
  Use the first scan starting strictly after each mark. Keep its first
  integration at 1/6 and 5/6, and the half-open first 120 seconds at 3/6.
  Only channels with strictly fewer than half their rows flagged qualify.
  `R/BAND/cuts.json` records scan, times, row and integration counts, channel
  index, frequency, flag counts, ties and rules. The writer checks corrected
  data, flags and weights on readback. `delete-large` checks all twelve
  paths and the recorded copy's path, device and inode. The chain deletes
  only UHF's `run.ms` and leaves L's in place for a possible step 4.
* `b-off` writes to `R/BAND/b/CUT/ARM/`. All 60 commands per band use
  `-data-column CORRECTED_DATA -no-update-model-required -weight briggs 0 -auto-threshold 3 -niter 60000`.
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
  over its reported limit or fewer than five reference islands. Require
  12 remaining, at least four per band, and three remaining off **images**
  over their own limits (normally 0.06 masked fast, 0.10 otherwise).
  Several cycles in one image count once. Missing evidence cannot produce
  `tested`. No flux, speed, memory or default verdict is made here.

## Glacier checks, 2026-12-27

At `3ad97fdc` plus these uncommitted files, 26 synthetic tests passed.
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
