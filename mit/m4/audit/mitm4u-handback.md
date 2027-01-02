**M4 round 7 complete. Keep the trial off.** M4 took longer in 52 of 54 measured round trips.
**Branch/commit** — Git-free export, no commit. All changes are under `mit/m4/`. `HOURS.md` updated.
**P1** — The mathematical floor omitted f32 working-precision errors. Raised width 9 at padding 1.5 to 7e−5. The search found 280/2,048 misses, worst 5.53e−5. Other 1.5 rows passed.
**P2** — Added changed-plan cache coverage. Removing the plan comparison made the new test fail.

**Cumulative timings**, four workers, f32, 1.032M visibilities, gridding/prediction in ms.
| Pixels | Baseline | Parallel tiles | Planning/records | Fused planes |
|---|---:|---:|---:|---:|
| 1024 | 895/837 | 784/776 | 389/363 | 300/257 |
| 4096 | 3059/3057 | 2910/2923 | 2619/2435 | 1770/1027 |

**Whole calls**, indicative glacier Windows, ns/visibility. Each cell gives M4 gridding/prediction followed by 0.7.0 in parentheses. Three ABABAB pairs.
| Case | 1 worker | 4 workers | 16 workers |
|---|---:|---:|---:|
| UHF 6144 f32 | 4053/2264 (2474/2245) | 1866/1102 (989/911) | 972/607 (393/358) |
| UHF 6144 f64 | 6935/3289 (4001/3871) | 3059/1745 (1451/1281) | 1902/1267 (717/627) |
| Cut 2048 f32 | 458/401 (452/449) | 228/172 (151/143) | 168/132 (65/60) |
| Cut 2048 f64 | 1225/837 (769/802) | 532/365 (245/239) | 371/231 (111/113) |
| L 4096 f32 | 1580/1150 (1260/1221) | 535/395 (365/339) | 429/311 (196/172) |
| L 4096 f64 | 5189/3862 (3141/2171) | 1938/1002 (808/742) | 1865/1324 (766/674) |

Synthetic calls used 4.19M visibilities and 2.18 maximum corner turns for memory and time. f32 requested 1e−4, f64 1e−6. All sampled accuracy checks passed.
**Ledger** — Both paths passed 885 ordinary products and 178 adjoints. All 890 fast products matched serial bytes and stayed inside scalar epsilon. Worker sweeps 1–16 passed. Five O70 misses persist.
**Tests** — 33 Rust tests per profile, 38 Python tests via unittest because pytest was unavailable. Clippy, formatting and Ruff passed.
**Open** — O69 L-band subset excess traced to working precision. Q02, O63–64 tighter f32 limits, O39–40 cache lifetime, Q03–04 and Q07–08 remain open. No folding, score refit, real data, Linux, CI or target-host checks. [Report](mit/m4/bench/round7.md) · [Ledger](mit/m4/RULES.md)