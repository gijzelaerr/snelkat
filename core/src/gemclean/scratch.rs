// SPDX-License-Identifier: MIT
//! Temporary files for gemclean's `-reorder` (research/gemclean-memory2.md,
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
use std::io::{Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, OnceLock};

/// Bytes moved per read or write call.
const BLOCK: usize = 1 << 22;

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
    /// The job's claim on its name, which goes after it.
    claim: Option<Arc<Claim>>,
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
    /// Create (truncate) `path`.
    pub fn create(path: PathBuf) -> Result<TempFile, String> {
        let file = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(true)
            .open(&path)
            .map_err(|e| format!("{}: {e}", path.display()))?;
        Ok(TempFile {
            path,
            file: Mutex::new(Some(file)),
            written: Mutex::new(0),
            readers: (0..READERS).map(|_| OnceLock::new()).collect(),
            claim: None,
        })
    }

    /// [`TempFile::create`] under a name of the job's own ([`Scratch::place`]).
    pub fn create_in(scratch: &Scratch, path: &Path) -> Result<TempFile, String> {
        let (path, claim) = scratch.place(path)?;
        let mut file = TempFile::create(path)?;
        file.claim = Some(claim);
        Ok(file)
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
        let per = (BLOCK / size).max(1);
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
        let per = (BLOCK / size).max(1);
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

/// The names `snel-<n>-*` of one directory, held by the one job that made
/// `snel-<n>.lock` there. The lock goes with the job's last file.
pub struct Claim {
    dir: PathBuf,
    n: u64,
    /// Names given so far.
    given: AtomicUsize,
}

impl Claim {
    /// Take the first free number. The file system decides: making a new
    /// file fails where it exists. A process id would not tell two jobs apart
    /// (two hosts or containers can share `-temp-dir`), and a killed job
    /// leaves its lock and files, whose number is then not used again.
    fn new(dir: &Path, name: &str) -> Result<Claim, String> {
        let mut claim = Claim {
            dir: dir.to_path_buf(),
            n: 0,
            given: AtomicUsize::new(0),
        };
        loop {
            let path = claim.lock();
            let made = std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&path);
            match made {
                Ok(mut file) => {
                    // For the person who finds the files of a killed job;
                    // nothing reads it.
                    let _ = writeln!(
                        file,
                        "gemclean -name {name}, process {}",
                        std::process::id()
                    );
                    return Ok(claim);
                }
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => claim.n += 1,
                Err(e) => {
                    // Not this job's: dropping the claim would remove it.
                    std::mem::forget(claim);
                    return Err(format!("{}: {e}", path.display()));
                }
            }
        }
    }

    fn lock(&self) -> PathBuf {
        self.dir.join(format!("snel-{}.lock", self.n))
    }
}

impl Drop for Claim {
    fn drop(&mut self) {
        let path = self.lock();
        if let Err(e) = std::fs::remove_file(&path)
            && e.kind() != std::io::ErrorKind::NotFound
        {
            eprintln!("warning: gemclean could not remove {}: {e}", path.display());
        }
    }
}

/// The temporary file names of one job (issue #735): a [`Claim`] in each
/// directory it keeps such files in, made when first needed. Only files are
/// made, in the directory itself, so any directory that takes the files
/// will do; and the names are short, so a `-name` that fits still does.
pub struct Scratch {
    name: String,
    claims: Mutex<Vec<Arc<Claim>>>,
}

impl Scratch {
    /// For the run with this `-name`.
    pub fn new(name: &str) -> Scratch {
        Scratch {
            name: name.into(),
            claims: Mutex::default(),
        }
    }

    /// A path of this job's own for the file `path`: in the same directory,
    /// with the same extension. No other job uses it, nor the same path with
    /// another extension, while this [`Scratch`] or the claim is held.
    pub fn place(&self, path: &Path) -> Result<(PathBuf, Arc<Claim>), String> {
        let dir = path.parent().unwrap_or(Path::new(""));
        let mut claims = self.claims.lock().expect("no panic while claiming");
        let claim = match claims.iter().find(|c| c.dir == dir) {
            Some(claim) => Arc::clone(claim),
            None => {
                let claim = Arc::new(Claim::new(dir, &self.name)?);
                claims.push(Arc::clone(&claim));
                claim
            }
        };
        let k = claim.given.fetch_add(1, Ordering::Relaxed);
        let mut own = dir.join(format!("snel-{}-{k}", claim.n));
        if let Some(extension) = path.extension() {
            own.set_extension(extension);
        }
        Ok((own, claim))
    }
}

/// The path of a temporary file `<dir>/<stem of name>-<what>-<pid>.tmp`:
/// `dir` is `-temp-dir`, else the directory of `-name`. A run takes the
/// directory and extension, and a name of its own ([`Scratch::place`]).
pub fn temp_path(temp_dir: Option<&Path>, name: &str, what: &str) -> PathBuf {
    let name = Path::new(name);
    let stem = name
        .file_name()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_else(|| "gemclean".into());
    let dir = match temp_dir {
        Some(d) => d.to_path_buf(),
        None => name
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .map(Path::to_path_buf)
            .unwrap_or_else(|| PathBuf::from(".")),
    };
    dir.join(format!("{stem}-{what}-{}.tmp", std::process::id()))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn names(dir: &Path) -> Vec<String> {
        let mut names: Vec<String> = std::fs::read_dir(dir)
            .unwrap()
            .map(|e| e.unwrap())
            .inspect(|e| assert!(e.file_type().unwrap().is_file(), "{e:?}"))
            .map(|e| e.file_name().to_string_lossy().into_owned())
            .collect();
        names.sort();
        names
    }

    /// Two jobs with the same names in one directory (this process stands for
    /// both, so even the process id is the same) share no file, and each
    /// removes only its own (issue #735). Neither makes a folder.
    #[test]
    fn two_jobs_have_their_own_names() {
        let dir = std::env::temp_dir().join(format!("snel-scratch-own-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        // What a killed job left: its number stays taken.
        std::fs::write(dir.join("snel-0.lock"), b"").unwrap();
        std::fs::write(dir.join("snel-0-0.spill"), b"left").unwrap();
        let wanted = dir.join("img-dirty-0.spill");
        let (a, b) = (Scratch::new("a/img"), Scratch::new("b/img"));
        let first = TempFile::create_in(&a, &wanted).unwrap();
        let other = TempFile::create_in(&a, &dir.join("img-read-7.tmp")).unwrap();
        let second = TempFile::create_in(&b, &wanted).unwrap();
        let left = ["snel-0-0.spill", "snel-0.lock"];
        assert_eq!(
            names(&dir),
            [
                left[0],
                left[1],
                "snel-1-0.spill",
                "snel-1-1.tmp",
                "snel-1.lock",
                "snel-2-0.spill",
                "snel-2.lock"
            ]
        );
        let whose = std::fs::read_to_string(dir.join("snel-2.lock")).unwrap();
        assert!(whose.contains("-name b/img, process "), "{whose}");
        second.append_f32(&[1.0, 2.0]).unwrap();
        // The lock goes with the last of its files, whatever goes first.
        drop(a);
        drop(first);
        assert!(dir.join("snel-1.lock").exists());
        drop(other);
        assert!(!dir.join("snel-1.lock").exists());
        assert_eq!(second.read_f32(0, 2).unwrap(), [1.0, 2.0]);
        drop(second);
        drop(b);
        assert_eq!(names(&dir), left);
        assert_eq!(std::fs::read(dir.join(left[0])).unwrap(), b"left");
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// Many jobs that start at once in one directory get a number each.
    #[test]
    fn jobs_that_start_together_get_a_number_each() {
        let dir = std::env::temp_dir().join(format!("snel-scratch-race-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let start = std::sync::Barrier::new(16);
        let mut paths: Vec<PathBuf> = std::thread::scope(|s| {
            let jobs: Vec<_> = (0..16)
                .map(|_| {
                    s.spawn(|| {
                        let scratch = Scratch::new("img");
                        start.wait();
                        let path = scratch.place(&dir.join("img-dirty-0.spill")).unwrap().0;
                        // Held until every job has its own.
                        start.wait();
                        path
                    })
                })
                .collect();
            jobs.into_iter().map(|j| j.join().unwrap()).collect()
        });
        paths.sort();
        paths.dedup();
        assert_eq!(paths.len(), 16);
        assert!(names(&dir).is_empty());
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// A directory that is not there is an error with its path, and nothing
    /// is removed.
    #[test]
    fn a_missing_directory_is_an_error() {
        let dir = std::env::temp_dir().join(format!("snel-scratch-none-{}", std::process::id()));
        let e = Scratch::new("img")
            .place(&dir.join("img.tmp"))
            .err()
            .unwrap();
        assert!(e.contains("snel-scratch-none-"), "{e}");
    }

    /// A Windows directory in which files can be made but no folders.
    #[cfg(windows)]
    #[test]
    fn a_directory_that_refuses_folders_will_do() {
        let dir = std::env::temp_dir().join(format!("snel-scratch-ad-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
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
        let made = TempFile::create_in(&Scratch::new("img"), &dir.join("img.tmp"))
            .and_then(|f| f.append_f32(&[1.0]));
        icacls(&["/remove:d", "*S-1-1-0"]);
        assert!(refused, "the directory still takes folders");
        assert!(made.is_ok(), "{made:?}");
        assert!(names(&dir).is_empty());
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn values_come_back_bit_for_bit_and_the_file_goes() {
        let dir = std::env::temp_dir();
        let path = temp_path(Some(&dir), "scratch-test", "t");
        let f = TempFile::create(path.clone()).unwrap();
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
        let path = temp_path(Some(&dir), "scratch-plain-test", "t");
        let f = Arc::new(TempFile::create(path.clone()).unwrap());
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
