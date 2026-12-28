// SPDX-License-Identifier: MIT
use m3::ms_create::TableDef;
use m3::ms_schema::*;

// Bind each public symbol separately from its name in the data.
pub const CATALOG: [(&str, &TableDef); 15] = [
    ("MAIN", &MS_MAIN),
    ("ANTENNA", &MS_ANTENNA),
    ("DATA_DESCRIPTION", &MS_DATA_DESCRIPTION),
    ("FEED", &MS_FEED),
    ("FIELD", &MS_FIELD),
    ("FLAG_CMD", &MS_FLAG_CMD),
    ("HISTORY", &MS_HISTORY),
    ("OBSERVATION", &MS_OBSERVATION),
    ("POINTING", &MS_POINTING),
    ("POLARIZATION", &MS_POLARIZATION),
    ("PROCESSOR", &MS_PROCESSOR),
    ("SPECTRAL_WINDOW", &MS_SPECTRAL_WINDOW),
    ("STATE", &MS_STATE),
    ("SOURCE", &MS_SOURCE),
    ("CT_MAIN", &CT_MAIN),
];
