// SPDX-License-Identifier: MIT
//! SNEL_PENDING v1, a UTF-8 JSON string in the public keywords of MAIN.
//! The fields below are the wire names.
//! A missing keyword is the only unmarked state. See docs/limits.md.

use std::collections::HashSet;
use std::path::Path;

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

use crate::aipsio::{Record, Value, tp};
use crate::legacy::{present, same_operation};
use crate::ms::{ColumnData, Cursor, DataType, MsError, Result, Table};
use crate::ms_desc::TableDat;

pub(crate) const KEY: &str = "SNEL_PENDING";
const LIMIT: usize = 64 * 1024;

/// All attempts refer to the same physical rows. row_digest is the 64 lower
/// case hex digits of the SHA-256 of the ordered row identifiers. Readers
/// check its syntax only. Rechecking row identity belongs to recovery.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pending {
    pub version: u32,
    pub nrows: u64,
    pub row_digest: String,
    pub attempts: Vec<Attempt>,
}

/// An interrupted operation. Each column belongs to exactly one attempt.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Attempt {
    pub id: String,
    pub operation: String,
    pub columns: Vec<Column>,
}

/// Actual column name (possibly planned), casacore scalar type code and cell
/// shape in storage order: [], [ncorr] or [ncorr,nchan].
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Column {
    pub name: String,
    pub dtype: i32,
    pub shape: Vec<i64>,
}

fn invalid(reason: impl std::fmt::Display) -> MsError {
    MsError(format!("{KEY}: {reason}"))
}

impl Pending {
    pub fn decode(json: &[u8], nrows: u64) -> Result<Self> {
        if json.len() >= LIMIT {
            return Err(invalid("record must be under 64 KiB"));
        }
        let mark: Self = serde_json::from_slice(json).map_err(|e| {
            // A future version may use different required fields.
            #[derive(Deserialize)]
            struct Header {
                version: u32,
            }
            match serde_json::from_slice::<Header>(json) {
                Ok(h) if h.version != 1 => invalid(format!("unknown version {}", h.version)),
                _ => invalid(e),
            }
        })?;
        mark.validate(nrows)?;
        Ok(mark)
    }

    fn validate(&self, nrows: u64) -> Result<()> {
        if self.version != 1 {
            return Err(invalid(format!("unknown version {}", self.version)));
        }
        if self.nrows != nrows {
            return Err(invalid(format!(
                "row count {} differs from table {nrows}",
                self.nrows
            )));
        }
        if self.row_digest.len() != 64
            || !self
                .row_digest
                .bytes()
                .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
        {
            return Err(invalid("expected SHA-256 row_digest"));
        }
        if self.attempts.is_empty() {
            return Err(invalid("no attempts"));
        }
        let mut ids = HashSet::new();
        let mut names = HashSet::new();
        for a in &self.attempts {
            if a.id.trim().is_empty()
                || !ids.insert(&a.id)
                || a.operation.trim().is_empty()
                || a.columns.is_empty()
            {
                return Err(invalid(
                    "empty or duplicate attempt, missing operation or columns",
                ));
            }
            for c in &a.columns {
                if c.name.trim().is_empty() || !names.insert(&c.name) {
                    return Err(invalid(format!("empty or duplicate column {}", c.name)));
                }
                DataType::from_code(c.dtype).map_err(invalid)?;
                if c.shape.len() > 2
                    || c.shape
                        .iter()
                        .any(|&s| !(1..=i64::from(u32::MAX)).contains(&s))
                {
                    return Err(invalid(format!("{}: invalid shape", c.name)));
                }
            }
        }
        Ok(())
    }

    /// Compare known schema metadata. New columns can be absent and the
    /// shape of a variable cell need not be stored in table.dat.
    pub(crate) fn check_schema(
        &self,
        name: &str,
        dtype: i32,
        array: bool,
        ndim: i32,
        shape: &[i64],
    ) -> Result<()> {
        if let Some(c) = self.column(name)
            && (dtype != c.dtype
                || array == c.shape.is_empty()
                || (ndim > 0 && ndim as usize != c.shape.len())
                || (!shape.is_empty() && shape != c.shape))
        {
            return Err(invalid(format!(
                "{name}: expected type {} shape {:?}, table has type {dtype} shape {shape:?}",
                c.dtype, c.shape
            )));
        }
        Ok(())
    }

    pub fn column(&self, name: &str) -> Option<&Column> {
        self.attempts
            .iter()
            .flat_map(|a| &a.columns)
            .find(|c| c.name == name)
    }

    pub(crate) fn attempt(&self, name: &str) -> Option<&Attempt> {
        self.attempts
            .iter()
            .find(|a| a.columns.iter().any(|c| c.name == name))
    }

    /// Also guard missing columns before choosing a fallback.
    pub fn check(&self, path: &Path, name: &str) -> Result<()> {
        if let Some(a) = self.attempt(name) {
            return Err(a.interrupted(path, name));
        }
        Ok(())
    }

    /// Only in the active writer's private reader. A column name or
    /// operation alone must never authorize reading an earlier attempt.
    pub(crate) fn exclude_owner(&mut self, active: Option<&Apply>) {
        if let Some(owner) = active {
            self.attempts.retain(|a| *a != owner.attempt);
        }
    }

    fn for_write(table: &Table, digest: String) -> Result<Self> {
        Ok(match table.pending() {
            Some(p) if p.row_digest != digest => {
                return Err(invalid(
                    "ordered row identifiers changed since the interrupted write",
                ));
            }
            Some(p) => p.clone(),
            None => Pending {
                version: 1,
                nrows: table.nrows,
                row_digest: digest,
                attempts: vec![],
            },
        })
    }

    /// Encode both headers before publishing either. Finish keeps every
    /// unrelated attempt, including marks for columns still absent.
    fn publications(mut self, attempt: Attempt) -> Result<(String, Option<String>)> {
        let finish = (!self.attempts.is_empty())
            .then(|| self.encode())
            .transpose()?;
        self.attempts.push(attempt);
        Ok((self.encode()?, finish))
    }

    fn encode(&self) -> Result<String> {
        self.validate(self.nrows)?;
        let value = serde_json::to_string(self).map_err(invalid)?;
        if value.len() >= LIMIT {
            return Err(invalid("record must be under 64 KiB"));
        }
        Ok(value)
    }
}

impl Attempt {
    pub(crate) fn model_command(&self) -> Option<&str> {
        let (kind, command) = self.operation.split_once(" | ")?;
        kind.starts_with("model ").then_some(command)
    }

    fn interrupted(&self, path: &Path, name: &str) -> MsError {
        let (what, hint) = if let Some(command) = self.model_command() {
            (
                "model write",
                format!("rerun `{}` with the original inputs", present(command)),
            )
        } else if self.operation.starts_with("abandon ") {
            (
                "abandon",
                "repeat `snel flagversions MS abandon` with the original backups".into(),
            )
        } else if matches!(self.operation.as_str(), "apply" | "apply replay") {
            (
                "apply",
                "rerun the owning stage (for `snel apply`, the whole command from DATA) with its run directory and backups, never just an in-place term, or reset the outputs to DATA with `snel flagversions MS abandon`".into(),
            )
        } else if matches!(
            self.operation.as_str(),
            "selfcal 1GC copy" | "selfcal replay"
        ) {
            (
                "selfcal 1GC copy",
                "rerun `snel selfcal` with the original run directory and flag backup, or use `snel flagversions MS abandon` and start selfcal from a new apply".into(),
            )
        } else {
            (
                self.operation.as_str(),
                "rerun the original command from clean inputs".into(),
            )
        };
        self.interrupted_with_hint(path, name, what, &hint)
    }

    pub(crate) fn interrupted_with_hint(
        &self,
        path: &Path,
        name: &str,
        what: &str,
        hint: &str,
    ) -> MsError {
        MsError(format!(
            "{}: {KEY}: {what} to {name} was interrupted, attempt {}. To repair, {hint}.",
            path.display(),
            self.id
        ))
    }
}

/// The physical row identifiers, in the order docs/limits.md gives.
pub(crate) const ROW_IDS: [&str; 10] = [
    "TIME",
    "ANTENNA1",
    "ANTENNA2",
    "FIELD_ID",
    "DATA_DESC_ID",
    "SCAN_NUMBER",
    "ARRAY_ID",
    "OBSERVATION_ID",
    "FEED1",
    "FEED2",
];

/// The digest of the row identifiers of a whole table, from consecutive reads
/// of [`ROW_IDS`] that the caller also selects its rows from (issue #698).
/// The native reader and writer both require a little-endian host.
#[derive(Default)]
pub(crate) struct RowDigest {
    hash: Sha256,
    rows: u64,
}

impl RowDigest {
    /// The next `n` rows: `columns` in the order of [`ROW_IDS`].
    pub fn update(&mut self, columns: &[ColumnData], n: u64) -> Result<()> {
        if columns.len() != ROW_IDS.len() {
            return Err(invalid("row identifiers missing"));
        }
        let mut rows = vec![0; n as usize * 44];
        let mut offset = 0;
        for (name, data) in ROW_IDS.iter().zip(columns) {
            let (ty, width) = if *name == "TIME" {
                (DataType::Double, 8)
            } else {
                (DataType::Int, 4)
            };
            if data.dtype != Some(ty) || data.bytes.len() != n as usize * width {
                return Err(invalid(format!("invalid row identifier {name}")));
            }
            for (r, x) in rows
                .as_chunks_mut::<44>()
                .0
                .iter_mut()
                .zip(data.bytes.chunks_exact(width))
            {
                r[offset..offset + width].copy_from_slice(x);
            }
            offset += width;
        }
        self.hash.update(rows);
        self.rows += n;
        Ok(())
    }

    /// Lower case hex, or an error unless exactly `nrows` rows went in.
    pub fn finish(self, nrows: u64) -> Result<String> {
        if self.rows != nrows {
            return Err(invalid(format!(
                "row digest over {} of {nrows} rows",
                self.rows
            )));
        }
        Ok(format!("{:x}", self.hash.finalize()))
    }
}

pub(crate) fn attempt_id() -> String {
    use std::sync::atomic::{AtomicU64, Ordering};
    static NEXT: AtomicU64 = AtomicU64::new(0);
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default();
    format!(
        "{:x}-{:x}-{:x}",
        now.as_nanos(),
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    )
}

/// Held only by the writer that published this attempt. Unlike a model
/// prediction, an apply can depend on every output's previous values.
pub(crate) struct Apply {
    pub attempt: Attempt,
    other: Pending,
    pub revision: i64,
}

impl Apply {
    pub fn prepare(
        table: &Table,
        revision: i64,
        operation: &str,
        names: Vec<String>,
        shape: [i64; 2],
        id: String,
        resume: bool,
    ) -> Result<(Self, String)> {
        let mut columns = Vec::new();
        for name in names {
            let (ty, dims) = match name.as_str() {
                "FLAG" => (DataType::Bool, 2),
                "WEIGHT" => (DataType::Float, 1),
                "WEIGHT_SPECTRUM" => (DataType::Float, 2),
                _ => (DataType::Complex, 2),
            };
            columns.push(Column {
                name,
                dtype: ty.code(),
                shape: shape[..dims].to_vec(),
            });
        }
        let mut digest = RowDigest::default();
        for start in (0..table.nrows).step_by(65536) {
            let count = (table.nrows - start).min(65536);
            digest.update(&table.read_scalars(&ROW_IDS, start, count)?, count)?;
        }
        let mut mark = Pending::for_write(table, digest.finish(table.nrows)?)?;
        let attempt = Attempt {
            id,
            operation: operation.into(),
            columns,
        };
        // The journal identifies one exact interrupted writer. The first
        // phase restores its inputs. Only the still-blocked output can be
        // carried into a new whole apply, never a direct in-place retry.
        if resume {
            let i = mark
                .attempts
                .iter()
                .position(|a| a.id == attempt.id)
                .ok_or_else(|| invalid("interrupted attempt no longer present"))?;
            let old = mark.attempts.remove(i);
            let replay = matches!(old.operation.as_str(), "apply replay" | "selfcal replay")
                && old.columns.len() == 1
                && old.columns.first() == attempt.columns.first()
                && operation == "apply";
            // Once reset starts, the prefix recorded by a selfcal checkpoint
            // may already contain DATA. Only another reset can take it over.
            let abandon = operation.strip_prefix("abandon ") == Some(old.operation.as_str())
                && matches!(
                    old.operation.as_str(),
                    "apply" | "apply replay" | "selfcal 1GC copy" | "selfcal replay"
                )
                && old.columns == attempt.columns;
            if old != attempt && !replay && !abandon {
                return Err(invalid("interrupted apply plan changed"));
            }
        }
        for col in &attempt.columns {
            mark.check(&table.path, &col.name)?;
        }
        mark.attempts.push(attempt.clone());
        let begin = mark.encode()?;
        mark.attempts.pop();
        Ok((
            Self {
                attempt,
                other: mark,
                revision,
            },
            begin,
        ))
    }

    /// A restored FLAG and a completed 1GC copy can be read by the solve.
    /// Keep the output inaccessible until replay has replaced every chunk.
    pub fn finish(mut self, keep: Option<&str>) -> Result<Option<String>> {
        if let Some(name) = keep {
            self.attempt
                .columns
                .retain(|c| c.name == name && c.dtype == DataType::Complex.code());
            if self.attempt.columns.len() != 1 {
                return Err(invalid("missing output for replay"));
            }
            self.attempt.operation = if self.attempt.operation == "selfcal 1GC copy" {
                "selfcal replay"
            } else {
                "apply replay"
            }
            .into();
            self.other.attempts.push(self.attempt);
        }
        (!self.other.attempts.is_empty())
            .then(|| self.other.encode())
            .transpose()
    }
}

pub(crate) struct ModelMarks {
    pub begin: String,
    pub finish: Option<String>,
    pub initialize: bool,
}

impl ModelMarks {
    /// Prepare both publications under the writer lock. A retry replaces
    /// its own attempt and leaves every unrelated attempt intact. `digest` is
    /// the [`RowDigest`] of the whole table under that same lock.
    #[allow(clippy::too_many_arguments)]
    pub fn prepare(
        table: &Table,
        digest: String,
        id: &str,
        command: &str,
        name: &str,
        shape: [i64; 2],
        rows: &[u64],
        mapped: &[usize],
        added: bool,
    ) -> Result<Self> {
        let mut mark = Pending::for_write(table, digest)?;
        let column = Column {
            name: name.into(),
            dtype: DataType::Complex.code(),
            shape: shape.into(),
        };
        // UVW cuts can select different rows with identical argv and row
        // identifiers. A narrower retry would leave a flushed prefix behind.
        let mut selection = Sha256::new();
        selection.update((rows.len() as u64).to_le_bytes());
        for index in rows.iter().copied().chain(mapped.iter().map(|&i| i as u64)) {
            selection.update(index.to_le_bytes());
        }
        let key = format!("{:x} | {command}", selection.finalize());
        let init = format!("model init {key}");
        let update = format!("model update {key}");
        let mut initialize = added;
        if let Some(i) = mark
            .attempts
            .iter()
            .position(|a| a.columns.iter().any(|c| c.name == name))
        {
            let a = &mark.attempts[i];
            let is = |operation: &str| same_operation(&a.operation, operation);
            if a.columns.as_slice() != std::slice::from_ref(&column)
                || !(is(&init) || (!added && is(&update)))
            {
                return Err(a.interrupted(&table.path, name));
            }
            initialize = is(&init);
            mark.attempts.remove(i);
        }
        let (begin, finish) = mark.publications(Attempt {
            id: id.into(),
            operation: if initialize { init } else { update },
            columns: vec![column],
        })?;
        Ok(Self {
            begin,
            finish,
            initialize,
        })
    }
}

/// Leave unrelated keyword formats on the old skip path. Only a complete
/// public keyword object containing the name can have a match. Parse the
/// actual field descriptor, never treat a substring as a mark.
pub(crate) fn read_keywords(c: &mut Cursor<'_>, nrows: u64) -> Result<Option<Pending>> {
    let start = c.pos;
    c.skip_object().map_err(invalid)?;
    let raw = c
        .bytes
        .get(start..c.pos)
        .ok_or_else(|| invalid("truncated keyword record"))?;
    if !raw.windows(KEY.len()).any(|w| w == KEY.as_bytes()) {
        return Ok(None);
    }
    let record = Record::read(&mut Cursor::new(raw, true)).map_err(invalid)?;
    from_keywords(&record, nrows)
}

fn from_keywords(record: &Record, nrows: u64) -> Result<Option<Pending>> {
    let Some(i) = record.field(KEY) else {
        return Ok(None);
    };
    if record.desc.fields[i].dtype != tp::STRING
        || record.desc.fields[i + 1..].iter().any(|f| f.name == KEY)
    {
        return Err(invalid("expected a single string keyword"));
    }
    let Value::Raw(raw) = &record.values[i] else {
        return Err(invalid("expected a string"));
    };
    let json = raw.get(4..).ok_or_else(|| invalid("truncated string"))?;
    Pending::decode(json, nrows).map(Some)
}

/// Cell readers that already parsed table.dat do not need to open the
/// whole MS (not all of their storage managers support Table::open).
pub(crate) fn from_dat(dat: &TableDat, nrows: u64) -> Result<Option<Pending>> {
    let pending = from_keywords(&dat.keywords, nrows)?;
    if let Some(p) = &pending {
        for (c, b) in dat.columns.iter().zip(&dat.bindings) {
            let shape = b
                .shape
                .as_ref()
                .and_then(Option::as_deref)
                .or(c.shape.as_deref())
                .unwrap_or_default();
            p.check_schema(&c.name, c.dtype, c.is_array(), c.ndim, shape)?;
        }
    }
    Ok(pending)
}
