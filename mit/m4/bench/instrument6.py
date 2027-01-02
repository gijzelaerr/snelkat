# SPDX-License-Identifier: MIT
"""Explicit --timers opt-in. Construct a private copy, never patch the library."""

import argparse
import shutil
from pathlib import Path

ROOT = Path("target/observe6")
STAGES = [
    "outside",
    "checks",
    "geometry",
    "plan",
    "response",
    "build",
    "field_alloc",
    "field",
    "schedule",
    "planes",
    "fft_setup",
    "allocate",
    "records",
    "sort",
    "prefix",
    "permute",
    "histogram",
    "assign",
    "bins",
    "zero",
    "staging",
    "dispatch",
    "flush",
    "packet",
    "rows",
    "row_fft",
    "row_zero",
    "columns",
    "load",
    "column_fft",
    "store",
    "phase",
    "restart",
    "advance",
    "image",
    "accumulate",
    "embed",
    "padding",
    "finish",
    "release",
    "scan",
]


def begin(label, task=False):
    method = "task" if task else "wall"
    i = STAGES.index(label)
    assert 0 < i < 64
    return f"\nlet _{label} = crate::monitor6::{method}({i});\n"


def stop(label):
    return f"\ndrop(_{label});\n"


def insert(s, at, code, *, after=False, count=1):
    if s.count(at) != count:
        raise ValueError(f"expected {count} occurrences of {at!r}, found {s.count(at)}")
    return s.replace(at, at + code if after else code + at)


def span(s, label, start, end, *, task=False, count=1):
    s = insert(s, start, begin(label, task), count=count)
    return insert(s, end, stop(label), count=count)


def enclose(s, label, line, *, task=False, count=1):
    return insert(s, line, begin(label, task), count=count).replace(
        line, line + stop(label)
    )


def plan(s):
    s = insert(
        s, "for s in input.samples::<T>() {\n                    let t", begin("scan")
    )
    s = span(
        s,
        "checks",
        "for (r, row) in self.uvw",
        "let mut p = Plan {\n            wmin_d:",
    )
    s = enclose(s, "geometry", "let (base, uv) = input.geometry::<T>(o)?;")
    s = insert(s, "let mut centers = Centers::default();", begin("plan"))
    return enclose(s, "response", "(op.pixels, d) = response::cached::<T>(o, p)?;")


def response(s):
    s = insert(s, "let k = kernel_row(p.kernel_index)", begin("build"))
    s = span(s, "field_alloc", "let mut pixels = tiled::reserve", "let empty = ||")
    return insert(s, "let mut d = empty();", begin("field", True))


def sort(s):
    s = insert(s, "let mut map = Counts::new();", begin("histogram", True))
    s = span(s, "prefix", "let mut prefix =", "let assign = |")
    s = insert(s, "for (s, d) in chunk.iter()", begin("assign", True))
    return insert(s, "for i in 0..records.len() {", begin("permute"))


def tiles(s):
    s = insert(s, "let mut rest =", "\ncrate::monitor6::batch(batch);\n")
    s = span(s, "records", "self.records.clear();", "if self.records.is_empty()")
    s = span(s, "sort", "counting::sort(", "true\n    }\n    fn visit")
    s = span(s, "bins", "self.groups.clear();", "f(self, t);")
    s = insert(s, "active.fill(false);", begin("bins"))
    s = enclose(s, "zero", "grid.fill(Z::zero());")
    s = span(s, "staging", "let mut rest =", "let run =")
    s = span(
        s,
        "dispatch",
        "if self.parallel && batch.len()",
        "if SPREAD {\n                for (range,",
    )
    s = insert(s, "for (range, buf) in batch", begin("flush"))
    s = span(s, "schedule", "let mut s = Schedule::<T>", "let mut transform =", count=2)
    s = insert(s, begin("schedule"), "\nlet _release;\n", count=2)
    s = insert(s, "let mut transform =", begin("planes"), count=2)
    s = insert(s, "s.parallel)?;", stop("planes"), after=True, count=2)
    s = span(
        s,
        "allocate",
        "let stride = plane::sum_width",
        "out.fill(T::zero());\n        let mut source",
    )
    s = enclose(s, "zero", "out.fill(T::zero());", count=2)
    s = enclose(s, "zero", "out.fill(Z::zero());")
    s = insert(s, "for ((dst, parts), p)", begin("finish"))
    s = insert(
        s,
        "*dst = T::of((high + parts[0]) * p.scale);\n        }",
        stop("finish"),
        after=True,
    )
    s = insert(s, "for x in &s.records {", begin("finish"))
    # Declared before buffers, started just before Rust drops them in reverse order.
    return insert(s, "Ok(())\n    })", begin("release").replace("let ", ""), count=2)


def plane(s):
    s = span(
        s,
        "load",
        "for i in 0..height {\n                let row = self.base.add(i * self.pitch + start);\n                for j in 0..width {\n                    strip",
        "fft.process_with_scratch(strip",
        task=True,
    )
    s = enclose(
        s,
        "column_fft",
        "fft.process_with_scratch(strip, &mut work.scratch);",
        task=True,
    )
    s = insert(
        s,
        "for i in 0..height {\n                let row = self.base.add(i * self.pitch + start);\n                for j in 0..width {\n                    *row",
        begin("store", True),
    )
    s = span(s, "fft_setup", "let mut planner = FftPlanner", "let count = if parallel")
    s = insert(s, "let bands = Columns::bands", begin("columns"))
    s = insert(s, "let nv = self.v.len();", begin("rows"))
    s = enclose(s, "row_zero", "row[ny / 2..nv - ny / 2].fill(Z::zero());", task=True)
    s = enclose(
        s, "row_fft", "fft.process_with_scratch(row, &mut w.scratch);", task=True
    )
    s = insert(s, "let sensitive = planner::sensitive", begin("phase"))
    s = insert(s, "if advance {", begin("advance", True), after=True)
    s = insert(s, "for (j, a) in row.iter_mut()", begin("restart", True))
    s = insert(s, "let (nu, nv) = (op.plan.nu, op.plan.nv);", begin("image"), count=2)
    s = insert(s, "let start = (nu - o.nx", begin("accumulate", True))
    s = insert(s, "if i >= o.nx {", begin("padding", True), after=True)
    s = insert(s, "for j in 0..o.ny {", begin("embed", True))
    return insert(
        s, "self.columns(o.ny);\n        self.rows(o.ny, true);", stop("image")
    )


def packets(s):
    return insert(s, "if self.vector {", begin("packet", True), after=True)


def generate():
    for name in (
        "Cargo.toml",
        "Cargo.lock",
        "stub/Cargo.toml",
        "stub/src/lib.rs",
        "_core.py",
    ):
        dst = ROOT / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(name, dst)
    for name, instrument in {
        "lib": lambda s: s + "\nmod monitor6;\n",
        "control": None,
        "execution": None,
        "ffi_wgridder": None,
        "control/tiled": tiles,
        "control/plane": plane,
        "control/planner": plan,
        "control/counting": sort,
        "control/packets": packets,
        "control/response": response,
    }.items():
        src = Path("src", name + ".rs")
        dst = ROOT / src
        dst.parent.mkdir(exist_ok=True, parents=True)
        text = src.read_text(encoding="utf8")
        dst.write_text(instrument(text) if instrument else text, encoding="utf8")
    shutil.copyfile("bench/monitor6.rs", ROOT / "src/monitor6.rs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--timers", action="store_true")
    if parser.parse_args().timers:
        generate()
