// SPDX-License-Identifier: MIT
//! Sort only the routing keys. The original index breaks ties, including
//! across worker boundaries. Construct each full record in final order.
use super::*;
use std::collections::BTreeSet;
use std::ops::Range;

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub(super) struct Key {
    tile: usize,
    start: i64,
    index: usize,
}

pub(super) fn overhead(n: usize, p: &Plan) -> u128 {
    let tiles = p.nu.div_ceil(SIDE) as u128 * p.nv.div_ceil(SIDE) as u128;
    let samples = n as u128;
    samples * size_of::<Key>() as u128
        + 64 * samples.min(p.nplanes as u128)
        + 48 * samples.min(tiles)
}

impl Key {
    pub(super) fn new<T: Real>(op: &Trial, index: usize) -> Self {
        let s = op.input.sample::<T>(index);
        let (o, p) = (op.options, op.plan);
        let (x, y, z) = coordinates(o, p, &s);
        let u = first(x, p.supp).rem_euclid(p.nu as i64) as usize;
        let v = first(y, p.supp).rem_euclid(p.nv as i64) as usize;
        Self {
            tile: (u / SIDE * SIDE) * p.nv + v / SIDE * SIDE,
            start: if o.do_wgridding { first(z, p.supp) } else { 0 },
            index,
        }
    }

    pub(super) fn record<T: Real>(self, op: &Trial, data: Option<VisData>) -> Record {
        let s = op.input.sample::<T>(self.index);
        let (o, p) = (op.options, op.plan);
        let (x, y, z) = coordinates(o, p, &s);
        let w = sign(o.flip_w) * s.w;
        let origin = cis(s.u * o.center_x
            + s.v * o.center_y
            + if o.do_wgridding { w * p.nshift } else { 0. });
        let u = first(x, p.supp).rem_euclid(p.nu as i64) as usize;
        let v = first(y, p.supp).rem_euclid(p.nv as i64) as usize;
        Record {
            tile: self.tile,
            start: self.start,
            index: self.index,
            local: (u % SIDE) * PITCH + v % SIDE,
            frac: [x, y, z].map(|c| fraction(c, p.supp)),
            value: if let Some(data) = data {
                origin * (data.get::<T>(s.index) * s.weight)
            } else {
                origin.conj() * s.weight
            },
            sum: C::default(),
        }
    }
}

fn coordinates(o: &Options, p: Plan, s: &Sample) -> (f64, f64, f64) {
    (
        sign(o.flip_u) * s.u * o.pixsize_x * p.nu as f64,
        sign(o.flip_v) * s.v * o.pixsize_y * p.nv as f64,
        if o.do_wgridding {
            sign(o.flip_w) * s.w / p.dw
        } else {
            0.
        },
    )
}

pub(super) fn sort(
    keys: &mut [Key],
    parallel: bool,
    starts: &mut Vec<i64>,
    tiles: &mut Vec<Range<usize>>,
) {
    if parallel {
        keys.par_sort_unstable();
    } else {
        keys.sort_unstable();
    }
    let mut unique = BTreeSet::new();
    let mut offset = 0;
    tiles.clear();
    for group in keys.chunk_by(|a, b| a.tile == b.tile) {
        for run in group.chunk_by(|a, b| a.start == b.start) {
            unique.insert(run[0].start);
        }
        tiles.push(offset..offset + group.len());
        offset += group.len();
    }
    starts.clear();
    starts.extend(unique);
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sparse_stable_stripes() {
        let mut r: Vec<_> = (0..10003)
            .map(|index| Key {
                tile: index * 137 % 31,
                start: ((index % 5) as i64 - 2) << 44,
                index,
            })
            .collect();
        let (mut starts, mut tiles) = (vec![], vec![]);
        sort(&mut r, true, &mut starts, &mut tiles);
        assert_eq!((starts.len(), tiles.len()), (5, 31));
        let key = |s: &Key| (s.tile, s.start, s.index);
        assert!(r.windows(2).all(|a| key(&a[0]) < key(&a[1])));
    }
}
