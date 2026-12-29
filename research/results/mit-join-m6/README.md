# M6 joined to the real code: first try (2026-12-29, glacier)

Wiring only: `core/src/weights.rs` ← `mit/m6/src/weights.rs` and `python/snel/core_weights.py` ← `mit/m6/core_weights.py`, from `codex/mit-m6-code` at 047414172 (round 3, code review: ready to join), merged on `mit/integration` 028ffef04. Nothing else edited.

**Result: does not build.** `python tools/check_all.py --quick`: core-build fails with E0599, `GridOptions::default()` not found, at six call sites outside the unit: `core/src/gemclean/cli.rs:697`, `:6834`, `core/src/gemclean/input.rs:2122`, `:3372`, `:3515`, `:3525`. The old `GridOptions` implements `Default`; the new one does not. The callers are in files the writer's folder did not hold, so the interface list missed it. Output-hash gate (run after, on the previously built extension): PASS, so it says nothing about the new code.

Not repaired here (the joiner does not edit rewritten code). For the next code round: `GridOptions` must implement `Default` with 0.7.0's default values, stated in the spec.
