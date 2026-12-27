# SPDX-License-Identifier: MIT
"""PR 700 against main, byte for byte (research/k-b-defaults-94.md section 10): the output-hash
gate's chain on A1 small with `calibrate.average_time` on, and its default Sd round.

    PYTHONPATH=TREE/python python bytes94.py OUT.json {absent,false,null}

TREE is a checkout with its own built extension. The word is `calibrate.bandpass_model_divided`:
left out (main), `false` or `null`. Compare the JSONs' hashes.
"""

import json
import sys
import tempfile
from pathlib import Path

import snel

TREE = Path(snel.__file__).resolve().parents[2]
sys.path.insert(0, str(TREE / "tools"))
import output_hash_gate as gate
import yaml

KEY = {"absent": {}, "false": {"bandpass_model_divided": False},
       "null": {"bandpass_model_divided": None}}[sys.argv[2]]  # fmt: skip
plain = gate.write_config


def averaged(*args, **kwargs):
    path = plain(*args, **kwargs)
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    config["calibrate"].update(average_time=True, **KEY)
    path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return path


gate.write_config = averaged
with tempfile.TemporaryDirectory() as work:
    got, _ = gate.hashes(Path(work) / "a1", threads=2)
Path(sys.argv[1]).write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
print(TREE, sys.argv[2], {k: len(v) for k, v in got.items()})
