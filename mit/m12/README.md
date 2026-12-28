# SPDX-License-Identifier: MIT
# M12 · issue #275 · 2026-12-28

**[Round 2 results and current rule table](RULES.md)** cover both binding
amendments. The build commands below are current. The original W17 question,
counts and timings below record round 1. Code review 1 resolved W17 and
identified a gap in the original W7 cases.

The main export still has both MIT callers. The licence boundary requires a
new implementation. The compatibility target is the supplied 0.7.0 wheel.
This is a standalone candidate for the glacier session. No branch, commit,
integration or science change was made here.

## Files and inputs

- [src/cal/reference.rs](src/cal/reference.rs) contains the replacement. It
  uses the same crate paths and argument order as the MIT bridge. It stores
  distinct neighbours in symmetric bitsets, peels low-degree vertices and
  reuses the graph storage at the next time bin. Referencing saves the last
  successful slot and forms all divisors before overwriting any input gains
  at the current slot. Positions must be finite.
- [src/lib.rs](src/lib.rs) and [stub](stub/src/lib.rs) provide the standalone
  module tree and minimal types. The stub uses a two-f32 test double for
  Complex32. [src/probe.rs](src/probe.rs) is an opt-in test adapter for flat
  arrays. Only the reference module belongs in the real core.
- [tests/contract.rs](tests/contract.rs) runs without the wheel.
  [replay.py](replay.py) compares the release library with public wheel calls.
  No new production Python entry point is required.
- Contract and fixtures come from [the frozen specification](../../research/mit-spec-m12.md)
  including both amendments and [the supplied probes](../../research/results/mit-spec-m12/).
  Interface evidence comes from the export's `core/py/src/cal_gain.rs`,
  `core/src/cal/mod.rs` and type declarations in `core/src/{solve,fused,jones}.rs`.
  The additional controlled solve settings come from the MIT tests
  `tests/test_cal_gain.py` and `tests/test_cal_bandpass.py`.

## Round 1 W17 question (resolved)

The original W17 required both hands even when the second hand was absent
throughout the window. This disagreed with review 3's same-platform random
equality requirement. Code review 1 confirmed the measured wheel behavior
already implemented in round 1. The reason for the asymmetry is unknown.

With H=2, A=2, C=1, references [0], a single slot with mask `0101`
(antenna then hand, 1 bad) returns ID 0 in both modes. With masks
`0101/0000` it returns −1,0. With `0000/0101` it returns 0,−1. A single
`1010` returns −1. A wholly missing hand 0 still prevents selection.
Rotation covers both hands even when hand 1 is wholly flagged.

- The literal two-hand predicate failed random window 35 (zero based, seed
  120275, strict, shape 9×1×2×1, IDs [0,0]). At t=3 the wheel picked 0 and
  that predicate returned −1. The second hand had no usable sample anywhere.
- `hand_sweep` runs two times, two antennas and both modes. It exhausts
  one-channel masks. For two channels it pairs every pattern on one hand
  with zero or one good cell on the other and exchanges the roles. The
  9,728 calls include repeats. The literal predicate differed on 534.
  All 562 calls with hand 1 entirely absent gave the same wheel IDs as
  their single-hand counterparts. The window-wide predicate matched all
  9,728 calls including gain bytes and flags. The original W17 probes pass.

## Reproduction on glacier

Run in `mit/m12` with the supplied Windows export. All Cargo commands use
the local workspace. The ignored target directory is the only build output.
Build the test adapter as a separate example before replaying the probes.

```powershell
$env:CARGO_BUILD_JOBS = '4'
$env:RAYON_NUM_THREADS = '4'
$env:RUST_TEST_THREADS = '4'
$env:CARGO_TARGET_DIR = Join-Path (Get-Location) 'target'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:PYTHONWARNINGS = 'ignore'
$bbox = 'D:\rang\tmp\m4-design\bbox\Scripts\python.exe'
cargo fmt --all --check
cargo clippy --offline --locked --workspace --all-targets --all-features -- -D warnings
cargo test --offline --locked --workspace
cargo test --offline --locked --workspace --release --all-features
cargo build --offline --locked --release --features probe --example probe
ruff check --no-cache .\replay.py
ruff format --check --no-cache .\replay.py
& $bbox -I -B -W ignore .\replay.py
& $bbox -I -B -W ignore .\replay.py --time
```

## Round 1 probe results

Windows, rustc and Cargo 1.99.1, inherited x86-64-v3 settings, Python
3.12.12, NumPy 2.5.5, Ruff 0.16.8. Debug and release each passed all 11
Rust tests. Formatting, Clippy and Ruff passed. Early lint failures on
pair slicing in the adapter and the Python driver were corrected.

L, R and Q denote `limits.py`, `reference.py` and `solve.py`. All 48, 149
and 116 lines respectively matched fresh wheel stdout and the corresponding
`*-output-glacier-windows.txt` after splitting lines. The driver substitutes
bindings only in the local probe text.

- L and R exercise the candidate directly. R's NumPy hypot witness matched
  6,168/6,168 samples. Both uninterrupted modes also matched 6,168/6,168.
  Extra tests cover signed-zero axes after an initial failure and at the next
  success, the squared-distance difference of 2⁻⁵², true ties, validation
  order, and untouched buffers on error. All 256 additional windows and 256
  graphs matched at seed 120275.
- Q's default transcript uses the public wheel solves. For each successful
  CASA-rules case the driver also stages the candidate degree mask, exclusion
  of incident cells, the wheel's public numerical solve, per-hand SNR test and
  the candidate rotation. It compares all gain, flag, SNR and ID bytes and the
  alternate indicator with a separate wheel solve at the same explicit settings
  (200 iterations, stop fraction 1, criterion 1e−10 G or 1e−12 B).
  All 39 G and 39 B comparisons passed. Task validation and bypass remain
  wheel observations. Default solver settings were not inferred.
- C uses the spec's in-memory replay of `casa.py` with a mock column sink.
  Another 31 staged comparisons passed, including uncut noise, adjacent
  f32 cuts and equality. Uncut target SNRs were 29.01546287536621 for G
  and 16.14990234375 for B. The public solves were compared with the saved
  CASA stdout for 105 reported slots, 21 missing slots and 8 noise records.
  Twelve empty-string records have no array counterpart. No CASA process ran.
  The documented differences recurred. G and B masks differed at `cells`
  slots 3 and 4. At degree 1, `graph` had missing CASA slots 1–4 G and 1 B,
  a B mask difference at 2 and a B phase difference at 3. B `partial` had
  a phase difference at 1. Phase comparisons use valid hand-0 channel-0
  values rounded to the archive's three decimals. No CASA product gate is
  implied.
- In total the direct array comparisons covered 511 baseline calls and
  10,198 reference calls with 628,290 complex outputs. These use byte
  comparisons on matching shapes and dtypes, including signed zeros.
  Expected errors use exact messages and unchanged output bytes.

## Round 1 rule table (superseded)

**44 passed, 16 not standalone, 1 failed as written.** A caller-level rule
remains outside standalone coverage even when its observable effect was
checked with Q or C. The evidence column names a test, probe case or the
missing boundary.

| ID | Status | Evidence or boundary |
| --- | --- | --- |
| O1 | Passed | Typed bool vector in the model test and L masks |
| O2 | Passed | Typed ID vector, alternate and owned error in Rust tests |
| O3 | Passed | Same mask for all three model encodings |
| O4 | Passed | Slice mismatches and overflow leave both inputs unchanged |
| P1 | Passed | Ordered numeric preferences in R first_order and list0 |
| P2 | Not standalone | CASA task string omitted, array API rejects empty lists |
| P3 | Not standalone | Caller supplies the mode explicitly, Q default checked |
| P4 | Passed | R strictsecondary |
| P5 | Passed | R strict and strictgap, Rust failure flags |
| P6 | Passed | R bridge and Rust rotation of supplied solutions |
| P7 | Passed | Rust switch across failure and R gap |
| P8 | Not standalone | Caller owns default 4, Rust K5 tests equality at 4 |
| P9 | Not standalone | No SNR input, Q noisy defaults checked |
| P10 | Not standalone | Caller assigns G and B bins, pooled and separate K5 tested |
| W1 | Passed | L missing at zero |
| W2 | Passed | L times and split-time |
| W3 | Passed | L auto and self |
| W4 | Passed | L repeat, rev and pooled channels |
| W5 | Passed | L row and Rust time-bin case |
| W6 | Passed | L single-flag and odd, Rust nonzero flag cases |
| W7 | Passed | L weight and Rust parallel weights |
| W8 | Passed | L data and imag, Rust subnormal component |
| W9 | Passed | L data and weight cross-hand edits |
| W10 | Passed | L model and Rust model encodings |
| W11 | Passed | L split, cancel, freq and Rust cell qualification |
| W12 | Passed | L star, path, tail, two, complete, wide and Rust 130 antennas |
| W13 | Passed | R default, invalid, bad2 and mixed invalid inputs |
| W14 | Passed | R duplicate and Rust preference history |
| W15 | Passed | R hand3, zero_hand and zero_chan |
| W16 | Passed | R zero_time and empty Rust result |
| W17 | Failed | Literal all-hands rule conflicts with the wheel, see hand sweep above |
| W18 | Passed | R channel, zero, tiny and nonfinite gains |
| W19 | Passed | R strictgap and strictsecondary |
| W20 | Passed | R initial, startgap and single |
| W21 | Passed | R before, no_overlap and two_now |
| W22 | Passed | R bridge and Rust preference history |
| W23 | Passed | R rank and retain |
| W24 | Passed | R first_order and secondary |
| W25 | Passed | R origin, nomove, xyz and geometry, squared distances |
| W26 | Passed | R tie, tie2, flat and Rust near-tie |
| W27 | Passed | R strict and disjoint, untouched gain bits in Rust |
| W28 | Passed | R gap, altgap and Rust switch after failure |
| W29 | Passed | R list0, none, strict and Rust alternate check |
| W30 | Passed | R bridge and Rust flagged recipient |
| W31 | Passed | R one0 and Rust disjoint hand channels |
| W32 | Passed | R channel0, partial and NumPy hypot |
| W33 | Passed | R small and blank, Rust threshold and huge magnitude |
| W34 | Passed | R prevbad, back and Rust rotated nonreference |
| W35 | Passed | R precision and continuity, Rust signed-zero bits |
| W36 | Passed | R NaN and infinity, Rust nonfinite phase |
| W37 | Not standalone | Q default and override depend on Python defaults |
| W38 | Not standalone | Q no positions, array API always takes a slice |
| W39 | Not standalone | Q task validation of mode and signed IDs precedes Rust |
| W40 | Not standalone | Q weak vs removed requires solver and caller ordering |
| W41 | Not standalone | Q default4, default5 and pair cuts require task defaults |
| W42 | Not standalone | Q channel needs caller bin assignment, Rust K5 covers both layouts |
| W43 | Not standalone | Q threshold sweep requires solver statistics and caller flags |
| W44 | Not standalone | Q f32 equality and neighbours are caller comparisons |
| W45 | Not standalone | Q lost and negative need existing solve flags |
| W46 | Not standalone | Q noisy needs Python SNR default |
| W47 | Not standalone | Q disabled path bypasses both M12 functions |

## Round 1 indicative timings only

Glacier, Windows, 16 hardware threads, shared host, the caps above. The
driver alternates the order of public Python calls and the ctypes adapter,
with two warmups per side followed by 11 measured calls per side.
Times include each bridge and exclude input preparation. Both copies receive
identical synthetic inputs and the driver compares results before timing.
The different Python bridges and shared host limit interpretation. No speed
claim or nash result follows.

| Case | M12 median ms (range) | 0.7.0 median ms (range) |
| --- | ---: | ---: |
| Pooled baseline | 0.3691 (0.2832–0.4624) | 4.2118 (4.0639–4.5564) |
| Per-channel baseline | 3.9693 (3.7720–4.2390) | 5.8980 (5.7391–6.2872) |
| Flex reference | 2.1933 (1.9191–2.4073) | 2.4677 (2.3650–2.7876) |

Seed 120275. Degree cut 4, 8 times × 2,016 pairs, 64 antennas, 64 channels,
2.5% cell-correlation flags and 5% row flags. Reference shape 16×64×2×257,
5% flags plus primary and secondary dropouts, preferences [0,1]. An earlier
development timing before the W17 correction had M12 medians 0.3674, 3.7213,
1.7456 ms and wheel medians 4.1140, 5.5854, 2.0059 ms in the same order.

## Round 1 handoff

W17 was open at the end of round 1. The clean export has no Git metadata.
No installed source line appeared and no file required stopping. No tests
ran against a rebuilt full extension. Pytest was unavailable in the isolated
interpreter and on PATH. Linux outputs, integration pytest for gain, bandpass
and C2E, #104 rounds 1–3, the 4e−6 CASA product comparison and nash timing
remain pending. No reference products or hashes were regenerated.
