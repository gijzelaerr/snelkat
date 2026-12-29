# SPDX-License-Identifier: MIT

# M3 standalone schema, round 3

Issue #257 concerns the provenance of the schema implementation. The supplied
main export still declares the module and calls the constructors. Its
[declarations](../../research/results/mit-decl-m3/README.md) identify main
`864b3b1aa`. This export has no Git history. The [frozen M3 specification](../../research/mit-spec-m3.md)
including review 3 supplies the schema. Its captured baseline is snelkat 0.7.0.

## Files and scope

- [src/ms_schema.rs](src/ms_schema.rs) is the replacement. It uses the declared
  `aipsio::tp` and `ms_create` items. The 141 template columns in B040–B176 and
  B178–B181 come from the Markdown blocks. The keyword records
  follow review 3. There is no runtime dependency on probes or Markdown.
- `src/lib.rs` and `stub/` supply the standalone build. The stub contains the
  required declarations, type codes from B035 and small doubles for lookup,
  keyword construction and the neighbouring constructors' constants.
- `tests/schema.rs` checks the compiled statics directly against the spec.
  `tests/support/mod.rs` names all 15 symbols independently of their contents.
  `examples/catalog.rs` exports typed records for replay and times the
  ordered name, type and array triples.
- `tests/doubles.py` models only the missing neighbours used by the probes,
  including dispatch, row counts, manager reassignment and link assembly.
  `tests/probes.py` runs the supplied S driver and additional public calls.
  `tests/test_replay.py` compares both probe views and checks the ledger.
- [RULES.md](RULES.md) accounts for each rule. [HOURS.md](HOURS.md) records wall time.

## Reproduction

From `mit/m3` in this export, in PowerShell, with the approved interpreter
available for the live comparison, run

```powershell
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:RUST_TEST_THREADS = '4'
$env:CARGO_TARGET_DIR = Join-Path (Get-Location) 'target'
$env:CARGO_NET_OFFLINE = 'true'
$env:PYTHONWARNINGS = 'ignore'
$env:M3_BASELINE = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
cargo test --workspace --offline
cargo clippy --workspace --all-targets --offline -- -D warnings
rustfmt --edition 2024 --check src/lib.rs src/ms_schema.rs stub/src/lib.rs examples/catalog.rs tests/schema.rs tests/support/mod.rs
ruff check --no-cache tests/doubles.py tests/probes.py tests/test_replay.py
ruff format --check --no-cache tests/doubles.py tests/probes.py tests/test_replay.py
python -I -B -W ignore -m unittest discover -s tests -p test_replay.py -v
```

Without `M3_BASELINE` only the live test skips. With it, the harness calls
`tests/probes.py` with `-I -B -W ignore`, checks the baseline version, restricts
temporary tables to a new directory under `target/` and cleans them up.
It invokes the supplied `snel_probe.run` directly. The saved hold handshake
and readiness signal are excluded from the comparison. There is no solve,
observation input, random draw or external reader launch.

## Round 3 on glacier, 2026-12-28

The [second join](../../research/results/mit-join-m3-report.md) showed why
round 2 lost the complex parameter and rejected float tables. Its double
inserted a parameter unconditionally. The constructor expects `CPARAM` in
the template and replaces it only for float solutions. Round 3 restores the
complex array at slot 9 and keeps the round 2 descriptor headers.

The Rust regression failed on both the round 2 omission and a temporary
template with both parameters. The Python test also caught the old double
accepting a float request without `CPARAM`. After the fix, 7 Rust tests and
11 unittest cases passed, including the live 0.7.0 replay. Pytest was
unavailable. Clippy with warnings denied, rustfmt and both Ruff checks passed.
The double and the live baseline matched the saved 118 table paths, 36 closes
and 27 rejections. The five complex and three float MAIN cases matched all
13 ordered column triples, including G Jones with both parameter types.

## Round 2 on glacier, 2026-12-28

The [first join](../../research/results/mit-join-m3-report.md) exposed two
incorrect assumptions. Round 1 included both parameter columns in `CT_MAIN`
and the double filtered one out. The joined build gave duplicate FPARAM errors
for float solutions and an extra FPARAM for complex solutions. Round 2
incorrectly attributed these failures to unconditional insertion by the
constructor. Round 1 also used lookup labels as descriptor names
and omitted the calibration version and comment.

Both new Rust regression tests failed on the round 1 template. After the
fix, all 7 Rust tests and all 10 unittest cases passed. Clippy with warnings
denied, rustfmt and both Ruff checks passed. Pytest was unavailable.
The replay matched the 118 saved table paths, 36 closes and 27 rejections
with both the double and a fresh 0.7.0 run. All eight calibration MAIN
projections have 13 columns, including just one parameter at slot 9.
The header test uses [review 1](../../research/results/mit-code-review-m3.md)
and the saved info subtype for the expected name. It checks the projected
headers in memory. Optional column comments remain blank.

## Round 1 on glacier, 2026-12-28

Clean rebuild with Rust 1.99.1. Five Rust tests and eight Python tests passed.
Clippy with warnings denied, rustfmt and both Ruff checks passed. Pytest was
unavailable in the local Python 3.14.11 environment. The replay tests use
standard-library unittest. An initial test parser picked up prose in B004.
Restricting it to the numbered column blocks and checking the headings and
row counts fixed the parser. No schema value changed to make a check pass.

Both [saved JSONL files](../../research/results/mit-spec-m3/) passed the spec's
SHA-256 checks. In the final run the S driver matched 36 closes, 27 rejections
with exact exception types and messages, 118 relative paths and row counts,
and 22 distinct ordered column lists on both the in-memory catalogue and the
fresh 0.7.0 baseline. The additional calls agreed on conflicting DATA columns,
three-row calibration ANTENNA, isolated empty strings, default MS calls and
the one-column SOURCE addition. The short calibration call on 0.7.0 returned
the linked G column list.

The C driver's `read_table` ran on in-memory projections. The 118 matched
saved schemas include manager, rank, shape, option, length, units, metadata
and special-record checks after alias expansion. Links are compared relative
to their parent. The comparator retains array data and shape, normalizes the
CASA display of string and unsigned arrays and checks the stored input variants
separately in Rust. CASA's sorted keys cannot establish order. Direct order
tests use review 3. For the 46 independent CASA records the checks cover 39
shared child schemas, three calibration MAIN column lists, the base name sets
in the two SOURCE tables and both simulator MAIN name lists. No fresh CASA
process or replacement disk file was involved.

### Indicative wall times

Glacier, Windows, 16 logical processors, four Cargo jobs, four Rayon threads,
serial probes. Timings use the final clean run. The 15 inputs are the successful
standalone MS requests in S3–48 including both MAIN aliases. The test requires
the same ordered triples before reporting agreement.

| Boundary | Seven samples in µs per batch of 15 | Median |
| --- | --- | ---: |
| Release Rust lookup and owned triples, 1,000 batches per sample | 5.6089, 4.9488, 4.7650, 4.7698, 4.7666, 4.7420, 4.7125 | 4.7666 µs |
| 0.7.0 public ms_describe, one batch per sample on the corresponding S tables | 917.0, 774.4, 758.0, 750.3, 787.9, 742.8, 740.4 | 758.0 µs |

One full S driver pass took 1.8029 ms with preloaded Rust data and Python
doubles and 909.3067 ms with 0.7.0. Earlier live passes took 994.5457,
934.1873 and 639.1738 ms. These measurements have different boundaries.
The public side includes bindings and disk access, and only the public writer
creates real tables. There is no public schema-only timer and no speed claim.

## For the coordinator

- **O10, O16, O17.** MS MAIN and every child have empty descriptor headers.
  The calibration constructor supplies the runtime VisCal name. It must carry
  `CT_MAIN.version` (`1.0`) and `CT_MAIN.comment` (`New calibration table`)
  into the descriptor. Verify these fields on disk after joining.
- **B002, B023–B025.** The complete MS builder appends DEFAULT_SUBTABLES in
  amended order after MS_VERSION. The calibration builder fills the five
  ordered string slots before the links. Verify that it keeps CPARAM for
  complex solutions and replaces it with FPARAM for float solutions between
  OBSERVATION_ID and PARAMERR in the 13-column template.
- Run O15–O19 with the joined writers and actual readers, then the independent
  O21 default checks. No on-disk identity, scientific result or release decision
  follows from this run. The session wrote only under `mit/m3/` and made no commit.
