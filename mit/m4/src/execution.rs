// SPDX-License-Identifier: MIT
//! Local experiments only. The calling thread chooses both arithmetic and budget.
use super::*;
use std::cell::{Cell, RefCell};

#[repr(u32)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Engine {
    #[default]
    Control,
    PlannedControl,
    PlaneOrder,
    Tiles,
    Simd,
}

thread_local! {
    static MODE: Cell<Engine> = const { Cell::new(Engine::Control) };
    static BUDGET: Cell<usize> = const { Cell::new(8_usize.saturating_mul(1 << 30)) };
    static POOL: RefCell<Option<rayon::ThreadPool>> = const { RefCell::new(None) };
    static LAST: Cell<[f64; 12]> = const { Cell::new([0.; 12]) };
}
pub(crate) fn current() -> Engine {
    MODE.get()
}
impl Engine {
    pub(crate) fn budget(self) -> usize {
        BUDGET.get()
    }
}

/// Limit working-array estimates for automatic and forced trial operators
/// on this caller thread. The unplanned scalar reference stays independent.
pub fn with_budget<R>(bytes: usize, f: impl FnOnce() -> R) -> R {
    struct Restore(usize);
    impl Drop for Restore {
        fn drop(&mut self) {
            BUDGET.set(self.0);
        }
    }
    let _restore = Restore(BUDGET.replace(bytes));
    f()
}

pub fn with_engine<R>(engine: Engine, f: impl FnOnce() -> R) -> R {
    struct Restore(Engine);
    impl Drop for Restore {
        fn drop(&mut self) {
            MODE.set(self.0);
        }
    }
    let _restore = Restore(MODE.replace(engine));
    f()
}

pub(crate) fn install<R: Send>(f: impl FnOnce() -> R + Send) -> R {
    POOL.with_borrow(|pool| match pool {
        Some(pool) => pool.install(f),
        None => f(),
    })
}

// Internal experiment switch for the standalone ctypes harness. Return actual
// pool size, or zero on failure. No new options or fields in the public ABI.
#[no_mangle]
pub extern "C" fn m4_experiment(mode: u32, workers: usize) -> usize {
    let engine = match mode {
        0 => Engine::Control,
        1 => Engine::PlannedControl,
        2 => Engine::PlaneOrder,
        3 => Engine::Tiles,
        4 => Engine::Simd,
        _ => return 0,
    };
    if workers == 0 || workers > 1024 {
        return 0;
    }
    let n = if matches!(engine, Engine::Tiles | Engine::Simd) {
        let Ok(pool) = rayon::ThreadPoolBuilder::new().num_threads(workers).build() else {
            return 0;
        };
        let n = pool.current_num_threads();
        POOL.replace(Some(pool));
        n
    } else {
        POOL.replace(None);
        1
    };
    MODE.set(engine);
    LAST.set([0.; 12]);
    n
}

#[no_mangle]
pub extern "C" fn m4_engine() -> u32 {
    match current() {
        Engine::Simd if !control::tiled::available() => Engine::Tiles as u32,
        engine => engine as u32,
    }
}

pub(crate) fn record(e: Estimate, d: Diagnostics) {
    LAST.set([
        e.occupied as f64,
        e.updates as f64,
        e.bytes as f64,
        e.cost as f64,
        d.min_product,
        d.perimeter_inverse,
        d.perimeter_pixel.0 as f64,
        d.perimeter_pixel.1 as f64,
        d.field_inverse,
        d.max_division,
        d.max_relative_change,
        f64::from(current() == Engine::Simd && control::tiled::available()),
    ]);
}
#[no_mangle]
pub extern "C" fn m4_diagnostic(i: usize) -> f64 {
    LAST.get().get(i).copied().unwrap_or(f64::NAN)
}

#[no_mangle]
pub extern "C" fn m4_budget(bytes: usize) {
    BUDGET.set(bytes);
}
