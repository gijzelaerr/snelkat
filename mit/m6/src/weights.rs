// SPDX-License-Identifier: MIT
//! Density weighting on the nonnegative-v half of the Fourier plane.
//!
//! Accumulate all batches belonging to a grid, call finish once, then apply
//! rank filtering and tapers. A lookup returns only the imaging factor.
//! Statistical weights remain with the caller, including for flagged samples.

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
    total: f64,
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
        cells.resize(size, 0.0);
        Ok(Self {
            class,
            width,
            height,
            scale_x,
            scale_y,
            cells,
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

    pub fn finish(&mut self) -> Result<(), &'static str> {
        // Briggs (3.15, 3.17). The denominator was accumulated in sample
        // order, whereas the sum of squares must follow grid order.
        let k = if let WeightClass::Briggs(robust) = self.class {
            let mean = self.cells.iter().map(|d| d * d).sum::<f64>() / self.total;
            let f = 5.0 * (-LN_10 * robust).exp();
            f * f / mean
        } else {
            0.0
        };
        for cell in &mut self.cells {
            if *cell != 0.0 {
                *cell = match self.class {
                    WeightClass::Natural => 1.0,
                    WeightClass::Uniform => 1.0 / *cell,
                    WeightClass::Briggs(_) => 1.0 / (1.0 + *cell * k),
                };
            }
        }
        Ok(())
    }

    pub fn rank_filter(&mut self, limit: f64, window: usize) {
        let h = window / 2;
        if h == 0 || limit < 1.0 || self.class == WeightClass::Natural {
            return;
        }

        // Read from one snapshot. Sliding sums would change the rounding
        // order. Each clipped window includes the centre and omits +h.
        let w = self.width;
        let snapshot = self.cells.clone();
        for (y, row) in self.cells.chunks_exact_mut(w).enumerate() {
            let top = y.saturating_sub(h);
            let end = (y + h).min(self.height / 2);
            let band = &snapshot[top * w..end * w];
            for (x, cell) in row.iter_mut().enumerate() {
                if *cell == 0.0 {
                    continue;
                }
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
                let ceiling = sum / count as f64 * limit;
                if *cell > ceiling {
                    *cell = ceiling;
                }
            }
        }
    }

    pub fn apply_tapers(&mut self, t: &UvTapers) {
        if !t.any() {
            return;
        }
        let (w, h) = (self.width as f64, self.height as f64);
        let u_edge = 0.5 / self.scale_x;
        let v_edge = 0.5 / self.scale_y;
        for (y, row) in self.cells.chunks_exact_mut(self.width).enumerate() {
            let v = y as f64 / (h * self.scale_y);
            for (x, cell) in row.iter_mut().enumerate() {
                if *cell != 0.0 {
                    let u = (x as f64 - w * 0.5) / (w * self.scale_x);
                    let radius = (u * u + v * v).sqrt();
                    *cell *= t.factor(radius, u_edge - u.abs(), v_edge - v);
                }
            }
        }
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
        for (row, (xyz, &use_row)) in uvw.as_chunks::<3>().0.iter().zip(selected).enumerate() {
            let dst = &mut out[row * channels..(row + 1) * channels];
            if use_row {
                for (value, &lambda) in dst.iter_mut().zip(wavelength) {
                    *value = self.sample(xyz[0] / lambda, xyz[1] / lambda) as f32;
                }
            } else {
                dst.fill(0.0);
            }
        }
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
            gain *= transition(self.max_uv_l - r, self.tukey);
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
        let hand = |i: usize| {
            if mask[i] == 0 && z[2 * i].is_finite() && z[2 * i + 1].is_finite() {
                4.0 * w[i]
            } else {
                0.0
            }
        };
        let (xx, yy) = (hand(0), hand(3));
        // Ordered comparison also specifies which hand wins NaNs and ties.
        q.push(if yy < xx { yy } else { xx });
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
