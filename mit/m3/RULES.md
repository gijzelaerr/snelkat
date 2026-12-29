# SPDX-License-Identifier: MIT

# M3 round 3 rule ledger

[The frozen spec](../../research/mit-spec-m3.md) and review 3 define 219 numbered rules.
**Passed** means the standalone schema or comparison itself can establish the rule.
**Not standalone** includes partial checks and agreements that rely on replacement neighbours
represented by doubles. An exact replay through doubles does not verify those neighbours.
The amendments refine existing rules and do not add to the denominator.

**156 passed, 63 not standalone, 0 failed.**

Round 3 on glacier took [00:03:17](HOURS.md) on 2026-12-28. All 7 Rust
tests and 11 replay tests passed, including the fresh 0.7.0 comparison.

[The second join](../../research/results/mit-join-m3-report.md) corrected
round 2's assumption that the constructor inserts a parameter column.
`CT_MAIN` supplies `CPARAM` at slot 9. The constructor keeps it for complex
solutions and replaces it with `FPARAM` for float solutions. Rust now checks
B176 directly. The double reproduces the missing-`CPARAM` error on the float
path. Replay checks the complete order against S and the descriptors against C.
P09 and B177 still need the joined float constructor.

[Review 1, P2.1](../../research/results/mit-code-review-m3.md) establishes the
descriptor headers omitted by S and C. Rust checks empty name, version and
comment on MS MAIN and all shared child templates. Only `CT_MAIN` supplies
`1.0` and `New calibration table`. Its name is a runtime value. The replay
checks the projected headers separately from table info. The second join
confirmed the headers in all 110 compared tables. Round 3 keeps those fields.

## Public format

| ID | Status | Evidence or remaining dependency |
| --- | --- | --- |
| P01 | Not standalone | The MS constructor appends links. The projection checks their type and child target. |
| P02 | Not standalone | The constructor owns link uniqueness and physical child creation. |
| P03 | Not standalone | The supplied declaration withholds the value of DEFAULT_SUBTABLES. Its test double uses review 3. |
| P04 | Passed | The table keyword test matches Kw::F and compares the bits with 2.0_f32. |
| P05 | Passed | The descriptor test checks an empty Kw::Sa in the FLAG_CATEGORY column record. |
| P06 | Passed | The frequency test resolves both reference names to the integer MEAS_FREQ_REF column. |
| P07 | Passed | The calibration test checks the link, window ID and location of the frequency labels. Schema scope only. |
| P08 | Passed | The calibration test checks distinct scalar ANTENNA1 and ANTENNA2 fields. |
| P09 | Not standalone | Rust checks CPARAM, SNR and WEIGHT. The float constructor supplies FPARAM. |

## Interface and gates

| ID | Status | Evidence or remaining dependency |
| --- | --- | --- |
| O01 | Passed | The external Rust tests import the public module and use all 15 declared TableDef symbols. |
| O02 | Not standalone | The extension binding and default_ms writer are absent. S exercises the public call. |
| O03 | Not standalone | The extension and default_ms_subtable writer are absent. S covers both MAIN aliases. |
| O04 | Not standalone | The ColumnArgs converter belongs to the binding. M3 takes no tuples. |
| O05 | Not standalone | The ManagerArgs converter belongs to the binding. S supplies empty manager lists. |
| O06 | Not standalone | The conversion to ColDesc requires new_coldesc and a real Record. |
| O07 | Not standalone | Manager tuple conversion and ism_computed belong to the binding. |
| O08 | Not standalone | The binding and calibration main_spec builder are absent. S supplies both switches. |
| O09 | Not standalone | The binding and calibration subtable_spec builder are absent. S covers name dispatch. |
| O10 | Not standalone | The calibration constructor must set the descriptor name from VisCal and carry the template version and comment into TableSpec. |
| O11 | Not standalone | Actual writer lifetime and exception mapping need the extension. The projection compares the 27 rejections. |
| O12 | Not standalone | Only the baseline has an open writer. The supplement checks both call forms and context entry and exit. |
| O13 | Not standalone | SOURCE with one REST_FREQUENCY needs the wrapper. The supplement checks its baseline triples. |
| O14 | Not standalone | S covers the positional suffix. The supplement checks the short form on the baseline. No replacement wrapper. |
| O15 | Not standalone | S runs against the catalogue with in-memory neighbours. Filesystem discovery and rejection paths still need the joined writer. |
| O16 | Not standalone | All 118 projections match ordered descriptors. Rust checks scalar rank zero per review 1. Verify final order, overrides, managers and headers on disk. |
| O17 | Not standalone | C values and review 3 order match in memory. Info, special records and final link order need the joined writer. |
| O18 | Not standalone | Rust checks Kw::F and Kw::Ua directly. No replacement disk file exists for a type-preserving reader. |
| O19 | Not standalone | No replacement table.dat to open or resolve with the three readers. |
| O20 | Passed | The probe comparator omits column comments and readme text. The header check covers the required table comment. No table.dat byte comparison. |
| O21 | Not standalone | The separate default-result suite requires an integrated build and fixtures. No default-result claim. |

## Construction and metadata

| ID | Status | Evidence or remaining dependency |
| --- | --- | --- |
| B001 | Not standalone | The MS constructor creates the tree and sets row counts. S compares virtual discovery. |
| B002 | Not standalone | MS_VERSION is direct. The complete link order is supplied by the DEFAULT_SUBTABLES double. |
| B003 | Not standalone | MS info is assigned by the constructor outside TableDef. |
| B004 | Not standalone | MS_MAIN has the standalone schema. Dispatch, row count and child creation need the constructor. |
| B005 | Not standalone | The 13 children have direct schema tests. Standalone dispatch and default membership need the constructor. |
| B006 | Not standalone | The extension produces OSError. S compares each rejected input and its full message. |
| B007 | Not standalone | Case conversion is a Python wrapper operation. S compares the lowercase request. |
| B008 | Not standalone | The PROBE descriptor is supplied at runtime. S and C compare its appended position and fields. |
| B009 | Not standalone | The caller supplies all five visibility descriptors. S and C compare the whole projected tree. |
| B010 | Not standalone | The constructor deduplicates extras. S covers duplicates and the supplement covers last-wins. |
| B011 | Not standalone | TIME replacement belongs to the constructor. C compares both types, the displaced slot and missing metadata. |
| B012 | Not standalone | SOURCE extras are supplied at runtime. S and C compare the three appended fields. |
| B013 | Not standalone | Calibration child selection and group reassignment belong to subtable_spec. |
| B014 | Not standalone | The calibration builder and binding reject unknown names. S compares all errors including whitespace. |
| B015 | Not standalone | VisCal validation belongs to the builder. S and the supplement isolate the empty field. |
| B016 | Not standalone | The writer sets nrows. S and the supplement check rows including the three-row child. |
| B017 | Not standalone | The builder supplies Calibration in table info outside TableDef. |
| B018 | Not standalone | The builder copies VisCal to the subtype. C compares all supplied values. |
| B019 | Not standalone | The template has the VisCal string slot. The builder supplies its value. |
| B020 | Not standalone | The template has the MSName string slot. The builder supplies the path. |
| B021 | Not standalone | The template has the PolBasis string slot. The builder supplies its value. |
| B022 | Not standalone | The template has the CASA_Version string slot. The builder supplies its value. |
| B023 | Not standalone | The builder keeps CPARAM and sets ParType to Complex. Replay includes K Jones with float_param false. |
| B024 | Not standalone | The builder replaces CPARAM with FPARAM and sets ParType to Float. Replay includes G Jones with float_param true. |
| B025 | Not standalone | The template order and targets are direct. Preserving them in raw and linked outputs needs the builder. |
| B026 | Not standalone | Absence of child files requires actual raw creation and discovery. |
| B027 | Not standalone | Physical assembly of five children belongs to the Python wrapper and writer. |
| B028 | Not standalone | The table keyword test verifies empty child records. Info is outside TableDef. |
| B029 | Not standalone | Special records are produced by the table writer outside TableDef. |
| B030 | Passed | The managers test verifies the default type and group for all MS templates outside POINTING. |
| B031 | Passed | The managers test checks the StandardStMan and SSMPointing pair. |
| B032 | Passed | The managers test checks IncrementalStMan and ISMPointing on the other eight fields. |
| B033 | Not standalone | Rust checks all 13 CT_MAIN columns. The builder must preserve the group on FPARAM and regroup shared MS children. |
| B034 | Not standalone | ColDef has no maxlen field. Descriptor conversion must supply the zero limit. |
| B035 | Passed | The row test and the two probe views compare all six type codes and scalar versus array flags. |
| B036 | Passed | The descriptor test checks the sole CATEGORY field and its empty string vector. |
| B037 | Passed | Both frequency records have the ordered variable reference fields and no Ref. |
| B038 | Passed | Both Kw::Ua values compare with the complete u32 array from review 3. |
| B039 | Passed | Both ordered string arrays compare with all ten labels at the corresponding code positions. |

## Ordered descriptors

The Rust row test compares the 141 template descriptors in B040–B176 and B178–B181
with their Markdown blocks and final slots. Replay checks all descriptors against
S and C, including the float replacement B177 and caller inputs B182–B189.

| ID | Status | Table, slot and column |
| --- | --- | --- |
| B040 | Passed | MS MAIN 1 `UVW` |
| B041 | Passed | MS MAIN 2 `FLAG` |
| B042 | Passed | MS MAIN 3 `FLAG_CATEGORY` |
| B043 | Passed | MS MAIN 4 `WEIGHT` |
| B044 | Passed | MS MAIN 5 `SIGMA` |
| B045 | Passed | MS MAIN 6 `ANTENNA1` |
| B046 | Passed | MS MAIN 7 `ANTENNA2` |
| B047 | Passed | MS MAIN 8 `ARRAY_ID` |
| B048 | Passed | MS MAIN 9 `DATA_DESC_ID` |
| B049 | Passed | MS MAIN 10 `EXPOSURE` |
| B050 | Passed | MS MAIN 11 `FEED1` |
| B051 | Passed | MS MAIN 12 `FEED2` |
| B052 | Passed | MS MAIN 13 `FIELD_ID` |
| B053 | Passed | MS MAIN 14 `FLAG_ROW` |
| B054 | Passed | MS MAIN 15 `INTERVAL` |
| B055 | Passed | MS MAIN 16 `OBSERVATION_ID` |
| B056 | Passed | MS MAIN 17 `PROCESSOR_ID` |
| B057 | Passed | MS MAIN 18 `SCAN_NUMBER` |
| B058 | Passed | MS MAIN 19 `STATE_ID` |
| B059 | Passed | MS MAIN 20 `TIME` |
| B060 | Passed | MS MAIN 21 `TIME_CENTROID` |
| B061 | Passed | ANTENNA 1 `OFFSET` |
| B062 | Passed | ANTENNA 2 `POSITION` |
| B063 | Passed | ANTENNA 3 `TYPE` |
| B064 | Passed | ANTENNA 4 `DISH_DIAMETER` |
| B065 | Passed | ANTENNA 5 `FLAG_ROW` |
| B066 | Passed | ANTENNA 6 `MOUNT` |
| B067 | Passed | ANTENNA 7 `NAME` |
| B068 | Passed | ANTENNA 8 `STATION` |
| B069 | Passed | DATA_DESCRIPTION 1 `FLAG_ROW` |
| B070 | Passed | DATA_DESCRIPTION 2 `POLARIZATION_ID` |
| B071 | Passed | DATA_DESCRIPTION 3 `SPECTRAL_WINDOW_ID` |
| B072 | Passed | FEED 1 `POSITION` |
| B073 | Passed | FEED 2 `BEAM_OFFSET` |
| B074 | Passed | FEED 3 `POLARIZATION_TYPE` |
| B075 | Passed | FEED 4 `POL_RESPONSE` |
| B076 | Passed | FEED 5 `RECEPTOR_ANGLE` |
| B077 | Passed | FEED 6 `ANTENNA_ID` |
| B078 | Passed | FEED 7 `BEAM_ID` |
| B079 | Passed | FEED 8 `FEED_ID` |
| B080 | Passed | FEED 9 `INTERVAL` |
| B081 | Passed | FEED 10 `NUM_RECEPTORS` |
| B082 | Passed | FEED 11 `SPECTRAL_WINDOW_ID` |
| B083 | Passed | FEED 12 `TIME` |
| B084 | Passed | FIELD 1 `DELAY_DIR` |
| B085 | Passed | FIELD 2 `PHASE_DIR` |
| B086 | Passed | FIELD 3 `REFERENCE_DIR` |
| B087 | Passed | FIELD 4 `CODE` |
| B088 | Passed | FIELD 5 `FLAG_ROW` |
| B089 | Passed | FIELD 6 `NAME` |
| B090 | Passed | FIELD 7 `NUM_POLY` |
| B091 | Passed | FIELD 8 `SOURCE_ID` |
| B092 | Passed | FIELD 9 `TIME` |
| B093 | Passed | FLAG_CMD 1 `APPLIED` |
| B094 | Passed | FLAG_CMD 2 `COMMAND` |
| B095 | Passed | FLAG_CMD 3 `INTERVAL` |
| B096 | Passed | FLAG_CMD 4 `LEVEL` |
| B097 | Passed | FLAG_CMD 5 `REASON` |
| B098 | Passed | FLAG_CMD 6 `SEVERITY` |
| B099 | Passed | FLAG_CMD 7 `TIME` |
| B100 | Passed | FLAG_CMD 8 `TYPE` |
| B101 | Passed | HISTORY 1 `APP_PARAMS` |
| B102 | Passed | HISTORY 2 `CLI_COMMAND` |
| B103 | Passed | HISTORY 3 `APPLICATION` |
| B104 | Passed | HISTORY 4 `MESSAGE` |
| B105 | Passed | HISTORY 5 `OBJECT_ID` |
| B106 | Passed | HISTORY 6 `OBSERVATION_ID` |
| B107 | Passed | HISTORY 7 `ORIGIN` |
| B108 | Passed | HISTORY 8 `PRIORITY` |
| B109 | Passed | HISTORY 9 `TIME` |
| B110 | Passed | OBSERVATION 1 `TIME_RANGE` |
| B111 | Passed | OBSERVATION 2 `LOG` |
| B112 | Passed | OBSERVATION 3 `SCHEDULE` |
| B113 | Passed | OBSERVATION 4 `FLAG_ROW` |
| B114 | Passed | OBSERVATION 5 `OBSERVER` |
| B115 | Passed | OBSERVATION 6 `PROJECT` |
| B116 | Passed | OBSERVATION 7 `RELEASE_DATE` |
| B117 | Passed | OBSERVATION 8 `SCHEDULE_TYPE` |
| B118 | Passed | OBSERVATION 9 `TELESCOPE_NAME` |
| B119 | Passed | POINTING 1 `DIRECTION` |
| B120 | Passed | POINTING 2 `ANTENNA_ID` |
| B121 | Passed | POINTING 3 `INTERVAL` |
| B122 | Passed | POINTING 4 `NAME` |
| B123 | Passed | POINTING 5 `NUM_POLY` |
| B124 | Passed | POINTING 6 `TARGET` |
| B125 | Passed | POINTING 7 `TIME` |
| B126 | Passed | POINTING 8 `TIME_ORIGIN` |
| B127 | Passed | POINTING 9 `TRACKING` |
| B128 | Passed | POLARIZATION 1 `CORR_TYPE` |
| B129 | Passed | POLARIZATION 2 `CORR_PRODUCT` |
| B130 | Passed | POLARIZATION 3 `FLAG_ROW` |
| B131 | Passed | POLARIZATION 4 `NUM_CORR` |
| B132 | Passed | PROCESSOR 1 `FLAG_ROW` |
| B133 | Passed | PROCESSOR 2 `MODE_ID` |
| B134 | Passed | PROCESSOR 3 `TYPE` |
| B135 | Passed | PROCESSOR 4 `TYPE_ID` |
| B136 | Passed | PROCESSOR 5 `SUB_TYPE` |
| B137 | Passed | SPECTRAL_WINDOW 1 `MEAS_FREQ_REF` |
| B138 | Passed | SPECTRAL_WINDOW 2 `CHAN_FREQ` |
| B139 | Passed | SPECTRAL_WINDOW 3 `REF_FREQUENCY` |
| B140 | Passed | SPECTRAL_WINDOW 4 `CHAN_WIDTH` |
| B141 | Passed | SPECTRAL_WINDOW 5 `EFFECTIVE_BW` |
| B142 | Passed | SPECTRAL_WINDOW 6 `RESOLUTION` |
| B143 | Passed | SPECTRAL_WINDOW 7 `FLAG_ROW` |
| B144 | Passed | SPECTRAL_WINDOW 8 `FREQ_GROUP` |
| B145 | Passed | SPECTRAL_WINDOW 9 `FREQ_GROUP_NAME` |
| B146 | Passed | SPECTRAL_WINDOW 10 `IF_CONV_CHAIN` |
| B147 | Passed | SPECTRAL_WINDOW 11 `NAME` |
| B148 | Passed | SPECTRAL_WINDOW 12 `NET_SIDEBAND` |
| B149 | Passed | SPECTRAL_WINDOW 13 `NUM_CHAN` |
| B150 | Passed | SPECTRAL_WINDOW 14 `TOTAL_BANDWIDTH` |
| B151 | Passed | STATE 1 `CAL` |
| B152 | Passed | STATE 2 `FLAG_ROW` |
| B153 | Passed | STATE 3 `LOAD` |
| B154 | Passed | STATE 4 `OBS_MODE` |
| B155 | Passed | STATE 5 `REF` |
| B156 | Passed | STATE 6 `SIG` |
| B157 | Passed | STATE 7 `SUB_SCAN` |
| B158 | Passed | SOURCE 1 `DIRECTION` |
| B159 | Passed | SOURCE 2 `PROPER_MOTION` |
| B160 | Passed | SOURCE 3 `CALIBRATION_GROUP` |
| B161 | Passed | SOURCE 4 `CODE` |
| B162 | Passed | SOURCE 5 `INTERVAL` |
| B163 | Passed | SOURCE 6 `NAME` |
| B164 | Passed | SOURCE 7 `NUM_LINES` |
| B165 | Passed | SOURCE 8 `SOURCE_ID` |
| B166 | Passed | SOURCE 9 `SPECTRAL_WINDOW_ID` |
| B167 | Passed | SOURCE 10 `TIME` |
| B168 | Passed | Calibration MAIN 1 `TIME` |
| B169 | Passed | Calibration MAIN 2 `FIELD_ID` |
| B170 | Passed | Calibration MAIN 3 `SPECTRAL_WINDOW_ID` |
| B171 | Passed | Calibration MAIN 4 `ANTENNA1` |
| B172 | Passed | Calibration MAIN 5 `ANTENNA2` |
| B173 | Passed | Calibration MAIN 6 `INTERVAL` |
| B174 | Passed | Calibration MAIN 7 `SCAN_NUMBER` |
| B175 | Passed | Calibration MAIN 8 `OBSERVATION_ID` |
| B176 | Passed | Calibration MAIN 9 `CPARAM` in the template between `OBSERVATION_ID` and `PARAMERR` |
| B177 | Not standalone | Calibration MAIN 9 `FPARAM` replaces `CPARAM` in the float constructor |
| B178 | Passed | Calibration MAIN 10 `PARAMERR` |
| B179 | Passed | Calibration MAIN 11 `FLAG` |
| B180 | Passed | Calibration MAIN 12 `SNR` |
| B181 | Passed | Calibration MAIN 13 `WEIGHT` |
| B182 | Not standalone | vis.ms 22 `DATA` supplied by caller |
| B183 | Not standalone | vis.ms 23 `CORRECTED_DATA` supplied by caller |
| B184 | Not standalone | vis.ms 24 `MODEL_DATA` supplied by caller |
| B185 | Not standalone | vis.ms 25 `WEIGHT_SPECTRUM` supplied by caller |
| B186 | Not standalone | vis.ms 26 `FLOAT_DATA` supplied by caller |
| B187 | Not standalone | source-extra 11 `REST_FREQUENCY` supplied by caller |
| B188 | Not standalone | source-extra 12 `TRANSITION` supplied by caller |
| B189 | Not standalone | source-extra 13 `SYSVEL` supplied by caller |
