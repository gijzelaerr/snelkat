// SPDX-License-Identifier: MIT
//! Density weighting on the nonnegative-v half of the Fourier plane.
//!
//! Accumulate all batches belonging to a grid, call finish once, then apply
//! rank filtering and tapers. A lookup returns only the imaging factor.
//! Statistical weights remain with the caller, including for flagged samples.

use rayon::prelude::*;
use std::f64::consts::{LN_2, LN_10, PI};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum WeightClass {
    Natural,
    Uniform,
    Briggs(f64),
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WeightSettings {
    pub class: WeightClass,
    pub width: usize,
    pub height: usize,
    pub scale_x: f64,
    pub scale_y: f64,
    pub super_weight: f64,
    pub rank_filter_level: f64,
    pub rank_filter_size: usize,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GridOptions {
    pub super_weight: f64,
    pub rank_filter_level: f64,
    pub rank_filter_size: usize,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct WeightSums {
    pub visibility_weight_sum: f64,
    pub total_weight: f64,
    pub max_gridded_weight: f64,
    pub count: u64,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct UvTapers {
    /// Image-plane FWHM in radians. All other lengths are in wavelengths.
    pub gaussian_beam: f64,
    pub min_uv_l: f64,
    pub max_uv_l: f64,
    pub tukey: f64,
    pub inner_tukey: f64,
    pub edge: f64,
    pub edge_tukey: f64,
}

pub fn padded_size(trimmed: usize, padding: f64) -> usize {
    ((trimmed as f64 * padding).ceil() as usize)
        .checked_next_multiple_of(4)
        .unwrap_or(0)
}

#[derive(Clone, Debug)]
pub struct WeightGrid {
    class: WeightClass,
    width: usize,
    height: usize,
    scale_x: f64,
    scale_y: f64,
    cells: Vec<f64>,
    // One bit per cell ever accumulated. Cancellation and cuts can leave
    // marked zeros. The public dense grid stays contiguous for the ABI.
    touched: Vec<u64>,
    total: f64,
}

const BLOCK: usize = 4096;

/// Enumerate set bits in increasing cell order, including across word boundaries.
fn marked(words: &[u64]) -> impl Iterator<Item = usize> + '_ {
    words.iter().enumerate().flat_map(|(i, &word)| {
        let mut bits = word;
        std::iter::from_fn(move || {
            if bits == 0 {
                return None;
            }
            let offset = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            Some(64 * i + offset)
        })
    })
}

fn check_rows(
    uvw: &[f64],
    wavelength: &[f64],
    selected: &[bool],
    len: usize,
) -> Result<(), &'static str> {
    if selected.len().checked_mul(3) != Some(uvw.len())
        || selected.len().checked_mul(wavelength.len()) != Some(len)
    {
        return Err("inconsistent row or channel count");
    }
    Ok(())
}

impl WeightGrid {
    pub fn new(
        class: WeightClass,
        width: usize,
        height: usize,
        scale_x: f64,
        scale_y: f64,
        super_weight: f64,
    ) -> Result<Self, &'static str> {
        // A NaN scale produces NaN offsets, subject to the same index
        // conversion as NaN coordinates. The shape requires a positive divisor.
        if scale_x <= 0.0 || scale_y <= 0.0 || super_weight.is_nan() || super_weight <= 0.0 {
            return Err("positive image scales and super weight required");
        }
        let (width, height) = Self::shape(width, height, super_weight);
        if width == 0 || height == 0 {
            return Err("empty weight grid");
        }
        let size = width
            .checked_mul(height / 2)
            .ok_or("weight grid too large")?;
        let mut cells = Vec::new();
        cells
            .try_reserve_exact(size)
            .map_err(|_| "cannot allocate weight grid")?;
        // Fill the reserved storage in parallel before any samples arrive.
        rayon::iter::repeat_n(0.0, size)
            .with_min_len(BLOCK)
            .collect_into_vec(&mut cells);
        let mut touched = Vec::new();
        touched
            .try_reserve_exact(size.div_ceil(64))
            .map_err(|_| "cannot allocate grid index")?;
        touched.resize(size.div_ceil(64), 0);
        Ok(Self {
            class,
            width,
            height,
            scale_x,
            scale_y,
            cells,
            touched,
            total: 0.0,
        })
    }

    pub fn shape(width: usize, height: usize, super_weight: f64) -> (usize, usize) {
        let even = |n: usize| {
            ((n as f64 / super_weight).round() as usize)
                .checked_next_multiple_of(2)
                .unwrap_or(0)
        };
        (even(width), even(height))
    }

    pub fn width(&self) -> usize {
        self.width
    }
    pub fn height(&self) -> usize {
        self.height
    }
    pub fn cells(&self) -> &[f64] {
        &self.cells
    }
    /// Sum of admitted statistical weights, before any transforms.
    pub fn total(&self) -> f64 {
        self.total
    }

    /// Input coordinates in wavelengths. Preserve operation order near cell
    /// boundaries. Truncation equals floor after rejecting negative offsets.
    #[inline]
    fn index(&self, u: f64, v: f64) -> Option<usize> {
        let (u, v) = if v < 0.0 { (-u, -v) } else { (u, v) };
        let x = u * self.width as f64 * self.scale_x + (self.width / 2) as f64;
        let y = v * self.height as f64 * self.scale_y;
        // With a NaN offset, Rust's cast gives index zero (A14).
        if x < 0.0 || x >= self.width as f64 || y >= (self.height / 2) as f64 {
            None
        } else {
            Some(y as usize * self.width + x as usize)
        }
    }

    #[inline]
    pub fn grid_sample(&mut self, u: f64, v: f64, weight: f32) {
        if let Some(i) = self.index(u, v) {
            self.cells[i] += f64::from(weight);
            self.touched[i / 64] |= 1 << (i % 64);
            self.total += f64::from(weight);
        }
    }

    pub fn grid_rows(
        &mut self,
        uvw: &[f64],
        wavelength: &[f64],
        weights: &[f32],
        selected: &[bool],
    ) -> Result<(), &'static str> {
        check_rows(uvw, wavelength, selected, weights.len())?;
        let channels = wavelength.len();
        if weights.len() >= 4 * BLOCK && rayon::current_num_threads() > 1 {
            self.grid_parallel(uvw.as_chunks::<3>().0, wavelength, weights, selected);
            return Ok(());
        }
        for (row, (xyz, &use_row)) in uvw.as_chunks::<3>().0.iter().zip(selected).enumerate() {
            if use_row {
                let q = &weights[row * channels..(row + 1) * channels];
                for (&lambda, &weight) in wavelength.iter().zip(q) {
                    if weight != 0.0 {
                        self.grid_sample(xyz[0] / lambda, xyz[1] / lambda, weight);
                    }
                }
            }
        }
        Ok(())
    }

    // Partition by destination, never by partial sums. Each band has one
    // writer, consuming its contributions in original batch, row, channel
    // order. The global total must visit *all* bands in sample order (A15).
    fn grid_parallel(
        &mut self,
        xyz: &[[f64; 3]],
        wave: &[f64],
        weights: &[f32],
        selected: &[bool],
    ) {
        let channels = wave.len();
        let band_len = self
            .cells
            .len()
            .div_ceil(2 * rayon::current_num_threads())
            .next_power_of_two()
            .max(64);
        let bands = self.cells.len().div_ceil(band_len);
        let rows_per_block = BLOCK.div_ceil(channels);
        // Bound scratch independently of the number of rows in the call.
        let rows_per_tile = (64 * BLOCK / channels).max(1);
        for base in (0..xyz.len()).step_by(rows_per_tile) {
            let end = (base + rows_per_tile).min(xyz.len());
            let blocks: Vec<_> = xyz[base..end]
                .par_chunks(rows_per_block)
                .enumerate()
                .map(|(block, rows)| {
                    let mut by_band = vec![Vec::new(); bands];
                    let mut admitted = Vec::with_capacity(rows.len() * channels);
                    for (r, point) in rows.iter().enumerate() {
                        let row = base + block * rows_per_block + r;
                        if !selected[row] {
                            continue;
                        }
                        let q = &weights[row * channels..(row + 1) * channels];
                        for (&lambda, &weight) in wave.iter().zip(q) {
                            if weight != 0.0
                                && let Some(i) = self.index(point[0] / lambda, point[1] / lambda)
                            {
                                by_band[i / band_len].push((i % band_len, weight));
                                admitted.push(weight);
                            }
                        }
                    }
                    (by_band, admitted)
                })
                .collect();
            rayon::join(
                || {
                    for (_, admitted) in &blocks {
                        for &weight in admitted {
                            self.total += f64::from(weight);
                        }
                    }
                },
                || {
                    self.cells
                        .par_chunks_mut(band_len)
                        .zip(self.touched.par_chunks_mut(band_len / 64))
                        .enumerate()
                        .for_each(|(band, (cells, touched))| {
                            for (by_band, _) in &blocks {
                                for &(j, weight) in &by_band[band] {
                                    cells[j] += f64::from(weight);
                                    touched[j / 64] |= 1 << (j % 64);
                                }
                            }
                        })
                },
            );
        }
    }

    /// The declared batch interface returns a Result. Empty input is valid.
    pub fn finish(&mut self) -> Result<(), &'static str> {
        // Briggs (3.15, 3.17). The denominator was accumulated in sample
        // order, whereas the sum of squares must follow grid order.
        let k = if let WeightClass::Briggs(robust) = self.class {
            let squares = marked(&self.touched)
                .map(|i| {
                    let d = self.cells[i];
                    d * d
                })
                .sum::<f64>();
            let mean = squares / self.total;
            let f = 5.0 * (-LN_10 * robust).exp();
            f * f / mean
        } else {
            0.0
        };
        let class = self.class;
        self.transform(|_, d| match class {
            WeightClass::Natural => 1.0,
            WeightClass::Uniform => 1.0 / d,
            WeightClass::Briggs(_) => 1.0 / (1.0 + d * k),
        });
        Ok(())
    }

    fn transform(&mut self, f: impl Fn(usize, f64) -> f64 + Sync) {
        self.cells
            .par_chunks_mut(BLOCK)
            .zip(self.touched.par_chunks(BLOCK / 64))
            .enumerate()
            .for_each(|(block, (cells, words))| {
                for j in marked(words) {
                    if cells[j] != 0.0 {
                        cells[j] = f(block * BLOCK + j, cells[j]);
                    }
                }
            });
    }

    pub fn rank_filter(&mut self, limit: f64, window: usize) {
        let h = window / 2;
        if h == 0 || limit < 1.0 || self.class == WeightClass::Natural {
            return;
        }

        // Read the original grid until all windows are complete. Save only
        // changed cells, avoiding a second dense grid for sparse coverage.
        let changes: Vec<_> = self
            .touched
            .par_chunks(BLOCK / 64)
            .enumerate()
            .map(|(block, words)| {
                let mut changes = Vec::new();
                for j in marked(words) {
                    let i = block * BLOCK + j;
                    if self.cells[i] != 0.0 {
                        let ceiling = self.mean_nonzero_factor_in_window(i, h) * limit;
                        if self.cells[i] > ceiling {
                            changes.push((i, ceiling));
                        }
                    }
                }
                changes
            })
            .collect();
        for (i, ceiling) in changes.into_iter().flatten() {
            self.cells[i] = ceiling;
        }
    }

    // Sliding sums would change the rounding order. Each clipped window
    // includes the centre and omits +h.
    fn mean_nonzero_factor_in_window(&self, i: usize, h: usize) -> f64 {
        let w = self.width;
        let (y, x) = (i / w, i % w);
        let top = y.saturating_sub(h);
        let end = (y + h).min(self.height / 2);
        let band = &self.cells[top * w..end * w];
        let left = x.saturating_sub(h);
        let right = (x + h).min(w);
        let mut sum = 0.0;
        let mut count = 0usize;
        for line in band.chunks_exact(w) {
            for &factor in &line[left..right] {
                sum += factor;
                count += usize::from(factor != 0.0);
            }
        }
        sum / count as f64
    }

    pub fn apply_tapers(&mut self, t: &UvTapers) {
        if !t.any() {
            return;
        }
        let (w, h) = (self.width as f64, self.height as f64);
        let (width, sx, sy) = (self.width, self.scale_x, self.scale_y);
        let u_edge = 0.5 / sx;
        let v_edge = 0.5 / sy;
        self.transform(|i, cell| {
            let (y, x) = (i / width, i % width);
            let v = y as f64 / (h * sy);
            let u = (x as f64 - w * 0.5) / (w * sx);
            let radius = (u * u + v * v).sqrt();
            cell * t.factor(radius, u_edge - u.abs(), v_edge - v)
        });
    }

    #[inline]
    pub fn sample(&self, u: f64, v: f64) -> f64 {
        self.index(u, v).map_or(0.0, |i| self.cells[i])
    }

    pub fn lookup_rows(
        &self,
        uvw: &[f64],
        wavelength: &[f64],
        selected: &[bool],
        out: &mut [f32],
    ) -> Result<(), &'static str> {
        check_rows(uvw, wavelength, selected, out.len())?;
        let channels = wavelength.len();
        if out.is_empty() {
            return Ok(());
        }
        out.par_chunks_mut(channels)
            .with_min_len(BLOCK.div_ceil(channels))
            .enumerate()
            .for_each(|(row, dst)| {
                if selected[row] {
                    let xyz = &uvw[3 * row..3 * row + 3];
                    for (value, &lambda) in dst.iter_mut().zip(wavelength) {
                        *value = self.sample(xyz[0] / lambda, xyz[1] / lambda) as f32;
                    }
                } else {
                    dst.fill(0.0);
                }
            });
        Ok(())
    }
}

/// Distance into the allowed region. Hard limits include the boundary.
fn transition(distance: f64, width: f64) -> f64 {
    if distance < 0.0 {
        0.0
    } else if distance >= width {
        1.0
    } else {
        0.5 * (1.0 - (PI * (distance / width)).cos())
    }
}

impl UvTapers {
    pub fn any(&self) -> bool {
        self.gaussian_beam > 0.0
            || self.min_uv_l > 0.0
            || self.max_uv_l > 0.0
            || self.tukey > 0.0
            || self.inner_tukey > 0.0
            || self.edge > 0.0
            || self.edge_tukey > 0.0
    }

    fn factor(&self, r: f64, dx: f64, dy: f64) -> f64 {
        let mut gain = transition(r - self.min_uv_l, self.inner_tukey);
        if self.max_uv_l > 0.0 {
            if r > self.max_uv_l {
                return 0.0;
            }
            // T08: even a taper wider than its limit has a flat centre.
            if self.tukey > 0.0 && r > (self.max_uv_l - self.tukey).abs() {
                gain *= transition(self.max_uv_l - r, self.tukey);
            }
        } else if self.tukey > 0.0 && r > 0.0 {
            // T09/W03: without an outer limit only the origin survives.
            return 0.0;
        }
        if self.edge > 0.0 || self.edge_tukey > 0.0 {
            gain *= transition(dx - self.edge, self.edge_tukey);
            gain *= transition(dy - self.edge, self.edge_tukey);
        }
        if self.gaussian_beam > 0.0 {
            let phase = PI * self.gaussian_beam * r;
            gain *= (-phase * phase / (4.0 * LN_2)).exp();
        }
        gain
    }
}

pub fn imaging_weights(
    settings: &WeightSettings,
    uvw: &[f64],
    wavelength: &[f64],
    weights: &[f32],
    selected: &[bool],
) -> Result<(Vec<f32>, WeightGrid), &'static str> {
    imaging_weights_tapered(
        settings,
        &UvTapers::default(),
        uvw,
        wavelength,
        weights,
        selected,
    )
}

pub fn imaging_weights_tapered(
    settings: &WeightSettings,
    tapers: &UvTapers,
    uvw: &[f64],
    wavelength: &[f64],
    weights: &[f32],
    selected: &[bool],
) -> Result<(Vec<f32>, WeightGrid), &'static str> {
    let mut grid = WeightGrid::new(
        settings.class,
        settings.width,
        settings.height,
        settings.scale_x,
        settings.scale_y,
        settings.super_weight,
    )?;
    grid.grid_rows(uvw, wavelength, weights, selected)?;
    grid.finish()?;
    grid.rank_filter(settings.rank_filter_level, settings.rank_filter_size);
    grid.apply_tapers(tapers);
    let mut factors = vec![0.0; weights.len()];
    grid.lookup_rows(uvw, wavelength, selected, &mut factors)?;
    Ok((factors, grid))
}

pub fn stokes_i_from_linear(
    data: &[f32],
    weights: &[f32],
    flags: &[u8],
    ncell: usize,
) -> Result<(Vec<f32>, Vec<f32>), &'static str> {
    if ncell.checked_mul(8) != Some(data.len())
        || ncell * 4 != weights.len()
        || flags.len() != weights.len()
    {
        return Err("expected four correlations per cell");
    }
    let mut vis = Vec::with_capacity(2 * ncell);
    let mut q = Vec::with_capacity(ncell);
    let hands = data.as_chunks::<8>().0;
    let statistical = weights.as_chunks::<4>().0;
    let flagged = flags.as_chunks::<4>().0;
    for ((z, w), mask) in hands.iter().zip(statistical).zip(flagged) {
        let usable = |i: usize| mask[i] == 0 && z[2 * i].is_finite() && z[2 * i + 1].is_finite();
        // A08 is asymmetric. Invalid YY overrides even a negative or NaN XX.
        q.push(if usable(3) {
            let xx = if usable(0) { 4.0 * w[0] } else { 0.0 };
            let yy = 4.0 * w[3];
            if yy < xx { yy } else { xx }
        } else {
            0.0
        });
        let re = (z[0] + z[6]) * 0.5;
        let im = (z[1] + z[7]) * 0.5;
        if re.is_finite() && im.is_finite() {
            vis.extend_from_slice(&[re, im]);
        } else {
            vis.extend_from_slice(&[0.0, 0.0]);
        }
    }
    Ok((vis, q))
}

pub fn weight_sums(weights: &[f32], imaging: &[f32]) -> Result<WeightSums, &'static str> {
    if weights.len() != imaging.len() {
        return Err("weight arrays must match");
    }
    let mut sums = WeightSums::default();
    for (&q, &factor) in weights.iter().zip(imaging) {
        let product = f64::from(q * factor);
        if product != 0.0 {
            sums.count += 1;
            sums.visibility_weight_sum += f64::from(q);
        }
        sums.total_weight += product;
        if product >= sums.max_gridded_weight {
            sums.max_gridded_weight = product;
        }
    }
    Ok(sums)
}
