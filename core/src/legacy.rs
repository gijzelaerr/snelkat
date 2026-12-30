// SPDX-License-Identifier: MIT
//! Environment variables under their names of before 2026-12-21, when snelkat
//! was called rang: `SNEL_X`, else `RANG_X` with one warning per variable; and
//! of before 2026-12-28, when SnelClean was called GeMClean: `SNEL_CLEAN_X`,
//! else `SNEL_GEMCLEAN_X`, else `RANG_GEMCLEAN_X`.
//! From Python `snel.legacy` has already done this; the `snelclean` binary and
//! the Rust tests read the variables without it.

use std::borrow::Cow;
use std::collections::BTreeSet;
use std::env::VarError;
use std::ffi::OsString;
use std::path::Path;
use std::sync::Mutex;

use crate::snelclean::cli::gives_name;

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

/// The default of `-name` under the old name of the imager; the command
/// `gemclean` (python/snel/gemclean.py) still passes it.
pub const OLD_NAME: &str = "gemclean";

/// What ends the command recorded for a model column that `snel` wrote itself:
/// no command line, so without a `-name` to default.
pub const FROM_IMAGES: &str = "(with original model images and options)";

/// The arguments in a recorded command line, as `snelclean::cli` quoted them on
/// this platform; `None` when it is not such a line.
fn words(line: &str) -> Option<Vec<String>> {
    let quote = if cfg!(windows) { "''" } else { "'\\''" };
    let mut out = Vec::new();
    let mut rest = line;
    loop {
        let word;
        if let Some(mut quoted) = rest.strip_prefix('\'') {
            let mut text = String::new();
            loop {
                let end = quoted.find('\'')?;
                text.push_str(&quoted[..end]);
                let Some(more) = quoted[end..].strip_prefix(quote) else {
                    rest = &quoted[end + 1..];
                    break;
                };
                text.push('\'');
                quoted = more;
            }
            word = text;
        } else {
            let end = rest.find(' ').unwrap_or(rest.len());
            word = rest[..end].to_owned();
            rest = &rest[end..];
            if word.is_empty() || word.contains('\'') {
                return None;
            }
        }
        out.push(word);
        if rest.is_empty() {
            return Some(out);
        }
        rest = rest.strip_prefix(' ')?;
    }
}

/// A recorded command as `snelclean` would be given it. `gemclean` without
/// `-name` read and wrote `gemclean-*`, and `snelclean` without it other files,
/// so that default is written out. A command that cannot be read back into its
/// arguments keeps the old name: it is then the same as no new command.
pub fn present(command: &str) -> Cow<'_, str> {
    let Some(options) = command.strip_prefix("gemclean ") else {
        return command.into();
    };
    if options.ends_with(FROM_IMAGES) {
        return format!("snelclean {options}").into();
    }
    match words(options).and_then(|args| gives_name(&args)) {
        Some(true) => format!("snelclean {options}").into(),
        Some(false) => format!("snelclean -name {OLD_NAME} {options}").into(),
        None => command.into(),
    }
}

/// Whether two recorded commands are the same, `gemclean` being the old name
/// of `snelclean`: an unfinished model write may be from before the rename.
/// Equal arguments are recorded as equal text.
pub fn same_command(a: &str, b: &str) -> bool {
    present(a) == present(b)
}

/// [`same_command`] for operations of SNEL_PENDING, `<kind> | <command>`; the
/// kinds, which name the rows and channels, must be equal.
pub fn same_operation(a: &str, b: &str) -> bool {
    match (a.split_once(" | "), b.split_once(" | ")) {
        (Some((kind, a)), Some((other, b))) => kind == other && same_command(a, b),
        _ => a == b,
    }
}

/// The text of the file `name` in `folder`, or of the file with the imager's
/// old name when there is none. A file that is there but cannot be read is an
/// error: the old one holds other measurements.
pub fn read_to_string(folder: &Path, name: &str) -> std::io::Result<String> {
    match std::fs::read_to_string(folder.join(name)) {
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            std::fs::read_to_string(folder.join(name.replace("snelclean", OLD_NAME)))
        }
        read => read,
    }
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
    fn an_old_file_is_read_only_when_there_is_no_new_one() {
        let dir = std::env::temp_dir().join(format!("snel-legacy-{}", std::process::id()));
        let (new, old) = (dir.join("snelclean-b.json"), dir.join("gemclean-b.json"));
        std::fs::create_dir_all(&dir).unwrap();
        let read = || read_to_string(&dir, "snelclean-b.json");
        assert!(read().is_err());
        std::fs::write(&old, "old").unwrap();
        assert_eq!(read().unwrap(), "old");
        std::fs::write(&new, [0xff]).unwrap(); // not text
        assert!(read().is_err());
        std::fs::remove_file(&new).unwrap();
        std::fs::create_dir(&new).unwrap(); // there, and no file to read
        assert!(read().is_err());
        std::fs::remove_dir(&new).unwrap();
        std::fs::write(&new, "new").unwrap();
        assert_eq!(read().unwrap(), "new");
        std::fs::remove_dir_all(&dir).unwrap();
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
    fn an_operation_is_the_same_on_the_same_rows_only() {
        let new = "model update ab | snelclean -name a -predict b.ms";
        assert!(same_operation(new, new));
        assert!(same_operation(
            "model update ab | gemclean -name a -predict b.ms",
            new
        ));
        assert!(!same_operation(
            "model update cd | gemclean -name a -predict b.ms",
            new
        ));
        assert!(!same_operation(
            "model init ab | gemclean -name a -predict b.ms",
            new
        ));
        assert!(same_operation("apply", "apply") && !same_operation("apply", new));
    }

    #[test]
    fn a_command_is_the_same_under_the_old_name_only() {
        let new = "snelclean -name a -predict b.ms";
        assert!(same_command(new, new));
        assert!(same_command("gemclean -name a -predict b.ms", new));
        assert!(!same_command("gemclean -name c -predict b.ms", new));
        assert!(!same_command("wsclean -name a -predict b.ms", new));
        let ours = format!("-predict -field 0 b.ms {FROM_IMAGES}");
        assert!(same_command(
            &format!("gemclean {ours}"),
            &format!("snelclean {ours}")
        ));
    }

    /// Each name had its own default for `-name`, which is written out when the
    /// options, not the text, lack it.
    #[test]
    fn the_old_default_of_name_is_written_out() {
        let command = |args: &[&str]| {
            let args: Vec<String> = args.iter().map(|a| a.to_string()).collect();
            let new = crate::snelclean::cli::model_command(&args);
            let options = new.strip_prefix("snelclean ").unwrap();
            assert_eq!(words(options), Some(args));
            (new.replacen("snelclean", OLD_NAME, 1), new)
        };
        for plain in [
            ["-predict", "-field", "0", "b.ms"],
            ["-predict", "-field", "0", "my -name copy.ms"],
            ["-predict", "-field", "0", "it's -name 'x' .ms"],
            ["-predict", "-temp-dir", "-name", "b.ms"],
        ] {
            let (old, new) = command(&plain);
            let (_, named) = command(&[&["-name", OLD_NAME], &plain[..]].concat());
            assert!(!same_command(&old, &new), "{old}");
            assert_eq!(present(&old), named);
        }
        let (old, new) = command(&["-name", "a -name b", "-predict", "c d.ms"]);
        assert!(same_command(&old, &new));
        // Not a line as recorded, or options this release cannot read.
        for line in ["-predict 'b.ms", "-predict  b.ms", "-no-such-option b.ms"] {
            let old = format!("gemclean {line}");
            assert_eq!(present(&old), old);
            assert!(!same_command(&old, &format!("snelclean {line}")));
        }
    }
}
