**M4 round 4 hand-back — #259**

No branch or commit. Clean-room export only. Added the benchmark, timer harness, receipts and `HOURS.md`. Round 3 fast path and planner remain untouched.

**Test 1 — glacier Windows, one pinned core, synthetic, indicative only**

| Precision | Direction | M4 Gcell/s | Wheel Gcell/s | M4 / wheel ns/vis | Ratio |
|---|---|---:|---:|---:|---:|
| f32 | Gather | 0.298 | 0.292 | 120.65 / 167.81 | 1.02× |
| f32 | Spread | 0.270 | 0.285 | 133.47 / 171.90 | 0.95× |
| f64 | Gather | 0.412 | 0.653 | 155.48 / 98.01 | 0.63× |
| f64 | Spread | 0.394 | 0.575 | 162.54 / 111.32 | 0.68× |

Both f32 readings fall below the frozen 2× threshold. Only nash can decide.
The wheel subtraction assumes fixed FFT, grid and planning costs and linear sample work. Sorting and selection remain included. The f64 slopes showed substantial nonlinearity.

**Root cause on the round 3 size fixture:** repeated correction construction and sample processing dominate. Indicative f32 split in ms was corrections 96.52, taps 57.75, spread/gather 46.56, sorting 34.08, planning 18.63, FFTs 11.40, copies 5.89, tiles 1.45, other 14.26.
Uninstrumented full calls measured 282.72 ms M4 versus 82.83 ms wheel. The wheel’s internal split remains unknown.

**Verification:** 22 Rust tests passed in each profile, 36 Python unittest tests passed, Clippy and formatting passed. Pytest unavailable.
All 890 scalar products matched saved bytes. All 885 ordinary comparisons and 178 adjoints passed. Five known O70 misses remain.
Open O77–78, Q03–04 and Q07–08. No real MS, Linux, nash, integration or CI run.
No installed Python source appeared. Rust compiler diagnostics displayed dependency declarations, unused.
[Benchmark and attribution](mit/m4/bench/README.md) · [Ledger](mit/m4/RULES.md) · [Hours](mit/m4/HOURS.md)