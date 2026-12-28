<!-- SPDX-License-Identifier: MIT -->
# M2 reader specification, part 1 · #255

28 December 2026 · B, C1 and C2 · clean-room freeze for independent review

**Read the Table v2 word as 0 for big and 1 for little in the paired files.**
The labels in Note 260 §3.1 are reversed for all three pairs. The enclosing
`table.dat` remains big-endian. Even within a manager some structures have a
different order. Using a single order for the directory loses information.
The cause of the documentation discrepancy is unknown.

The [brief](mit-rewrite-plan.md) §5 M2 and [reviewed design](mit-design-m2.md)
still require an independent MIT reader. The supplied main export lacks the
three components and had no M2 spec. This is the issue and main check possible
here. No live branch, issue service, implementation, replacement or timing result
is implied. Writes belong to M1 and calibration schema to M3. The freeze covers
the evidenced subset of ordinary directory PlainTables. Missing evidence
blocks the corresponding capability and any claim of full replacement.
Only the coordinator can add a dated amendment after a new observation.

## Reading the rules

Each numbered row is one rule. The source column classifies it once.
`public` cites a sentence or field by section and subject, restated here.
N means [van Diepen, CTDS File Formats, Note 260](https://casacore.github.io/casacore-notes/260.html)
and M means [Kemball and Wieringa, eds., MeasurementSet definition, Note 229](https://casacore.github.io/casacore-notes/229.html).
Both URLs were fetched **2026-12-28**. These keys include that date throughout.
`probe` points to a script and its output below. `own` gives a project
requirement, caller contract or explicit decision where the evidence is silent.
`pending probe` withholds a decision. The public grammar alone does not certify
a file version. Within the observed set the measurements control over contrary
labels in N. No extrapolation from version numbers alone.

Notation uses zero-based byte offsets, half-open ranges, `u/i` for unsigned/signed
32-bit words, `q/Q` for signed/unsigned 64-bit, `b` for a one-byte Boolean,
`s` for a counted byte string and `T[n]` for n successive T values without
another count. `O(tag,v){…}` starts at its length. `R` prefixes a root object
with the four magic bytes. BE and LE denote big and little endian. E denotes
the table's selected storage order. All numbers are decimal except hex
bytes and explicitly marked words. B in an offset formula is bucket size.
SSM and ISM abbreviate StandardStMan and IncrementalStMan.

## 1. Paired byte-order decision · M2-R2

[P, pairs.py](results/mit-spec-m2/pairs.py) uses the [manifest](results/mit-design-m2/casacore-endian/tables/manifest.json)
and the [inputs](results/mit-design-m2/casacore-endian/make_endian.py). Glacier
wrote five rows with python-casacore 3.8.1, changing just `endian=` between
the two writes per manager. All six writer readbacks report success by value.
P independently checks the manifest lengths, first 48 bytes, sentinel counts,
fixed field positions and **all live payload bytes** against the input words.
The two arrays of complex components are checked in real, imaginary order.
The writer's equality test alone cannot distinguish the signs of zero.

| ID | Rule | Source |
|---|---|---|
| E01 | For these Table v2 files read BE u at 25 after BE u rows at 21. Choose E=BE for 0 and E=LE for 1. | probe P, sole differing byte 28 in each equal-length pair |
| E02 | Keep Table, its nested objects and embedded manager descriptions in BE for both choices. | probe P, same bytes including SSM v2 or ISM v3 and counts, B below |
| E03 | In the paired SSM files read the file header framing and numbers in E. BE has v2 with no flag. LE has v3 with byte 00 at 29. | probe P, root lengths 69/70, first u at 29/30 |
| E04 | In the paired ISM files read header framing and numbers in E. BE has v4 with no flag. LE has v5 with byte 00 at 32. | probe P, lengths 52/53, first u at 32/33 |
| E05 | Use E for the observed v1 manager index objects, including their nested Blocks. | probe P, SSMIndex at 1672, ISMIndex at 33280, decoded lengths 122 and 78 |
| E06 | Use E for ISM bucket offsets, change lists and their value offsets. | probe P, 184 at 512 and five lists at 696 |
| E07 | Use E for the measured SSM and ISM scalar slots, eight-byte references, indirect prefixes, dimensions and numeric component words. | probe P, S and I/F/D/C results below |
| E08 | Read both SSM index link words in BE, even on the LE table. | probe P, companion `table.f1` at 768 contains 00000001 twice in both files |
| E09 | Keep sync framing and row/column fields BE. | probe P, 264, 284 and 288 on all six |
| E10 | Do not use a manager version as an endian selector. Reject unknown table words and unsupported or contradictory header/order combinations before exposing values. | own, the paired change also changed header versions |
| E11 | Other producers, BE headers with an explicit true byte, LE without a byte, older versions and possible mixed orders require independent labelled controls. | pending probe, version census and additional pairs |

Measured P output, condensed. The first two sizes are `table.dat` bytes
and its word values are in writer order big/little. I points to the only
occurrence of the asymmetric first int in the chosen order. The opposite
order has zero hits. S locates row zero of the five consecutive values
`0x11223344+r`.

| Pair | Bytes big/little | Word | I file and offset | S file and offset | 0.7.0 columns with unequal native bytes per file |
|---|---|---|---|---|---|
| StandardStMan | 1363/1363 | 0/1 | table.f0i 24 | table.f0 1536 | none |
| IncrementalStMan | 1299/1299 | 0/1 | table.f0i 28 | table.f0 548 | none |
| TiledColumnStMan | 1395/1395 | 0/1 | table.f0_TSM0 160 | table.f1 512 | I, F, D, C in each |

At I the file bytes are `01 02 03 04` / `04 03 02 01`. The first D
cell includes binary64 words `3ff0000000000001`, `8000000000000000`,
`400921fb54442d18`, `0000000000000001`. F contains `000053a1`.
P checked shape, dtype and buffer bytes for 30 column reads. The 20 on the
two in-scope pairs and both companion S reads matched. All eight tiled
array comparisons failed despite the known data being present. On both
files I begins `00 00 c0 3f` in wheel output, the native first word of F.
The cause is unknown. Keep this blocking example for the owner. No tiled
address rule follows from these comparisons.

## 2. Streams and keywords · B

| ID | Rule | Source |
|---|---|---|
| A01 | A root starts `be be be be` then O. Nested O has no magic. A counted blob containing another root includes its magic in the blob count. | probe P, B, C. r0 root 0, nested 43, blob length 148 at 2042 and new root 2046 |
| A02 | O is `u length, s tag, u version, body`. Its end is start of length + length, including children. | public N §2 header and total-length sentence |
| A03 | Advance without padding, even before a wide word. | public N §2 unaligned data |
| A04 | Bound each read by its immediate enclosing end. Require length ≥ 12 + tag bytes, matching tag and supported version, and exact end on finishing the known body. Keep file padding outside O. Never scan for magic to find the next object. | own |
| A05 | Single Bool and byte integers take 1 byte, shorts 2, ordinary integers 4 and wide integers 8. IEEE real widths are 4 and 8. Complex holds two same-width reals. | public N §§1–2 primitive tables |
| A06 | `s = u n, byte[n]`. A C array has an element count u before the elements. A Boolean C array takes ceil(n/8) packed bytes. | public N §2 String and C-array entries |
| A07 | Use bit-preserving word loads and native byte conversion independently per component. Never swap a complex pair as a single integer, perform float arithmetic, or count Unicode characters as bytes. | own, P sentinels |
| A08 | `IPosition` v1/v2 body is `u rank, i[rank]` / `u rank, q[rank]`. | public N §2.2 shape fields |
| A09 | `Block` v1 body is `u n, T[n]`, with T supplied by context. | public N §2.3 vector fields |
| A10 | `SimpleOrderedMap` v1 body is `V default, u n, u increment, (K,V)[n]`. Consume both unused fields. | public N §2.4 map fields |
| A11 | For Array v1–3 the published shape prefix is `u rank, u[rank] extents` with `i[rank]` discarded origins for v1–2. The first axis varies fastest. | public N §2.1 shape, origin and order |
| A12 | Typed legacy `Array<T>` tags denote the same family as `Array`. | public N §2.1 template-name paragraph |
| A13 | Verify actual tags, possible payload element count, origin placement, Boolean bit order, zero dimensions and empty rank before enabling each Array variant. Derive the expected element count from shape and check against any stored count. | pending probe, keys plus legacy examples |
| A14 | `TableRecord` v1 has one RecordDesc, an i record kind and values in field order. | public N §2.5 record fields |
| A15 | `RecordDesc` v1/v2 has u count then per field `s name, i type, type-specific data` and `s comment` only in v2. | public N §2.5 description fields |
| A16 | Descriptor extras describe array shape ([-1] variable), table description name (empty allowed) or a nested RecordDesc. | public N §2.5 specific information |
| A17 | Nested record values follow the nested description directly. An empty nested record carries its own record object. | public N §2.5 nested-value exception |
| A18 | A table reference is s. Resolve `././` below the table directory and `./` below its parent. Keep the original spelling too. | public N §2.5 relative table names |
| A19 | An observed empty public or private TableRecord occupies 53 bytes including O. Its child at +23 is RecordDesc v2 of length 26 with zero fields. Kind i at +49 is 1. | probe B, records at 76 and 129 |
| A20 | Settle the scalar, array, record and table keyword tag numbers and actual array descriptor encoding on a typed record. A column element code does not establish a keyword tag. | pending probe, keys and nested |
| A21 | Verify nonempty and empty child framing, reference spelling as exposed, multidimensional keyword axis order and Python scalar widths on both interfaces. | pending probe, keys and nested |
| A22 | Preserve ordered fields, exact names, types, comments, kind, shape and encoded value spans separately. Keep public, private and column records distinct. Never resolve a table path by opening it during metadata decoding. | own, M1 sharing and pending detection |
| A23 | Check counts, offsets and products before allocation or conversion to host indices. Limit nesting explicitly, bound work by remaining input and reject incomplete, overflowing or impossible objects. Unknown fields with no safe length cannot be skipped. | own |
| A24 | Test zero and maximum counts, truncation at every field boundary, missing/extra child bytes, mismatched tags, a wide IPosition and empty records inside records. Do not allocate a shape from a signed sentinel. | own |

## 3. Directory and bindings · B

| ID | Rule | Source |
|---|---|---|
| T01 | In the measured profile `table.dat = R(Table,2){u rows, u order, s PlainTable, O(TableDesc,2), ColumnSet}`. ColumnSet starts immediately after TableDesc, without an object header. | probe B and P, r0 count 40, type at 29, descriptor [43,1804), signed −2 at 1804 |
| T02 | TableDesc v2 begins with s name, s version text and s comment, then public and private TableRecords, u column count and that many descriptions. | probe B, r0 60–185 including version, 10 descriptions from 186. N §3.1.1 |
| T03 | Column prefix is `u 1, s class, u 1, s name, s comment, s default manager type, s default group, i element code, i options, i rank`. | public N §3.1.1 ColumnDesc and BaseColumnDesc, signed interpretation checked by B |
| T04 | Identify scalar versus array by class. Observed class strings use `ScalarColumnDesc<` or `ArrayColumnDesc<` then an eight-byte space-padded type without closing bracket. Preserve the original. | probe B, r0 `Int` at 211 and `float` at 682 |
| T05 | Accept observed scalar rank 0. Variable arrays include rank 1 and −1. A positive rank can have unknown extent. | probe B, r0 I and V, strarray VAR |
| T06 | Interpret option bits 1 direct, 2 undefined option and 4 fixed shape. | public N §3.1.1 options entries |
| T07 | For an array read IPosition even when empty. Then for either kind read u maximum string bytes and the column TableRecord. | probe B, r0 I 266, W 737, V 1076. Position lengths 29 for W and 25 for V |
| T08 | Scalar tail is u 1 then the typed default. Array tail is u 1 then dummy b false. | probe B, r0 I at 335 and W at 835. N §3.1.1 tails |
| T09 | ColumnSet v2 begins `i −2, u rows, u sequence watermark, u manager count`. The watermark is separate from the count. | probe B, r0 (−2,40,1,1), strarray (−2,12,2,2) |
| T10 | Read one (s manager type, u sequence) per manager, then one ColumnInfo per descriptor in addition order, then one counted DMInfo blob per manager in list order. | public N §3.1.2 entries and ordering |
| T11 | ColumnInfo v2 is `i 2, s original name, u 1, u sequence`. Arrays add b shape-defined and only if true an IPosition. | probe B, r0 W at 1892 true, V at 1956 false |
| T12 | Use sequence for `table.f{sequence}` and optional `table.f{sequence}i`. Sequences can have gaps. | public N §3 manager numbering |
| T13 | Match bindings by descriptor ordinal, retain original names across renames, reject duplicate sequences, dangling bindings and incompatible known ranks, shapes or classes. Use a defined binding shape in preference to an unspecified descriptor shape. | own |
| T14 | Filter columns by actual sequence preserving order within a manager. Report the bound type but use the descriptor group for `manager_name`. Do not replace defaults with DMInfo strings. | probe K, strarray INCR is bound to ISM 1, defaults both StandardStMan, DMInfo name ism |
| T15 | `table.info` starts with Type and SubType lines, then optional explanatory text. | public N §3.2 lines |
| T16 | In `table.lock`, BE u at 260 bounds a sync root at 264. Read v1 u rows or v2 Q rows, u columns, u modify counter, u table counter and Block of u manager counters. | public N §3.3 synchronization fields, P confirms v1 |
| T17 | Under normal opens use the current synchronized row count. With a supplied count use that count without reading sync. Keep the stored counts for diagnostics. Never infer live rows from allocated slots. | own, PyO3 constructor and known_rows |
| T18 | Establish exact behavior for missing, partial or stale sync, disagreeing counts, contention, lock lifetime and reopen with changed generation against the pinned main binary. | pending probe, coordinator lock tests |
| T19 | Inventory older separate keyword sets, implicit ColumnSet v1, wide Table/ColumnSet versions and container options with version-confirmed examples before use. | pending probe, production census |
| T20 | Keep non-PlainTable kinds, container translation, virtual engines, record columns, AipsIOStMan and tiled decoding outside this part. Preserve column-local refusal where the binding is readable but its data layout unavailable. | own, design §§3–4 |

## 4. StandardStMan · C1

| ID | Rule | Source |
|---|---|---|
| S01 | In the BE DMInfo blob expect `R(SSM,2){s name, Block<u> offsets, Block<u> index numbers}`. Offsets are bytes relative to the data bucket. This order differs from the summary in N. | probe P and B, SSM pair 0,256,512,768,1024 and zeros, r7 below |
| S02 | Use the first k entries of each Block for k bound columns. Consume the full declared lengths. Stale tails can refer to a vanished index. | probe B and K, r7 has 9 of 11 live, r8 has 1 of 11 |
| S03 | Inside the first 512 bytes read `R(StandardStMan,v)` with E03's prefix, then `u B, u buckets, u cache, u freeCount, i firstFree, u indexBuckets, i firstIndex, u start, i lastHeap, u indexBytes, u sets`. | probe P and C, eleven words below, field meanings N §3.4.1 Header |
| S04 | Bucket j starts at `base(j) = 512 + j*B` for zero-based j below buckets. Use wide checked arithmetic. | probe C, W at 597/1109 and Z at 5088/5120 |
| S05 | For positive start take indexBytes starting at `base(firstIndex)+start` within one bucket. Do not add eight to that start. | probe C, r0 start 8, r5 start 260 and inactive copy at 8 |
| S06 | For start zero concatenate bucket bytes [8,B) beginning at firstIndex, following the two matching signed BE link words at +0 and +4. Take exactly indexBytes, with −1 ending the chain. | probe P, companion buckets 2→1, 120+6 bytes. C, r7 one bucket |
| S07 | Decode exactly sets consecutive `R(SSMIndex,1)` objects. Each begins with its own magic. Set numbers index these objects from zero. | probe C, r7 roots at 5640 and 5830 in 332 bytes |
| S08 | Index body begins `u entries, u capacityRows, i liveColumns, O(SimpleOrderedMap,1)`. Keys and values are i byte offsets and lengths of free areas, never a recipe for packing the live columns. | probe C, r0 (6,7,10) map (450,62), r7 three gaps |
| S09 | Then read two Blocks, u inclusive last rows followed by 32-bit physical bucket numbers, one pair per active entry. | probe C, r0 and r7, P single entry. The second Block is essential |
| S10 | Choose the first end ≥ r. Row zero of this bucket is 0 or the preceding end + 1. Subtract that origin to obtain local row j. Capacity alone cannot locate a row after deletion. | public N §3.4.1 Data Buckets, last-row and removal sentences |
| S11 | Check both lists cover the declared entries, ends increase, local counts fit capacity, sets match bound columns, and every requested row is covered. Reject short blocks, impossible extents, disagreeing links, loops, reserved/free buckets as data and out-of-range references. | own |
| S12 | Place fixed-width data at `base(bucket)+offset+j*width`. Width is one scalar, the product of direct cell extents times scalar width, or a reference width. Use the same column offset in partial buckets. | probe C and P, r0 W and S, r7 Z, paired I and S |
| S13 | Scalar Bool starts at the column offset with row j in bit `j mod 8` of byte `j div 8`, low bit first. Expand to 00 or 01. | probe C and Q, r0 49 hex gives 1,0,0,1,0,0,1 |
| S14 | Verify packing across rows for direct Bool arrays with an odd number of elements, packing of indirect arrays, and scalar Bool across multi-byte boundaries in both orders. | pending probe, changes and indirect |
| S15 | A bounded scalar string occupies maxLength bytes with a zero terminator when short. | public N §3.4.1 Scalar string with maximum length |
| S16 | For an unbounded scalar string take a 12-byte slot. Read length at +8 in E. For 0 through 8 inclusive use that many literal bytes from +0. Otherwise use a heap reference. | public N §3.4.1 Scalar variable strings, C confirms 5 and 10 |
| S17 | All observed SSM string arrays use a 12-byte heap reference even for fixed, indirect or tiny cells. Interpret three E words as bucket, byte offset in heap data and total bytes. | probe C, t07 VAR/FIXED, strarray VAR |
| S18 | At a heap bucket read four **BE** i words for reserved, used bytes, gap accounting and next bucket. Offset zero is at +16. The used span includes gaps. | probe C, LE tables at 3584 and 2560, N §3.4.1 heap header |
| S19 | Follow next to +16 of the continuation if the referenced bytes cross the data end. Stop at the exact byte count. Reject short, cyclic or impossible chains. Never subtract gap counts from individual addresses. | probe C, strarray VAR row 2 ends one byte into bucket 5 |
| S20 | For a heap scalar take exactly its bytes. For fixed string arrays take one BE u byte length and that many bytes per element with no shape prefix. | probe C, r0 S row 1 and t07 FIXED row 1 |
| S21 | For the observed variable string arrays consume BE u rank, rank BE extents, then a **four-byte** BE 1 before the counted strings. | probe C, [1,2,1] at 1680, [2,3,2,1] at 2997 |
| S22 | A zero triple on t07 VAR is absent and a read fails. A zero triple on t07 FIXED yields two empty strings. A stored shape [0] with flag 1 is a defined empty array. | probe C, K and Q, `zeroAxis` and `blank` |
| S23 | Resolve the shape-only flag 0, fixed-array assignment metadata, max-length truncation, invalid UTF-8 handling and opposite-order heaps on independent controls. | pending probe, strings and indirect plus additional writer cases |
| S24 | A numeric array without the Direct bit uses an E eight-byte file offset in this profile, including option 4 fixed shapes. | probe P and C, paired I/F/D/C and r0 V |
| S25 | Require fixtures for wide SSMIndex, deleted rows, bucket reuse, signed short size, direct multidimensional packing and older or newer headers before broadening support. | pending probe, changes and version census |

**Worked C1 checks.** For r0 the eleven header words at 30 are
`512,9,2,0,−1,1,8,8,7,174,1`. The ten offsets for I,D,B,W,S,V,T,F,X,Y
are `0,28,84,85,197,281,337,393,394,422`. Set zero ends at rows
`6,13,20,27,34,39` in buckets 0 through 5. W[6] starts at
`512+85+6×16=693`. W[7] starts at `1024+85=1109`.
S[1] at 721 references (6,0,10), which yields `row-1row-1` at 3600.
In r5-readd the obsolete root at 4616 describes eight columns and the active
one at 4868 describes nine. A first-match search returns the wrong description.

In r7-index2 the first nine offsets are `0,84,85,197,281,337,393,422,0`.
The first eight belong to set 0, whose free pairs are (28,56), (394,28),
(450,62). Z belongs to set 1. Its index has two entries, capacity 21 and
ends 20,39 in buckets 8,9. Z rows 20 and 21 have triples (30,30.5,31) and
(31.5,32,32.5). In r8-index-gone only entry zero is live, even though nine
tail entries still say set 1.

In `strarray/table`, VAR[2] at 596 points to (4,421,76). Its first byte is
`512+4×512+16+421=2997`. The first 75 bytes end at 3072 exclusive.
The link is 5 and the final byte is at 3088. The last string is `r2c2x1`.
VAR[3] instead points to (5,470,12), containing BE words (1,0,1).

## 5. IncrementalStMan · C2

| ID | Rule | Source |
|---|---|---|
| I01 | BE DMInfo is `R(ISM,3){s name}` on these files. There is no pair of column Blocks in that object. | probe P, exactly 24 bytes at 1275 including magic and name G. B, 26 bytes with name ism |
| I02 | In the first 512 bytes use `R(IncrementalStMan,v)` with E04's prefix then `u B, u buckets, u cache, u column serial, u freeCount, i firstFree`. Consume the serial even when unused. | probe P, words (32768,1,1,4,0,−1), N §3.4.2 Header |
| I03 | The bucket index starts at `512+B*buckets`. | public N §3.4.2 Bucket Index position, P at 33280 |
| I04 | The observed `R(ISMIndex,1)` contains u active count n, Block of n+1 u row boundaries and Block of n 32-bit bucket numbers. The observed terminal boundary is nrows. The extra one in N §3.4.2 would overshoot by one. | probe P, n=1, [0,5], [0] for five rows |
| I05 | Select the half-open interval containing r, obtain the physical bucket from its paired entry and subtract its first row. Require coverage, valid physical numbers and strictly increasing nonempty intervals. | own, N §3.4.2 relative rows |
| I06 | At `base=512+B*physical` read u in E. Extract the high eight **bits** as a width code and the low 24 as the byte displacement d of the local index from base. Code 0 uses u rows, code 1 uses q rows. | public N §3.4.2 Data Bucket, offset field |
| I07 | Values occupy [base+4,base+d). At base+d, for each bound column in order, consume u count m, m relative first rows of the selected width and m u byte offsets, all in E. | probe P and D, five groups apiece with different strides on the two inputs |
| I08 | Choose the last first-row ≤ local row. Its absolute value address is `base+4+offset`. A run ends at the next first-row or bucket end. | probe D, t06 starts 0,4,7 and t07 starts 0,3 |
| I09 | Require 4 ≤ d ≤ B, a known width, bounded arrays, first change at zero, strictly increasing in-bucket changes and the complete selected value inside the data region. No assumption of sorted addresses or equal run lengths across columns. | own |
| I10 | In t06 the int32 and binary64 scalar words occupy 4 and 8 bytes in E. A scalar Bool occupies one byte here. | probe D, first relative offsets 0,4,12 followed by an array reference at 13 |
| I11 | The tested scalar string starts with an E u **total** including four length bytes. Return the remaining bytes. | probe D, 0b000000 at 537 followed by seven bytes `value 1`, next int at 548 |
| I12 | Non-direct numeric and string arrays in this profile have E eight-byte indirect file references, including fixed option 4. | probe P, D, t06 ARR and t07 ISM |
| I13 | Verify changed and constant runs over real bucket splits, nonconsecutive bucket IDs, direct numeric and packed Boolean arrays, one- and many-element direct string arrays, null references and zero-row indices. | pending probe, changes, strings, indirect, empty |
| I14 | Wide global and local row widths need independent observations, including one wide and one narrow bucket in the same file. Keep the width decisions separate. | pending probe, version census |

**Worked C2 checks.** On t06 d=100 and the local index starts at 612.
Each group occupies 28 bytes including count 3 and starts [0,4,7].
The following offsets are relative to byte 516. Reading I32 from row 3
through row 7 thus gives [1,2,2,2,3]. On the paired ISM files d=184,
the index starts at 696 and each group is 44 bytes with five starts 0–4.
For column j in I,F,D,C,S the relative value offsets are `36*r+8*j`.

| t06 column | Offsets | Values in the three runs |
|---|---|---|
| `I32` | 0,32,64 | 1,2,3 |
| `F64` | 4,36,68 | binary64 values of 1/3, 2/3, 1 shown for identification only |
| B | 12,44,76 | true,false,true |
| S | 21,45,77 | `value 1`, `value 2`, `value 3` |
| ARR | 13,56,88 | references 16,40,64 to triples of binary32 ones, twos, threes |

### Indirect files shared by the two profiles

| ID | Rule | Source |
|---|---|---|
| H01 | Treat a nonzero reference as an absolute byte position in the corresponding `table.fNi`. At 0 the observed E u is 0 for SSM and 1 for ISM. At 4 an E Q equals file size in these cases. The first target is 16. | probe P and C/D, sizes 656,812,968,88. No meaning assigned to the intervening bytes |
| H02 | At SSM targets read u rank then rank 32-bit extents. At ISM targets first consume one extra 32-bit word (1 here). Read the shape in E and take data immediately after it. | probe P, C, D. I[0] at 24 versus 28 for target 16 |
| H03 | For numeric cells read product(extents) elements in file order. Follow each reference independently, without rounding the element address up to its natural alignment. | probe P and C/D, r0 V targets 16,32,56 and t06 ARR |
| H04 | In the observed LE ISM indirect string arrays read one u absolute byte position per element, each pointing to an LE u byte count then bytes. | probe D, t07 target 16 gives (1,1,2,36,41), strings p and q with counts 1 |
| H05 | Validate shape against known constraints and every requested span against the file before allocation. Never derive a cell length from the next reference. Treat a bad indirect header as a column read error. | own, test_correctness_audit |
| H06 | Confirm meaning of the extra word, zero/shared/missing references, rank >1, string pointer widths and order, 4 GiB cases, file-length semantics and mixed definedness before generalizing. | pending probe, indirect, bits4/8 and coordinator large files |

In the pair SSM targets for row r are `16+24r,136+24r,256+40r,456+40r`.
In ISM they are `16+160r,48+160r,80+160r,128+160r`. These are fixture
observations only. For example, applying a 160-byte stride to t06 would
already leave its 88-byte file on the second change.

## 6. Interface required by the surviving MIT callers

This specifies boundary types and behavior, leaving internal representation
open. Source keys below refer to the file list in §9. Current MIT call sites
take precedence over missing wheel features. No removed caller's internal
API is assumed.

### Rust, C and Python

| ID | Rule | Source |
|---|---|---|
| R01 | Expose `ms::Result<T>` with `MsError(pub String)` usable through Display and `.0`. The C and Python callers map errors themselves. | own, ffi_ms, ms_pending and PyO3 |
| R02 | `Table::open(&str)` and `Table::open_with_rows(&str, Option<u64>)` return Result of Table. Expose `path` usable as &Path and `nrows: u64`. Shared-borrow queries work on the opening thread outside the GIL. | own, ffi_ms:76, PyO3:120,1853 and ms_pending:296–345 |
| R03 | `describe_json(&self) -> String` returns a JSON object with path, nrows, little_endian and columns in table order. Each column gives name, dtype, is_array, option, ndim, shape, max_length, manager_type, manager_name, manager_seq, supported. Preserve [] for unknown shape or scalar. | probe K/Q and P, full INCR example below |
| R04 | `read_column(&self,name:&str,start:u64,count:u64)` returns Result of ColumnData. `read_column_slice` adds a final `Option<&[(i64,i64)]>`. `read_rows` takes name, `&[u64]` and the same slice option. | own, ffi_ms:157, PyO3:1883–1922 |
| R05 | ColumnData has public `dtype: Option<DataType>`, `shape: Vec<i64>`, `nrows: u64`, `bytes: Vec<u8>`, `strings: Vec<String>`. Report the actual type even for an empty numeric result. Existing packers treat None as Str. | own, gemclean_cli:68–90, ffi_ms and PyO3:1926 |
| R06 | DataType is comparable and copyable with `code() -> i32` and fallible `from_code(i32)`. Preserve Bool, Int, Float, Double, Complex and Str spellings. Use the element map below. | own, ms_pending:111,242,322, gemclean_cli, core_ms.DTYPES |
| R07 | Supply `cell_defined(&self,&str,u64) -> Result<bool>`, `check_fallback(&self,&str) -> Result<()>` and `pending(&self) -> Option<&Pending>`. Distinguish absence, an unassigned cell and a storage error. | own, PyO3:1873–1881, ms_pending and core_ms.read_array |
| R08 | Preserve `ms::note_process()` at extension initialization and `ms::tile_reads() -> u64` as the process tile count. Ordinary SSM/ISM reads count no tiles. | own, PyO3:3051,3145 |
| R09 | Preserve the C opaque handle and status convention 0 success, 1 ordinary error with thread-local text, 2 caught panic. Reader outputs use the existing free function and at most eight cell axes. | own, ffi_ms |
| R10 | `MsTable(path,rows=None)` exposes describe, read, read_rows, is_defined and check_fallback. Return the packed tuple `(uint8 vector, u64 rows, i64[] cell, i32 code, usize nstrings)`. Errors surface as OSError. | own, PyO3:90,1835–1947 |
| R11 | Output numeric words are native, rows in request order, first file axis fastest, Bool one byte. Existing packers turn each string into a **little-endian** u byte count and UTF-8, with nstrings counting elements. | own, ffi_ms and PyO3 pack_column, Q checks flags and strings |
| R12 | The Python wrapper exposes shape (rows, reversed cell axes), C-order numeric views or object strings. The buffer must remain usable after handle close. No partially filled or borrowed file memory escapes. | own, core_ms._decode and design §4, Q W after close |
| R13 | Preserve core_ms.open_table(path), Table context/close, description, columns, nrows, colnames(), subtable(name), getcol(name,startrow=0,nrow=None,chans=None), getcol_rows(name,rows,chans=None), iscelldefined and check_fallback. Keep profiling, held-write ordering and cache checks in the surviving wrapper. | own, core_ms:85–208 and core_fieldcache |

Element codes at the caller boundary, including those without measured
storage coverage. Column codes do not assign record tags.

| Code | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 29 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Native or Python dtype | bool | int8 | uint8 | int16 | uint16 | int32 | uint32 | float32 | float64 | complex64 | complex128 | str | int64 |

### Requests and failures

| ID | Rule | Source |
|---|---|---|
| Q01 | Count zero means through the end in native calls. At Python getcol only None requests this, explicit nrow ≤ 0 raises ValueError. An explicit row list preserves order and duplicates. | own, core_ms:129–175, PyO3 and K |
| Q02 | Native slice entries are zero-based (first,length) on the trailing cell axes in file order. Missing leading axes stay whole. A negative length takes the rest. | probe Q, `one`, `two`, `negative` |
| Q03 | Fail on excess axes, zero length or an out-of-cell native selection. Use the wrapper's existing NumPy slicing route for steps, negative starts and empty Python bounds. | own, core_ms.reader_slice, Q `rank`, `zero`, `wide` |
| Q04 | A rectangular result requires equal unsliced cell shapes, even if a common cut would fit. Missing variable arrays raise `has no array`. | probe Q `mixed`, `emptyUnset` and K |
| Q05 | A zero-row range at the end retains fixed shape and gives [] for r0 V. An empty W gather retains [4]. | probe Q `end`, `endVar`, `empty` |
| Q06 | Preserve as regression cases the wheel's surprising empty gathers. V reports mixed shapes, UNSET_VAR reports row 0 missing and INCR returns (0,2). Do not generalize to unseen managers. | probe Q `emptyVar`, `emptyUnset`, `emptyIncr` |
| Q07 | Range and list overflow identify the offending interval or row and total. An unknown column identifies the name. | probe Q `range`, `list`, `absent` |
| Q08 | Validate without overflow, preserve first failure in logical order, keep unrelated columns usable and include path/column/row context at the existing layer. Corrupt data must give a recoverable error including `damaged or truncated` for the audited WEIGHT case. | own, test_correctness_audit:198–215 |
| Q09 | Check old main for empty-list behavior, invalid UTF-8, malformed inputs, error precedence and all assignment probes before promotion. The wheel lacks Table.iscelldefined. | pending probe, Q and current test_ms_pending |

### Metadata and pending publications

| ID | Rule | Source |
|---|---|---|
| K01 | `aipsio::Record` supports Default, `read(&mut ms::Cursor) -> Result<Record>`, `field(&str) -> Option<usize>` returning the first match, and aligned `desc.fields` and `values`. Expose field name, dtype, `tp::STRING` and `Value::Raw` containing the entire counted string including its four-byte length. | own, ms_pending:369–397 |
| K02 | Provide `Cursor<'a>::new(&'a [u8],true)` for a BE nested object, accessible bytes and byte pos, and fallible skip_object() advancing exactly one bounded O. | own, ms_pending::read_keywords |
| K03 | Preserve `Record::define(&str,KeywordValue)` returning a Result and KeywordValue forms `Scalar(i32,Vec<u8>)`, `String(String)`, `Array(i32,Vec<i64>,Vec<u8>)`, `StringArray(Vec<i64>,Vec<String>)`, `Record`, `Table(String)`. Incoming numeric data are native. Persistence belongs to M1. | own, ffi_ms_write:230–268 and PyO3:2344 |
| K04 | `snel.formats._aipsio.table_keywords(path)` gives the public mapping. `column_descriptions(path)` gives an ordered name mapping with comment, dataManagerType, dataManagerGroup and keywords per column. | probe K, empty public and per-column maps on the 14 cases, INCR below |
| K05 | Preserve typed NumPy scalars and arrays, strings, nested mappings including MEASINFO.type and Ref, units, VisCal, and table references beginning `Table: ` for Python consumers. | own, test_w1_writeback:379, listobs:135, line_regrid:410, formats/cli:50, line:537, core_writeback:722 |
| K06 | Feed the public record boundary and live rows into ms_pending::read_keywords. Preserve Pending validation including a single string field, valid JSON, row count, syntax of digest and schema checks for known columns. A substring in unrelated data is insufficient. | own, ms_pending:75–144,369–415 |
| K07 | Preserve Pending.check(path,name) before missing-column or unassigned defaults, reads, slices, gathers including empty, assignment checks, cache hits and fallback. Keep attempt ID and repair hint. An interrupted or damaged weight spectrum cannot authorize row weights. | own, test_ms_pending, core_fieldcache:189,358, core_writeback:132–182 |
| K08 | Keep SNEL_REV as a publication counter and SNEL_PENDING as the interrupted-write marker. Reads never edit either. Discard cached metadata on write, lock generation change or reopen. | own, core.py:606, test_ms_pending:343–378 and design §4 |
| K09 | Retain opaque typed keyword spans for M1 and a length-delimited ordered tree for comparison. If a value cannot be decoded, do not silently expose an empty mapping or lose the marker. | own |

## 7. Reproduction and remaining fixtures

Run from the export root with the permitted isolated 0.7.0 wheel on glacier
(Windows, NumPy 2.5.5). No random inputs or pipeline invocation. All byte
positions in these probes are specific test predictions, never a search
strategy for a reader.

```powershell
$env:CARGO_BUILD_JOBS='4'
$env:RAYON_NUM_THREADS='4'
$env:OPENBLAS_NUM_THREADS='1'
$wheelPython='D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
& $wheelPython -I -B .\research\results\mit-spec-m2\pairs.py
& $wheelPython -I -B .\research\results\mit-spec-m2\fixtures.py
& $wheelPython -I -B .\research\results\mit-spec-m2\make_more.py --check-inputs
```

P is recorded in §1. B, C, D, K and Q are the output groups of
[F, fixtures.py](results/mit-spec-m2/fixtures.py), respectively metadata,
standard, incremental, oracle comparisons and request boundaries.
The scripts assert exact byte positions and compare the table files
before and after the stated public reads. Results in §§1–6 are the
condensed output, with these additional receipts.

| Input | SHA-256 of existing manifest or oracle.json |
|---|---|
| P manifest | `a3fc6ba6c80f453c21d15dc8ae632026130ade664749eca6ef269710e66473f5` |
| tests/data/msv2-removed-cols | `a505af1ea6228eb93d4603cb845648c679cbbe330b7d7df7bae80da2bc55be8f` |
| tests/data/msv2-edge | `57a3a34785a608d639b7e6088acc8db6d27cb4ff04568434c59953082ca0bc10` |
| tests/data/strarray | `12203e80e6145d859015262421724e89738f7ea160bbf9a74d1a3270d9445098` |

**K output.** 14 tables, 72 whole columns with their 72 gathers [39,0,17,0,29],
521 defined single cells and 9 expected undefined errors. All comparisons
passed. Cases under `msv2-removed-cols` were r0-base, r1-mid, r2-many,
r3-builder, r4-whole, r5-readd, r5a-removed, r6-first, r7-index2,
r8-index-gone and r9-strings. The others were `msv2-edge/t06-ism`,
`msv2-edge/t07-strings` and `strarray/table`. The first and last groups
use python-casacore oracles and the edge cases use arcae 0.5.9. Inputs
were written with python-casacore 3.8.1. F compares dtype, shape and
C-order bytes or ordered UTF-8 bytes from the JSON values, converting
only edge Boolean 0/1. This cannot certify arbitrary NaN payloads.

The first K inventory check failed because the strarray oracle omits INCR.
F requires precisely this extra name and checks its twelve [X,Y] cells
separately against the public expectation in test_core_ms_strarray.
K for that column returned the following two objects, respectively from
the native description and Python column descriptions.

```json
[
  {"name":"INCR","dtype":"str","is_array":true,"option":0,"ndim":1,"shape":[],"max_length":0,"manager_type":"IncrementalStMan","manager_name":"StandardStMan","manager_seq":1,"supported":true},
  {"comment":"","dataManagerType":"StandardStMan","dataManagerGroup":"StandardStMan","keywords":{}}
]
```

**Q output.** Native shape is in file order. The first four entries in
each success are rows, shape, type and string count. Labels are in F.
The known-row override returned 2 instead of the ordinary 40.

| Label | Observed output |
|---|---|
| W | `3,[2],7,0` with rows [6.5,7], [7.5,8], [8.5,9] |
| flags | `7,[],0,0` and hex `01000001000001` |
| string | `2,[],11,2` and hex `05000000726f772d300a000000726f772d31726f772d31` |
| end / empty / endVar / emptyIncr | `0,[4],7,0` / `0,[4],7,0` / `0,[],8,0` / `0,[2],11,0` |
| zeroAxis / blank | `2,[0],11,0` with no bytes / `1,[2],11,2` with eight zero bytes |
| axes / one / two | `1,[3,2],11,6` / `1,[3,1],11,3` / `1,[2,1],11,2` returning `r2c1x0`, `r2c2x0` on the last |
| negative | `1,[3],7,0` and [0.5,1,1.5] |
| emptyVar / mixed | OSError containing `rows of V differ in shape` |
| emptyUnset | OSError containing `row 0 of UNSET_VAR has no array` |
| range / list | OSError identifying `rows 40..41` / `row 40` exceeding 40 rows |
| absent | OSError `column NONE does not exist` |
| wide / zero / rank | OSError identifying `1+10`, `0+0` on axis 0 of length 4, or one slice axis on a scalar |
| iscelldefined | AttributeError on the wheel wrapper |

### Glacier maker, pending probe

[make_more.py](results/mit-spec-m2/make_more.py) is for the coordinator in
the same python-casacore 3.8.1 container as P. Run from its mounted checkout
with a fresh ignored destination. This run only exercised the 11 input
generators and independent snapshot encoder in memory. No new tables were
written here.

```sh
python research/results/mit-spec-m2/make_more.py outputs/mit-spec-m2-more
```

The proposed 44 cases cross each of SSM and ISM with big and little order.
The script records the producer, errors, actual manager reports and hashes.
Each `.input` contains [table keywords, I keywords, sent cells by column].
Each `.observed` contains [table keywords, column keywords, column
descriptions, cells by column] after closing and reopening. Values use
one tag byte, LE u64 payload size, then payload. R concatenates key/value
snapshots in reported order, L concatenates items, T is UTF-8, B bytes,
N None. A (ndarray) and S (scalar) start with T dtype.str and L decimal
dimension strings, then C-order bytes or L flattened object/text values.
Python conversions can lose original types. Keep the input, the on-disk
descriptor and the public readback distinct. A failed write, absent field
or canonicalized bit pattern stays in the report and leaves a gap.

| ID | Rule | Source |
|---|---|---|
| F01 | On keys and nested compare LABEL at table and column, scalars, arrays of shape (2,3), names, MEASINFO, units, empty and nested records and SUB. Match exact name lengths and known words against the bytes before assigning any new tags. | pending probe, maker |
| F02 | On bits4/8 compare positive/negative zero, smallest subnormal, adjacent normals, infinities and two quiet NaN payloads across input, independently read file words, writer readback and both readers. Rotate real and imaginary components separately. | pending probe, maker |
| F03 | On changes check constant, alternating and step columns, direct matrices and odd packed masks across bucket cuts. On strings vary length through eight and compare single- and three-element arrays. On indirect distinguish the first two unwritten rows from later values. Check empty separately. | pending probe, maker |
| F04 | Use G, B, K only as synthetic column/keyword controls. Obtain actual G/B/K calibration fixtures with subtable references and typed readback independently. | pending probe, maker plus coordinator fixtures |
| F05 | Require independent snapshots for every supported producer/version/order/binding in the production inventory. Add one-variable controls for unresolved legacy, wide, lock and malformed cases. Verify actual geometry, per-file hashes and typed reads, keeping all failures. | own, design §§3,5 |
| F06 | For MS shape tests follow MAIN.DATA_DESC_ID to DATA_DESCRIPTION, then POLARIZATION_ID and SPECTRAL_WINDOW_ID to NUM_CORR and NUM_CHAN. DATA has correlation before channel on file axes. | public M §§5.1,5.4,5.13,5.16, DATA and index definitions |
| F07 | Defer tiled rules until uniquely labelled axes, independent complex components, split and full-width cells, odd flags, partial tiles, mixed/undefined cells, changing shape order, multiple columns and files, both orders, truncation and a withheld geometry have independent readbacks. | own, design §§3,5 and M2-R3 |
| F08 | Start tiled tests at 7 rows × 5 channels × 4 hands with 3 rows per tile. Components are `1000r+10c+h+1` and `−(100h+10r+c+1)`. Compare DATA alone and with FLAG and WEIGHT_SPECTRUM. Predict all offsets before exposing the holdout. Resolve P's eight failures first. | own, design §5 |

The earlier seven tiled tables are discussed only in the supplied design.
They are absent from this export. The design probe's unconditional tiled
phase therefore was not run. Its historical counts are not this run's results.

## 8. Acceptance and timing freeze

These are future gates for the coordinator. There is no timing observation
in this spec. Correctness applies to the mandatory reader and every option.
The formula for repeat spread below is an explicit project choice to make
M2-R1 reproducible. No numeric margin can be obtained in this run.

| ID | Rule | Source |
|---|---|---|
| G01 | Before code, freeze current main build and input digests, compiler/options, workload list, threads, memory ceiling, placement, cache protocol, old/old controls and **numeric spreads** per condition on nash. Record them in a dated receipt. Do not fit a margin to candidate results. | own, M2-R1 and owner brief |
| G02 | Start the P caller trace alongside B. Inventory dev-cal K and Gpol, flagging, dev-smoke, dev-img-3k, R0s solve/apply, caltables and selfcal. Separate duplicate requests, distinct file extents, storage waits, overlapping work and unrelated traffic by generation. Time without tracing. Caller deduplication is separate. | own, design §§2,4 |
| G03 | Compare B metadata first, then C1 and C2 against independent oracles. Route by declared capability before a read. Keep the default unchanged. Never retry an error through a different reader. Prove routing on the exact binary. | own, design §4 |
| G04 | Test a checked scalar path before any optional path. Keep request plans, scratch, in-flight bytes and worker budgets bounded. No unchecked fill, shared stale handle or changed result order. | own, design §4 |
| G05 | Require zero differences in row counts, names, order, shape, type, axes, multiplicity, definedness, buffer ownership and lifetime, errors and location. Compare bytes including every float bit, complex component, unpacked flag, string length and string byte. | own, design §5 |
| G06 | Compare ordered typed table and column keyword trees recursively at identical paths through Rust and Python. Include references, MSName, ParType, VisCal, CPARAM/FPARAM, FLAG, SNR, WEIGHT and spectral windows. Verify source immutability. | own, design §5 |
| G07 | Check every test and dev MS and calibration table on Linux and Windows against pinned old main and independent python-casacore plus known words. A disagreement, skip or unavailable oracle stays open. Stop on a changed default and take it to the owner. | own, plan §5 M2 and design §5 |
| G08 | Exercise deleted/re-added columns, range/list/slice boundaries, duplicate rows, invalid lengths, unavailable managers, truncated storage, >2³¹ indices, sparse >4 GiB offsets, locks, fresh opens after edits, pending and revision state through caches and fallbacks. | own, design §5 |
| G09 | Run unchanged gain and output hash gates and A1 small generate, flag, calibrate, apply, image, selfcal, Sd and lightcurve. Compare deterministic file sets and files, corrected data, flags, gains, masks and FITS headers and pixels for dirty, PSF, model, residual, restored, channel and MFS products. Never refresh references for this change. | own, design §5 |
| G10 | Keep options independently selectable. Compare off, each alone against its parent and combinations. A failed option stays off. A replacement run forces the whole MIT path and fails on any old call or uncovered layout. This part alone cannot pass that gate. | own, design §§4–5 |
| G11 | For each workload, thread and cache condition use three consecutive old/old pairs with the same reset procedure as the comparison. Freeze `s = max over pairs of abs(second/first − 1)` for positive wall times. Keep separate spreads for separate conditions. | own, operational definition for M2-R1 |
| G12 | On exclusive nash match inputs, placement and builds. Run old/new, new/old, old/new, with 16 threads primary and one thread control. Keep warm and independently verified storage-bound cases separate. Include affected replays and stage cuts, dev-cal, flag, image control and affected caltable/selfcal paths. | own, design §5 |
| G13 | **Replacement** requires correctness, coverage, memory compliance and `median(new/old) ≤ 1+s` in each matched condition, including the all-options-off control and intended default. Equality passes. Never pool away a loss. | own, M2-R1 supersedes the design's zero margin and the plan's 10% |
| G14 | **Optional switch** requires correctness and faster wall in every one of three target pairs. Each `1−on/off` must exceed the largest absolute fractional variation of matched off/off pairs on the same MIT parent. Require no regression on controls and affected cuts, then retest the combination and report against main. | own, design §5 |
| G15 | Save commands, versions, pins, CPU/wall, RSS, physical bytes, cache evidence, hashes, ratios, medians, ranges, errors and rejected arms. Repeat noisy or order-sensitive comparisons under the frozen protocol. Unresolved means no decision. | own, design §5 |
| G16 | Only screen options with measured removable cost. On glacier Windows use tiny cases then a 4096×256×4 complex64 control, seed 255 for permutations, five alternating warm pairs, ≥0.2 s per arm including handoff. Stop an option on ≥3 ties/losses, median control slowdown >5% or unexplained behavior. Indicative only. | own, design §5 |
| G17 | For B check stale reuse after edit. For C1 check W rows 6–8 and sparse reads. For C2 check both sides of changes and alternating controls. For later switches cover short reads, poisoned buffers, all 256 flag bytes at all start bits, odd tails, opposite order and 1/2/4-worker error ordering. | own, design §4 |
| G18 | Keep 0.8.0 measurements separate. If a path becomes active, use P to identify affected release runs or assume all MS consumers. Repeat affected release timings on the shipping build, verify downstream inputs and recheck affected comparison products and scores under design §6. | own, coordinator release boundary |

The future caller suite includes `tests/test_core_ms{,_edge,_removed_cols,_strarray}.py`,
`test_w1_writeback`, `test_ms_pending`, `test_large_tables_270`,
`test_correctness_audit`, `test_spectrum_columns_592`, `test_t1_casacure_oracle`,
`test_dfio_formats`, `test_calgain_caltable_586`, `test_applycal_caltable_speed`
and `test_selfcal_io` in the same directory. Archive-dependent skips remain
gaps. Passing JSON examples alone cannot pass G05 or G06.

## 9. Source and access record

The only external pages opened were N and M in “Reading the rules”,
both on 28 December 2026. N was read at the header, record, PlainTable,
manager, indirect and tiled sections. M was consulted for the MAIN and
subtable shape fields. No external links in reviews or source listings
were followed. The isolated interpreter was used only for public calls,
array/byte observations and running these probes. The local inputs and
documents read, including excerpts and targeted symbol matches, were as follows.

- Owner's stdin, `AGENTS.md`, the research index and current state
  (`research/README.md`, `research/STATE.md`), headings, protocol,
  M2 brief and issue row of the supplied `research/mit-rewrite-plan.md`.
- `research/mit-design-m2.md` and `research/results/mit-design-m2/`
  files `REVIEW-1.md`, `REVIEW-2.md`, `probe.py`, `casacore-endian/README.md`,
  `casacore-endian/make_endian.py` and `casacore-endian/tables/manifest.json`.
  Table data under the latter directory are precisely its six entries and
  their listed files. The other fixture data are the three oracle files in §7
  and their tables, with t05-tcellsm used only for the keyword control.
- `core/src/ffi_ms.rs`, `core/src/ffi_ms_write.rs`, `core/src/ms_pending.rs`,
  `core/py/src/lib.rs` (PyO3) and `core/py/src/gemclean_cli.rs`.
  The Rust caller search also returned a conversion to MsError in
  `core/py/src/gemclean_predict.rs` and an unrelated match in
  `core/src/antenna_outliers.rs`.
- Under `python/snel/` the matching modules were `core.py`, `core_ms.py`,
  `core_fieldcache.py`, `core_writeback.py`, `formats/cli.py`,
  `line.py`, `line_regrid.py` and `listobs.py`.
- Under `tests/` the caller and fixture evidence came from `test_core_ms.py`,
  `test_core_ms_edge.py`, `test_core_ms_removed_cols.py` (opening excerpt),
  `test_core_ms_strarray.py`, `test_large_tables_270.py`,
  `test_correctness_audit.py`, `test_spectrum_columns_592.py`,
  `test_w1_writeback.py` and `test_ms_pending.py`. The removed-column
  test describes the observable stale-tail condition. B checks those bytes
  independently. No detailed implementation description was encountered.
- The three new probe scripts in §7 and this note were read back for checks.
  The design's linked histories and timings were not consulted.

## For the coordinator

The freeze contains **157 rules** — **26 public, 57 probe, 57 own and
17 pending probe**. The first three classes define this part. The last
class records explicit gaps. No promotion is implied. In particular, a
complete typed keyword implementation needs the results of A13, A20 and
A21. On the seven additional controls (the six paired tables and t05) K found
only empty public and column keyword maps as on the 14 main cases.
The wheel accepted filesystem paths for both metadata functions.
An exploratory in-memory ZIP path and a byte stream both gave TypeError
from table_keywords. Those inputs provide no format evidence.

Glacier owns the commit, command-log clearance, any required register rows
for the probe scripts, independent review, fresh known-content tables and
the pre-code G01 receipt. Keep the tiled counterexample with M2-R3.
No release files, reader, defaults or operations on shared hosts are part
of this change.

The two read probes and the maker input check ran on glacier, Windows.
The input check exercised all 11 generators including the binary word
assertions. A separate consistency check verified unique consecutive rule
IDs, counts by evidence class, local links, all four digests, the single
index entry and Python syntax. No build, pytest, new casacore run, pipeline
or timing campaign was performed in this spec-only export.

## Amendments from review 4 (2026-12-28), binding

Review 4 (Claude, clean room) wrote the text below. It is copied here from the review without any change of content,
by the glacier session, which writes no spec text of its own. Where it differs from a rule above, it wins.

### Fix first, both small

1. **The six paired tables and the design note are not on the branch.** The spec links `results/mit-design-m2/casacore-endian/` and `mit-design-m2.md`. The design note is on `codex/mit-m2-design`. The pair folder is on none of the `mit` branches, that one included. `pairs.py` stops at once on a checkout and `fixtures.py` stops halfway. Commit them, or remove the need for them.
2. **The spec never mentions #375.** The plan says that #375 comes before M2's code. Add it to G01.

### The 17 pending rules

| Rule | State | What I measured, ready to paste |
|---|---|---|
| A13 arrays | Settled for v3 | `u rank, u extents[rank], u count, elements`. No origins. Bool elements are packed, low bit first. Refuse v1, v2 and rank 0 until seen. |
| A20 keyword tags | Settled for those seen | Scalars use the column code: 0 Bool, 8 Double, 10 DComplex, 11 String, 29 Int64. Table reference 12, record 25. Arrays: 13 Bool, 16 Short, 18 Int, 19 uInt, 20 Float, 21 Double, 22 Complex, 23 DComplex, 24 String, 30 Int64. Refuse others by name. |
| A21 keyword framing | Settled | All keyword numbers are big-endian, also in little-endian tables. An array field stores IPosition [-1]. A table field stores an empty description name. A nested record declared empty carries its own TableRecord. Python axes are the reverse of file axes. |
| E11 other producers | Partly | Both orders are right for SSM v2 and v3, ISM v4 and v5. Refuse the rest until the census. |
| F01, F02, F03 | Settled by the runs above | Save glacier's own run too. |
| F04 calibration tables | Open | The synthetic ones pass. Real G, B and K tables are still needed. |
| H06 indirect | Mostly | 3 axes, Bool and strings are right in both orders. The extra ISM word was always 1. A reference of 0 means no value. Files above 4 GiB are open. |
| I13 ISM runs | Settled | Several buckets, out-of-order bucket numbers and removed rows are right. A direct Bool array starts on a byte in each cell. Direct string arrays start with a total that includes itself. With one element the bytes follow directly, with more each has its own length. A table of 0 rows has one interval [0,0]. |
| I14 wide rows | Open | Refuse with a clear error. |
| Q09 | Settled, except the comparison with old main | An empty row list is checked as if the whole column was asked for, then returns 0 rows. This one rule explains Q06. A bad UTF-8 byte becomes U+FFFD without an error. |
| S14 Bool packing | Settled | Direct Bool arrays in SSM are packed on across rows without padding, low bit first. Indirect ones start on a byte in each cell. |
| S23 strings | Mostly | A bounded string ends at the first zero byte or at the maximum (52 of 52 right). The shape flag was always 1. Refuse 0. |
| S25 | Mostly | Removed rows and direct matrices are right. Wide indexes are open. |
| T18 locks | Partly, next table | Contention and reopening after a change are open. |
| T19 old layouts | Open | Needs glacier's census. |

T18 and Q09, damaged tables in 0.7.0:

| Damage | 0.7.0 |
|---|---|
| `table.lock` missing, empty, or sync length 0 | Uses the row count of `table.dat` |
| Both row counts present but different | The count in `table.lock` wins |
| `table.lock` says more rows than are stored | Opens. A read past the end gives an error with the row. |
| `table.lock` cut short, or its magic is wrong | OSError at open |
| `table.info` missing, or a wrong column count in the sync record | Ignored |
| Unknown byte-order word (2) | Read as little-endian. The spec's refusal (E10) is better. |
| Data file cut short | Opens. Only reads past the cut fail. |
| Data file missing | OSError at open |

**One gate must change.** G06 and G07 ask for the same keywords as python-casacore. Two differences are normal: 0.7.0 returns a string array as a NumPy object array where casacore gives a list, and a table reference as `Table: ././SUB` where casacore gives the full path. State that 0.7.0's form is the contract.

### What can be written now

- `table.dat`, keywords and bindings (B), with the tags above.
- StandardStMan (C1) and IncrementalStMan (C2), both byte orders.
- The Rust, C and Python interface, requests and errors.

Waiting: wide rows, old versions, files above 4 GiB, real calibration tables, and all tiled data. The reader can't replace the old one before the tiled part exists.


**Coordinator (2026-12-28):** these parts can be written now: table.dat, keywords and bindings, both non-tiled managers, and the interfaces. #375 comes before M2's code (G01). Tiled storage, for the later tiled part (issue #747, P0): casacore stores the columns of one tiled manager in order of element size, largest first, and columns of equal size in reverse of the table description's order (not the dminfo COLUMNS order).
