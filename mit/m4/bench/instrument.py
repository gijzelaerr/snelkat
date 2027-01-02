# SPDX-License-Identifier: MIT
"""Build inputs for a disposable, timers-only copy of the M4 library."""

import shutil
from pathlib import Path

ROOT = Path("target/r4-timers")
STAGES = (
    "prepare",
    "field",
    "taps",
    "sort",
    "bins",
    "apply",
    "tiles",
    "fft",
    "transpose",
    "screens",
    "buffers",
    "finish",
    "fft_setup",
    "nodes",
)


def insert(source, start, end, stage, count=1):
    """Place a clock before each anchor. Never replace the work between them."""
    if source.count(start) != count or source.count(end) != count:
        raise ValueError(f"timer anchors changed for {stage}")
    begin = "let r4_start = std::time::Instant::now();\n"
    stop = f"crate::r4_stop({STAGES.index(stage)}, r4_start);\n"
    return source.replace(start, begin + start).replace(end, stop + end)


def timed(name, original):
    src = original
    if name == "src/lib.rs":
        src = insert(
            src,
            "let op =\n            control::planner::prepare",
            "if let Some(out) = dirty {\n            control::tiled",
            "prepare",
        )
        src = insert(
            src,
            "let op = control::planner::prepare",
            "control::tiled::predict",
            "prepare",
        )
        src += """
use std::sync::atomic::{AtomicU64, Ordering};
static STATS: [AtomicU64; COUNT] = [const { AtomicU64::new(0) }; COUNT];
fn r4_stop(stage: usize, start: std::time::Instant) {
    STATS[stage].fetch_add(start.elapsed().as_nanos() as u64, Ordering::Relaxed);
}
#[no_mangle]
pub extern "C" fn r4_read(stage: usize) -> u64 {
    STATS[stage].swap(0, Ordering::Relaxed)
}
""".replace("COUNT", str(len(STAGES)))
    elif name == "src/control.rs":
        src = insert(
            src,
            "\n    let k = kernel_row(p.kernel_index).ok_or",
            "let mut diag = Diagnostics {",
            "nodes",
        )
        src = insert(src, "let mut diag = Diagnostics {", "Ok((pixels, diag))", "field")
    elif name == "src/control/tiled.rs":
        src = insert(src, "let windows: Vec<_>", "let mut copies =", "taps")
        src = insert(src, "let mut copies =", "Self {\n            windows,", "sort")
        src = insert(src, "let t = plane[0].0;", "let apply = |", "bins")
        src = insert(src, "let apply = |", "\n}\n\nfn gather(", "apply")
        src = insert(src, "let read = |", "\n}\n\npub(crate) fn invert", "apply")
        src = insert(
            src,
            "let values: Vec<_> = op",
            "let mut grid = Grid::new(op.plan);\n        let mut bins",
            "finish",
        )
        src = insert(
            src,
            "let mut grid = Grid::new(op.plan);",
            "let mut transform =",
            "buffers",
            2,
        )
        src = insert(
            src, "let mut transform =", "for plane in s.planes()", "fft_setup", 2
        )
        src = insert(
            src,
            "for ((dst, sum), p)",
            "\n    });\n    Ok(())\n}\n\npub(crate) fn predict",
            "finish",
        )
        src = insert(
            src,
            "out.fill(",
            "\n    });\n    Ok(())\n}\n\npub(crate) fn available",
            "finish",
        )
    elif name == "src/control/plane.rs":
        src = insert(
            src, "for (i, row) in", "\n    }\n    pub(super) fn invert", "transpose"
        )
        prefix, inv = src.split("pub(super) fn invert")
        inv, pred = inv.split("pub(super) fn predict")
        u, v = "self.u\n", "self.v\n"
        inv = insert(inv, "grid.read(", v, "tiles")
        inv = insert(inv, v, "self.transpose(true)", "fft")
        inv = insert(inv, u, "let o = op.options;", "fft")
        inv = insert(inv, "let o = op.options;", "\n    }\n", "screens")
        pred = insert(pred, "self.columns.fill(", u, "screens")
        pred = insert(pred, u, "self.transpose(false)", "fft")
        pred = insert(pred, v, "grid.write(", "fft")
        pred = insert(pred, "grid.write(", "\n    }\n}\n#[cfg(test)]", "tiles")
        src = prefix + "pub(super) fn invert" + inv + "pub(super) fn predict" + pred
    return src


if __name__ == "__main__":
    # Deliberately list the inputs. No edits in src/, no feature on the library.
    for name in (
        "Cargo.toml",
        "Cargo.lock",
        "_core.py",
        "stub/Cargo.toml",
        "stub/src/lib.rs",
        "src/execution.rs",
        "src/ffi_wgridder.rs",
        "src/control/planner.rs",
    ):
        target = ROOT / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(name, target)
    for name in (
        "src/lib.rs",
        "src/control.rs",
        "src/control/tiled.rs",
        "src/control/plane.rs",
    ):
        source = Path(name).read_text(encoding="utf8")
        (ROOT / name).write_text(timed(name, source), encoding="utf8")
