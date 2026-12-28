# Declarations only, for the m3 code writer

Extracted mechanically by glacier on 2026-12-28 from main 864b3b1aa with `rs_decls.py` (beside this folder):
public names, field types, enum variants and function signatures only. No bodies, comments, private fields or
constant values. Types that these files name but don't declare (for example `RecordDesc`, `Value`, `Cursor`,
`Writer`) are opaque: use them only through the functions listed. The values of constants come from the spec.

Allowed by step 2 of the clean-room protocol (research/mit-rewrite-plan.md, section 4). Files:
- aipsio.decl.rs
- caltable.decl.rs
- ms.decl.rs
- ms_create.decl.rs
- ms_desc.decl.rs
- ms_schema.decl.rs
- ms_write.decl.rs
