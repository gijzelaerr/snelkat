## mitm4c: 30 hits, tainted=True (not cleared; for the reviewer)

- `wgridder\.rs`: log lines 2041, 3318, 3811, 3861, 4103, 4163, 4164, 6322, 8649, 12091
- `core_grid\.py`: log lines 4443, 5931, 5934, 6876, 9361, 9363, 9365, 10648, 10747, 10749, 12198, 12200 ...
- `\bstrings\b|objdump|dumpbin|llvm-objdump|ghidra|radare|\br2\`: log lines 4912, 4913, 4915, 6052, 6053, 6054

## mitm4k: 29 hits, tainted=True (not cleared; for the reviewer)

- `core_grid\.py`: log lines 3346
- `wgridder\.rs`: log lines 4017, 6301
- `\bstrings\b|objdump|dumpbin|llvm-objdump|ghidra|radare|\br2\`: log lines 6266, 6274, 6282, 6290, 6303, 6979, 9081, 9082, 9083, 9084, 9307, 9308 ...


## mitm4q (round 3): 2 hits, tainted=True (not cleared; for the reviewer)

- `wgridder\.rs`: log lines 1736, 4152 (both inside cargo/pwsh build commands)

## mitm4r (round 4): 1 hit, tainted=True (not cleared; for the reviewer)

- `wgridder\.rs`: log line 3715 (inside a cargo/pwsh build command)

## mitm4s2 (round 5): 6 hits, tainted=True (not cleared; for the reviewer)

- `r2` pattern: log lines 17476, 17477 (a variable named r2), 44166, 44167 (files r2-*.txt)
- `wgridder\.rs`: log lines 38856, 43476 (README text naming src/ffi_wgridder.rs)

## mitm4t (round 6): 0 hits

## mitm4u (round 7): 0 hits
