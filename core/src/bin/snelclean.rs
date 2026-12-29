// SPDX-License-Identifier: MIT
//! `snelclean`: a reference CLEAN imager for Measurement Sets with WSClean-like
//! flags (`research/gemclean.md`); the source build's front end of
//! [`snelkat_core::snelclean::cli`] (task G8, `research/g8-wheel.md`; the wheel's is
//! the console script over `snel._core.snelclean_main`).
//!
//! Copyright (C) 2026 Gijs Molenaar. Licensed under the MIT License;
//! see `LICENSES/MIT.txt`.

#[cfg(all(target_os = "linux", target_pointer_width = "64"))]
#[global_allocator]
static ALLOCATOR: snelkat_core::snelclean::host::HugePageAlloc =
    snelkat_core::snelclean::host::HugePageAlloc;

#[cfg(not(all(target_os = "linux", target_pointer_width = "64")))]
#[global_allocator]
static ALLOCATOR: snelkat_core::snelclean::host::CountingAlloc =
    snelkat_core::snelclean::host::CountingAlloc;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let code = snelkat_core::snelclean::cli::main(&args);
    if code != 0 {
        std::process::exit(code);
    }
}
