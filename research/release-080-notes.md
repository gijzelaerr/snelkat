# snelkat 0.8.0: release notes (draft)

Prepared 2026-12-30 from main `5bd1022bd` (batch 82). **Nothing here approves the tag or the upload to PyPI; the owner does.**
The GitHub release body is the `## 0.8.0` section of `CHANGELOG.md`, which the `release` job of
`.github/workflows/publish-pypi.yml` takes out at the tag. The entries before they were condensed are in
[changelog-080-full.md](changelog-080-full.md).

## 1. Before the tag

1. **#605, the CARACal comparison: pending.** Replace the paragraph marked "pending" under Known limitations by the result, or by which
   rows were not run. Then the same text in `README.md` (Science grade), `docs/index.md` and `docs/limits.md` (Scope), which still say
   "for v0.8.0".
2. **#608, the cross-hand delay and phase: pending.** Same paragraph list. If the delay warning is merged, add it to New options and checks.
3. **Later merges.** Move what stands under `## Unreleased` into the 0.8.0 section, and add it to `changelog-080-full.md` if it
   is long. Expected: #752 (the MeerKAT antenna table: simulated data only).
4. **The timings** (section 2). Merge the records first. `git diff 5bd1022bd v0.8.0` decides whether the figures hold for the release, by the
   rule of g7-nash.md section 11.1 (branch `claude/r0s-080`). Otherwise the section keeps naming the commit.
5. **#607.** Two cuts are timed. If the full-size run is made, replace "is not timed" under Speed and memory.
6. **Version and date**: `pyproject.toml`, the three `Cargo.toml` and their lock files, `CITATION.cff`, `docs/installation.md` (twice), and the 0.8.0
   heading, which must keep the form `## 0.8.0 (<date>)`. `tests/test_w4_5_release.py` checks them, except the date.
7. **`docs/limits.md`**: "Known problems in 0.7.0" stays, for users of that version. Items there that say "the fix is for 0.8.0" become "fixed in 0.8.0".
8. One full check, and green `tests`, `docs` and `wheels` runs on the commit to be tagged.

## 2. Where the figures come from

| Figure | Source | On main |
| --- | --- | --- |
| UHF self-calibration: 1,514 → 900 s, 28.5 → 23.8 GB; 0.594, 0.578, 0.826 | `results/g7-nash/r0s-080/receipts/tab.md`, main `5bd1022bd` against PyPI 0.7.0. Ratios are medians of the three pairs (wall 0.5914-0.5943). All nine image pairs pass. The three QuartiCal and WSClean runs did not start, so **there is no comparison with them for 0.8.0** | no (`claude/r0s-080` at `1a07a13f8`) |
| L-band self-calibration: 0.679, 0.789, 0.993 | [speed-main-vs-070.md](speed-main-vs-070.md), amendment 1, one pair, main `72c1b796` | yes |
| `dev-img-3k`, `dev-cal` | `results/release-timing/0.8.0.json` and its README; the ratios for CPU and memory are computed from that table, and its GiB are converted to GB (10⁹ bytes) | no (`claude/release-timing-080`) |
| #524: 270 to 259 s, 0.27 GB (4.71 to 4.96 GiB) | `results/asec-524/README.md`; identical outputs under a comparer amended after the first reading | no (`claude/records-1229`) |
| #32 and #157: 2 to 3 %; `-reorder` 16 % | `results/pairs-32-157/README.md` | no (`claude/records-1229`) |

The 0.7.0 section's timing table says "peak RSS GB", but its figures are GiB (`results/release-timing/README.md`). It is left as released.

## 3. Choices made in the draft

- The faults of 0.7.0 have their own section, ahead of the other fixes, so that a user can check earlier work.
- The options are called unmeasured at full size, as in 0.7.0's notes.
- Not listed: work on the tests, the benches, the MIT rewrite and research notes, null results, and `-minor-psf`, which was never released.
- Known faults that stay open are listed when a user can meet them: #57, #124, #409, #534, #596, #615, #660, #678, #683, #690, #715, #724, #739.
