"""How far repeats of one command differ: distinct images, and the range of each number that truth.py prints.

python repeat.py WORKDIR w|s ARM      (reads WORKDIR/o/TOOL/ARM-<k>-*.fits)
"""

import re
import subprocess
import sys
from pathlib import Path

from astropy.io import fits

work, tool, arm = sys.argv[1:]
logs = [
    p
    for p in Path(work, "o", tool).glob(f"{arm}-*.log")
    if p.stem[len(arm) + 1 :].isdigit()
]
names = sorted((p.stem for p in logs), key=lambda s: int(s.rsplit("-", 1)[1]))


def load(name, kind):
    return fits.getdata(f"{work}/o/{tool}/{name}-{kind}.fits").squeeze()


distinct = {
    kind: len({load(n, kind).tobytes() for n in names})
    for kind in ("dirty", "model", "residual", "image")
}
first = load(names[0], "image").astype(float)
apart = max(abs(load(n, "image") - first).max() for n in names) * 1e3
dirty = load(names[0], "dirty").astype(float)
grid = max(abs(load(n, "dirty") - dirty).max() for n in names) / abs(dirty).max()
print(
    f"{'WSClean' if tool == 'w' else 'snelkat'} {arm}: {len(names)} runs; distinct files {distinct}"
)
print(
    f"  largest pixel difference from run 1: dirty {grid:.1e} of its peak, restored image {apart:.2g} mJy"
)
text = subprocess.run(
    [
        sys.executable,
        Path(__file__).with_name("truth.py"),
        work,
        *(f"E:{tool}/{n}" for n in names),
    ],
    capture_output=True,
    text=True,
    check=True,
).stdout
fields = {
    "residual rms": r"resid rms (\S+)",
    "image-truth rms": r"image-truth rms (\S+)",
    "max": r"max (\S+)",
    "ratio median": r"median (\S+)",
    "ratio scatter": r"scatter (\S+)",
}
parts = []
for key, pattern in fields.items():
    v = sorted(re.findall(pattern, text), key=float)
    parts.append(f"{key} {v[0]}" + (f" to {v[-1]}" if v[-1] != v[0] else ""))
counts = [
    int(
        (
            re.findall(r"Performed (\d+) iter", t)
            or re.findall(r"(\d+) components, \d+ major", t)
        )[-1]
    )
    for t in ((Path(work, "o", tool) / f"{n}.log").read_text() for n in names)
]
print("  " + "; ".join(parts) + f"; components {min(counts)} to {max(counts)}")
