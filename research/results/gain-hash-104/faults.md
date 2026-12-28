# Calibration table gate, second fault test (#104)

2026-12-28, glacier, Windows x86-64, branch `codex/104-table-hashes` based on
`4362541ca`. Synthetic regression fixtures only.

The expanded table gate caught **23/24 Rust faults and 6/6 Python faults**.
The output gate caught **9/24 and 0/6**. Together they caught **29/30**.
Only fault 3 passed both. It affects a Rust helper that the Python solves
never call. Its own Rust test caught it.

## What the fixtures exercise

The original nine hashes agreed with the first-round reference. The misses
came from the inputs and from discarding the second return value of
`cal_fluxscale.bootstrap`. A change to a reported flux can leave every gain
unchanged. Doubling only that flux passed the old gate and failed the new one.

The [table gate](../../../tools/gain_hash_gate.py) uses W1 seed 104, 16
channels and two small measurement sets. Its [21 common hashes](../../../tests/data/gain-hashes.json)
cover the original tables and Sd store plus the following cases.

* Eight 16 s G intervals on six antennas, two integrations each. With the
  default flex mode the references are `0 3 3 -1 0 0 0 0`. Strict gives
  `0 -1 0 -1 0 0 0 0`. In zero-based slot 1 antenna 0 drops out and 3 is
  nearest. In slot 2 antenna 5 has three baselines. In slot 3 every candidate
  fails in one hand, leaving the other hand to test whole-interval flagging.
  Slot 4 gives SNR 2.963 and 5.925 at antenna 5. Slot 5 tests the zero
  amplitude rule with a live reference below float32 epsilon. An exactly zero
  gain in the trial was already flagged before the reference step. In slot 6
  weight 10 on baseline 1–2 keeps the last iteration observable.
* A noiseless unit scan gives SNR 9,999,999 in all twelve solutions. The
  second K solve selects `kind="delay"` alongside the original delay and offset.
* B at 32 s with `fillgaps=1` fills channel 5. K and this B are pre-applied
  to a phase-only G with frequency averaging. The same K and B correct the MS
  with linear interpolation and weight scaling. Some rows fall between the
  three B solution times. The gate reads back CORRECTED_DATA, FLAG and WEIGHT.
* The bootstrap F table and its full return record have separate hashes.
  A second F uses synthetic primary and transfer G tables in three windows
  (100 MHz, 1 GHz and 10 GHz). The 0.5 gain cut drops the weak fifth
  antenna, leaving eight solutions per window. The non-flat spectrum leaves
  one degree of freedom for the first-order fit. Both record hashes include
  the per-window flux densities, errors, counts, fit, covariance and diagnostics.
* Gpol and Df use a rotating source with Stokes (1, 0.1, 0.08, 0) and
  `parang=True`. Df counts usable rows. Leaving three antenna pairs at all
  eight integrations in the trial removed nothing. Leaving just three rows
  on antenna 5 in channel 7 flags both hands there and no others.

## Method

The review supplied fault descriptions, without patches. The table specifies
the substitutions used here. A disposable copy under `.venv/f104` held the
instrumented extension and Python package. Rust 1.100.1, release build, LTO
off, 16 codegen units, four Cargo jobs, Python 3.14.11, NumPy 2.5.5 and
Astropy 8.0.3. One integer selected one fault in a fresh process, inherited
by its children. Zero selected the control. Each control had to match its
checked-in reference. Both gates ran at four threads.

```text
python tools/gain_hash_gate.py --tables --json
python tools/output_hash_gate.py --require --json
```

The unmodified extension matched all 21 hashes in three more fresh processes
with `--threads 1`, the default 4 and `--threads 16`. Wall times including
startup were 8.40, 8.76 and 9.72 s on the shared workstation. The two
focused pytest files passed (18 tests, 46.00 s). The gate has one reference
set. WSL access was denied, so the Linux result for these additions awaits CI.

The output gate runs the A1 small Stokes I tutorial through Sp, Sd and
light curves. A changed digest or a solve error counts as detection. The
table names a changed product when there are several.

| # | Fault | Table gate | Output gate |
| --- | --- | --- | --- |
| 1 | Allow one fewer baseline in `reference.rs` | G-flex, G-strict, B-filled, G-preapplied, apply | B |
| 2 | Skip antenna elimination in `reference.rs` | G-flex, G-strict, B-filled, G-preapplied, apply | B |
| 3 | Rust `snr_ok` accepts SNR ≥ 0.9 × limit | passed | passed |
| 4 | Keep fallback candidates in antenna index order | G-flex | passed |
| 5 | Omit the previous reference phasor | G-flex | Gsec |
| 6 | Treat strict as flex | G-strict | passed |
| 7 | Remove the sub-epsilon reference amplitude check | G-flex, G-strict | passed |
| 8 | Leave surviving hands unflagged when no reference qualifies | G-flex, G-strict | passed |
| 9 | Return immediately from `fill_gaps` | B-filled, G-preapplied, apply | B |
| 10 | Take the lower middle value for even samples in the f64 median | F, F-multi and both records | F |
| 11 | Change the flux error divisor from √(N−1) to √N | both records | passed |
| 12 | Fit even with one valid window | raised | raised |
| 13 | Add one to `numSol` | both records | passed |
| 14 | Add one degree of freedom in `diag.rs` | G, B, F, Gpol and variants | B, G, F, Gsec |
| 15 | Replace zero-error SNR by 9,999,998 | G-unit, G-flex, G-strict | passed |
| 16 | Double the diagonal delay error in `delay.rs` | K-delay | passed |
| 17 | Double the diagonal delay error in `delay_offset.rs` | K | K |
| 18 | Set the linear time interpolation fraction to zero | apply | B, G, F, Gsec |
| 19 | Reduce KCROSS FFT padding from 8× to 4× | KCROSS | passed |
| 20 | Multiply KCROSS peak delay by 1.000001 | KCROSS | passed |
| 21 | Reject channel 0 in Xf | Xf | passed |
| 22 | Omit the model power from cross-hand weights | KCROSS, Xf | passed |
| 23 | Lower the Df minimum to one usable row | Df-parang | passed |
| 24 | Reverse the sign of parallactic rotation | Gpol-parang, Df-parang | passed |
| P1 | G default `minsnr=2.7` | G-flex, G-strict | passed |
| P2 | G default `minsnr=10` | G-flex, G-strict | passed |
| P3 | G default `refantmode="strict"` | G-flex | passed |
| P4 | G default `stop_fraction=0.95` | G-flex, G-strict | passed |
| P5 | G default `max_iterations=49` | G-flex, G-strict | passed |
| P6 | Double the Stokes I `fluxd` in the Python record | both records | passed |

## Interpretation

* Fault 3 changes [`reference::snr_ok`](../../../core/src/cal/reference.rs).
  Its only caller is its Rust unit test. Running `snr_threshold_is_strict`
  on the instrumented crate passed with fault selection zero and failed at
  SNR 3 with fault 3. [`cal_gain._finish`](../../../python/snel/cal_gain.py)
  does the live comparison in NumPy. P1 and P2 change that path's defaults.
* A1 does not need a distance fallback, a strict reference, a sub-epsilon
  reference or a whole-interval rejection (4, 6–8). It hashes the scaled F
  parameters, omitting the returned flux record (11, 13). The single-window
  fit in fault 12 raised for lack of a second positive-error window in both
  gates, before any comparison.
* The noisy A1 diagonal solves do not reach zero error (15). Its K is
  delay and offset, so only the table gate exercises the delay-only
  error path (16).
* The [A1 recipe](../../../examples/ms-to-image/config.yaml) has no KCROSS,
  Xf, Df or parallactic rotation (19–24). For 21, initially rejecting all Xf
  channels raised `NoSolutions` in the table gate and passed A1. Narrowing
  this to one channel tests the flag on a written table. The polarised fixture
  uses `simtruth.rotate` for its data, independently of the mutated rotation.
* P1–P5 change defaults in [`cal_gain.py`](../../../python/snel/cal_gain.py).
  [The chain](../../../python/snel/cal_chain.py) supplies configured values
  explicitly. The table gate calls `gaincal` directly with its defaults.
  P6 changes the returned record alone, outside the A1 comparison.

## For the coordinator

Run the same reference on Linux and Windows in CI. The local checks used
named-file Ruff and formatting, Cargo fmt and Clippy with warnings denied
for all three manifests, focused pytest and both synthetic gates. Full
archive and oracle checks remain with the coordinator. Having read the
calibration sources, this author is excluded from specification and code
work on MIT units M12–M17.
