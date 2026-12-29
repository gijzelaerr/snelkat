"""One line per run from both tools' logs: the noise estimates, the last stop, components, gridding jobs, CPU."""

import glob
import os
import re
import sys
from pathlib import Path

for w in sorted(
    glob.glob(f"{sys.argv[1]}/o/w/{sys.argv[2]}-*.log"), key=os.path.getmtime
):
    other = Path(w.replace("/w/", "/s/"))
    if not other.exists():  # the regrid runs have no snelkat partner
        continue
    n = os.path.basename(w)[:-4]
    W = Path(w).read_text()
    S = other.read_text()
    u = {"mJy": 1, "µJy": 1e-3, "Jy": 1e3, "nJy": 1e-6}
    ws = [f"{float(a) * u[b]:.3f}" for a, b in re.findall(r"noise: ([\d.]+) (\S+)", W)]
    st = re.findall(r"Stopped on peak -?([\d.]+) (\S+),", W)
    inv = re.findall(r"^  (invert|predict) +(\d+)", W, re.MULTILINE)
    comp = re.findall(r"Performed (\d+) iter", W)
    cpu = re.search(r"user ([\d.]+)", W)
    ss = [f"{float(a) * 1e3:.3f}" for a in re.findall(r"sigma ([\d.e+-]+) Jy", S)]
    beam_w = re.search(r"major=([\d.]+)'', minor=([\d.]+)''", W)
    beam_s = re.search(r'restoring beam ([\d.]+)" × ([\d.]+)"', S)
    print(
        n,
        "| WSClean: sigma",
        " ".join(ws),
        "stop",
        " ".join([f"{float(a) * u[b]:.3f}" for a, b in st][-1:]),
        "comp",
        " ".join(comp[-1:]),
        " ".join(f"{k} {v}" for k, v in inv),
        "cpu",
        cpu and cpu[1],
        "beam",
        "x".join(beam_w.groups()) if beam_w else "-",
        "| snelkat: sigma",
        " ".join(ss),
        *[
            f"comp {c} major {m}"
            for c, m in re.findall(r"(\d+) components, (\d+) major", S)
        ],
        *re.findall(r"stop (\w+)", S),
        "cpu",
        (re.search(r"user ([\d.]+)", S) or [0, "-"])[1],
        "beam",
        "x".join(beam_s.groups()) if beam_s else "-",
    )
