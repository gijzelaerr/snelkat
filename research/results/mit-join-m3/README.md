# M3 joined to the real code: first gate run (2026-12-28, glacier)

Wiring only. `core/src/ms_schema.rs` was replaced by `mit/m3/src/ms_schema.rs` from `codex/mit-m3-code` at 97701c185, unchanged; its imports already name the real `aipsio::tp` and `ms_create` items, so nothing else was edited. The core builds (Rust 1.99.1). `cargo test --release --lib ms_`: 35 passed, 0 failed.

The spec's probe `research/results/mit-spec-m3/snel_probe.py` was run on the joined build (`snel-output-join.jsonl`) and on the 0.7.0 wheel, with a copy that keeps its tables. All tables of both runs were read with python-casacore 3.8.1 (`hdr.py`, output `hdr.json`): table info, column names and order, column comments, keywords.

## Failures, described by what is observed (for the writer of the next round)

1. **Calibration MAIN has two parameter columns.** The joined `CT_MAIN` description holds both `CPARAM` and `FPARAM`. The real calibration constructor adds the one parameter column the table type needs (`CPARAM` for complex types, `FPARAM` for float types) itself. Result: every float-parameter table (`raw-k`, `raw-g-float`, `linked-k`) fails at creation with `OSError: column FPARAM is given twice`; every complex table (`raw-g`, `linked-g` and the others) gets an extra `FPARAM` column after `CPARAM`, which 0.7.0 does not have. 0.7.0's calibration MAIN columns, in order, for G Jones: TIME, FIELD_ID, SPECTRAL_WINDOW_ID, ANTENNA1, ANTENNA2, INTERVAL, SCAN_NUMBER, OBSERVATION_ID, CPARAM, PARAMERR, FLAG, SNR, WEIGHT.
2. **Table header name.** In the description header in `table.dat`, 0.7.0 writes an empty name for the Measurement Set and every child table; the joined build writes the template's name (`MAIN`, `ANTENNA`, ...). For calibration MAIN 0.7.0 writes the calibration type (`G Jones`), the version and the comment `New calibration table`; the joined build writes `G Jones` and no comment. (Code review 1, P2 point 1.)
3. **Column comments are blank** in all 110 compared tables, where 0.7.0 has them. The plan allows this (code review 1, P2 point 2); not a gate failure.

Everything else compared is the same in all 110 tables that both builds made: table info, column names, order and types, and keyword names. The rules that were not testable standalone stay open until the next join passes.
