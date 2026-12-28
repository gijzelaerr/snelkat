#[derive(Clone, Debug, PartialEq)]
pub struct ColDesc {
    pub class: String,
    pub name: String,
    pub comment: String,
    pub dm_type: String,
    pub dm_group: String,
    pub dtype: i32,
    pub option: i32,
    pub ndim: i32,
    pub shape: Option<Vec<i64>>,
    pub max_length: u32,
    pub keywords: Record,
    pub derived: Vec<u8>,
}

impl ColDesc {
    pub fn is_array(&self) -> bool;
}

#[derive(Clone, Debug, PartialEq)]
pub struct ColBinding {
    pub original_name: String,
    pub seq: u32,
    pub shape: Option<Option<Vec<i64>>>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct TableDat {
    pub nrows: u64,
    pub little_endian: bool,
    pub desc_name: String,
    pub desc_version: String,
    pub desc_comment: String,
    pub keywords: Record,
    pub private_keywords: Record,
    pub columns: Vec<ColDesc>,
    pub set_version: i32,
    pub storage: (i32, i32),
    pub seq_count: u32,
    pub managers: Vec<(String, u32)>,
    pub bindings: Vec<ColBinding>,
    pub blobs: Vec<Vec<u8>>,
}

impl TableDat {
    pub fn parse(bytes: &[u8]) -> Result<Self>;
    pub fn serialise(&self) -> Vec<u8>;
    pub fn column(&self, name: &str) -> Result<usize>;
}

pub fn column_class(dtype: i32, array: bool) -> Result<String>;
