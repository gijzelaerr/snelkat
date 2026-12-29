# M6 public declarations supplied to the writer

The coordinator's declaration bundle in `research/results/mit-decl-m6/`
identifies main `864b3b1aa`, extracted on 2026-12-28. This copy keeps the
declarations available to the reviewer if the bundle is absent from the
review branch. Only the coordinator's signatures are reproduced below.
Constant values and behavior come from the frozen spec.

## weights.decl.rs

SHA-256 of the supplied file on glacier
`ae4bbe7a8726051fd219f955d39b45bb05f7c7d8ef93a193dc4cc93a56eb70ff`

```rust
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum WeightClass {
    Natural,
    Uniform,
    Briggs(f64),
}

pub fn padded_size(trimmed: usize, padding: f64) -> usize;

#[derive(Clone, Debug)]
pub struct WeightGrid {
    // private fields withheld
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct WeightSums {
    pub visibility_weight_sum: f64,
    pub total_weight: f64,
    pub max_gridded_weight: f64,
    pub count: u64,
}

impl WeightGrid {
    pub fn new( class: WeightClass, width: usize, height: usize, scale_x: f64, scale_y: f64, super_weight: f64, ) -> Result<Self, &'static str>;
    pub fn shape(width: usize, height: usize, super_weight: f64) -> (usize, usize);
    pub fn width(&self) -> usize;
    pub fn height(&self) -> usize;
    pub fn cells(&self) -> &[f64];
    pub fn total(&self) -> f64;
    pub fn grid_sample(&mut self, u: f64, v: f64, weight: f32);
    pub fn grid_rows( &mut self, uvw: &[f64], wavelength: &[f64], weights: &[f32], selected: &[bool], ) -> Result<(), &'static str>;
    pub fn finish(&mut self) -> Result<(), &'static str>;
    pub fn rank_filter(&mut self, limit: f64, window: usize);
    pub fn sample(&self, u: f64, v: f64) -> f64;
    pub fn lookup_rows( &self, uvw: &[f64], wavelength: &[f64], selected: &[bool], out: &mut [f32], ) -> Result<(), &'static str>;
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct UvTapers {
    pub gaussian_beam: f64,
    pub min_uv_l: f64,
    pub max_uv_l: f64,
    pub tukey: f64,
    pub inner_tukey: f64,
    pub edge: f64,
    pub edge_tukey: f64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GridOptions {
    pub super_weight: f64,
    pub rank_filter_level: f64,
    pub rank_filter_size: usize,
}

impl UvTapers {
    pub fn any(&self) -> bool;
}

impl WeightGrid {
    pub fn apply_tapers(&mut self, t: &UvTapers);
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

pub fn imaging_weights( settings: &WeightSettings, uvw: &[f64], wavelength: &[f64], weights: &[f32], selected: &[bool], ) -> Result<(Vec<f32>, WeightGrid), &'static str>;

pub fn imaging_weights_tapered( settings: &WeightSettings, tapers: &UvTapers, uvw: &[f64], wavelength: &[f64], weights: &[f32], selected: &[bool], ) -> Result<(Vec<f32>, WeightGrid), &'static str>;

pub fn stokes_i_from_linear( data: &[f32], weights: &[f32], flags: &[u8], ncell: usize, ) -> Result<(Vec<f32>, Vec<f32>), &'static str>;

pub fn weight_sums(weights: &[f32], imaging: &[f32]) -> Result<WeightSums, &'static str>;
```

## core_weights.decl.py

SHA-256 of the supplied file on glacier
`d3f5bd4b2cabe5b166f106c8207b1ea2ba39bee728aa77296361428578f9ce4c`

```python
CLASSES = ...  # value withheld

DEFAULT_PADDING = ...  # value withheld

DEFAULT_RANK_FILTER = ...  # value withheld

SPEED_OF_LIGHT = ...  # value withheld

def padded_size(trimmed, padding=...): ...

def pixel_scale_radians(arcsec): ...

def wsclean_wavelengths(frequency_hz): ...

def grid_shape(width, height, super_weight=...): ...

def stokes_i(data, weights, flags): ...

def imaging_weights(uvw, wavelength, weights, row_selected, mode=..., robust=..., width=..., height=..., pixel_scale=..., super_weight=..., rank_filter=..., return_grid=...): ...

def weight_sums(weights, imaging): ...
```
