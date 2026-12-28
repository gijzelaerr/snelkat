## mitm2s: 20 hits, tainted=True (not cleared; for the reviewer)

- `ms_write\.rs`: log lines 2728, 3414
- `\bstrings\b|objdump|dumpbin|llvm-objdump|ghidra|radare|\br2\`: log lines 3716, 3720, 3722, 3894, 3949, 4110, 4497, 5329, 5716, 6067, 6352, 6462 ...

## glacier's reading (2026-12-28), not a clearance

The hits name files that are in the clean folder (MIT `ffi_*` files and tests whose names contain a GPL file's
name) or a word such as `strings` in a script's own label. The GPL files are not in the folder. The full logs are
here for the reviewer to check.
