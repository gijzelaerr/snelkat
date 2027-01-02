// SPDX-License-Identifier: MIT
//! Only compiled into the disposable attribution build. One caller at a time.
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering::Relaxed};
use std::time::Instant;

const N: usize = 64;
const WORKERS: usize = 4;
static LOAD: [AtomicU64; 3] = [const { AtomicU64::new(0) }; 3];

// Even perfect scheduling cannot split the largest tile in each batch.
pub fn batch(ranges: &[std::ops::Range<usize>]) {
    let total = ranges.iter().map(|r| r.len()).sum::<usize>();
    let largest = ranges.iter().map(|r| r.len()).max().unwrap();
    let lanes = rayon::current_num_threads();
    for (i, value) in [total, largest, largest.max(total.div_ceil(lanes))]
        .into_iter()
        .enumerate()
    {
        LOAD[i].fetch_add(value as u64, Relaxed);
    }
}

#[no_mangle]
pub extern "C" fn m4_load(index: usize) -> u64 {
    LOAD[index].swap(0, Relaxed)
}

#[repr(align(128))]
struct Slot {
    tag: AtomicUsize,
    totals: [AtomicU64; N],
    calls: [AtomicU64; N],
    longest: [AtomicU64; N],
}
static SLOTS: [Slot; WORKERS + 1] = [const {
    Slot {
        tag: AtomicUsize::new(0),
        totals: [const { AtomicU64::new(0) }; N],
        calls: [const { AtomicU64::new(0) }; N],
        longest: [const { AtomicU64::new(0) }; N],
    }
}; WORKERS + 1];

pub struct Span {
    slot: &'static Slot,
    index: usize,
    previous: usize,
    start: Instant,
}

fn begin(slot: &'static Slot, index: usize) -> Span {
    let previous = slot.tag.swap(index, Relaxed);
    Span {
        slot,
        index,
        previous,
        start: Instant::now(),
    }
}
pub fn wall(index: usize) -> Span {
    begin(&SLOTS[0], index)
}
pub fn task(index: usize) -> Span {
    begin(&SLOTS[1 + rayon::current_thread_index().unwrap()], index)
}
impl Drop for Span {
    fn drop(&mut self) {
        let ns = self.start.elapsed().as_nanos() as u64;
        self.slot.tag.store(self.previous, Relaxed);
        self.slot.totals[self.index].fetch_add(ns, Relaxed);
        self.slot.calls[self.index].fetch_add(1, Relaxed);
        self.slot.longest[self.index].fetch_max(ns, Relaxed);
    }
}

// Periodic statistical profiler. Return the current parent and each worker's
// active leaf in separate bytes. No stacks or installed code are inspected.
#[no_mangle]
pub extern "C" fn m4_sample() -> u64 {
    let mut sample = 0;
    for (i, slot) in SLOTS.iter().enumerate() {
        sample |= (slot.tag.load(Relaxed) as u64) << (i * 8);
    }
    sample
}

#[no_mangle]
pub extern "C" fn m4_read(slot: usize, index: usize, field: usize) -> u64 {
    let s = &SLOTS[slot];
    let stats = match field {
        0 => &s.totals,
        1 => &s.calls,
        _ => &s.longest,
    };
    stats[index].swap(0, Relaxed)
}
