// SPDX-License-Identifier: MIT
//! One stable counting sort. Use sparse counters so a gap of a trillion
//! signed planes does not create a trillion buckets. Each contiguous stripe
//! has its own cursor per occupied key, assigned in input order.
use super::*;
use std::collections::{BTreeMap, BTreeSet, HashMap};

const STRIPES: usize = 16;
type Key = (usize, i64);
type Counts = HashMap<Key, usize>;

pub(super) fn overhead(n: usize, p: &Plan) -> u128 {
    let tiles = p.nu.div_ceil(SIDE) as u128 * p.nv.div_ceil(SIDE) as u128;
    let keys = tiles * p.nplanes as u128;
    let samples = n as u128;
    // Sparse stripe counters (including hash slack), prefix tree, unique
    // signed starts, tile cursors and active ranges. No per-plane copies.
    samples * size_of::<usize>() as u128
        + 128 * samples.min(keys.saturating_mul(STRIPES as u128))
        + 96 * samples.min(keys)
        + 64 * samples.min(p.nplanes as u128)
        + 48 * samples.min(tiles)
}

pub(super) fn sort(
    records: &mut [Record],
    parallel: bool,
    positions: &mut [usize],
    starts: &mut Vec<i64>,
    tiles: &mut Vec<std::ops::Range<usize>>,
) {
    let stride = records.len().div_ceil(STRIPES).max(256);
    let count = |chunk: &[Record]| {
        let mut map = Counts::new();
        for s in chunk {
            *map.entry((s.tile, s.start)).or_default() += 1;
        }
        map
    };
    let mut hist: Vec<_> = if parallel {
        records.par_chunks(stride).map(count).collect()
    } else {
        records.chunks(stride).map(count).collect()
    };
    let mut prefix = BTreeMap::<Key, usize>::new();
    for map in &hist {
        for (&key, &n) in map {
            *prefix.entry(key).or_default() += n;
        }
    }
    let mut unique = BTreeSet::new();
    let mut offset = 0;
    let mut last = None;
    tiles.clear();
    for (&(tile, start), n) in &mut prefix {
        unique.insert(start);
        let end = offset + *n;
        if last == Some(tile) {
            tiles.last_mut().unwrap().end = end;
        } else {
            tiles.push(offset..end);
            last = Some(tile);
        }
        *n = offset;
        offset = end;
    }
    starts.clear();
    starts.extend(unique);
    for map in &mut hist {
        for (key, n) in map {
            let cursor = prefix.get_mut(key).unwrap();
            let count = *n;
            *n = *cursor;
            *cursor += count;
        }
    }
    let assign = |((chunk, dst), map): ((&[Record], &mut [usize]), &mut Counts)| {
        for (s, d) in chunk.iter().zip(dst) {
            let next = map.get_mut(&(s.tile, s.start)).unwrap();
            *d = *next;
            *next += 1;
        }
    };
    if parallel {
        records
            .par_chunks(stride)
            .zip(positions.par_chunks_mut(stride))
            .zip(hist.par_iter_mut())
            .for_each(assign);
    } else {
        records
            .chunks(stride)
            .zip(positions.chunks_mut(stride))
            .zip(hist.iter_mut())
            .for_each(assign);
    }
    // Apply the permutation in-place, keeping only one sample array.
    for i in 0..records.len() {
        while positions[i] != i {
            let j = positions[i];
            records.swap(i, j);
            positions.swap(i, j);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sparse_stable_stripes() {
        let mut r: Vec<_> = (0..10003)
            .map(|index| Record {
                tile: index * 137 % 31,
                start: ((index % 5) as i64 - 2) << 44,
                index,
                local: 0,
                frac: [0.; 3],
                sum: C::default(),
                value: C::default(),
            })
            .collect();
        let mut ids = vec![0; r.len()];
        let (mut starts, mut tiles) = (vec![], vec![]);
        sort(&mut r, true, &mut ids, &mut starts, &mut tiles);
        assert_eq!((starts.len(), tiles.len()), (5, 31));
        let key = |s: &Record| (s.tile, s.start, s.index);
        assert!(r.windows(2).all(|a| key(&a[0]) < key(&a[1])));
    }
}
