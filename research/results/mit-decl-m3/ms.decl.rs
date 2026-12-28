#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MsError(pub String);

pub type Result<T> = std::result::Result<T, MsError>;

impl Table {
    pub fn open(path: impl AsRef<Path>) -> Result<Self>;
    pub fn open_with_rows(path: impl AsRef<Path>, rows: Option<u64>) -> Result<Self>;
    pub fn pending(&self) -> Option<&Pending>;
    pub fn check_fallback(&self, name: &str) -> Result<()>;
    pub fn column(&self, name: &str) -> Result<usize>;
    pub fn cell_defined(&self, name: &str, row: u64) -> Result<bool>;
    pub(crate) fn check_arrays( &self, name: &str, start: u64, count: u64, shape: Option<&[i64]>, ) -> Result<()>;
    pub fn read_column(&self, name: &str, start: u64, count: u64) -> Result<ColumnData>;
    pub(crate) fn read_scalars( &self, names: &[&str], start: u64, count: u64, ) -> Result<Vec<ColumnData>>;
    pub fn read_column_slice( &self, name: &str, start: u64, count: u64, slice: Option<&[(i64, i64)]>, ) -> Result<ColumnData>;
    pub(crate) fn read_storage( &self, name: &str, start: u64, count: u64, slice: Option<&[(i64, i64)]>, ) -> Result<ColumnData>;
    pub fn read_rows( &self, name: &str, rows: &[u64], slice: Option<&[(i64, i64)]>, ) -> Result<ColumnData>;
    pub fn describe_json(&self) -> String;
}
