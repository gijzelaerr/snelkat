// SPDX-License-Identifier: MIT
//! Standalone crate root. Only ms_schema.rs goes into core.
pub use m3_stub::{aipsio, caltable, ms_create};
pub mod ms_schema;
