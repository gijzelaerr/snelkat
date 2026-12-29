// SPDX-License-Identifier: MIT
//! Temporary files for snelclean's `-reorder` (research/gemclean-memory2.md,
//! issue #32): data written once and read back where it is used, as
//! WSClean's reordered visibility files. Values come back with the bits they
//! were written with (little-endian raw bytes), so nothing computed from
//! them changes. A file is removed when its last handle is dropped, also on
//! an error return or a panic that unwinds.
//!
//! Copyright (C) 2026 Gijs Molenaar. Licensed under the MIT License;
//! see `LICENSES/MIT.txt`.

use crate::clean_certified::Complex;
use std::fs::File;
use std::hash::{BuildHasher, RandomState};
use std::io::{Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, OnceLock};

/// Most bytes moved per read or write call; less where there are fewer.
pub(super) const BLOCK: usize = 1 << 22;

/// Values written and read back as their in-memory bytes
/// ([`TempFile::append_plain`]).
///
/// # Safety
/// Implementors have no padding bytes and no pointers, and every byte
/// pattern of their size is a valid value.
pub unsafe trait Plain: Copy + Send + Sync + 'static {}
unsafe impl Plain for u32 {}
unsafe impl Plain for u64 {}
unsafe impl Plain for f32 {}
unsafe impl Plain for f64 {}
unsafe impl Plain for [f64; 3] {}
// `repr(C)` of two `f64`.
unsafe impl Plain for Complex<f64> {}

/// Where a vector of plain values was written: its file, offset and length.
pub struct Home {
    file: Arc<TempFile>,
    offset: u64,
    len: usize,
}

impl Home {
    /// Write `v` to `file`.
    pub fn write<V: Plain>(file: &Arc<TempFile>, v: &[V]) -> Result<Home, String> {
        Ok(Home {
            file: Arc::clone(file),
            offset: file.append_plain(v)?,
            len: v.len(),
        })
    }

    /// The values back, bit for bit.
    pub fn read<V: Plain>(&self) -> Result<Vec<V>, String> {
        self.file.read_plain(self.offset, self.len)
    }

    /// The values' count.
    pub fn len(&self) -> usize {
        self.len
    }

    pub fn is_empty(&self) -> bool {
        self.len == 0
    }
}

/// A vector kept in a temporary file while it is not needed and read back,
/// bit for bit, when it is (research/iquv-mem.md). It is written once, at
/// its first [`Parked::park`]; later parks only free the memory, since the
/// values do not change.
pub struct Parked<V: Plain> {
    data: Vec<V>,
    /// Where the values were written, once they have been.
    home: Option<Home>,
    resident: bool,
}

impl<V: Plain> Parked<V> {
    pub fn new(data: Vec<V>) -> Self {
        Parked {
            data,
            home: None,
            resident: true,
        }
    }

    /// The values; only while resident.
    pub fn get(&self) -> &Vec<V> {
        assert!(
            self.resident,
            "a parked buffer was used before it was read back"
        );
        &self.data
    }

    /// Free the values, writing them to `file` the first time.
    pub fn park(&mut self, file: &Arc<TempFile>) -> Result<(), String> {
        if !self.resident {
            return Ok(());
        }
        if self.home.is_none() {
            self.home = Some(Home::write(file, &self.data)?);
        }
        self.data = Vec::new();
        self.resident = false;
        Ok(())
    }

    /// Whether the values have been written to a file.
    pub fn has_home(&self) -> bool {
        self.home.is_some()
    }

    /// Read the values back if they are parked.
    pub fn restore(&mut self) -> Result<(), String> {
        if !self.resident {
            self.data = self
                .home
                .as_ref()
                .expect("a parked buffer has a home")
                .read()?;
            self.resident = true;
        }
        Ok(())
    }

    pub fn is_resident(&self) -> bool {
        self.resident
    }

    /// Bytes held in memory.
    pub fn held_bytes(&self) -> usize {
        self.data.capacity() * std::mem::size_of::<V>()
    }

    /// Bytes in the file while parked (0 when resident).
    pub fn parked_bytes(&self) -> usize {
        match (&self.home, self.resident) {
            (Some(h), false) => h.len * std::mem::size_of::<V>(),
            _ => 0,
        }
    }
}

/// Plain values while they are read: a borrowed slice, or a copy read
/// from a temporary file.
pub enum Kept<'a, V: Plain> {
    Borrowed(&'a [V]),
    Read(Vec<V>),
}

impl<V: Plain> std::ops::Deref for Kept<'_, V> {
    type Target = [V];

    fn deref(&self) -> &[V] {
        match self {
            Kept::Borrowed(s) => s,
            Kept::Read(v) => v,
        }
    }
}

/// An append-only temporary file, read back at recorded offsets.
pub struct TempFile {
    path: PathBuf,
    file: Mutex<Option<File>>,
    written: Mutex<u64>,
    /// Handles for reads at an offset ([`TempFile::read_at_into`]), opened
    /// when first used, one per thread of the pool up to their number.
    readers: Vec<OnceLock<File>>,
}

/// Handles of [`TempFile::read_at_into`]: threads beyond share them.
const READERS: usize = 64;

/// Fill `buf` from `file` at `offset`, without the file's cursor.
#[cfg(unix)]
fn read_exact_at(file: &File, buf: &mut [u8], offset: u64) -> std::io::Result<()> {
    std::os::unix::fs::FileExt::read_exact_at(file, buf, offset)
}

/// Fill `buf` from `file` at `offset`. The handle's cursor moves, which
/// nothing reads: these handles are read only here.
#[cfg(windows)]
fn read_exact_at(file: &File, mut buf: &mut [u8], mut offset: u64) -> std::io::Result<()> {
    use std::os::windows::fs::FileExt;
    while !buf.is_empty() {
        match file.seek_read(buf, offset) {
            Ok(0) => return Err(std::io::ErrorKind::UnexpectedEof.into()),
            Ok(n) => {
                buf = &mut buf[n..];
                offset += n as u64;
            }
            Err(e) if e.kind() == std::io::ErrorKind::Interrupted => {}
            Err(e) => return Err(e),
        }
    }
    Ok(())
}

impl TempFile {
    /// A new file `<prefix>-xxxx.tmp` with a name of its own ([`claim`]).
    pub fn create(prefix: &Path) -> Result<TempFile, String> {
        let (path, file) = claim(prefix, "tmp")?;
        Ok(TempFile {
            path,
            file: Mutex::new(Some(file)),
            written: Mutex::new(0),
            readers: (0..READERS).map(|_| OnceLock::new()).collect(),
        })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    /// Bytes written so far.
    pub fn len(&self) -> u64 {
        *self.written.lock().expect("no panic while writing")
    }

    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }

    fn err(&self, e: std::io::Error) -> String {
        format!("{}: {e}", self.path.display())
    }

    /// Append `bytes(i)` for every block of `n` values of `size` bytes, and
    /// return the offset of the first.
    fn append_with(
        &self,
        n: usize,
        size: usize,
        mut fill: impl FnMut(usize, usize, &mut Vec<u8>),
    ) -> Result<u64, String> {
        let mut guard = self.file.lock().expect("no panic while writing");
        let file = guard.as_mut().ok_or("the temporary file is closed")?;
        let mut written = self.written.lock().expect("no panic while writing");
        let offset = *written;
        file.seek(SeekFrom::Start(offset))
            .map_err(|e| self.err(e))?;
        let per = (BLOCK / size).clamp(1, n.max(1));
        let mut buf = Vec::with_capacity(per * size);
        let mut start = 0;
        while start < n {
            let end = (start + per).min(n);
            buf.clear();
            fill(start, end, &mut buf);
            file.write_all(&buf).map_err(|e| self.err(e))?;
            start = end;
        }
        *written = offset + (n * size) as u64;
        Ok(offset)
    }

    /// Read `n` values of `size` bytes at `offset`, block by block.
    fn read_with(
        &self,
        offset: u64,
        n: usize,
        size: usize,
        mut take: impl FnMut(&[u8]),
    ) -> Result<(), String> {
        let mut guard = self.file.lock().expect("no panic while reading");
        let file = guard.as_mut().ok_or("the temporary file is closed")?;
        file.seek(SeekFrom::Start(offset))
            .map_err(|e| self.err(e))?;
        let per = (BLOCK / size).clamp(1, n.max(1));
        let mut buf = vec![0u8; per * size];
        let mut left = n;
        while left > 0 {
            let k = left.min(per);
            file.read_exact(&mut buf[..k * size])
                .map_err(|e| self.err(e))?;
            take(&buf[..k * size]);
            left -= k;
        }
        Ok(())
    }

    /// Append single-precision complex values; their offset.
    pub fn append_c32(&self, v: &[Complex<f32>]) -> Result<u64, String> {
        self.append_with(v.len(), 8, |a, b, buf| {
            for x in &v[a..b] {
                buf.extend_from_slice(&x.re.to_le_bytes());
                buf.extend_from_slice(&x.im.to_le_bytes());
            }
        })
    }

    /// Read `n` values written by [`TempFile::append_c32`] at `offset`.
    pub fn read_c32(&self, offset: u64, n: usize) -> Result<Vec<Complex<f32>>, String> {
        let mut out = Vec::with_capacity(n);
        self.read_with(offset, n, 8, |b| {
            for c in b.as_chunks::<8>().0 {
                out.push(Complex::new(
                    f32::from_le_bytes(c[..4].try_into().expect("4 bytes")),
                    f32::from_le_bytes(c[4..].try_into().expect("4 bytes")),
                ));
            }
        })?;
        Ok(out)
    }

    /// Append plain values as their in-memory bytes; their offset
    /// (research/iquv-mem.md: a gridder plan parked between major cycles).
    pub fn append_plain<V: Plain>(&self, v: &[V]) -> Result<u64, String> {
        // SAFETY: `Plain` values have no padding and no pointers, so all
        // their bytes are initialised.
        let bytes = unsafe {
            std::slice::from_raw_parts(v.as_ptr().cast::<u8>(), std::mem::size_of_val(v))
        };
        let mut guard = self.file.lock().expect("no panic while writing");
        let file = guard.as_mut().ok_or("the temporary file is closed")?;
        let mut written = self.written.lock().expect("no panic while writing");
        let offset = *written;
        file.seek(SeekFrom::Start(offset))
            .map_err(|e| self.err(e))?;
        file.write_all(bytes).map_err(|e| self.err(e))?;
        *written = offset + bytes.len() as u64;
        Ok(offset)
    }

    /// Fill `out` with the values written at `offset` (their bytes, so
    /// their bits), through a handle of the calling thread's own where the
    /// platform reads at an offset: threads of the pool read side by side,
    /// and nothing is allocated.
    pub fn read_at_into<V: Plain>(&self, offset: u64, out: &mut [V]) -> Result<(), String> {
        #[cfg(any(unix, windows))]
        {
            let slot = &self.readers[rayon::current_thread_index().unwrap_or(0) % READERS];
            let file = match slot.get() {
                Some(f) => f,
                None => {
                    // By name, for reading only. `self.file` is open for
                    // reading and writing until this is dropped, so every
                    // other handle on Windows shares both, and none can
                    // keep this one out.
                    let f = File::open(&self.path).map_err(|e| self.err(e))?;
                    slot.get_or_init(|| f)
                }
            };
            // SAFETY: the bytes of initialised `Plain` values, written
            // through as bytes; any bytes make a `Plain` value.
            let bytes = unsafe {
                std::slice::from_raw_parts_mut(
                    out.as_mut_ptr().cast::<u8>(),
                    std::mem::size_of_val(out),
                )
            };
            read_exact_at(file, bytes, offset).map_err(|e| self.err(e))
        }
        #[cfg(not(any(unix, windows)))]
        {
            out.copy_from_slice(&self.read_plain(offset, out.len())?);
            Ok(())
        }
    }

    /// Read `n` values written by [`TempFile::append_plain`] at `offset`,
    /// straight into a new vector, with the bits they were written with.
    pub fn read_plain<V: Plain>(&self, offset: u64, n: usize) -> Result<Vec<V>, String> {
        // SAFETY: every byte pattern, zero included, is a `Plain` value.
        let mut out: Vec<V> = vec![unsafe { std::mem::zeroed() }; n];
        // SAFETY: the bytes of initialised `Plain` values, written through
        // as bytes; any bytes make a `Plain` value.
        let bytes = unsafe {
            std::slice::from_raw_parts_mut(
                out.as_mut_ptr().cast::<u8>(),
                std::mem::size_of_val(out.as_slice()),
            )
        };
        let mut guard = self.file.lock().expect("no panic while reading");
        let file = guard.as_mut().ok_or("the temporary file is closed")?;
        file.seek(SeekFrom::Start(offset))
            .map_err(|e| self.err(e))?;
        file.read_exact(bytes).map_err(|e| self.err(e))?;
        Ok(out)
    }

    /// Append `f32` values; their offset.
    pub fn append_f32(&self, v: &[f32]) -> Result<u64, String> {
        self.append_with(v.len(), 4, |a, b, buf| {
            for x in &v[a..b] {
                buf.extend_from_slice(&x.to_le_bytes());
            }
        })
    }

    /// Read `n` values written by [`TempFile::append_f32`] at `offset`.
    pub fn read_f32(&self, offset: u64, n: usize) -> Result<Vec<f32>, String> {
        let mut out = Vec::with_capacity(n);
        self.read_with(offset, n, 4, |b| {
            for c in b.as_chunks::<4>().0 {
                out.push(f32::from_le_bytes(*c));
            }
        })?;
        Ok(out)
    }
}

impl Drop for TempFile {
    fn drop(&mut self) {
        // Closed before it is removed: Windows does not remove an open file.
        if let Ok(f) = self.file.get_mut() {
            drop(f.take());
        }
        self.readers.clear();
        let _ = std::fs::remove_file(&self.path);
    }
}

/// A file this job made, removed when this is dropped, also after an error.
/// It is written and read through the handle it was made with, never opened
/// again by its name (issue #735): a directory may let a file be made but
/// not opened for writing later, and another program could open the file
/// in between and keep this job out.
pub struct OwnedFile {
    /// `None` once the file has been removed: the name is then no longer
    /// this job's.
    path: Option<PathBuf>,
    /// `None` once closed.
    file: Option<File>,
}

impl OwnedFile {
    /// A new, empty file `<prefix>-xxxx.spill` with a name of its own
    /// ([`claim`]).
    pub fn create(prefix: &Path) -> Result<OwnedFile, String> {
        let (path, file) = claim(prefix, "spill")?;
        Ok(OwnedFile {
            path: Some(path),
            file: Some(file),
        })
    }

    pub fn path(&self) -> &Path {
        self.path.as_deref().unwrap_or(Path::new(""))
    }

    /// The handle the file was made with, open for reading and writing.
    pub fn file(&self) -> Result<&File, String> {
        self.file
            .as_ref()
            .ok_or_else(|| "the temporary file is closed".into())
    }

    /// Close the file and remove it now, with an error where it stays.
    pub fn remove(&mut self) -> Result<(), String> {
        // Closed first: Windows does not remove an open file.
        self.file = None;
        if let Some(path) = &self.path {
            std::fs::remove_file(path).map_err(|e| format!("{}: {e}", path.display()))?;
            self.path = None;
        }
        Ok(())
    }
}

impl Drop for OwnedFile {
    fn drop(&mut self) {
        let _ = self.remove();
    }
}

/// Make a file that did not exist, `<prefix>-xxxx.<extension>` with four
/// random letters or digits (issue #735). Every temporary file of a run is
/// made here, so none is ever opened that another job, or anyone else, made:
/// the file system refuses to make a file that exists. The random part only
/// makes a second try rare.
fn claim(prefix: &Path, extension: &str) -> Result<(PathBuf, File), String> {
    claim_among(prefix, extension, random_names())
}

/// How many names in a row may be refused before that is the directory's
/// doing.
const DENIED: usize = 16;

/// The longest file name in bytes on ext4, XFS and Lustre. NTFS and APFS
/// take 255 characters, so a name of 255 bytes fits there too.
const NAME_MAX: usize = 255;

/// `prefix` with the end of its file name cut off where less than `added`
/// bytes are left for what a temporary file's name adds. The name is only
/// for people: [`claim`] keeps the files apart.
fn with_room(prefix: &Path, added: usize) -> PathBuf {
    let room = NAME_MAX - added;
    match prefix.file_name() {
        // Not for a prefix that ends in a separator: the last folder's name
        // is no part of the file's.
        Some(name)
            if name.len() > room
                && (prefix.as_os_str().as_encoded_bytes()).ends_with(name.as_encoded_bytes()) =>
        {
            let name = name.to_string_lossy();
            let end = (0..=room).rfind(|&i| name.is_char_boundary(i));
            prefix.with_file_name(&name[..end.unwrap_or(0)])
        }
        _ => prefix.to_path_buf(),
    }
}

fn claim_among(
    prefix: &Path,
    extension: &str,
    names: impl Iterator<Item = String>,
) -> Result<(PathBuf, File), String> {
    let mut denied = 0;
    for name in names {
        let end = format!("-{name}.{extension}");
        let mut path = with_room(prefix, end.len()).into_os_string();
        path.push(end);
        let path = PathBuf::from(path);
        let made = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(&path);
        match made {
            Ok(file) => return Ok((path, file)),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {}
            // Windows says "access denied", not "exists", of a name whose
            // file is being deleted or is a folder. Another name tells that
            // from a directory in which nothing can be made.
            Err(e) if e.kind() == std::io::ErrorKind::PermissionDenied && denied < DENIED => {
                denied += 1;
            }
            Err(e) => return Err(format!("{}: {e}", path.display())),
        }
    }
    Err(format!("{}: no free name", prefix.display()))
}

/// Names without end, from the random keys the standard library gives each
/// of its hash maps.
fn random_names() -> impl Iterator<Item = String> {
    const DIGITS: &[u8; 36] = b"0123456789abcdefghijklmnopqrstuvwxyz";
    std::iter::repeat_with(|| {
        let mut bits = RandomState::new().hash_one(std::process::id());
        let mut name = String::new();
        for _ in 0..4 {
            name.push(char::from(DIGITS[(bits % 36) as usize]));
            bits /= 36;
        }
        name
    })
}

/// `<dir>/<stem of name>`, the start of a temporary file's path: `dir` is
/// `-temp-dir`, else the directory of `-name`. What [`claim`] adds is no
/// longer than what 0.7.0 added (`-read-<pid>`, `-dirty-0`), so a `-name` and
/// directory that fitted still do.
pub fn temp_prefix(temp_dir: Option<&Path>, name: &str) -> PathBuf {
    let name = Path::new(name);
    let stem = name
        .file_name()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_else(|| "snelclean".into());
    let dir = match temp_dir {
        Some(d) => d.to_path_buf(),
        None => name
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .map(Path::to_path_buf)
            .unwrap_or_else(|| PathBuf::from(".")),
    };
    dir.join(stem)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fresh_dir(what: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("snel-scratch-{what}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    /// Two jobs with the same names in one directory (this process stands for
    /// both) share no file, and each removes only its own (issue #735).
    #[test]
    fn two_jobs_have_their_own_files() {
        let dir = fresh_dir("own");
        let wanted = dir.join("img");
        let first = TempFile::create(&wanted).unwrap();
        let second = TempFile::create(&wanted).unwrap();
        let spill = OwnedFile::create(&wanted).unwrap();
        assert_eq!(count(&dir), 3);
        for path in [first.path(), second.path(), spill.path()] {
            assert_eq!(path.parent(), Some(&*dir));
            let name = path.file_name().unwrap().to_str().unwrap();
            assert!(name.starts_with("img-"), "{name}");
        }
        second.append_f32(&[1.0, 2.0]).unwrap();
        drop(first);
        drop(spill);
        assert_eq!(second.read_f32(0, 2).unwrap(), [1.0, 2.0]);
        drop(second);
        assert_eq!(count(&dir), 0);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// A name that is taken, by a file or a folder, is passed over and what
    /// has it stays as it was.
    #[test]
    fn a_taken_name_is_left_alone() {
        let dir = fresh_dir("taken");
        std::fs::write(dir.join("img-a.tmp"), b"not ours").unwrap();
        std::fs::create_dir(dir.join("img-b.tmp")).unwrap();
        let names = ["a", "b", "a", "c"].map(String::from);
        let (path, file) = claim_among(&dir.join("img"), "tmp", names.into_iter()).unwrap();
        assert_eq!(path, dir.join("img-c.tmp"));
        assert_eq!(std::fs::read(dir.join("img-a.tmp")).unwrap(), b"not ours");
        drop(file);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// What a temporary file adds to its name fits, however long the start
    /// is, and two files with one long start stay apart.
    #[test]
    fn a_long_name_is_shortened_to_fit() {
        let dir = fresh_dir("long");
        for start in [
            "n".repeat(244),
            "n".repeat(245),
            "n".repeat(255),
            // Two bytes each, cut between two of them.
            "é".repeat(127),
        ] {
            let wanted = dir.join(&start);
            let spills = [(); 2].map(|()| OwnedFile::create(&wanted).unwrap());
            let files = [(); 2].map(|()| TempFile::create(&wanted).unwrap());
            assert_eq!(count(&dir), 4);
            for path in [
                spills[0].path(),
                spills[1].path(),
                files[0].path(),
                files[1].path(),
            ] {
                assert_eq!(path.parent(), Some(&*dir));
                let name = path.file_name().unwrap().to_str().unwrap();
                assert!(name.len() <= 255, "{name}");
                let kept = name.rsplit_once('-').unwrap().0;
                assert!(start.starts_with(kept) && kept.len() >= 243, "{name}");
            }
        }
        assert_eq!(count(&dir), 0);
        // A long folder's name is not touched.
        let mut folder = dir.join("d".repeat(250)).into_os_string();
        std::fs::create_dir(&folder).unwrap();
        folder.push(std::path::MAIN_SEPARATOR_STR);
        let inside = TempFile::create(Path::new(&folder)).unwrap();
        assert_eq!(inside.path().parent(), Some(Path::new(&folder)));
        drop(inside);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// A file that was removed is not removed again: another job may have
    /// made one with its name since.
    #[test]
    fn a_removed_file_is_no_longer_owned() {
        let dir = fresh_dir("removed");
        let mut own = OwnedFile::create(&dir.join("img")).unwrap();
        let path = own.path().to_path_buf();
        own.remove().unwrap();
        assert!(own.file().is_err());
        std::fs::write(&path, b"another job's").unwrap();
        own.remove().unwrap();
        drop(own);
        assert_eq!(std::fs::read(&path).unwrap(), b"another job's");
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// Jobs that start while others in the directory end: no start fails
    /// because of a file that is being removed. On Windows 43 of 3,000 did
    /// when a lock file of one fixed name was made and removed by each.
    #[test]
    fn a_job_that_ends_does_not_stop_one_that_starts() {
        let dir = fresh_dir("ends");
        std::thread::scope(|s| {
            for _ in 0..4 {
                s.spawn(|| {
                    for _ in 0..750 {
                        let file = TempFile::create(&dir.join("img")).unwrap();
                        file.append_f32(&[1.0]).unwrap();
                        let spill = OwnedFile::create(&dir.join("img")).unwrap();
                        spill.file().unwrap().write_all(b"x").unwrap();
                    }
                });
            }
        });
        assert_eq!(count(&dir), 0);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_missing_directory_is_an_error() {
        let dir = fresh_dir("none");
        std::fs::remove_dir(&dir).unwrap();
        let e = TempFile::create(&dir.join("img")).err().unwrap();
        assert!(e.contains("snel-scratch-none-"), "{e}");
    }

    /// The name of `file` in removal until `file` is closed, as while Windows
    /// deletes it: `FileDispositionInfo` with `DeleteFile` set.
    #[cfg(windows)]
    fn in_removal(path: &Path) -> File {
        use std::os::windows::{fs::OpenOptionsExt, io::AsRawHandle};
        unsafe extern "system" {
            fn SetFileInformationByHandle(
                file: *mut std::ffi::c_void,
                class: i32,
                info: *const std::ffi::c_void,
                size: u32,
            ) -> i32;
        }
        std::fs::write(path, b"x").unwrap();
        const DELETE: u32 = 0x0001_0000;
        let mut open = std::fs::OpenOptions::new();
        let file = open.access_mode(DELETE).open(path).unwrap();
        let on = 1u8;
        // SAFETY: an open handle, and one byte of the size given.
        let done = unsafe {
            SetFileInformationByHandle(file.as_raw_handle(), 4, (&raw const on).cast(), 1)
        };
        assert_ne!(done, 0, "{}", std::io::Error::last_os_error());
        file
    }

    /// Windows refuses the name of a file that is being removed with "access
    /// denied", and does not remove a file that a reader holds without sharing
    /// that. Neither stops a job.
    #[cfg(windows)]
    #[test]
    fn a_name_in_removal_and_a_held_file_are_passed_over() {
        use std::os::windows::fs::OpenOptionsExt;
        let dir = fresh_dir("pending");
        let going = in_removal(&dir.join("img-a.tmp"));
        // The error of the review: not `AlreadyExists`.
        let refused = File::create_new(dir.join("img-a.tmp"))
            .err()
            .map(|e| e.kind());
        std::fs::write(dir.join("img-b.tmp"), b"x").unwrap();
        let mut open = std::fs::OpenOptions::new();
        let reader = open
            .read(true)
            .share_mode(1)
            .open(dir.join("img-b.tmp"))
            .unwrap();
        let names = ["a", "b", "c"].map(String::from);
        let made = claim_among(&dir.join("img"), "tmp", names.into_iter()).unwrap();
        assert_eq!(refused, Some(std::io::ErrorKind::PermissionDenied));
        assert_eq!(made.0, dir.join("img-c.tmp"));
        assert_eq!(std::fs::read(dir.join("img-b.tmp")).unwrap(), b"x");
        drop((going, reader, made));
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// A Windows directory in which files can be made but no folders.
    #[cfg(windows)]
    #[test]
    fn a_directory_that_refuses_folders_will_do() {
        let dir = fresh_dir("ad");
        let icacls = |change: &[&str]| {
            let done = std::process::Command::new("icacls")
                .arg(&dir)
                .args(change)
                .output()
                .unwrap();
            assert!(done.status.success(), "{done:?}");
        };
        // Everyone; AD on a directory is "create folders".
        icacls(&["/deny", "*S-1-1-0:(AD)"]);
        let refused = std::fs::create_dir(dir.join("sub")).is_err();
        let made = TempFile::create(&dir.join("img")).and_then(|f| f.append_f32(&[1.0]));
        icacls(&["/remove:d", "*S-1-1-0"]);
        assert!(refused, "the directory still takes folders");
        assert!(made.is_ok(), "{made:?}");
        assert_eq!(count(&dir), 0);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn values_come_back_bit_for_bit_and_the_file_goes() {
        let dir = std::env::temp_dir();
        let path = temp_prefix(Some(&dir), "scratch-test");
        let f = TempFile::create(&path).unwrap();
        let path = f.path().to_path_buf();
        let a: Vec<Complex<f32>> = (0..300_000)
            .map(|i| Complex::new(i as f32 * 1.5e-3, -(i as f32).sqrt()))
            .chain([
                Complex::new(f32::NAN, -0.0),
                Complex::new(f32::MIN_POSITIVE / 2.0, 1e38),
            ])
            .collect();
        let b: Vec<f32> = (0..1_100_000).map(|i| (i as f32).sin()).collect();
        let oa = f.append_c32(&a).unwrap();
        let ob = f.append_f32(&b).unwrap();
        assert_eq!(oa, 0);
        assert_eq!(ob, 8 * a.len() as u64);
        let a2 = f.read_c32(oa, a.len()).unwrap();
        let b2 = f.read_f32(ob, b.len()).unwrap();
        let bits = |v: &[Complex<f32>]| -> Vec<(u32, u32)> {
            v.iter().map(|c| (c.re.to_bits(), c.im.to_bits())).collect()
        };
        assert_eq!(bits(&a), bits(&a2));
        assert!(b.iter().zip(&b2).all(|(x, y)| x.to_bits() == y.to_bits()));
        assert!(path.exists());
        drop(f);
        assert!(!path.exists());
    }

    #[test]
    fn plain_values_and_parked_vectors_come_back_bit_for_bit() {
        let dir = std::env::temp_dir();
        let path = temp_prefix(Some(&dir), "scratch-plain-test");
        let f = Arc::new(TempFile::create(&path).unwrap());
        let path = f.path().to_path_buf();
        let x: Vec<f64> = (0..700_000)
            .map(|i| (i as f64).sqrt() * 1e-3)
            .chain([f64::NAN, -0.0, f64::MIN_POSITIVE / 4.0])
            .collect();
        let c: Vec<[f64; 3]> = (0..1000).map(|i| [i as f64, -(i as f64), 0.5]).collect();
        let ox = f.append_plain(&x).unwrap();
        let oc = f.append_plain(&c).unwrap();
        let x2: Vec<f64> = f.read_plain(ox, x.len()).unwrap();
        let c2: Vec<[f64; 3]> = f.read_plain(oc, c.len()).unwrap();
        assert!(x.iter().zip(&x2).all(|(a, b)| a.to_bits() == b.to_bits()));
        assert_eq!(x.len(), x2.len());
        assert_eq!(c, c2);
        // Read at an offset into a slice, part of the values too, also
        // after later appends.
        let z: Vec<Complex<f64>> = (0..200_000)
            .map(|i| Complex::new((i as f64).sin(), -(i as f64).sqrt()))
            .chain([Complex::new(f64::NAN, -0.0)])
            .collect();
        let oz = f.append_plain(&z).unwrap();
        let bits = |v: &[Complex<f64>]| -> Vec<(u64, u64)> {
            v.iter().map(|c| (c.re.to_bits(), c.im.to_bits())).collect()
        };
        f.append_plain(&x).unwrap();
        let mut z2 = vec![Complex::new(0.0, 0.0); z.len()];
        f.read_at_into(oz, &mut z2).unwrap();
        assert_eq!(bits(&z2), bits(&z));
        let mut part = vec![Complex::new(0.0, 0.0); 1000];
        f.read_at_into(oz + 16 * 199_001, &mut part).unwrap();
        assert_eq!(bits(&part), bits(&z[199_001..]));
        // Past the end of the file: an error, not a short read.
        assert!(f.read_at_into(f.len() - 16, &mut part).is_err());
        let w: Vec<u32> = (0..5000).map(|i| i * 7).collect();
        let mut p = Parked::new(w.clone());
        assert!(!p.has_home());
        p.park(&f).unwrap();
        let after_first = f.len();
        assert_eq!(p.held_bytes(), 0);
        assert_eq!(p.parked_bytes(), 4 * w.len());
        p.restore().unwrap();
        assert_eq!(p.get(), &w);
        p.park(&f).unwrap();
        assert_eq!(f.len(), after_first, "written once");
        p.restore().unwrap();
        assert_eq!(p.get(), &w);
        drop(p);
        drop(f);
        assert!(!path.exists());
    }
}
