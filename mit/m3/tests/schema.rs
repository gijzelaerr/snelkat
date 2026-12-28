// SPDX-License-Identifier: MIT
//! Check the static data directly, independently of the constructor doubles.
mod support;

use m3::ms_create::{ColDef, Kw, KwDef};
use m3::ms_schema::{CT_MAIN, MS_MAIN, MS_SPECTRAL_WINDOW};
use support::CATALOG;

const SPEC: &str = include_str!("../../../research/mit-spec-m3.md");

fn names(keys: &[KwDef]) -> Vec<&'static str> {
    keys.iter().map(|k| k.name).collect()
}

fn fields(kw: Kw) -> &'static [KwDef] {
    match kw {
        Kw::R(record) => record,
        _ => panic!("expected a nested record, got {kw:?}"),
    }
}

fn string(kw: Kw) -> &'static str {
    match kw {
        Kw::S(value) => value,
        _ => panic!("expected a string, got {kw:?}"),
    }
}

// Render a descriptor in the vocabulary of the frozen Markdown rows. Reject
// extra fields, wrong variants and wrong order even if values would match.
fn metadata(col: &ColDef) -> (String, String) {
    let keys = col.keywords;
    let absent = "–".to_string();
    if keys.is_empty() {
        return (absent.clone(), absent);
    }
    if keys[0].name == "CATEGORY" {
        assert_eq!(names(keys), ["CATEGORY"]);
        assert!(matches!(keys[0].value, Kw::Sa([])));
        return (absent, "CATEGORY".into());
    }
    let Kw::Sa(units) = keys[0].value else {
        panic!("expected string array")
    };
    let units = units.join(",");
    if keys.len() == 1 {
        assert_eq!(names(keys), ["QuantumUnits"]);
        return (units, absent);
    }
    assert_eq!(names(keys), ["QuantumUnits", "MEASINFO"]);
    let info = fields(keys[1].value);
    if string(info[0].value) == "frequency" {
        assert_eq!(
            names(info),
            ["type", "VarRefCol", "TabRefTypes", "TabRefCodes"]
        );
        (units, "variable".into())
    } else {
        assert_eq!(names(info), ["type", "Ref"]);
        (
            units,
            format!("{}/{}", string(info[0].value), string(info[1].value)),
        )
    }
}

#[test]
fn calibration_template_leaves_parameter_to_constructor() {
    for name in ["CPARAM", "FPARAM"] {
        assert!(CT_MAIN.column(name).is_none(), "CT_MAIN contains {name}");
    }
    assert_eq!(CT_MAIN.columns.len(), 12);
}

#[test]
fn descriptor_headers_before_construction() {
    for (label, table) in CATALOG {
        let expected = match label {
            // The constructor supplies the VisCal name at runtime.
            "CT_MAIN" => ("", "1.0", "New calibration table"),
            _ => ("", "", ""),
        };
        assert_eq!(
            (table.name, table.version, table.comment),
            expected,
            "{label}"
        );
    }
}

#[test]
fn ordered_descriptors_b040_to_b181() {
    let (_, columns) = SPEC.split_once("## Ordered column descriptors").unwrap();
    let mut blocks = columns.split("\n### ").skip(1);
    let mut id = 40;
    for (label, table) in CATALOG {
        let calibration = label == "CT_MAIN";
        let block = blocks.next().unwrap();
        let heading = match label {
            "MAIN" => "MS MAIN",
            "CT_MAIN" => "Calibration MAIN",
            child => child,
        };
        assert_eq!(block.lines().next(), Some(heading));
        let mut cols = table.columns.iter().enumerate();
        for line in block.lines().filter(|s| s.starts_with("| B")) {
            let row: Vec<_> = line.split('|').map(str::trim).collect();
            let tag = format!("B{id:03}");
            id += 1;
            assert_eq!(row[1], tag);
            // The replay checks the two possible descriptors added at slot 9.
            if matches!(row[1], "B176" | "B177") {
                assert!(calibration);
                assert_eq!(row[2], "9");
                continue;
            }
            let (i, col) = cols.next().expect("missing template column");
            let slot = i + 1 + usize::from(calibration && i >= 8);
            assert_eq!(row[2], slot.to_string(), "{tag}");
            assert_eq!(row[3].trim_matches('`'), col.name, "{tag} in {label}");
            assert!(std::ptr::eq(table.column(col.name).unwrap(), col), "{tag}");
            let dtype = match col.dtype {
                0 => "boolean",
                5 => "int",
                7 => "float",
                8 => "double",
                9 => "complex",
                11 => "string",
                code => panic!("{tag} code {code}"),
            };
            assert_eq!(row[4], dtype, "{tag}");
            let cell = if !col.array {
                assert!(col.shape.is_empty());
                assert_eq!(col.ndim, 0, "{tag}");
                "scalar".into()
            } else if col.shape.is_empty() {
                col.ndim.to_string()
            } else {
                format!("{} {:?}", col.ndim, col.shape)
            };
            assert_eq!(row[5], cell, "{tag}");
            assert_eq!(row[6], col.option.to_string(), "{tag}");
            let (units, measure) = metadata(col);
            assert_eq!(
                (row[7], row[8]),
                (units.as_str(), measure.as_str()),
                "{tag}"
            );
        }
        assert!(cols.next().is_none(), "extra column in {label}");
    }
    assert_eq!(id, 182);
}

#[test]
fn managers_b030_to_b033() {
    for (label, table) in CATALOG {
        for col in table.columns {
            let expected = match (label, col.name) {
                ("POINTING", "ANTENNA_ID") => ("StandardStMan", "SSMPointing"),
                ("POINTING", _) => ("IncrementalStMan", "ISMPointing"),
                ("CT_MAIN", _) => ("StandardStMan", "MSMTAB"),
                _ => ("StandardStMan", "StandardStMan"),
            };
            assert_eq!((col.dm, col.group), expected, "{label}.{}", col.name);
        }
    }
}

#[test]
fn table_keywords_review_three() {
    for (label, table) in CATALOG {
        if !matches!(label, "MAIN" | "CT_MAIN") {
            assert!(table.keywords.is_empty(), "{label}");
        }
    }
    assert_eq!(names(MS_MAIN.keywords), ["MS_VERSION"]);
    let Kw::F(version) = MS_MAIN.keywords[0].value else {
        panic!("P04 requires Float")
    };
    assert_eq!(version.to_bits(), 2.0_f32.to_bits());
    assert_eq!(
        names(CT_MAIN.keywords),
        [
            "ParType",
            "MSName",
            "VisCal",
            "PolBasis",
            "CASA_Version",
            "OBSERVATION",
            "ANTENNA",
            "FIELD",
            "SPECTRAL_WINDOW",
            "HISTORY",
        ]
    );
    for field in &CT_MAIN.keywords[..5] {
        assert!(matches!(field.value, Kw::S(_)));
    }
    for field in &CT_MAIN.keywords[5..] {
        assert!(matches!(field.value, Kw::T(child) if child == field.name));
    }
}

#[test]
fn frequency_reference_b037_to_b039() {
    let window = &MS_SPECTRAL_WINDOW;
    for column in ["CHAN_FREQ", "REF_FREQUENCY"] {
        let info = fields(window.column(column).unwrap().keywords[1].value);
        assert_eq!(string(info[0].value), "frequency");
        assert_eq!(string(info[1].value), "MEAS_FREQ_REF");
        assert_eq!(window.column(string(info[1].value)).unwrap().dtype, 5);
        let Kw::Sa(labels) = info[2].value else {
            panic!("expected string array")
        };
        let Kw::Ua(codes) = info[3].value else {
            panic!("B038 requires uInt array")
        };
        assert_eq!(
            labels,
            [
                "REST",
                "LSRK",
                "LSRD",
                "BARY",
                "GEO",
                "TOPO",
                "GALACTO",
                "LGROUP",
                "CMB",
                "Undefined"
            ]
        );
        assert_eq!(codes, [0_u32, 1, 2, 3, 4, 5, 6, 7, 8, 64]);
    }
}

#[test]
fn calibration_template_fields_p07_to_p09() {
    // Schema scope: frequency labels live on the linked window. Solution
    // rows carry the window key and two distinct antenna IDs.
    assert!(
        CT_MAIN.keywords.iter().any(|k| {
            k.name == "SPECTRAL_WINDOW" && matches!(k.value, Kw::T("SPECTRAL_WINDOW"))
        })
    );
    for name in ["CHAN_FREQ", "REF_FREQUENCY"] {
        assert!(MS_SPECTRAL_WINDOW.column(name).is_some());
        assert!(CT_MAIN.column(name).is_none());
    }
    for name in ["SPECTRAL_WINDOW_ID", "ANTENNA1", "ANTENNA2"] {
        let field = CT_MAIN.column(name).unwrap();
        assert_eq!((field.dtype, field.array), (5, false));
    }
    for name in ["PARAMERR", "FLAG", "SNR", "WEIGHT"] {
        assert!(CT_MAIN.column(name).unwrap().array);
    }
}
