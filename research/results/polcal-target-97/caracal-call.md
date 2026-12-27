# CARACal's X/Y amplitude table: the call as read

- Repository: <https://github.com/caracal-pipeline/caracal>, `caracal/workers/polcal_worker.py`.
- Read on 2026-12-27 at commit 8f7bb363 (version 1.2.2 in its `pyproject.toml`), at the tags v1.2.2 and v1.2.3, and on
  `master` (commit 6f87824764f2, version 1.2.3).
- The file is the same in all four: SHA-1 of its contents `d4ea309ad0fc184074e7e72a76fcbca3917e76cd`.
- Read only. CARACal was not run.

Function `xcal_from_pa_xcal_leak` (line 759), step `norm_gain_for_target` (line 1093). The arguments that matter, quoted:

```python
tmp_gtab = caltablelist + [prefix + ".Kcrs", prefix + ".Xfparang", prefix + ".Df0gen"]
...
"caltable": prefix + ".Gxyamp:output",
"field": field,
"solint": "inf",
"combine": "scan,obs",
"gaintype": "G",
"smodel": S2,
"calmode": "a",
"solnorm": True,
"parang": True,
```

`caltablelist` is what `callibs.resolve_calibration_library` returns for xcal: the crosscal worker's tables. `Gpol2`, the
gains solved on xcal itself, is not in the list. The comment above the call says that the table is for the target and that
"only X/Y amp ratios matter".

`crosscal_worker.py` (lines 857 to 872) writes that library: the secondary's tables, with field mapping `nearest`, as the
default for every field, and the primary's own tables for the flux calibrator only. So xcal gets the gain calibrator's gains.

The function is called when `leakage_calib` and `pol_calib` are the same source, that source is not in the list of
unpolarised calibrators, `set_model_pol.enable` is false, and it has at least three scans. With a known model
(`xcal_model_xcal_leak`, line 432) there is no `Gxyamp`.
