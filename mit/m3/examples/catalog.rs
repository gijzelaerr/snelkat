// SPDX-License-Identifier: MIT
//! Export only the observable schema to the probe replay. All text fields in
//! this fixture are printable ASCII, so Rust debug quoting is JSON compatible.
#[path = "../tests/support/mod.rs"]
mod support;

use m3::caltable::{CAL_MANAGER, CAL_SUBTABLES};
use m3::ms_create::DEFAULT_SUBTABLES;
use m3::ms_create::{ColDef, Kw, KwDef};
use std::hint::black_box;
use std::time::Instant;
use support::CATALOG;

fn keys(record: &[KwDef]) -> String {
    let entries = record.iter().map(|field| {
        let value = match field.value {
            Kw::F(x) => format!(r#"["Float",{}]"#, x.to_bits()),
            Kw::S(s) => format!(r#"["String",{s:?}]"#),
            Kw::Sa(a) => format!(r#"["String[]",{a:?}]"#),
            Kw::Ua(a) => format!(r#"["uInt[]",{a:?}]"#),
            Kw::R(r) => format!(r#"["Record",{}]"#, keys(r)),
            Kw::T(t) => format!(r#"["Table",{t:?}]"#),
            other => panic!("unexpected keyword {other:?}"),
        };
        format!("[{:?},{value}]", field.name)
    });
    format!("[{}]", entries.collect::<Vec<_>>().join(","))
}

fn column(c: &ColDef) -> String {
    format!(
        concat!(
            r#"{{"name":{:?},"dtype":{},"array":{},"ndim":{},"shape":{:?},"option":{},"#,
            r#""dm":{:?},"group":{:?},"keys":{}}}"#
        ),
        c.name,
        c.dtype,
        c.array,
        c.ndim,
        c.shape,
        c.option,
        c.dm,
        c.group,
        keys(c.keywords)
    )
}

// The only work available on both sides of the public ms_describe boundary
// is returning the ordered triples. This side starts from resident descriptors.
fn describe(name: &str) -> Vec<(String, i32, bool)> {
    let name = if name.is_empty() { "MAIN" } else { name };
    let (_, table) = CATALOG.iter().find(|(label, _)| *label == name).unwrap();
    table
        .columns
        .iter()
        .map(|c| (c.name.to_owned(), c.dtype, c.array))
        .collect()
}

fn main() {
    let names: Vec<_> = std::env::args().skip(1).collect();
    println!(
        r#"{{"version":"{}","ms":{DEFAULT_SUBTABLES:?},"cal":{CAL_SUBTABLES:?},"group":{CAL_MANAGER:?}}}"#,
        env!("CARGO_PKG_VERSION")
    );
    for (label, table) in CATALOG {
        let header = [table.name, table.version, table.comment];
        let cols = table
            .columns
            .iter()
            .map(column)
            .collect::<Vec<_>>()
            .join(",");
        println!(
            r#"{{"label":{label:?},"desc_header":{header:?},"keys":{},"columns":[{cols}]}}"#,
            keys(table.keywords)
        );
    }
    if !names.is_empty() {
        for name in &names {
            let cols = describe(name)
                .into_iter()
                .map(|(n, t, a)| format!("[{n:?},{t},{a}]"));
            println!(
                r#"{{"input":{name:?},"triples":[{}]}}"#,
                cols.collect::<Vec<_>>().join(",")
            );
        }
        let loops = 1000;
        for _ in 0..7 {
            let start = Instant::now();
            for _ in 0..loops {
                for name in &names {
                    black_box(describe(black_box(name)));
                }
            }
            let ns = start.elapsed().as_nanos();
            println!(r#"{{"ns":{ns},"loops":{loops}}}"#);
        }
    }
}
