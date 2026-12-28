# SPDX-License-Identifier: MIT
# M12 round 2 · issue #275 · 2026-12-28

**45 passed, 16 not testable standalone, 0 failed** under the
[frozen spec including both amendments](../../research/mit-spec-m12.md).
The export had the [round 1 report](README.md) and no separate rule table
file. This table supersedes that report's classifications.

## Findings from [code review 1](../../research/results/mit-code-review-m12.md)

- **W7.** Round 1 required each parallel weight to be positive. The original
  negative test paired −1 with 1, so it could not distinguish that predicate
  from the wheel's. Both weights must be nonzero and their sum must be
  positive. The first new Rust case failed before the fix. The earlier
  Rust test also classified −1 paired with positive infinity as invalid.
  It now tests negative infinity there and accepts (−1, +∞) separately.
  The reason 0.7.0 permits negative weights is unknown.
- **Review P2.** The graph was cleared for each contiguous run and the last
  run overwrote the bin's mask. A triangle split over three runs failed
  before the fix. Both builds now handle returning bins. For sorted times
  the code iterates rows directly. Otherwise it sorts row indices by time,
  leaving inputs untouched. Each graph accumulates all its edges before
  the degree cut. The direct wheel call for times 2,0,2,0,2,0 at cut 2
  gave `000/000/111`, as did M12. Public rule P2 below concerns CASA's
  empty reference string.
- **W17.** No selection change. The first hand is always required. A single
  unflagged second-hand channel anywhere in the window makes that hand
  mandatory for every candidate. The new Rust test toggles one such channel
  on another antenna at a later time in both modes. It passed before and
  after the W7 and bin changes. The sweep also checks gains, flags, IDs and
  the alternate indicator. The cause of the review's NaN sign or payload
  differences on other inputs is unknown. W36 specifies selection in the
  presence of nonfinite phases. I left the arithmetic and raw byte
  comparisons unchanged.
- **Probe isolation.** [probe.rs](src/probe.rs) is now a separate opt-in
  Cargo example loaded by [replay.py](replay.py). Neither library includes
  it, even with all features enabled. Only [reference.rs](src/cal/reference.rs)
  belongs in the core.

## Measurements on glacier

Use the [reproduction commands](README.md#reproduction-on-glacier) in
`mit/m12`. Windows, rustc and Cargo 1.99.1, Python 3.12.12, NumPy 2.5.5,
Ruff 0.16.8. Cargo, Rayon and test threads capped at four, BLAS and OMP
at one. [Rust tests](tests/contract.rs) passed 14/14 in debug and 14/14 in
release. Cargo fmt, Clippy with warnings denied, the release probe build
and both Ruff checks passed. The first new Python probe used lists for
frequency bins where the driver requires NumPy arrays. Corrected and rerun.

- [L, R and Q](../../research/results/mit-spec-m12/) matched 48, 149 and
  116 lines of fresh 0.7.0 and saved Windows output respectively. L and R
  run directly on the candidate. R matched 6,168/6,168 NumPy hypot samples
  and 6,168/6,168 continuity samples in each mode. Signed zeros on first
  success and continuation, squared distances, exact ties, validation
  priority and unchanged error buffers passed.
- 256 windows and 256 graphs at seed 120275 passed, plus 256 graphs with
  shuffled time labels and mixed weights using a second generator at
  120276. The W17 sweep passed 9,728 cases including 562 with hand 1
  entirely flagged. Across the replay, 911 baseline calls and 10,336
  reference calls matched the wheel, with byte checks on masks, flags,
  IDs and 630,360 complex outputs. Errors used exact messages and checks
  for unchanged buffers.
- Q uses the public wheel calls for its transcript. The driver independently
  stages M12 masks and reference selection around the public numerical
  solver for successful calls with CASA rules. It compares gains, flags,
  SNR and IDs as bytes and checks the alternate Boolean against public
  solves at the same settings. Those use 200 iterations, stop fraction 1,
  criterion 1e−10 for G and 1e−12 for B. All **125 G and 122 B** staged
  comparisons passed, comprising 78 from Q, 138 for W7 and 31 from C.
  No installed code or bindings were changed.
- In C's in-memory replay, 105 saved slots, 21 omitted slots and 8 noise
  records yielded the same 12 known differences from the CASA archive.
  Both tasks differed in `cells` masks at 3 and 4. At cut 1, `graph`
  lacked slots 1–4 for G and 1 for B in CASA, and B differed in mask at
  2 and phase at 3. B `partial` differed in phase at 1. Twelve empty-string
  slots have no direct binding counterpart. These records do not establish
  the CASA product tolerance.

### W7 checks against 0.7.0

The changed edge joins antennas 0 and 1 in a five-antenna complete graph
with two channels, degree cut 4, SNR cut 0 and noise scale 0.2 at seed
120275. Each direct mask below lists antennas in order for each channel.
G and B each passed the staged comparison for every pair.

| XX | YY | Direct mask in both implementations |
| ---: | ---: | --- |
| −1 | 5 | `11111/11111` |
| 5 | −1 | `11111/11111` |
| −1 | 1 | `00000/00000` |
| 0 | 5 | `00000/00000` |
| NaN | 1 | `00000/00000` |

Another 32 G and 32 B solves per seed (120275 and 120276) permute the
rows of that single bin and change one parallel weight in channel 0 to
−0.5 or −6. The other weights are uniform in [1, 5). This exercises the
distinction between pooling and separating channels.

## Rule table

The standalone boundary is the pair of Rust functions. The staged solves
exercise many caller rules, but Python defaults, validation, solve order
and bypass still need integration with the rebuilt extension.

| ID | Status | Evidence or boundary |
| --- | --- | --- |
| O1 | Passed | Typed bool vector in the model test and L masks |
| O2 | Passed | Typed ID vector, alternate and owned error in Rust tests |
| O3 | Passed | Same mask for all three model encodings |
| O4 | Passed | Slice mismatches and overflow leave both inputs unchanged |
| P1 | Passed | Ordered numeric preferences in R first_order and list0 |
| P2 | Not testable standalone | CASA task string omitted, array API rejects empty lists |
| P3 | Not testable standalone | Caller supplies the mode explicitly, Q default checked |
| P4 | Passed | R strictsecondary |
| P5 | Passed | R strict and strictgap, Rust failure flags |
| P6 | Passed | R bridge and Rust rotation of supplied solutions |
| P7 | Passed | Rust switch across failure and R gap |
| P8 | Not testable standalone | Caller owns default 4, Rust K5 tests equality at 4 |
| P9 | Not testable standalone | No SNR input, Q noisy defaults checked |
| P10 | Not testable standalone | Caller assigns G and B bins, pooled and separate K5 tested |
| W1 | Passed | L missing at zero |
| W2 | Passed | L times and split-time, interleaved triangle and shuffled graphs |
| W3 | Passed | L auto and self |
| W4 | Passed | L repeat, rev and pooled channels |
| W5 | Passed | L row and Rust time-bin case |
| W6 | Passed | L single-flag and odd, Rust nonzero flag cases |
| W7 | Passed | Amended sum rule, five direct and staged pairs, Rust signed zero and infinity cases |
| W8 | Passed | L data and imag, Rust subnormal component |
| W9 | Passed | L data and weight cross-hand edits |
| W10 | Passed | L model and Rust model encodings |
| W11 | Passed | L split, cancel, freq and Rust cell qualification |
| W12 | Passed | L star, path, tail, two, complete, wide and Rust 130 antennas |
| W13 | Passed | R default, invalid, bad2 and mixed invalid inputs |
| W14 | Passed | R duplicate and Rust preference history |
| W15 | Passed | R hand3, zero_hand and zero_chan |
| W16 | Passed | R zero_time and empty Rust result |
| W17 | Passed | Amended window rule, two Rust presence tests, disjoint channels and 9,728 wheel comparisons |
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
| W37 | Not testable standalone | Q default and override depend on Python defaults |
| W38 | Not testable standalone | Q no positions, array API always takes a slice |
| W39 | Not testable standalone | Q task validation of mode and signed IDs precedes Rust |
| W40 | Not testable standalone | Q weak vs removed requires solver and caller ordering |
| W41 | Not testable standalone | Q default4, default5 and pair cuts require task defaults |
| W42 | Not testable standalone | Q channel and the shuffled W7 solves exercise the caller’s G and B bins |
| W43 | Not testable standalone | Q threshold sweep requires solver statistics and caller flags |
| W44 | Not testable standalone | Q f32 equality and neighbours are caller comparisons |
| W45 | Not testable standalone | Q lost and negative need existing solve flags |
| W46 | Not testable standalone | Q noisy needs Python SNR default |
| W47 | Not testable standalone | Q disabled path bypasses both M12 functions |

## Indicative timing on glacier only

Windows, 16 hardware threads, shared host. The round 1 synthetic
[`--time` protocol](README.md#round-1-indicative-timings-only) checks
outputs before timing, alternates call order and includes the two
different Python bridges. Median and range in milliseconds over 11 calls
per side after two warmups, seed 120275. No speed conclusion.

| Case | M12 | 0.7.0 |
| --- | ---: | ---: |
| Pooled baseline | 0.4465 (0.3040–0.6965) | 4.2527 (4.0084–4.5336) |
| Per-channel baseline | 6.2917 (4.1300–6.5183) | 6.3891 (5.4489–7.3631) |
| Flex reference | 2.6102 (2.0306–3.6316) | 3.1000 (2.6646–4.5066) |

## For the coordinator

The export lacks a complete extension and the isolated interpreter lacks
pytest. Pending after integration are `tests/test_cal_gain.py`,
`tests/test_cal_bandpass.py`, `tests/test_c2e_calibrate.py`, CASA valid
baseline products within 4e−6 with separate mask and ID checks, and #104
hashes unchanged on rounds 1–3 of `tools/gain_hash_gate.py`. No archives
were accessed outside the export. Linux replay and the nash timing gate
were not run in round 2. No branch or commit was made in the export.
