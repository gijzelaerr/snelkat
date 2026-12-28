pub const LOCK_REQUESTS: usize ; // value withheld

pub struct LockFile {
    // private fields withheld
}

impl LockFile {
    pub fn acquire(dir: &Path, attempts: u32, wait: std::time::Duration) -> Result<Self>;
    pub fn contents(&mut self) -> Result<Vec<u8>>;
    pub fn reassert(&self) -> Result<()>;
    pub fn write_sync( &mut self, nrows: u64, ncolumns: u32, table_changed: bool, dm_changed: &[bool], ) -> Result<()>;
}

pub(crate) fn unsupported_manager(kind: &str) -> String;

pub struct TableWriter {
    pub dir: PathBuf,
    pub dat: TableDat,
    pub nrows: u64,
    // private fields withheld
}

pub fn table_info_text(kind: &str, sub_kind: &str, readme: &str) -> String;

impl TableWriter {
    pub fn open(path: impl AsRef<Path>, attempts: u32, wait: std::time::Duration) -> Result<Self>;
    pub fn open_to_check( path: impl AsRef<Path>, attempts: u32, wait: std::time::Duration, ) -> Result<Self>;
    pub(crate) fn from_new( dir: PathBuf, lock: LockFile, dat: TableDat, mgrs: Vec<NewMgr>, info: String, mf: Option<crate::multifile::Container>, ) -> Self;
    pub fn mark_changed(&mut self) -> Result<()>;
    pub fn put_info(&mut self, kind: &str, sub_kind: &str, readme: &str) -> Result<()>;
    pub fn add_hypercube( &mut self, name: &str, shape: &[i64], tile: &[i64], values: crate::aipsio::Record, ) -> Result<()>;
    pub fn extend_hypercube( &mut self, name: &str, incr: u64, values: crate::aipsio::Record, ) -> Result<()>;
    pub fn add_rows(&mut self, n: u64) -> Result<()>;
    pub fn remove_rows(&mut self, rows: &[u64]) -> Result<()>;
    pub fn put_cell(&mut self, name: &str, row: u64, shape: &[i64], data: &[u8]) -> Result<()>;
    pub fn put_string_cells( &mut self, name: &str, start: u64, count: u64, shape: &[i64], strings: &[String], ) -> Result<()>;
    pub fn put_string_cell( &mut self, name: &str, row: u64, shape: &[i64], strings: &[String], ) -> Result<()>;
    pub fn check_fallback(&self, name: &str) -> Result<()>;
    pub fn is_defined(&mut self, name: &str, row: u64) -> Result<bool>;
    pub fn read_cells(&mut self, name: &str, start: u64, count: u64) -> Result<Vec<Cell>>;
    pub(crate) fn read_model_storage( &mut self, name: &str, start: u64, count: u64, ) -> Result<ColumnData>;
    pub fn read_column(&mut self, name: &str, start: u64, count: u64) -> Result<ColumnData>;
    pub fn read_column_slice( &mut self, name: &str, start: u64, count: u64, slice: Option<&[(i64, i64)]>, ) -> Result<ColumnData>;
    pub fn read_rows( &mut self, name: &str, rows: &[u64], slice: Option<&[(i64, i64)]>, ) -> Result<ColumnData>;
    pub fn put_column( &mut self, name: &str, start: u64, count: u64, shape: &[i64], data: &[u8], ) -> Result<()>;
    pub fn check_close(&self) -> Result<()>;
    pub fn check_put( &mut self, name: &str, start: u64, count: u64, shape: &[i64], read: bool, ) -> Result<()>;
    pub fn check_room(&self, name: &str, rows: &[u64]) -> Result<()>;
    pub fn put_strings(&mut self, name: &str, start: u64, values: &[String]) -> Result<()>;
    pub fn put_keyword( &mut self, column: Option<&str>, path: &[&str], value: KeywordValue, ) -> Result<()>;
    pub fn remove_keyword(&mut self, column: Option<&str>, path: &[&str]) -> Result<()>;
    pub fn check_add_column(&self, spec: &NewColumn) -> Result<()>;
    pub fn add_column(&mut self, spec: &NewColumn) -> Result<()>;
    pub(crate) fn enable_model_puts(&mut self, name: &str) -> Result<()>;
    pub(crate) fn explicit_publication(&mut self);
    pub(crate) fn revision(&self) -> Result<i64>;
    pub(crate) fn publish( &mut self, phase: &str, revision: i64, pending: Option<String>, ) -> Result<()>;
    pub(crate) fn check_column_sync(&self, name: &str) -> Result<()>;
    pub(crate) fn sync_column(&mut self, name: &str) -> Result<()>;
    pub fn set_sync(&mut self, on: bool);
    pub fn flush(&mut self) -> Result<()>;
    pub fn close(mut self) -> Result<()>;
}

impl TableWriter {
    pub fn discard(mut self) -> Result<()>;
    pub fn abandon(mut self);
}

pub struct NewMgr(Mgr);

impl NewMgr {
    pub fn other(reason: &str) -> Self;
    pub fn standard( dir: &Path, seq: u32, name: &str, columns: &[(ColDesc, ColBinding)], nrows: u64, bucket_rows: u32, bucket_size: u32, cache: u32, big: bool, ) -> Result<(Self, Vec<u8>)>;
    pub fn memory() -> Self;
    pub fn tds( dir: &Path, seq: u32, name: &str, columns: &[(ColDesc, ColBinding)], data: &[String], coord: &[String], id: &[String], nrdim: u32, nrows: u64, big: bool, ) -> Result<Self>;
    pub fn tiled_cell( dir: &Path, seq: u32, name: &str, dtypes: Vec<i32>, cell: Option<Vec<i64>>, ndim: usize, tile: Vec<i64>, nrows: u64, big: bool, ) -> Result<Self>;
    pub fn reports_creation(&self) -> bool;
    pub fn ism( dir: &Path, seq: u32, name: &str, columns: &[(ColDesc, ColBinding)], nrows: u64, bucket_size: u32, cache: u32, big: bool, ) -> Result<(Self, Vec<u8>)>;
    pub fn tiled( dir: &Path, seq: u32, column: bool, name: &str, dtypes: Vec<i32>, cell: Option<Vec<i64>>, ndim: usize, tile: Vec<i64>, nrows: u64, big: bool, ) -> Result<Self>;
}
