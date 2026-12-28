// SPDX-License-Identifier: MIT
//! Baseline eligibility before a solve and phase referencing afterwards.
//! Compatibility contract: research/mit-spec-m12.md with both amendments.

use crate::jones::C64;
use crate::solve::Problem;

/// Does this cell provide a measurement of both parallel hands?
#[inline]
fn measured(p: &Problem<'_>, cell: usize) -> bool {
    let i = cell * 4;
    let d = i * 2;
    let xx = p.weights[i];
    let yy = p.weights[i + 3];
    // W7 permits a negative weight when the other hand outweighs it.
    p.flag[i..i + 4] == [0; 4]
        && xx != 0.0
        && yy != 0.0
        && xx + yy > 0.0
        && (p.data[d] != 0.0 || p.data[d + 1] != 0.0)
        && (p.data[d + 6] != 0.0 || p.data[d + 7] != 0.0)
}

/// Peel vertices below the cutoff. Each degree crosses the cutoff at most
/// once, so a vertex enters the removal queue at most once.
fn peel(
    graph: &[u64],
    width: usize,
    cut: usize,
    ok: &mut [bool],
    degree: &mut [usize],
    queue: &mut Vec<usize>,
) {
    for (a, row) in graph.chunks_exact(width).enumerate() {
        degree[a] = row.iter().map(|w| w.count_ones() as usize).sum();
        ok[a] = degree[a] >= cut;
        if !ok[a] && degree[a] != 0 {
            queue.push(a);
        }
    }
    while let Some(a) = queue.pop() {
        let row = &graph[a * width..(a + 1) * width];
        for (block, &bits) in row.iter().enumerate() {
            let mut neighbours = bits;
            while neighbours != 0 {
                let b = block * 64 + neighbours.trailing_zeros() as usize;
                neighbours &= neighbours - 1;
                if ok[b] {
                    degree[b] -= 1;
                    if degree[b] < cut {
                        ok[b] = false;
                        queue.push(b);
                    }
                }
            }
        }
    }
}

/// Return the surviving antennas in time, frequency, antenna order.
/// The caller supplies a validated problem. Solves group rows by time bin,
/// but direct calls can interleave bins. Collect all edges of a bin before
/// testing degrees, even when the bin occurs in several runs.
pub fn minblperant_ok(p: &Problem<'_>, minblperant: usize) -> Vec<bool> {
    let n = p.nant;
    let per_time = p.nfreq_bins * n;
    let mut ok = vec![minblperant == 0; p.ntime_bins * per_time];
    if minblperant == 0 || minblperant >= n || p.nrow == 0 || p.nchan == 0 {
        return ok;
    }

    let rows = 0..p.nrow;
    if p.time_bin.is_sorted() {
        fill_masks(p, minblperant, rows, &mut ok);
    } else {
        // Only reorder indices. Within a bin the edge set is order independent.
        let mut order: Vec<_> = rows.collect();
        order.sort_unstable_by_key(|&row| p.time_bin[row]);
        fill_masks(p, minblperant, order.into_iter(), &mut ok);
    }
    ok
}

fn fill_masks(p: &Problem<'_>, cut: usize, rows: impl Iterator<Item = usize>, ok: &mut [bool]) {
    let n = p.nant;
    let per_time = p.nfreq_bins * n;
    // One symmetric bit matrix per frequency bin, reused across times.
    // Multiple observations of the same edge set the same two bits.
    let width = n.div_ceil(64);
    let stride = n * width;
    let mut edges = vec![0u64; p.nfreq_bins * stride];
    let mut degree = vec![0; n];
    let mut queue = Vec::with_capacity(n);
    let mut rows = rows.peekable();
    while let Some(&first) = rows.peek() {
        let time = p.time_bin[first];
        edges.fill(0);
        while let Some(row) = rows.next_if(|&r| p.time_bin[r] == time) {
            let a = p.antenna1[row] as usize;
            let b = p.antenna2[row] as usize;
            if p.flag_row[row] != 0 || a == b {
                continue;
            }
            let ab = a * width + b / 64;
            let ba = b * width + a / 64;
            let bit_b = 1u64 << (b % 64);
            let bit_a = 1u64 << (a % 64);
            for (ch, &freq) in p.freq_bin.iter().enumerate() {
                let offset = freq as usize * stride;
                if edges[offset + ab] & bit_b == 0 && measured(p, row * p.nchan + ch) {
                    edges[offset + ab] |= bit_b;
                    edges[offset + ba] |= bit_a;
                }
                if p.nfreq_bins == 1 && edges[ab] & bit_b != 0 {
                    break;
                }
            }
        }
        let start = time as usize * per_time;
        let masks = ok[start..start + per_time].chunks_exact_mut(n);
        for (graph, mask) in edges.chunks_exact(stride).zip(masks) {
            peel(graph, width, cut, mask, &mut degree, &mut queue);
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Flex,
    Strict,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Reference {
    pub refant: Vec<i32>,
    pub used_alternate: bool,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Error(pub String);

fn distance_squared(xyz: &[f64], a: usize, b: usize) -> f64 {
    let dx = xyz[3 * a] - xyz[3 * b];
    let dy = xyz[3 * a + 1] - xyz[3 * b + 1];
    let dz = xyz[3 * a + 2] - xyz[3 * b + 2];
    (dx * dx + dy * dy) + dz * dz
}

struct Hands {
    span: usize,
    channels: usize,
    required: usize,
}

impl Hands {
    fn usable(&self, flags: &[bool], a: usize) -> bool {
        flags[a * self.span..(a + 1) * self.span]
            .chunks_exact(self.channels)
            .take(self.required)
            .all(|hand| hand.contains(&false))
    }
}

fn select(
    flags: &[bool],
    previous: Option<(&[bool], usize)>,
    hands: &Hands,
    positions: &[f64],
    refs: &[usize],
    mode: Mode,
) -> Option<usize> {
    if mode == Mode::Strict {
        return hands.usable(flags, refs[0]).then_some(refs[0]);
    }
    let eligible = |&a: &usize| {
        hands.usable(flags, a) && previous.is_none_or(|(past, _)| hands.usable(past, a))
    };
    // Try the primary even after a switch. Only fall back to geometry
    // after exhausting the previous winner and all explicit preferences.
    let mut ordered = std::iter::once(refs[0])
        .chain(previous.map(|(_, id)| id))
        .chain(refs[1..].iter().copied());
    ordered.find(eligible).or_else(|| {
        let origin = refs[refs.len() - 1];
        (0..positions.len() / 3)
            .filter(eligible)
            .map(|a| (a, distance_squared(positions, origin, a)))
            .min_by(|x, y| x.1.total_cmp(&y.1))
            .map(|(a, _)| a) // first minimum in ascending antenna order
    })
}

fn phase(g: C64, flagged: bool) -> C64 {
    let length = g.re.hypot(g.im);
    if flagged || length < f64::from(f32::EPSILON) {
        C64::new(1.0, 0.0)
    } else {
        C64::new(g.re / length, g.im / length)
    }
}

#[inline]
fn divide(g: C64, by: C64) -> C64 {
    let norm = by.re * by.re + by.im * by.im;
    C64::new(
        (g.re * by.re + g.im * by.im) / norm,
        (g.im * by.re - g.re * by.im) / norm,
    )
}

/// Reference a window in place, in time, antenna, hand, channel order.
/// Positions are finite xyz triples in antenna order. A failed interval
/// retains its gains and cannot become the anchor for a later interval.
#[allow(clippy::too_many_arguments)]
pub fn apply_refant(
    gains: &mut [C64],
    flags: &mut [bool],
    ntime: usize,
    nant: usize,
    npar: usize,
    nchan: usize,
    positions: &[f64],
    refants: &[usize],
    mode: Mode,
) -> Result<Reference, Error> {
    if refants.is_empty() || refants.iter().any(|&a| a >= nant) {
        return Err(Error("refant list empty or out of range".into()));
    }
    if !matches!(npar, 1 | 2) || nchan == 0 {
        return Err(Error("npar must be 1 or 2 and nchan positive".into()));
    }
    let count = [nant, npar, nchan]
        .into_iter()
        .try_fold(ntime, usize::checked_mul);
    if count != Some(gains.len())
        || flags.len() != gains.len()
        || nant.checked_mul(3) != Some(positions.len())
    {
        return Err(Error(
            "gain, flag or position length does not match dimensions".into(),
        ));
    }
    let mut result = Reference {
        refant: Vec::with_capacity(ntime),
        used_alternate: false,
    };
    if ntime == 0 {
        return Ok(result);
    }

    let span = npar * nchan;
    // W17 applies to the input window, before any failures change its flags:
    // hand 0 is mandatory. Hand 1 participates in selection if present
    // anywhere in the input window. Rotation always covers both.
    let second = npar == 2
        && flags
            .chunks_exact(span)
            .any(|pair| pair[nchan..].contains(&false));
    let hands = Hands {
        span,
        channels: nchan,
        required: 1 + usize::from(second),
    };
    let step = nant * span;
    let mut factors = Vec::with_capacity(span);
    let mut last: Option<(usize, usize)> = None;
    for start in (0..gains.len()).step_by(step) {
        let now = &flags[start..start + step];
        let past = last.map(|(s, a)| (&flags[s..s + step], a));
        let Some(a) = select(now, past, &hands, positions, refants, mode) else {
            flags[start..start + step].fill(true);
            result.refant.push(-1);
            continue;
        };

        // Capture all factors before rotating the selected antenna itself.
        // On the first success there is no second division, even by 1+0i:
        // that division can change the sign of an exact zero.
        factors.clear();
        for i in a * span..(a + 1) * span {
            let p = phase(gains[start + i], now[i]);
            factors.push(match last {
                None => p,
                Some((s, _)) => divide(p, phase(gains[s + i], flags[s + i])),
            });
        }
        for antenna in gains[start..start + step].chunks_exact_mut(span) {
            for (gain, &factor) in antenna.iter_mut().zip(&factors) {
                *gain = divide(*gain, factor);
            }
        }
        result.refant.push(a as i32);
        result.used_alternate |= a != refants[0];
        last = Some((start, a));
    }
    Ok(result)
}
