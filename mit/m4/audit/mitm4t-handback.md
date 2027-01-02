**M4 round 6 hand-back** — main export, no Git branch or commit. Glacier session commits.
[Full split tables](mit/m4/bench/tables6.md) · [Evidence, assumptions and proposed fixes](mit/m4/bench/round6.md) · [HOURS](mit/m4/HOURS.md)

All timings indicative, shared Windows glacier. Each cell gives **visibility-dependent / plane-dependent / total**, ns/visibility. M4 measured with clocks, 0.7.0 inferred from public calls.

| Pixels / bits / workers | M4 grid | M4 predict | 0.7.0 grid | 0.7.0 predict |
|---|---:|---:|---:|---:|
|1024 / 32 / 1|512/353/892|505/371/893|440/203/668|427/139/654|
|1024 / 64 / 1|709/623/1404|566/609/1201|573/289/1016|619/325/958|
|4096 / 32 / 1|508/4183/4932|516/4299/4892|586/1557/2844|442/1760/2690|
|4096 / 64 / 1|1011/6686/8272|865/6461/7476|1134/2748/4659|1293/3731/4353|
|1024 / 32 / 4|447/127/599|394/126/538|156/60/256|158/69/252|
|1024 / 64 / 4|539/255/857|505/283/814|206/83/382|188/124/350|
|4096 / 32 / 4|383/1532/2128|352/1599/2021|184/566/932|182/558/884|
|4096 / 64 / 4|574/2470/3522|528/2759/3426|348/923/1559|347/840/1462|

- **1024, four workers:** repeated planning scans, serial record construction, permutation and tile staging dominate the loss. Test combined scans, stable parallel scatter and deeper tile queues.
- **4096:** extra signed-w planes, transposes and separate phase/image passes dominate. Test conjugate symmetry, tighter validated padding, blocked transposes and fused phase application.
- Exact wheel internals remain unknown. The 4096 f64 single-worker prediction fit has a −671 ns residual and is unreliable.
- Added opt-in clocks and sampling profiler only. Ordinary and instrumented fixture outputs passed byte comparisons. Fast path, planner and scalar unchanged.
- [Checks](mit/m4/receipts/checks6.txt) passed 30 Rust tests per profile, 37 unittest tests, Clippy, rustfmt and Ruff. Pytest unavailable.
- [Scalar ledger](mit/m4/receipts/scalar6.txt) matched all 178 settings, 885 ordinary passes, five existing O70 failures, zero scalar adjoint failures.
- Open O12–13, O75, O78, O94–100 and Q03–04/Q07–08. No SIMD accuracy replay, Linux, real data, release or nash checks. No speed claim.