# M3 · MS v2 and NewCalTable schema

**Frozen behaviour, 2026-12-28 · #257 · spec writer only.** This defines what a
fresh implementation must expose when creating a table. The main export still
declares the schema module and calls the table constructors. The export omits
the schema implementation and its immediate consumers. The compatibility
baseline is the released snelkat 0.7.0 writer observed on glacier. There is no
independent measurement of a different main build here.

The problem is provenance. An earlier run of the specification used rules read in
excluded code. This specification derives the required output from public
format descriptions and new observations of the two writers. No claim about
the internal cause of a difference between writers follows from those observations.

**Reading the rules.** Only numbered table rows are rules. **P** means public
format, **B** means black-box result, **O** means own (including the project
interface and acceptance criteria). Each column row is one ordered descriptor.
The public rows give the meaning of the format. For construction, the observed
snelkat descriptor wins wherever the two differ. Default scientific results
must stay unchanged. The counts are **9 public, 189 probe and 21 own
(219 total)**. The probe count includes 39 construction and metadata rules
and 150 column rows.

## Evidence and scope

### Documents and URLs

All public references below were retrieved on **2026-12-28**. A reference
letter in a row supplies that URL and date. The public statements are paraphrased
unless in quotation marks. These are all the document URLs opened or attempted.

- **N** — [AIPS++ Note 229, MeasurementSet definition version 2.0](https://casa.nrao.edu/aips2_docs/notes/229/229.html)
  and [the NRAO memo rendering](https://casa.nrao.edu/Memos/229.html).
  Direct opens failed. The search index returned passages and format tables
  from both URLs, including MAIN, the subtable inventory, the individual
  subtables used below and the notes on flag categories and data columns.
  Only excerpts were available for this note.
- **F** — [CASAdocs, CASA Fundamentals](https://casadocs.readthedocs.io/en/stable/notebooks/casa-fundamentals.html),
  MeasurementSet v2, MAIN and individual subtable descriptions, calibration overview.
- **SYN** — [CASAdocs, Synthesis Calibration](https://casadocs.readthedocs.io/en/stable/notebooks/synthesis_calibration.html),
  calibration tables and the frequency-label constraint.
- **D** — [CASAdocs, Data Examination/Editing](https://casadocs.readthedocs.io/en/stable/notebooks/data_examination.html),
  plotms calibration-table selection and axes.
- **T** — [CASAdocs, flagdata](https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.flagging.flagdata.html),
  calibration-table support, compatibility with older tables and clip data columns.

The task pages and chapters describe uses of calibration tables. They do not
supply the full descriptor in the passages consulted. Search results also
returned unrelated titles, including source listings. No source link was
opened or used. No link in a log was followed.

Local reading was confined to the supplied instructions, `AGENTS.md`,
the opening index and status in `research/README.md` and `research/STATE.md`,
the six evidence files below and the following interface references in the
export. Source paths are relative to its root.

- `core/src/lib.rs` (module declaration), `core/py/src/lib.rs` (imports,
  bindings and registration), `core/src/ffi_ms_write.rs` (tuple conversion).
- Python call-site matches under `python/snel/` in `ingest.py`, `split.py`,
  `line_regrid.py`, `msv4_convert.py` and `simtruth_ms.py`.
- Call-site matches under `tests/` in `test_core_ms_write.py`,
  `test_caracal_compare_430.py`, `test_e4_table_create.py`,
  `test_gridder_doppler_226.py`, `test_t1_casacure_oracle.py`,
  `test_msv4_convert_583.py` and `test_split_io_speed.py`.
  Only project interface evidence is used from these matches.

### Replaying and reading the evidence

The files live together in [results/mit-spec-m3/](results/mit-spec-m3/).
**S** and **C** followed by a number mean a **one-based JSONL line** in
the named output, produced by the linked script. Ranges include both ends.
For a snelkat table, C is a second reader of the same S creation. An alias
`columns_like` (S) or `schema_like` (C) points to the full record named by
`table` in that file. Retain the alias's own path and row count. S aliases
compare only ordered column triples. C aliases include info, table keywords,
special records and columns. In particular S aliases do not imply equal managers.

- **S** — [snel_probe.py](results/mit-spec-m3/snel_probe.py),
  [snel-output-glacier-1.jsonl](results/mit-spec-m3/snel-output-glacier-1.jsonl),
  [stderr](results/mit-spec-m3/snel-stderr-glacier-1.txt).
  Glacier ran the approved Windows interpreter with `-I -B` and the script
  with `--hold`, version 0.7.0 (S1). S2–117 give 36 successful closes and
  27 rejections. S118–235 describe 118 tables, S236 reports 22 distinct
  column lists and S237 signals readiness. No further JSON record is present.
- **C** — [casa_probe.py](results/mit-spec-m3/casa_probe.py),
  [casa-output-glacier-1.jsonl](results/mit-spec-m3/casa-output-glacier-1.jsonl),
  [stderr](results/mit-spec-m3/casa-stderr-glacier-1.txt).
  While S waited, glacier ran the CASA script in `rang-o-casa:6.7.6.14`
  with networking off and the same mounted tree. C1 reports `6.7.6-14`.
  C2–7 cover simulator creation of an untouched MS and a tiny VLA MS
  (three antennas, two 1 MHz channels at 1.4 GHz, RR LL, one 1 s integration)
  and calibrater creation of G and B Complex and K Float tables. G and K
  requested a single channel. The experiment uses no random draw or solve.
  The table tool opened each discovered `table.dat` via its containing
  directory, read-only. It read 118/118 held tables (C8–126) and 46/46
  independently written tables (C127–173), with 41 distinct schemas in all
  (C174). Exit 0 reported by glacier. Measures-path and stale leap-second
  warnings occurred. No epoch or coordinate values are inferred from that run.
  The temporary directories were removed after the readings.

The SHA-256 receipts for the two JSONL files, S and C respectively, are
`08c87cedf911358bfe37d415ec9ff69cc0f224472f4b2fb4a3c3d3436d073a59` and
`98ca643ee6cb5647771b761756b5de771a5c8e42c9252ef12d68f1761110b2f5`.
Line endings matter for these receipts.

**Checks on this transcription.** An in-memory check parsed the Markdown
column rows, resolved both sets of aliases and matched the ordered names,
type codes and scalar flags to S and the descriptors to C for all 118
snelkat paths. It checked row counts across readers, applied the documented
manager exceptions, checked table metadata and link targets in the captures,
and verified the 27 recorded rejection classes and messages. For nested
keyword arrays it compared the values exposed by C, without assigning
on-disk widths from NumPy. It also matched the three CASA calibration MAIN
column lists to the two variants below and resolved the 39 independent
child aliases. These checks use only the supplied captures. No writer was
rerun during this round.

## Public format

| ID | Format rule | Public statement and location |
| --- | --- | --- |
| P01 | Represent an MS subtable by a table-valued keyword on MAIN. | N, subtable inventory, “The subtables are stored as keywords of the MS”. |
| P02 | Use only one instance of each linked MS subtable. | N, inventory, “There is at most one of each subtable.” |
| P03 | Use the required MS set listed in the MS construction section. | N, inventory marks DOPPLER, FREQ_OFFSET, SOURCE, SYSCAL and WEATHER as optional and lists the other twelve without that qualification. |
| P04 | Give `MS_VERSION` the scalar Float value `2.0`. | N and F, MAIN keywords and MS_VERSION note. They designate Float as the format and 2.0 as the revision. C38 and C78 show the value only. |
| P05 | Interpret an MS `FLAG_CATEGORY` label list as column metadata shared by rows. | N and F, MAIN, FLAG_CATEGORY note. The category names are a string array in the column keyword `CATEGORY`. |
| P06 | Interpret `MEAS_FREQ_REF` as the spectral window's frequency reference. | N, SPECTRAL_WINDOW, identifies this integer as the measure reference for frequency. |
| P07 | Interpret calibration frequency labels per spectral window. | SYN, channel averaging discussion, restricts the frequency labels to the window, independent of time and antenna. |
| P08 | Keep the two antenna roles distinct in calibration MAIN. | D, plotms selection, identifies `ANTENNA2` as the reference for antenna-based calibration with a reference antenna. |
| P09 | Expose calibration parameters through ordinary CASA table columns. | SYN describes storage of solutions in standard tables. T, clip data columns, names `FPARAM`, `CPARAM`, `SNR` and `WEIGHT`. |

## Interface visible in the export

The references below are to the remaining call sites. The public module
declaration is the only match for `ms_schema` in the exported Rust files.
There is no observed signature for a private helper between it and the
constructors. The contract below specifies the calls the surrounding code
must continue to support. It does not assign file ownership to a helper.

| ID | Required interface | Basis |
| --- | --- | --- |
| O01 | Keep `pub mod ms_schema` in the core crate. | own · `core/src/lib.rs` 69 |
| O02 | Preserve `_core.ms_default_ms(path, columns, managers)` → `MsWriter`. It calls `ms_create::default_ms(path, &extra, &managers)`. | own · `core/py/src/lib.rs` 2422–2433 |
| O03 | Preserve `_core.ms_default_ms_subtable(name, path, columns, managers)` → `MsWriter`, calling `ms_create::default_ms_subtable(name, path, &extra, &managers)`. | own · same file 2437–2449 |
| O04 | Accept a `ColumnArgs` tuple in order `(name: String, dtype: i32, array: bool, ndim: i32, shape: Vec<i64>, option: i32, max_length: u32, comment: String, dm_type: String, dm_group: String)`. Shape is in table order. | own · `core/src/ffi_ms_write.rs` 471–485 |
| O05 | Accept a `ManagerArgs` tuple `(kind: String, name: String, columns: Vec<String>, bucket_size: u32, bucket_rows: u32, cache: u32, tile: Vec<i64>)` with tile in table order. | own · same file 487–489 |
| O06 | `ffi_ms_write::column_descs(Vec<ColumnArgs>)` returns `Result<Vec<ms_desc::ColDesc>, String>`. `ms_create::new_coldesc(&NewColumn)` takes the tuple fields plus `keywords: aipsio::Record::default()` on this path. | own · same file 492–514 |
| O07 | `ffi_ms_write::manager_specs(Vec<ManagerArgs>)` returns `Vec<ms_create::ManagerSpec>` using the tuple fields and `ism_computed: false`. | own · same file 517–535 |
| O08 | Preserve `_core.ms_caltable_main(path, vis_cal, float_param, ms_name, pol_basis, casa_version, nrows)` → `MsWriter`. Pass the middle five named fields to `caltable::CalTable` and call `caltable::main_spec(&cal)`. | own · `core/py/src/lib.rs` 2454–2475 |
| O09 | Preserve `_core.ms_caltable_subtable(path, name, nrows)` → `MsWriter`, calling `caltable::subtable_spec(name)`. Path precedes name here. | own · same file 2480–2486 |
| O10 | Both calibration specs must be usable as `ms_create::TableSpec` in `ms_create::create_table(path, &spec, nrows)`. Paths and subtable names are `&str`, the four calibration text fields are `String`, the switch is `bool` and the row count is `u64`. | own · same file 2391–2417 and 2454–2486 |
| O11 | Return `ms::Result<ms_write::TableWriter>` from creation. The binding returns the open writer, maps creation errors to `OSError` and maps column conversion and calibration spec errors to `ValueError`. | own · same file 2366–2369 and 2422–2486 |
| O12 | Support the Python calls `default_ms(path, desc, dminfo)` and `default_ms(path)`, including an open writer usable as a context manager. | own · `python/snel/ingest.py` 308, `line_regrid.py` 600, `msv4_convert.py` 1315, `split.py` 407 and `tests/test_core_ms_write.py` 167 |
| O13 | Support `default_ms_subtable("SOURCE", path, tabdesc=[rest])` with a one-dimensional double `REST_FREQUENCY` descriptor. | own · `python/snel/ingest.py` 508–513 |
| O14 | Support `create_caltable(path, vis_cal, main, subtables, ms_name)` and the positional suffix `pol_basis, casa_version, float_param`. | own · `tests/test_e4_table_create.py` 196, `tests/test_t1_casacure_oracle.py` 580 and S116–117 |

## Construction and dispatch

### Measurement Sets

The **required MS set** is `ANTENNA`, `DATA_DESCRIPTION`, `FEED`, `FIELD`,
`FLAG_CMD`, `HISTORY`, `OBSERVATION`, `POINTING`, `POLARIZATION`,
`PROCESSOR`, `SPECTRAL_WINDOW` and `STATE`. A link below means a table
keyword named exactly like its child. CASA renders it as `Table: ` followed
by the resolved path to that child under the current parent. The absolute
temporary prefix and the display prefix are not literal string keyword data.

| ID | Rule | Probe |
| --- | --- | --- |
| B001 | With no extras, `ms_default_ms` creates a zero-row MAIN and one zero-row child for each name in the required MS set. | S2, S136–148, C26–38 |
| B002 | On a complete default MS, link exactly the required MS set. The only other table keyword is `MS_VERSION`. | C38, C20, C51, C98, C112, C125 |
| B003 | Use `info.type = "Measurement Set"` and `info.subType = ""` on MS MAIN. | C38, C78 |
| B004 | `ms_default_ms_subtable` with `"MAIN"` or `""` creates just the zero-row MAIN with the same base columns and only `MS_VERSION = 2.0`. | S37–38, S47–48, S188–189, C78–79 |
| B005 | With a required MS name or `SOURCE`, the same entry point creates just that zero-row subtable. SOURCE is absent from the default tree. | S3–36, S175–187, C26–38, C65–77 |
| B006 | Reject `DOPPLER`, `FREQ_OFFSET`, `SYSCAL`, `WEATHER`, `"antenna"`, `"Antenna"`, `"ANTENNA "` and `NOT_A_TABLE` at the extension boundary with `OSError` and `MS subtable {name} is not described (E5)`, preserving the input including spaces. | S7–8, S15–16, S33–36, S39–46 |
| B007 | The Python wrapper accepts `"antenna"` and produces the ANTENNA schema. | S49, S174, C64–65 |
| B008 | A supplied new column follows the base columns. In `extra.ms` slot 22 is scalar `PROBE`, type `int`, option 0, no keywords. | S51, S161, C51 |
| B009 | In `vis.ms` append the five supplied visibility descriptors in input order as listed below. No child descriptors change. | S50, S223–235, C113–125 |
| B010 | Two identical supplied `DATA` descriptors give just one extra column at slot 22 with the first visibility descriptor below. | S54, S208, C98 |
| B011 | When the caller supplies `TIME` as a scalar double or int, drop the base `TIME`, move `TIME_CENTROID` to slot 20 and put the supplied `TIME` at slot 21 with its supplied type, option 0 and empty keywords. | S52–53, S130, S222, C20, C38, C112 |
| B012 | In `source-extra` append the three optional SOURCE descriptors in the order below. | S55, S209, C75, C99 |

### NewCalTable

The **calibration set** is `ANTENNA`, `FIELD`, `HISTORY`, `OBSERVATION` and
`SPECTRAL_WINDOW`. The raw cases use the extension. The linked cases use
`create_caltable` with empty column vectors and an empty subtable input map.

| ID | Rule | Probe |
| --- | --- | --- |
| B013 | `ms_caltable_subtable` accepts each name in the calibration set. The descriptor uses the corresponding MS column rows below with the calibration manager group. | S56–101, S131–135, C21–25 versus C8, C11, C13–14, C18 |
| B014 | Reject the other twelve Note 229 subtable names and `"MAIN"`, `"antenna"`, `"Antenna"`, `"ANTENNA "`, `"NOT_A_TABLE"` and `""` with `ValueError` and `{name} is not a calibration subtable`, retaining the leading space for empty name. | S58–63, S66–69, S74–81, S84–101 |
| B015 | Reject the all-empty text case with `ValueError` and `a calibration table needs a VisCal name`. | S114–115 |
| B016 | Preserve the supplied `nrows` on raw MAIN, including 1 in raw-b and raw-k and 0 in the other successes. | S102–113, S190–195, C80–85 |
| B017 | On calibration MAIN use `info.type = "Calibration"`. | C57, C63, C80–85 |
| B018 | Use the supplied `vis_cal` unchanged as `info.subType`. | S102–113, C80–85 |
| B019 | Write the string keyword `VisCal` with that same supplied text, including `"probe"` in raw-custom. | S102–113, C80–85 |
| B020 | Write `MSName` as the supplied `ms_name` string, including directory components. | S106–107, S112–113, C80–81 |
| B021 | Write `PolBasis` as the supplied `pol_basis` string, including `"unknown"` and `"basis"`. | S102–113, C80–85 |
| B022 | Write `CASA_Version` as the supplied `casa_version` string, including non-version text. | S102–113, C80–85 |
| B023 | For `float_param = false` set string `ParType = "Complex"` and select only `CPARAM` at slot 9, even for `"K Jones"`. | S102–103, S106–107, S110–113, C80–82, C85 |
| B024 | For `float_param = true` set string `ParType = "Float"` and select only `FPARAM` at slot 9, even for `"G Jones"`. | S104–105, S108–109, C83–84 |
| B025 | In both raw and linked MAIN include links for exactly the calibration set in addition to those five string keywords. No `MS_VERSION`. | C57, C63, C80–85 |
| B026 | Raw MAIN creation produces no child `table.dat` in the discovery walk. The links alone do not imply the children exist. | S190–195, C80–85, C126 |
| B027 | Linked G and K creation materialises all five zero-row children, each with its standalone calibration schema. | S116–117, S162–173, C52–63 |

### Common descriptors

| ID | Rule | Probe |
| --- | --- | --- |
| B028 | Every standalone or nested named child has `info.type = ""`, `info.subType = ""` and empty table keywords. | C8–19, C21–37, C52–56, C58–62, C64–77, C99 |
| B029 | The two special records `_define_hypercolumn_` and `_private_keywords_` are empty on all probed snelkat tables. | C8–125 |
| B030 | With the supplied empty manager lists, MS columns use `dataManagerType = dataManagerGroup = "StandardStMan"` except in POINTING. | C8–14, C16–20, C38, C51, C75, C78, C98–99, C112, C125 |
| B031 | POINTING.`ANTENNA_ID` has manager type `StandardStMan` and group `SSMPointing`. | C15, C72 |
| B032 | Every other POINTING column has manager type `IncrementalStMan` and group `ISMPointing`. | C15, C72 |
| B033 | All calibration columns, including all children, have manager type `StandardStMan` and group `MSMTAB`. | C21–25, C52–63, C80–85 |
| B034 | Every probed snelkat column has `maxlen = 0`. | C8–125 |
| B035 | Match S `ms_describe` type codes to C `valueType` as `boolean 0`, `int 5`, `float 7`, `double 8`, `complex 9`, `string 11`. The S array bit is the inverse of C `isscalarcol`. | S118–235, C8–125 |
| B036 | `FLAG_CATEGORY` has just `CATEGORY`, an empty one-dimensional string array of length zero. | C38, C78, C158 |
| B037 | The two frequency measures labelled `variable` have `MEASINFO.type = "frequency"` and `VarRefCol = "MEAS_FREQ_REF"` inside `MEASINFO`, without `Ref`. | C18, C25, C76 |
| B038 | In those same records use `TabRefCodes`, the unsigned vector `[0,1,2,3,4,5,6,7,8,64]` (CASA reports `uint64`). | C18, C25 |
| B039 | Pair those codes by position with `TabRefTypes`, the string vector `["REST","LSRK","LSRD","BARY","GEO","TOPO","GALACTO","LGROUP","CMB","Undefined"]`. | C18, C25 |

## Ordered column descriptors

Read each block in slot order starting at 1. The two alternatives at
calibration slot 9 are mutually exclusive. The extra blocks describe only
the named requests. A blank field is never implicit.

- **Cell** gives `scalar` (no `ndim` or `shape`), or the numeric `ndim`
  of an array. `-1` is an array with unspecified rank. An explicit shape
  follows the rank in brackets, in table order. Otherwise `shape` is absent.
  **Opt** is the reported integer `option`, also for scalars.
- **Units** lists the exact elements of a one-dimensional `QuantumUnits`
  string array in order. For example `m,m,m` is three elements and `rad/s`
  is one. **Measure** gives `MEASINFO` as `type/Ref` (two string fields),
  `variable` as defined above, or `CATEGORY` for the separate flag keyword.
  A dash means absent. Two dashes in these fields mean `keywords = {}`.
  No other column keywords occur in these snelkat records.
- C references identify the full descriptor. The slot identifies its element
  in `columns`. S references give the independent name, type code and array
  check. Each MS subtable block also identifies its default or standalone
  occurrence. The calibration subtable references are to the same column
  definitions with their own manager group.

### MS MAIN

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B040 | 1 | `UVW` | double | 1 [3] | 5 | m,m,m | uvw/ITRF | C38, S148 |
| B041 | 2 | `FLAG` | boolean | 2 | 0 | – | – | C38, S148 |
| B042 | 3 | `FLAG_CATEGORY` | boolean | 3 | 0 | – | CATEGORY | C38, S148 |
| B043 | 4 | `WEIGHT` | float | 1 | 0 | – | – | C38, S148 |
| B044 | 5 | `SIGMA` | float | 1 | 0 | – | – | C38, S148 |
| B045 | 6 | `ANTENNA1` | int | scalar | 0 | – | – | C38, S148 |
| B046 | 7 | `ANTENNA2` | int | scalar | 0 | – | – | C38, S148 |
| B047 | 8 | `ARRAY_ID` | int | scalar | 0 | – | – | C38, S148 |
| B048 | 9 | `DATA_DESC_ID` | int | scalar | 0 | – | – | C38, S148 |
| B049 | 10 | `EXPOSURE` | double | scalar | 0 | s | – | C38, S148 |
| B050 | 11 | `FEED1` | int | scalar | 0 | – | – | C38, S148 |
| B051 | 12 | `FEED2` | int | scalar | 0 | – | – | C38, S148 |
| B052 | 13 | `FIELD_ID` | int | scalar | 0 | – | – | C38, S148 |
| B053 | 14 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C38, S148 |
| B054 | 15 | `INTERVAL` | double | scalar | 0 | s | – | C38, S148 |
| B055 | 16 | `OBSERVATION_ID` | int | scalar | 0 | – | – | C38, S148 |
| B056 | 17 | `PROCESSOR_ID` | int | scalar | 0 | – | – | C38, S148 |
| B057 | 18 | `SCAN_NUMBER` | int | scalar | 0 | – | – | C38, S148 |
| B058 | 19 | `STATE_ID` | int | scalar | 0 | – | – | C38, S148 |
| B059 | 20 | `TIME` | double | scalar | 0 | s | epoch/UTC | C38, S148 |
| B060 | 21 | `TIME_CENTROID` | double | scalar | 0 | s | epoch/UTC | C38, S148 |

### ANTENNA

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B061 | 1 | `OFFSET` | double | 1 [3] | 5 | m,m,m | position/ITRF | C8, S118, C26, C65, C21 |
| B062 | 2 | `POSITION` | double | 1 [3] | 5 | m,m,m | position/ITRF | C8, S118, C26, C65, C21 |
| B063 | 3 | `TYPE` | string | scalar | 0 | – | – | C8, S118, C26, C65, C21 |
| B064 | 4 | `DISH_DIAMETER` | double | scalar | 0 | m | – | C8, S118, C26, C65, C21 |
| B065 | 5 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C8, S118, C26, C65, C21 |
| B066 | 6 | `MOUNT` | string | scalar | 0 | – | – | C8, S118, C26, C65, C21 |
| B067 | 7 | `NAME` | string | scalar | 0 | – | – | C8, S118, C26, C65, C21 |
| B068 | 8 | `STATION` | string | scalar | 0 | – | – | C8, S118, C26, C65, C21 |

### DATA_DESCRIPTION

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B069 | 1 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C9, S119, C27, C66 |
| B070 | 2 | `POLARIZATION_ID` | int | scalar | 0 | – | – | C9, S119, C27, C66 |
| B071 | 3 | `SPECTRAL_WINDOW_ID` | int | scalar | 0 | – | – | C9, S119, C27, C66 |

### FEED

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B072 | 1 | `POSITION` | double | 1 [3] | 5 | m,m,m | position/ITRF | C10, S120, C28, C67 |
| B073 | 2 | `BEAM_OFFSET` | double | 2 | 0 | rad,rad | direction/J2000 | C10, S120, C28, C67 |
| B074 | 3 | `POLARIZATION_TYPE` | string | 1 | 0 | – | – | C10, S120, C28, C67 |
| B075 | 4 | `POL_RESPONSE` | complex | 2 | 0 | – | – | C10, S120, C28, C67 |
| B076 | 5 | `RECEPTOR_ANGLE` | double | 1 | 0 | rad | – | C10, S120, C28, C67 |
| B077 | 6 | `ANTENNA_ID` | int | scalar | 0 | – | – | C10, S120, C28, C67 |
| B078 | 7 | `BEAM_ID` | int | scalar | 0 | – | – | C10, S120, C28, C67 |
| B079 | 8 | `FEED_ID` | int | scalar | 0 | – | – | C10, S120, C28, C67 |
| B080 | 9 | `INTERVAL` | double | scalar | 0 | s | – | C10, S120, C28, C67 |
| B081 | 10 | `NUM_RECEPTORS` | int | scalar | 0 | – | – | C10, S120, C28, C67 |
| B082 | 11 | `SPECTRAL_WINDOW_ID` | int | scalar | 0 | – | – | C10, S120, C28, C67 |
| B083 | 12 | `TIME` | double | scalar | 0 | s | epoch/UTC | C10, S120, C28, C67 |

### FIELD

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B084 | 1 | `DELAY_DIR` | double | 2 | 0 | rad,rad | direction/J2000 | C11, S121, C29, C68, C22 |
| B085 | 2 | `PHASE_DIR` | double | 2 | 0 | rad,rad | direction/J2000 | C11, S121, C29, C68, C22 |
| B086 | 3 | `REFERENCE_DIR` | double | 2 | 0 | rad,rad | direction/J2000 | C11, S121, C29, C68, C22 |
| B087 | 4 | `CODE` | string | scalar | 0 | – | – | C11, S121, C29, C68, C22 |
| B088 | 5 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C11, S121, C29, C68, C22 |
| B089 | 6 | `NAME` | string | scalar | 0 | – | – | C11, S121, C29, C68, C22 |
| B090 | 7 | `NUM_POLY` | int | scalar | 0 | – | – | C11, S121, C29, C68, C22 |
| B091 | 8 | `SOURCE_ID` | int | scalar | 0 | – | – | C11, S121, C29, C68, C22 |
| B092 | 9 | `TIME` | double | scalar | 0 | s | epoch/UTC | C11, S121, C29, C68, C22 |

### FLAG_CMD

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B093 | 1 | `APPLIED` | boolean | scalar | 0 | – | – | C12, S122, C30, C69 |
| B094 | 2 | `COMMAND` | string | scalar | 0 | – | – | C12, S122, C30, C69 |
| B095 | 3 | `INTERVAL` | double | scalar | 0 | s | – | C12, S122, C30, C69 |
| B096 | 4 | `LEVEL` | int | scalar | 0 | – | – | C12, S122, C30, C69 |
| B097 | 5 | `REASON` | string | scalar | 0 | – | – | C12, S122, C30, C69 |
| B098 | 6 | `SEVERITY` | int | scalar | 0 | – | – | C12, S122, C30, C69 |
| B099 | 7 | `TIME` | double | scalar | 0 | s | epoch/UTC | C12, S122, C30, C69 |
| B100 | 8 | `TYPE` | string | scalar | 0 | – | – | C12, S122, C30, C69 |

### HISTORY

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B101 | 1 | `APP_PARAMS` | string | 1 | 0 | – | – | C13, S123, C31, C70, C23 |
| B102 | 2 | `CLI_COMMAND` | string | 1 | 0 | – | – | C13, S123, C31, C70, C23 |
| B103 | 3 | `APPLICATION` | string | scalar | 0 | – | – | C13, S123, C31, C70, C23 |
| B104 | 4 | `MESSAGE` | string | scalar | 0 | – | – | C13, S123, C31, C70, C23 |
| B105 | 5 | `OBJECT_ID` | int | scalar | 0 | – | – | C13, S123, C31, C70, C23 |
| B106 | 6 | `OBSERVATION_ID` | int | scalar | 0 | – | – | C13, S123, C31, C70, C23 |
| B107 | 7 | `ORIGIN` | string | scalar | 0 | – | – | C13, S123, C31, C70, C23 |
| B108 | 8 | `PRIORITY` | string | scalar | 0 | – | – | C13, S123, C31, C70, C23 |
| B109 | 9 | `TIME` | double | scalar | 0 | s | epoch/UTC | C13, S123, C31, C70, C23 |

### OBSERVATION

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B110 | 1 | `TIME_RANGE` | double | 1 [2] | 5 | s | epoch/UTC | C14, S124, C32, C71, C24 |
| B111 | 2 | `LOG` | string | 1 | 0 | – | – | C14, S124, C32, C71, C24 |
| B112 | 3 | `SCHEDULE` | string | 1 | 0 | – | – | C14, S124, C32, C71, C24 |
| B113 | 4 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C14, S124, C32, C71, C24 |
| B114 | 5 | `OBSERVER` | string | scalar | 0 | – | – | C14, S124, C32, C71, C24 |
| B115 | 6 | `PROJECT` | string | scalar | 0 | – | – | C14, S124, C32, C71, C24 |
| B116 | 7 | `RELEASE_DATE` | double | scalar | 0 | s | epoch/UTC | C14, S124, C32, C71, C24 |
| B117 | 8 | `SCHEDULE_TYPE` | string | scalar | 0 | – | – | C14, S124, C32, C71, C24 |
| B118 | 9 | `TELESCOPE_NAME` | string | scalar | 0 | – | – | C14, S124, C32, C71, C24 |

### POINTING

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B119 | 1 | `DIRECTION` | double | 2 | 0 | rad,rad | direction/J2000 | C15, S125, C33, C72 |
| B120 | 2 | `ANTENNA_ID` | int | scalar | 0 | – | – | C15, S125, C33, C72 |
| B121 | 3 | `INTERVAL` | double | scalar | 0 | s | – | C15, S125, C33, C72 |
| B122 | 4 | `NAME` | string | scalar | 0 | – | – | C15, S125, C33, C72 |
| B123 | 5 | `NUM_POLY` | int | scalar | 0 | – | – | C15, S125, C33, C72 |
| B124 | 6 | `TARGET` | double | -1 | 0 | rad,rad | direction/J2000 | C15, S125, C33, C72 |
| B125 | 7 | `TIME` | double | scalar | 0 | s | epoch/UTC | C15, S125, C33, C72 |
| B126 | 8 | `TIME_ORIGIN` | double | scalar | 0 | s | epoch/UTC | C15, S125, C33, C72 |
| B127 | 9 | `TRACKING` | boolean | scalar | 0 | – | – | C15, S125, C33, C72 |

### POLARIZATION

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B128 | 1 | `CORR_TYPE` | int | 1 | 0 | – | – | C16, S126, C34, C73 |
| B129 | 2 | `CORR_PRODUCT` | int | 2 | 0 | – | – | C16, S126, C34, C73 |
| B130 | 3 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C16, S126, C34, C73 |
| B131 | 4 | `NUM_CORR` | int | scalar | 0 | – | – | C16, S126, C34, C73 |

### PROCESSOR

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B132 | 1 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C17, S127, C35, C74 |
| B133 | 2 | `MODE_ID` | int | scalar | 0 | – | – | C17, S127, C35, C74 |
| B134 | 3 | `TYPE` | string | scalar | 0 | – | – | C17, S127, C35, C74 |
| B135 | 4 | `TYPE_ID` | int | scalar | 0 | – | – | C17, S127, C35, C74 |
| B136 | 5 | `SUB_TYPE` | string | scalar | 0 | – | – | C17, S127, C35, C74 |

### SPECTRAL_WINDOW

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B137 | 1 | `MEAS_FREQ_REF` | int | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B138 | 2 | `CHAN_FREQ` | double | 1 | 0 | Hz | variable | C18, S128, C36, C76, C25 |
| B139 | 3 | `REF_FREQUENCY` | double | scalar | 0 | Hz | variable | C18, S128, C36, C76, C25 |
| B140 | 4 | `CHAN_WIDTH` | double | 1 | 0 | Hz | – | C18, S128, C36, C76, C25 |
| B141 | 5 | `EFFECTIVE_BW` | double | 1 | 0 | Hz | – | C18, S128, C36, C76, C25 |
| B142 | 6 | `RESOLUTION` | double | 1 | 0 | Hz | – | C18, S128, C36, C76, C25 |
| B143 | 7 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B144 | 8 | `FREQ_GROUP` | int | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B145 | 9 | `FREQ_GROUP_NAME` | string | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B146 | 10 | `IF_CONV_CHAIN` | int | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B147 | 11 | `NAME` | string | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B148 | 12 | `NET_SIDEBAND` | int | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B149 | 13 | `NUM_CHAN` | int | scalar | 0 | – | – | C18, S128, C36, C76, C25 |
| B150 | 14 | `TOTAL_BANDWIDTH` | double | scalar | 0 | Hz | – | C18, S128, C36, C76, C25 |

### STATE

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B151 | 1 | `CAL` | double | scalar | 0 | K | – | C19, S129, C37, C77 |
| B152 | 2 | `FLAG_ROW` | boolean | scalar | 0 | – | – | C19, S129, C37, C77 |
| B153 | 3 | `LOAD` | double | scalar | 0 | K | – | C19, S129, C37, C77 |
| B154 | 4 | `OBS_MODE` | string | scalar | 0 | – | – | C19, S129, C37, C77 |
| B155 | 5 | `REF` | boolean | scalar | 0 | – | – | C19, S129, C37, C77 |
| B156 | 6 | `SIG` | boolean | scalar | 0 | – | – | C19, S129, C37, C77 |
| B157 | 7 | `SUB_SCAN` | int | scalar | 0 | – | – | C19, S129, C37, C77 |

### SOURCE

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B158 | 1 | `DIRECTION` | double | 1 [2] | 5 | rad,rad | direction/J2000 | C75, S185 |
| B159 | 2 | `PROPER_MOTION` | double | 1 [2] | 5 | rad/s | – | C75, S185 |
| B160 | 3 | `CALIBRATION_GROUP` | int | scalar | 0 | – | – | C75, S185 |
| B161 | 4 | `CODE` | string | scalar | 0 | – | – | C75, S185 |
| B162 | 5 | `INTERVAL` | double | scalar | 0 | s | – | C75, S185 |
| B163 | 6 | `NAME` | string | scalar | 0 | – | – | C75, S185 |
| B164 | 7 | `NUM_LINES` | int | scalar | 0 | – | – | C75, S185 |
| B165 | 8 | `SOURCE_ID` | int | scalar | 0 | – | – | C75, S185 |
| B166 | 9 | `SPECTRAL_WINDOW_ID` | int | scalar | 0 | – | – | C75, S185 |
| B167 | 10 | `TIME` | double | scalar | 0 | s | epoch/UTC | C75, S185 |

### Calibration MAIN

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B168 | 1 | `TIME` | double | scalar | 5 | s | epoch/UTC | C57, S167 |
| B169 | 2 | `FIELD_ID` | int | scalar | 5 | – | – | C57, S167 |
| B170 | 3 | `SPECTRAL_WINDOW_ID` | int | scalar | 5 | – | – | C57, S167 |
| B171 | 4 | `ANTENNA1` | int | scalar | 5 | – | – | C57, S167 |
| B172 | 5 | `ANTENNA2` | int | scalar | 5 | – | – | C57, S167 |
| B173 | 6 | `INTERVAL` | double | scalar | 5 | s | – | C57, S167 |
| B174 | 7 | `SCAN_NUMBER` | int | scalar | 5 | – | – | C57, S167 |
| B175 | 8 | `OBSERVATION_ID` | int | scalar | 5 | – | – | C57, S167 |
| B176 | 9 | `CPARAM` | complex | -1 | 0 | – | – | C57, S167 |
| B177 | 9 | `FPARAM` | float | -1 | 0 | – | – | C63, S173 |
| B178 | 10 | `PARAMERR` | float | -1 | 0 | – | – | C57, S167 |
| B179 | 11 | `FLAG` | boolean | -1 | 0 | – | – | C57, S167 |
| B180 | 12 | `SNR` | float | -1 | 0 | – | – | C57, S167 |
| B181 | 13 | `WEIGHT` | float | -1 | 0 | – | – | C57, S167 |

### Extra columns in vis.ms

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B182 | 22 | `DATA` | complex | 2 | 0 | – | – | C125, S235 |
| B183 | 23 | `CORRECTED_DATA` | complex | 2 | 0 | – | – | C125, S235 |
| B184 | 24 | `MODEL_DATA` | complex | 2 | 0 | – | – | C125, S235 |
| B185 | 25 | `WEIGHT_SPECTRUM` | float | 2 | 0 | – | – | C125, S235 |
| B186 | 26 | `FLOAT_DATA` | float | 2 | 0 | – | – | C125, S235 |

### Extra columns in source-extra

| ID | Slot | Name | Type | Cell | Opt | Units | Measure or keyword | Probe |
| --- | ---: | --- | --- | --- | ---: | --- | --- | --- |
| B187 | 11 | `REST_FREQUENCY` | double | 1 | 0 | – | – | C99, S209 |
| B188 | 12 | `TRANSITION` | string | 1 | 0 | – | – | C99, S209 |
| B189 | 13 | `SYSVEL` | double | 1 | 0 | – | – | C99, S209 |

## Comparison with independent CASA writes

These cross-checks explain the numbered rows.

- **Shared subtables.** C145–154, C156–157, C159–168 and C170–171 refer
  back to all twelve MS child schemas from C8–19. The fifteen calibration
  child records in C127–131, C133–137 and C139–143 refer back to C21–25.
  Row counts differ. These matches include the MS versus calibration
  manager-group distinction and the POINTING exception.
- **Calibration MAIN.** C132 (B) and C138 (G) have the same ordered
  column descriptors as C57. C144 (K) matches C63. CASA used `B`, `G`
  and `K` as both subtype and `VisCal`, `tiny.ms`, `unknown` and
  `6.7.6-14` as the other three supplied or inferred strings. S used
  different inputs, including `G Jones`. No suffix conversion is implied.
  T discusses adding an OBSERVATION column and subtable for legacy data.
  Both current writers expose `OBSERVATION_ID` in MAIN and a table link
  named `OBSERVATION`. There is no MAIN column named `OBSERVATION`.
- **Simulator MAIN.** C158 and C172 include the 21 base columns and then
  `DATA`, `MODEL_DATA`, `CORRECTED_DATA`. The simulator links SOURCE,
  configures storage managers and defines seven hypercolumns. C172 also
  has subtype `simulator` and a `MODEL_DATA.CHANNEL_SELECTION` integer
  array of shape `[2,1]` with values `[[0],[2]]`. C38 is an empty
  constructor. C125 is a request with a different column order and no
  channel selection. Neither requests simulator metadata.
- **SOURCE.** N and F specify pairs for direction and proper motion. C75
  fixes both at length two. C155 and C169 list the ten shared names in
  a different order and leave those array ranks unspecified. They also
  contain POSITION, PULSAR_ID, REST_FREQUENCY, SYSVEL and TRANSITION.
  C155 alone includes SOURCE_MODEL. They do not establish the default
  set for the standalone snelkat constructor.
- **POINTING.** N and F describe TARGET as a double direction with logical
  dimensions `(2, NUM_POLY+1)`. Both writers leave the descriptor rank
  at `-1` (C15, C152, C166), while DIRECTION has rank 2. Cell semantics
  and descriptor constraints are distinct. The same distinction applies
  to unfixed receptor, polynomial, channel and correlation dimensions.

## For a later fix

The following are discrepancies or validation questions. They carry no
permission to change the frozen output. The observations establish the
trigger and result. The reasons for the original choices are unknown.

1. **History identifier.** N and F, HISTORY, give `OBJECT_ID` as String.
   Both MS writers and both calibration writers expose a scalar int
   (C13, C23, C129, C135, C141, C150, C164). Retain int. A change would
   affect readers of existing tables.
2. **Supplied SOURCE metadata.** N and F require Hz with a frequency
   measure for REST_FREQUENCY and m/s with a radial velocity measure for
   SYSVEL when present. The CASA examples include these with LSRK and
   unspecified rank (C155, C169). The supplied rank-one descriptors in
   C99 have empty keywords. The visible tuple conversion starts with an
   empty record (O06). The experiment establishes no automatic enrichment.
   The ingest call in O13 supplies REST_FREQUENCY this way.
3. **Replacement of required columns.** N and F give TIME as Double,
   seconds, epoch. C38 and both simulator tables carry those properties.
   Explicit replacement strips the metadata even for double (C112) and
   permits int (C20). The old descriptor is displaced as a whole in the
   result. Whether a higher layer should reject this is open.
4. **Empty MS template.** N, MAIN data discussion, recommends that at
   least one of DATA, FLOAT_DATA or LAG_DATA be present. C38 and C78
   have none. C125 shows explicit addition and C158 and C172 contain
   DATA. No automatic visibility column is warranted for the empty
   builder. Validation of a finished observation is a separate question.

## Acceptance gate for the implementation

| ID | Pass condition | Basis |
| --- | --- | --- |
| O15 | Run the S cases on the replacement build using a harness that records its version. Keep the baseline script's 0.7.0 guard for the baseline. Compare the same accepted cases, errors, row counts and discovered relative paths. | own · replay protocol |
| O16 | Expand aliases and compare by relative table path, preserving column order. Require exact column names, types, scalar flags, ranks, shapes, options, length limits and reported manager type and group. | own · schema equality |
| O17 | Require exact units, measures, all column and table keyword names, types, values and array shapes, special records and info type and subtype. Check both absence and presence. Compare links by target relative to the parent, ignoring only the temporary root. | own · metadata equality |
| O18 | Verify keyword types with a type-preserving reader where the JSON representation loses precision or width, in particular the Float of P04. Do not infer an on-disk integer width or string capacity from a NumPy conversion. | own · coverage of type equality |
| O19 | Require independent read-only open and close by python-casacore, casacure and CASA for every created table, including each standalone table and each actual child. Check that every link in a complete tree resolves to its intended child. Test raw MAIN as a table before assembly. | own · three-reader gate |
| O20 | Allow different descriptive comment strings. Do not require byte equality of `table.dat` unless the owner explicitly accepts those strings as interface data. The probes also omitted info readme text, so its equality remains untested. | own · owner scope |
| O21 | Keep the existing default result checks separate. A change to a default result requires an owner decision. Schema agreement alone cannot certify identical data bytes. | own · owner scope |

### What is still unknown

The captures do not distinguish raw keyword storage widths, comments,
readme text, binary encodings, physical allocation or unexposed descriptor
headers. They do not resolve nonempty manager overrides, two conflicting
extras with the same name, arbitrary case folding, unknown names beyond
the tested list, nonzero standalone calibration child sizes or validation
of each empty calibration text field in isolation. There is no cell-value
or performance test here. The CASA reader results are for the supplied
baseline. The other two readers and all replacement-build gates are pending.

## For the coordinator

The exported call sites establish the surrounding API and the probes
establish the schema. If exact internal linkage is required between
separately rewritten units, provide a permitted declarations-only interface
or agree a new one between those units. There is no basis here to invent
an old private signature. Keep the JSONL and stderr files with the scripts
when committing this note and its index entry. No implementation, review,
similarity check or release decision is part of this record.

## Amendments from review 3 (2026-12-28), binding

Review 3 (Claude, clean room) gave the verdict "fix first (small)" and wrote the fixes below. They are copied here from
the review without any change of content, by the glacier session, which writes no spec text of its own. Where they
differ from a rule above, they win. The code starts from the spec with these amendments; no further spec review.

**Fix before code**

1. **The order of the table keywords is missing (B002, B025).** The CASA reader sorts them, so the probe could not show it. python-casacore does show it:
   - MS MAIN: `MS_VERSION`, `ANTENNA`, `DATA_DESCRIPTION`, `FEED`, `FLAG_CMD`, `FIELD`, `HISTORY`, `OBSERVATION`, `POINTING`, `POLARIZATION`, `PROCESSOR`, `SPECTRAL_WINDOW`, `STATE`. Note that `FLAG_CMD` comes before `FIELD`.
   - Calibration MAIN: `ParType`, `MSName`, `VisCal`, `PolBasis`, `CASA_Version`, `OBSERVATION`, `ANTENNA`, `FIELD`, `SPECTRAL_WINDOW`, `HISTORY`.
   - Inside `MEASINFO`: `type`, `Ref`; or `type`, `VarRefCol`, `TabRefTypes`, `TabRefCodes`. `QuantumUnits` comes before `MEASINFO`.
   - Add the order to the gate as well (O17).
2. **The open keyword widths can be closed (B038, P04).** The casacore query `show table <path> tabkey colkey` prints the stored types. `TabRefCodes` is an array of `uInt` (32 bits), not the `uint64` that CASA reports. `MS_VERSION` is `Float`. The other keywords are `String`, arrays of `String`, or tables.
3. **The writer can't connect the data yet.** The spec rightly says that the types between the schema and the table constructors are unknown to it. Give the writer a file with only those declarations, as step 2 of the clean-room protocol allows, or agree on a new interface with M1. This is for the coordinator, not for the spec writer.

**Smaller, also open in the spec and now measured**

- Two different extra columns with the same name: the last one wins (complex, then float `DATA` gives one float column).
- A calibration child table accepts a number of rows other than zero (3 gives 3).
- Only an empty `vis_cal` is refused. An empty MS name, basis and version are accepted.

**Gate.** O15 to O20 cover the rules, once the keyword order is in. Comments may differ, as the plan says.


Point 3 is done by the coordinator: the writer gets a declarations-only file (see the code brief).
