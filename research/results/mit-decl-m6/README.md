# Declarations only, for the m6 code writer

Extracted mechanically by glacier on 2026-12-28 from main 864b3b1aa with `rs_decls.py` (beside this folder):
public names, field types, enum variants and function signatures only. No bodies, comments, private fields or
constant values. Types that these files name but don't declare (for example `RecordDesc`, `Value`, `Cursor`,
`Writer`) are opaque: use them only through the functions listed. The values of constants come from the spec.

Allowed by step 2 of the clean-room protocol (research/mit-rewrite-plan.md, section 4). Files:
- weights.decl.rs
- core_weights.decl.py (Python; made with py_decls.py)
