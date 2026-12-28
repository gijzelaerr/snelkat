# M20 · Extending Measurement Set flags

**Issue #290 · 2026-12-28 · Spec writer only · Partial freeze.** This is the
contract for replacing the extend unit in the supplied export of main. The
binding, task dispatcher, E0 driver and batching regression still call it.
The reason for replacement is the licence boundary. No change to defaults,
selection or numerical results is proposed. The published descriptions and
snelkat 0.7.0 observations below are fixed. **The CASA comparison and the
disk-level direct-call contract are pending probe. Gate 2 has no verdict.**

| Public | Probe | Own | Pending probe | Total |
| ---: | ---: | ---: | ---: | ---: |
| 13 | 46 | 27 | 12 | 98 |

Read the rule tables in order. Each ID is one rule. **Public** means the
identified sentence in the linked documentation, paraphrased except for
quoted words. **Probe** means the named observation of the current release.
**Own** means a requirement from our caller or the brief, or a specified
choice where neither external evidence source fixes the detail.
**Pending probe** identifies the exact missing observation. A public
statement that conflicts with an observation describes the documentation.
The observed behavior takes precedence for compatibility. Keep a discrepancy
visible even when that means the CASA gate is red.

## Evidence key and reading log

Both successful web reads were on **2026-12-28**. T and F in the tables link
to these same URLs and carry that date. These are the stable pages. The
installed version of the oracle must be established separately.

- [T · CASAdocs, flagdata][T]. Task signature, mode list, expandable parameters
  for extend and antint, parameter entries for ntime, combinescans, extendflags
  and the six extension parameters.
- [F · CASAdocs, Data Examination/Editing][F]. Flagging chapter, mode 7 in
  the parameter list and the Extend section immediately before Unflag.
- Two version-specific reads failed and supply no evidence.
  [Task URL tried][T76] and [chapter URL tried][F76]. No other web URLs opened.

[T]: https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.flagging.flagdata.html
[F]: https://casadocs.readthedocs.io/en/stable/notebooks/data_examination.html
[T76]: https://casadocs.readthedocs.io/en/v6.7.6/api/tt/casatasks.flagging.flagdata.html
[F76]: https://casadocs.readthedocs.io/en/v6.7.6/notebooks/data_examination.html

Local reading on the same date, including excerpts and identifier hits.
The supplied brief is the issue description for this export. The research
index and current state were read at their heads.

| Purpose | Documents in this export |
| --- | --- |
| Instructions and status | `AGENTS.md`, `research/README.md`, `research/STATE.md` |
| Native interface | `core/src/lib.rs`, `core/py/src/lib.rs`, `core/py/src/flag_extend.rs` (surviving binding only) |
| Task and storage callers | `python/snel/flagdata.py`, `python/snel/tasks/__init__.py`, `python/snel/core_writeback.py`, `python/snel/core_ms_write.py` |
| E0 and batching contracts | `examples/check_e0.py` (parameters, selection, edits, call and comparisons only), `tests/test_w3b_chainchunks.py` |
| Fixtures and neighboring tests | `tools/oracles/casa/v8b_cases.py`, `examples/w1_writeback.py`, `tests/test_w1_writeback.py`, `tests/test_w2_commands.py`, `tests/test_v8a_listobs.py`, `tests/test_v8b_flagdata.py`, `tests/test_flagdata_578.py`, `tests/test_flagdata_579.py` |
| Other identifier or notice hits, no behavior taken | `tests/test_w4_5_release.py`, `tools/oracles/casa/v8b_plan.py`, `python/snel/line_flag.py`, `tests/test_line_flag.py`, `python/snel/notebook/data.py`, `python/snel/notebook/science.py` |

The local probes are [A · arrays.py](results/mit-spec-m20/arrays.py) and
[M · ms.py](results/mit-spec-m20/ms.py). A calls the public array functions
and registered extension function. M below means its **memory** run through
public `snel.flagdata.prepare` and `apply`, with the columns held in NumPy.
No disk writes, task wrapper, backup or CASA are exercised by M memory.
The rows below include the measured outputs needed to interpret each probe.
No installed source, historical solution, porting recipe or external input
is required to run them.

## Public description

| ID · public | Rule | Public sentence or parameter entry, fetched 2026-12-28 |
| --- | --- | --- |
| P01 | Start with existing FLAG, whatever its origin. | [T][T] extend introduction says the MS may contain flags from any algorithm. |
| P02 | Limit extension to the selection. | [T][T] extend introduction says “only within the selected data”. See B43 for the exception in the current caller. |
| P03 | Task defaults are scan duration, separate scans, both percentages 50.0, polarization on and the three neighborhood switches off. | [F][F] mode 7 lists all eight defaults together. |
| P04 | A numeric duration is in seconds. A time quantity such as 1.5min also defines a chunk. | [T][T] ntime gives both forms. [F][F] Extend describes scan scope. |
| P05 | Combining scans permits a finite interval to cross a scan boundary. | [T][T] combinescans describes dropping scan from the sort keys. [F][F] Extend permits ranges beyond a scan. |
| P06 | For growtime test the fraction of integrations at fixed channel, then fill the time axis. | [T][T] growtime gives a 0–100 percentage and says “more than X%”. See B24–B26. |
| P07 | For growfreq test the fraction of selected channels at fixed integration, then fill the frequency axis. | [T][T] growfreq also says “more than X%” in 0–100. See B24–B26. |
| P08 | In growaround require at least five surrounding flags. | [F][F] Extend sets the threshold at four and requires more neighbors than that. |
| P09 | With flagneartime include the preceding and following sample. | [F][F] Extend describes adjacent points in time. |
| P10 | With flagnearfreq include the preceding and following channel. | [T][T] mode list specifies one channel on either side. |
| P11 | With extendpols, one flagged correlation suffices to flag the other selected products. | [T][T] extendpols limits this to the specified subset. [F][F] Extend gives the any-product condition. |
| P12 | Antenna selection restricts baselines. Do not introduce a reference-antenna fraction control into extend. | [T][T] lists antenna under extend and assigns integration-wide reference-antenna flagging to the separate antint mode. |
| P13 | Read the stored FLAG values for the oracle. | [T][T] extend note warns that log counts can include previously flagged points. |

## Interfaces to preserve

Here and below, indices start at zero. A flag cell is (original row, channel,
correlation). A plane is the time-ordered rows of one ordered antenna pair
in one chunk at one correlation, by channel. All descriptions of an added
flag refer to a false-to-true transition unless explicitly noted.

| ID · own | Required interface or integration rule | Local basis |
| --- | --- | --- |
| O01 | Export Rust module `snelkat_core::flag_extend` with public `Settings` and `extend`. | `core/src/lib.rs:49`, `core/py/src/flag_extend.rs:16,40–52` |
| O02 | `Settings` is constructible with exactly the public fields `growtime: f64`, `growfreq: f64`, `growaround: bool`, `flagneartime: bool`, `flagnearfreq: bool`, `extendpols: bool`. | Binding struct literal |
| O03 | Support `extend(flag: &mut [u8], nchan: usize, npol: usize, order: &[u64], starts: &[u64], settings: &Settings)` returning a Result compatible with `PyValueError::new_err`. A string error and a public count record with nonnegative integer fields suffice. | Binding call and error conversion. Record name and exact integer type are own choices. |
| O04 | Keep the registered callable `snel.core.extension().flag_extend(flag, nchan, npol, order, starts, growtime, growfreq, growaround, flagneartime, flagnearfreq, extendpols)`. Its inputs are writable C-contiguous uint8 and read-only-compatible C-contiguous uint64 index arrays. The binding flattens them. | `core/py/src/lib.rs:87–88,172–198,3264` and binding lines 20–51 |
| O05 | Public count fields and Python dict keys, in binding order, are `neartime, nearfreq, growaround, grown, growfreq, growtime, extendpols`. Keep zeros and return Python ints. | Binding lines 53–61 and A output |
| O06 | Keep `snel.flag_extend.casa_chunks(obs, array, field, ddid, time, ntime=60.0)`. Inputs are equal-length row vectors, integer IDs and binary64 times in seconds. Output is a signed int64 vector in input order. | `python/snel/flagdata.py:768–787`, A api-chunk and chunk-default |
| O07 | Keep `snel.flag_extend.extend_flags(flag, a1, a2, time, chunk, settings=None)`. Update the caller's writable (rows, nchan, npol) array in place and return O05. One antenna ID per end, time and chunk ID per row. | `flagdata.py:1010–1029`, A api-flags and omitted |
| O08 | Keep `snel.flag_extend.extend_ms(ms, fields, *, scans=…, settings=…, flag_backup=…, stage=…, chunk_rows=…, batch_rows=…)`. Accept a path and a sequence of integer field IDs. All shown keywords may be omitted. Ellipses denote defaults to check in G09–G11. | E0 driver lines 246–259 and batching regression lines 386–401. A api-ms, ms-options and ms-positional. |
| O09 | The direct MS result is a mapping with at least `flagged_before`, `flagged_after`, `added` and `chunks`. Identical inputs with different I/O subdivisions must give the same complete result on the batching regression. | E0 compare and `test_extend_in_baseline_blocks_equals_whole_chunks` |
| O10 | Supply `_batches(rows, chunk, a1, a2, sizes, limit)`. Yield 1-D integer arrays of original row indices covering the selected rows once each. The first argument is a list of indices, the next three arrays are indexed by original row, and sizes is indexed by chunk ID. | `flagdata.py:956–972` |
| O11 | Pack complete chunks in chunk-ID order while they fit. For a chunk beyond the row budget, group whole ordered baselines, permitting a single baseline larger than the budget. Do not split a time plane at an I/O boundary. | Own packing prescription consistent with B43 and the batching regression. Exact pack order within an oversized chunk is unconstrained for uniform selections. |
| O12 | Supply `_read_rows(w, name, rows, spans)` for arbitrary selected indices. Return the requested column in that order, preserving cell shape and dtype. Spans are (start, count). Support FLAG and visibility columns, including both operands of a residual read. | `flagdata.py:966,1032–1039`, `core_writeback.py:534–563` |
| O13 | Use the existing write-back and flag-backup boundary for direct MS updates. Pass the requested stage, backup name and chunk size. Preserve rows outside the current write selection when spans overlap multiple batches. | E0 named backup and stage, `core_writeback.py:353–379,654–679`, `flagdata.py:1042–1049` |
| O14 | Leave the task dispatcher in charge of validation, selection, backups, receipts and the full FLAG digest. Its explicit defaults are P03. Its optional tfcrop follow-up supplies 50 time, 80 frequency, no neighborhood switches and polarization on over all correlations of the selected channels. | `python/snel/tasks/__init__.py:113–172,194–226,259–357`, `flagdata.py:974–1007` |
| O15 | Preserve the caller's scan key. For selected rows it passes `OBSERVATION_ID * 2**20 + scan` as obs, where scan is zero when combining. It supplies 1e30 seconds for scan mode and retains −1 on unselected rows. | `flagdata.py:754–787` |
| O16 | Use the caller's selected cells. The task supplies a contiguous uint8 work array with unselected input flags hidden, compresses to the batch's participating channels and correlations and ORs the returned flags back. Do not add a second selection policy in the kernel. | `flagdata.py:965–972,1010–1029` and B43 |
| O17 | Treat dimension products, indices and segment bounds as checked quantities. Refuse unrepresentable sizes before writing. No unsafe access or partial update on an invalid native layout. | Own safety requirement for a mutable public buffer. A tests ordinary invalid layouts, not overflow or failure atomicity. |

## Observed behavior of snelkat 0.7.0

A and M ran 2026-12-28 on Windows with NumPy 2.5.5. In A, `120` denotes
(1,2,0) on the small grids. An exclamation mark denotes a previously
nonzero byte rewritten. Each ordinary case starts with all six controls
off, then enables only those in the script. `opts` instead tests the actual
direct defaults. The seven numbers before the slash are O05. A missing
delta means no changed cell. M uses explicit coordinates. It compares
the bytes of FLAG and FLAG_ROW plus the result dictionaries between the
full row budget and five rows.

### Call boundaries and native layout

| ID · probe | Compatibility rule | Script case → observed output |
| --- | --- | --- |
| B01 | The direct array default is 80.0 on **both** axes. | A default-0-79 and default-1-79 add 0. At 80 of 100 the respective time or frequency count is 20. |
| B02 | The four direct boolean defaults are true. Missing settings, None and an empty mapping behave alike. Partial mappings override only supplied values. | A omitted, none, empty and extra → `2 2 0 4 0 0 5`. Partial disables the last 5. Default-ring → `4 5 1 7 2 1 0`. |
| B03 | Extra keys in the mapping have no observed effect. Thresholds accept float-convertible input. Boolean settings use truth value, including a nonempty string. | A extra agrees with omitted. Coerce with `"20"` and `"False"` → `2 0 0 2 12 0 0`. None-rate → TypeError. |
| B04 | The high-level array interface writes back to strided byte, bool and int32 views. | A uint8, bool, int32 each add `120 210 230 320` in the original view. |
| B05 | A read-only destination is an error. | A ro-uint8 → TypeError. Ro-bool and ro-int32 → ValueError. |
| B06 | Require rank three. With selected rows, zero channel or correlation width is invalid. Empty or wholly excluded input yields the seven zeros. | A shapes (5,5), (5,5,1,1), (1,0,1), (1,1,0) → ValueError. (0,5,1), all-skip and all-skip-zero → all zero. |
| B07 | Native row stride is nchan × npol bytes with correlation fastest. Width must be positive and divide the flag length. | A native flat index 7 is row 2, channel 1 at stride 3. Width 0 with 15 bytes and width 3 with 14 bytes → ValueError. M corr and A same-pol distinguish correlations. |
| B08 | Each consecutive pair of starts bounds a half-open interval of order. Process the listed rows in that order, with no neighbors across intervals. | A native order [0,1,2,3,4], starts [0,2,5] → set bytes [7,10]. Order [2,4,0] with [0,3] → [7,13]. |
| B09 | A subset is legal. Leave omitted rows untouched and exclude them from decisions. Empty order takes starts [0]. | A native [4,2,0] → [1,7,13]. [4,1,0] and empty order with [0] → [7]. |
| B10 | Starts must run from zero to the length of order and increase strictly. | A native [] with [], [2] with [0], [0,0,1] for one row and [0,2,1,3] for three → ValueError, bad endpoints or empty segment. |
| B11 | Reject any repeated row, even within one interval, or a row outside the buffer. | A native [2,2] with either partition → ValueError `row 2 is in two segments`. [5] → ValueError `row 5 outside the 5 rows of flag`. |
| B12 | Direct MS options after the field list are keyword-only. An interval is not a top-level `ntime` keyword there. | A ms-positional → TypeError for three positional arguments. Ms-options reaches path validation on None. Ms-ntime → unexpected keyword TypeError. |

### One evaluation on each plane

The following stages specify which input each decision sees. They do not
prescribe data structures, loop order or parallelism. F0 is the selected
input, F1 includes neighborhood growth, F2 includes both percentage fills
and F3 is the final output after correlation extension.

| ID · probe | Compatibility rule | Script case → observed output |
| --- | --- | --- |
| B13 | Exclude negative chunk IDs entirely. Separate different nonnegative IDs, including interleaved rows. | A negative, all-skip → no delta. Skip → time neighbors at rows 0,3. Chunks → rows 0,4. |
| B14 | Within a chunk, use **ordered** (ANTENNA1, ANTENNA2). No extension from one baseline to another sharing an antenna, even the reversed pair. An auto is a plane too. | A reverse → only `210 230`. Shared → `020 210 230 420`. Autos → the four-cell cross. M baselines adds 11 on pair (0,1) only. |
| B15 | Sort each plane by increasing time. Equal timestamps are distinct samples in input order. | A permute → only time delta `120`. Float-time → time deltas `320 420`. Ties → `120 320`. M tied adds rows 1 and 3. |
| B16 | Adjacency and percentage denominators use the rows present on that baseline. Missing integrations and time gaps add no padding inside one chunk. | A gap → two time additions. Sparse at 30% adds `020 420` from one of three. M sparse adds rows 0 and 18 despite two missing integrations. |
| B17 | For a clear F0 cell, flagneartime tests either immediate time neighbor, flagnearfreq either immediate channel neighbor. Both together give a cross without diagonal reach or iteration. | A time → `120 320`, freq → `210 230`, cross → exactly their union. |
| B18 | Clip the neighborhood at all four edges. No wrap, reflection or replication. | A corners → `010 100 340 430`. One-row → `010`. One-chan → `100`. Single → only `001` by polarization. |
| B19 | Growaround counts the eight possible immediate neighbors in the 3×3 square, including diagonals. Require five even at an edge. | A ring4 and diags4 → none. Ring5, ring8 and diags5 → only `220`. Edge5 → only `020`. |
| B20 | Test all three neighborhood rules on F0 only. F1 is the union of F0 and the three sets of hits. | A cascade → only `220` though it would give an adjacent hole its fifth neighbor. Three → `000 030 110 130 210 220 300`. |
| B21 | Within a neighborhood rule count each newly hit cell once, even with two contributing neighbors. Do not count a cell already set in F0. | A sandwich → nearfreq 3. Touching → nearfreq 2. Full → seven zeros. |
| B22 | Different neighborhood rules may each count the same clear cell. The `grown` count is the number of distinct additions to F1. | A diagonal → `4 4 0 6 0 0 0`. Three → `4 5 1 7 0 0 0`. |
| B23 | Percentage decisions see F1, including additions from all enabled neighborhood rules. | A near-before with one central seed at 60/60 → `2 2 0 4 2 2 0`. Around-before → `0 0 1 1 4 0 0`. |
| B24 | A percentage of zero disables that axis. A negative or NaN value made no additions either. | A time-0, freq-0, both −1 and both nan → none. Both 0.01 probes add three each. |
| B25 | For a positive threshold, fill when the percentage is **greater than or equal** to it. A value of 100 cannot add a clear binary cell. | A time and freq, two of five at 39.99, 40, 40.01, 100, 101 → respectively 3, 3, 0, 0, 0 additions on each axis. |
| B26 | Use binary64 percentage `(100.0 × count) / length` and compare directly. Preserve this rounding at the boundary. | A t and f pairs: 1/3 at 33.333333333333336 adds 2, 3/7 at 42.857142857142854 adds 4, 5/6 at 83.33333333333333 adds 1. Each immediately larger binary64 threshold adds 0. |
| B27 | Compute both decisions from the same F1. Fill the qualifying rows and columns once to obtain F2. No row-to-column or column-to-row feedback. | A row-feedback → only `020 030 040`. Col-feedback → only `200 300 400`. Joint adds five. |
| B28 | Credit an initially clear intersection of the two fills to growfreq once. Growtime counts the remaining new cells. | A joint → `0 0 0 0 3 2 0` with shared cell `020`. |
| B29 | Keep correlations separate through F2. If extendpols is enabled, at each row and channel take the union across correlations and fill all those products to form F3. No feedback into earlier decisions. | A split-pol → `0 0 0 0 0 0 4`. Same-pol → `0 0 0 0 3 0 10`. M pol_off adds 0. |
| B30 | Count only new correlation cells in extendpols. On binary flags the total delta is grown + growfreq + growtime + extendpols. | A pol-union adds 1 of 3, single adds 1 of 2. Default-ring adds 10 = 7 + 2 + 1. M defaults adds 20 = 2 + 18. |
| B31 | Binary flags are the MS domain. For direct uint8 inputs outside it, retain the observed distinction between nonzero occupancy and byte-valued percentage sums. | A nonbinary with one byte 2 of five at 40% → four additions and the 2 rewritten to 1. Nonbinary-near leaves 2 in place. Nonbinary-pol rewrites the pair to ones and counts one addition. One byte 5 in nonbinary-around gives no hit. |

### Chunks, selections and batch boundaries

| ID · probe | Compatibility rule | Script case → observed output |
| --- | --- | --- |
| B32 | Assign dense chunk IDs from 0 in ascending lexicographic (obs, array, field, ddid, time) order. Scatter IDs to original rows. Empty input gives an empty int64 vector. | A chunk-mixed → [4,3,2,1,0,0,0,1]. Chunk-empty → int64 []. |
| B33 | Start a fresh time grouping at each change of any of the first four keys. A later group's timestamps can be earlier. | A chunk-o, -a, -f and -d each give [2,2,3,0,0,1,4,4,5]. |
| B34 | For a new chunk starting at time s, the observed origin is `b = s − 0.01` seconds. Stay in it while the integer part of `(time − b) / ntime` equals that of `(s − b) / ntime`. Evaluate the subtractions in that order in binary64. | A chunk-exact → [0,0,1,1,1,2,2,2]. Chunk-boundary starting at 8 → [0,0,0,0,1,1,1,2]. Chunk-large with 5e9 added → [0,0,0,1,1,1,2,2]. These distinguish nearby rounding choices. |
| B35 | Re-anchor at the first sample outside the current bin. Do not extrapolate an evenly spaced set of bins across a gap. | A chunk-rebase at [0,95,121,130,154.98,154.995,155,180,210] → [0,1,1,1,1,2,2,2,2]. M rebase adds (2,1,0) and (3,3,0). |
| B36 | The direct chunk default is 60 seconds. In ordinary MS epochs 59.985 s remains with the leading sample, 59.995 s and 60 s do not. | A chunk-default and chunk-epoch → [1,0,1,0,1,1,2,2]. M boundary_early, boundary_late, boundary_exact → 1, 0, 0 additions. |
| B37 | At intervals at or below 0.01 s compare against the starting quotient too. It may be nonzero. | A chunk-small at 0.01 → [0,0,0,0,0,1,1,2]. Chunk-small61 with 61 seconds added → [0,1,2,3,4,5,6,7]. Chunk-0.007 → [0,0,1,2,3,4,5,6,7]. |
| B38 | The low-level chunk function expects seconds. Direct nonempty calls with zero, NaN and the string scan fail. A negative interval exhibits integer truncation toward zero. | A chunk-0.0 → OverflowError, chunk-nan → ValueError, chunk-scan → TypeError. Chunk--1.0 → [0,0,0,0,0,1,1,2,3]. |
| B39 | The task respects scan boundaries unless explicitly combining with a numeric interval. Scan selection precedes building the chunks. Reject combined scan mode with no finite interval. | M scan and separate add row 0. Combine adds 0 and 2. Restrict adds 0 and 4. Scan_combine → SelectionError `combinescans=True needs ntime in seconds`. |
| B40 | Antenna selection and propagation are separate. Plain antenna matches incident cross pairs. A pair selection can match either ordering. Triple ampersand requests autos. Saturating the incident baselines does not flag an unrelated one. | M one_ant, one_pair and autos add 44, 33, 11. All_incident adds exactly 192 = 4 incident ordered pairs × 2 adjacent times × 6 channels × 4 products. |
| B41 | In a uniform selection use selected channel rank for adjacency and the selected width as the divisor. Other channel seeds are hidden. | M channels with 0,2,4 selected adds (1,0,0) and (1,4,0) only. Selected_rate at 50% of channels 1,2 adds (0,2,0) and (1,2,0). |
| B42 | Only selected correlations can contribute to or receive polarization growth. | M corr with XX,XY,YX adds (0,1,1), (0,1,2), (1,2,0), (1,2,2). The YY-only seed contributes nothing. |
| B43 | DDIDs have separate planes. In a batch with different channel selections the current caller uses the batch-wide union of participating channels, including on write-back. Preserve this exception pending owner action. | M ddids → 8 additions. Mixed_spw → 6 at budgets 1,3,5,6,9 and 8 at 10,11,50. See discrepancy log. |
| B44 | The task grows from FLAG alone. It neither expands FLAG_ROW into FLAG nor recomputes FLAG_ROW when a row fills. | M row_true adds 19 despite two row flags. Row_fills adds 18 to complete a 20-cell row. Both change 0 row flags. |
| B45 | Honor only active row indices. For malformed inputs a too-short antenna vector can fail on indexing. A shorter chunk vector can exclude trailing rows. | A short-meta → IndexError at 2. Short-chunk leaves the seed in row 2 alone. Proper callers supply aligned vectors. |
| B46 | For the six synthetic gate profiles, retain all original row positions and aggregate per-call counts across batches. | M x1–x6 with budgets of five and all rows matched on both flag buffers and complete result dictionaries. Outputs below. |

M measured **69 matching pairs, one differing pair and one rejected case**
in 71 fixtures. Its exit status is 1 because it reports the difference.
This is an in-memory comparison of two invocations of the same release.
No comparison with CASA or with a replacement has run.

| M case | Changed FLAG cells | SHA-256 of all final FLAG bytes reported by the last call |
| --- | ---: | --- |
| x1 | 3,195 | `4ced9ab7920136c63f9e6e160836c47e7fd9ba3d85c0718b31f9a3d910a3c2d4` |
| x2 | 3,854 | `4ab2d6582a8ceb2e2b3524fe70fe30a7017a323b147981ff22df78b0ac641f42` |
| x3 | 44,007 | `25945f7c941302292418d753565b86bb63f685a77abde5e884527906eedc8580` |
| x4 | 4,144 | `d054779e0253c442f3e6793a9416cb2d9ed6c72f0bb5fe850ec883ebb9683d2e` |
| x5 | 6,961 | `905006c7a6c9a672ec38c18679ff9a9fcab23d47a677b5e8362884a1f8d55ec5` |
| x6 | 1,140 | `bbf015bdec86535779901ae6e09afbdb9a560c9577bdf3a37004b32394f56022` |

## Reproducing the probes

From the export root on Windows, with the specified isolated PyPI interpreter,
the three read-only invocations are the ones performed for this note.

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$box = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
$p = '.\research\results\mit-spec-m20'
& $box -I -B -W ignore "$p\arrays.py"
& $box -I -B -W ignore "$p\ms.py" plan
& $box -I -B -W ignore "$p\ms.py" memory
```

A printed 145 lines including the heading and expected errors. Plan materializes the fixture
arrays in memory and checks for the local fixture writers. It printed **71
MS cases, 76 task calls per engine and 19 direct calls**. Only M needs a
CASA run. A uses snelkat-specific APIs and has no CASA command.

### For glacier

Use a fresh run directory created by the script. The following invocations
create MS inputs, working copies and outputs and are **unrun** here. From
the same Windows shell after setting the variables above, run in order.

```powershell
& $box -I -B -W ignore "$p\ms.py" prepare
& $box -I -B -W ignore "$p\ms.py" snel
```

Prepare uses the local V8b fixture writers, T0 = 61041 × 86400 s, 8 s nominal
integration, 1 MHz channels, XX/XY/YX/YY, unit visibilities and weights.
The scalar overrides, explicit flag coordinates, times, pair lists and
scan edits are all in M. The two field IDs used are 0 and 1. Every input
lives under `research/results/mit-spec-m20/run/inputs/`. Preserve the
generated `run/plan.json` with the inputs. Snel uses fresh copies. A failing
diagnostic in snel does not prevent the independent CASA run.

In the CASA 6.7.6.14 environment, with the export mounted at the given path,
run the following with CASA's Python (substitute its executable if needed).
Use the probe directory as working directory for the CASA log.

```sh
cd /mnt/d/rang/tmp/m20-spec/src/research/results/mit-spec-m20
PYTHONWARNINGS=ignore OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 /opt/casa/bin/python -I -B -W ignore ms.py casa
```

Each engine uses a separate subdirectory, `run/snel` or `run/casa`, and
refuses to reuse it. Each has `version.json` and one directory per case.
CASA runs the public task once per call in the manifest on a fresh copy per
case and reads columns with the public table tool. A case with two fields
has two successive calls to the **same** copy. Native table arrays from
CASA are transposed to row-first order. For each arm retain
`<arm>-before.npz`, `<arm>-after.npz` and `<arm>.json`. Retain any
`<arm>-failure.json` too. The arm is `task` on both engines and also
`whole`, `blocks` and the x1 diagnostic names on snelkat. A failed call is
recorded and the script proceeds to the remaining cases, returning nonzero
if any failed. An after snapshot on an error is evidence about side effects
only. Return versions, manifest, snapshots and records to the spec writer.
No installed files or tracebacks are needed.

## Pending observations

Every G row is **pending probe**. M below denotes the disk runs just
specified. Use the full saved arrays, including unchanged cells. Compare each
CASA task arm to the corresponding snelkat task arm and the cited B rules.
These rows ask about CASA unless a different arm is named.

| ID · pending probe | Question to freeze | M case or output |
| --- | --- | --- |
| G01 | Do ordinary defaults and disabled controls agree, including degenerate shapes and preflagged inputs? | defaults, none, blank, full, singleton, one_row, one_chan |
| G02 | Is neighborhood growth a single simultaneous operation with clipped edges and a strict five-neighbor minimum? | time, freq, cross, corners, three, ring4, ring5, ring8, diags5, edge5, cascade |
| G03 | What happens at disabled, equal and adjacent representable percentage thresholds? | time_ and freq_ cases zero, low, below, eq, above, max, plus third and next |
| G04 | Which growth stages can see other stages' additions? | near_before, around_before, joint, row_feedback, col_feedback, split_pol, same_pol, pol_off, pol_union |
| G05 | Are selection, channel compression, per-window masks and FLAG_ROW handled the same way? | corr, channels, selected_rate, ddids, mixed_spw, row_true, row_fills |
| G06 | Do orientation, shared antennas, autocorrelations, sparse baselines and all incident baselines follow the observed separation? | baselines, one_ant, one_pair, autos, sparse, all_incident |
| G07 | How do time ties, disorder, re-anchoring and a boundary within 0.01 s behave? | unsorted, tied, rebase, boundary_early, boundary_late, boundary_exact |
| G08 | Does scan selection or combination change these results, including the unsupported combination in B39? | scan, separate, combine, restrict, scan_combine |
| G09 | What exact result keys, types, defaults, count scope, selected chunk count and FLAG_ROW policy does direct extend_ms expose? | Snel x1 defaults versus whole, plus whole in x2–x6. Record the complete returned mappings. |
| G10 | How does direct extend_ms treat empty or unknown fields and an empty scan list? | Snel x1 empty, absent, no_scans, including errors and both snapshots |
| G11 | How do partial or all-off settings and a numeric ntime in settings affect direct extend_ms? | Snel x1 partial, settings, interval versus defaults. Check replies as well as deltas. |
| G12 | Is the E0 comparison satisfied for every saved fixture and both direct batch budgets? | x1–x6, CASA task versus snel task, whole and blocks. Report every difference by arm. |

## Gate 2 for a replacement

The comparison recipe comes from the surviving E0 driver, not the missing
test. In that driver the task uses mode extend, ntime 60s, combinescans true,
both percentages 80.0, growaround and both near switches true, extendpols
left at the true default and flagbackup false. Run one field at a time.
The direct call gets all field IDs together, the optional scan list, stage
`e0` and backup `e0_before_extend`.

The six **synthetic analogues** in M have ten cross pairs of five antennas,
eight times per ordinary scan and four correlations. Except for x3 there
are 16 channels. The seeds are `2026122800 + k` for xk via NumPy default_rng,
with fixed coordinate overrides in M. These exercise the comparison protocol.
The original six prepared observational inputs and historical oracle arrays
were not supplied. Do not claim an original-campaign rerun from these data.

| Driver profile | Selection in the driver | Probe analogue |
| --- | --- | --- |
| X1 | J1939-6342 | x1 selects one field and leaves another outside. |
| X2 | 3C286-SIM, J1939-6342 | x2 selects both fields. |
| X3 | Same two fields with scans 8,14,22,23 | x3 uses 128 channels and includes unselected scan 9. |
| X4 | SIM-TARGET, SIM-GCAL | x4 changes the last four times of scan 4 to scan 99, sets the last times of scans 4 and 6 to their first +59.985 and +59.995 s, and omits two times of m000–m004. |
| X5 | 3C286-SIM, J1939-6342 on the polarization holdout | x5 uses a distinct denser mask across four correlations. |
| X6 | Same fields with an XX-only burst | x6 starts with XX flags in rows 30–49 and channels 3–9 only. |

| ID · own | Rule for the new test | Basis |
| --- | --- | --- |
| O18 | Require recorded CASA 6.7.6.14, a successful task reply for each requested call and complete before and after snapshots. Treat a missing arm or wrong version as unavailable evidence. | Owner's oracle and version requirement |
| O19 | Restore an independent copy of the exact prepared input for each invocation. Verify shapes, row order and every input column against the stored before arrays before attributing any difference to extension. | Own fixture integrity condition |
| O20 | Run the replacement through the direct MS call and task entry point. For the direct call repeat with `batch_rows=5, chunk_rows=50` and compare all counters and the complete result to the whole run. | E0 driver and `tests/test_w3b_chainchunks.py:386–401` |
| O21 | Require identical FLAG shape and **zero unequal bits across the entire cube** against CASA's saved `task-after.npz` for every gate arm. Compare row-first C-order boolean bytes as well. No generated expected mask, retyped example, count or digest may stand in for these arrays. | Owner's gate 2, E0 compare |
| O22 | Require both post-run FLAG_ROW vectors equal to each other and unchanged from the prepared vector, including newly full rows. | E0 compare |
| O23 | Derive the row mask from original FIELD_ID membership and the requested scan list when present. Verify both outputs retain every original FLAG outside it. Check the same for excluded cells in the focused selection probes. | E0 compare and P02 |
| O24 | Compare DATA, WEIGHT, SIGMA, TIME, SCAN_NUMBER, ANTENNA1 and ANTENNA2 between CASA and the candidate on the same logical dtype and axis order. Check against the input too. | E0 other-column check with own input guard |
| O25 | Report changed cells, candidate-only and CASA-only flags, first 20 differing row numbers, selected cells, flags before, newly flagged and still-clear fractions, hashes, chunks and counts by rule for every arm. | E0 report fields |
| O26 | Mark a case informative for growth when at least 1% of selected cells were added and at least 10% remain clear. Keep this diagnostic separate from pass or fail. | E0 `non_saturated` and `pass` fields |
| O27 | Test the current release's outputs separately for compatibility. On a genuine conflict preserve the observed default, report the failed oracle comparison and defer any change to the owner. | Owner's compatibility rule |

## For a later fix

- **Threshold wording.** T describes strict exceedance on both axes.
  B24–B26 show an inclusive comparison at positive percentages and disabled
  growth at zero in 0.7.0. Preserve B24–B26. G03 will tell whether the
  discrepancy is in the documentation or also in CASA behavior.
- **Mixed spectral windows.** P02 conflicts with B43. In M mixed_spw the
  selection is `0:1~2,1:3~4`. The wide run alone adds (2,3,0) and (7,2,1)
  outside the respective windows. The surviving caller in
  `flagdata.py:1015–1026` forms one union of channels for the batch.
  It hides unselected seeds, then ORs the resulting subarray back without
  reapplying the individual row masks. Separate batches remove the extra
  neighbors. This explains the two extra flags. Preserve the current
  behavior and report G05 separately from the uniform E0 cases.
- **Combination without a finite interval.** T warns about loading all
  scans and elsewhere recommends a finite interval. F describes spanning
  scans. The current task explicitly rejects the combination in B39.
  Keep that rejection. G08 must record actual CASA acceptance or refusal.

## For the coordinator

Freeze G01–G12 only after attaching the versioned outputs and reading the
disagreements. The synthetic probes cannot settle the original observation
gate without its original prepared inputs. No implementation, replacement
test, scientific claim, performance claim or approval is part of this note.
