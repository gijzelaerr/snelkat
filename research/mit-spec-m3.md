# M3 frozen specification for MS v2 and NewCalTable

> **VOID (2026-12-28).** This specification must not be used. Its folder still held GPL files of other units, and its runs read the bodies of core/src/ms_create.rs and core/src/caltable.rs (c-src: casacore's default subtables and CASA's calibration-table layout), so no row can be shown to come from public sources and black boxes alone. A fresh run in a folder without all 68 GPL files writes the spec again from nothing. Keep this note, its probes and its outputs away from every later spec and code run of M3.

**Issue #257 · 2026-12-28 · specification only.** The target is the empty-table
schema emitted by snelkat 0.7.0, as requested for the MIT rewrite. The supplied
main export still has callers for 14 MS definitions and one calibration
definition. They need the ordered descriptors below. No change to default
scientific results is proposed. No replacement has been built or accepted.

**Writing session on glacier, UTC+02.** Started 2026-12-28 08:38:32, finished
2026-12-28 08:48:05 (9 min 33 s, 0.159 h). This covers the continuation only.
The export has no Git metadata. The brief supplies the issue and identifies
the baseline. The current implementation was observed through the wheel.

## How to use this specification

**216 rules** in total, with 9 public, 191 probe and 16 own.
Only rows with IDs count. **D** gives the public requirement,
**P** gives an observed rule and **O** marks an **own** rule, including
the project's interface and acceptance decisions. Each column row specifies
one complete descriptor at its numbered position. A definition reused by
several tables is specified once. In a conflict P controls the emitted schema.
The comparison and run log below explain the evidence.

Each **L** number refers to a one-based physical line, including diagnostics,
in [glacier's output](results/mit-spec-m3/casa-output-glacier-1.txt) from
[the executed probe](results/mit-spec-m3/casa_glacier.py). **L26.2** means
the second entry of `result.columns` on line 26. Resolve `same_as` to the
named earlier record. L1–2 give the formats. `wire/` is the typed descriptor
read from a generated `table.dat`, `snel/` is the public reader check,
`casa/snel/` is CASA reading the Windows product and `casa/` without `snel/`
is CASA reading its own product. Names and string values are case sensitive.

## Public requirements

The source column links to the document, gives the fetch date and identifies
the sentence or table entry. Descriptions of the evidence use paraphrases
except inside quotation marks. The public text establishes the meaning of
the fields. Use the probes for their literal spelling, storage order, metadata,
rank restrictions and the distinction between a template and a populated MS.

| ID | Requirement | Public evidence | Source and fetch |
| --- | --- | --- | --- |
| D01 | Attach the MS children as table keywords. | “The subtables are stored as keywords of the MS” in MS v2.0 layout. | [Note 229][N], 2026-12-28 |
| D02 | Keep SOURCE separately available. | The layout lists SOURCE among the optional tables. The Doppler tracking discussion makes its use conditional. | [Note 229][N], 2026-12-28 |
| D03 | Identify MS version 2.0 with a Float. | The MAIN keyword list gives the type of `MS_VERSION` and its notes give the revision. | [Note 229][N], 2026-12-28 |
| D04 | Attach category labels to `FLAG_CATEGORY`. | The MAIN entry for that column places the string vector `CATEGORY` on the column, common to all rows. | [Note 229][N], 2026-12-28 |
| D05 | Use a common epoch reference for MS timestamps. | The FEED `TIME` entry requires MAIN's reference. The Measures discussion recommends one reference per kind. | [Note 229][N], 2026-12-28 |
| D06 | Give `CHAN_FREQ` a row-dependent reference. | The SPECTRAL_WINDOW notes identify `MEAS_FREQ_REF` as its selector. | [Note 229][N], 2026-12-28 |
| D07 | Store calibration solutions in a CASA table. | Calibration Philosophy describes solutions or their parameterizations in “standard CASA tables”. | [Synthesis Calibration][C], 2026-12-28 |
| D08 | Expose complex G gains as `CPARAM`. | The `datacolumn` example specifies “for a ‘G’ table from gaincal, use datacolumn=’CPARAM’”. | [calstat][S], 2026-12-28 |
| D09 | Recognize `FPARAM` as a calibration data column. | The calibration-table flagging description lists “CPARAM, FPARAM or SNR” and gives FPARAM examples. The probe establishes the floating element type at L42 and L130. | [flagdata][F], 2026-12-28 |

## Interface to preserve

These are project contracts. Locations refer to the supplied export. The
schema module supplies data. No callable in that module is needed by the
call sites found here.

| ID | Rule | Basis |
| --- | --- | --- |
| O01 | Preserve the public `crate::ms_schema` module. Export one public `crate::ms_create::TableDef` value with static lifetime for every symbol in the definition directory below. The expressions `&MS_MAIN` etc. must coerce to `&'static TableDef`. | own · `core/src/lib.rs:69`, `ms_create.rs:717–741`, `caltable.rs:25,66` |
| O02 | Use the existing `TableDef` with `name`, `version`, `comment` of type `&'static str`, `keywords: &'static [KwDef]` and `columns: &'static [ColDef]`. Keep `columns(&self) -> Result<Vec<ColDesc>>` and `column(&self, name: &str) -> Option<&ColDef>` usable. | own · `core/src/ms_create.rs:78–86,138–146` |
| O03 | Use `ColDef` with `name`, `dm`, `group`, `comment` as static strings, `dtype`, `ndim`, `option` as `i32`, `array: bool`, `shape: &'static [i64]` and `keywords: &'static [KwDef]`. `ColDef::desc` produces the caller's `ColDesc`. | own · `ms_create.rs:63–75,121–136` |
| O04 | Use `KwDef` (static name and comment, value `Kw`). Existing `k(name, value, comment)` constructs one. `keywords_record(&[KwDef]) -> Result<Record>` converts the ordered slice. `Kw::S` is a string, `Sa` a string slice, `Ua` a `u32` slice, `F` an `f32`, `R` a nested keyword slice and `T` a table reference. | own · `ms_create.rs:34–60,88–118` |
| O05 | Keep `ms_table_def(name: &str) -> Result<&'static TableDef>` working for the suffix of each `MS_` symbol, plus `""` as an alias of `"MAIN"`. Unknown names still error. Python uppercases the subtable argument. | own · `ms_create.rs:717–741`, `python/snel/core_ms_write.py:815–823` |
| O06 | Leave overrides in `ms_table_spec(name, extra, managers)`. A same-name extra replaces the original and goes to the end. Explicit managers remain caller input. Table-valued links are removed before construction. Give the base `MS_MAIN` only the version keyword, since pre-removal links cannot be observed. | own · `ms_create.rs:744–802` |
| O07 | Leave `default_ms_subtable(name, path, extra, managers)` and `default_ms(path, extra, managers)` in charge of creation and linking. Both return `Result<TableWriter>`. No SOURCE or visibility column is injected by the definitions. | own · `ms_create.rs:804–832`, `core/py/src/lib.rs:2422–2450` |
| O08 | `caltable::main_spec(&CalTable) -> Result<TableSpec>` consumes `CT_MAIN.columns()`, `.version` and `.comment`. Set unused `CT_MAIN.name` to `""` and `.keywords` to `&[]` as a local choice. Their old values are unobservable here. | own · `core/src/caltable.rs:62–112` |
| O09 | Preserve the caller's switch. `float_param` controls the parameter descriptor and `ParType` independently of the nonempty `vis_cal` string. Python infers the flag from presence of `FPARAM` in `main` only when no flag was supplied. | own · `caltable.rs:62–99`, `core_ms_write.py:858–904` |
| O10 | Leave `caltable::subtable_spec(name: &str) -> Result<TableSpec>` using the same MS definitions for the five linked children only. It takes their keywords directly. | own · `caltable.rs:115–134`, `core/py/src/lib.rs:2452–2486` |
| O11 | Leave per-call calibration keywords, links, row content, and any later `QU` or `QU_FIELDS` additions with their respective writers. Keep `ms_caltable_main` and `ms_caltable_subtable` available to `create_caltable`. | own · `core_ms_write.py:858` onward, `python/snel/formats/caltable.py:260–279` |

## Definition directory

Each row gives the complete column count and **output** header for that
definition. The two strings are `TableDesc` name and revision, separate from
the format number, `MS_VERSION` and the type/subtype in `table.info`. For
the static values that a caller replaces or removes see O06 and O08.

| ID | Export | Columns | Name | Revision | Table keywords | Probe |
| --- | --- | ---: | --- | --- | --- | --- |
| P001 | `MS_MAIN` | 21 | `""` | `""` | Version, then 12 links if attached | L4, L54, L87, L100 |
| P002 | `MS_ANTENNA` | 8 | `""` | `""` | None | L6, L88 |
| P003 | `MS_DATA_DESCRIPTION` | 3 | `""` | `""` | None | L8, L89 |
| P004 | `MS_FEED` | 12 | `""` | `""` | None | L10, L90 |
| P005 | `MS_FIELD` | 9 | `""` | `""` | None | L12, L91 |
| P006 | `MS_FLAG_CMD` | 8 | `""` | `""` | None | L14, L92 |
| P007 | `MS_HISTORY` | 9 | `""` | `""` | None | L16, L93 |
| P008 | `MS_OBSERVATION` | 9 | `""` | `""` | None | L18, L94 |
| P009 | `MS_POINTING` | 9 | `""` | `""` | None | L20, L95 |
| P010 | `MS_POLARIZATION` | 4 | `""` | `""` | None | L22, L96 |
| P011 | `MS_PROCESSOR` | 5 | `""` | `""` | None | L24, L97 |
| P012 | `MS_SPECTRAL_WINDOW` | 14 | `""` | `""` | None | L26, L98 |
| P013 | `MS_STATE` | 7 | `""` | `""` | None | L28, L99 |
| P014 | `MS_SOURCE` | 10 | `""` | `""` | None | L58, L102 |
| P015 | `CT_MAIN` | 13 | `vis_cal` | `"1.0"` | Calibration keys and five links | L30, L42, L75, L81 |

## Table keywords and product boundaries

The probe used `default.ms`, `G Jones` and `K Jones`. Variable strings below
come from the existing caller. The last column gives observed instances.
Keyword order is the order in the stored record. The order returned by
a dictionary reader can differ.

| ID | Field or product | Rule | Probe |
| --- | --- | --- | --- |
| P016 | Header | `TableDesc` format number 2, no private fields on these default products. | L4–58, even lines |
| P017 | Empty construction | Zero rows in every table created by the probe's empty calls. | L5–59, odd lines, L75–102 |
| P018 | MS MAIN info | Type `Measurement Set`, empty subtype for both creation modes. | L87, L100 |
| P019 | MAIN keyword 1 | `MS_VERSION` is scalar Float (7) with value `2.0`, also on standalone MAIN. | L4, L54 |
| P020 | MS links | After the version add exactly `ANTENNA`, `DATA_DESCRIPTION`, `FEED`, `FLAG_CMD`, `FIELD`, `HISTORY`, `OBSERVATION`, `POINTING`, `POLARIZATION`, `PROCESSOR`, `SPECTRAL_WINDOW`, `STATE` in that order. | L4, L60, L87 |
| P021 | Standalone MAIN | Same 21 columns, only the version keyword. | L54–55, L100 |
| P022 | Standalone POINTING | Same descriptor and bindings as in the default MS. | L20, L56, L95, L101 |
| P023 | Calibration info | Type `Calibration`, subtype and descriptor name both equal the supplied `vis_cal`. | L30, L42, L75, L81, L118–119, L130–131 |
| P024 | Calibration keyword 1 | `ParType` = `Complex` for CPARAM or `Float` for FPARAM, scalar String (11). | L30, L42, L118, L130 |
| P025 | Calibration keyword 2 | `MSName` = `ms_name`, scalar String (11), here `default.ms`. | L30, L42 |
| P026 | Calibration keyword 3 | `VisCal` = `vis_cal`, scalar String (11), here `G Jones` or `K Jones`. | L30, L42 |
| P027 | Calibration keyword 4 | `PolBasis` = `pol_basis`, scalar String (11), Python default `unknown`. | L30, L42 |
| P028 | Calibration keyword 5 | `CASA_Version` = `casa_version`, scalar String (11), Python default `6.7.6-14`. | L30, L42 |
| P029 | Calibration links | Append exactly `OBSERVATION`, `ANTENNA`, `FIELD`, `SPECTRAL_WINDOW`, `HISTORY` in that order. | L30, L42, L118, L130 |
| P030 | All links | For each child `X`, key `X` has Table type (12) with stored string `././X` and resolves to the child under that parent. | L4, L30, L42, L75, L81, L87 |
| P031 | Calibration children | Use the corresponding MS column and keyword lists unchanged for both parameter types. | L32–40, L44–52, even lines, L120–141 |
| P032 | Child info | All subtable types and subtypes are empty strings, including standalone SOURCE and POINTING. | L76–80, L82–86, L88–99, L101–102 |

## Interpreting the column rows

`Type` means the element type, also for arrays. The type names are the
`crate::aipsio::tp` constants. L3 maps `BOOL` to 0, `INT` to 5, `FLOAT`
to 7, `DOUBLE` to 8, `COMPLEX` to 9 and `STRING` to 11. These are boolean,
signed 32-bit integer, binary32, binary64, complex with two binary32
components and string respectively. Keyword types use separate array codes.

| ID | Field | Rule | Probe |
| --- | --- | --- | --- |
| P033 | Scalar | Rank 0 and shape `null` mean `array=false`, `ndim=0`, `shape=&[]` in the definition. Preserve the option even on scalars. | L4.6, L30.1, L75, L87 |
| P034 | Array | Non-null shape means `array=true`. `[]` leaves lengths open. Positive rank fixes the number of axes. Rank `-1` leaves that number open. | L4.2–3, L20.6, L30.9–13, L95 |
| P035 | Fixed array | `[n]` specifies one axis of length `n` with option 5. | L4.1, L6.1–2, L10.1, L18.1, L58.1–2 |
| P036 | Descriptor defaults | `dm` and `group` both `StandardStMan` on every column. | L4–58, even wire lines |
| P037 | Maximum length | Zero for all columns, including strings. | L4–58, even wire lines |
| P038 | Derived field | Numeric scalar zero, boolean false, string empty, array flag false. The array flag does not specify a cell value. | L4, L6, L30, L42 |
| P039 | MS binding | With no overrides, the actual manager and group are both `StandardStMan` outside POINTING. | L87–94, L96–100, L102 |
| P040 | POINTING binding | `ANTENNA_ID` uses `StandardStMan` group `SSMPointing`. All other columns use `IncrementalStMan` group `ISMPointing`. | L95, L101 |
| P041 | Calibration binding | Parent and each child use `StandardStMan` group `MSMTAB`. | L75–86, L119–141 odd lines |
| P042 | Units | Each nonempty units entry below is the complete `QuantumUnits` String array (24), shape `[number of strings]`. Preserve repeated entries. | L4.1, L10.2, L18.1, L58.2 |
| P043 | Fixed measure | A pair `kind/frame` denotes `MEASINFO` Record (25) containing `type=kind` then `Ref=frame`, both String (11). It follows `QuantumUnits`. | L4.1, L4.20, L6.1, L12.1 |
| P044 | Variable measure | `frequency/*` denotes `MEASINFO` Record (25) after `QuantumUnits`. Its only fields are P045–P048 in order. | L26.2–3, L128 |
| P045 | Frequency field 1 | `type` String (11) = `frequency`. | L26.2–3, L98 |
| P046 | Frequency field 2 | `VarRefCol` String (11) = `MEAS_FREQ_REF`. | L26.2–3, L98 |
| P047 | Frequency field 3 | `TabRefTypes` String array (24), shape `[10]`, values `["REST","LSRK","LSRD","BARY","GEO","TOPO","GALACTO","LGROUP","CMB","Undefined"]`. | L26.2–3, L98 |
| P048 | Frequency field 4 | `TabRefCodes` unsigned 32-bit array (19), shape `[10]`, values `[0,1,2,3,4,5,6,7,8,64]` in corresponding order. | L26.2–3, L98, L128 |
| P049 | Flag categories | `CATEGORY` denotes that exact key, a String array (24) of shape `[0]` with no elements. It is the only keyword on `FLAG_CATEGORY`. | L4.3, L54.3, L87, L142 |

## Ordered column descriptors

Each position is one-based within its table. `Opt` is the literal option
integer. The Units and Other fields give **all** column keywords using
P042–P049. A dash means absent. In particular no implicit units or reference
records are added for blank entries. Variable dimensions describe the storage
contract even when a populated row has a more specific scientific shape.

### MS_MAIN

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P050 | 1 | `UVW` | DOUBLE | 1 | `[3]` | 5 | `["m","m","m"]` | `uvw/ITRF` | L4.1 |
| P051 | 2 | `FLAG` | BOOL | 2 | `[]` | 0 | — | — | L4.2 |
| P052 | 3 | `FLAG_CATEGORY` | BOOL | 3 | `[]` | 0 | — | `CATEGORY` | L4.3 |
| P053 | 4 | `WEIGHT` | FLOAT | 1 | `[]` | 0 | — | — | L4.4 |
| P054 | 5 | `SIGMA` | FLOAT | 1 | `[]` | 0 | — | — | L4.5 |
| P055 | 6 | `ANTENNA1` | INT | 0 | `null` | 0 | — | — | L4.6 |
| P056 | 7 | `ANTENNA2` | INT | 0 | `null` | 0 | — | — | L4.7 |
| P057 | 8 | `ARRAY_ID` | INT | 0 | `null` | 0 | — | — | L4.8 |
| P058 | 9 | `DATA_DESC_ID` | INT | 0 | `null` | 0 | — | — | L4.9 |
| P059 | 10 | `EXPOSURE` | DOUBLE | 0 | `null` | 0 | `["s"]` | — | L4.10 |
| P060 | 11 | `FEED1` | INT | 0 | `null` | 0 | — | — | L4.11 |
| P061 | 12 | `FEED2` | INT | 0 | `null` | 0 | — | — | L4.12 |
| P062 | 13 | `FIELD_ID` | INT | 0 | `null` | 0 | — | — | L4.13 |
| P063 | 14 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L4.14 |
| P064 | 15 | `INTERVAL` | DOUBLE | 0 | `null` | 0 | `["s"]` | — | L4.15 |
| P065 | 16 | `OBSERVATION_ID` | INT | 0 | `null` | 0 | — | — | L4.16 |
| P066 | 17 | `PROCESSOR_ID` | INT | 0 | `null` | 0 | — | — | L4.17 |
| P067 | 18 | `SCAN_NUMBER` | INT | 0 | `null` | 0 | — | — | L4.18 |
| P068 | 19 | `STATE_ID` | INT | 0 | `null` | 0 | — | — | L4.19 |
| P069 | 20 | `TIME` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L4.20 |
| P070 | 21 | `TIME_CENTROID` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L4.21 |

### MS_ANTENNA

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P071 | 1 | `OFFSET` | DOUBLE | 1 | `[3]` | 5 | `["m","m","m"]` | `position/ITRF` | L6.1 |
| P072 | 2 | `POSITION` | DOUBLE | 1 | `[3]` | 5 | `["m","m","m"]` | `position/ITRF` | L6.2 |
| P073 | 3 | `TYPE` | STRING | 0 | `null` | 0 | — | — | L6.3 |
| P074 | 4 | `DISH_DIAMETER` | DOUBLE | 0 | `null` | 0 | `["m"]` | — | L6.4 |
| P075 | 5 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L6.5 |
| P076 | 6 | `MOUNT` | STRING | 0 | `null` | 0 | — | — | L6.6 |
| P077 | 7 | `NAME` | STRING | 0 | `null` | 0 | — | — | L6.7 |
| P078 | 8 | `STATION` | STRING | 0 | `null` | 0 | — | — | L6.8 |

### MS_DATA_DESCRIPTION

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P079 | 1 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L8.1 |
| P080 | 2 | `POLARIZATION_ID` | INT | 0 | `null` | 0 | — | — | L8.2 |
| P081 | 3 | `SPECTRAL_WINDOW_ID` | INT | 0 | `null` | 0 | — | — | L8.3 |

### MS_FEED

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P082 | 1 | `POSITION` | DOUBLE | 1 | `[3]` | 5 | `["m","m","m"]` | `position/ITRF` | L10.1 |
| P083 | 2 | `BEAM_OFFSET` | DOUBLE | 2 | `[]` | 0 | `["rad","rad"]` | `direction/J2000` | L10.2 |
| P084 | 3 | `POLARIZATION_TYPE` | STRING | 1 | `[]` | 0 | — | — | L10.3 |
| P085 | 4 | `POL_RESPONSE` | COMPLEX | 2 | `[]` | 0 | — | — | L10.4 |
| P086 | 5 | `RECEPTOR_ANGLE` | DOUBLE | 1 | `[]` | 0 | `["rad"]` | — | L10.5 |
| P087 | 6 | `ANTENNA_ID` | INT | 0 | `null` | 0 | — | — | L10.6 |
| P088 | 7 | `BEAM_ID` | INT | 0 | `null` | 0 | — | — | L10.7 |
| P089 | 8 | `FEED_ID` | INT | 0 | `null` | 0 | — | — | L10.8 |
| P090 | 9 | `INTERVAL` | DOUBLE | 0 | `null` | 0 | `["s"]` | — | L10.9 |
| P091 | 10 | `NUM_RECEPTORS` | INT | 0 | `null` | 0 | — | — | L10.10 |
| P092 | 11 | `SPECTRAL_WINDOW_ID` | INT | 0 | `null` | 0 | — | — | L10.11 |
| P093 | 12 | `TIME` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L10.12 |

### MS_FIELD

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P094 | 1 | `DELAY_DIR` | DOUBLE | 2 | `[]` | 0 | `["rad","rad"]` | `direction/J2000` | L12.1 |
| P095 | 2 | `PHASE_DIR` | DOUBLE | 2 | `[]` | 0 | `["rad","rad"]` | `direction/J2000` | L12.2 |
| P096 | 3 | `REFERENCE_DIR` | DOUBLE | 2 | `[]` | 0 | `["rad","rad"]` | `direction/J2000` | L12.3 |
| P097 | 4 | `CODE` | STRING | 0 | `null` | 0 | — | — | L12.4 |
| P098 | 5 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L12.5 |
| P099 | 6 | `NAME` | STRING | 0 | `null` | 0 | — | — | L12.6 |
| P100 | 7 | `NUM_POLY` | INT | 0 | `null` | 0 | — | — | L12.7 |
| P101 | 8 | `SOURCE_ID` | INT | 0 | `null` | 0 | — | — | L12.8 |
| P102 | 9 | `TIME` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L12.9 |

### MS_FLAG_CMD

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P103 | 1 | `APPLIED` | BOOL | 0 | `null` | 0 | — | — | L14.1 |
| P104 | 2 | `COMMAND` | STRING | 0 | `null` | 0 | — | — | L14.2 |
| P105 | 3 | `INTERVAL` | DOUBLE | 0 | `null` | 0 | `["s"]` | — | L14.3 |
| P106 | 4 | `LEVEL` | INT | 0 | `null` | 0 | — | — | L14.4 |
| P107 | 5 | `REASON` | STRING | 0 | `null` | 0 | — | — | L14.5 |
| P108 | 6 | `SEVERITY` | INT | 0 | `null` | 0 | — | — | L14.6 |
| P109 | 7 | `TIME` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L14.7 |
| P110 | 8 | `TYPE` | STRING | 0 | `null` | 0 | — | — | L14.8 |

### MS_HISTORY

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P111 | 1 | `APP_PARAMS` | STRING | 1 | `[]` | 0 | — | — | L16.1 |
| P112 | 2 | `CLI_COMMAND` | STRING | 1 | `[]` | 0 | — | — | L16.2 |
| P113 | 3 | `APPLICATION` | STRING | 0 | `null` | 0 | — | — | L16.3 |
| P114 | 4 | `MESSAGE` | STRING | 0 | `null` | 0 | — | — | L16.4 |
| P115 | 5 | `OBJECT_ID` | INT | 0 | `null` | 0 | — | — | L16.5 |
| P116 | 6 | `OBSERVATION_ID` | INT | 0 | `null` | 0 | — | — | L16.6 |
| P117 | 7 | `ORIGIN` | STRING | 0 | `null` | 0 | — | — | L16.7 |
| P118 | 8 | `PRIORITY` | STRING | 0 | `null` | 0 | — | — | L16.8 |
| P119 | 9 | `TIME` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L16.9 |

### MS_OBSERVATION

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P120 | 1 | `TIME_RANGE` | DOUBLE | 1 | `[2]` | 5 | `["s"]` | `epoch/UTC` | L18.1 |
| P121 | 2 | `LOG` | STRING | 1 | `[]` | 0 | — | — | L18.2 |
| P122 | 3 | `SCHEDULE` | STRING | 1 | `[]` | 0 | — | — | L18.3 |
| P123 | 4 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L18.4 |
| P124 | 5 | `OBSERVER` | STRING | 0 | `null` | 0 | — | — | L18.5 |
| P125 | 6 | `PROJECT` | STRING | 0 | `null` | 0 | — | — | L18.6 |
| P126 | 7 | `RELEASE_DATE` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L18.7 |
| P127 | 8 | `SCHEDULE_TYPE` | STRING | 0 | `null` | 0 | — | — | L18.8 |
| P128 | 9 | `TELESCOPE_NAME` | STRING | 0 | `null` | 0 | — | — | L18.9 |

### MS_POINTING

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P129 | 1 | `DIRECTION` | DOUBLE | 2 | `[]` | 0 | `["rad","rad"]` | `direction/J2000` | L20.1 |
| P130 | 2 | `ANTENNA_ID` | INT | 0 | `null` | 0 | — | — | L20.2 |
| P131 | 3 | `INTERVAL` | DOUBLE | 0 | `null` | 0 | `["s"]` | — | L20.3 |
| P132 | 4 | `NAME` | STRING | 0 | `null` | 0 | — | — | L20.4 |
| P133 | 5 | `NUM_POLY` | INT | 0 | `null` | 0 | — | — | L20.5 |
| P134 | 6 | `TARGET` | DOUBLE | -1 | `[]` | 0 | `["rad","rad"]` | `direction/J2000` | L20.6 |
| P135 | 7 | `TIME` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L20.7 |
| P136 | 8 | `TIME_ORIGIN` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L20.8 |
| P137 | 9 | `TRACKING` | BOOL | 0 | `null` | 0 | — | — | L20.9 |

### MS_POLARIZATION

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P138 | 1 | `CORR_TYPE` | INT | 1 | `[]` | 0 | — | — | L22.1 |
| P139 | 2 | `CORR_PRODUCT` | INT | 2 | `[]` | 0 | — | — | L22.2 |
| P140 | 3 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L22.3 |
| P141 | 4 | `NUM_CORR` | INT | 0 | `null` | 0 | — | — | L22.4 |

### MS_PROCESSOR

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P142 | 1 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L24.1 |
| P143 | 2 | `MODE_ID` | INT | 0 | `null` | 0 | — | — | L24.2 |
| P144 | 3 | `TYPE` | STRING | 0 | `null` | 0 | — | — | L24.3 |
| P145 | 4 | `TYPE_ID` | INT | 0 | `null` | 0 | — | — | L24.4 |
| P146 | 5 | `SUB_TYPE` | STRING | 0 | `null` | 0 | — | — | L24.5 |

### MS_SPECTRAL_WINDOW

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P147 | 1 | `MEAS_FREQ_REF` | INT | 0 | `null` | 0 | — | — | L26.1 |
| P148 | 2 | `CHAN_FREQ` | DOUBLE | 1 | `[]` | 0 | `["Hz"]` | `frequency/*` | L26.2 |
| P149 | 3 | `REF_FREQUENCY` | DOUBLE | 0 | `null` | 0 | `["Hz"]` | `frequency/*` | L26.3 |
| P150 | 4 | `CHAN_WIDTH` | DOUBLE | 1 | `[]` | 0 | `["Hz"]` | — | L26.4 |
| P151 | 5 | `EFFECTIVE_BW` | DOUBLE | 1 | `[]` | 0 | `["Hz"]` | — | L26.5 |
| P152 | 6 | `RESOLUTION` | DOUBLE | 1 | `[]` | 0 | `["Hz"]` | — | L26.6 |
| P153 | 7 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L26.7 |
| P154 | 8 | `FREQ_GROUP` | INT | 0 | `null` | 0 | — | — | L26.8 |
| P155 | 9 | `FREQ_GROUP_NAME` | STRING | 0 | `null` | 0 | — | — | L26.9 |
| P156 | 10 | `IF_CONV_CHAIN` | INT | 0 | `null` | 0 | — | — | L26.10 |
| P157 | 11 | `NAME` | STRING | 0 | `null` | 0 | — | — | L26.11 |
| P158 | 12 | `NET_SIDEBAND` | INT | 0 | `null` | 0 | — | — | L26.12 |
| P159 | 13 | `NUM_CHAN` | INT | 0 | `null` | 0 | — | — | L26.13 |
| P160 | 14 | `TOTAL_BANDWIDTH` | DOUBLE | 0 | `null` | 0 | `["Hz"]` | — | L26.14 |

### MS_STATE

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P161 | 1 | `CAL` | DOUBLE | 0 | `null` | 0 | `["K"]` | — | L28.1 |
| P162 | 2 | `FLAG_ROW` | BOOL | 0 | `null` | 0 | — | — | L28.2 |
| P163 | 3 | `LOAD` | DOUBLE | 0 | `null` | 0 | `["K"]` | — | L28.3 |
| P164 | 4 | `OBS_MODE` | STRING | 0 | `null` | 0 | — | — | L28.4 |
| P165 | 5 | `REF` | BOOL | 0 | `null` | 0 | — | — | L28.5 |
| P166 | 6 | `SIG` | BOOL | 0 | `null` | 0 | — | — | L28.6 |
| P167 | 7 | `SUB_SCAN` | INT | 0 | `null` | 0 | — | — | L28.7 |

### MS_SOURCE

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P168 | 1 | `DIRECTION` | DOUBLE | 1 | `[2]` | 5 | `["rad","rad"]` | `direction/J2000` | L58.1 |
| P169 | 2 | `PROPER_MOTION` | DOUBLE | 1 | `[2]` | 5 | `["rad/s"]` | — | L58.2 |
| P170 | 3 | `CALIBRATION_GROUP` | INT | 0 | `null` | 0 | — | — | L58.3 |
| P171 | 4 | `CODE` | STRING | 0 | `null` | 0 | — | — | L58.4 |
| P172 | 5 | `INTERVAL` | DOUBLE | 0 | `null` | 0 | `["s"]` | — | L58.5 |
| P173 | 6 | `NAME` | STRING | 0 | `null` | 0 | — | — | L58.6 |
| P174 | 7 | `NUM_LINES` | INT | 0 | `null` | 0 | — | — | L58.7 |
| P175 | 8 | `SOURCE_ID` | INT | 0 | `null` | 0 | — | — | L58.8 |
| P176 | 9 | `SPECTRAL_WINDOW_ID` | INT | 0 | `null` | 0 | — | — | L58.9 |
| P177 | 10 | `TIME` | DOUBLE | 0 | `null` | 0 | `["s"]` | `epoch/UTC` | L58.10 |

### CT_MAIN

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P178 | 1 | `TIME` | DOUBLE | 0 | `null` | 5 | `["s"]` | `epoch/UTC` | L30.1 |
| P179 | 2 | `FIELD_ID` | INT | 0 | `null` | 5 | — | — | L30.2 |
| P180 | 3 | `SPECTRAL_WINDOW_ID` | INT | 0 | `null` | 5 | — | — | L30.3 |
| P181 | 4 | `ANTENNA1` | INT | 0 | `null` | 5 | — | — | L30.4 |
| P182 | 5 | `ANTENNA2` | INT | 0 | `null` | 5 | — | — | L30.5 |
| P183 | 6 | `INTERVAL` | DOUBLE | 0 | `null` | 5 | `["s"]` | — | L30.6 |
| P184 | 7 | `SCAN_NUMBER` | INT | 0 | `null` | 5 | — | — | L30.7 |
| P185 | 8 | `OBSERVATION_ID` | INT | 0 | `null` | 5 | — | — | L30.8 |
| P186 | 9 | `CPARAM` | COMPLEX | -1 | `[]` | 0 | — | — | L30.9 |
| P187 | 10 | `PARAMERR` | FLOAT | -1 | `[]` | 0 | — | — | L30.10 |
| P188 | 11 | `FLAG` | BOOL | -1 | `[]` | 0 | — | — | L30.11 |
| P189 | 12 | `SNR` | FLOAT | -1 | `[]` | 0 | — | — | L30.12 |
| P190 | 13 | `WEIGHT` | FLOAT | -1 | `[]` | 0 | — | — | L30.13 |

### Floating parameter variant of CT_MAIN

Replace position 9 only. All other positions match L30, as checked against
L42, L118 and L130. Keep the complex column in the base definition so the
existing caller can find it.

| ID | # | Column | Type | Rank | Shape | Opt | Units | Other | Probe |
| --- | ---: | --- | --- | ---: | --- | ---: | --- | --- | --- |
| P191 | 9 | `FPARAM` | FLOAT | -1 | `[]` | 0 | — | — | L42.9 |

## Comparison with the references

The [MS v2.0 layout and table lists in Note 229][N] describe scientific
cells. The variable arrays here often store just the rank. For example,
the note relates FLAG to correlations and channels, CORR_PRODUCT to pairs
of receptors per correlation and the three FIELD directions to pairs of
polynomial coefficients. None of those lengths is a fixed descriptor
dimension in L4, L22 or L12. The unit lists on the wire count components
as written. In particular `TIME_RANGE` and `PROPER_MOTION` each carry
one unit string for two values. The note permits different known UVW
references. Both outputs use ITRF for UVW and J2000 for PHASE_DIR.

The [CASA calibration chapter][C] describes solution tables. [calstat][S]
and [flagdata][F] describe the columns tasks use. They do not supply
the complete ordered NewCalTable descriptor. In particular, `gain` in
calstat's task signature is not an extra G column. The flagdata paragraph
on older tables calls an observation column `OBSERVATION`. The current
products have `OBSERVATION_ID` in MAIN and an `OBSERVATION` table link.
The flagdata description of automated flagging and its clipping options
also give different column subsets. The probes include `WEIGHT` on both
G and K. Neither list is an exhaustive schema.

### For a later fix

These are compatibility questions for the owner. M3 retains the observed
results. The historical causes of the differences are unknown.

| Topic | Public description | What the two writers do and what stays frozen |
| --- | --- | --- |
| HISTORY.OBJECT_ID | [Note 229][N], HISTORY format and ObjectID description, gives String and allows a blank. | Both write scalar Int (L16.5, L93, L124, L154–155), including calibration HISTORY. Keep Int. Changing this would change the column type. |
| POINTING.TARGET | [Note 229][N], POINTING format, gives a double matrix with two components and `NUM_POLY+1` terms. | Both leave rank unspecified (L20.6, L95, L158–159). Keep `-1`. The descriptor allows shapes outside the documented matrix. No populated cell was tested. |
| Empty MAIN | [Note 229][N], MAIN data notes, recommends at least one of DATA, FLOAT_DATA and LAG_DATA in an MS. | None is in the bare template (L4, L54). The simulator supplies DATA (L142). Keep 21 columns. Check completeness when producing a usable MS, separately from creating an empty template. |

### Other differences and limits of comparison

| Topic | Evidence and interpretation |
| --- | --- |
| Frequency reference | [Note 229][N] explicitly discusses `MEAS_FREQ_REF` for CHAN_FREQ. Both writers attach the selector to REF_FREQUENCY too (L26, L128, L166). The public text leaves the exact codes open. CASA presents `TabRefCodes` as `uint64` (L98), while the stored code 19 is an array of UInt. Preserve the wire type. |
| FEED offsets | The [FEED entry][N] describes offsets in the antenna frame. Both writers tag BEAM_OFFSET as direction with J2000 (L10, L90, L148–149). That tag alone does not determine how values were measured. No coordinate conversion belongs in M3. |
| CASA MS | The simulator product as read after the calibrater calls has 24 columns, the same first 21 names and types, then rank-two Complex DATA, MODEL_DATA and CORRECTED_DATA. It also has seven private hypercolumn records and a SOURCE link (L142–143). The first 21 stored descriptors differ only in the managers and groups of FLAG, FLAG_CATEGORY, WEIGHT and SIGMA. Actual bindings also differ. Preserve the snelkat defaults. |
| MS children | All 12 common MS children have matching decoded descriptors (L6–28 versus L144–162 and L166–168, even lines, following aliases). CASA's own readbacks of these children alias the snelkat readbacks. |
| SOURCE | Standalone snelkat has the ten fields above (L58, L102). CASA's simulator has 16 (L165). It places the ten shared names in alphabetical order, leaves both DIRECTION and PROPER_MOTION at rank `-1` and option 0, then adds POSITION, PULSAR_ID, REST_FREQUENCY, SOURCE_MODEL, SYSVEL and TRANSITION. [Note 229][N] lists these six as optional. Keep the fixed pairs and original order for snelkat. |
| Calibration | Both complex column lists match each other, as do both real lists (L30, L42, L118, L130). The differing descriptor name, subtype, `VisCal` and `MSName` reflect different inputs (`G Jones`/`K Jones`, `default.ms` versus `G`/`K`, `empty.ms`). The five children of each calibration product match the corresponding MS definitions (L32–52, L120–141). |
| Scope of evidence | These are newly created zero-row tables. Access to a generic table, a calibrated observation, and scientific correctness of row contents are distinct checks. No solver, frame conversion or data processing was run. |

## Acceptance gate for the eventual implementation

| ID | Required check | Basis |
| --- | --- | --- |
| O12 | Build against the existing callers and exercise the same six creation calls as the Windows probe, including both G and K. Require the exact L60 inventory of 28 tables. | own · owner gate and probe coverage |
| O13 | Compare decoded products with L4–59, expanding aliases. Require identical table and ordered column names, element types, scalar/array status, ranks, shapes, options, default fields and managers. Compare table info and actual bindings against L75–102. | own · project gate |
| O14 | Require identical keyword sets, stored order, types, shapes, values, units and nested records at every level. Compare relative link values on disk and resolved destinations relative to each new parent. No path-dependent absolute prefix is specified. | own · owner gate |
| O15 | Require **each** of python-casacore, casacure and CASA to open **every** created table, including the standalone products and all linked children. Check row counts, ordered names and link resolution. Record failures or skips as incomplete. | own · owner gate |
| O16 | Table, column and keyword comment text may differ. Use empty or independently written comments. Whole-file `table.dat` byte identity is waived unless the owner accepts the comments as interface data. This exception covers no other field or scientific output. | own · owner gate |

The tests `ms_descriptions_build` and `k_tables_have_fparam_and_float_partype`
exercise the Rust integration. `tests/test_e4_table_create.py` checks default
creation and populated calibration data. `tests/test_t1_casacure_oracle.py`
includes `test_default_ms_reads_back` and `test_caltable_reads_back`.
These checks cover parts of the gate. Glacier's log establishes that CASA
opens all 28 **baseline** tables. The full three-reader gate remains open
for the replacement.

## Reproduction and receipts

The first run wrote [casa.py](results/mit-spec-m3/casa.py) and stopped
when WSL denied access (`Wsl/Service/E_ACCESSDENIED`, underlying cause
unknown). Glacier supplied [casa_glacier.py](results/mit-spec-m3/casa_glacier.py)
and [the full output](results/mit-spec-m3/casa-output-glacier-1.txt).
The only changed block selects Docker for the Linux invocation. From
`D:\rang\tmp\m3-spec\src` the combined command is

```powershell
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:CARGO_TARGET_DIR = 'D:\rang\tmp\m3-spec\src\target'
& 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe' -I -B .\research\results\mit-spec-m3\casa_glacier.py --glacier
```

The wrapper passes its live Windows directory name to the original
`casa.py`. For this receipt, the expanded command was

```text
wsl -d Ubuntu -- docker run --rm --network none -e HOME=/tmp -v /mnt/d/rang/tmp/m3-spec/src:/mnt/d/rang/tmp/m3-spec/src --entrypoint /opt/casa/bin/python rang-o-casa:6.7.6.14 -I /mnt/d/rang/tmp/m3-spec/src/research/results/mit-spec-m3/casa.py m3-et023yys
```

The final argument changes each run. The wrapper removes the scratch
tables after both processes finish. The Linux process creates its own
products under the same probe directory (`m3-4lei4gde/products` in
this log). There is no random data or seed.

| Lines | Outcome |
| --- | --- |
| 3–60 | snelkat 0.7.0 created one default MS with 12 children, standalone MAIN, POINTING and SOURCE, and G and K each with five children. All 28 wire reads and `describe` checks succeeded. |
| 63–74 | CASA 6.7.6-14 warned about the measures data path and its maintenance. No measure conversions were attempted. |
| 75–102 | All 28 Windows products opened with `casatools.table`. Across 282 column occurrences I checked name, element type, scalar/array, rank, fixed dimensions, option, effective binding and keyword values against the decoded descriptors and binding rules. No mismatch. Reader arrays were compared by shape and values, links by child name, with storage types and order taken from the wire. |
| 103–117 | `simulator.open` succeeded. Both standalone `createcaltable` calls returned false. The diagnostic requires an open MS. After `calibrater.open` with `addcorr=False`, `addmodel=False`, the Complex/G and Float/K calls with `singlechan=True` returned true. |
| 118–171 | CASA opened all 26 of its products. The script decoded 25 raw descriptors. At L164 `wire/empty.ms/SOURCE` raised `KeyError: 25`. The probe's scalar default decoder has no entry for record type 25. L165 reports a scalar record `SOURCE_MODEL`, consistent with that failure. The exact failing field was not traced. Only the simulator SOURCE raw descriptor remains unavailable. L170 retains the error despite exit status 0. |

In this continuation I reran only the Windows half with the same environment
and `-I -B .\research\results\mit-spec-m3\casa.py --windows-only`. Exit 0,
0.76 s elapsed on glacier. All 60 output lines matched L1–60 after splitting
line endings. This compares probe text, with comments omitted. No claim about
file bytes follows. No new Linux run is needed to specify the target.

As a transcription check I parsed the 142 Markdown column rows (141 base
positions and one replacement), expanded the units and measure records,
and reconstructed the ordered columns for all 28 Windows products. All
282 decoded entries matched the logged fields. The two ordered link lists
also matched the stored table keywords. These checks used the supplied
records, without running a replacement implementation.

| File in `research/results/mit-spec-m3/` | SHA-256 of supplied file |
| --- | --- |
| `casa.py` | `d57f56cc3e980f370ec9808dcfbfcdda69208bebe96604c712488ef0677563a2` |
| `casa_glacier.py` | `0dd7bde338c115fa61206f281dab2f866dbaa7ff0ed00d0e981b564426175259` |
| `casa-output-glacier-1.txt` | `f68d83a371d120994cbc521d7b44e87e8b57697c552609d7c415ac9017fc92c4` |

## Reading and URL register

All web retrievals and attempts below were on 2026-12-28. No external
document or URL was opened in the first writing run. References in the
public requirements use these same URLs.

- [AIPS++ Note 229, MeasurementSet definition version 2.0][N], Kemball and Wieringa, 2000-01-21. The direct page and in-page search were unavailable. I read indexed extracts of this URL returned by targeted searches, including layout, Measures, MAIN and the individual subtable entries. I did not retrieve a complete live copy.
- The [HTTP variant](http://casa.nrao.edu/aips2_docs/notes/229/229.html) and [alternate memo address](https://casa.nrao.edu/Memos/229.html) also failed to open. Neither supplied evidence.
- [CASAdocs Synthesis Calibration][C], especially Calibration Philosophy. I also read a search extract from [the latest edition](https://casadocs.readthedocs.io/en/latest/notebooks/synthesis_calibration.html).
- [CASAdocs calstat][S], axis and datacolumn, and [CASAdocs flagdata][F], calibration-table flagging and clipping.
- [CASAdocs CASA Fundamentals](https://casadocs.readthedocs.io/en/stable/notebooks/casa-fundamentals.html), including an indexed extract of [version 6.4.3](https://casadocs.readthedocs.io/en/v6.4.3/notebooks/casa-fundamentals.html), and [Data Examination/Editing](https://casadocs.readthedocs.io/en/stable/notebooks/data_examination.html), calibration-table selection and display. These supplied context only.

Local reading, including the first run's log, comprised the supplied owner
brief, `AGENTS.md`, the opening of `research/README.md`, current status
and opening log records in `research/STATE.md`, the earlier version of
this hand-off, and the three files identified by hash above. Selected
interface declarations, calls, tests and data-format fields came from
`core/src/{lib,ms_create,caltable,ms,ms_desc,aipsio,gemclean/input}.rs`,
`core/py/src/lib.rs`, `python/snel/{core_ms,core_ms_write,simtruth_ms,formats/caltable}.py`,
`tests/test_e4_table_create.py` and `tests/test_t1_casacure_oracle.py`.
The trace of Rust references was confined to the exported caller and test
trees. No upstream implementation supplied a rule.

[N]: https://casa.nrao.edu/aips2_docs/notes/229/229.html
[C]: https://casadocs.readthedocs.io/en/stable/notebooks/synthesis_calibration.html
[S]: https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.information.calstat.html
[F]: https://casadocs.readthedocs.io/en/stable/api/tt/casatasks.flagging.flagdata.html

## For the coordinator

Freeze this note with the probe and its output. The export has no branch
or commit. Glacier handles the commit and subsequent independent stages.
The remaining evidence gap concerns the simulator's expanded SOURCE only.
The acceptance checks on the replacement, including all three readers and
the ordinary default-output checks, remain for those stages.
