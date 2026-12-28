# Clean-room audit of the M6 spec runs (glacier, 2026-12-28)

- `mitm6s` (round 1) and `mitm6s2` (round 2): briefs, logs (`*.log.gz`, UTF-8) and audit results (`*-audit.json`).
- Round 1 had 17 pattern hits. All were cleared by hand: they are reads of `tests/test_core_weights.py` (a test file in
  the clean folder, whose name contains the GPL file's name) and of our own MIT scripts in
  `research/results/g4-masks-scripts/`. Round 2 had none.
- **One installed source line was seen.** In round 1 a NumPy RuntimeWarning (divide by zero) printed line 36 of the
  installed 0.7.0 file `snel/core_weights.py` (black box, `D:\rang\tmp\m4-design\bbox`). That line divides the speed
  of light by the frequency in long double and casts the result to f64. The writer said so, stopped, and hid
  warnings from then on (log lines 3168 and 3336).
- The rule that touches it is **A05** (wavelength as c/ν with long-double division, then f64). A05 names the test
  `test_wavelengths_round_long_double_division` in `tests/test_core_weights.py` (in the clean folder) as its source.
  Review 3 found the same rule independently on Linux: long-double division matches the wheel on 4,097 of 4,097
  frequencies, plain f64 division on 4,094. So A05 has two sources that don't depend on the line that was seen.
