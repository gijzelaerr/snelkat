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

/// The axis of some channels: channel `i` of them is at slot `slots[i]`
/// (`i` itself when `even`), `delta` (Hz, signed) apart.
#[derive(Clone, Debug, PartialEq)]
pub struct Axis {
    pub delta: f64,
    pub span: usize,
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
/// They are even when channel `k` is within `0.01 + 1e-4 k` channels of
/// `freq[0] + k delta`: 0.01 of a channel is at most 1.8 degrees of phase at
/// the longest delay the channels can tell, `1 / (2 delta)`, and a spacing
/// off by 1e-4 scales the delay by 1e-4. Then `delta` and the slots are what
/// they always were. Otherwise `delta` is the median spacing and a channel
/// goes to the nearest slot.
pub fn axis(freq: &[f64], delta: f64) -> Result<Axis, &'static str> {
    let off = |(k, f): (usize, &f64)| ((f - freq[0]) / delta - k as f64).abs();
    let even = |(k, f): (usize, &f64)| off((k, f)) <= 0.01 + 1e-4 * k as f64;
    if freq.iter().enumerate().all(even) {
        return Ok(Axis {
            delta,
            span: freq.len(),
            slots: None,
        });
    }
    let mut steps: Vec<f64> = freq.windows(2).map(|w| w[1] - w[0]).collect();
    steps.sort_by(f64::total_cmp);
    let delta = steps[steps.len() / 2];
    let slots: Vec<usize> = freq
        .iter()
        .map(|f| ((f - freq[0]) / delta).round() as usize)
        .collect();
    let span = slots[slots.len() - 1].saturating_add(1);
    if span > MAX_SPAN.saturating_mul(freq.len()) {
        return Err("the channels are too far apart for one delay: solve each part on its own");
    }
    Ok(Axis {
        delta,
        span,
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
            assert!(!a.even() && a.span == 8 && a.slot(7) == 7);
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
