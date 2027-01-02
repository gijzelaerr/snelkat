**M4 round 5 hand-back — #259**

- **Branch and commit** — Clean-room export without Git. No commit made. Glacier session to commit.
- **P1a** — Three full planes, per-visibility allocations and an oversized estimate caused the refusals. Replaced them with one typed plane, compact records, fallible buffers, configurable Python/Rust budgets and batching. Both 9,832² precisions and the 10M-visibility plan fit 8 GiB. Plan-only checks.
- **P1b** — Shared arithmetic hid common faults. Added independent scalar and direct-sum comparisons. **13/13 planted faults caught**, twice.
- **3** — Per-width AVX2/FMA, typed polynomial taps and padded local tiles.
- **4** — Cached 18-term Chebyshev correction checked against 192-node quadrature.
- **5** — Stable parallel counting sort by tile and first plane.
- **6** — Threaded FFTs, transposes and phase updates with periodic restarts and empty-region skipping.
- **7** — Added widths 5, 7 and 9. Extended scalar footprint handling for odd widths only. All 890 default products reproduced byte for byte.
- **8 — Indicative glacier timings**, shared Windows host. No speed claim.

| Test 1, gather/spread | Round 4 ns/vis | Round 5 ns/vis | Round 5 Gcell/s |
|---|---:|---:|---:|
| f32 | 120.65/133.47 | 26.69/27.11 | 1.349/1.328 |
| f64 | 155.48/162.54 | 43.83/53.70 | 1.460/1.192 |

- **Test 2**, 1.032M visibilities, four workers, combined ns/vis f32/f64. 1,024² measured 762/1,234 against 272/449 for 0.7.0. 4,096² measured 2,950/4,345 against 1,564/1,647. **Slower in all 12 pairs.** Exact attribution remains unknown.
- **9** — Both 178-setting ledgers completed. 885/885 ordinary direct checks passed, 178/178 adjoints passed, 890/890 fast products matched serial-order bytes and stayed within scalar epsilon. Four fixtures matched twice at every worker count 1–16.
- Rust 30/30 in each profile, Python 37/37 via unittest, Clippy and formatting passed. Pytest was unavailable.
- **Open** — O70 retains five phase-rounding misses. Q02/O63–64 has an additional f32 precision miss at 1e−7 outside the ledger. Keep the trial off.
- **Unchecked** — Q03–04, O78, O94–99, Q07–08, real observations, release gates and nash timings. Register additions remain with the coordinator.
- [Rule ledger](./mit/m4/RULES.md) · [Benchmarks](./mit/m4/bench/README.md) · [Fault receipts](./mit/m4/receipts/faults5-final.txt) · [HOURS.md](./mit/m4/HOURS.md)