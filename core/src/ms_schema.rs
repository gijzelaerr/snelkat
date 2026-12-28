// SPDX-License-Identifier: MIT
//! MS v2 and calibration descriptors, from research/mit-spec-m3.md (review 3).
//! Order matters for columns, keywords and nested records. Keep them as slices.
//! MS_MAIN describes the standalone table. The complete MS constructor appends
//! its DEFAULT_SUBTABLES links (FLAG_CMD precedes FIELD).
//! CT_MAIN is a template. The calibration constructor supplies the five strings
//! and selects exactly one of the two parameter columns for slot 9.

use crate::aipsio::tp::{BOOL, COMPLEX, DOUBLE, FLOAT, INT, STRING};
use crate::ms_create::{ColDef, Kw, KwDef, TableDef, k};

type Keys = &'static [KwDef];

const SECONDS: Keys = &[k("QuantumUnits", Kw::Sa(&["s"]), "")];
const METRES: Keys = &[k("QuantumUnits", Kw::Sa(&["m"]), "")];
const RADIANS: Keys = &[k("QuantumUnits", Kw::Sa(&["rad"]), "")];
const ANGULAR_RATE: Keys = &[k("QuantumUnits", Kw::Sa(&["rad/s"]), "")];
const HERTZ: Keys = &[k("QuantumUnits", Kw::Sa(&["Hz"]), "")];
const KELVIN: Keys = &[k("QuantumUnits", Kw::Sa(&["K"]), "")];
const CATEGORIES: Keys = &[k("CATEGORY", Kw::Sa(&[]), "")];

const EPOCH: Keys = &[
    SECONDS[0],
    k(
        "MEASINFO",
        Kw::R(&[k("type", Kw::S("epoch"), ""), k("Ref", Kw::S("UTC"), "")]),
        "",
    ),
];
const XYZ_UNITS: KwDef = k("QuantumUnits", Kw::Sa(&["m", "m", "m"]), "");
const UVW: Keys = &[
    XYZ_UNITS,
    k(
        "MEASINFO",
        Kw::R(&[k("type", Kw::S("uvw"), ""), k("Ref", Kw::S("ITRF"), "")]),
        "",
    ),
];
const POSITION: Keys = &[
    XYZ_UNITS,
    k(
        "MEASINFO",
        Kw::R(&[
            k("type", Kw::S("position"), ""),
            k("Ref", Kw::S("ITRF"), ""),
        ]),
        "",
    ),
];
const DIRECTION: Keys = &[
    k("QuantumUnits", Kw::Sa(&["rad", "rad"]), ""),
    k(
        "MEASINFO",
        Kw::R(&[
            k("type", Kw::S("direction"), ""),
            k("Ref", Kw::S("J2000"), ""),
        ]),
        "",
    ),
];

// B037-B039. The reader widens the uInt array to uint64.
const FREQUENCY: Keys = &[
    HERTZ[0],
    k(
        "MEASINFO",
        Kw::R(&[
            k("type", Kw::S("frequency"), ""),
            k("VarRefCol", Kw::S("MEAS_FREQ_REF"), ""),
            k(
                "TabRefTypes",
                Kw::Sa(&[
                    "REST",
                    "LSRK",
                    "LSRD",
                    "BARY",
                    "GEO",
                    "TOPO",
                    "GALACTO",
                    "LGROUP",
                    "CMB",
                    "Undefined",
                ]),
                "",
            ),
            k("TabRefCodes", Kw::Ua(&[0, 1, 2, 3, 4, 5, 6, 7, 8, 64]), ""),
        ]),
        "",
    ),
];

const fn scalar(name: &'static str, dtype: i32, keywords: Keys) -> ColDef {
    ColDef {
        name,
        dtype,
        array: false,
        ndim: 0,
        shape: &[],
        option: 0,
        dm: "StandardStMan",
        group: "StandardStMan",
        comment: "",
        keywords,
    }
}

const fn array(name: &'static str, dtype: i32, ndim: i32, keywords: Keys) -> ColDef {
    ColDef {
        array: true,
        ndim,
        ..scalar(name, dtype, keywords)
    }
}

// All fixed shapes in these templates are one-dimensional doubles.
const fn fixed(name: &'static str, shape: &'static [i64], keywords: Keys) -> ColDef {
    ColDef {
        shape,
        option: 5,
        ..array(name, DOUBLE, 1, keywords)
    }
}

const fn incremental(column: ColDef) -> ColDef {
    ColDef {
        dm: "IncrementalStMan",
        group: "ISMPointing",
        ..column
    }
}

const fn cal(column: ColDef) -> ColDef {
    ColDef {
        group: "MSMTAB",
        option: if column.array { 0 } else { 5 },
        ..column
    }
}

const fn table(name: &'static str, keywords: Keys, columns: &'static [ColDef]) -> TableDef {
    // Logical table names only. The probes do not expose header versions.
    TableDef {
        name,
        version: "",
        comment: "",
        keywords,
        columns,
    }
}

// B040-B060
pub static MS_MAIN: TableDef = table(
    "MAIN",
    &[k("MS_VERSION", Kw::F(2.0), "")],
    &[
        fixed("UVW", &[3], UVW),
        array("FLAG", BOOL, 2, &[]),
        array("FLAG_CATEGORY", BOOL, 3, CATEGORIES),
        array("WEIGHT", FLOAT, 1, &[]),
        array("SIGMA", FLOAT, 1, &[]),
        scalar("ANTENNA1", INT, &[]),
        scalar("ANTENNA2", INT, &[]),
        scalar("ARRAY_ID", INT, &[]),
        scalar("DATA_DESC_ID", INT, &[]),
        scalar("EXPOSURE", DOUBLE, SECONDS),
        scalar("FEED1", INT, &[]),
        scalar("FEED2", INT, &[]),
        scalar("FIELD_ID", INT, &[]),
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("INTERVAL", DOUBLE, SECONDS),
        scalar("OBSERVATION_ID", INT, &[]),
        scalar("PROCESSOR_ID", INT, &[]),
        scalar("SCAN_NUMBER", INT, &[]),
        scalar("STATE_ID", INT, &[]),
        scalar("TIME", DOUBLE, EPOCH),
        scalar("TIME_CENTROID", DOUBLE, EPOCH),
    ],
);

// B061-B068
pub static MS_ANTENNA: TableDef = table(
    "ANTENNA",
    &[],
    &[
        fixed("OFFSET", &[3], POSITION),
        fixed("POSITION", &[3], POSITION),
        scalar("TYPE", STRING, &[]),
        scalar("DISH_DIAMETER", DOUBLE, METRES),
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("MOUNT", STRING, &[]),
        scalar("NAME", STRING, &[]),
        scalar("STATION", STRING, &[]),
    ],
);

// B069-B071
pub static MS_DATA_DESCRIPTION: TableDef = table(
    "DATA_DESCRIPTION",
    &[],
    &[
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("POLARIZATION_ID", INT, &[]),
        scalar("SPECTRAL_WINDOW_ID", INT, &[]),
    ],
);

// B072-B083
pub static MS_FEED: TableDef = table(
    "FEED",
    &[],
    &[
        fixed("POSITION", &[3], POSITION),
        array("BEAM_OFFSET", DOUBLE, 2, DIRECTION),
        array("POLARIZATION_TYPE", STRING, 1, &[]),
        array("POL_RESPONSE", COMPLEX, 2, &[]),
        array("RECEPTOR_ANGLE", DOUBLE, 1, RADIANS),
        scalar("ANTENNA_ID", INT, &[]),
        scalar("BEAM_ID", INT, &[]),
        scalar("FEED_ID", INT, &[]),
        scalar("INTERVAL", DOUBLE, SECONDS),
        scalar("NUM_RECEPTORS", INT, &[]),
        scalar("SPECTRAL_WINDOW_ID", INT, &[]),
        scalar("TIME", DOUBLE, EPOCH),
    ],
);

// B084-B092
pub static MS_FIELD: TableDef = table(
    "FIELD",
    &[],
    &[
        array("DELAY_DIR", DOUBLE, 2, DIRECTION),
        array("PHASE_DIR", DOUBLE, 2, DIRECTION),
        array("REFERENCE_DIR", DOUBLE, 2, DIRECTION),
        scalar("CODE", STRING, &[]),
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("NAME", STRING, &[]),
        scalar("NUM_POLY", INT, &[]),
        scalar("SOURCE_ID", INT, &[]),
        scalar("TIME", DOUBLE, EPOCH),
    ],
);

// B093-B100
pub static MS_FLAG_CMD: TableDef = table(
    "FLAG_CMD",
    &[],
    &[
        scalar("APPLIED", BOOL, &[]),
        scalar("COMMAND", STRING, &[]),
        scalar("INTERVAL", DOUBLE, SECONDS),
        scalar("LEVEL", INT, &[]),
        scalar("REASON", STRING, &[]),
        scalar("SEVERITY", INT, &[]),
        scalar("TIME", DOUBLE, EPOCH),
        scalar("TYPE", STRING, &[]),
    ],
);

// B101-B109
pub static MS_HISTORY: TableDef = table(
    "HISTORY",
    &[],
    &[
        array("APP_PARAMS", STRING, 1, &[]),
        array("CLI_COMMAND", STRING, 1, &[]),
        scalar("APPLICATION", STRING, &[]),
        scalar("MESSAGE", STRING, &[]),
        scalar("OBJECT_ID", INT, &[]),
        scalar("OBSERVATION_ID", INT, &[]),
        scalar("ORIGIN", STRING, &[]),
        scalar("PRIORITY", STRING, &[]),
        scalar("TIME", DOUBLE, EPOCH),
    ],
);

// B110-B118
pub static MS_OBSERVATION: TableDef = table(
    "OBSERVATION",
    &[],
    &[
        fixed("TIME_RANGE", &[2], EPOCH),
        array("LOG", STRING, 1, &[]),
        array("SCHEDULE", STRING, 1, &[]),
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("OBSERVER", STRING, &[]),
        scalar("PROJECT", STRING, &[]),
        scalar("RELEASE_DATE", DOUBLE, EPOCH),
        scalar("SCHEDULE_TYPE", STRING, &[]),
        scalar("TELESCOPE_NAME", STRING, &[]),
    ],
);

// B119-B127
pub static MS_POINTING: TableDef = table(
    "POINTING",
    &[],
    &[
        incremental(array("DIRECTION", DOUBLE, 2, DIRECTION)),
        ColDef {
            group: "SSMPointing",
            ..scalar("ANTENNA_ID", INT, &[])
        },
        incremental(scalar("INTERVAL", DOUBLE, SECONDS)),
        incremental(scalar("NAME", STRING, &[])),
        incremental(scalar("NUM_POLY", INT, &[])),
        incremental(array("TARGET", DOUBLE, -1, DIRECTION)),
        incremental(scalar("TIME", DOUBLE, EPOCH)),
        incremental(scalar("TIME_ORIGIN", DOUBLE, EPOCH)),
        incremental(scalar("TRACKING", BOOL, &[])),
    ],
);

// B128-B131
pub static MS_POLARIZATION: TableDef = table(
    "POLARIZATION",
    &[],
    &[
        array("CORR_TYPE", INT, 1, &[]),
        array("CORR_PRODUCT", INT, 2, &[]),
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("NUM_CORR", INT, &[]),
    ],
);

// B132-B136
pub static MS_PROCESSOR: TableDef = table(
    "PROCESSOR",
    &[],
    &[
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("MODE_ID", INT, &[]),
        scalar("TYPE", STRING, &[]),
        scalar("TYPE_ID", INT, &[]),
        scalar("SUB_TYPE", STRING, &[]),
    ],
);

// B137-B150
pub static MS_SPECTRAL_WINDOW: TableDef = table(
    "SPECTRAL_WINDOW",
    &[],
    &[
        scalar("MEAS_FREQ_REF", INT, &[]),
        array("CHAN_FREQ", DOUBLE, 1, FREQUENCY),
        scalar("REF_FREQUENCY", DOUBLE, FREQUENCY),
        array("CHAN_WIDTH", DOUBLE, 1, HERTZ),
        array("EFFECTIVE_BW", DOUBLE, 1, HERTZ),
        array("RESOLUTION", DOUBLE, 1, HERTZ),
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("FREQ_GROUP", INT, &[]),
        scalar("FREQ_GROUP_NAME", STRING, &[]),
        scalar("IF_CONV_CHAIN", INT, &[]),
        scalar("NAME", STRING, &[]),
        scalar("NET_SIDEBAND", INT, &[]),
        scalar("NUM_CHAN", INT, &[]),
        scalar("TOTAL_BANDWIDTH", DOUBLE, HERTZ),
    ],
);

// B151-B157
pub static MS_STATE: TableDef = table(
    "STATE",
    &[],
    &[
        scalar("CAL", DOUBLE, KELVIN),
        scalar("FLAG_ROW", BOOL, &[]),
        scalar("LOAD", DOUBLE, KELVIN),
        scalar("OBS_MODE", STRING, &[]),
        scalar("REF", BOOL, &[]),
        scalar("SIG", BOOL, &[]),
        scalar("SUB_SCAN", INT, &[]),
    ],
);

// B158-B167
pub static MS_SOURCE: TableDef = table(
    "SOURCE",
    &[],
    &[
        fixed("DIRECTION", &[2], DIRECTION),
        fixed("PROPER_MOTION", &[2], ANGULAR_RATE),
        scalar("CALIBRATION_GROUP", INT, &[]),
        scalar("CODE", STRING, &[]),
        scalar("INTERVAL", DOUBLE, SECONDS),
        scalar("NAME", STRING, &[]),
        scalar("NUM_LINES", INT, &[]),
        scalar("SOURCE_ID", INT, &[]),
        scalar("SPECTRAL_WINDOW_ID", INT, &[]),
        scalar("TIME", DOUBLE, EPOCH),
    ],
);

// B168-B181
pub static CT_MAIN: TableDef = table(
    "MAIN",
    &[
        // Ordered string slots for the caller, followed by the five links.
        k("ParType", Kw::S(""), ""),
        k("MSName", Kw::S(""), ""),
        k("VisCal", Kw::S(""), ""),
        k("PolBasis", Kw::S(""), ""),
        k("CASA_Version", Kw::S(""), ""),
        k("OBSERVATION", Kw::T("OBSERVATION"), ""),
        k("ANTENNA", Kw::T("ANTENNA"), ""),
        k("FIELD", Kw::T("FIELD"), ""),
        k("SPECTRAL_WINDOW", Kw::T("SPECTRAL_WINDOW"), ""),
        k("HISTORY", Kw::T("HISTORY"), ""),
    ],
    &[
        cal(scalar("TIME", DOUBLE, EPOCH)),
        cal(scalar("FIELD_ID", INT, &[])),
        cal(scalar("SPECTRAL_WINDOW_ID", INT, &[])),
        cal(scalar("ANTENNA1", INT, &[])),
        cal(scalar("ANTENNA2", INT, &[])),
        cal(scalar("INTERVAL", DOUBLE, SECONDS)),
        cal(scalar("SCAN_NUMBER", INT, &[])),
        cal(scalar("OBSERVATION_ID", INT, &[])),
        cal(array("CPARAM", COMPLEX, -1, &[])),
        cal(array("FPARAM", FLOAT, -1, &[])),
        cal(array("PARAMERR", FLOAT, -1, &[])),
        cal(array("FLAG", BOOL, -1, &[])),
        cal(array("SNR", FLOAT, -1, &[])),
        cal(array("WEIGHT", FLOAT, -1, &[])),
    ],
);
