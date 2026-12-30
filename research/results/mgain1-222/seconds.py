"""snelkat's own timers, from its reports. In a cube, `psf_and_beams` also holds the plans, the beams' transforms and the
compaction of the visibilities; the CLEAN is the sum of the channels' `run.seconds`. A one-channel run times the PSF alone."""

import json
import sys
from pathlib import Path

for p in sys.argv[1:]:
    d = json.loads(Path(p).read_text())
    channels = d.get("channels")
    per_channel = channels if isinstance(channels, list) else []
    runs = [c["run"] for c in per_channel] or [d["run"]]
    total = {
        k: round(sum(r["seconds"][k] for r in runs), 2) for k in runs[0]["seconds"]
    }
    print(Path(p).stem, {k: round(v, 2) for k, v in d["seconds"].items()})
    print("  CLEAN, all channels:", total)
