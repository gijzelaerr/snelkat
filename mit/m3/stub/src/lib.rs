// SPDX-License-Identifier: MIT
//! Declarations consumed by M3 and its replay, from research/results/mit-decl-m3.
//! No table IO or record encoding.

pub mod aipsio {
    // B035, scalar type codes (also used with ColDef::array).
    pub mod tp {
        pub const BOOL: i32 = 0;
        pub const INT: i32 = 5;
        pub const FLOAT: i32 = 7;
        pub const DOUBLE: i32 = 8;
        pub const COMPLEX: i32 = 9;
        pub const STRING: i32 = 11;
    }
}

pub mod ms_create {
    // B002, review 3. The complete-tree constructor owns these links.
    pub const DEFAULT_SUBTABLES: [&str; 12] = [
        "ANTENNA",
        "DATA_DESCRIPTION",
        "FEED",
        "FLAG_CMD",
        "FIELD",
        "HISTORY",
        "OBSERVATION",
        "POINTING",
        "POLARIZATION",
        "PROCESSOR",
        "SPECTRAL_WINDOW",
        "STATE",
    ];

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

    pub const fn k(name: &'static str, value: Kw, comment: &'static str) -> KwDef {
        KwDef {
            name,
            value,
            comment,
        }
    }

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

    impl TableDef {
        pub fn column(&self, name: &str) -> Option<&ColDef> {
            self.columns.iter().find(|col| col.name == name)
        }
    }
}

pub mod caltable {
    // B025 and B033, review 3.
    pub const CAL_SUBTABLES: [&str; 5] = [
        "OBSERVATION",
        "ANTENNA",
        "FIELD",
        "SPECTRAL_WINDOW",
        "HISTORY",
    ];
    pub const CAL_MANAGER: &str = "MSMTAB";
}
