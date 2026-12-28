// SPDX-License-Identifier: MIT
//! Environment variables under their names of before 2026-12-21, when snelkat
//! was called rang: `SNEL_X`, else `RANG_X` with one warning per variable; and
//! of before 2026-12-28, when SnelClean was called GeMClean: `SNEL_CLEAN_X`,
//! else `SNEL_GEMCLEAN_X`, else `RANG_GEMCLEAN_X`.
//! From Python `snel.legacy` has already done this; the `snelclean` binary and
//! the Rust tests read the variables without it.

use std::collections::BTreeSet;
use std::env::VarError;
use std::ffi::OsString;
use std::sync::Mutex;

static WARNED: Mutex<BTreeSet<String>> = Mutex::new(BTreeSet::new());

/// The names `name` had before, the latest first, each with the release that
/// drops it.
fn old_names(name: &str) -> Vec<(String, &'static str)> {
    let mut old = Vec::new();
    let mut name = name.to_string();
    if let Some(rest) = name.strip_prefix("SNEL_CLEAN_") {
        name = format!("SNEL_GEMCLEAN_{rest}");
        old.push((name.clone(), "0.10.0"));
    }
    if let Some(rest) = name.strip_prefix("SNEL_") {
        old.push((format!("RANG_{rest}"), "0.9.0"));
    }
    old
}

/// The value of `name` from `get`, else of an old name, with the warning about
/// that name.
fn lookup(
    name: &str,
    get: impl Fn(&str) -> Option<OsString>,
) -> (Option<OsString>, Option<String>) {
    if let Some(value) = get(name) {
        return (Some(value), None);
    }
    for (old, until) in old_names(name) {
        if let Some(value) = get(&old) {
            let text =
                format!("warning: {old} is now {name}; the old name stops working in {until}");
            return (Some(value), Some(text));
        }
    }
    (None, None)
}

/// Whether two recorded commands are the same, `gemclean` being the old name
/// of `snelclean`: an unfinished model write may be from before the rename.
pub fn same_command(a: &str, b: &str) -> bool {
    let options = |c: &str| {
        c.strip_prefix("snelclean ")
            .or_else(|| c.strip_prefix("gemclean "))
            .map(str::to_owned)
    };
    a == b || options(a).is_some_and(|a| Some(a) == options(b))
}

/// `std::env::var_os`, reading the old name when `name` is unset.
pub fn var_os(name: &str) -> Option<OsString> {
    let (value, warning) = lookup(name, |n| std::env::var_os(n));
    if let Some(warning) = warning
        && WARNED
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .insert(name.to_string())
    {
        eprintln!("{warning}");
    }
    value
}

/// `std::env::var`, reading the old name when `name` is unset.
pub fn var(name: &str) -> Result<String, VarError> {
    var_os(name)
        .ok_or(VarError::NotPresent)?
        .into_string()
        .map_err(VarError::NotUnicode)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_new_name_wins_and_the_old_one_is_read() {
        let both = |n: &str| Some(OsString::from(n));
        assert_eq!(lookup("SNEL_X", both), (Some("SNEL_X".into()), None));
        let old = |n: &str| (n == "RANG_X").then(|| OsString::from("v"));
        let (value, warning) = lookup("SNEL_X", old);
        assert_eq!(value, Some("v".into()));
        assert_eq!(
            warning.as_deref(),
            Some("warning: RANG_X is now SNEL_X; the old name stops working in 0.9.0")
        );
        assert_eq!(lookup("SNEL_Y", old), (None, None));
        assert_eq!(lookup("OTHER", old), (None, None));
    }

    #[test]
    fn the_imagers_variables_are_read_under_both_old_names() {
        for (old, until) in [("SNEL_GEMCLEAN_X", "0.10.0"), ("RANG_GEMCLEAN_X", "0.9.0")] {
            let (value, warning) =
                lookup("SNEL_CLEAN_X", |n| (n == old).then(|| OsString::from("v")));
            assert_eq!(value, Some("v".into()));
            assert_eq!(
                warning.unwrap(),
                format!(
                    "warning: {old} is now SNEL_CLEAN_X; the old name stops working in {until}"
                )
            );
        }
        let both = |n: &str| n.starts_with("SNEL_").then(|| OsString::from(n));
        assert_eq!(
            lookup("SNEL_CLEAN_X", both),
            (Some("SNEL_CLEAN_X".into()), None)
        );
    }

    #[test]
    fn a_command_is_the_same_under_the_old_name_only() {
        let new = "snelclean -name a b.ms";
        assert!(same_command(new, new));
        assert!(same_command("gemclean -name a b.ms", new));
        assert!(!same_command("gemclean -name c b.ms", new));
        assert!(!same_command("wsclean -name a b.ms", new));
    }
}
