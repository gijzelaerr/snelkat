// SPDX-License-Identifier: MIT
//! Where channels sit on the frequency axis of a delay FFT (issue #739,
//! `research/wrong-results-090.md`).
//!
//! An FFT over channels takes channel `k` to be at `f0 + k df`. The delay
//! solves used `df = freq[1] - freq[0]` without looking at the other
//! channels, so a gap, a shorter last channel (`snel split`'s remainder) or
//! a repeated frequency gave a wrong delay, or an infinite one, unflagged.
//! Here every channel gets the slot of the axis that its own frequency says.

/// More slots than this per channel is not one window (and not memory to
/// spend on an FFT).
const MAX_SPAN: usize = 64;
/// A channel sits within this many spacings of its slot: 11 degrees of phase
/// at the longest delay the axis tells.
const SLOT_ERROR: f64 = 1. / 16.;
/// The most slots per spacing; 8 always meet `SLOT_ERROR`.
const MAX_OVER: usize = 8;
/// An evenly spaced window has no channel further than this from its slot.
const EVEN_ERROR: f64 = 0.1;

/// The axis of some channels: channel `i` of them is at slot `slots[i]`
/// (`i` itself when `even`), `delta` (Hz, signed) apart. `over` slots make
/// one channel spacing, so a delay is looked for within
/// `1 / (2 over |delta|)` of 0: `over` times further out, where the finer
/// slots reach too, the same channels give nearly the same peak again.
#[derive(Clone, Debug, PartialEq)]
pub struct Axis {
    pub delta: f64,
    pub span: usize,
    pub over: usize,
    slots: Option<Vec<usize>>,
}

impl Axis {
    /// The channels are evenly spaced: slot `i` holds channel `i`.
    pub fn even(&self) -> bool {
        self.slots.is_none()
    }

    pub fn slot(&self, i: usize) -> usize {
        self.slots.as_ref().map_or(i, |s| s[i])
    }
}

/// Whether `freq` can be the channels of one window: finite, and strictly
/// increasing or strictly decreasing.
pub fn check(freq: &[f64]) -> Result<(), &'static str> {
    if freq.iter().any(|f| !f.is_finite()) {
        return Err("channel frequencies must be finite");
    }
    let up = freq.len() > 1 && freq[1] > freq[0];
    let ordered = |w: &[f64]| if up { w[1] > w[0] } else { w[1] < w[0] };
    if !freq.windows(2).all(ordered) {
        return Err(
            "channel frequencies must increase or decrease from channel to channel, \
                    without repeats",
        );
    }
    Ok(())
}

/// The axis of the channels at `freq` (checked by `check`), `delta` the
/// spacing of the window's first two channels.
///
/// They are even when channel `k` is within `0.01 + 1e-4 k` channels, and
/// never more than `EVEN_ERROR`, of `freq[0] + k delta`: 0.01 of a channel is
/// at most 1.8 degrees of phase at the longest delay the channels can tell,
/// `1 / (2 delta)`, and a spacing off by 1e-4 scales the delay by 1e-4. Then
/// `delta` and the slots are what they always were. Otherwise the spacing is
/// the (lower) median of the sizes, the same whichever way the channels run,
/// and it is cut into the fewest slots, to `MAX_OVER`, that put every channel
/// within `SLOT_ERROR` spacings of its own.
pub fn axis(freq: &[f64], delta: f64) -> Result<Axis, &'static str> {
    let off = |(k, f): (usize, &f64)| ((f - freq[0]) / delta - k as f64).abs();
    let even = |(k, f): (usize, &f64)| off((k, f)) <= (0.01 + 1e-4 * k as f64).min(EVEN_ERROR);
    if freq.iter().enumerate().all(even) {
        return Ok(Axis {
            delta,
            span: freq.len(),
            over: 1,
            slots: None,
        });
    }
    let mut steps: Vec<f64> = freq.windows(2).map(|w| (w[1] - w[0]).abs()).collect();
    steps.sort_by(f64::total_cmp);
    let spacing = steps[(steps.len() - 1) / 2].copysign(delta);
    let at: Vec<f64> = freq.iter().map(|f| (f - freq[0]) / spacing).collect();
    if at[at.len() - 1].round() >= (MAX_SPAN * freq.len()) as f64 {
        return Err("the channels are too far apart for one delay: solve each part on its own");
    }
    let near = |m: usize| {
        let m = m as f64;
        at.iter()
            .all(|x| (x * m - (x * m).round()).abs() <= SLOT_ERROR * m)
    };
    let over = (1..MAX_OVER).find(|&m| near(m)).unwrap_or(MAX_OVER);
    let slots: Vec<usize> = at
        .iter()
        .map(|x| (x * over as f64).round() as usize)
        .collect();
    Ok(Axis {
        delta: spacing / over as f64,
        span: slots[slots.len() - 1] + 1,
        over,
        slots: Some(slots),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn grid(n: usize, df: f64) -> Vec<f64> {
        (0..n).map(|k| 856e6 + k as f64 * df).collect()
    }

    #[test]
    fn an_even_window_keeps_its_spacing_and_slots() {
        for df in [26_123.046_875, -208_984.375] {
            let f = grid(4096, df);
            let a = axis(&f, f[1] - f[0]).unwrap();
            assert!(a.even() && a.delta == f[1] - f[0] && a.span == 4096);
            // frequencies rounded to 0.1 Hz are still even
            let r: Vec<f64> = f.iter().map(|x| (x * 10.).round() / 10.).collect();
            assert!(axis(&r, r[1] - r[0]).unwrap().even());
        }
    }

    #[test]
    fn a_gap_and_a_short_last_channel_get_their_own_slots() {
        for df in [1e6, -1e6] {
            let mut f = grid(8, df);
            f[1..].iter_mut().for_each(|x| *x += 3. * df);
            let a = axis(&f, f[1] - f[0]).unwrap();
            assert!(!a.even() && a.delta == df && a.span == 11);
            assert_eq!((a.slot(0), a.slot(1), a.slot(7)), (0, 4, 10));
            let mut f = grid(8, df);
            f[7] -= df / 3.;
            let a = axis(&f, f[1] - f[0]).unwrap();
            assert!(!a.even() && a.over == 3 && a.span == 21 && a.slot(7) == 20);
        }
    }

    #[test]
    fn the_axis_is_the_same_whichever_way_the_channels_run() {
        for steps in [vec![3., 9.], vec![1., 1., 2.5, 1.], vec![10., 1., 10., 4.]] {
            let mut up = vec![1e3];
            steps.iter().for_each(|s| up.push(up[up.len() - 1] + s));
            let down: Vec<f64> = up.iter().rev().copied().collect();
            let (a, b) = (
                axis(&up, up[1] - up[0]).unwrap(),
                axis(&down, down[1] - down[0]).unwrap(),
            );
            assert!(a.delta == -b.delta && a.over == b.over, "{steps:?}");
            for (f, a) in [(&up, &a), (&down, &b)] {
                for (i, x) in f.iter().enumerate() {
                    let off = (x - f[0]) / a.delta - a.slot(i) as f64;
                    assert!(off.abs() <= SLOT_ERROR * a.over as f64, "{steps:?}");
                }
            }
        }
        // three channels at 1000, 1003 and 1012 each have their own slot
        let a = axis(&[1000., 1003., 1012.], 3.).unwrap();
        assert_eq!((a.slot(0), a.slot(1), a.slot(2)), (0, 1, 4));
    }

    #[test]
    fn a_missing_channel_shows_however_far_up_the_window() {
        for gap in [1, 9_899, 9_901, 65_000] {
            let mut f = grid(65_536, 26_123.046_875);
            f[gap..].iter_mut().for_each(|x| *x += 26_123.046_875);
            let a = axis(&f, 26_123.046_875).unwrap();
            assert!(!a.even() && a.over == 1 && a.slot(gap) == gap + 1);
        }
    }

    #[test]
    fn windows_that_are_none_are_refused() {
        assert!(check(&[1., 2., 3.]).is_ok() && check(&[3., 2., 1.]).is_ok());
        assert!(check(&[1.]).is_ok());
        for bad in [
            vec![1., 1., 2.],
            vec![1., 2., 2.],
            vec![1., 3., 2.],
            vec![1., f64::NAN, 3.],
            vec![f64::INFINITY; 3],
        ] {
            assert!(check(&bad).is_err(), "{bad:?}");
        }
        assert!(axis(&[0., 1., 2., 1e6], 1.).is_err());
    }
}
