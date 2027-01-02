## M4 round 3 hand-back

- **Branch and commit** — Main export without Git metadata. No commit made. All changes are under `mit/m4/` for glacier to commit.
- **Root cause** — The previous search covered too few kernel configurations. High-turn errors came from rounding the rescaled w coordinates and phase products.
- **Review fixes** — Added the reverse-overlap fault test and lowered the curved f32 threshold to `8e-9`, with adjacent-float tests.
- **Planner** — 408 trials across widths 6–16, padding 1.5–2.5 and β/W 1.80–2.60. Retained 16 choices after 192 field checks.
- **Fast path** — Stable 32×32 tiles, exclusive cell writers, ordered gather and AVX2 taps behind an opt-in switch. Used stock rustfft unchanged for plane transforms.
- **Scalar ledger** — 178 settings, 890 products byte-identical to saved scalar outputs.
- **Fast ledger** — 890/890 within epsilon of scalar and byte-identical to serial plane order. All 178 adjoints passed.
- **Direct reference** — Both paths passed 885/885 ordinary comparisons. All five O70 high-turn comparisons still miss the 50-digit reference.
- **Determinism** — All five products passed bit checks at 1, 2, 4 and 16 workers.
- **Tests** — 21 Rust tests passed in each profile, 36 Python tests passed under unittest. Clippy and formatting passed. Pytest was unavailable.
- **Glacier, Windows, indicative** — Final edge-derived rates were 0.25–0.44× the wheel, synthetic rates 0.17–0.32×. Accuracy passed 24/24 pairs. **The 2× gate failed 24/24.** The timing gap’s cause remains unisolated.
- The edge fixture lacks visibility columns. Both smoke tests used temporary tiled MS data through the public reader.
- **Open** — O70 precision, O77 Linux, O110 ledger RSS, Q01–02 compatibility, Q03–04 downstream and target measurements, Q07–08 promotion.
- No real observations, integration, CI, nash runs or speed claims. `HOURS.md`, search records, receipts and coordinator audit-file list are updated.