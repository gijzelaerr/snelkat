# M12 joined to the real code (2026-12-28, glacier)

Wiring only. `core/src/cal/reference.rs` is replaced by `mit/m12/src/cal/reference.rs` from `codex/mit-m12-code` at d4783fdd2, unchanged. Nothing else is edited. The branch also merges `codex/104-table-hashes` (ae9ffa6ee), so that the #104 table-hash gate runs on the join. Code review round 2: ready to join, and clear on similarity.

- `cargo test --release --lib cal::` (core): 116 passed, 0 failed, 2 ignored.
- pytest, glacier Windows, 8 workers, RAYON_NUM_THREADS=4:
  - `test_gain_hash_gate.py` (the #104 table hashes), `test_cal_gain.py`, `test_cal_bandpass.py` and `test_cal_apply.py`: 50 passed.
  - All of `test_cal*`, `test_c2*`, `test_c4*`, `test_gain*` and `test_selfcal*`: 410 passed, 7 skipped.
- Owed: the CASA 4e-6 product gate and the Linux replay from the code review's pending list, and the timing on nash ("nash owed"). No speed claim.
