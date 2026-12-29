// SPDX-License-Identifier: MIT
//! `snel._core.snelclean_*`: snelclean's model prediction
//! (`snelkat_core::snelclean::predict`, `research/g6-predict.md`) for
//! `snel.core_model` (the `snel image` path through W1's `WriteBack`).
//!
//! Copyright (C) 2026 Gijs Molenaar. Licensed under the MIT License;
//! see `LICENSES/MIT.txt`.
//!
//! The caller reads UVW through its write-back session and passes the rows
//! in the binary's blocks (`snelclean_block_rows`), so both paths call the
//! gridder on the same rows and give the same bits.

use crate::{Ro, Rw, c_slice, c_slice_mut, detach, size};
use numpy::{Complex32, PyArrayDyn, PyArrayMethods, PyUntypedArrayMethods};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use snelkat_core::snelclean::input::{Band, Selection};
use snelkat_core::snelclean::predict::{self, PredictBuffers, Predictor};

/// Selected rows per gridder call for `nchan` channels.
#[pyfunction]
pub fn snelclean_block_rows(nchan: usize) -> usize {
    predict::block_rows(nchan)
}

/// The output channel of each channel (in the MS's order), -1 where none.
#[pyfunction]
#[pyo3(signature = (freq, channels_out, channel_range, average_channels))]
pub fn snelclean_channel_map(
    freq: Ro<'_, f64>,
    channels_out: usize,
    channel_range: Option<(usize, usize)>,
    average_channels: usize,
) -> PyResult<Vec<i64>> {
    let freq = c_slice(&freq, "freq")?;
    let map = predict::channel_map(freq, channel_range, average_channels, channels_out)
        .map_err(PyValueError::new_err)?;
    Ok(map
        .into_iter()
        .map(|k| k.map_or(-1, |k| k as i64))
        .collect())
}

/// Predict `name`'s model images (`<name>-model.fits` or
/// `<name>-000k-model.fits`) at the rows `uvw` (`rows × 3`) and channels
/// `freq` into `out` (`rows × nchan` complex64; zero in channels without a
/// model), after checking the image centre against `phase_dir` (radians).
#[pyfunction]
#[allow(clippy::too_many_arguments)]
#[pyo3(signature = (name, channels_out, channel_range, average_channels, epsilon, wgridding, single, phase_dir, uvw, freq, out))]
pub fn snelclean_predict(
    py: Python<'_>,
    name: String,
    channels_out: usize,
    channel_range: Option<(usize, usize)>,
    average_channels: usize,
    epsilon: f64,
    wgridding: bool,
    single: bool,
    phase_dir: (f64, f64),
    uvw: Ro<'_, f64>,
    freq: Ro<'_, f64>,
    out: Rw<'_, numpy::Complex32>,
) -> PyResult<()> {
    SnelcleanPredictor::new(
        py,
        name,
        channels_out,
        channel_range,
        average_channels,
        epsilon,
        wgridding,
        single,
        phase_dir,
        freq,
    )?
    .predict(py, uvw, out)
}

/// One snapshot of the model files and band, local to a solve or write.
#[pyclass]
pub struct SnelcleanPredictor {
    phase_dir: (f64, f64),
    pred: Predictor,
    freq: Vec<f64>,
    buffers: PredictBuffers,
}

#[pymethods]
impl SnelcleanPredictor {
    #[new]
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (name, channels_out, channel_range, average_channels, epsilon, wgridding, single, phase_dir, freq))]
    fn new(
        py: Python<'_>,
        name: String,
        channels_out: usize,
        channel_range: Option<(usize, usize)>,
        average_channels: usize,
        epsilon: f64,
        wgridding: bool,
        single: bool,
        phase_dir: (f64, f64),
        freq: Ro<'_, f64>,
    ) -> PyResult<Self> {
        let freq = c_slice(&freq, "freq")?.to_vec();
        detach(py, || -> Result<Self, String> {
            let pred = Predictor::from_files(
                &name,
                &freq,
                channels_out,
                channel_range,
                average_channels,
                epsilon,
                wgridding,
                single,
            )?;
            pred.check_centre(phase_dir)?;
            Ok(Self {
                phase_dir,
                pred,
                freq,
                buffers: PredictBuffers::default(),
            })
        })
        .map_err(PyValueError::new_err)
    }

    /// Use the CLI's complete publication and merge path.
    /// Never hand a pending buffer to Python.
    #[allow(clippy::too_many_arguments)]
    fn write_model(
        &self,
        py: Python<'_>,
        writer: &mut crate::MsWriter,
        column: &str,
        field: i32,
        data_desc: i32,
        scans: Vec<i32>,
        correlations: Vec<i32>,
        rows: Ro<'_, u64>,
        chunk_rows: u64,
        block_rows: usize,
        read_first: bool,
        command: &str,
    ) -> PyResult<Vec<u64>> {
        let rows = c_slice(&rows, "rows")?;
        let sel = Selection {
            field,
            data_desc,
            scans,
            ..Selection::default()
        };
        // The model publication replaces close's normal flush. Consume the
        // session so a later put cannot be silently dropped at close.
        let w = writer
            .writer
            .take()
            .ok_or_else(|| PyValueError::new_err("table is closed"))?;
        Ok(crate::detach_io(py, || {
            let band = Band {
                freq: self.freq.clone(),
                correlations,
                phase_dir: self.phase_dir,
                rows_total: w.nrows,
            };
            predict::write_session(
                w, band, &sel, column, &self.pred, rows, chunk_rows, block_rows, read_first,
                command,
            )
            .map_err(snelkat_core::ms::MsError)
        })?)
    }

    #[getter]
    fn mapped(&self) -> Vec<usize> {
        self.pred
            .map
            .iter()
            .enumerate()
            .filter_map(|(c, k)| k.map(|_| c))
            .collect()
    }

    fn buffer_bytes(&self, rows: usize) -> usize {
        self.pred.buffer_bytes(rows)
    }

    /// Drop scratch before a solve that has no room to keep it resident.
    fn release_buffers(&mut self) {
        self.buffers = PredictBuffers::default();
    }

    /// Copy complete Stokes I rows into the two parallel hands of `out`.
    fn expand_stokes_i(
        &self,
        py: Python<'_>,
        vis: &Bound<'_, PyArrayDyn<Complex32>>,
        out: &Bound<'_, PyArrayDyn<Complex32>>,
        a: usize,
        b: usize,
    ) -> PyResult<()> {
        let nchan = self.freq.len();
        if nchan == 0 || self.pred.map.iter().any(Option::is_none) {
            return Err(PyValueError::new_err("a complete band is required"));
        }
        if a >= 4 || b >= 4 || a == b {
            return Err(PyValueError::new_err("expected distinct hands in 0..4"));
        }
        let rows = vis.shape().first().copied().unwrap_or(0);
        if vis.shape() != [rows, nchan] || out.shape() != [rows, nchan, 4] {
            return Err(PyValueError::new_err(
                "vis must be rows × nchan and out rows × nchan × 4",
            ));
        }
        let vis = vis
            .try_readonly()
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        let mut out = out
            .try_readwrite()
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        let vis = c_slice(&vis, "vis")?;
        let out = c_slice_mut(&mut out, "out")?;
        if vis.len() != size("vis", &[rows, nchan])? || out.len() != size("out", &[rows, nchan, 4])?
        {
            return Err(PyValueError::new_err("incorrect expansion buffer lengths"));
        }
        detach(py, || predict::expand_stokes_i(vis, out, nchan, a, b));
        Ok(())
    }

    /// Refuse what `predict` of these rows (`rows × 3`, may be none) would
    /// refuse, without predicting: a writer checks before it changes its MS.
    fn check(&self, py: Python<'_>, uvw: Ro<'_, f64>) -> PyResult<()> {
        let uvw = c_slice(&uvw, "uvw")?;
        detach(py, || self.pred.check(uvw, &self.freq)).map_err(PyValueError::new_err)
    }

    fn predict(
        &mut self,
        py: Python<'_>,
        uvw: Ro<'_, f64>,
        mut out: Rw<'_, numpy::Complex32>,
    ) -> PyResult<()> {
        let uvw = c_slice(&uvw, "uvw")?;
        let out = c_slice_mut(&mut out, "out")?;
        detach(py, || {
            self.pred
                .predict_into(uvw, &self.freq, out, &mut self.buffers)
        })
        .map_err(PyValueError::new_err)
    }
}
