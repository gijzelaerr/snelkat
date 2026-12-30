# #752 dish table, provenance (2026-12-30)

dishes-1752217944.csv: the 64 MeerKAT dish positions (ITRF, m) and diameters as read, read-only, from the ANTENNA
subtable of block 1752217944 (all 64 rows real: unique names m000..m063, all at Earth radius; FLAG_ROW was read separately with TaQL and is 0 in every row, `research/background-228.md`),
by script/dish_table.py (sha256 in the provenance JSONs), python-casacore 3.8.1.

Cross-check (provenance-subset.json, --allow-subset): blocks 1680455600, 1747682474, 1726220298 and 1752418159
(57, 58, 60, 63 dishes) list every dish 2-4 times (3-5 with the source block) with a maximum position difference of 0.0 m.

Reading: identical to the bit across blocks, so every block most likely copies one SARAO array catalogue.
This shows the table is what MeerKAT data carries; it does not show the positions were measured independently.
