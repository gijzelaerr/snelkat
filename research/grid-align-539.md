# Line regrid grid aligned to the mean Doppler factor (issue #539)

Status: **frozen 2026-12-16, before any code or run.** Sections 1-4 are not
edited after this commit; results go in section 5.

## 1. Question

[gridder-doppler-226.md](gridder-doppler-226.md) section 5 found that a
nearest regrid (L6, `line regrid --interpolation nearest`) onto the grid
`line_regrid.common_grid` gives (CARACal's `changrid: auto`) moves a line's
centroid by about half the track's Doppler drift: 0.33 km/s with 26.123 kHz
channels on a simulated 8 h track. The cause, shown there: the grid's first
channel is placed at `freq[0] × k_max + step`, so every row's frame offset
from the output centre lies in [−drift, 0] and the profile moves by the
track mean of the offset. A grid placed at `freq[0] × k_mean` plus whole
steps makes the mean offset zero by construction. The question is whether
that removes the bias without any other cost.

## 2. Change

`line.doppler.changrid: auto-mean` (the existing key; `auto` stays the
default and is unchanged byte for byte), and `common_grid(..., align=)` with
`"extreme"` (default, today's) or `"mean"`:

- k_mean is the mean factor over the selected rows; the step is the widest
  input width × k_mean (in place of × k_max, so the grid stays aligned
  across the band);
- the first channel is `freq[0] × k_mean + m × step` with m the smallest
  whole number that puts it at or above today's first channel
  (`freq[0] × k_max + width × k_max`, one channel inside every row's band);
  the last is the largest such channel at or below today's last
  (`freq[-1] × k_min − width × k_max`); a descending band is the same
  mirrored.
- `rang-core line doppler-factors --align mean` prints that grid for
  gemclean's `-doppler-grid`.

## 3. Check (rule frozen here)

The #226 simulation (`research/results/gridder-doppler-226/sim226.py`
functions, unchanged), equal widths only (ratio 1): channel width 26.123
and 3.265 kHz × line FWHM 3 and 10 output channels, 4 cases. The line is
placed 0.3 channel off a channel centre of today's grid, as in #226. Arms,
each on its own grid with the truth computed on that grid:

- A: nearest regrid onto `common_grid` (today's), then `gemclean
  -channels-out N`, dirty, natural weights;
- M: nearest regrid onto `common_grid(align="mean")`, the same imaging;
- L: linear regrid onto today's grid (reference only).

Metrics as #226 (E_prof, centroid and width error in km/s against the truth
on the arm's own grid; noise-only MS: mean per-channel rms and adjacent
correlation).

**Pass** if all of:

1. in both 26.123 kHz cases M's centroid error is at most 0.05 km/s;
2. in every case M's centroid error is at most A's + 0.01 km/s, its E_prof
   at most 1.1 × A's, its mean noise within 2 % of A's and its adjacent
   correlation at most A's + 0.05;
3. with `changrid: auto` the line stage's regridded MS is byte-identical to
   today's (test).

Otherwise **fail**: the option is not for merge without a new cause.

## 4. What this does not show

One simulated track and declination with a factor model shared by truth and
arms; real data, several fields (each field's grid is its own), and the
WSClean imaging chain are left to a host. Parity with CARACal/CASA stays
the default.

## 5. Results

**Run** (2026-12-16, cloud container; branch `grid-align-539`):
`research/results/grid-align-539/sim539.py` (the #226 harness), per case
`case-*.json`, scores `score.json`. The barycentric factor spans
1.0000359-1.0000382 (mean 1.0000371): a drift of 0.13 channel at
26.123 kHz and 1.02 channels at 3.265 kHz. Noiseless E_prof; centroid
error (km/s); noise mean rms, adjacent correlation:

| case | A (extreme) | M (mean) | R (rms, post hoc) | L (linear) |
| --- | --- | --- | --- | --- |
| 26.1 kHz, FWHM 3 | 0.0191; 0.345 | 0.0002; 0.000 | = M | 0.0078; 0.010 |
| 26.1 kHz, FWHM 10 | 0.0057; 0.344 | 0.00002; 0.000 | = M | 0.0008; 0.001 |
| 3.27 kHz, FWHM 3 | 0.0099; 0.002 | 0.0135; 0.000 | 0.0099; 0.001 | 0.0200; 0.001 |
| 3.27 kHz, FWHM 10 | 0.0009; 0.001 | 0.0013; 0.001 | 0.0009; 0.000 | 0.0019; 0.000 |

Noise: M and R within 0.4 % of A's mean rms in every case, adjacent
correlation −0.015 to −0.013 against A's −0.020 to −0.013 (L: −6 to −17 %
rms, +0.05 to +0.20 correlation).

**Frozen rule: fail.** Criterion 1 passes (M's centroid error 0.000 km/s
in both 26.1 kHz cases, against 0.345), criterion 2 fails: in both
3.265 kHz cases M's E_prof is 1.36 × and 1.37 × A's (width error
0.023 against 0.017 km/s at FWHM 3).

**Cause (shown).** A nearest channel's samples sit at the rows' frame
offsets folded into ±½ channel. The diurnal Doppler term goes as the sine
of the hour angle, so a track dwells at the ends of its factor range. At
3.265 kHz the drift is 1.02 channels: aligned at the extreme factor, both
ends fold to near the channel centre (offsets −1.02 and 0), so the samples
bunch at the centre; aligned at the mean, both ends fold to ±0.51, the
channel edges, so the samples bunch at the edges and the effective channel
response is wider. The mean is the least-squares alignment only when the
drift is under about half a channel; in general the alignment that keeps
the samples closest to the centres minimises the mean squared folded
offset.

**Post hoc (labelled; not a claim):** R, `common_grid(align="rms")`, places
the grid at the mean factor shifted by the fraction of a channel that
minimises the rows' mean squared folded offset at mid-band. On the same
four cases R equals M at 26.1 kHz (the minimiser is the mean there) and A
at 3.265 kHz (E_prof 0.0099 and 0.0009, centroid 0.001 km/s or less), and
passes criteria 1 and 2. Fresh cases would be needed for a claim: an
amendment (other declinations and track lengths, so the drift takes other
fractions of a channel, same criteria with R in place of M) waits for the
owner's OK. Until then the branch is not for merge; `auto` is unchanged.

## 6. Amendment 1: the rms alignment on fresh tracks (frozen 2026-12-27, before its run)

Section 5's post hoc arm R becomes the proposal, on cases it has not seen.
It is now the option `line.doppler.changrid: auto-rms` (`line
doppler-factors --align rms`); `auto-mean`, which failed, is not offered.

**Tracks** (dec, hour angles): a -60°, -4 to 4 h; b -10°, -2 to 2 h; c -30°,
0 to 6 h, so the factor does not turn about the mean; d -45°, -5 to 5 h.
Dumps of 120 s. **Widths** 26.123, 6.531 and 3.265 kHz, line FWHM 3 output
channels: 12 cases, with drifts of other fractions of a channel. Script
`results/grid-align-539/sim539b.py`; arms and metrics are section 3's.

**Pass** if section 3's criteria 1-3 hold with R in place of M: centroid
error at most 0.05 km/s at 26.123 kHz; in every case the centroid error at
most A's + 0.01 km/s, E_prof at most 1.1 × A's, mean noise within 2 % and
adjacent correlation at most A's + 0.05; `auto` byte-identical to before.

A pass makes the option fit to merge, off by default. The default stays
CARACal's and CASA's grid; changing it is the owner's decision.

## 7. Results of amendment 1

**Pass** (run 2026-12-27, cloud container; `amend1-*.json`,
`amend1-score.json`). All 12 cases meet criteria 1 and 2. Criterion 3 holds
by test: `common_grid` without `align` is the `extreme` grid
(`tests/test_grid_align_539.py`), and `auto` still takes that path.

*Correction 2026-12-27 (review of PR 706).* That test compares two calls of
the new code, so it does not show criterion 3. The line stage with its
default grid was then run by main 1887024e and by the branch at the same
path: every file of the regridded MS is byte-identical, for nearest and for
linear (`results/mask-cube-210/against_main.py`, `against-main.json`). The
test now holds the grid main gave as fixed numbers.

E_prof and centroid error in km/s; noise and adjacent correlation of R
against A:

| track, width | drift (channels) | A: E_prof; centroid | R: E_prof; centroid | noise | correlation |
| --- | --- | --- | --- | --- | --- |
| a, 26.1 kHz | 0.07 | 0.0110; 0.199 | 0.0001; 0.0000 | +0.0 % | -0.001 |
| a, 6.5 kHz | 0.30 | 0.0440; 0.200 | 0.0012; 0.0000 | +0.0 % | -0.001 |
| a, 3.3 kHz | 0.59 | 0.0351; 0.074 | 0.0048; 0.0001 | -0.4 % | -0.000 |
| b, 26.1 kHz | 0.08 | 0.0123; 0.222 | 0.0001; 0.0000 | -0.0 % | -0.001 |
| b, 6.5 kHz | 0.33 | 0.0490; 0.222 | 0.0014; 0.0000 | -0.0 % | -0.001 |
| b, 3.3 kHz | 0.66 | 0.0280; 0.055 | 0.0053; 0.0002 | -0.5 % | +0.008 |
| c, 26.1 kHz | 0.08 | 0.0089; 0.162 | 0.0001; 0.0000 | -0.1 % | -0.001 |
| c, 6.5 kHz | 0.31 | 0.0357; 0.162 | 0.0013; 0.0000 | -0.1 % | -0.001 |
| c, 3.3 kHz | 0.62 | 0.0334; 0.073 | 0.0051; 0.0001 | -1.0 % | +0.008 |
| d, 26.1 kHz | 0.12 | 0.0177; 0.320 | 0.0002; 0.0001 | -0.1 % | -0.000 |
| d, 6.5 kHz | 0.47 | 0.0704; 0.320 | 0.0034; 0.0001 | -0.1 % | -0.000 |
| d, 3.3 kHz | 0.95 | 0.0100; 0.003 | 0.0099; 0.0005 | -0.2 % | +0.002 |

The largest centroid error falls from 0.320 to 0.0005 km/s. E_prof is lower
in every case, by a factor of 5 or more except where the drift is close to a
whole channel (d at 3.3 kHz). There the two grids are equally good, as section
5's cause predicts.

**Even channels only.** The grid is the input channels times one factor, with
one phase. Channels of unequal width or with gaps are off the samples by
another fraction of a channel at every frequency, so no phase removes the
shift. `auto-rms` refuses them (more than 1 % of a channel off an even
grid), before the stage changes the MS; `auto` still takes them.

**What stands.** `auto-rms` is fit to merge, off by default. Simulation only:
one line per case, a factor model shared by truth and arms, no real data.
**For the owner:** the default stays `auto`, CARACal's and CASA's grid. A
change would move results off parity with both, so the recommendation is to
keep it and name `auto-rms` where nearest regridding is described.
