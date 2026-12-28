pub const CAL_SUBTABLES: [&str; 5] ; // value withheld

pub const CAL_MANAGER: &str ; // value withheld

#[derive(Clone, Debug)]
pub struct CalTable {
    pub vis_cal: String,
    pub float_param: bool,
    pub ms_name: String,
    pub pol_basis: String,
    pub casa_version: String,
}

pub fn main_spec(cal: &CalTable) -> Result<TableSpec>;

pub fn subtable_spec(name: &str) -> Result<TableSpec>;
