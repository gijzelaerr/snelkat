# Paired big- and little-endian tables (M2 spec, review 2 item M2-R2)

Written on glacier, 2026-12-28, by python-casacore 3.8.1 in the container `rang-ms-reader:local` (a black box: only its public `casacore.tables` calls were used), with `make_endian.py tables`.

Three managers (StandardStMan, IncrementalStMan, TiledColumnStMan), each written twice. Within a pair only the `endian=` option of `table()` differs ("big", "little"). Each table has 5 rows. Columns I (int32[4]), F (float32[4], one subnormal), D (float64[4], -0.0 and the smallest subnormal), C (complex64[4]) and S (int32 scalar), with the values given in `make_endian.py` (`row_vals`, S = 0x11223344 + row).

`tables/manifest.json` records, per table:
- the writer's readback (all True);
- the data manager types;
- where the asymmetric word 0x01020304 (row 0, I[0]) occurs as big-endian and as little-endian bytes in each file: in every big table it occurs once big-endian, and in every little table once little-endian (table.f0i, or table.f0_TSM0 for the tiled manager). So the writer honoured the option;
- the first 48 bytes of table.dat in hex.
