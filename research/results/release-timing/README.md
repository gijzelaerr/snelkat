# Release timings (issue #407)

One file per release, `<version>.json`, written by `tools/release_timing.py
run`: that release and the one before it on the same full-size input (UHF
gate run D, or the dev-img-3k and dev-cal cuts when D is not staged), in one
exclusive night hold on nash. Every figure in the release notes since 0.4.0
came from cuts; these are the full-size ones.

Per build and stage: wall, exit code, CPU seconds of the stage's processes,
peak RSS (`tools/dev_bench.py`'s measure), and from the run directory the
stage's `state.json` seconds, its `RANG_PROFILE` file (from 0.7.0),
calibrate's per-term read, prepare, solve and write seconds (#312) and
GeMClean's phase seconds. `python tools/release_timing.py table <version>.json`
prints the table for the release's CHANGELOG section.

## Release checklist step

Speed comparisons run on a fast Linux host only (owner, 2026-12-19): nash.
`run` refuses Windows and WSL; `--dry-run` lists the plan anywhere.

1. Build or install both releases (`release_timing.py install <version>
   --venv <dir>`, or `tools/wheel/build.py` of each tag) on nash.
2. List the plan, then run it, when `heavy_lock.py status` shows no hold that
   runs more than 30 more minutes (an exclusive ticket drains the host):

       python3 tools/release_timing.py run --set uhf-d --dry-run \
         --release <new>=<venv>/bin/rang-core --previous <old>=<venv>/bin/rang-core \
         --threads 36 --host-label nash \
         --out ~/rang-data/outputs/<date>-release-timing-<new>

   and the same without `--dry-run`. It takes the main checkout's lock itself
   (`heavy_lock.py run --`, exclusive), pins itself and every stage to
   `--cpus` (default: the first `--threads` CPUs; `node0` is nash's even
   CPUs, one socket), and checks that the user quota, less `--quota-keep-gb`
   (440, nash's 9,800 of 10,240 G), holds one MS copy. `--set cuts` times the
   dev-img-3k and dev-cal fixtures instead of D. Inside a shared hold it
   refuses unless `--shared-host --mem <GB>`, which labels every receipt
   "shared host".
3. Commit `<new>.json` here, paste `table <new>.json` into the CHANGELOG
   section with the input named, and add `receipt <new>.json`'s rows (also in
   `<out>/tool-timings-rows.md`) to `research/tool-timings.md`.

Expected length on D: 0.4.0 took 50.7 h for D's stages (research/run-speed.md
section 1), and the cut-based estimate for 0.7.0 is 15-20 h, so one pair of
builds is one to three days of exclusive host, not one night; `--set cuts` is
the night-sized alternative.

## 0.8.0 candidate against 0.7.0 (2026-12-30, `--set cuts`)

Cut timings, not full size: the dev-img-3k and dev-cal fixtures (cuts of UHF gate run D).
The run used an exclusive hold on nash, nice 19, 36 threads on 36 CPUs and three interleaved
pairs. The table gives medians. The run root is
`nash:~/rang-data/outputs/20261230-release-timing-0.8.0/` (`chain.sh` there).

Both wheels declare 0.7.0 because the version bump comes with the tag. Both `builds` entries
in [`0.8.0.json`](0.8.0.json) have `commit: null`. The run root's `build.json` (not archived
here) identifies the 0.8.0 candidate as main `5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b`
(after batch 82), built on nash with `tools/wheel/build.py`. The 0.7.0 baseline is the PyPI wheel.

The stage receipts in `0.8.0.json` distinguish the builds by `state_code.extension_sha256`.
Wheel hashes are not archived here.

| Build | Installed extension SHA-256 |
| --- | --- |
| 0.7.0 (PyPI) | `9b99f1a9a7559302e98575b2bebb65880ca5ec83cf2b48512a64d70eb2daee36` |
| 0.8.0 candidate (`5bd1022bd`) | `ee2af193a100c63b0d07a674c93275532ac44ac32a5389a87c8d8ecb84a45432` |

| input | stage | 0.7.0 wall s | 0.8.0 wall s | 0.8.0 / 0.7.0 | CPU s 0.7.0 → 0.8.0 | peak RSS GiB 0.7.0 → 0.8.0 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| dev-img-3k | image | 428.9 | 391.1 | 0.91 | 9,523 → 9,045 | 18.21 → 17.42 |
| dev-cal | calibrate | 219.0 | 191.4 | 0.87 | 1,602 → 1,773 | 5.01 → 4.49 |

- Ranges over the three runs: image 426.1-429.2 (0.7.0) and 391.0-392.2 s (0.8.0); calibrate
  216.3-219.1 and 191.1-191.7 s. The ranges do not overlap in either stage. All twelve runs rc 0.
- Calibrate uses 11 % more CPU for 13 % less wall: more of it runs in parallel.

### When the candidate timings apply to the tag

Before quoting v0.8.0, archive `git diff 5bd1022bd v0.8.0`. Apply
[the carry-over rule in g7-nash.md §11.1](https://github.com/gijzelaerr/snelkat/blob/b89daa27960c6ff30a4202c0026286dc5a4bdd4f/research/g7-nash.md#111-what-runs)
separately to `snel image` and `snel calibrate`. A stage's figures carry over only if its
command and settings are unchanged and the entire diff is limited to the following changes.

- Version lines only in `pyproject.toml`, the three `Cargo.toml` files and the source of
  `snel.__version__`, plus own-package version entries only in `Cargo.lock`.
- Changes to `CHANGELOG.md`, `docs/`, `research/`, `notebooks/`, `examples/` and `tests/`.
- The #752 MeerKAT dish-position table change and the #608 delay-warning commit, only
  where the diff shows that the timed stage executes none of the changed code.
  Record a one-line reason per file with the archived diff.

If a stage fails any condition, quote its figures only for `5bd1022bd`.

## 0.7.0 against 0.6.0 (2026-12-21, `--set cuts`)

Cut timings, not full size: the dev-img-3k and dev-cal fixtures (cuts of UHF gate run D).
nash, exclusive hold, nice 19, 36 threads on 36 CPUs, three interleaved pairs, medians;
run root `nash:~/rang-data/outputs/20261221-release-timing-0.7.0/`.

| input | stage | 0.6.0 wall s | 0.7.0 wall s | 0.7.0 / 0.6.0 | CPU s 0.6.0 → 0.7.0 | peak RSS GiB 0.6.0 → 0.7.0 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| dev-img-3k | image | 530.2 | 430.5 | 0.81 | 9,242 → 9,673 | 18.39 → 18.21 |
| dev-cal | calibrate | 1,268.8 | 217.2 | 0.17 | 3,558 → 1,575 | 5.47 → 4.58 |

- Ranges over the three runs: image 526.9-530.9 and 425.1-433.8 s; calibrate 1,258.7-1,280.3
  and 212.4-218.4 s. All twelve runs rc 0.
- "0.7.0" is a wheel of main `2fea8783`, before the 0.7.0 tag and before the rename to
  snelkat (its package still says 0.6.0; the JSON's `version` and `commit` fields therefore
  do not identify it). 0.6.0 is the PyPI wheel. `tools/wheel/build.py` built the new one for
  the baseline x86-64 CPU. Same Python 3.12.3, NumPy 2.5.5 and configuration in both.
- Image: GeMClean's read fell from about 60 to 5 s and its weights from 38 to 6 s; CPU
  seconds rose by 5 %. The causes of the calibrate change were not separated.
- One thread count only; the ratios need not hold at fewer threads. Outputs were not
  compared (a release changes results).
- Not timed: flag, apply and selfcal, and anything at full size (run D, next release).
