# M27 · MeerKAT L-band masks, antenna coordinates and observatory data

**Issue #304 · specification only · 2026-12-28 · 0.7.0 compatibility target**

The RFI lists match in all 18 slots. The wheel agrees with the exported 64-antenna fixture and all 57 site records. **The public antenna candidate fails the 1 mm gate for every receptor.** Keep the existing defaults. No replacement coordinates, rebaseline or scientific correction are approved by this note. The rules with evidence are frozen. The final data release remains open at the pending rows below.

The provenance problem is reproducibility. A frequency allocation alone leaves the masking policy unspecified, and an array name alone leaves the survey, reference point and station identities unspecified. The cause of the coordinate discrepancies is unknown. The export of main still has callers, tests and data for these contracts. It has no Git metadata. The issue brief supplied for this run and those callers establish scope.

## Reading the rules

Each numbered row has one primary basis. **public** means the cited sentence or table entry, paraphrased here, with URL and retrieval date in the source ledger. **probe** means a named script plus its output below. **own** marks the brief's constraints or a design decision, including how surviving callers must keep working. **pending probe** means no inference is safe yet. **81 rules** comprise 22 public, 48 probe, 6 own and 5 pending probe.

All scripts are in [results/mit-spec-m27/](results/mit-spec-m27/). The evidence keys are [F](results/mit-spec-m27/flags.py) for masks and the in-memory flag pass, [R and A](results/mit-spec-m27/sarao.py) for SARAO's RFI and array tables, [I](results/mit-spec-m27/surveys.py) for the four geometry fixtures and [O](results/mit-spec-m27/sites.py) for the observatory catalogue. They write only to stdout. None is a production dependency.

## RFI lists

The module is `snel.meerkat`. Slot numbers below start at one. The strings are the required public values and show placement of units. The R output checks all strings, sequence lengths, types and order. S2 identifies interfering frequencies, without specifying these lists or where they apply. R separates the measured policy from the numeric pairs extracted from S2.

| ID | Basis | Required slot, in MHz | Evidence and limits |
|---|---|---|---|
| R01 | probe | All 1 · `850~900MHz` | R. S1 gives 900 as the lower nominal limit. 850 extends beyond the digitised band. |
| R02 | probe | All 2 · `1658~1800MHz` | R. S1's nominal upper limit is 1670. Preserve both preset endpoints. |
| R03 | probe | All 3 · `1419.8~1421.3MHz` | R. This includes Galactic H I. No field exemption is encoded by these masks. |
| R04 | probe | Short 1 · `900MHz~915MHz` | R. S2 gives 880–915 for the mobile uplink. Start at the upper endpoint of R01. |
| R05 | public | Short 2 · `925MHz~960MHz` | S2 Table 1 puts the mobile downlink at 925–960. |
| R06 | probe | Short 3 · `1080MHz~1095MHz` | R. S2 describes intermittent aircraft signals over 962–1213. It does not prescribe this cut. |
| R07 | public | Short 4 · `1565MHz~1585MHz` | S2 specifies 1565–1585 for GPS L1. |
| R08 | public | Short 5 · `1217MHz~1237MHz` | S2 specifies 1217–1237 for GPS L2. |
| R09 | public | Short 6 · `1375MHz~1387MHz` | S2 specifies 1375–1387 for GPS L3. |
| R10 | public | Short 7 · `1166MHz~1186MHz` | S2 specifies 1166–1186 for GPS L5. |
| R11 | public | Short 8 · `1592MHz~1610MHz` | S2 specifies 1592–1610 for GLONASS L1. |
| R12 | public | Short 9 · `1242MHz~1249MHz` | S2 specifies 1242–1249 for GLONASS L2. |
| R13 | probe | Short 10 · `1191MHz~1217MHz` | R. S2 lists individual lines including 1191.795, 1202.025 and 1207.14. The envelope comes from the probe. |
| R14 | probe | Short 11 · `1260MHz~1300MHz` | R. S2 gives Galileo E6 at 1278.75. The width comes from the probe. |
| R15 | probe | Short 12 · `1453MHz~1490MHz` | R. No matching interval established in S2. |
| R16 | public | Short 13 · `1616MHz~1626MHz` | S2 specifies 1616–1626 for Iridium. |
| R17 | public | Short 14 · `1526MHz~1554MHz` | S2 specifies 1526–1554 for Inmarsat. |
| R18 | probe | Short 15 · `1600MHz` | R. A singleton inside R11. Keep it separately, including on coarse grids. |
| R19 | probe | Expose `KNOWN_RFI_L_ALL` and `KNOWN_RFI_L_SHORT` as tuples of str in those orders. | R. The singular `KNOWN_RFI_L` mentioned in the exported CLI help is absent in F. |
| R20 | probe | Expose `KNOWN_RFI_L_SHORT_M` as float `600.0`. | F. S2 discusses the online mask out to 1 km. P3 section IV.1 uses a 1000 m cut. Neither is the preset. |

### From frequencies to flags

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| F01 | public | The L-band digitiser spans 856–1712 MHz. | S1 Table 1 and P3 section IV.1. P2 reports 856 MHz around 1284 MHz. S1's nominal 900–1670 is a different range. |
| F02 | public | Use 4096 and 32768 channels as wideband reference cases. | S1 Table 2 describes coarse and fine channelisation. P2 also uses 4096. |
| F03 | probe | `known_rfi_l(telescope, freq, width)` accepts positional or named arguments, with channel centres and widths in Hz. | F cases and grids. `L_BAND_HZ` is the float pair printed there. |
| F04 | probe | Return a tuple `(every, short)` of separate NumPy bool vectors in original channel order, one element per centre. | F grid shapes, memory and reversal tests. Inputs retained their bytes. |
| F05 | probe | Accept the strings MeerKAT and MKAT ignoring case and surrounding whitespace. | F names including spaced mixed case. |
| F06 | probe | Reject other telescope values before reducing the window, with `ValueError` including the original repr and `is not MeerKAT`. | F names including bytes, None, suffixes, VLA with empty arrays. |
| F07 | probe | Use the extent from min of `freq − abs(width)/2` to max of `freq + abs(width)/2` with elementwise broadcasting. | F mixed widths, reversed negative widths, one width over two centres and the interior wide channel. |
| F08 | probe | Require the extent within **855 to 1713 MHz inclusive**, a 1 MHz margin at each end. | F equality at both ends and rejection one Hz farther. The separate `band` helper reports UHF for 855.5 MHz. Its 1000 Hz slack is unsuitable here. |
| F09 | probe | For out-of-range extents raise `ValueError` with the window in MHz, both limits formatted to one decimal and the nominal *digitised* bounds in the message. | F exact error strings. Test before rounding. |
| F10 | probe | Within each window select every centre in its closed interval, independent of channel width. | F 900, H I endpoints ±1 Hz, 10 MHz widths and duplicates. |
| F11 | probe | When an interval contains no centre but is bracketed by centres, take one immediate frequency neighbour on each side. | F 1419/1422, unsorted 1425/1416/1417/1422 and 400 sparse masks. No maximum separation observed. |
| F12 | probe | For a missed interval wholly above or below the sampled centres select nothing from it, even if the bin edges overlap it. | F 1419/1419.79 and 1422/1423. |
| F13 | probe | For tied bracketing channels take the last lower and first upper in ascending frequency order on the tested ties. | F duplicate examples `-AA-` and `-A---A`. Direct hits retain all copies. |
| F14 | probe | Combine per-window selections by union inside each tuple independently. Keep overlaps between masks. | F at 900, the singleton bracket, coarse grids and seeded differential check. R18 adds 1612 when only 1598 and 1612 are present. Adding 1600 clears 1612. Merging adjacent or nested windows before selection loses this behaviour. |
| F15 | probe | Preserve the observed NumPy errors on empty, non-broadcastable, scalar and 2D examples. | F prints exception classes, shapes and messages. The supported input is a nonempty 1D frequency vector with compatible widths. |
| F16 | probe | Preserve F's nonfinite examples as characterisation cases. | F `inf` errors, `[1000, nan]` yields `XX`, `[nan]` yields `X`, NaN width can defeat the guard. No general validation contract inferred for malformed arrays. |
| F17 | probe | `flag.known_rfi` defaults to `"none"`. `core_pipeline.known_rfi_masks(ms, preset)` returns None for that string without requiring an MS. | F resolve and off. |
| F18 | probe | Omitting the key and setting `"none"` have equal hashes for all six tested stages. Enabling `"meerkat_l"` changes just `flag`. | F configuration fixture and hashes. |
| F19 | pending probe | Confirm `known_rfi_masks(ms, "meerkat_l")` returns `(every, short, 600.0)` and verify its handling of multiple spectral windows. | Q1. The tuple is exercised directly by `tests/test_solver_flags.py` and F. The enabled MS adapter has no full MS fixture here. |
| F20 | probe | `core_pipeline.known_rfi_pass(w, rows, masks, chunk_rows, preset="meerkat_l")` accepts that three-tuple and an optional fifth label. | F stage, override. The session supplies `read(name,start,n)` and `write_flags(start,flag)`. |
| F21 | probe | Apply `every` to all selected rows including autocorrelations, for every correlation. | F row 7 and both correlation planes. Unselected rows 0 and 11 remain clear. |
| F22 | probe | Apply `short` only to selected cross-correlations with projected length `sqrt(u² + v²) < short_m` in metres. | F two UVW matrices, 360/480, negative u, 599.999/600/600.001, zero projected separation, nonfinite u/v and large or NaN w. |
| F23 | probe | OR into existing flags. Count each new row/channel/correlation cell only once. | F retains row 1's channel 3 and adds 51 then 0. |
| F24 | probe | Return a dict with `preset`, separate mask populations `channels_all` and `channels_short`, `short_m`, total selected `cells` and newly flagged `added`. | F first pass, repeated pass and empty selection. |
| F25 | probe | Require strictly increasing row IDs. | F duplicate and descending rows raise `ValueError`. Noncontiguous IDs work. |
| F26 | probe | A zero chunk size visits zero cells in the tested case. Passing None as masks fails to unpack. | F zero chunk and TypeError. Use positive chunks and skip a disabled pass. |

## Antenna geometry

The letter φ is geodetic latitude and λ is east longitude, both in radians. Use metres throughout. The conversion below generates a **candidate** for comparison. Its use of WGS 84 is explicit. The receptor sheet gives HAE but does not establish a survey epoch or datum transformation accurate to 1 mm.

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| A01 | public | Interpret Cartesian positions as geocentric XYZ in metres. | G2 specifies the terrestrial origin at Earth's system centre of mass and the metre as unit. G1 gives geocentric axes. |
| A02 | public | Use `a = 6378137`, `f = 1/298.257223563` for WGS 84. | G1's ellipsoid parameters. |
| A03 | public | For height h set `e²=f(2−f)`, `N=a/sqrt(1−e² sin²φ)` and `p=(N+h)cosφ`. The origin is `(p cosλ, p sinλ, (N(1−e²)+h)sinφ)`. | G3 equations 1 and 2 relate ellipsoidal coordinates to Cartesian position. |
| A04 | public | Rotate ENU offsets into XYZ with columns `(−sinλ,cosλ,0)`, `(−cosλ sinφ,−sinλ sinφ,cosφ)`, `(cosλ cosφ,sinλ cosφ,sinφ)`. Add the origin once. | G4 equations 3 and 4 give the three local basis vectors. |
| A05 | public | Use 30°42′39.8″ S, 21°26′38.0″ E, 1086.6 m above ellipsoid for the sheet. | S3 rows 4–9 and S1 phase-centre entry. South negates the whole sexagesimal angle. |
| A06 | public | Read S3 A18:D81 as 64 named East, North, Up offsets from that phase centre. | S3 rows 11–17 define a true-north tangent plane and metre coordinates for the azimuth axis at elevation-axis height. |
| A07 | public | Treat the stated accuracies as ±1 m at the origin and ±50 mm in relative position. | S3 rows 9 and 15. The software's 1 mm comparison cannot establish survey accuracy. |
| A08 | public | Use the nominal 13.5 m dish diameter and azimuth/elevation mount. | S1 antenna specifications distinguish the nominal and effective diameters. |
| A09 | public | Treat P1's Table 1 as a separate two-dimensional, whole-metre layout with origin 30°42′47″ S, 21°26′38″ E. | P1 caption gives positive east and north. Its M022/M023 east values are −322/−373 m, opposite the approximate ordering in S3. |
| A10 | probe | Store 64 lines in M000 through M063 order in `data/meerkat.itrf.txt`, each `X Y Z 13.5 Mnnn ALT-AZ`. | A and I compare the six fields to the export and wheel. |
| A11 | probe | Keep `python/snel/data/meerkat.itrf.txt` byte-equal to the root table. | A tests the two byte strings. I gives the current digest. |
| A12 | probe | `snel.simtruth.antenna_table()` yields `(xyz, diameter, names)` with float64 arrays (64,3) and (64,) and a list of lowercase str names. | A checks type, dimensions, name order, diameter and XYZ bytes. |
| A13 | own | Use whitespace-separated decimal XYZ, no header, annotations or blank lines. Keep the path `simtruth.ITRF` and existing packaging for source, sdist and wheel. | The Rust compile-time table readers take the first three columns. `tests/test_v3_intro.py` and `tests/test_w4_5_release.py` constrain package copies and records. |
| A14 | own | The browser tutorial must derive the same ordered 64 points from the approved table. | The public tutorial index identifies that data source. Rendering, scene logic and the BSD-3-Clause katdal helpers are outside this data unit. Keep the helpers' existing notice intact. |
| A15 | probe | Keep the separate `MEERKAT_REFERENCE` string distinct from the SARAO sheet and the catalogue. | F gives 1035.0 m. O gives 1050.0 m at different angles. A uses 1086.6 m. |
| A16 | probe | Keep the six-field comparison-array contracts for `data/{kat7,wsrt,vla-c}.itrf.txt` as printed by I. | I checks all IDs, diameters and mounts. `core/examples/clean_phase_transition.rs` consumes all four arrays. These three are comparison fixtures, outside the 64-dish API. |
| A17 | pending probe | Obtain a public survey and station mapping reproducing the 64 old positions to 1 mm. | Q2a below. A fails on 64/64 with S3. P1 lacks heights and precision. |
| A18 | pending probe | For any replacement of the other three fixtures, establish exact historical pad sets and compare by ID. | Q2b below. K1, V1 and W1 establish array properties only. |

## Observatory catalogue

The interface here belongs to `snel.cal_refant`. The one-argument `snel.measures.array_centre(positions_itrf_m)` used by pointing work is a different API. The licence and source of the independent reference data still need confirmation before redistribution.

| ID | Basis | Rule | Evidence |
|---|---|---|---|
| O01 | public | Enumerate the observatory names through `me.obslist()`. | C1 documents an array of strings from the Observatories table. A printed example list is not a version pin. |
| O02 | public | Request one position per name through `me.observatory(name)`. | C1 specifies case-insensitive names and a position record. Its ATCA example has angular m0 and m1 in radians and metric m2. O checks that example. |
| O03 | probe | Preserve `python/snel/data/casacore_observatories.json` as a UTF-8 object containing string `source` and ordered array `observatories`. | O reproduces its bytes with the provenance string below, one-space JSON indentation, LF and one terminal newline. |
| O04 | probe | Each record contains `name, refer, m0, m1, m2, units` in that order. The first two are str, three quantities are binary64 numbers, and the units list is `["rad","rad","m"]`. | O schema, ordered comparison and serialisation test. Keep precision including very small positive m2 values. |
| O05 | probe | Preserve 57 entries, 36 WGS84 and 21 ITRF. | O enumerates both groups. Preserve case, spaces, underscores and hyphens. Keep distinct names even for equal coordinates. |
| O06 | probe | `observatories()` returns a fresh dict keyed by uppercased names, each pointing to the full original record. | O verifies key order, object identity and fixture equality. |
| O07 | probe | `array_centre(telescope, positions)` looks up names case-insensitively without removing spaces. | O lowercases all names and probes a padded MeerKAT and MKAT. Neither aliases the catalogue entry. |
| O08 | probe | For a known entry return `((x,y,z), "casacore NAME (FRAME)")` with Python floats, original name and frame. It works with `positions=None`. | O verifies all 57 labels and samples both frames. |
| O09 | probe | Apply the A03 height calculation to `(lon=m0, lat=m1, alt=m2)` even for ITRF entries in this compatibility path. | O compares independent calculations for both groups. Preserve this result pending the separate frame audit. |
| O10 | probe | `wgs84_to_ecef(lon, lat, alt)` accepts radians and metres and returns a tuple of three NumPy float64 scalars for scalar input. | O origin probe and A03. |
| O11 | probe | For unknown names or None return the first antenna position as a tuple of floats with label `antenna 0 (telescope unknown)`. | O two-antenna example. Empty list raises IndexError and None positions raise TypeError on this path. |
| O12 | own | Keep the catalogue source statement and corresponding actual SHA-256 in the package data README. | `tests/test_e5_decisions.py` checks the version prefix, digest and the existing licence caveat. Never label a different source with the old provenance. |
| O13 | pending probe | Regenerate the full pinned reference via C1 and compare independently against O. | Q3 below. One documented example and wheel-to-fixture agreement do not verify the other 56 rows against the public service. |

Current `source` value, from the exported data fixture

```text
casacore-data 20250826-160001-5, me.observatory() in rang-o-casa:6.7.6.14
```

## Reproduction and captured output

Use the designated isolated 0.7.0 Python from the export root. No installs, network requests by the probes, science runs or files written. In PowerShell, these are the invocation settings. All commands below use this environment. The reference-only O mode is reserved for a different, authorised environment.

```powershell
$env:PYTHONWARNINGS = 'ignore'
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$box = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
$probe = '.\research\results\mit-spec-m27'
& $box -I -B -W ignore "$probe\flags.py"
& $box -I -B -W ignore "$probe\surveys.py"
& $box -I -B -W ignore "$probe\sites.py"
$occupation | & $box -I -B -W ignore "$probe\sarao.py" rfi
$receptors | & $box -I -B -W ignore "$probe\sarao.py" array
```

`$occupation` is the rendered S2 Table 1 from the GSM row through Globalstar inclusive, with headings and numbers in printed order. `$receptors` is S3 rows 6–8 and 17–81. Supply UTF-8, one row per line, whitespace or vertical bars between cells, no thousands separators. Row numbers are fine in S3. The measured run used these web-rendered rows with the degree sign rendered as `d`. Both probes also accept HTML tables. Synthetic HTML wrapping the same cells reproduced both tuple matches and 64 emitted records. No raw source document is bundled.

### R · Regenerated lists against the public constants

```text
Table 1 (880, 915) (925, 960) [(1565, 1585), (1217, 1237), (1375, 1387), (1166, 1186)] [(1592, 1610), (1242, 1249)] [(1616, 1626)] [(1526, 1554)]
KNOWN_RFI_L_ALL ('850~900MHz', '1658~1800MHz', '1419.8~1421.3MHz')
old type tuple lengths 3 3
equal True
KNOWN_RFI_L_SHORT ('900MHz~915MHz', '925MHz~960MHz', '1080MHz~1095MHz', '1565MHz~1585MHz', '1217MHz~1237MHz', '1375MHz~1387MHz', '1166MHz~1186MHz', '1592MHz~1610MHz', '1242MHz~1249MHz', '1191MHz~1217MHz', '1260MHz~1300MHz', '1453MHz~1490MHz', '1616MHz~1626MHz', '1526MHz~1554MHz', '1600MHz')
old type tuple lengths 15 15
equal True
```

There were no slot differences. The R01–R18 rows identify which edges are measured policy. A change to S2 is grounds for review, never an automatic change to these presets.

### F · Public mask, configuration and pass probes

The short examples use MHz for both inputs, converted to Hz at the call. `-` means clear, `A` all only, `s` short only, `X` both. Grid columns are n, offset, all count, short count, overlap count, SHA-256 of the two C-order boolean buffers concatenated all then short, unchanged input digest, and reversed-output byte comparison. Grid centres are `856e6 + (arange(n) + offset) × 856e6/n`, widths `856e6/n`. The reverse probe uses descending frequency and negative widths. The sparse comparison uses 200 independent draws without replacement within each draw, seed 30427. Those masks check the interval interpretation against the public API.

The first session uses channels `1010` and `0110` for all and short, respectively, with two correlations. Rows 1 through 10 of 12 are selected. Row 7 is an auto. Row 1 already has channels 0 and 3 set in correlation 0. The second UVW matrix labelled `edge` is in F. Its `short` line is channel 1, correlation 1 in row order.

```text
versions 0.7.0 2.5.5
L_BAND_HZ (856000000.0, 1712000000.0) short_m 600.0 float
MEERKAT_REFERENCE -30:42:39.8, 21:26:38.0, 1035.0
band slack 1000.0 band at 855.5 MHz UHF
KNOWN_RFI_L present False
'MeerKAT' (array([ True]), array([ True]))
' mkAt ' (array([ True]), array([ True]))
'meerKat' (array([ True]), array([ True]))
'MK' ValueError flag.known_rfi meerkat_l: telescope 'MK' is not MeerKAT
'KAT-7' ValueError flag.known_rfi meerkat_l: telescope 'KAT-7' is not MeerKAT
'VLA' ValueError flag.known_rfi meerkat_l: telescope 'VLA' is not MeerKAT
'MeerKAT+' ValueError flag.known_rfi meerkat_l: telescope 'MeerKAT+' is not MeerKAT
'MeerKAT Engineering' ValueError flag.known_rfi meerkat_l: telescope 'MeerKAT Engineering' is not MeerKAT
'meer-kat' ValueError flag.known_rfi meerkat_l: telescope 'meer-kat' is not MeerKAT
b'MeerKAT' ValueError flag.known_rfi meerkat_l: telescope b'MeerKAT' is not MeerKAT
None ValueError flag.known_rfi meerkat_l: telescope None is not MeerKAT
'' ValueError flag.known_rfi meerkat_l: telescope '' is not MeerKAT
ValueError flag.known_rfi meerkat_l: telescope 'VLA' is not MeerKAT
[855.5, 1712.5] 1 XX
[855.499999] -1 ValueError flag.known_rfi meerkat_l: window 855.0-856.0 MHz is not inside L band (856-1712 MHz)
[1712.500001] 1 ValueError flag.known_rfi meerkat_l: window 1712.0-1713.0 MHz is not inside L band (856-1712 MHz)
[856, 1712] [-2, 2] XX
[856, 1000] [1, -400] ValueError flag.known_rfi meerkat_l: window 800.0-1200.0 MHz is not inside L band (856-1712 MHz)
[855, 1713] 0 XX
[1000] 1 -
[900, 1000] 1 Xs
[899, 901] 10 As
[916, 924] 10 --
[1419.799999, 1419.8, 1421.3, 1421.300001] 1 -AA-
[1419, 1419.79] 10 --
[1422, 1423] 15 --
[1419, 1422] 0 AA
[1425, 1416, 1417, 1422] 1 --AA
[1419, 1419, 1422, 1422] 1 -AA-
[1418, 1421, 1418, 1421] 1 -A-A
[1419, 1422, 1419, 1419, 1422, 1419] 0 -A---A
[1584, 1611] 1 ss
[1598, 1602] 1 ss
[1598, 1612] 1 ss
[1598, 1600, 1612] 1 ss-
[900, 930] [1] Xs
[900] [1, 2] X
[900, 930] [] ValueError operands could not be broadcast together with shapes (2,) (0,)
[] [] ValueError zero-size array to reduction operation minimum which has no identity
900 1 TypeError len() of unsized object
[[900, 930]] 1 IndexError index 1 is out of bounds for axis 0 with size 1
[inf] 1 ValueError flag.known_rfi meerkat_l: window inf-inf MHz is not inside L band (856-1712 MHz)
[1000, nan] 1 XX
[nan] 1 X
[900, 1690, nan] 1 XX-
[850, 1000] nan Xs
1024 0 119 363 0 07489ccdcd3b7aa76580e6caaad0894f6e941747d289157aca84db2653d2f0fd True True
tuple ndarray (1024,) (1024,) bool bool share memory False
around 1600 MHz [889 890]
1024 0.5 120 362 0 a4e0b0dadcda5152d497769b6f400efab58bbdd649f7fb0c8d13595bf0449f7a True True
4096 0 476 1450 0 6889281fb8308f62eedd36c30d6a1357021ba01cdb3e59ced69a0261725f679a True True
4096 0.5 476 1450 0 813a46b1a1b2d8f4e194dfc8b1b4c4a6dae0ae968c89b3e76938bb075356cf63 True True
32768 0 3809 11599 0 3414113cbecb3640ddd44c04b741a0e938b1f1dcc325a6366266bea850ccd30d True True
32768 0.5 3809 11600 0 5d5aff537d6c928ebc98fadd78f590f5ca1fc47aed71f78f3387cddeb1a72d2b True True
seed 30427, 400 masks, different 0
resolve [] none
none 1d72fb6d3c493c466ef904fe32c7b6f37bc77c2485a348914058de2e6027feb7
meerkat_l 3f5c16b456d42a64a42359abcec541bc33c5fb14684ba307bd7c08a338d489c6
None 1d72fb6d3c493c466ef904fe32c7b6f37bc77c2485a348914058de2e6027feb7
stages ('flag', 'calibrate', 'apply', 'image', 'selfcal', 'line') absent == none True
changed ['flag']
off None
{'preset': 'meerkat_l', 'channels_all': 2, 'channels_short': 2, 'short_m': 600.0, 'cells': 80, 'added': 51}
corr 0 0000 1111 1110 1010 1110 1010 1110 1010 1110 1010 1110 0000
corr 1 0000 1110 1110 1010 1110 1010 1110 1010 1110 1010 1110 0000
repeat {'preset': 'meerkat_l', 'channels_all': 2, 'channels_short': 2, 'short_m': 600.0, 'cells': 80, 'added': 0}
empty {'preset': 'meerkat_l', 'channels_all': 2, 'channels_short': 2, 'short_m': 600.0, 'cells': 0, 'added': 0}
override {'preset': 'test', 'channels_all': 2, 'channels_short': 2, 'short_m': 600.0, 'cells': 16, 'added': 11}
edge {'preset': 'meerkat_l', 'channels_all': 2, 'channels_short': 2, 'short_m': 600.0, 'cells': 96, 'added': 55}
short [0 0 0 0 0 0 1 0 0 1 1 1]
zero chunk {'preset': 'meerkat_l', 'channels_all': 2, 'channels_short': 2, 'short_m': 600.0, 'cells': 0, 'added': 0}
ValueError rows must be strictly ascending
ValueError rows must be strictly ascending
TypeError cannot unpack non-iterable NoneType object
```

### I · File inventories and comparison mode

Each line gives name, count, first and last identifiers, diameter, mount, minimum and maximum 3D separations in metres and SHA-256 of the exported file. `surveys.py ARRAY compare` reads an independently identified survey on stdin, one whitespace-separated `ID X Y Z` row in geocentric metres per station. It reports every displacement, rejects missing, extra, duplicate or nonfinite positions and keeps fixture order by identifier. `emit` formats a candidate only on passing the distance limit. The KAT-7 comparison self-test used the same fixture on both sides and returned `kat7 max m 0.0`. It supplies no independent evidence for the positions.

```text
meerkat 64 M000 M063 13.5 ALT-AZ 29.281 7697.562 cbca5dbe41867fd29878302c3f79f2e8e90fa2278677a2bc7f72ce791fb9e638
kat7 7 ANT-0 ANT-6 12 ALT-AZ 24.865 181.264 74588620d20d18fb528cdd93659bbfc877b437ec68aedf6b207b48825682c24e
wsrt 14 ANT-0 ANT-13 25 EQUATORIAL 36.003 2699.841 6042f799190d11b7cec6bfa4f382426809a1321234f08baed13094661ffb5488
vla-c 27 vla-00 vla-26 25 ALT-AZ 78.043 3387.469 c9bc5d85314fc608486d77b94c3927206b5538529cff0e921503ac997b4388a7
```

### A · Public candidate and full discrepancy list

`sarao.py array --emit` prints the 64 public candidate rows for inspection. Do not install them. Without that option it compares by verified name order against `simtruth.antenna_table()`. Below, offsets are **old minus S3**, projected on the sheet's local axes. Norms are measured before formatting. The table is a difference report, never an input to generation.

```text
API ndarray (64, 3) float64 (64,) float64 list True diameters [13.5]
repo == package True xyz bytes == API True metadata True
origin [ 5109360.13332123  2006852.58604291 -3238948.12747888] within 1 mm 0 of 64
name  old minus public ENU (m)   distance (m)
m000 0.06436 -0.01368 -35.26640 35.26646
m001 0.04720 -0.02722 -35.29236 35.29241
m002 0.05384 -0.04068 -35.29402 35.29409
m003 0.05775 -0.04040 -35.27858 35.27865
m004 0.04249 -0.01813 -35.28724 35.28727
m005 0.04121 -0.03254 -35.29109 35.29113
m006 0.05953 -0.02358 -34.95588 34.95594
m007 0.02125 -0.02148 -35.29938 35.29939
m008 0.06810 -0.01809 -35.29720 35.29727
m009 0.04252 -0.03209 -35.30689 35.30693
m010 0.02999 -0.01322 -35.30525 35.30526
m011 0.03239 -0.08488 -35.30434 35.30446
m012 0.03773 -0.01776 -35.28523 35.28525
m013 0.05890 0.03932 -35.27960 35.27967
m014 0.04471 0.00035 -35.29362 35.29365
m015 0.04243 -0.03055 -35.28328 35.28332
m016 0.04553 -0.02379 -35.27828 35.27832
m017 0.01485 -0.01798 -35.27816 35.27817
m018 0.06939 -0.04959 -35.30057 35.30067
m019 0.03687 -0.02033 -35.28068 35.28070
m020 0.04570 -0.03734 -35.28183 35.28188
m021 0.03109 0.02062 -35.28830 35.28832
m022 50.69907 -142.71936 -34.14072 155.25720
m023 -50.65004 142.69098 -36.44592 155.73839
m024 0.00978 -0.04252 -35.27039 35.27042
m025 0.02954 -0.02614 -35.29363 35.29365
m026 -0.00478 -0.05270 -35.31078 35.31082
m027 0.05200 -0.00388 -35.30316 35.30320
m028 0.05353 0.01284 -35.28281 35.28286
m029 0.03520 -0.04255 -35.26787 35.26792
m030 0.03064 -0.01360 -35.28534 35.28535
m031 0.05086 -0.01675 -35.31346 35.31350
m032 0.01384 0.00283 -35.29008 35.29008
m033 0.05136 -0.02580 -35.28317 35.28321
m034 0.05276 -0.03816 -35.29110 35.29116
m035 0.04470 -0.00833 -35.29630 35.29633
m036 0.03087 -0.06581 -35.28250 35.28257
m037 0.04452 -0.03308 -35.27392 35.27396
m038 0.05139 -0.01148 -35.03001 35.03005
m039 0.04676 -0.00209 -35.31466 35.31469
m040 0.00030 -0.01374 -35.28695 35.28696
m041 0.05771 -0.02817 -35.27093 35.27099
m042 0.03686 -0.04775 -35.25992 35.25997
m043 0.03289 -0.03286 -35.27442 35.27445
m044 0.05019 -0.04054 -35.26126 35.26132
m045 0.05632 -0.05762 -35.28363 35.28372
m046 0.03639 -0.01514 -35.27517 35.27519
m047 0.06938 -0.01526 -35.08628 35.08636
m048 0.03634 -0.05631 -35.25259 35.25265
m049 0.04765 0.00179 -35.22823 35.22827
m050 0.01356 -0.03979 -35.23786 35.23788
m051 0.01340 -0.04106 -35.25922 35.25925
m052 0.07225 -0.05318 -35.24343 35.24355
m053 0.02243 -0.03464 -35.27494 35.27496
m054 0.02519 0.02203 -35.25627 35.25628
m055 0.06349 -0.02843 -35.26687 35.26693
m056 0.03398 -0.03185 -35.24525 35.24528
m057 0.01808 0.01211 -35.30218 35.30219
m058 0.05370 -0.02304 -35.30264 35.30269
m059 -0.00803 0.02133 -35.30959 35.30960
m060 0.03593 -0.02611 -35.26343 35.26346
m061 0.03203 -0.03930 -35.28606 35.28610
m062 -0.00271 0.01744 -35.23885 35.23885
m063 0.07450 -0.01194 -35.20726 35.20734
```

### O · Catalogue, reference interface and centre calculations

A slash in the printed name inventory represents a space. `sites.py --compare` reads the independent JSON on stdin and reports all changed, added and missing records plus order and canonical-byte checks. It was exercised with the existing exported JSON as a self-test only. For a new reference, verify the source string before comparing. A fresh extraction requires Q3.

```text
dict 57 keys ['name', 'refer', 'm0', 'm1', 'm2', 'units']
keys uppercase True fresh mapping True
units [('rad', 'rad', 'm')]
API fields and order equal fixture True fixture hash 975fac968a24199cbb32b4324590e278ff7c8ecfde3ea1a56be58a336437e450
API rows serialized with declared source == fixture True
ATCA matches example True
WGS84 36 ALMA ARECIBO BIMA DRAO DWL GB GBT GMRT JCMT MOST NRAO12M NRAO_GBT WSRT ATA CARMA ACA ASKAP APEX SMT ASTE MeerKAT KAT-7 LWA1 PAPER_SA PAPER_GB Effelsberg MWA32T AMI-LA MWA HERA NOEMA MUSER DSA2000 FAST EOVSA OVRO-LWA
label matches 36 max height model difference m 0.0
ITRF 21 ATCA CLRO IRAM/PDB IRAM_PDB MOPRA PKS SAO/SMA SMA VLA VLBA ATF OSF OVRO_MMA EVLA NRO LOFAR EVN e-MERLIN MERLIN2 NGVLA SUNRISE
label matches 21 max height model difference m 0.0
MEERKAT degrees and m 21.4439 -30.713199999999997 1050.0
ITRF small m2 [('VLBA', 1e-06), ('OVRO_MMA', 1188.0519), ('LOFAR', 48.88147133999999), ('EVN', 1e-06), ('NGVLA', 2126.713514), ('SUNRISE', 742.9311863)]
'meerkat' ((5109217.420823876, 2006797.675146036, -3239133.867335175), 'casacore MeerKAT (WGS84)')
'VLA' ((-3205187.552919563, -10092824.996401519, 7092165.961712116), 'casacore VLA (ITRF)')
'LOFAR' ((3826579.990824294, 461022.9987164699, 5064890.007001986), 'casacore LOFAR (ITRF)')
'EVN' ((6378137.000001, 0.0, 0.0), 'casacore EVN (ITRF)')
' MeerKAT ' ((1.0, 2.0, 3.0), 'antenna 0 (telescope unknown)')
'MKAT' ((1.0, 2.0, 3.0), 'antenna 0 (telescope unknown)')
None ((1.0, 2.0, 3.0), 'antenna 0 (telescope unknown)')
'unknown' ((1.0, 2.0, 3.0), 'antenna 0 (telescope unknown)')
IndexError list index out of range
TypeError 'NoneType' object is not subscriptable
centre types tuple float str
ecef tuple float64 (6378137.0, 0.0, 0.0)
```

The self-test returned `same canonical bytes True` and `same order True`. The fresh extraction has not run.

## Public reading and URL ledger

All successful opens and failed attempts below were on **2026-12-28 UTC**. A source key in a row incorporates that URL, date and locator. Search result snippets served only to locate public pages. No linked code, source listings, cookbook repository or issue pages were opened.

| Key | Public document and URL opened | Locator and relevance |
|---|---|---|
| S1 | SARAO, [MeerKAT specifications](https://skaafrica.atlassian.net/wiki/spaces/ESDKB/pages/277315585) | Tables 1–2, array layout and antenna specifications. The array layout links S3. |
| S2 | SARAO, [Radio Frequency Interference](https://skaafrica.atlassian.net/wiki/spaces/ESDKB/pages/305332225/Radio%2BFrequency%2BInterference%2BRFI) | Frequency occupation Table 1 and L-band discussion around Fig. 7. |
| S3 | SARAO, [MeerKAT antenna positions](https://docs.google.com/spreadsheets/d/1T6bqZBnEXMTFqMFCLs221qOvIOTSLHz_oxbI6RE4TrQ/edit?usp=sharing) | Receptor sheet, dated 22 April 2020 in row 2. Rows 6–9 and 12–81. |
| S4 | SARAO, [Using CASA](https://skaafrica.atlassian.net/wiki/spaces/ESDKB/pages/1392869377) | Cookbook landing page. The recipes link leads to a code repository, so no notebook was used. |
| P1 | Jonas, [The MeerKAT Radio Telescope](https://pos.sissa.it/277/001/pdf#page=7), MeerKAT 2016 | Table 1 and caption, historical XY check. |
| P2 | Camilo et al. (2018), [Revival of the magnetar PSR J1622−4950](https://arxiv.org/abs/1804.01933) | MeerKAT observations and RFI excision. The authors trim bandpass edges and apply a persistent-interference mask. |
| P3 | Mauch et al. (2020), [The 1.28 GHz MeerKAT DEEP2 Image](https://arxiv.org/abs/1912.06212) | Section IV.1, Fig. 7. They trim 144 channels per end to 886–1682 MHz and apply an empirical short-baseline mask. |
| G1 | [EPSG 4978, WGS 84 geocentric](https://epsg.io/4978) | Ellipsoid and axes in WKT. |
| G2 | IERS, [International Terrestrial Reference System](https://www.iers.org/iers/en/dataproducts/itrs/itrs) | Definition table for origin and scale. No telescope catalogue or coordinate epoch supplied here. |
| G3 | ESA, [Ellipsoidal and Cartesian coordinates conversion](https://gssc.esa.int/navipedia/index.php/Ellipsoidal_and_Cartesian_Coordinates_Conversion) | Forward equations 1–2 and eccentricity. |
| G4 | ESA, [Transformations between ECEF and ENU](https://gssc.esa.int/navipedia/index.php/Transformations_between_ECEF_and_ENU_coordinates) | Matrix 3 and unit vectors 4. |
| C1 | [CASAdocs measures public API](https://casadocs.readthedocs.io/en/latest/api/tt/casatools.measures.html) | `observatory`, `obslist` and `position` descriptions and the ATCA example. The page's list is illustrative. |
| K1 | Foley et al., [KAT-7 system paper](https://arxiv.org/pdf/1606.02929#page=4) | Figure 2 and specification tables give seven 12 m alt-az dishes, a layout plot with 10 m grid and a 26–185 m baseline range. I measures 24.865–181.264 m in the fixture. |
| W1 | ASTRON, [WSRT-APERTIF](https://www.astron.nl/telescopes/wsrt-apertif/) | Fourteen steerable 25 m dishes. No station-epoch mapping inferred. |
| V1 | NRAO, [An Overview of the VLA](https://science.nrao.edu/facilities/vla/docs/manuals/oss2016A/intro/overview) | Describes a 27-element relocatable array and four configurations including C. |

Unsuccessful opens, retained for the audit only

- [Cookbook title URL](https://skaafrica.atlassian.net/wiki/spaces/ESDKB/pages/1392869377/MeerKAT%2BCookbook). S4 worked by page number.
- [Mauch PDF](https://arxiv.org/pdf/1912.06212). The article text was accessible via P3.
- [NGA WGS 84](https://earth-info.nga.mil/index.php?dir=wgs84&action=wgs84). Used G1.
- [SARAO KAT-7](https://www.sarao.ac.za/science/kat-7/) and [ASTRON WSRT history](https://www.astron.nl/telescopes/history-of-wsrt/). Used K1 and W1.

### Local reading ledger

Paths are relative to the supplied export. Local material is used for public call shapes, packaging, fixtures and test contracts only. No removed implementation was available. Here are the documents and data consulted, including partial reads and relevant matching lines.

- `AGENTS.md`, the supplied #304 brief, `research/README.md` and `research/STATE.md` (opening sections).
- `docs/{index,licence,cli,limits,casa-users}.md`, `docs/howto/flag.md`, `docs/learn/index.md` and `docs/tutorials/{index,galactic-centre}.md` (public usage, links and data credits). The tutorial index description of the browser demo was set aside at the public description. Only its named data source is used.
- `data/README.md`, `data/{meerkat,kat7,wsrt,vla-c}.itrf.txt`, `python/snel/data/{README.md,meerkat.itrf.txt,casacore_observatories.json}`, `pyproject.toml`.
- `tests/data/output-hashes/a1-small.json`, `tests/data/run-060/config.yaml` (opening only). Directory inventories under `tests/data` found table fragments and an MSv4 zip, no complete MSv2 with a SPECTRAL_WINDOW directory.
- `python/snel/{simtruth,simtruth_ms,measures,line_regrid,pointing_selfcal,ingest,beams,mosaic,sdp_cal,msv4,core_flag,core_policy,core_cli,check,report,strategies,f5net}.py`. The data consumers here are `simtruth.antenna_table` and the associated simulation package. Ingest and beam imports concern retained helpers. Report reads `summary["known_rfi"]` if present.
- `core/src/gemclean/sim.rs`, `core/examples/{gemclean_sim,clean_theory,clean_major_cycles,clean_implicit,clean_phase_transition}.rs`, `core/benches/fft_layout/build.rs`, `core/src/{sumthreshold,predict}.rs` (matches only for unrelated credits).
- `examples/{simulate_df5_field,gemclean_bench_simulate,check_meerkat_loader,fetch_meerkat_mvf,b1_pointing_selfcal,b1_identifiability,check_e0}.py`, `examples/gc-mosaic/gc_mosaic.py`, `tools/beam_compact_measure.py`. Name and API matches also surfaced in `tools/oracles/{e0/observatories,casa/listobs}.py`. No external tool was run.
- Main test excerpts in `tests/test_{solver_flags,known_rfi_uhf_182,known_rfi_s_183,mk1_meerkat,e5_decisions,v3_intro,w4_5_release}.py`. Other matching test paths under `tests/`, all with prefix `test_` and suffix `.py`, were `b1_identifiability`, `cal_pol`, `spdx_headers`, `sdp_cal_395`, `ingest_262`, `ingest_products_194`, `ingest_sdpcal_589`, `f6_export`, `agent_bench`, `hidden_read_errors_671`, `listobs_590`, `v8a_listobs`, `mcp_msv4`, `mcp_server`, `calgain_caltable_586`, `applycal_585`, `applycal_caltable_speed`, `w2_commands`, `gemclean_fits_header`, `msv4_convert_583`, `licence_register` (path-name match in a test only), `refant_quality_96` and `selfcal_args_593`.

## Acceptance and follow-up

| ID | Basis | Gate | Evidence required |
|---|---|---|---|
| T01 | own | Regenerate both R lists independently of the replacement, compare by index to 0.7.0, and run F on both versions. | Report every insertion, deletion, spelling, order and mask-byte difference with a reason. The six measured F grids and sparse cases are minimum coverage. |
| T02 | own | Require `norm(new_xyz − old_xyz) ≤ 0.001 m` per ID in the same frame. | Check every antenna, the two shipped copies and derived browser data. For the catalogue check every name, frame, units, number, order, label and derived centre. Report component deltas and norms. A passing mean or relative baseline check cannot replace this test. |
| T03 | own | Retain byte-identical defaults. | Compare actual flag-stage outputs separately from configuration hashes, and verify simulation outputs where positions feed defaults. Stop on a change. Only an explicit owner decision can authorise a rebaseline, with old and new hashes, affected fixtures, causes and reasons in a dated note. |
| T04 | pending probe | Verify actual default and enabled flagging stage outputs against the reference on the fixtures. | Q4. F covers the configuration and an in-memory pass. Full output comparison awaits an implementation and coordinator run. |

The following are **recorded fixture values**, not measurements in this session. `tests/data/output-hashes/a1-small.json` has these same `hashes.flag` entries under `linux-x86_64-glibc2.39` and `win32-amd64-ucrt10.0.26100`.

```text
ms:FLAG     e0739c5e1528a19584afa9bf625599920357b4d016476b8d1d574e4293a249b6
ms:FLAG_ROW 2d6172bc0c6749a4f62b87a419d7664a45dd6d7d81e898ac76215c8965688492
```

### For a later fix

- **Array provenance.** The vertical component is usually around −35.3 m. The two large opposite horizontal offsets at M022 and M023 agree in direction with a different label ordering between P1 and S3. The historical survey, epoch, height datum and cause are unknown. A fitted translation, a name swap or applying the residuals from A would not supply independent evidence. Do not change these defaults.
- **Site frames.** On VLA the catalogue's metric value is about 6.37 million metres and O yields an implausible Earth-fixed position when it is treated as altitude. Some other ITRF entries have very small values. O shows exactly which calculation gives today's centres. A separate review should establish each entry's meaning before proposing a correction. Keep O09 for compatibility.
- **Mask safety and documentation.** F shows that nonfinite inputs can bypass the extent check. A zero chunk can silently visit no cells. R03 also removes H I in science fields. Keep the preset opt-in. Suggested post-release CLI wording is “For MeerKAT L band, see `snel.meerkat.KNOWN_RFI_L_ALL` and `KNOWN_RFI_L_SHORT`. Short ranges apply only to cross-correlations below 600 m in projected baseline length.” The reason for the particular historical cuts is unknown.

### For the coordinator

- **Q1 · glacier, when authorised.** On a named, complete, read-only L-band MS, compare the enabled `known_rfi_masks` result to `known_rfi_l` on its measured telescope, channel centres and widths. Record shapes, tuple order, threshold and mask bytes. Repeat for a second spectral window, wrong telescope and out-of-band fixture, capturing exception type and message only. The available standalone tables do not resolve this adapter contract.
- **Q2a · source required.** Locate an independently published historical MeerKAT survey with identifiers, reference point, datum and epoch. Re-run I in comparison mode against A's old fixture, after an independently justified transformation if necessary. No permissible source tested here meets the gate.
- **Q2b · source required if those comparison arrays move.** Supply documented KAT-7 station IDs, the particular WSRT movable-dish setting and VLA C pad assignment. Use I for each. Do not infer millimetres from a schematic.
- **Q3 · glacier, separate authority required.** Run `sites.py --reference` only against the declared 6.7.6.14 image with data version 20250826-160001-5 independently confirmed. This mode calls C1 and emits candidate JSON. Pipe its JSON to `sites.py --compare` under the isolated wheel. Preserve all differences, including failures to resolve names, and the data release and reuse terms. No external observatory tool was invoked here.
- **Q4 · coordinator after implementation.** Exercise `tests/test_solver_flags.py`, the UHF/S regression files, `test_v3_intro.py`, `test_e5_decisions.py` and packaging assertions with the replacement. Run the standard output-hash gate and a paired enabled L-band fixture on the same input and settings as 0.7.0. Record both receipts and any authorised rebaseline. No data job, pytest, build or CI ran for this spec. The authorised Python lacks pytest.

## Amendments from review 5 (2026-12-29), binding

Copied from the fifth clean-room review as written. Where it says "paste", the text below is the rule; it wins over the rows above.

`flags.py` gives exactly the recorded output on Linux. The six grids and 400 random masks are enough for the flagging rules, and R01 to R18 are honest about which edges are published and which are only measured.

**F19 (Q1) settled** on small measurement sets I made. Paste:

- "`known_rfi_masks(ms, 'meerkat_l')` takes a Path and returns `(every, short, 600.0)`, equal to `known_rfi_l` on the set's channels, also with reversed channels."
- "More than one spectral window raises StageFailed `flag.known_rfi: one spectral window only`. If the windows differ in number of channels, 0.7.0 raises an OSError from the reader first. The new code may give the first message in both cases."
- "Zero or several telescopes raise StageFailed `flag.known_rfi: several telescopes [...]`. Another telescope or band raises StageFailed with the text in F06 and F09."

**O13 (Q3) settled.** The public `python-casacore` 3.8.1 wheel brings the catalogue with it. `measures().observatory(name)` gives all 57 entries **with identical numbers, frames, names and order**. It has two more, SKA-MID and SKA-LOW. Paste: "Generate the file from this public call and record the wheel version in `source`. Leave the two new names out, so that results stay the same, and list them for later."

Reuse terms: Debian's package `casacore-data-observatories` states CC0-1.0 for its files, with the packager as the copyright holder. That is a good sign, but it is the packager's statement, not one by the casacore authors. Record it in the data README in place of "licence was not checked".

**A17 (Q2a), antenna positions: open, but there is a direct source.** The spec tried only published tables. The telescope writes its own antenna positions into every measurement set. Paste:

"Read `ANTENNA::NAME`, `POSITION` and `DISH_DIAMETER` from a MeerKAT measurement set on nash that has all 64 dishes, or from several sets together. Compare by name with the old table. If all are within 1 mm, generate the table from that and record the observation. If not, report the differences and stop for the owner."

What the difference with SARAO's sheet means, from the numbers in the spec:

- Nearly all of the 35 m is one shift that all dishes share. A shared shift does not change any baseline.
- After removing it, 62 dishes agree to 0.07 m rms. The largest is 0.33 m, for M006.
- M022 and M023 are swapped between the sheet and our table. With the names exchanged, the average of the pair fits to about 2 cm. The 2016 paper has the same order as our table. The measurement set will show which one is right.

If the measurement sets do not match the old table to 1 mm, the owner has to choose: take the new positions and accept slightly different simulated data, or keep the old table under its old licence. Simulations are the main user of this table.

**A18 (Q2b), KAT-7, WSRT and VLA:** they are used by one example and are not in the package. I would not search for the historical pads. Ask the owner whether that example may use generated layouts instead. Until then they keep the unit from being fully MIT in the repository, not in the wheel.

**T04 (Q4)** belongs to the finished code.

Before code, the RFI and flagging rows, O01 to O12 and the reader need nothing more.
