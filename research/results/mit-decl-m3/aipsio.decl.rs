pub mod tp {
    pub const BOOL: i32 ; // value withheld
    pub const CHAR: i32 ; // value withheld
    pub const UCHAR: i32 ; // value withheld
    pub const SHORT: i32 ; // value withheld
    pub const USHORT: i32 ; // value withheld
    pub const INT: i32 ; // value withheld
    pub const UINT: i32 ; // value withheld
    pub const FLOAT: i32 ; // value withheld
    pub const DOUBLE: i32 ; // value withheld
    pub const COMPLEX: i32 ; // value withheld
    pub const DCOMPLEX: i32 ; // value withheld
    pub const STRING: i32 ; // value withheld
    pub const TABLE: i32 ; // value withheld
    pub const ARRAY_BOOL: i32 ; // value withheld
    pub const ARRAY_STRING: i32 ; // value withheld
    pub const RECORD: i32 ; // value withheld
    pub const INT64: i32 ; // value withheld
    pub const ARRAY_INT64: i32 ; // value withheld
    pub fn array_of(code: i32) -> Option<i32>;
    pub fn scalar_of(code: i32) -> Option<i32>;
    pub fn is_array(code: i32) -> bool;
    pub fn scalar_size(code: i32) -> usize;
    pub fn array_object_name(code: i32) -> &'static str;
}

#[derive(Clone, Debug, PartialEq)]
pub struct Record {
    pub desc: RecordDesc,
    pub record_type: i32,
    pub values: Vec<Value>,
}

impl Record {
    pub fn read(c: &mut Cursor<'_>) -> Result<Self>;
    pub fn write(&self, w: &mut Writer);
    pub fn write_kind(&self, w: &mut Writer, kind: &str);
    pub fn field(&self, name: &str) -> Option<usize>;
    pub fn define(&mut self, name: &str, value: KeywordValue) -> Result<()>;
    pub fn set_comment(&mut self, name: &str, comment: &str) -> Result<()>;
    pub fn subrecord_mut(&mut self, name: &str) -> Result<&mut Record>;
    pub fn remove(&mut self, name: &str) -> Result<()>;
}

#[derive(Clone, Debug)]
pub enum KeywordValue {
    Scalar(i32, Vec<u8>),
    String(String),
    Array(i32, Vec<i64>, Vec<u8>),
    StringArray(Vec<i64>, Vec<String>),
    Record,
    Table(String),
}
