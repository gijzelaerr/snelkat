# #773 on main (f10879a58 line, glacier 2027-01-02)

Checked with the stage harness of `tests/test_run_hygiene.py` (the `chain` fixture: stand-in stages, no data). The whole
chain (flag, calibrate, apply, image, selfcal) finished as 0.7.0, then commands as 0.8.0:

| command | stages run | log |
|---|---|---|
| `apply` | none | "apply was made by snelkat 0.7.0 ... this is snelkat 0.8.0" (warning only) |
| `image` | none | same warning for image |
| `selfcal` | none (finished; an unfinished selfcal starts from the old calibration) | same warning for selfcal |
| `apply`, `image` | none | warnings only |
| `run` (all) | calibrate, apply, image, selfcal | "calibrate: stale: snelkat 0.8.0 changed its outputs", the later stages "running (was stale)" |

Cause (reading): `execute` marks a stage stale by `core_config.BEHAVIOUR_CHANGES` only in its loop over the stages
the command names, and 0.8.0's row names calibrate alone ("the stages after it go stale when it has run again").

Probe (run as a temporary file beside `tests/test_run_hygiene.py`, then removed):

```python
from test_run_hygiene import *  # noqa: F401,F403
from test_run_hygiene import CHAIN, CODE

def test_probe_773(chain):
    chain.code = dict(CODE, snelkat="0.7.0")
    chain(CHAIN)
    chain.code = dict(CODE, snelkat="0.8.0")
    for later in (["apply"], ["image"], ["selfcal"], ["apply", "image"]):
        print(later, chain(later))
    print("run", chain(CHAIN))
```
