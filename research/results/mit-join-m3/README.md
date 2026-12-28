# M3 joined to the real code: first gate run (2026-12-28, glacier)

Wiring only. `core/src/ms_schema.rs` was replaced by `mit/m3/src/ms_schema.rs` from `codex/mit-m3-code` at 97701c185, unchanged; its imports already name the real `aipsio::tp` and `ms_create` items, so nothing else was edited. The core builds (Rust 1.99.1). `cargo test --release --lib ms_`: 35 passed, 0 failed.

The spec's probe `research/results/mit-spec-m3/snel_probe.py` was run on the joined build (`snel-output-join.jsonl`) and on the 0.7.0 wheel, with a copy that keeps its tables. All tables of both runs were read with python-casacore 3.8.1 (`hdr.py`, output `hdr.json`): table info, column names and order, column comments, keywords.

## Failures, described by what is observed (for the writer of the next round)

1. **Calibration MAIN has two parameter columns.** The joined `CT_MAIN` description holds both `CPARAM` and `FPARAM`. The real calibration constructor adds the one parameter column the table type needs (`CPARAM` for complex types, `FPARAM` for float types) itself. Result: every float-parameter table (`raw-k`, `raw-g-float`, `linked-k`) fails at creation with `OSError: column FPARAM is given twice`; every complex table (`raw-g`, `linked-g` and the others) gets an extra `FPARAM` column after `CPARAM`, which 0.7.0 does not have. 0.7.0's calibration MAIN columns, in order, for G Jones: TIME, FIELD_ID, SPECTRAL_WINDOW_ID, ANTENNA1, ANTENNA2, INTERVAL, SCAN_NUMBER, OBSERVATION_ID, CPARAM, PARAMERR, FLAG, SNR, WEIGHT.
2. **Table header name.** In the description header in `table.dat`, 0.7.0 writes an empty name for the Measurement Set and every child table; the joined build writes the template's name (`MAIN`, `ANTENNA`, ...). For calibration MAIN 0.7.0 writes the calibration type (`G Jones`), the version and the comment `New calibration table`; the joined build writes `G Jones` and no comment. (Code review 1, P2 point 1.)
3. **Column comments are blank** in all 110 compared tables, where 0.7.0 has them. The plan allows this (code review 1, P2 point 2); not a gate failure.

Everything else compared is the same in all 110 tables that both builds made: table info, column names, order and types, and keyword names. The rules that were not testable standalone stay open until the next join passes.

## Second join: round 2 (2026-12-28, glacier)

`core/src/ms_schema.rs` was replaced by `mit/m3/src/ms_schema.rs` from `codex/mit-m3-code` at e85910c39, unchanged, with nothing else edited. `cargo test --release --lib ms_`: 35 passed, 0 failed. The probe was run again on the joined build (`snel-output-join2.jsonl`) and its tables were read with python-casacore 3.8.1 (`hdr2.json`), against the same 0.7.0 tables as before.

What is observed:

1. **Calibration MAIN has no parameter column.** Round 2's `CT_MAIN` holds no `CPARAM` or `FPARAM`, and the real constructor does not add one. It expects `CPARAM` in the description, and for a float-parameter type it puts `FPARAM` in its place. Result: every complex table (`raw-g`, `raw-b`, `raw-custom`, `linked-g`, and one more; 5 tables) lacks `CPARAM` between `OBSERVATION_ID` and `PARAMERR`. Every float-parameter table (`raw-k`, `raw-g-float`, `linked-k`) fails at creation with `ValueError: CPARAM missing from the schema`. Round 1 held both columns. The behaviour 0.7.0 gives comes from `CPARAM` alone at that place. The round 2 brief said "no parameter column". That was the glacier coordinator's reading of round 1's failure, and it was wrong.
2. **Header names now match 0.7.0** in all 110 tables. The Measurement Set and its child tables are empty. Calibration MAIN holds the type, `1.0` and `New calibration table`.
3. Column comments are still blank, which is allowed.

All other compared fields are equal in the 110 tables both builds made: table info, column names, order and types outside calibration MAIN, and keyword names. The other 27 failed cases fail in both builds, with the same refusal.
