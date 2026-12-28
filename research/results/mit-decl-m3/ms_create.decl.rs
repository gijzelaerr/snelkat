#[derive(Clone, Copy, Debug)]
pub enum Kw {
    S(&'static str),
    Sa(&'static [&'static str]),
    F(f32),
    D(f64),
    I(i32),
    Ua(&'static [u32]),
    R(&'static [KwDef]),
    T(&'static str),
}

#[derive(Clone, Copy, Debug)]
pub struct KwDef {
    pub name: &'static str,
    pub value: Kw,
    pub comment: &'static str,
}

pub const fn k(name: &'static str, value: Kw, comment: &'static str) -> KwDef;

#[derive(Clone, Copy, Debug)]
pub struct ColDef {
    pub name: &'static str,
    pub dtype: i32,
    pub array: bool,
    pub ndim: i32,
    pub shape: &'static [i64],
    pub option: i32,
    pub dm: &'static str,
    pub group: &'static str,
    pub comment: &'static str,
    pub keywords: &'static [KwDef],
}

#[derive(Clone, Copy, Debug)]
pub struct TableDef {
    pub name: &'static str,
    pub version: &'static str,
    pub comment: &'static str,
    pub keywords: &'static [KwDef],
    pub columns: &'static [ColDef],
}

pub fn keywords_record(defs: &[KwDef]) -> Result<Record>;

impl ColDef {
    pub fn desc(&self) -> Result<ColDesc>;
}

impl TableDef {
    pub fn columns(&self) -> Result<Vec<ColDesc>>;
    pub fn column(&self, name: &str) -> Option<&ColDef>;
}

#[derive(Clone, Debug)]
pub struct NewColumn {
    pub name: String,
    pub dtype: i32,
    pub array: bool,
    pub ndim: i32,
    pub shape: Vec<i64>,
    pub option: i32,
    pub max_length: u32,
    pub comment: String,
    pub dm_type: String,
    pub dm_group: String,
    pub keywords: Record,
}

pub fn new_coldesc(c: &NewColumn) -> Result<ColDesc>;

#[derive(Clone, Debug, Default)]
pub struct ManagerSpec {
    pub kind: String,
    pub name: String,
    pub columns: Vec<String>,
    pub bucket_size: u32,
    pub bucket_rows: u32,
    pub cache: u32,
    pub tile: Vec<i64>,
    pub ism_computed: bool,
}

#[derive(Clone, Debug, Default)]
pub struct Hypercolumn {
    pub name: String,
    pub ndim: u32,
    pub data: Vec<String>,
    pub coord: Vec<String>,
    pub id: Vec<String>,
}

#[derive(Clone, Debug, Default)]
pub struct TableSpec {
    pub desc_name: String,
    pub desc_version: String,
    pub desc_comment: String,
    pub keywords: Record,
    pub columns: Vec<ColDesc>,
    pub managers: Vec<ManagerSpec>,
    pub info: (String, String, String),
    pub private_keywords: Record,
    pub big_endian: bool,
    pub multifile: bool,
    pub block_size: i64,
    pub hypercolumns: Vec<Hypercolumn>,
}

pub fn create_table(path: impl AsRef<Path>, spec: &TableSpec, nrows: u64) -> Result<TableWriter>;

pub const DEFAULT_SUBTABLES: [&str; 12] ; // value withheld

pub fn ms_table_def(name: &str) -> Result<&'static TableDef>;

pub fn ms_table_spec(name: &str, extra: &[ColDesc], managers: &[ManagerSpec]) -> Result<TableSpec>;

pub fn default_ms_subtable( name: &str, path: impl AsRef<Path>, extra: &[ColDesc], managers: &[ManagerSpec], ) -> Result<TableWriter>;

pub fn default_ms( path: impl AsRef<Path>, extra: &[ColDesc], managers: &[ManagerSpec], ) -> Result<TableWriter>;
