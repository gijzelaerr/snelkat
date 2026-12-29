# M24 · killMS and H5parm solution files

2026-12-28 · #298 · clean-room specification, writer only · Windows, exported main.
**Partial freeze.** The killMS contract, diagonal helpers and LoSoTo observations below
are measured. The 0.7.0 HDF5 file calls stop at their optional dependency. Freeze
the X rows only after the cross run. This note specifies behaviour only.

The remaining clients still require both modules. This is a licence replacement
with an observable compatibility target. The exported tree omits the implementations.
The issue brief supplied with the export defines the scope. There is no Git history
or issue lookup in this run. The supplied release and the current tests are separate
sources of evidence. A test expectation is labelled **own** when it has no public
or measured basis here.

**161 rules** — 14 public, 108 probe, 28 own and 11 pending probe.
Each ID has one primary basis. P means public, D/K/M/L
mean probe, O means own and X means pending probe. Each probe ID points to the
named script below and the matching labelled output in the [receipts](#receipts).
L describes an independent reader or example file. Do not infer snelkat's
undocumented error handling or HDF5 storage choices from L. For conflicts follow
0.7.0, keep the current test requirement visible and escalate any result change.

## Sources and scope of access

All public pages read on **2026-12-28**. References in P resolve to these URLs
and this date. The sentence descriptions are paraphrases.

- **A** · [de Gasperin et al. 2019, A&A 622 A5, Systematic effects in LOFAR data,
  Appendix C.1](https://arxiv.org/pdf/1811.07954), preprint pp. 19–20.
  Consulted the abstract search result at [arXiv](https://arxiv.org/abs/1811.07954).
- **B** · [LOFAR Imaging Cookbook 24.3, LoSoTo user guide](https://support.astron.nl/LOFARImagingCookbook/losoto.html),
  H5parm, Characteristics and Table 2.
- **C** · [killMS 3.3.0 user documentation](https://pypi.org/project/killMS/),
  data reduction example, Strategy and calibration steps. It names the solution
  product and cluster catalogue. It gives no NPZ field schema.
- Failed documentation opens, no rules taken from them —
  <https://losoto.readthedocs.io/en/latest/> and <https://killms.readthedocs.io/en/latest/>.
  Those are the only other URL opens. Search results for A&A references in
  other articles were not opened or used. No source links followed.

Local reading inventory (relevant excerpts and call-site search hits, relative
to the export) — supplied instructions and task description, `AGENTS.md`,
`research/README.md`, `research/STATE.md`, `python/snel/formats/__init__.py`,
`python/snel/formats/cli.py`, `python/snel/lofar.py`, `tests/test_dfio_formats.py`,
`tests/test_formats_594.py`, `tests/test_lofar_l0.py`, `examples/check_formats.py`,
`examples/oracle_formats.py`, `examples/oracle_ducc0.py` (incidental name hit),
`tools/lofar_l0/{compare,run_snel,apply_check}.py` and `tools/oracles/{dd2/dd2,dd3/dd3}.py`.
No file had to be set aside. No installed source or traceback lines used.

## Public meaning

| ID | Rule | Public sentence or table entry (URL and date above) |
| --- | --- | --- |
| P01 | H5parm is a hierarchy in HDF5. | A C.1 defines the rules for storing data in HDF5. |
| P02 | One file may separate target and calibrator in different solsets. | A C.1 describes storing several datasets separately in one file. |
| P03 | A solset holds soltabs and metadata for stations and sky directions. | A C.1 describes the two kinds of position information beside the tables. |
| P04 | Group labels are caller choices. | B Characteristics allows custom solset and soltab names, with numbered defaults. |
| P05 | Each axis has a 1-D coordinate vector. | A C.1 describes a vector for each dimension. |
| P06 | Values and relative weights have one dimension per axis. | A C.1 describes paired arrays of rank equal to the axis count. |
| P07 | A weight of zero marks a flagged cell. | A C.1 gives the flag convention and permits NaNs at gaps. |
| P08 | Generic tables may vary in rank and axis types. | A C.1 gives clock and TEC examples with optional polarisation. |
| P09 | The value array declares axis order. | B Characteristics explains how the axis attribute orders the dimensions. |
| P10 | Time coordinates are float64 seconds. | B Table 2, time row. |
| P11 | Frequency coordinates are float64 Hz. | B Table 2, freq row. |
| P12 | Neither grid needs uniform spacing in H5parm. | B Characteristics explicitly permits uneven solution intervals. |
| P13 | Treat a killMS solution as a named calibration product associated with an MS. | C Strategy names the solution and the calibration example writes solutions for the MS list. |
| P14 | The cluster catalogue identifies the solved directions. | C clusters the sky into ten directions and supplies the resulting catalogue as calibration nodes. |

## Interface boundaries in this export

All names below are relative to `snel.formats`. The grids use T times, F frequency
bins, A antennas and D directions. Matrix indices are last. A shape in parentheses
is ordered. Types such as f8, f4, c8 and i2 mean NumPy float64, float32, complex64
and int16. The printed field descriptors give byte order. Paths include strings
and `pathlib.Path`. The new modules must import without running an external tool.

| ID | Rule | Basis |
| --- | --- | --- |
| O01 | Keep the lazy submodule imports `from snel.formats import killms, h5parm`. | own · formats package and CLI |
| O02 | CLI inspection consumes `h5parm.summary(h5parm.read(path))` as `solsets` and merges the killMS summary into the top level. | own · formats/cli.py 90–97 |
| O03 | CLI H5 input takes the first returned solset, expands XX/YY onto a zero off-diagonal matrix and uses the amplitude coordinates. | own · formats/cli.py 171–185 |
| O04 | CLI NPZ input takes `Sols.G`, time midpoints, row means of `FreqDomains` and string station labels. | own · formats/cli.py 186–193 |
| O05 | CLI H5 output supplies both diagonals with full-shape weights, repeating each input flag over both polarisations. | own · formats/cli.py 140–151, 206–218 and test_formats_594 |
| O06 | CLI NPZ output supplies a zero catalogue of length D and interval edges using half the minimum adjacent spacing or half of one for singleton axes. | own · formats/cli.py 219–231 |
| O07 | LOFAR writes one direction, replaces flagged gains by unity and passes the inverse flags as floating weights. | own · lofar.py 256–265 and test_lofar_l0 |
| O08 | Keep scalar, reordered and direction-free tables available to general readers. LOFAR compare handles its own axis expansion. | own · tools/lofar_l0/compare.py 32–55 |
| O09 | The DD caller passes named direction pairs, antenna positions and per-polarisation weights. It reads antenna labels through `.tolist()`. | own · tools/oracles/dd2/dd2.py 162–179 and 234 |
| O10 | F4 passes positions as argument five and supplies separate values. F5 passes beam times, model and MS names by keyword. | own · examples/check_formats.py 1062–1155, 1236–1328 |

## H5parm in memory

| ID | Rule | Basis |
| --- | --- | --- |
| D01 | `AXES = ('time','freq','ant','dir','pol')`. | D API |
| D02 | `Solset(antennas=[], sources=[], soltabs={})` is a mutable record with fresh collections per instance, accepting positional and named fields. | D API, fresh, broadcast, missing both |
| D03 | `Soltab(type, axes, axis_values, val, weight)` is a mutable record. All five fields are required. | D args, reorder, broadcast |
| D04 | `diagonal_solset(gains, times, freqs, antennas, positions=None, directions=None, weights=None, amplitude=None, phase=None)` accepts these arguments in this positional order. | D args, positional, seed4 |
| D05 | The determining shape must unpack to (T,F,A,D,2). Wrong rank raises ValueError. | D shape cases |
| D06 | A final size other than two raises `ValueError: diagonal gains have two polarisations`. | D singleton and four-pol |
| D07 | With gains and no amplitude, derive both values as NumPy absolute value and angle in radians after complex128 conversion, even if phase alone was supplied. | D numeric, random, supplied (True,False,True) |
| D08 | With gains and amplitude, take shape from gains and retain the supplied amplitude and phase as given, including float32 and missing phase. | D positional, supplied (True,True,False) |
| D09 | With `gains=None`, convert the components individually to float64. Their broadcast shape determines the grid, retaining each component's own shape and supplied values. | D supplied (False,True,True), incompatible components, seed4 |
| D10 | A missing component with `gains=None` becomes scalar NaN. Missing both fails the rank check. | D supplied |
| D11 | Construct `amplitude000` then `phase000` with types `amplitude` and `phase`, both on AXES. | D default, positional |
| D12 | Use float64 arrays for times and frequencies with no inferred regridding. | D default, random, seed594 |
| D13 | Convert each antenna name with `str`. The ant coordinate is a NumPy array of those names. | D default, names |
| D14 | Pair each name in order with its position row, defaulting to a zero float64 (A,3) array. Supplied integer rows stay integer here. | D default, positional, short pos |
| D15 | Too few position rows for the supplied names raises IndexError. Short coordinate lists need not cover every gain. | D short pos, long names list, random |
| D16 | Absent or empty directions give D copies of `('pointing',(0.,0.))`. | D random, short names |
| D17 | Supplied sources are (name, coordinate pair) entries. The dir vector takes the names in order, even when its length differs from D. | D positional |
| D18 | The polarisation vector is `['XX','YY']`. | D default |
| D19 | Use the same axis-value dictionary for both tables. | D shares axes |
| D20 | Use one shared float64 weight array, default ones of the determining shape. Supplied weights keep their own shape, even scalar. | D default, shares axes, positional, scalar weights, seed594 |
| D21 | `diagonal_gains(solset)` looks up `amplitude000` then `phase000` by key. Missing keys raise KeyError. | D missing both, missing phase |
| D22 | Independently transpose each value array to AXES using that table's axis indices. Missing axis names raise ValueError. | D reorder, missing axis |
| D23 | Return `amplitude * np.exp(1j * phase)` with NumPy broadcasting and precision. Ignore weights, types and coordinate contents. | D random, reorder, broadcast, seed4 |
| D24 | `summary(solsets)` maps each name to an antenna count under `antennas`, source name list under `sources` and dictionary under `soltabs`. | D summary |
| D25 | A summary table entry contains `type`, `axes` as a list and `shape` as a list of value dimensions. | D summary |
| D26 | `read(path)` and `write(path, solsets)` require h5py at call time. Without it both raise the ImportError printed in X. | D optional dependency, X cross |
| D27 | A 17-character ASCII antenna can be constructed in memory. | D long antenna |

## HDF5 interchange

This section describes the file produced by LoSoTo 2.7.1 from the extended
seed-4 input and what its API observes. The receipts give the complete attribute
and dataset listing including compound offsets and padding. Those offsets describe
this producer, not an ABI requirement on other writers. Read fields by name.

| ID | Rule | Basis |
| --- | --- | --- |
| L01 | In the reference file `/` is a group with `PYTABLES_FORMAT_VERSION=b'2.1'`. | L H layout / |
| L02 | The solset is a group directly under root, with `h5parm_version=b'1.0'`. | L sol000 |
| L03 | `antenna` is a 1-D compound table with `name:S16` and `position:<f4[3]`. | L antenna |
| L04 | `source` is a 1-D compound table with `name:S128` and `dir:<f4[2]`. | L source |
| L05 | Each metadata table carries CLASS=TABLE, NROWS, per-field names and fills and the TITLE and VERSION shown in the listing. | L antenna, source |
| L06 | On this file `getAnt()` and `getSou()` map decoded names to float32 vectors, in supplied order. | L read, metadata |
| L07 | Soltabs are child groups of the solset. `getSoltabNames()` also lists an unrelated child group. | L extra, partial |
| L08 | The type is the soltab's TITLE. Changing the group name leaves it intact. A conflicting parmdb_type loses, a missing TITLE gives an empty type. | L title, noTitle, names |
| L09 | Each table has coordinate datasets named by its axes and two datasets called `val` and `weight`. | L H layout |
| L10 | The reference numeric axes are contiguous float64 arrays. | L time, freq |
| L11 | The reference text axes are fixed byte arrays of widths 4, 8 and 2 for ant, dir and pol respectively with HDF5 `STR_NULLTERM`. Even the last full-width character survives. | L ant, dir, pol, metadata |
| L12 | The two solution datasets each carry byte-valued `AXES` with comma-separated names, no spaces, in array dimension order. | L val, weight |
| L13 | The value dataset's AXES controls LoSoTo's order. Removing it raises KeyError. Reversing only weight AXES does not change the reported axes. | L noAXES, differentAXES |
| L14 | The reference axes and solution datasets have CLASS=ARRAY, FLAVOR=numpy and VERSION=2.4, without chunking or compression. | L H layout |
| L15 | The reference preserves (2,3,2,1,2) float64 amplitude and phase bytes including cells with zero weight. | L amplitude000, phase000, metadata |
| L16 | Supplied float64 weights read back as float64. A replacement float32 dataset reads back as float32 with the corresponding rounding. | L amplitude000, phase000, float32 |
| L17 | A NaN in a zero-weight cell remains NaN through `getValues`. | L nan |
| L18 | A missing weight dataset raises NoSuchNodeError on this read sequence. | L noWeight |
| L19 | Removing antenna yields an empty antenna map while axis labels remain available. | L noAntenna |
| L20 | The tested version reads a solset without h5parm_version with a warning. | L noVersion |
| L21 | LoSoTo decodes mixed-width text in a fixed-width axis, including a shorter padded entry. | L mixed |

### Constraints from the clients

| ID | Rule | Basis |
| --- | --- | --- |
| O11 | `h5parm.read(path)` must return an eager mapping of names to Solset with soltabs by name, tuple axes, NumPy coordinates, values and weights usable after return. | own · test_dfio_formats 242–265, F4, LOFAR |
| O12 | `h5parm.write(path, solsets)` accepts a mapping of named Solset records. Keep the exact supplied solset and soltab names. | own · CLI, F4, DD |
| O13 | The canonical `sol000` round trip returns the original ordered antenna names as text both in metadata and on the axis. | own · test_dfio_formats |
| O14 | The written amplitude antenna axis must be `h5py.h5t.STR_NULLTERM`. | own · test_dfio_formats 261–265, corroborated for LoSoTo in L11 |
| O15 | A 17-byte ASCII antenna name must fail at write with ValueError matching `16 bytes` and no destination file. | own · test_formats_594 54–62 |
| O16 | An existing destination must survive unchanged with FileExistsError. | own · test_formats_594 75–78 |
| O17 | A weight write that raises OSError must propagate it and leave no partial destination. | own · test_formats_594 63–74 |
| O18 | The current failure-injection test patches `h5parm._array` and identifies the weight by the second positional argument. Preserve that test seam or arrange an equivalent test in the implementation handoff. | own · test_formats_594 only, no private API probed |
| O19 | For the full-shape flag fixture save zero weight at both polarisations of the flagged cell, with one elsewhere. | own · test_formats_594 23–40, D seed594 |

## killMS solution arrays

`Sols` contains one record per time interval. The per-record dimensions exclude
T. Use packed fields in the listed order. The tests use small files generated
from NumPy seeds. No standalone killMS-produced archive was identified in the
permitted fixture inventory. The killMS-format files here were written by the
supplied snelkat 0.7.0 or constructed as labelled input cases. No killMS solver
or external merge command was run.

| ID | Rule | Basis |
| --- | --- | --- |
| K01 | Export `CLUSTERCAT_DTYPE` with fields `Name:S200, ra:<f8, dec:<f8, SumI:<f8, Cluster:<i8, l:<f8, m:<f8`, 248 bytes. | K catalogue, M file0 |
| K02 | `sols_dtype(nchan,nant,ndir)` returns ordered `t0:<f8, t1:<f8, G:<c8[F,A,D,2,2], Stats:<f4[F,A,4]`. | K args, catalogue, M merged |
| K03 | `make_sols(t0,t1,gains,stats=None)` returns a length-T NumPy recarray. Its fields can be accessed as attributes. | K args, make, M fixture |
| K04 | The first four dimensions of array-like gains determine T,F,A,D. Fewer than four fail unpacking. | K make, list, rank three, M SVD merge |
| K05 | G receives the input with complex64 conversion and assignment broadcasting. A trailing 1×1 expands and 2×3 fails. | K make, shape cases |
| K06 | Times are assigned as float64 with scalar broadcast and no ordering or interval check in the example. | K make |
| K07 | Stats defaults to zeros. A supplied vector of four broadcasts over times, channels and antennas. | K make, all stats, M fixture |
| K08 | `write(path, sols, station_names, cluster_cat, freq_domains, *, beam_times=None, ms_name='', ms_time0=0., model_name='', source_cat_sub=None)` takes five positional arguments. | K args, pos, default, options, explicit |
| K09 | Return the requested Path. An absent `.npz` extension gets appended on disk, even though the returned path keeps its original spelling. | K default, no extension, raw files |
| K10 | An existing archive is replaced. Missing parents give FileNotFoundError. | K second write, overwrite, subdir |
| K11 | Write an uncompressed ZIP of ten NPY members in the order in K zip below, each with the `.npy` suffix. | K zip, M fixture |
| K12 | `MSName` and `ModelName` are 0-D NumPy Unicode arrays of the stringified arguments, default empty strings. | K default, options, explicit |
| K13 | `MSNameTime0` is the float64 scalar ms_time0, default zero. | K default, options |
| K14 | `Sols` stores the input array's dtype, dimensions and content. The writer itself accepts even a non-record numeric array. | K record bytes, odd, M fixture |
| K15 | `StationNames` contains `str` of each entry in order, as a Unicode array. Bytes acquire the Python bytes representation. | K default, options, odd |
| K16 | `SkyModel` and `ClusterCat` both carry the supplied cluster catalogue including its dtype. | K default, options, odd |
| K17 | `SourceCatSub` defaults to an empty vector of CLUSTERCAT_DTYPE. Preserve an explicit array's dtype. | K default, options, explicit, odd |
| K18 | `FreqDomains` is a float64 array of frequency edge pairs. Input shape is retained even for a single flat pair. | K options, odd |
| K19 | `BeamTimes` is float64, defaulting to an empty vector for omission or None. | K default, options, explicit |
| K20 | Refuse object-bearing output members with ValueError naming the member and `would need pickle`. No file appeared. | K object writer, object sub, object sols, refused files |
| K21 | Neither `sky_model` nor `masked_sols` is accepted as a writer keyword. There is no mask in an ordinary output archive. | K sky_model, masked_sols, zip |
| K22 | `read(path)` returns a mapping of arrays including unknown members even without Sols. Read compressed archives too. | K read partial, records, numbers |
| K23 | Remove a trailing `.npy` from member names, retaining embedded dots, slashes and a bare key. | K paths, bare |
| K24 | Only `Sols` becomes a recarray, even when numeric. Other structured arrays remain ndarrays. | K read records, numbers |
| K25 | Preserve scalar arrays, bytes, structured dtypes and array shapes on read. | K default, records, nested, M fixture |
| K26 | The reader accepts the probed object arrays containing strings, None, a dictionary, lists and a nested structured NumPy array. | K read objects, objArray, nested |
| K27 | The reader refuses the date object with UnpicklingError. It does not accept an `allow_pickle` switch. | K read object-date, no pickle option |
| K28 | A non-array ZIP member fails parsing with ValueError. A plain NPY file raises BadZipFile. | K non-array member, plain npy |
| K29 | `summary(sols)` requires the read mapping with a `Sols` record array. Missing Sols raises KeyError. A plain structured array lacks the required attribute. | K summary none, no view |
| K30 | Return `intervals` equal to record count and `g_shape` as a list of the full G dimensions. | K summary |
| K31 | `stations` lists stringified StationNames, default empty. | K summary bytes, missing |
| K32 | `directions` counts ClusterCat rows and `freq_domains` counts FreqDomains rows, each default zero independently of G. | K summary count, missing, options |
| K33 | `members` lists all mapping keys in sorted order. | K summary, summary bytes |
| O20 | Use the project's restricted data loader for legacy object members, never general unpickling. Keep ordinary files readable by `np.load(...,allow_pickle=False)`. | own · client safety boundary, K26–27 and test_dfio_formats |

## killMS merge and reference antenna

For M rows let `B` be a file's matrix of frequency bounds. Use ordinary positive,
finite, increasing bounds for a valid band. The deliberately irregular examples
below specify observed behaviour outside that domain. The normalization rule is
a numerical description tested against the public function. It does not require
a particular loop layout.

| ID | Rule | Basis |
| --- | --- | --- |
| M01 | `merge(files)` takes a sequence of read mappings, not filenames. Passing a Path element raises TypeError. | K args, M path, joined |
| M02 | An empty list gives IndexError. Missing FreqDomains or Sols gives KeyError for the missing name. | M empty, no-keys, no G |
| M03 | Require a Sols record view with attribute access. | M no view |
| M04 | Process files in increasing order of mean of all frequency bounds. Keep input order on tested ties. | M reverse, mean, sort, overlap, order tie |
| M05 | The input list order and source gains survive the merge unchanged. | M list unchanged, joined, after |
| M06 | Take T,A,D and both time fields from the first file in that order. Do not join time axes. | M sort, triple, dimensions, broadcast |
| M07 | Use the lowest lower edge and highest upper edge across all bands for the grid span. | M low later, sort, inside, triple |
| M08 | Channel width w is the upper minus lower edge of the first row of the first sorted band. | M first width, width after sort, two widths |
| M09 | The span divided by w must be exactly integral. Fractional counts, including tiny discrepancies, and zero width raise `ValueError: solutions are not equally spaced in frequency`. | M decimal, epsilon, zero-width, decimal exact |
| M10 | Emit N rows of float64 frequency bounds. For zero-based j the lower bound is min + j·w and the upper bound is that lower bound plus w. | M merged, decimal exact, decimal bytes, dimensions |
| M11 | Place a band at the bin strictly containing the midpoint of its first input pair. Midpoints exactly on grid edges raise IndexError. | M wide, boundary, inside-epsilon, width after sort |
| M12 | Copy a contiguous run of channels of length `G.shape[1]` from that start. Ignore internal gaps and later widths for placement. | M inside, first width, fewer gains, different span |
| M13 | Later assignments overwrite earlier ones on overlap. | M overlap, order tie, complex overlap |
| M14 | Singleton dimensions broadcast on assignment. A shape that cannot fit the destination slice raises ValueError. | M dimensions, broadcast, longer, reversed-bins |
| M15 | Only three output keys appear, `Sols` (fresh recarray), `FreqDomains` and `MaskedSols`. | M merged |
| M16 | Stats starts and stays at zero, including where inputs had nonzero statistics. | M gap, reverse, inside |
| M17 | `MaskedSols` is an int16 array the full shape of G, including both matrix indices. | M merged, gap |
| M18 | Unfilled channels have zero gains and mask ones. Filled channels have mask zeros even for zero gains or pre-masked data. | M gap, zero-gain, triple, reverse |
| M19 | Normalize the assembled complex64 gains after the last assignment. A hidden NaN that was overwritten causes no failure. | M joined, precision, hidden NaN, SVD merge |
| M20 | An empty frequency matrix or the single descending interval tested raises IndexError. | M empty-band, descending |
| M21 | `normalise_to_antenna0(G)` takes a gain cube and returns a separate cube of the same shape and precision for c8 and c16. | K args, M SVD |
| M22 | For each time, channel and direction take the NumPy SVD `U, s, Vh` of the antenna-zero matrix, retaining input precision. | M SVD, precision |
| M23 | Form `R = (U @ Vh)ᴴ`, where ᴴ is conjugate transpose over the two matrix dimensions. Left multiply every antenna in the cell by R. | M SVD, full imaginary |
| M24 | Preserve the product before the adjoint. Neither right multiplication nor computing `Vhᴴ @ Uᴴ` first reproduced the fixture bytes. | M SVD left/right/split |
| M25 | Zero and rank-one references follow the same SVD rule. | M SVD singular |
| M26 | NaN in the reference can give LinAlgError. A NaN in another antenna propagates through that matrix product. | M NaN, nonref |
| M27 | With no antenna zero the helper raises IndexError. The tested 5-D and 2-D inputs fail with LinAlgError and ValueError respectively. | M rank |

## Documentation differences and items for a later fix

- **Type and axis spelling.** B describes parmdb_type as carrying the type and
  refers to axes on the values array. A and B use descriptive plural array names.
  L08–13 show TITLE, `val`, `weight` and uppercase AXES in 2.7.1.
  The present in-memory API uses `type`, `val` and `weight`. Its exact HDF5
  fallback behaviour is X03–04. Use the observed LoSoTo names for interchange.
- **Order and weights.** A and B illustrate time, freq, pol, dir, ant. The
  example is not compulsory. D01 fixes the helper order and D22 allows different
  orders. B Table 2 gives float32 weights and a 16-character direction axis.
  L11 and L16 show an eight-byte `pointing` coordinate and float64 weights
  with the supplied input. The helper uses float64 weights. Which widths and
  precision 0.7.0 stores is X02. Do not silently narrow them based on B.
- **Later fix candidates, preserve for M24.** The incomplete component pairs
  in D08–10 can produce an unusable table. D15–17 and D20 allow inconsistent
  axis or weight lengths. Duplicate default source names can be ambiguous.
  K09 can return a path that was not created. K15 stringifies byte labels.
  M09 is sensitive to rounding. M12–18 can silently move channels, lose masks
  and statistics, or combine incompatible time grids. Their observed causes
  are the precise conversion, shape and placement rules above. The rationale
  for those choices is unknown. C gives no competing array-level rules.
  No change to these defaults is authorized by this note.

## Pending probe on glacier

The given 0.7.0 Python 3.12.12 lacks h5py. Python 3.11.14 with h5py and
LoSoTo lacks snel. They were used separately without installation or path
changes. A public call under the first interpreter fails before any HDF5
result is observable. All X rows share one request — run **H cross** with
a coordinator-provided 0.7.0 interpreter including compatible h5py and keep
the LoSoTo interpreter as supplied. Attach its stdout here and freeze each
observed result, including failures. A blocked check is not a passing check.

| ID | Rule to settle | Basis |
| --- | --- | --- |
| X01 | Determine the writer return value, root, solset and soltab attributes, table dtypes, offsets, names and metadata rounding. | pending probe · H write, H layout |
| X02 | Determine value, weight and axis storage dtypes, text widths and padding, including fractional weights, and compare against LoSoTo reads. | pending probe · H layout, L readback |
| X03 | Establish the reader's type precedence when TITLE is missing or disagrees with parmdb_type. | pending probe · E noTitle, wrongtitle |
| X04 | Establish how the reader parses absent, empty, text, spaced or inconsistent AXES and missing axis vectors. | pending probe · E noaxes, empty, utfaxes, spaces, flipweight, noaxis |
| X05 | Determine root and solset discovery, order and behaviour for unrelated or incomplete groups and absent metadata. | pending probe · E multi, rootdata, topgroup, noant, nosource, notab, no_version |
| X06 | Determine missing val or weight handling, extra fields, noncanonical ranks, dtypes, labels and inconsistent lengths. | pending probe · E noval, noweight, extra, mismatch, float32, misc |
| X07 | Determine decoding of variable-length strings and invalid or embedded-NUL bytes. | pending probe · E vlen, badtext, null |
| X08 | Check exact metadata name limits in bytes, multibyte behaviour and the too-long antenna test against 0.7.0. | pending probe · E limit, long, source, unicode, unicode_long |
| X09 | Establish handling of scalar, negative and nonfinite weights on disk. | pending probe · E scalar, special |
| X10 | Check refusal of existing destinations and file cleanup after a conversion failure. The independent injected I/O failure test remains O17. | pending probe · E exists, bad weight |
| X11 | Freeze the full HDF5 seed-4 round trip and extended arrays through both readers, including the LoSoTo-produced file through 0.7.0. | pending probe · H read, gains, L metadata, readback |

## Reproduction and acceptance gate

Run from the export root with these public commands. Windows paths are the
supplied black boxes. The scripts create only temporary synthetic data beside
themselves and clean them on exit. No observation, pipeline, external solver,
build, or host-lock operation is needed. `cross` exits 1 on the dependency
failure in the receipt. For the pending run set `$a` to the compatible
interpreter supplied by glacier. `cross` invokes the same file under `$b`
for independent reference and readback. Its path is the LOSOTO constant.

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '1'
$a = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
$b = 'D:\rang\tmp\bbox2\Scripts\python.exe'
$p = '.\research\results\mit-spec-m24'
& $a -I -B -W ignore "$p\diagonal.py"
& $a -I -B -W ignore "$p\kms.py"
& $a -I -B -W ignore "$p\merge.py"
& $b -I -B -W ignore "$p\hdf.py" losoto
& $a -I -B -W ignore "$p\hdf.py" cross
```

| ID | Acceptance rule | Basis |
| --- | --- | --- |
| O21 | Run the same fixtures against 0.7.0 and the candidate in matched environments. Compare full shapes, dtype descriptors including fields, and C-order bytes of every non-object array. No numeric tolerance. | own · task gate |
| O22 | Compare mapping keys, ordered coordinates, scalar values, text, record fields and summaries as well. For legacy objects compare data recursively, never pointer bytes. | own · task gate |
| O23 | For seed 3 require all ten members of both files readable without pickle, matching read arrays and matching merged Sols including Stats, FreqDomains and MaskedSols. | own · test_dfio_formats and M |
| O24 | For seed 4 require each writer's H5parm to round-trip through the matching reader, with both component arrays equal to the inputs and the candidate arrays identical to 0.7.0. | own · test_dfio_formats and H cross |
| O25 | Independently open each writer's file with LoSoTo 2.7.1. Check set and table names, types, coordinate order and values, both metadata maps, values and weights for both tables. | own · task gate, L metadata |
| O26 | Read LoSoTo's extended reference with both implementations and compare their arrays, labels, metadata and reconstructed complex gains. | own · F4 and H cross |
| O27 | Exercise seed 594 flags, missing keys, adverse shapes, overwrite refusal, name limits and failed output cleanup. Keep each failure observable. | own · test_formats_594 and D/K/M/X |
| O28 | In the restored implementation tree run the applicable pytest cases in test_dfio_formats.py, test_formats_594.py and test_lofar_l0.py. Any changed default goes to the owner before proceeding. | own · coordinator instructions |

ZIP timestamps and HDF5 allocation details are outside the array gate.
Use a direct byte comparison for claims of identity. SHA-256 receipts below
help locate differences. They are over C-order array bytes on this host.
The probes print observations including expected negative cases. Exit status
alone does not certify a replacement. The SVD and complex arithmetic checks
are local to the NumPy build recorded here.

### For the coordinator

The next step is the single X run above, then a separate spec review. No pytest
suite ran in the stripped export, where the modules imported by the tests are
absent. No candidate, post-rewrite gate, release checks, CI, data jobs or
external killMS-produced file comparison were performed. No new CLI text is
needed. The coordinator owns the commit and any registration of these research
probes at integration. This export has no register.

## Receipts

These are the public observations from 2026-12-28. Line labels identify the
script case. `True` means the comparison shown in the script succeeded.
The only path substitution below replaces the random scratch directory name.
In M placement lines the columns after the label are output bounds, t0, t1,
real G[... ,0,0,0,0], the corresponding mask, sum of Stats and sum of mask.
For L, `values,weights,weights-as-f4` compares to the original component, the
float64 input weight and a float32 cast respectively. The final False there
distinguishes the precision. The version warning comes from deliberately
removing h5parm_version.

### D · [diagonal.py](results/mit-spec-m24/diagonal.py)

```text
D API ('time', 'freq', 'ant', 'dir', 'pol') Solset(antennas=[], sources=[], soltabs={})
args TypeError Soltab.__init__() missing 5 required positional arguments: 'type', 'axes', 'axis_values', 'val', and 'weight'
args TypeError diagonal_solset() missing 4 required positional arguments: 'gains', 'times', 'freqs', and 'antennas'
args TypeError diagonal_gains() missing 1 required positional argument: 'solset'
args TypeError summary() missing 1 required positional argument: 'solsets'
args TypeError read() missing 1 required positional argument: 'path'
args TypeError write() missing 2 required positional arguments: 'path' and 'solsets'
optional dependency ImportError H5parm needs h5py: pip install 'snelkat[formats]'
positional TypeError diagonal_solset() takes from 4 to 9 positional arguments but 10 were given
fresh Solset(antennas=[], sources=[], soltabs={})
D default Solset(antennas=[('a', array([0., 0., 0.]))], sources=[('pointing', (0.0, 0.0))], soltabs={'amplitude000': Soltab(type='amplitude', axes=('time', 'freq', 'ant', 'dir', 'pol'), axis_values={'time': array([1.]), 'freq': array([2.]), 'ant': array(['a'], dtype='<U1'), 'dir': array(['pointing'], dtype='<U8'), 'pol': array(['XX', 'YY'], dtype='<U2')}, val=array([[[[[1.41421356, 2.        ]]]]]), weight=array([[[[[1., 1.]]]]])), 'phase000': Soltab(type='phase', axes=('time', 'freq', 'ant', 'dir', 'pol'), axis_values={'time': array([1.]), 'freq': array([2.]), 'ant': array(['a'], dtype='<U1'), 'dir': array(['pointing'], dtype='<U8'), 'pol': array(['XX', 'YY'], dtype='<U2')}, val=array([[[[[ 0.78539816, -1.57079633]]]]]), weight=array([[[[[1., 1.]]]]]))})
shares axes, weights True True
summary {'s': {'antennas': 1, 'sources': ['pointing'], 'soltabs': {'amplitude000': {'type': 'amplitude', 'axes': ['time', 'freq', 'ant', 'dir', 'pol'], 'shape': [1, 1, 1, 1, 2]}, 'phase000': {'type': 'phase', 'axes': ['time', 'freq', 'ant', 'dir', 'pol'], 'shape': [1, 1, 1, 1, 2]}}}}
D numeric [True, True, True]
D random {'time': array([1.]), 'freq': array([2.]), 'ant': array(['a'], dtype='<U1'), 'dir': array(['pointing', 'pointing', 'pointing'], dtype='<U8'), 'pol': array(['XX', 'YY'], dtype='<U2')} [('pointing', (0.0, 0.0)), ('pointing', (0.0, 0.0)), ('pointing', (0.0, 0.0))] True True True
D reorder True
missing axis ValueError tuple.index(x): x not in tuple
missing phase KeyError 'phase000'
missing both KeyError 'amplitude000'
(1, 1, 1, 1, 1) ValueError diagonal gains have two polarisations
(1, 1, 1, 1, 4) ValueError diagonal gains have two polarisations
(1, 1, 1, 2) ValueError not enough values to unpack (expected 5, got 4)
(2, 1, 1, 1, 2) (2, 1, 1, 1, 2)
(1, 1, 1, 1, 2, 2) ValueError too many values to unpack (expected 5)
D positional Solset(antennas=[('a', array([1, 2, 3]))], sources=[('x', (1, 2)), ('y', (4, 5))], soltabs={'amplitude000': Soltab(type='amplitude', axes=('time', 'freq', 'ant', 'dir', 'pol'), axis_values={'time': array([1.]), 'freq': array([2.]), 'ant': array(['a'], dtype='<U1'), 'dir': array(['x', 'y'], dtype='<U1'), 'pol': array(['XX', 'YY'], dtype='<U2')}, val=array([[[[[ 7., -0.]]]]], dtype=float32), weight=array([ 0.   , -0.125])), 'phase000': Soltab(type='phase', axes=('time', 'freq', 'ant', 'dir', 'pol'), axis_values={'time': array([1.]), 'freq': array([2.]), 'ant': array(['a'], dtype='<U1'), 'dir': array(['x', 'y'], dtype='<U1'), 'pol': array(['XX', 'YY'], dtype='<U2')}, val=array([[[[[ 3., -6.]]]]], dtype=float32), weight=array([ 0.   , -0.125]))}) True True
D supplied (True, True, False) (array([[[[[ 7., -0.]]]]], dtype=float32), None, (1, 1, 1, 1, 2))
D supplied (True, False, True) (array([[[[[1.41421356, 2.        ]]]]]), array([[[[[ 0.78539816, -1.57079633]]]]]), (1, 1, 1, 1, 2))
D supplied (False, True, False) (array([[[[[ 7., -0.]]]]]), array(nan), (1, 1, 1, 1, 2))
D supplied (False, False, True) (array(nan), array([[[[[ 3., -6.]]]]]), (1, 1, 1, 1, 2))
D supplied (False, False, False) ValueError not enough values to unpack (expected 5, got 0)
D supplied (False, True, True) (array([[[[[ 7., -0.]]]]]), array([[[[[ 3., -6.]]]]]), (1, 1, 1, 1, 2))
D supplied (False, True, True) (array([[[[[7.]]]]]), array([[[[[1., 1.]]]],



       [[[[1., 1.]]]]]), (2, 1, 1, 1, 2))
short pos IndexError index 0 is out of bounds for axis 0 with size 0
short names [('pointing', (0.0, 0.0)), ('pointing', (0.0, 0.0))]
names [("b'abc'", array([0., 0., 0.]))]
scalar weights ()
D broadcast [[[[[-6.9299474+0.98784j  0.       -0.j     ]]]]]
long antenna [('aaaaaaaaaaaaaaaaa', array([0., 0., 0.]))]
long names list IndexError index 1 is out of bounds for axis 0 with size 1
incompatible components ValueError operands could not be broadcast together with shapes (3,) (2,)
nonfinite [[[[[nan inf]]]]]
D seed4 [(True, True, True), (True, True, True), (True, True, True), (True, True, True)]
D seed594 58.0 60 True True True True
```

### K · [kms.py](results/mit-spec-m24/kms.py)

```text
K API 0.7.0 2.5.5
args TypeError make_sols() missing 3 required positional arguments: 't0', 't1', and 'gains'
args TypeError sols_dtype() missing 3 required positional arguments: 'nchan', 'nant', and 'ndir'
args TypeError write() missing 5 required positional arguments: 'path', 'sols', 'station_names', 'cluster_cat', and 'freq_domains'
args TypeError read() missing 1 required positional argument: 'path'
args TypeError merge() missing 1 required positional argument: 'files'
args TypeError summary() missing 1 required positional argument: 'sols'
args TypeError normalise_to_antenna0() missing 1 required positional argument: 'G'
pos TypeError write() takes 5 positional arguments but 6 were given
catalogue [('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')] sols [('t0', '<f8'), ('t1', '<f8'), ('G', '<c8', (2, 3, 4, 2, 2)), ('Stats', '<f4', (2, 3, 4))]
K make recarray (numpy.record, [('t0', '<f8'), ('t1', '<f8'), ('G', '<c8', (1, 2, 1, 2, 2)), ('Stats', '<f4', (1, 2, 4))]) [9.0, 2.0] [4.0, 4.0] True [1.0, 2.0, 3.0, 4.0] 0.0
K all stats True True
K kwargs [1.0, 1.0] True
list (2, 1, 2, 1, 2, 2)
(2, 1, 3) ValueError not enough values to unpack (expected 4, got 3)
(2, 1, 3, 1, 1, 1) (2, 1, 3, 1, 2, 2)
(2, 1, 3, 1, 2, 3) ValueError could not broadcast input array from shape (2,1,3,1,2,3) into shape (2,1,3,1,2,2)
K default WindowsPath True
K mapping dict
K record bytes True True True
zip [('MSName.npy', 0), ('MSNameTime0.npy', 0), ('Sols.npy', 0), ('StationNames.npy', 0), ('SkyModel.npy', 0), ('ClusterCat.npy', 0), ('SourceCatSub.npy', 0), ('ModelName.npy', 0), ('FreqDomains.npy', 0), ('BeamTimes.npy', 0)]
MSName ndarray () <U1
MSNameTime0 ndarray () float64 0.0
Sols recarray (2,) ('t0', 't1', 'G', 'Stats') -
StationNames ndarray (2,) <U2 ['a', 'ab']
SkyModel ndarray (1,) ('Name', 'ra', 'dec', 'SumI', 'Cluster', 'l', 'm') [(b'd', 0.125, 0.0, 0.0, 9, 0.0, 0.0)]
ClusterCat ndarray (1,) ('Name', 'ra', 'dec', 'SumI', 'Cluster', 'l', 'm') [(b'd', 0.125, 0.0, 0.0, 9, 0.0, 0.0)]
SourceCatSub ndarray (0,) ('Name', 'ra', 'dec', 'SumI', 'Cluster', 'l', 'm') []
ModelName ndarray () <U1
FreqDomains ndarray (1, 2) float64 [[10.0, 12.0]]
BeamTimes ndarray (0,) float64 []
summary {'intervals': 2, 'g_shape': [2, 1, 2, 1, 2, 2], 'stations': ['a', 'ab'], 'directions': 1, 'freq_domains': 1, 'members': ['BeamTimes', 'ClusterCat', 'FreqDomains', 'MSName', 'MSNameTime0', 'ModelName', 'SkyModel', 'Sols', 'SourceCatSub', 'StationNames']}
second write m.npz
overwrite again
K options
MSName ndarray () <U4 x.ms
MSNameTime0 ndarray () float64 7.0
Sols recarray (2,) ('t0', 't1', 'G', 'Stats') -
StationNames ndarray (1,) <U5 ["b'zz'"]
SkyModel ndarray (1,) ('Name', 'ra', 'dec', 'SumI', 'Cluster', 'l', 'm') [(b'd', 0.125, 0.0, 0.0, 9, 0.0, 0.0)]
ClusterCat ndarray (1,) ('Name', 'ra', 'dec', 'SumI', 'Cluster', 'l', 'm') [(b'd', 0.125, 0.0, 0.0, 9, 0.0, 0.0)]
SourceCatSub ndarray (1,) ('flux',) [(3.5,)]
ModelName ndarray () <U5 model
FreqDomains ndarray (1, 2) float64 [[1.0, 2.0]]
BeamTimes ndarray (2,) float64 [1.0, 2.0]
summary {'intervals': 2, 'g_shape': [2, 1, 2, 1, 2, 2], 'stations': ["b'zz'"], 'directions': 1, 'freq_domains': 1, 'members': ['BeamTimes', 'ClusterCat', 'FreqDomains', 'MSName', 'MSNameTime0', 'ModelName', 'SkyModel', 'Sols', 'SourceCatSub', 'StationNames']}
sky_model TypeError write() got an unexpected keyword argument 'sky_model'
explicit [('MSName', '<U2', '42'), ('ModelName', '<U4', "b'K'"), ('BeamTimes', 'float64', []), ('SourceCatSub', "[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')]", [])]
masked_sols TypeError write() got an unexpected keyword argument 'masked_sols'
no extension raw
raw files ['raw.npz']
subdir FileNotFoundError [Errno 2] No such file or directory: 'D:\\rang\\tmp\\m24-spec\\src\\research\\results\\mit-spec-m24\\tmpXXXXXXXX\\sub\\v.npz'
MSName ndarray () <U1
MSNameTime0 ndarray () float64 0.0
Sols recarray (2,) int64 -
StationNames ndarray (2,) <U1 ['5', '7']
SkyModel ndarray (1,) ('flux',) [(3.5,)]
ClusterCat ndarray (1,) ('flux',) [(3.5,)]
SourceCatSub ndarray (0,) ('Name', 'ra', 'dec', 'SumI', 'Cluster', 'l', 'm') []
ModelName ndarray () <U1
FreqDomains ndarray (2,) float64 [1.0, 2.0]
BeamTimes ndarray (0,) float64 []
odd None
summary missing {'intervals': 2, 'g_shape': [2, 1, 2, 1, 2, 2], 'stations': [], 'directions': 0, 'freq_domains': 0, 'members': ['Sols']}
summary none KeyError 'Sols'
summary no view AttributeError 'numpy.ndarray' object has no attribute 'G'
summary count {'intervals': 2, 'g_shape': [2, 1, 2, 1, 2, 2], 'stations': [], 'directions': 3, 'freq_domains': 0, 'members': ['ClusterCat', 'Sols']}
summary bytes {'intervals': 2, 'g_shape': [2, 1, 2, 1, 2, 2], 'stations': ["b'x'"], 'directions': 1, 'freq_domains': 0, 'members': ['ClusterCat', 'Other', 'Sols', 'StationNames']}
K read partial
other ndarray (3,) int64 [0, 1, 2]
extra ndarray (1,) ('Name', 'ra', 'dec', 'SumI', 'Cluster', 'l', 'm') [(b'd', 0.125, 0.0, 0.0, 9, 0.0, 0.0)]
end None
K read records
Sols recarray (2,) ('t0', 't1', 'G', 'Stats') -
Extra ndarray (2,) ('t0', 't1', 'G', 'Stats') -
StationNames ndarray (1,) |S1 [b'x']
end None
K read objects
Sols recarray (2,) ('t0', 't1', 'G', 'Stats') -
meta ndarray () object {'key': [1, 2]}
end None
K read objArray
names ndarray (2,) object ['abc', None]
end None
K read object-date
end UnpicklingError global datetime.date is not allowed
K read nested
SkyModel ndarray () object {'cat': array([(b'd', 0.125, 0., 0., 9, 0., 0.)],
      dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])}
end None
K read numbers
Sols recarray (2,) int64 -
end None
non-array member ValueError EOF: reading magic string, expected 8 bytes got 5
plain npy BadZipFile File is not a zip file
no pickle option TypeError read() got an unexpected keyword argument 'allow_pickle'
object writer ValueError SkyModel would need pickle
object sub ValueError SourceCatSub would need pickle
object sols ValueError Sols would need pickle
refused files []
paths ['dir/z', 'a.b']
bare ['dir/z', 'a.b', 'bare']
```

### M · [merge.py](results/mit-spec-m24/merge.py)

```text
M fixture 0 True True 10 becda649e43cd3c82fffac8e51b098359267b9cbb559ec7ecc78608284786925
file0 BeamTimes (2,) <f8 0827fd05442d5279a37c60207e21a0e11585427eebdf4b2a0a35ded23a7cd9ed
file0 ClusterCat (1,) |V248 b3ab6982980fddf460a2f47adb428475ce9afa89092fd034499d017a35993f05
file0 FreqDomains (1, 2) <f8 38c28f43d0b66827a1da9f4c88f9f900a14b8a14d386344cec0e323ac350dec7
file0 MSName () <U1 df3f619804a92fdb4057192dc43dd748ea778adc52bc498ce80524c014b81119
file0 MSNameTime0 () <f8 af5570f5a1810b7af78caf4bc70a660f0df51e42baf91d4de5b2328de0e83dfc
file0 ModelName () <U1 df3f619804a92fdb4057192dc43dd748ea778adc52bc498ce80524c014b81119
file0 SkyModel (1,) |V248 b3ab6982980fddf460a2f47adb428475ce9afa89092fd034499d017a35993f05
file0 Sols (2,) |V160 becda649e43cd3c82fffac8e51b098359267b9cbb559ec7ecc78608284786925
file0 SourceCatSub (0,) |V248 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
file0 StationNames (3,) <U4 b0c82e7ddc22e649270902445f3f280578353134945891d484a569f22efe840f
M fixture 1 True True 10 50acc8a5e99cc2ac4e50354cc9947aa8ff96b98d270a4371b7335b19247a22a1
file1 BeamTimes (2,) <f8 0827fd05442d5279a37c60207e21a0e11585427eebdf4b2a0a35ded23a7cd9ed
file1 ClusterCat (1,) |V248 b3ab6982980fddf460a2f47adb428475ce9afa89092fd034499d017a35993f05
file1 FreqDomains (1, 2) <f8 1c1cfd6602def2db4d07734adc73189bc6659daacafc338a8862c5e98832a21f
file1 MSName () <U1 df3f619804a92fdb4057192dc43dd748ea778adc52bc498ce80524c014b81119
file1 MSNameTime0 () <f8 af5570f5a1810b7af78caf4bc70a660f0df51e42baf91d4de5b2328de0e83dfc
file1 ModelName () <U1 df3f619804a92fdb4057192dc43dd748ea778adc52bc498ce80524c014b81119
file1 SkyModel (1,) |V248 b3ab6982980fddf460a2f47adb428475ce9afa89092fd034499d017a35993f05
file1 Sols (2,) |V160 50acc8a5e99cc2ac4e50354cc9947aa8ff96b98d270a4371b7335b19247a22a1
file1 SourceCatSub (0,) |V248 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
file1 StationNames (3,) <U4 b0c82e7ddc22e649270902445f3f280578353134945891d484a569f22efe840f
merged FreqDomains (2, 2) <f8 583e9f388f9496922d81b8f70855f5cac18212c53a9746c595fb80b6bca15faf
merged MaskedSols (2, 2, 3, 1, 2, 2) <i2 2ea9ab9198d1638007400cd2c3bef1cc745b864b76011a0e1bc52180ac6452d4
merged Sols (2,) |V304 f27651c8075310603c4441f6c5382ffcc06aeca2918e7cbbe260d44e8053d5c6
M merged ['Sols', 'FreqDomains', 'MaskedSols'] recarray (numpy.record, [('t0', '<f8'), ('t1', '<f8'), ('G', '<c8', (2, 3, 1, 2, 2)), ('Stats', '<f4', (2, 3, 4))]) [[1.00000000e+09 1.00104858e+09]
 [1.00104858e+09 1.00209715e+09]] float64 (2, 2, 3, 1, 2, 2) int16 0 0.0 f27651c8075310603c4441f6c5382ffcc06aeca2918e7cbbe260d44e8053d5c6
M joined True True True
M SVD c8 random input,left,right,split True True False False
M SVD c8 singular input,left,right,split True True False False
M SVD merge True
M SVD c16 random input,left,right,split True True False False
M SVD c16 singular input,left,right,split True True False False
M empty IndexError list index out of range
M no-keys KeyError 'FreqDomains'
M reverse [[10.0, 12.0], [12.0, 14.0]] [0.0] [1.0] [[1.0, 4.0]] [[0, 0]] 0 0
M list unchanged True
M path TypeError 'WindowsPath' object is not subscriptable
M triple [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0], [16.0, 18.0]] [12.0] [13.0] [[2.0, 4.0, 0.0, 8.0]] [[0, 0, 1, 0]] 0 4
M different span [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0]] [0.0] [1.0] [[1.0, 2.0, 5.0]] [[0, 0, 0]] 0 0
M gap [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0]] [0.0] [1.0] [[1.0, 0.0, 4.0]] [[0, 1, 0]] 0 4
M inside [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0]] [0.0] [1.0] [[1.0, 2.0, 0.0]] [[0, 0, 1]] 0 4
M overlap [[10.0, 12.0]] [0.0] [1.0] [[4.0]] [[0]] 0 0
M sort [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0], [16.0, 18.0]] [7.0] [8.0] [[1.0, 2.0, 3.0, 4.0]] [[0, 0, 0, 0]] 0 0
M mean 4 [2.0]
M mean 7 [1.0]
M mean 8 [1.0]
M first width [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0]] [0.0] [1.0] [[1.0, 2.0, 0.0]] [[0, 0, 1]] 0 4
M width after sort IndexError index 0 is out of bounds for axis 0 with size 0
M two widths ValueError solutions are not equally spaced in frequency
M decimal exact [[0.0, 0.1], [0.1, 0.2], [0.2, 0.30000000000000004], [0.30000000000000004, 0.4], [0.4, 0.5], [0.5, 0.6], [0.6000000000000001, 0.7000000000000001], [0.7000000000000001, 0.8], [0.8, 0.9], [0.9, 1.0]] [0.0] [1.0] [[1.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]] [[0, 0, 1, 1, 1, 1, 1, 1, 1, 1]] 0 32
M descending IndexError index 0 is out of bounds for axis 0 with size 0
M fewer gains [[10.0, 12.0], [12.0, 14.0]] [0.0] [1.0] [[1.0, 0.0]] [[0, 1]] 0 4
M no view AttributeError 'numpy.ndarray' object has no attribute 'G'
M low later [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0], [16.0, 18.0]] [0.0] [1.0] [[3.0, 4.0, 0.0, 0.0]] [[0, 0, 1, 1]] 0 8
M wide [[10.0, 12.0], [12.0, 14.0], [14.0, 16.0], [16.0, 18.0]] [0.0] [1.0] [[1.0, 0.0, 4.0, 0.0]] [[0, 1, 0, 1]] 0 8
M boundary IndexError index 0 is out of bounds for axis 0 with size 0
M decimal ValueError solutions are not equally spaced in frequency
M epsilon ValueError solutions are not equally spaced in frequency
M inside-epsilon [[10.0, 12.0], [12.0, 14.0]] [0.0] [1.0] [[1.0, 4.0]] [[0, 0]] 0 0
M zero-width ValueError solutions are not equally spaced in frequency
M zero-gain [[10.0, 12.0]] [0.0] [1.0] [[0.0]] [[0]] 0 0
M reversed-bins ValueError could not broadcast input array from shape (1,2,1,1,2,2) into shape (1,1,1,1,2,2)
M broadcast [[10.0, 12.0], [12.0, 14.0]] [0.0, 1.0] [1.0, 2.0] [[1.0, 4.0], [1.0, 4.0]] [[0, 0], [0, 0]] 0 0
M longer ValueError could not broadcast input array from shape (2,1,1,1,2,2) into shape (1,1,1,1,2,2)
M empty-band IndexError index 0 is out of bounds for axis 0 with size 0
M no G KeyError 'Sols'
M imaginary [[12.0, 14.0]] [7.0] [8.0] [[4.0]] [[0]] 0 0
M full imaginary [(4+0j), 0j, 0j, (4+0j)]
M after [4j, 0j, 0j, 4j]
M hidden NaN [[10.0, 12.0]] [0.0] [1.0] [[1.0]] [[0]] 0 0
M complex overlap [[10.0, 12.0]] [0.0] [1.0] [[1.0]] [[0]] 0 0
M precision complex64 True False
M order tie [[10.0, 12.0]] [8.0] [9.0] [[1.0]] [[0]] 0 0
M rank (2, 2) ValueError not enough values to unpack (expected 4, got 2)
M rank (1, 2, 3, 2, 2) LinAlgError 1-dimensional array given. Array must be at least two-dimensional
M rank (1, 1, 0, 1, 2, 2) IndexError index 0 is out of bounds for axis 0 with size 0
M rank (1, 1, 1, 1, 3, 3) (1, 1, 1, 1, 3, 3)
M nonref [(1+0j), 0j, 0j, (1+0j), (1+0j), (nan+nanj), 0j, (nan+nanj)]
M decimal bytes True
M dimensions (1, 2, 1, 2, 2, 2) [3.0] [5.0] float64 [(4+0j), (4+0j)]
M dimensions (1, 2, 2, 2, 2, 2) [3.0] [5.0] float64 [(4+0j), (4+0j), (4+0j), (4+0j)]
M NaN LinAlgError SVD did not converge
```

### L · [hdf.py](results/mit-spec-m24/hdf.py) · losoto

```text
Missing H5parm version. Is this a properly made h5parm?
python 3.11.14 losoto
libraries 2.4.6 3.16.0
L dependency ModuleNotFoundError No module named 'snel'
H layout reference.h5 NULLTERM 0 NULLPAD 1
/ CLASS=b'GROUP' FILTERS=0 PYTABLES_FORMAT_VERSION=b'2.1' TITLE=Empty(dtype=dtype('S1')) VERSION=b'1.0'
sol000 CLASS=b'GROUP' FILTERS=0 TITLE=Empty(dtype=dtype('S1')) VERSION=b'1.0' h5parm_version=b'1.0'
sol000/amplitude000 CLASS=b'GROUP' FILTERS=0 TITLE=b'amplitude' VERSION=b'1.0' parmdb_type=Empty(dtype=dtype('S1'))
sol000/amplitude000/ant CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2,) (2,) None None |S4 pad=0 [b'm000', b'm001']
  bytes 4f83a906b2fac62dfe9b4d4be94d62750f5c7aafd5f7e7c7e7983fbc9b5f8418
sol000/amplitude000/dir CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (1,) (1,) None None |S8 pad=0 [b'pointing']
  bytes 0021e0469a49c5187b4b1f1b3d22fdae35096fb9364b6e091560ed15dc658e14
sol000/amplitude000/freq CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (3,) (3,) None None float64  [1000000000.0, 2000000000.0, 3000000000.0]
  bytes aa2ca696ff86a5c4dbaaeb336ae47bf6b27761e913543ffbfad3a0a2264a022f
sol000/amplitude000/pol CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2,) (2,) None None |S2 pad=0 [b'XX', b'YY']
  bytes 3ed6bb9133af9052c69643994f1ed12bc5dbdfa49e43854884c229b563b6bb8b
sol000/amplitude000/time CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2,) (2,) None None float64  [1.0, 2.0]
  bytes dc91ce9a50ddc828740aa26743716897fdb2bb64f1db662fe263a59be56145ae
sol000/amplitude000/val AXES=b'time,freq,ant,dir,pol' CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2, 3, 2, 1, 2) (2, 3, 2, 1, 2) None None float64  c704a92e6186a269bc84fb288710007b96d1d0c11192bf9800cd158340814da8
sol000/amplitude000/weight AXES=b'time,freq,ant,dir,pol' CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2, 3, 2, 1, 2) (2, 3, 2, 1, 2) None None float64  ad1f06b36096b31f370f45ba83f291eb3050ac4b1186358d97c23c45e6606bbf
sol000/antenna CLASS=b'TABLE' FIELD_0_FILL=b'' FIELD_0_NAME=b'name' FIELD_1_FILL=0.0 FIELD_1_NAME=b'position' NROWS=2 TITLE=b'Antenna names and positions' VERSION=b'2.7'
  (2,) (None,) (862,) None {'names': ['name', 'position'], 'formats': ['S16', ('<f4', (3,))], 'offsets': [0, 64], 'itemsize': 76}  [(b'm000', array([0., 0., 0.], dtype=float32)), (b'm001', array([ 1.2345679e-01, -3.2500000e+00,  1.0000000e+06], dtype=float32))]
  field name 49c28f0ec961f9c4c5e585f1ca7e6c6811ad7cc40583108d357abb5ced5087a3
  field position 0b2eb67190d8d7b7253ba579a9d710680b61196e1719b51cf24a9efe6d797d26
sol000/phase000 CLASS=b'GROUP' FILTERS=0 TITLE=b'phase' VERSION=b'1.0' parmdb_type=Empty(dtype=dtype('S1'))
sol000/phase000/ant CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2,) (2,) None None |S4 pad=0 [b'm000', b'm001']
  bytes 4f83a906b2fac62dfe9b4d4be94d62750f5c7aafd5f7e7c7e7983fbc9b5f8418
sol000/phase000/dir CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (1,) (1,) None None |S8 pad=0 [b'pointing']
  bytes 0021e0469a49c5187b4b1f1b3d22fdae35096fb9364b6e091560ed15dc658e14
sol000/phase000/freq CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (3,) (3,) None None float64  [1000000000.0, 2000000000.0, 3000000000.0]
  bytes aa2ca696ff86a5c4dbaaeb336ae47bf6b27761e913543ffbfad3a0a2264a022f
sol000/phase000/pol CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2,) (2,) None None |S2 pad=0 [b'XX', b'YY']
  bytes 3ed6bb9133af9052c69643994f1ed12bc5dbdfa49e43854884c229b563b6bb8b
sol000/phase000/time CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2,) (2,) None None float64  [1.0, 2.0]
  bytes dc91ce9a50ddc828740aa26743716897fdb2bb64f1db662fe263a59be56145ae
sol000/phase000/val AXES=b'time,freq,ant,dir,pol' CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2, 3, 2, 1, 2) (2, 3, 2, 1, 2) None None float64  59774f6a9577e85c1afd14f5fb20ebec337846494af12796275b41c31fb62aec
sol000/phase000/weight AXES=b'time,freq,ant,dir,pol' CLASS=b'ARRAY' FLAVOR=b'numpy' TITLE=Empty(dtype=dtype('S1')) VERSION=b'2.4'
  (2, 3, 2, 1, 2) (2, 3, 2, 1, 2) None None float64  ad1f06b36096b31f370f45ba83f291eb3050ac4b1186358d97c23c45e6606bbf
sol000/source CLASS=b'TABLE' FIELD_0_FILL=b'' FIELD_0_NAME=b'name' FIELD_1_FILL=0.0 FIELD_1_NAME=b'dir' NROWS=1 TITLE=b'Source names and directions' VERSION=b'2.7'
  (1,) (None,) (126,) None {'names': ['name', 'dir'], 'formats': ['S128', ('<f4', (2,))], 'offsets': [0, 512], 'itemsize': 520}  [(b'pointing', array([ 1.2345679, -0.625    ], dtype=float32))]
  field name 4ef326891068688a0d3acb0e3a0b4063576dbd4a3a61069f6563ef8a21153403
  field dir 360c78cdd823b60a212ff3c21ad288df687d5e4a99536ce84be41c32d4e5de78
H compare axes [True, True, True, True, True]
L read reference.h5 ['sol000'] ['amplitude000', 'phase000'] {'m000': array([0., 0., 0.], dtype=float32), 'm001': array([ 1.2345679e-01, -3.2500000e+00,  1.0000000e+06], dtype=float32)} {'pointing': array([ 1.2345679, -0.625    ], dtype=float32)}
L amplitude000 amplitude ['time', 'freq', 'ant', 'dir', 'pol'] [[1.0, 2.0], [1000000000.0, 2000000000.0, 3000000000.0], ['m000', 'm001'], ['pointing'], ['XX', 'YY']] float64 float64 values,weights,weights-as-f4 True True False c704a92e6186a269bc84fb288710007b96d1d0c11192bf9800cd158340814da8 ad1f06b36096b31f370f45ba83f291eb3050ac4b1186358d97c23c45e6606bbf
L metadata amplitude000 True True [True, True, True, True, True] True True True True
L phase000 phase ['time', 'freq', 'ant', 'dir', 'pol'] [[1.0, 2.0], [1000000000.0, 2000000000.0, 3000000000.0], ['m000', 'm001'], ['pointing'], ['XX', 'YY']] float64 float64 values,weights,weights-as-f4 True True False 59774f6a9577e85c1afd14f5fb20ebec337846494af12796275b41c31fb62aec ad1f06b36096b31f370f45ba83f291eb3050ac4b1186358d97c23c45e6606bbf
L metadata phase000 True True [True, True, True, True, True] True True True True
L title (['amplitude000', 'phase000'], 'tec', ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
L noTitle (['amplitude000', 'phase000'], '', ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
L noAXES KeyError "Attribute ('AXES') does not exist in node '/sol000/phase000/val'"
L differentAXES (['amplitude000', 'phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
L noWeight NoSuchNodeError group ``/sol000/phase000`` does not have a child named ``weight``
L noAntenna (['amplitude000', 'phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, [])
L extra (['amplitude000', 'notes', 'phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
L partial (['phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
L noVersion (['amplitude000', 'phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
L names (['amplitude000', 'q'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
L nan (['amplitude000', 'phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float64', nan, 0.0, 0.1, ['m000', 'm001'])
L float32 (['amplitude000', 'phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['m000', 'm001'], 'float32', -0.012794407287753273, 0.0, 0.10000000149011612, ['m000', 'm001'])
L mixed (['amplitude000', 'phase000'], np.str_('phase'), ['time', 'freq', 'ant', 'dir', 'pol'], ['x', 'longer'], 'float64', -0.012794407287753273, 0.0, 0.1, ['m000', 'm001'])
```

### X · [hdf.py](results/mit-spec-m24/hdf.py) · cross

```text
python 3.12.12 cross
H snel 0.7.0 2.5.5
H dependency ModuleNotFoundError No module named 'h5py'
write ImportError H5parm needs h5py: pip install 'snelkat[formats]'
read ImportError H5parm needs h5py: pip install 'snelkat[formats]'
```

## Amendments from review 5 (2026-12-29), binding

Copied from the fifth clean-room review as written. Where it says "paste", the text below is the rule; it wins over the rows above.

The three killMS probes give the recorded output on Linux, apart from paths. I ran the pending `hdf.py cross` with snelkat 0.7.0, h5py 3.16.0 and LoSoTo 2.7.1. It ended normally, and LoSoTo reads everything back equal. Full output: `evidence-5/m24-hdf-cross-linux.txt`.

Paste for X01 to X11:

**Writing**

- `write` returns the destination path unchanged. An existing destination raises FileExistsError and is left as it was.
- Root attributes: `CLASS=GROUP`, `PYTABLES_FORMAT_VERSION=2.1`, `TITLE=''`, `VERSION=1.0`. Solution sets also have `h5parm_version=1.0`. A solution table's `TITLE` is its type, and `parmdb_type` is empty.
- Axes, `val` and `weight`: `CLASS=ARRAY`, `FLAVOR=numpy`, `TITLE=''`, `VERSION=2.4`, contiguous, no compression. Numbers are float64. Text axes have the fixed width of their longest entry, null-terminated. `val` and `weight` carry `AXES`, for example `time,freq,ant,dir,pol`.
- `antenna` is a packed table of name (16 bytes) and position (3 float32), title "Antenna names and positions". `source` is a packed table of name (128 bytes) and dir (2 float32), title "Source names and directions". Both: `CLASS=TABLE`, `VERSION=2.7`, `NROWS`, `FIELD_n_NAME` and `FIELD_n_FILL`, contiguous, fixed size.
- Names are limited to 16 and 128 **UTF-8 bytes**, not characters. Exactly 16 is accepted and 17 raises ValueError `<path>: antenna names longer than the H5parm's 16 bytes: [...]`. No file is left.
- A name with an embedded null is accepted and cut there on reading. NaN and negative weights are kept. A scalar weight is stored as a scalar.
- A failure while writing arrays, tested with a weight of the wrong type, leaves a partial file behind. Keep it or clean it up, but state the choice. I suggest: "remove the file this call created".

**Reading**

- `TITLE` gives the type, also when it is empty. Without `TITLE` the type is the table's name without its trailing digits (`foo12` gives `foo`). `parmdb_type` is ignored.
- A missing `AXES`, an empty `AXES`, a space after a comma, or a missing axis dataset raises KeyError. `AXES` stored as Unicode text is accepted. A different axis order on `weight` is ignored.
- A table without `val` is skipped without a message. A table without `weight` gets weights of 1. Missing `antenna` or `source` gives empty lists. A missing `h5parm_version` is accepted.
- Every group at the root is a solution set, in sorted order. Datasets at the root are ignored.
- Stored number types and ranks are kept. Unequal axis lengths are not checked. Bad UTF-8 raises UnicodeDecodeError. Variable-length text comes back as an object array of bytes.
- For a later fix: skipping a table without `val`, unequal lengths, and the ignored weight order can all hide a damaged file.

Gate: compare all of the above against `hdf.py cross` on the same platform, plus reading back with LoSoTo 2.7.1.
