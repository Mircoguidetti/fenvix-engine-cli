//! Cache with proof: reuse a test's previous result only when every input it
//! depended on is unchanged.
//!
//! The producer (the pytest shell) records, for every test that ran, the
//! inputs the test actually used:
//!
//! * **code**: the functions it executed (one [`Unit`] per outermost function
//!   of a file, hashed as its syntax tree), the module-level structure
//!   (*skeleton*: the module with function bodies removed) of every repository
//!   module it had loaded, the pytest hook surface of every loaded conftest, and
//!   the whole content of files that cannot be reduced to units (doctest
//!   modules, modules loaded before the recorder started, non-Python sources);
//! * **data**: files it opened for reading (content digest; read-write opens
//!   included), paths it found missing, directories it listed;
//! * **environment variables** it read (value digest; `*` = the whole
//!   environment);
//! * **runtime identity** (interpreter, stdlib, platform, installed packages)
//!   and **configuration** (pytest options and ini, plugins, Level 0 controls)
//!   as two digests;
//! * the virtual clock's epoch, only when the test read the clock.
//!
//! [`Entry::key`] folds all of these into one digest: the *receipt*. A later
//! session asks [`Checker::check`] whether every recorded input still has its
//! recorded digest; file contents are hashed once per session and a changed
//! file is compared at the level of its units and skeleton (facts supplied by
//! the producer for changed files only).

use crate::deps;
use crate::fingerprint::digest_bytes;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::fs;
use std::io::{self, Read};
use std::path::{Path, PathBuf};

/// Version 2 (py-cache item 4): entries list the addresses of their data chunks, written once in `Store::chunks`.
pub const STORE_VERSION: u32 = 2;

/// A shared string: the data dependencies of every test of a session repeat the same global reads (paths and
/// digests), stored once in memory (serialized as plain strings).
pub type Str = std::sync::Arc<str>;
const STORE_FILE: &str = "proof-cache.json";

/// One outermost function of a source file: qualified name, body line range
/// (inclusive) and digest of its syntax tree (decorators and signature are in
/// the skeleton).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Unit {
    pub q: String,
    pub a: u32,
    pub b: u32,
    pub d: String,
}

/// Facts about one version (content digest) of one source file.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CodeFile {
    /// Path relative to the repository root, `/`-separated.
    pub path: String,
    /// Digest of the file's bytes.
    pub content: String,
    /// Digest of the module-level structure. Equal to `content` for a file
    /// that is not valid Python.
    pub skeleton: String,
    /// Digest of the pytest hook surface (top-level `pytest_*` functions and
    /// `pytest_plugins`), used for conftest files.
    pub hooks: String,
    pub units: Vec<Unit>,
    /// Absolute module names this file imports (static, any scope).
    #[serde(default)]
    pub imports: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Entry {
    pub outcome: String,
    /// What the shell needs to rebuild the reports of a reused result.
    #[serde(default)]
    pub report: serde_json::Value,
    pub fingerprint: String,
    pub duration: f64,
    pub run: String,
    pub key: String,
    pub config: String,
    pub runtime: String,
    pub epoch: Option<i64>,
    /// (variable, value digest or "-" when unset); "*" = the whole environment.
    pub env: crate::datachunks::Data,
    /// (absolute path, dependency): "f:<digest>", "missing", "d:<digest>", "s:<kind>", and the kinds of
    /// [`crate::deps`] ("m:", "V:" (one stat field), "r:", "e:", "w:" (recursive listing), "u:" (recursive listing,
    /// links not followed), "c:"), "k:"/"K:" (link), "p:", "g:" (Node capture); a probe of a path (key
    /// [`probe_key`], first character [`PROBE`]): "missing", "s:<kind>", "m:<digest>", "n:<digest>" ([`probe_now`]).
    pub data: crate::datachunks::Data,
    /// Set ids (see [`Store::sets`]) of code files whose whole content, skeleton
    /// or hook surface is a dependency.
    pub content: u32,
    pub skeleton: u32,
    pub hooks: u32,
    /// Flat (file index, unit index) pairs.
    pub units: Vec<u32>,
    /// Contexts of the wider-scoped fixtures the test used when it was recorded (`f|scope|baseid|name`): a path one
    /// of them wrote is the test's own write (a reused result is not invalidated by it). Not part of the key.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub fixtures: Vec<String>,
    /// Where the result was recorded: "" (a serial session) or [`PLACEMENT_PARALLEL`] (a worker of a parallel
    /// session). Until the proof of docs/PARALLEL-PROOF-DESIGN.md 3.3 (P5) exists, a serial session does not reuse a
    /// parallel result (2.5: its in-process predecessors were not its serial ones). Not part of the key.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub placement: String,
    /// The serial fingerprint a parallel entry was proven equal to (P5): set with [`PLACEMENT_PROVEN`]. Not part of
    /// the key.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub serial_fp: Option<String>,
    /// Two serial sessions recorded this key with different fingerprints (serial noise: entropy, thread
    /// interleaving): no parallel result can be proven equal to it. Not part of the key.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub serial_noise: bool,
    /// A parallel entry: digest of the tests that ran before it in its worker process, in order (review R-023b N7).
    /// A parallel session reuses an unproven parallel entry only when its plan gives the test the same in-process
    /// predecessors. Not part of the key.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub preds: String,
    /// Review R-023c E7: the earlier tests of its process whose in-process state the test may have consumed when it
    /// was recorded (the tests of its carried set); `None`: every earlier context (it reached the library node, or a
    /// context that runs only with its tests). A test that runs needs these to run before it, as in a fresh run.
    /// Not part of the key.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub needs: Option<Vec<String>>,
    /// Digest of what the processes started at start-up gave back (argv, cwd, exit code, output); empty when
    /// none was started. An input of every test of the session.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub startup: String,
}

/// The digest of an in-process predecessor list ([`Entry::preds`]).
pub fn preds_digest(preds: &[String]) -> String {
    let mut b = Vec::new();
    for p in preds {
        push_part(&mut b, p);
    }
    digest_bytes(&b).short()
}

/// [`Entry::placement`] of a result recorded by a worker of a parallel (`-n`) session.
pub const PLACEMENT_PARALLEL: &str = "parallel";
/// [`Entry::placement`] of a parallel result proven equal to the serial one (P5, docs/PARALLEL-PROOF-DESIGN.md 3.3):
/// recorded under the same key as a stable serial entry, with the same fingerprint (which includes the outcome). A
/// serial session may reuse it: it is the serial result.
pub const PLACEMENT_PROVEN: &str = "parallel-proven";

impl Entry {
    /// The serial fingerprint this entry stands for under its key: a serial entry's own (unless serial noise was
    /// seen), a proven parallel entry's proven one; None for an unproven parallel entry.
    pub fn serial_fingerprint(&self) -> Option<&str> {
        if self.serial_noise {
            return None;
        }
        // An empty fingerprint is not a value: it is what a shell writes when it has no evidence about a test
        // (a test that never ended, a receipt that held none). `"" == ""` is two absences agreeing, and this
        // function's answer is the thing `prove` compares, so the absence has to stop here (R-058 #3).
        fn present(fp: &str) -> Option<&str> {
            if fp.is_empty() {
                None
            } else {
                Some(fp)
            }
        }
        match self.placement.as_str() {
            "" => present(self.fingerprint.as_str()),
            PLACEMENT_PROVEN => self.serial_fp.as_deref().and_then(present),
            _ => None,
        }
    }
}

/// The P5 proof of one parallel entry against the store's entry of the same test: `Proven` (same key, fingerprint
/// equal to the stable serial fingerprint), `Diverged` (same key, another fingerprint: the split changed something
/// Level 0 observes), `Unproven` (no stable serial fingerprint under this key).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Proof {
    Proven,
    Diverged,
    Unproven,
}

pub fn prove(parallel: &Entry, stored: Option<&Entry>) -> Proof {
    // The parallel side must hold evidence too: with no fingerprint there is nothing that could have been shown
    // equal to the serial result (R-058 #3).
    if parallel.fingerprint.is_empty() {
        return Proof::Unproven;
    }
    match stored {
        Some(d) if d.key == parallel.key => match d.serial_fingerprint() {
            Some(sf) if sf == parallel.fingerprint => Proof::Proven,
            Some(_) => Proof::Diverged,
            None => Proof::Unproven,
        },
        _ => Proof::Unproven,
    }
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Store {
    pub version: u32,
    pub files: Vec<CodeFile>,
    pub sets: Vec<Vec<u32>>,
    pub tests: BTreeMap<String, Entry>,
    /// Paths that code run by a session wrote (repository-relative or absolute) and the contexts that wrote
    /// them: a test that reads one is cached only if every writer is its own code (test, its fixtures).
    #[serde(default)]
    pub written: BTreeMap<String, BTreeSet<String>>,
    /// Together edges (writer test, reader test): the reader read a file the writer wrote in the same session
    /// (review R-023 F2). A parallel plan runs the two in one worker, in the serial order, so the reader sees what
    /// a serial session gives it (not the race of two processes).
    #[serde(default, skip_serializing_if = "BTreeSet::is_empty")]
    pub edges: BTreeSet<(String, String)>,
    /// Review R-050 P2: the needs ([`Entry::needs`]) of tests that ran and have no entry (failed, or not
    /// cacheable): the earlier tests they may have consumed in-process state from. A test with neither an entry nor
    /// a row here (new) needs every earlier test.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub loose_needs: BTreeMap<String, Option<Vec<String>>>,
    /// The data chunks of every entry, by address (written by [`Store::save`]; resolved and emptied on load).
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub chunks: BTreeMap<String, crate::datachunks::Chunk>,
    /// Groups of chunk addresses entries list (after `tests` and `chunks`: filled while the entries are written).
    #[serde(default, skip_serializing_if = "crate::datachunks::Groups::is_empty")]
    pub groups: crate::datachunks::Groups,
    /// One copy of each distinct chunk in memory.
    #[serde(skip)]
    interner: crate::datachunks::Interner,
    #[serde(skip)]
    file_ix: HashMap<(String, String), u32>,
    #[serde(skip)]
    set_ix: HashMap<Vec<u32>, u32>,
}

/// What a session observed about one test (input of [`Store::record`]).
#[derive(Clone, Debug, Default)]
pub struct Observed {
    pub outcome: String,
    pub report: serde_json::Value,
    pub fingerprint: String,
    pub duration: f64,
    pub run: String,
    pub config: String,
    pub runtime: String,
    pub epoch: Option<i64>,
    pub env: Vec<(String, String)>,
    pub data: Vec<(Str, Str)>,
    pub content: Vec<u32>,
    pub skeleton: Vec<u32>,
    pub hooks: Vec<u32>,
    pub units: Vec<(u32, u32)>,
    pub fixtures: Vec<String>,
    /// [`Entry::needs`].
    pub needs: Option<Vec<String>>,
    /// Digest of the outputs of processes a Node shell started at start-up (empty for Python shells).
    pub startup: String,
}

fn push_part(buf: &mut Vec<u8>, part: &str) {
    buf.extend_from_slice(&(part.len() as u64).to_le_bytes());
    buf.extend_from_slice(part.as_bytes());
}

/// Digest of a regular file's bytes, `None` when it cannot be read (missing, a directory, ...) or is not a regular
/// file. A FIFO, socket or device is never opened: opening a FIFO blocks until a writer comes and reading it takes
/// the writer's data from the process that opens it next (scan-b PZ1, 2026-12-05: a test's `openSync` of a FIFO hung
/// because the capture had read the writer's line first).
pub fn file_digest(path: &Path) -> Option<String> {
    if !fs::metadata(path).ok()?.is_file() {
        return None;
    }
    let mut f = fs::File::open(path).ok()?;
    if !f.metadata().ok()?.is_file() {
        return None;
    }
    let mut h = blake3::Hasher::new();
    let mut buf = vec![0u8; 1 << 16];
    loop {
        match f.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => {
                h.update(&buf[..n]);
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(_) => return None,
        }
    }
    let hex = h.finalize().to_hex();
    Some(hex.as_str()[..32].to_string())
}

/// Digest of a directory listing: sorted entry names joined by NUL (the same
/// as `detpy._core.digest(b"\0".join(sorted(os.listdir(path))))` in Python).
pub fn listing_digest(path: &Path) -> Option<String> {
    let mut names: Vec<Vec<u8>> = Vec::new();
    for e in fs::read_dir(path).ok()? {
        let e = e.ok()?;
        names.push(os_bytes(&e.file_name()));
    }
    names.sort();
    Some(digest_bytes(&names.join(&b'\0')).short())
}

#[cfg(unix)]
fn os_bytes(s: &std::ffi::OsStr) -> Vec<u8> {
    use std::os::unix::ffi::OsStrExt;
    s.as_bytes().to_vec()
}

#[cfg(not(unix))]
fn os_bytes(s: &std::ffi::OsStr) -> Vec<u8> {
    s.to_string_lossy().as_bytes().to_vec()
}

/// "file", "dir", "other" or "missing" (follows symlinks).
pub fn stat_kind(path: &Path) -> &'static str {
    match fs::metadata(path) {
        Ok(m) if m.is_file() => "file",
        Ok(m) if m.is_dir() => "dir",
        Ok(_) => "other",
        Err(_) => "missing",
    }
}

/// What `os.stat` tells beyond the kind (review R-032b F2): "file:<size>" for a regular file, else the kind. A test
/// that asks for a file's size (`os.stat(p).st_size`, `Path.stat()`, `DirEntry.stat()`) depends on it; an existence
/// or kind check (`exists`, `isfile`, `is_dir`) stays a kind ("s:"). Modification times are not inputs (LIMITS).
pub fn size_kind(path: &Path) -> String {
    match fs::metadata(path) {
        Ok(m) if m.is_file() => format!("file:{}", m.len()),
        Ok(m) if m.is_dir() => "dir".into(),
        Ok(_) => "other".into(),
        Err(_) => "missing".into(),
    }
}

/// Paths the import system probes for module `name` in directory `dir` (`FileFinder`): the package directory, its
/// `__init__` with every suffix, and the module with every suffix (`importlib.machinery.all_suffixes()`). Ported from
/// `claude/dep-verdict-abjcfw` (d972a3e) onto the Rust store.
pub fn import_candidates(dir: &str, name: &str, suffixes: &[String]) -> Vec<String> {
    let d = dir.trim_end_matches('/');
    let mut out = Vec::with_capacity(2 * suffixes.len() + 1);
    out.push(format!("{d}/{name}"));
    for s in suffixes {
        out.push(format!("{d}/{name}/__init__{s}"));
    }
    for s in suffixes {
        out.push(format!("{d}/{name}{s}"));
    }
    out
}

/// Digest of a directory listing with the kind of every entry ("file", "dir", "other", following symlinks):
/// the dependency that replaces many existence checks of one directory's entries (see [`compact_stats`]).
pub fn kinds_digest(path: &Path) -> Option<String> {
    let mut items: Vec<Vec<u8>> = Vec::new();
    for e in fs::read_dir(path).ok()? {
        let e = e.ok()?;
        let mut b = os_bytes(&e.file_name());
        b.push(0);
        b.extend_from_slice(stat_kind(&e.path()).as_bytes());
        items.push(b);
    }
    items.sort();
    Some(digest_bytes(&items.join(&b'\n')).short())
}

/// Digest of every path under `path` (recursively, sorted, directories not followed through symlinks) with its
/// kind; None when `path` is not a directory or holds more than `limit` entries.
pub fn tree_kinds_digest(path: &Path, limit: usize) -> Option<String> {
    let mut items: Vec<Vec<u8>> = Vec::new();
    let mut stack = vec![(path.to_path_buf(), Vec::<u8>::new())];
    if !fs::metadata(path).ok()?.is_dir() {
        return None;
    }
    while let Some((dir, rel)) = stack.pop() {
        for e in fs::read_dir(&dir).ok()? {
            let e = e.ok()?;
            let mut r = rel.clone();
            if !r.is_empty() {
                r.push(b'/');
            }
            r.extend_from_slice(&os_bytes(&e.file_name()));
            let p = e.path();
            let kind = stat_kind(&p);
            let mut b = r.clone();
            b.push(0);
            b.extend_from_slice(kind.as_bytes());
            items.push(b);
            if items.len() > limit {
                return None;
            }
            if e.file_type().ok()?.is_dir() {
                stack.push((p, r));
            }
        }
    }
    items.sort();
    Some(digest_bytes(&items.join(&b'\n')).short())
}

/// Entries a "T:" dependency may cover (record and check time).
pub const TREE_LIMIT: usize = 50_000;
/// Key suffix of a "T:" dependency (the directory is the key without it).
pub const TREE_SUFFIX: &str = "/\u{1}tree";

/// File name endings the import system can load a module from (`importlib.machinery.all_suffixes()` on every
/// platform ends with one of these); the caller checks that its interpreter's suffixes do.
pub const IMPORTABLE_ENDINGS: [&str; 5] = [".py", ".pyc", ".pyw", ".so", ".pyd"];
/// Key suffix of an "i:" dependency (the directory is the key without it).
pub const IMPORTABLE_SUFFIX: &str = "/\u{1}importable";

/// Suffix of a path's time dependency key ("y:", round 4): `<path>\u{1}mtime`, beside the path's own dependency.
pub const TIME_SUFFIX: &str = "\u{1}mtime";

/// A file's modification and change times (round 4: a test that reads st_mtime/st_ctime depends on them; keyed, not
/// refused): "<mtime>.<ns>,<ctime>.<ns>", or "missing".
pub fn time_digest(path: &Path) -> String {
    time_digest_of(path, true)
}

/// [`time_digest`] of the path itself when `follow` is false (`os.lstat`: a symlink's own times).
pub fn time_digest_of(path: &Path, follow: bool) -> String {
    use std::os::unix::fs::MetadataExt;
    match if follow { fs::metadata(path) } else { fs::symlink_metadata(path) } {
        Ok(m) => format!("{}.{:09},{}.{:09}", m.mtime(), m.mtime_nsec(), m.ctime(), m.ctime_nsec()),
        Err(_) => "missing".into(),
    }
}

/// Suffix of the key of a symlink's own times (`os.lstat(p).st_mtime`; value "y:L<times>").
pub const LTIME_SUFFIX: &str = "\u{1}lmtime";
/// Suffixes of a path's status-fields dependency ("x:", review R-023c E4): `<path>\u{1}stat` (`os.stat`, value
/// "x:<digest>") and `<path>\u{1}lstat` (`os.lstat`, value "x:L<digest>").
pub const FIELDS_SUFFIX: &str = "\u{1}stat";
pub const LFIELDS_SUFFIX: &str = "\u{1}lstat";

/// The status fields of a path other than its times (review R-023c E4: a test that reads st_mode, st_uid, st_ino,
/// st_nlink, ... or asks os.access for a permission depends on them): mode, owner, group, inode, device, links,
/// device number, size and blocks, or "missing".
pub fn fields_digest(path: &Path, follow: bool) -> String {
    use std::os::unix::fs::MetadataExt;
    match if follow { fs::metadata(path) } else { fs::symlink_metadata(path) } {
        Ok(m) => digest_bytes(
            format!(
                "{:o}:{}:{}:{}:{}:{}:{}:{}:{}",
                m.mode(),
                m.uid(),
                m.gid(),
                m.ino(),
                m.dev(),
                m.nlink(),
                m.rdev(),
                m.size(),
                m.blocks()
            )
            .as_bytes(),
        )
        .short(),
        Err(_) => "missing".into(),
    }
}

fn ident(s: &str) -> bool {
    let mut cs = s.chars();
    matches!(cs.next(), Some(c) if c == '_' || c.is_alphabetic()) && cs.all(|c| c == '_' || c.is_alphanumeric())
}

/// Digest of the entries of `dir` a module lookup can find: directories with an identifier name (packages,
/// namespace portions) and files `<identifier>.<anything>` ending with an importable ending, each with its kind.
/// One such dependency covers every lookup of an identifier name in `dir` (its package directory and module
/// files); files that no import can find (a run's outputs, `.json`, `.txt`) do not change it. None when `dir` is
/// not a directory.
pub fn importable_digest(dir: &Path) -> Option<String> {
    let mut items: Vec<Vec<u8>> = Vec::new();
    for e in fs::read_dir(dir).ok()? {
        let e = e.ok()?;
        let name = e.file_name().to_string_lossy().into_owned();
        let p = e.path();
        let kind = stat_kind(&p);
        let keep = if kind == "dir" {
            ident(&name)
        } else {
            IMPORTABLE_ENDINGS.iter().any(|x| name.ends_with(x)) && ident(name.split('.').next().unwrap_or(""))
        };
        if keep {
            let mut b = name.into_bytes();
            b.push(0);
            b.extend_from_slice(kind.as_bytes());
            items.push(b);
        }
    }
    items.sort();
    Some(digest_bytes(&items.join(&b'\n')).short())
}

/// Key suffix of a "j:" dependency (the key without it is "<dir>/<name>").
pub const IMPORTABLE_NAME_SUFFIX: &str = "\u{1}imp";

/// Digest of the entries of the parent directory of `path` = "<dir>/<name>" a lookup of module `name` can find:
/// a directory `name` (a package or a namespace portion) and files `name.<anything>` ending with an importable
/// ending, each with its kind ([`importable_digest`] restricted to one name, so a new module of another name in
/// `dir` does not change it). None when `dir` is not a directory.
pub fn importable_name_digest(path: &Path) -> Option<String> {
    let dir = path.parent()?;
    let name = path.file_name()?.to_string_lossy().into_owned();
    let mut items: Vec<Vec<u8>> = Vec::new();
    for e in fs::read_dir(dir).ok()? {
        let e = e.ok()?;
        let n = e.file_name().to_string_lossy().into_owned();
        if n != name && !n.starts_with(&format!("{name}.")) {
            continue;
        }
        let kind = stat_kind(&e.path());
        let keep = if kind == "dir" { n == name } else { IMPORTABLE_ENDINGS.iter().any(|x| n.ends_with(x)) };
        if keep {
            let mut b = n.into_bytes();
            b.push(0);
            b.extend_from_slice(kind.as_bytes());
            items.push(b);
        }
    }
    items.sort();
    Some(digest_bytes(&items.join(&b'\n')).short())
}

/// What a lookup of module `name` finds in `dir`: (a regular module or package, the package directory exists).
pub fn import_probe(dir: &str, name: &str, suffixes: &[String]) -> (bool, bool) {
    let c = import_candidates(dir, name, suffixes);
    let pkg_dir = stat_kind(Path::new(&c[0])) == "dir";
    let start = if pkg_dir { 1 } else { 1 + suffixes.len() };
    let regular = c[start..].iter().any(|p| stat_kind(Path::new(p)) == "file");
    (regular, pkg_dir)
}

/// Key suffix of a "t:" dependency (the directory is the key without it).
pub const KINDS_SUFFIX: &str = "/\u{1}kinds";

/// Existence checks ("s:<kind>") of at least `min` entries of one directory are replaced by one dependency on
/// that directory's listing with kinds ("t:<digest>", "missing" when it is not a directory). It is coarser (any
/// entry added, removed or changing kind there invalidates), so every replaced check is still covered; a large
/// suite's collection otherwise puts thousands of checks into every test's entry. `root` resolves relative keys.
pub fn compact_stats(data: Vec<(String, String)>, root: &Path, min: usize) -> Vec<(String, String)> {
    compact_stats_memo(data, root, min, &mut HashMap::new())
}

/// Digests computed by [`compact_stats_memo`] in one session ((directory, 't' or 'T') -> digest).
pub type KindsMemo = HashMap<(PathBuf, char), Option<String>>;

/// [`compact_stats`] with the directory digests kept across the tests of one session.
pub fn compact_stats_memo(data: Vec<(String, String)>, root: &Path, min: usize, memo: &mut KindsMemo) -> Vec<(String, String)> {
    let data = compact_lookups(data, root, min, memo);
    let mut by_dir: BTreeMap<String, usize> = BTreeMap::new();
    let parent = |k: &str| -> Option<String> {
        let k = k.trim_end_matches('/');
        match k.rfind('/') {
            Some(0) => Some("/".to_string()),
            Some(i) => Some(k[..i].to_string()),
            None if !k.is_empty() && k != "." => Some(".".to_string()),
            None => None,
        }
    };
    for (k, v) in &data {
        if v.starts_with("s:") {
            if let Some(d) = parent(k) {
                *by_dir.entry(d).or_default() += 1;
            }
        }
    }
    // never the project root: its listing changes with every output file a run writes there
    let big: BTreeSet<&String> = by_dir
        .iter()
        .filter(|(d, n)| **n >= min && d.as_str() != "." && !root.starts_with(root.join(d.as_str())))
        .map(|(d, _)| d)
        .collect();
    // second level: checks spread over many directories (one per language of an examples tree) under a common
    // ancestor with at least `tree_min` of them become one dependency on the ancestor's whole tree with kinds;
    // never the project root, an ancestor of it or the filesystem root
    let tree_min = min * 8;
    let mut under: BTreeMap<String, usize> = BTreeMap::new();
    for (k, v) in &data {
        if !v.starts_with("s:") {
            continue;
        }
        let mut a = parent(k);
        while let Some(d) = a {
            if d == "." || d == "/" {
                break;
            }
            *under.entry(d.clone()).or_default() += 1;
            a = parent(&d);
        }
    }
    let mut cands: Vec<(&String, &usize)> = under.iter().filter(|(d, n)| **n >= tree_min && {
        let p = root.join(d.as_str());
        !(root.starts_with(&p))
    }).collect();
    cands.sort_by_key(|(d, _)| std::cmp::Reverse(d.matches('/').count()));
    let mut trees: BTreeMap<String, String> = BTreeMap::new();
    for (d, _) in cands {
        if trees.keys().any(|t| d.starts_with(&format!("{t}/")) || t.starts_with(&format!("{d}/"))) {
            continue; // nested in (or around) a chosen tree: the deepest qualifying ancestor wins
        }
        let p = root.join(d.as_str());
        let got = memo.entry((p.clone(), 'T')).or_insert_with(|| tree_kinds_digest(&p, TREE_LIMIT)).clone();
        if let Some(x) = got {
            trees.insert(d.clone(), format!("T:{x}"));
        }
    }
    let in_tree = |k: &str| trees.keys().any(|t| k.starts_with(&format!("{t}/")));
    if big.is_empty() && trees.is_empty() {
        return data;
    }
    let mut out: BTreeMap<String, String> = BTreeMap::new();
    for (k, v) in data {
        if v.starts_with("s:") && (parent(&k).is_some_and(|d| big.contains(&d)) || in_tree(&k)) {
            continue;
        }
        out.insert(k, v);
    }
    for d in big.into_iter().cloned().collect::<Vec<_>>() {
        if in_tree(&format!("{d}/x")) {
            continue; // its checks are covered by the enclosing tree
        }
        let p = root.join(&d);
        let got = memo.entry((p.clone(), 't')).or_insert_with(|| kinds_digest(&p)).clone();
        let dep = got.map(|x| format!("t:{x}")).unwrap_or_else(|| "t:missing".into());
        // a content or listing dependency of the directory itself stays; the kinds one has its own key
        out.insert(format!("{d}{KINDS_SUFFIX}"), dep);
    }
    for (d, dep) in trees {
        out.insert(format!("{d}{TREE_SUFFIX}"), dep);
    }
    out.into_iter().collect()
}

/// Module lookups of at least `min` names in one directory ("j:" dependencies, [`importable_name_digest`]) are
/// replaced by one dependency on that directory's whole importable digest ("i:", [`importable_digest`]): coarser
/// (any new module there invalidates), so every replaced lookup is still covered; it bounds the size of an entry
/// when a context imports many modules lazily.
pub fn compact_lookups(data: Vec<(String, String)>, root: &Path, min: usize, memo: &mut KindsMemo) -> Vec<(String, String)> {
    let dir_of = |k: &str| -> Option<String> {
        let p = k.strip_suffix(IMPORTABLE_NAME_SUFFIX)?;
        Some(match p.rfind('/') {
            Some(0) => "/".to_string(),
            Some(i) => p[..i].to_string(),
            None => ".".to_string(),
        })
    };
    let mut by_dir: BTreeMap<String, usize> = BTreeMap::new();
    for (k, v) in &data {
        if v.starts_with("j:") {
            if let Some(d) = dir_of(k) {
                *by_dir.entry(d).or_default() += 1;
            }
        }
    }
    let big: BTreeSet<String> = by_dir.into_iter().filter(|(_, n)| *n >= min).map(|(d, _)| d).collect();
    if big.is_empty() {
        return data;
    }
    let mut out: Vec<(String, String)> = Vec::with_capacity(data.len());
    let mut have: BTreeSet<String> = BTreeSet::new();
    for (k, v) in data {
        if v.starts_with("j:") && dir_of(&k).is_some_and(|d| big.contains(&d)) {
            continue;
        }
        if k.ends_with(IMPORTABLE_SUFFIX) {
            have.insert(k.clone());
        }
        out.push((k, v));
    }
    for d in big {
        let key = format!("{d}{IMPORTABLE_SUFFIX}");
        if have.contains(&key) {
            continue;
        }
        let p = root.join(&d);
        let got = memo.entry((p.clone(), 'i')).or_insert_with(|| importable_digest(&p)).clone();
        out.push((key, got.map(|x| format!("i:{x}")).unwrap_or_else(|| "i:missing".into())));
    }
    out.sort();
    out
}

/// Kind of `path` without following a final symlink: "link" for a symlink (dangling or not), else [`stat_kind`].
/// The input of `os.lstat`, `os.path.lexists` and `os.path.islink` (LIMITS K4: a dangling link and a missing path
/// differ here).
pub fn lstat_kind(path: &Path) -> &'static str {
    match fs::symlink_metadata(path) {
        Ok(m) if m.file_type().is_symlink() => "link",
        Ok(_) => stat_kind(path),
        Err(_) => "missing",
    }
}

/// Paths pytest looks for between the project root and a test file's directory (`rel_dir`, relative, "" for the
/// root): `conftest.py` (plugins, fixtures) and `__init__.py` (the test module's package and import name).
pub fn collection_candidates(rel_dir: &str) -> Vec<String> {
    let mut out = vec!["conftest.py".to_string(), "__init__.py".to_string()];
    let mut cur = String::new();
    for part in rel_dir.split('/').filter(|p| !p.is_empty()) {
        if !cur.is_empty() {
            cur.push('/');
        }
        cur.push_str(part);
        out.push(format!("{cur}/conftest.py"));
        out.push(format!("{cur}/__init__.py"));
    }
    out
}

/// The first character of the data key of a probe of a path (`os.stat`, `os.lstat`, `os.path.exists`, ...): the key
/// is `PROBE`, the probe's mode, then the path's key. A probe's dependency is kept apart from the path's content or
/// listing dependency (a test may read a file and look at its size).
pub const PROBE: char = '\u{1}';

/// The probe modes: `e` existence and kind (following symlinks), `E` the same without following, `q` metadata
/// (following), `Q` metadata of the path itself (a symlink's target included).
pub fn probe_key(mode: u8, key: &str) -> String {
    let mut k = String::with_capacity(key.len() + 2);
    k.push(PROBE);
    k.push(mode as char);
    k.push_str(key);
    k
}

/// (mode, path key) of a probe's data key, None for a content or listing key.
pub fn probe_parts(key: &str) -> Option<(u8, &str)> {
    let b = key.as_bytes();
    if b.len() >= 2 && b[0] == PROBE as u8 {
        Some((b[1], &key[2..]))
    } else {
        None
    }
}

/// The path a data key depends on (a probe's key without its prefix).
pub fn data_path(key: &str) -> &str {
    probe_parts(key).map(|(_, p)| p).unwrap_or(key)
}

/// What a probe of `path` sees now: `missing`, `s:<kind>` (modes `e`, `E`), `m:<digest>` / `n:<digest>` (modes `q`,
/// `Q`: the kind and permission bits; for a file its size and modification time; for a symlink its target; a
/// directory's size and times are left out: its entries are the listing's business).
pub fn probe_now(path: &Path, mode: u8) -> String {
    let follow = matches!(mode, b'e' | b'q');
    let meta = if follow { fs::metadata(path) } else { fs::symlink_metadata(path) };
    let Ok(m) = meta else { return "missing".into() };
    let ft = m.file_type();
    let kind = if ft.is_symlink() {
        "link"
    } else if ft.is_file() {
        "file"
    } else if ft.is_dir() {
        "dir"
    } else {
        "other"
    };
    if matches!(mode, b'e' | b'E') {
        return format!("s:{kind}");
    }
    let mut b = Vec::new();
    push_part(&mut b, kind);
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        push_part(&mut b, &format!("{:o}", m.mode() & 0o7777));
        if ft.is_file() {
            push_part(&mut b, &m.size().to_string());
            push_part(&mut b, &format!("{}.{:09}", m.mtime(), m.mtime_nsec()));
        }
    }
    #[cfg(not(unix))]
    {
        push_part(&mut b, if m.permissions().readonly() { "ro" } else { "rw" });
        if ft.is_file() {
            push_part(&mut b, &m.len().to_string());
            let t = m.modified().ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok());
            push_part(&mut b, &t.map(|d| format!("{}.{:09}", d.as_secs(), d.subsec_nanos())).unwrap_or_default());
        }
    }
    if ft.is_symlink() {
        if let Ok(t) = fs::read_link(path) {
            push_part(&mut b, &t.to_string_lossy());
        }
    }
    format!("{}:{}", if follow { "m" } else { "n" }, digest_bytes(&b).short())
}

/// Current dependency string of a recorded data dependency of the same kind.
pub fn data_now(path: &Path, recorded: &str) -> String {
    if recorded == "missing" || recorded.starts_with("f:") {
        match file_digest(path) {
            Some(d) => format!("f:{d}"),
            None if path.exists() => "unreadable".into(),
            None => "missing".into(),
        }
    } else if recorded.starts_with("d:") {
        listing_digest(path).map(|d| format!("d:{d}")).unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("s:") {
        format!("s:{}", stat_kind(path))
    } else if recorded.starts_with("z:") {
        format!("z:{}", size_kind(path))
    } else if recorded.starts_with("y:L") {
        format!("y:L{}", time_digest_of(path, false))
    } else if recorded.starts_with("y:") {
        format!("y:{}", time_digest(path))
    } else if recorded.starts_with("x:L") {
        format!("x:L{}", fields_digest(path, false))
    } else if recorded.starts_with("x:") {
        format!("x:{}", fields_digest(path, true))
    } else if recorded.starts_with("l:") {
        format!("l:{}", lstat_kind(path))
    } else if recorded.starts_with("i:") {
        importable_digest(path).map(|d| format!("i:{d}")).unwrap_or_else(|| "i:missing".into())
    } else if recorded.starts_with("j:") {
        importable_name_digest(path).map(|d| format!("j:{d}")).unwrap_or_else(|| "j:missing".into())
    } else if recorded.starts_with("T:") {
        tree_kinds_digest(path, TREE_LIMIT).map(|d| format!("T:{d}")).unwrap_or_else(|| "T:missing".into())
    } else if recorded.starts_with("t:") {
        kinds_digest(path).map(|d| format!("t:{d}")).unwrap_or_else(|| "t:missing".into())
    // Node capture kinds (node/src/cache/capture.js). Its link and recursive-listing kinds were "l:"/"L:" and "t:"
    // on claude/all-runners; they are "k:"/"K:" and "u:" here, apart from the Python capture's "l:" (lstat kind) and
    // "t:" (listing with kinds)
    } else if recorded.starts_with("k:") || recorded.starts_with("K:") {
        link_dep(path)
    } else if recorded.starts_with("p:") {
        package_resolution_digest(path).map(|d| format!("p:{d}")).unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("g:") {
        stem_listing_digest(path).map(|d| format!("g:{d}")).unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("m:") {
        deps::stat_meta_digest(path).map(|d| format!("m:{d}")).unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("r:") {
        deps::realpath_digest(path).map(|d| format!("r:{d}")).unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("e:") {
        deps::typed_listing_digest(path).map(|d| format!("e:{d}")).unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("w:") {
        deps::tree_listing_digest(path).map(|d| format!("w:{d}")).unwrap_or_else(|| "missing".into())
    } else if let Some(rest) = recorded.strip_prefix("V:") {
        // V:<follow 0|1>:<field>:<digest>
        let mut it = rest.splitn(3, ':');
        let follow = it.next() == Some("1");
        let field = it.next().unwrap_or("");
        deps::stat_field_digest(path, field, follow)
            .map(|d| format!("V:{}:{field}:{d}", if follow { 1 } else { 0 }))
            .unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("u:") {
        deps::tree_listing_nofollow_digest(path).map(|d| format!("u:{d}")).unwrap_or_else(|| "missing".into())
    } else if recorded.starts_with("c:") {
        deps::copy_tree_digest(path).map(|d| format!("c:{d}")).unwrap_or_else(|| "missing".into())
    } else {
        "unknown".into()
    }
}

/// Fields of a package.json that module resolution reads (Node, Vite, bundlers): a package.json is a *resolution*
/// input through these only; code that reads or imports the file depends on its whole content (recorded apart).
pub const RESOLUTION_FIELDS: [&str; 11] = [
    "name",
    "type",
    "main",
    "module",
    "browser",
    "exports",
    "imports",
    "types",
    "typings",
    "jsnext:main",
    "react-native",
];

/// Digest of the resolution fields of a package.json (`None` when missing or not a JSON object: then "missing" or a
/// whole-content digest is what the caller records).
pub fn package_resolution_digest(path: &Path) -> Option<String> {
    let bytes = fs::read(path).ok()?;
    // raw text of each field: key order inside `exports` (condition order) is significant
    let obj: HashMap<String, Box<serde_json::value::RawValue>> = serde_json::from_slice(&bytes).ok()?;
    let mut buf = Vec::new();
    for k in RESOLUTION_FIELDS {
        push_part(&mut buf, k);
        match obj.get(k) {
            Some(v) => push_part(&mut buf, v.get()),
            None => push_part(&mut buf, "\u{0}absent"),
        }
    }
    Some(digest_bytes(&buf).short())
}

#[cfg(test)]
mod resolution_tests {
    use super::*;

    #[test]
    fn package_resolution_fields_only() {
        let d = tempfile::tempdir().unwrap();
        let p = d.path().join("package.json");
        fs::write(&p, r#"{"name":"a","version":"1.0.0","exports":{"import":"./a.mjs","require":"./a.cjs"}}"#).unwrap();
        let a = package_resolution_digest(&p).unwrap();
        fs::write(&p, r#"{"name":"a","version":"2.0.0","engines":{"node":">=26"},"exports":{"import":"./a.mjs","require":"./a.cjs"}}"#).unwrap();
        assert_eq!(package_resolution_digest(&p).unwrap(), a, "version and engines are not resolution fields");
        fs::write(&p, r#"{"name":"a","exports":{"require":"./a.cjs","import":"./a.mjs"}}"#).unwrap();
        assert_ne!(package_resolution_digest(&p).unwrap(), a, "condition order is significant");
        fs::write(&p, r#"{"name":"a","type":"module","exports":{"import":"./a.mjs","require":"./a.cjs"}}"#).unwrap();
        assert_ne!(package_resolution_digest(&p).unwrap(), a);
        fs::write(&p, "not json").unwrap();
        assert_eq!(package_resolution_digest(&p), None);
        assert_eq!(data_now(&p, "p:x"), "missing");
    }
}

/// Digest of the entries of `path`'s directory whose name is `path`'s file name or starts with it followed by a
/// dot (`src/m` -> `m`, `m.ts`, `m.mjs`, `m.d.ts`, ...): what module resolution can find for that stem. `None`
/// when the directory cannot be listed.
pub fn stem_listing_digest(path: &Path) -> Option<String> {
    let dir = path.parent()?;
    let stem = os_bytes(path.file_name()?);
    let mut dotted = stem.clone();
    dotted.push(b'.');
    let mut names: Vec<Vec<u8>> = Vec::new();
    for e in fs::read_dir(dir).ok()? {
        let e = e.ok()?;
        let n = os_bytes(&e.file_name());
        if n == stem || n.starts_with(&dotted) {
            names.push(n);
        }
    }
    names.sort();
    Some(digest_bytes(&names.join(&b'\0')).short())
}

/// Dependency string of a symbolic link's target text (`readlink`, `lstat`; Node capture): "k:<digest>", "K:<kind>" when the
/// path is not a link (its own kind, no link followed), "missing" when it does not exist. A non-link is not
/// recorded as "s:<kind>": that kind follows links, so a regular file replaced by a link to a file would not
/// change it (review r021 F1c).
pub fn link_dep(path: &Path) -> String {
    match fs::read_link(path) {
        Ok(t) => format!("k:{}", digest_bytes(&os_bytes(t.as_os_str())).short()),
        Err(_) => match fs::symlink_metadata(path) {
            Ok(m) => format!(
                "K:{}",
                if m.file_type().is_symlink() {
                    "link"
                } else if m.is_file() {
                    "file"
                } else if m.is_dir() {
                    "dir"
                } else {
                    "other"
                }
            ),
            Err(_) => "missing".into(),
        },
    }
}

#[cfg(all(test, unix))]
mod link_tests {
    use super::*;

    #[test]
    fn file_replaced_by_link_changes_link_dep() {
        let d = tempfile::tempdir().unwrap();
        fs::write(d.path().join("t"), "x").unwrap();
        let p = d.path().join("e");
        fs::write(&p, "x").unwrap();
        let a = link_dep(&p);
        assert_eq!(a, "K:file");
        assert_eq!(data_now(&p, &a), a);
        fs::remove_file(&p).unwrap();
        std::os::unix::fs::symlink("t", &p).unwrap();
        assert_ne!(data_now(&p, &a), a);
        assert!(data_now(&p, &a).starts_with("k:"));
    }
}

/// Digest of an environment variable's value ("-" when unset).
pub fn env_value_digest(value: Option<&str>) -> String {
    match value {
        None => "-".into(),
        Some(v) => digest_bytes(v.as_bytes()).short(),
    }
}

/// Variables left out of the whole-environment digest: `_` (the shell's last command path, which changes with the
/// way pytest is started) and the variables pytest-xdist sets per worker and per run. A test that reads one of them
/// by name still depends on its value (docs/PARALLEL-PROOF-DESIGN.md 2.5).
pub const ENV_ALL_EXCLUDED: [&str; 4] = ["_", "PYTEST_XDIST_TESTRUNUID", "PYTEST_XDIST_WORKER", "PYTEST_XDIST_WORKER_COUNT"];

/// Digest of a whole environment (the `*` dependency).
pub fn env_all_digest(env: &BTreeMap<String, String>) -> String {
    let mut buf = Vec::new();
    for (k, v) in env {
        if ENV_ALL_EXCLUDED.contains(&k.as_str()) {
            continue;
        }
        push_part(&mut buf, k);
        push_part(&mut buf, v);
    }
    digest_bytes(&buf).short()
}

impl Store {
    pub fn new() -> Store {
        Store { version: STORE_VERSION, ..Default::default() }
    }

    pub fn path_in(dir: &Path) -> PathBuf {
        dir.join(STORE_FILE)
    }

    /// Load the store of `dir`; an absent, unreadable or older-version store is empty.
    pub fn load(dir: &Path) -> Store {
        let mut s = fs::read(Self::path_in(dir))
            .ok()
            .and_then(|b| serde_json::from_slice::<Store>(&b).ok())
            .filter(|s| s.version == STORE_VERSION)
            .unwrap_or_else(Store::new);
        s.resolve_chunks();
        s.reindex();
        s
    }

    /// After a load: entries' chunk addresses to the chunks (one shared copy each); an entry whose chunk is missing
    /// (a torn file) is dropped.
    pub fn resolve_chunks(&mut self) {
        let table: HashMap<String, crate::datachunks::Chunk> = std::mem::take(&mut self.chunks).into_iter().collect();
        let mut bad = Vec::new();
        for (nid, e) in self.tests.iter_mut() {
            if !e.data.resolve_grouped(&table, &self.groups.0) || !e.env.resolve_grouped(&table, &self.groups.0) {
                bad.push(nid.clone());
            }
        }
        for nid in bad {
            self.tests.remove(&nid);
        }
        // the resolved chunks are the table's own `Arc`s: already one per distinct content (no second pass)
        self.interner = crate::datachunks::Interner::from_table(table);
        self.groups = crate::datachunks::Groups::default();
    }

    fn reindex(&mut self) {
        self.file_ix =
            self.files.iter().enumerate().map(|(i, f)| ((f.path.clone(), f.content.clone()), i as u32)).collect();
        self.set_ix = self.sets.iter().enumerate().map(|(i, s)| (s.clone(), i as u32)).collect();
    }

    /// Index of the facts of `path` at `content`, if known.
    pub fn file_index(&self, path: &str, content: &str) -> Option<u32> {
        self.file_ix.get(&(path.to_string(), content.to_string())).copied()
    }

    /// Add (or find) the facts of one file version; returns its index.
    pub fn add_file(&mut self, f: CodeFile) -> u32 {
        let k = (f.path.clone(), f.content.clone());
        if let Some(&i) = self.file_ix.get(&k) {
            return i;
        }
        let i = self.files.len() as u32;
        self.files.push(f);
        self.file_ix.insert(k, i);
        i
    }

    fn intern(&mut self, mut set: Vec<u32>) -> u32 {
        set.sort_unstable();
        set.dedup();
        if let Some(&i) = self.set_ix.get(&set) {
            return i;
        }
        let i = self.sets.len() as u32;
        self.sets.push(set.clone());
        self.set_ix.insert(set, i);
        i
    }

    /// Intern a set of file indices (sorted, deduplicated); returns its set id.
    pub fn intern_set(&mut self, set: Vec<u32>) -> u32 {
        self.intern(set)
    }

    pub fn set(&self, id: u32) -> &[u32] {
        self.sets.get(id as usize).map(|v| v.as_slice()).unwrap_or(&[])
    }

    /// Record (replace) the entry of `nodeid`; returns its key.
    pub fn record(&mut self, nodeid: &str, mut o: Observed) -> String {
        self.loose_needs.remove(nodeid);
        o.env.sort();
        o.env.dedup();
        o.data.sort();
        o.data.dedup();
        o.units.sort_unstable();
        o.units.dedup();
        let content = self.intern(o.content);
        let skeleton = self.intern(o.skeleton);
        let hooks = self.intern(o.hooks);
        let mut e = Entry {
            outcome: o.outcome,
            report: o.report,
            fingerprint: o.fingerprint,
            duration: o.duration,
            run: o.run,
            key: String::new(),
            config: o.config,
            runtime: o.runtime,
            epoch: o.epoch,
            env: o.env.into_iter().map(|(k, v)| (Str::from(k), Str::from(v))).collect(),
            data: o.data.into(),
            content,
            skeleton,
            hooks,
            units: o.units.into_iter().flat_map(|(f, u)| [f, u]).collect(),
            fixtures: {
                let mut f = o.fixtures;
                f.sort();
                f.dedup();
                f
            },
            placement: String::new(),
            serial_fp: None,
            serial_noise: false,
            preds: String::new(),
            needs: o.needs,
            startup: o.startup,
        };
        e.key = self.key_of(nodeid, &e);
        let k = e.key.clone();
        e.data.share(&mut self.interner);
        e.env.share(&mut self.interner);
        self.tests.insert(nodeid.to_string(), e);
        k
    }

    pub fn remove(&mut self, nodeid: &str) -> bool {
        self.tests.remove(nodeid).is_some()
    }

    /// Remove the entry of a test that ran and is not stored, keeping its needs (`loose_needs`).
    pub fn remove_keeping_needs(&mut self, nodeid: &str, needs: Option<Vec<String>>) {
        self.tests.remove(nodeid);
        self.loose_needs.insert(nodeid.to_string(), needs);
    }

    /// Review R-050 P2: the earlier tests a test may consume in-process state from: its entry's needs, else the
    /// needs it had when it last ran without an entry, else (never ran) every earlier test (`None`).
    pub fn needs_of(&self, nodeid: &str) -> Option<Vec<String>> {
        match self.tests.get(nodeid) {
            Some(e) => e.needs.clone(),
            None => self.loose_needs.get(nodeid).cloned().unwrap_or(None),
        }
    }

    /// The receipt digest of an entry: every recorded input at the level it is
    /// compared (skeleton, unit and hook digests, not raw file bytes, so a
    /// reformatted but equivalent file keeps the key).
    pub fn key_of(&self, nodeid: &str, e: &Entry) -> String {
        self.key_of_with(nodeid, e, &mut FxMap::default())
    }

    /// The bytes of one (content | skeleton | hooks) part of a key: the set's sorted (path, digest) pairs.
    fn key_part(&self, tag: &str, id: u32) -> Vec<u8> {
        let mut b = Vec::new();
        let file = |i: u32| self.files.get(i as usize);
        let mut parts: Vec<(&str, &str)> = self
            .set(id)
            .iter()
            .filter_map(|&i| file(i))
            .map(|f| {
                (
                    f.path.as_str(),
                    match tag {
                        "|content" => f.content.as_str(),
                        "|skeleton" => f.skeleton.as_str(),
                        _ => f.hooks.as_str(),
                    },
                )
            })
            .collect();
        parts.sort();
        for (p, d) in parts {
            push_part(&mut b, p);
            push_part(&mut b, d);
        }
        b
    }

    /// `key_of` with the set parts memoised in `parts` (they are shared by many entries of one session).
    pub fn key_of_with(&self, nodeid: &str, e: &Entry, parts_memo: &mut FxMap<(u8, u32), Vec<u8>>) -> String {
        let mut b = Vec::new();
        push_part(&mut b, "detpy-proof-1");
        push_part(&mut b, nodeid);
        push_part(&mut b, &e.config);
        push_part(&mut b, &e.runtime);
        push_part(&mut b, &e.epoch.map(|x| x.to_string()).unwrap_or_default());
        for (k, v) in &e.env {
            push_part(&mut b, k);
            push_part(&mut b, v);
        }
        push_part(&mut b, "|data");
        for (k, v) in &e.data {
            push_part(&mut b, k);
            push_part(&mut b, v);
        }
        let file = |i: u32| self.files.get(i as usize);
        for (t, (tag, id)) in [("|content", e.content), ("|skeleton", e.skeleton), ("|hooks", e.hooks)].into_iter().enumerate() {
            push_part(&mut b, tag);
            let part = parts_memo.entry((t as u8, id)).or_insert_with(|| self.key_part(tag, id));
            b.extend_from_slice(part);
        }
        push_part(&mut b, "|units");
        let mut units: Vec<(&str, &str, &str)> = e
            .units
            .chunks(2)
            .filter_map(|c| {
                let f = file(c[0])?;
                let u = f.units.get(c[1] as usize)?;
                Some((f.path.as_str(), u.q.as_str(), u.d.as_str()))
            })
            .collect();
        units.sort();
        for (p, q, d) in units {
            push_part(&mut b, p);
            push_part(&mut b, q);
            push_part(&mut b, d);
        }
        if !e.startup.is_empty() {
            // only when start-up processes ran: the keys of the other entries stay as they were
            push_part(&mut b, "|startup");
            push_part(&mut b, &e.startup);
        }
        digest_bytes(&b).short()
    }

    /// Drop facts and sets no entry refers to; remap indices.
    pub fn compact(&mut self) {
        let mut used_sets = vec![false; self.sets.len()];
        let mut used_files = vec![false; self.files.len()];
        for e in self.tests.values() {
            for id in [e.content, e.skeleton, e.hooks] {
                if let Some(u) = used_sets.get_mut(id as usize) {
                    *u = true;
                }
            }
            for c in e.units.chunks(2) {
                if let Some(u) = used_files.get_mut(c[0] as usize) {
                    *u = true;
                }
            }
        }
        for (i, s) in self.sets.iter().enumerate() {
            if used_sets[i] {
                for &f in s {
                    if let Some(u) = used_files.get_mut(f as usize) {
                        *u = true;
                    }
                }
            }
        }
        let mut fmap = vec![u32::MAX; self.files.len()];
        let mut files = Vec::new();
        for (i, f) in self.files.drain(..).enumerate() {
            if used_files[i] {
                fmap[i] = files.len() as u32;
                files.push(f);
            }
        }
        let mut smap = vec![u32::MAX; self.sets.len()];
        let mut sets = Vec::new();
        for (i, s) in self.sets.drain(..).enumerate() {
            if used_sets[i] {
                smap[i] = sets.len() as u32;
                sets.push(s.into_iter().map(|f| fmap[f as usize]).collect());
            }
        }
        for e in self.tests.values_mut() {
            e.content = smap[e.content as usize];
            e.skeleton = smap[e.skeleton as usize];
            e.hooks = smap[e.hooks as usize];
            for c in e.units.chunks_mut(2) {
                c[0] = fmap[c[0] as usize];
            }
        }
        self.files = files;
        self.sets = sets;
        self.reindex();
    }

    /// Copy the entries of `touched` (or their removal) into `disk`, remapping
    /// file and set indices; merge the written paths.
    pub fn merge_into(&self, disk: &mut Store, touched: &BTreeSet<String>) {
        // file index here -> file index on disk, each file looked up (and copied) once
        let mut fmap: Vec<Option<u32>> = vec![None; self.files.len()];
        let mut remap_file = |i: u32, disk: &mut Store| -> u32 {
            match fmap.get_mut(i as usize) {
                Some(Some(j)) => *j,
                Some(slot) => {
                    let j = disk.add_file(self.files[i as usize].clone());
                    *slot = Some(j);
                    j
                }
                None => u32::MAX,
            }
        };
        let mut smap: BTreeMap<u32, u32> = BTreeMap::new();
        for nid in touched {
            match self.loose_needs.get(nid) {
                Some(n) if !self.tests.contains_key(nid) => {
                    disk.loose_needs.insert(nid.clone(), n.clone());
                }
                _ => {
                    disk.loose_needs.remove(nid);
                }
            }
            match self.tests.get(nid) {
                None => {
                    disk.tests.remove(nid);
                }
                Some(e) => {
                    let mut e = e.clone();
                    if e.placement.is_empty() {
                        // a serial result: serial noise when the stored serial result of the same key has another
                        // fingerprint (or had noise already)
                        if let Some(d) = disk.tests.get(nid) {
                            if d.key == e.key && (d.serial_noise || (d.placement.is_empty() && d.fingerprint != e.fingerprint)
                                || (d.placement == PLACEMENT_PROVEN && d.serial_fp.as_deref() != Some(e.fingerprint.as_str())))
                            {
                                e.serial_noise = true;
                            }
                        }
                    }
                    for id in [&mut e.content, &mut e.skeleton, &mut e.hooks] {
                        if let Some(&j) = smap.get(id) {
                            *id = j;
                            continue;
                        }
                        let set: Vec<u32> = self.set(*id).iter().map(|&f| remap_file(f, disk)).collect();
                        let j = disk.intern(set);
                        smap.insert(*id, j);
                        *id = j;
                    }
                    for c in e.units.chunks_mut(2) {
                        c[0] = remap_file(c[0], disk);
                    }
                    e.data.share(&mut disk.interner);
                    e.env.share(&mut disk.interner);
                    disk.tests.insert(nid.clone(), e);
                }
            }
        }
        for (p, w) in &self.written {
            disk.written.entry(p.clone()).or_default().extend(w.iter().cloned());
        }
        disk.edges.extend(self.edges.iter().cloned());
    }

    /// Note that `reader` read a path writer context `writer` wrote (a together edge when the writer is a test).
    pub fn add_edge(&mut self, writer: &str, reader: &str) {
        if let Some(x) = writer.strip_prefix("t|") {
            if x != reader {
                self.edges.insert((x.to_string(), reader.to_string()));
            }
        }
    }

    /// Merge this session's changes (`touched` entries, written paths) into the
    /// store on disk under a lock, so that concurrent sessions (one process per
    /// test file, pytest-xdist workers) sharing a directory lose nothing.
    pub fn save_merged(&self, dir: &Path, touched: &BTreeSet<String>) -> io::Result<()> {
        fs::create_dir_all(dir)?;
        let _lock = DirLock::acquire(dir)?;
        let mut disk = Store::load(dir);
        self.merge_into(&mut disk, touched);
        disk.save(dir)
    }

    /// Compact and write atomically to `dir`.
    pub fn save(&mut self, dir: &Path) -> io::Result<()> {
        self.compact();
        self.written.retain(|k, _| persist_written(k));
        fs::create_dir_all(dir)?;
        let path = Self::path_in(dir);
        let tmp = path.with_extension(format!("tmp{}", std::process::id()));
        // each chunk once, entries by address (py-cache item 4)
        let bytes = crate::datachunks::by_address(|| {
            let mut chunks = BTreeMap::new();
            for e in self.tests.values() {
                for c in e.data.chunks().iter().chain(e.env.chunks()) {
                    chunks.entry(crate::datachunks::address_of(c)).or_insert_with(|| c.clone());
                }
            }
            self.chunks = chunks;
            serde_json::to_vec(&*self)
        });
        self.chunks.clear();
        fs::write(&tmp, bytes.map_err(io::Error::other)?)?;
        fs::rename(tmp, path)
    }
}

// -------------------------------------------------------------------------------------------------------------
// Parallel sessions (pytest-xdist under --det): workers record shards, the controller merges them once.

pub const SHARD_FORMAT: &str = "detpy-cache-shard";
pub const SHARD_VERSION: u32 = 1;

/// What one worker recorded: its entries (a store holding only the tests it touched), the touched ids (an id
/// touched but absent is a removal), the wider-scoped fixture contexts of each test that ran, and every path key
/// code of the worker wrote with its writer contexts.
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Shard {
    pub format: String,
    pub version: u32,
    pub worker: String,
    pub store: Store,
    pub touched: Vec<String>,
    #[serde(default)]
    pub fixtures: BTreeMap<String, Vec<String>>,
    #[serde(default)]
    pub written: BTreeMap<String, Vec<String>>,
    /// Per test that ran: the path keys it read (`record::Outcome::reads`).
    #[serde(default)]
    pub reads: BTreeMap<String, Vec<String>>,
}

impl Shard {
    pub fn load(path: &Path) -> io::Result<Shard> {
        let mut s: Shard = serde_json::from_slice(&fs::read(path)?).map_err(io::Error::other)?;
        if s.format != SHARD_FORMAT || s.version != SHARD_VERSION {
            return Err(io::Error::other(format!("not a detpy cache shard: {}", path.display())));
        }
        s.store.resolve_chunks();
        Ok(s)
    }

    /// Fold another shard of the same session into this one (py-cache: a process that forks one child per test file
    /// keeps one shard, not one per child: each child's shard repeated the facts of the files every test carries,
    /// 648 shards and 1.4 GB on esphome). The cross-worker rule loses nothing: writers are compared by context name
    /// over the union of every shard's writers (`writer_union`), not by shard.
    pub fn absorb(&mut self, other: Shard) {
        let touched: BTreeSet<String> = other.touched.iter().cloned().collect();
        other.store.merge_into(&mut self.store, &touched);
        for (k, v) in other.store.written {
            self.store.written.entry(k).or_default().extend(v);
        }
        for t in other.touched {
            if !self.touched.contains(&t) {
                self.touched.push(t);
            }
        }
        self.fixtures.extend(other.fixtures);
        for (k, v) in other.written {
            let e = self.written.entry(k).or_default();
            for w in v {
                if !e.contains(&w) {
                    e.push(w);
                }
            }
        }
        self.reads.extend(other.reads);
    }

    /// Written like a store: each data chunk once, entries by address (py-cache item 4: on esphome a worker's 220
    /// entries carried ~4,400 pairs each, written in full; the four shards reached 1.7 GB and the controller, reading
    /// them at the end of the session, ran a 16 GB runner out of memory).
    pub fn save(&mut self, path: &Path) -> io::Result<()> {
        if let Some(d) = path.parent() {
            fs::create_dir_all(d)?;
        }
        let tmp = path.with_extension(format!("tmp{}", std::process::id()));
        let bytes = crate::datachunks::by_address(|| {
            let mut chunks = BTreeMap::new();
            for e in self.store.tests.values() {
                for c in e.data.chunks().iter().chain(e.env.chunks()) {
                    chunks.entry(crate::datachunks::address_of(c)).or_insert_with(|| c.clone());
                }
            }
            self.store.chunks = chunks;
            serde_json::to_vec(&*self)
        });
        self.store.chunks.clear();
        fs::write(&tmp, bytes.map_err(io::Error::other)?)?;
        fs::rename(tmp, path)
    }
}

fn parent_key(key: &str) -> Option<&str> {
    match key.rfind('/') {
        Some(0) => Some("/"),
        Some(i) => Some(&key[..i]),
        // a top-level path of the project: its parent is the root, keyed "." (the capture's key of the root)
        None if !key.is_empty() && key != "." && !key.starts_with('\u{1}') => Some("."),
        None => None,
    }
}

/// A writer context that is not the test's own code: another test, or a wider-scoped fixture the test does not use.
/// Startup, between-tests, import-time and collection contexts run in every worker (every worker imports and
/// collects the whole suite): the worker's own rule already covers them.
fn foreign(w: &str, own: &str, fixtures: &[String]) -> bool {
    (w.starts_with("t|") && w != own) || (w.starts_with("f|") && !fixtures.iter().any(|f| f == w))
}

/// The cross-worker write rule: the first input of a test (path key, writer) that a foreign context of the session
/// wrote, in any worker. `written`: path key -> writer contexts of every worker; `dirs`: parent key -> writer
/// contexts of the paths written in it (a listing whose directory another test wrote into). Same rule as a serial
/// session's (`record::record_session`: "reads a file another test or fixture wrote"), extended across processes;
/// it does not depend on which worker ran first.
pub fn foreign_write(
    nodeid: &str,
    fixtures: &[String],
    data: &crate::datachunks::Data,
    written: &BTreeMap<String, BTreeSet<String>>,
    dirs: &BTreeMap<String, BTreeSet<String>>,
) -> Option<(String, String)> {
    let own = format!("t|{nodeid}");
    for (key, dep) in data {
        if let Some(ws) = written.get(&**key) {
            if let Some(w) = ws.iter().find(|w| foreign(w, &own, fixtures)) {
                return Some((key.to_string(), w.clone()));
            }
        }
        if dep.starts_with("d:") {
            if let Some(ws) = dirs.get(&**key) {
                if let Some(w) = ws.iter().find(|w| foreign(w, &own, fixtures)) {
                    return Some((key.to_string(), w.clone()));
                }
            }
        }
    }
    None
}

/// Whether a path key a session wrote is kept in the store for later sessions ([`Store::written`]): a path in the
/// repository always; a path outside it (absolute key) while it exists. Review R-023 F2: a file outside the
/// repository that one test writes and another reads survives the session, and a later session in which the writer is
/// reused (it does not run, so it writes nothing) must still know who wrote it; temporary files that are gone again
/// are not kept (their names are fresh in every session).
pub fn persist_written(key: &str) -> bool {
    !key.starts_with('/') || fs::symlink_metadata(key).is_ok()
}

/// A writer context that is not a reused result's own code (review R-023 F2): another test (with `rank`, only one
/// that comes before it in the serial order; a test the order does not know counts), or a wider-scoped fixture the
/// test did not use when it was recorded. Startup, between-tests, import-time and collection contexts run in every
/// session alike: not foreign.
pub fn foreign_to_entry(w: &str, nodeid: &str, e: &Entry, rank: Option<&HashMap<String, usize>>) -> bool {
    if let Some(x) = w.strip_prefix("t|") {
        if x == nodeid {
            return false;
        }
        match rank {
            None => true,
            Some(r) => match (r.get(x), r.get(nodeid)) {
                (Some(a), Some(b)) => a < b,
                _ => true,
            },
        }
    } else if w.starts_with("f|") {
        !e.fixtures.iter().any(|f| f == w)
    } else {
        false
    }
}

/// The reused results of a parallel session whose input a test of the same session that comes before them in the
/// serial order (or a fixture they did not use) wrote: `(nodeid, path key, writer)`, in `order`. The controller
/// decided them before any worker ran; a serial session would have run the writer first, so their recorded result is
/// not the serial result. The controller runs them again (review R-023 F2).
/// The F2 first-discovery check (parallel-proof round 3): tests that ran this session and read a path that a test on
/// another worker wrote, with no wait between the two in this run's plan (no data edge yet: the first session that
/// sees the pair). Their verdict is the result of a race between two processes. Returns `[(reader, path key,
/// [the writers of that path that come before the reader in the serial order], [the writers on another worker that
/// come after it])]`. When no cross-worker writer comes after the reader, the controller runs it again in one fresh
/// worker after those writers, in the serial order (it then reads what the serial order gives it, writers that
/// overwrite the file); otherwise the file already holds a later write and no rerun reproduces the serial view: the
/// verdict is reported as unsettled.
pub fn racy_readers(
    shards: &[Shard],
    order: &[String],
    assign: &HashMap<String, String>,
    waits: &BTreeMap<String, Vec<String>>,
) -> Vec<(String, String, Vec<String>, Vec<String>)> {
    let (written, dirs) = writer_union(shards);
    let rank: HashMap<&str, usize> = order.iter().enumerate().map(|(i, n)| (n.as_str(), i)).collect();
    let waited = |a: &str, b: &str| {
        waits.get(a).is_some_and(|v| v.iter().any(|x| x == b)) || waits.get(b).is_some_and(|v| v.iter().any(|x| x == a))
    };
    let mut out = Vec::new();
    for s in shards {
        for (r, keys) in &s.reads {
            let Some(&pr) = rank.get(r.as_str()) else { continue };
            let wr = assign.get(r);
            for k in keys {
                let ws = written.get(k.as_str()).into_iter().chain(dirs.get(k.as_str())).flatten();
                let mut cross = false;
                let mut later: BTreeSet<&str> = BTreeSet::new();
                let mut before: BTreeSet<&str> = BTreeSet::new();
                for w in ws {
                    let Some(t) = w.strip_prefix("t|") else { continue };
                    if t == r {
                        continue;
                    }
                    if assign.get(t) == wr || waited(t, r) {
                        continue;
                    }
                    cross = true;
                    if rank.get(t).is_some_and(|&pw| pw < pr) {
                        before.insert(t);
                    } else {
                        later.insert(t);
                    }
                }
                if cross {
                    let mut b: Vec<String> = before.into_iter().map(|x| x.to_string()).collect();
                    b.sort_by_key(|x| rank.get(x.as_str()).copied().unwrap_or(usize::MAX));
                    out.push((r.clone(), k.clone(), b, later.into_iter().map(|x| x.to_string()).collect()));
                    break;
                }
            }
        }
    }
    out.sort_by_key(|(r, _, _, _)| rank.get(r.as_str()).copied().unwrap_or(usize::MAX));
    out
}

pub fn hits_with_written_inputs(
    store: &Store,
    hits: &[String],
    order: &[String],
    written: &BTreeMap<String, BTreeSet<String>>,
    dirs: &BTreeMap<String, BTreeSet<String>>,
) -> Vec<(String, String, String)> {
    let rank: HashMap<String, usize> = order.iter().enumerate().map(|(i, n)| (n.clone(), i)).collect();
    let hit_set: BTreeSet<&str> = hits.iter().map(|s| s.as_str()).collect();
    let mut out = Vec::new();
    for nid in order.iter().filter(|n| hit_set.contains(n.as_str())) {
        let Some(e) = store.tests.get(nid) else { continue };
        let found = e.data.iter().find_map(|(key, dep)| {
            let mut ws: Vec<&String> = written.get(&**key).map(|w| w.iter().collect()).unwrap_or_default();
            if dep.starts_with("d:") {
                ws.extend(dirs.get(&**key).into_iter().flatten());
            }
            ws.into_iter().find(|w| foreign_to_entry(w, nid, e, Some(&rank))).map(|w| (key.to_string(), w.clone()))
        });
        if let Some((k, w)) = found {
            out.push((nid.clone(), k, w));
        }
    }
    out
}

/// What [`merge_shards`] did.
#[derive(Clone, Debug, Default, PartialEq, Serialize)]
pub struct ShardMerge {
    pub merged: usize,
    /// (nodeid, reason) of entries the cross-worker rule dropped.
    pub dropped: Vec<(String, String)>,
    /// (nodeid, path key) of results reused in this session whose inputs the session wrote: dropped from the store.
    pub stale: Vec<(String, String)>,
    /// Together edges noted by this merge (writer test, reader test).
    pub edges: usize,
    /// P5: parallel entries proven equal to the serial result, entries that diverged from it (not stored: the
    /// serial entry stays), and entries with no stable serial fingerprint under their key.
    pub proven: usize,
    pub diverged: Vec<String>,
    pub unproven: usize,
}

/// The writer union of a session's shards: path key -> contexts, and parent key -> contexts.
pub fn writer_union(shards: &[Shard]) -> (BTreeMap<String, BTreeSet<String>>, BTreeMap<String, BTreeSet<String>>) {
    let mut written: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    let mut dirs: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for s in shards {
        for (k, ws) in &s.written {
            written.entry(k.clone()).or_default().extend(ws.iter().cloned());
            if let Some(p) = parent_key(k) {
                dirs.entry(p.to_string()).or_default().extend(ws.iter().cloned());
            }
        }
    }
    (written, dirs)
}

/// Apply the cross-worker rule to the shards (in place: a dropped entry stays touched, so it is removed from the
/// store), then merge them into the store of `dir` under the directory lock, once. `hits`: results the controller
/// reused in this session; one whose input any code of the session wrote is dropped from the store (as a serial
/// session drops it).
pub fn merge_shards(dir: &Path, shards: &mut [Shard], hits: &[String]) -> io::Result<ShardMerge> {
    merge_shards_with(dir, shards, hits, &[])
}

/// [`merge_shards`] plus data edges the controller found itself (the racy readers of the session, whatever their
/// outcome: parallel-proof round 3).
pub fn merge_shards_with(dir: &Path, shards: &mut [Shard], hits: &[String], extra_edges: &[(String, String)]) -> io::Result<ShardMerge> {
    shards.sort_by(|a, b| a.worker.cmp(&b.worker));
    let (written, dirs) = writer_union(shards);
    let mut out = ShardMerge::default();
    let mut edges: BTreeSet<(String, String)> = extra_edges.iter().cloned().collect();
    for s in shards.iter_mut() {
        let mut drop = Vec::new();
        for (nid, e) in &s.store.tests {
            let fx = s.fixtures.get(nid).map(|v| v.as_slice()).unwrap_or(&[]);
            if let Some((key, w)) = foreign_write(nid, fx, &e.data, &written, &dirs) {
                drop.push((nid.clone(), format!("reads a file another test or fixture wrote in another worker: {key} ({w})")));
                for ws in written.get(&*key).into_iter().chain(dirs.get(&*key)) {
                    edges.extend(ws.iter().filter_map(|x| x.strip_prefix("t|")).filter(|x| *x != nid).map(|x| (x.to_string(), nid.clone())));
                }
            }
        }
        for (nid, why) in drop {
            s.store.tests.remove(&nid);
            out.dropped.push((nid, why));
        }
        out.merged += s.store.tests.len();
    }
    fs::create_dir_all(dir)?;
    let _lock = DirLock::acquire(dir)?;
    let mut disk = Store::load(dir);
    // P5: each parallel entry against the stored one of the same test (before anything of this session is merged)
    for s in shards.iter_mut() {
        let mut diverged = Vec::new();
        for (nid, e) in s.store.tests.iter_mut() {
            match prove(e, disk.tests.get(nid)) {
                Proof::Proven => {
                    let sf = disk.tests[nid].serial_fingerprint().map(|x| x.to_string());
                    e.placement = PLACEMENT_PROVEN.to_string();
                    e.serial_fp = sf;
                    out.proven += 1;
                }
                Proof::Diverged => diverged.push(nid.clone()),
                Proof::Unproven => out.unproven += 1,
            }
        }
        for nid in diverged {
            // not stored from the parallel run: the serial entry stays (and is not touched)
            s.store.tests.remove(&nid);
            s.touched.retain(|t| *t != nid);
            out.diverged.push(nid);
        }
    }
    for s in shards.iter() {
        let touched: BTreeSet<String> = s.touched.iter().cloned().collect();
        s.store.merge_into(&mut disk, &touched);
    }
    for nid in hits {
        let Some(e) = disk.tests.get(nid) else { continue };
        let own = format!("t|{nid}");
        let stale = e.data.iter().find_map(|(k, _)| {
            written
                .get(&**k)
                .filter(|w| !w.iter().all(|x| *x == own || e.fixtures.iter().any(|f| f == x)))
                .map(|_| k.to_string())
        });
        if let Some(k) = stale {
            for w in written.get(&k).into_iter().flatten() {
                if let Some(x) = w.strip_prefix("t|") {
                    if x != nid {
                        edges.insert((x.to_string(), nid.clone()));
                    }
                }
            }
            disk.tests.remove(nid);
            out.stale.push((nid.clone(), k));
        }
    }
    out.edges = edges.len();
    disk.edges.extend(edges);
    disk.save(dir)?;
    Ok(out)
}

struct DirLock(PathBuf);

impl DirLock {
    fn acquire(dir: &Path) -> io::Result<DirLock> {
        let path = dir.join(".lock");
        let start = std::time::Instant::now();
        loop {
            match fs::OpenOptions::new().write(true).create_new(true).open(&path) {
                Ok(_) => return Ok(DirLock(path)),
                Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {
                    let stale = fs::metadata(&path)
                        .and_then(|m| m.modified())
                        .ok()
                        .and_then(|t| t.elapsed().ok())
                        .map(|age| age.as_secs() > 300)
                        .unwrap_or(false);
                    if stale {
                        let _ = fs::remove_file(&path);
                        continue;
                    }
                    if start.elapsed().as_secs() > 600 {
                        return Err(io::Error::new(io::ErrorKind::TimedOut, "cache directory lock"));
                    }
                    std::thread::sleep(std::time::Duration::from_millis(20));
                }
                Err(e) => return Err(e),
            }
        }
    }
}

impl Drop for DirLock {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

/// The state of the current session that recorded inputs are compared with.
#[derive(Clone, Debug, Default)]
pub struct Current {
    pub root: PathBuf,
    pub config: String,
    pub runtime: String,
    pub epoch: i64,
    pub env: BTreeMap<String, String>,
    /// Digest of what this session's start-up processes gave back (empty: none).
    pub startup: String,
}

/// Why a test cannot reuse its result.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Miss {
    pub kind: &'static str,
    pub detail: String,
}

/// What was checked for a reused result.
#[derive(Clone, Debug, PartialEq, Default, Serialize)]
pub struct Receipt {
    pub key: String,
    pub run: String,
    pub outcome: String,
    pub fingerprint: String,
    pub duration: f64,
    pub config: String,
    pub runtime: String,
    pub epoch: Option<i64>,
    pub n_units: usize,
    pub n_skeleton: usize,
    pub n_hooks: usize,
    pub n_content: usize,
    pub n_data: usize,
    pub n_env: usize,
    /// Code files whose bytes changed but whose units and skeleton used by the test did not.
    pub n_changed_files_proven: usize,
}

/// FxHash (rustc's hasher) for the checker's memo tables: string keys looked up for every dependency of every
/// entry; SipHash was ~10 % of a warm session's check (MEASURED, py-spy --native). Keys are not adversarial.
#[derive(Default, Clone, Copy)]
pub struct FxHasher(u64);

impl std::hash::Hasher for FxHasher {
    fn finish(&self) -> u64 {
        self.0
    }
    fn write(&mut self, bytes: &[u8]) {
        const K: u64 = 0x51_7c_c1_b7_27_22_0a_95;
        let mut h = self.0;
        let mut chunks = bytes.chunks_exact(8);
        for c in &mut chunks {
            h = (h.rotate_left(5) ^ u64::from_le_bytes(c.try_into().unwrap())).wrapping_mul(K);
        }
        for &b in chunks.remainder() {
            h = (h.rotate_left(5) ^ b as u64).wrapping_mul(K);
        }
        self.0 = h;
    }
    fn write_u8(&mut self, i: u8) {
        self.0 = (self.0.rotate_left(5) ^ i as u64).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
    }
    fn write_u32(&mut self, i: u32) {
        self.0 = (self.0.rotate_left(5) ^ i as u64).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
    }
    fn write_u64(&mut self, i: u64) {
        self.0 = (self.0.rotate_left(5) ^ i).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
    }
    fn write_usize(&mut self, i: usize) {
        self.write_u64(i as u64);
    }
}

pub type FxMap<K, V> = HashMap<K, V, std::hash::BuildHasherDefault<FxHasher>>;

#[derive(Default)]
pub struct Checker {
    pub cur: Current,
    content_now: FxMap<String, Option<String>>,
    data_now: FxMap<char, FxMap<String, String>>,
    /// Outcome of checking each (content | skeleton | hooks, set id): the same for every entry of the session
    /// (Ok: the files proven unchanged in their used parts).
    set_checks: FxMap<(u8, u32), Result<Vec<String>, Miss>>,
    /// Digests of the current environment: the whole of it, and per variable (the same for every test).
    env_all_now: Option<String>,
    env_now: FxMap<String, String>,
    /// Key bytes of each (content | skeleton | hooks, set id) part (sets are shared by many tests).
    key_parts: FxMap<(u8, u32), Vec<u8>>,
    /// Facts of the current version of code files whose content changed.
    pub fresh: HashMap<String, CodeFile>,
    /// Parallel session (the controller of `-n`, or one worker's list replayed with `--det-plan-worker`): a result
    /// recorded by a worker of a parallel session ([`PLACEMENT_PARALLEL`]) may be reused. A serial session does not
    /// reuse one (docs/PARALLEL-PROOF-DESIGN.md 2.5, review R-023 F1).
    pub parallel: bool,
    /// The controller of `-n`: the worker a test runs on is decided by the plan, after the reuse decision. A
    /// recorded `PYTEST_XDIST_WORKER` is not compared here: it is kept in [`Checker::worker_reads`] and compared with
    /// the test's worker in this run's plan by [`Checker::worker_check`] (review R-023 F3).
    pub defer_worker: bool,
    /// nodeid -> recorded digest of `PYTEST_XDIST_WORKER`, for the reusable results that read it (`defer_worker`).
    pub worker_reads: HashMap<String, String>,
    /// Data chunks already proven unchanged this session, by allocation (entries share chunks: esphome's store
    /// references 4.6 M, 3,420 distinct; checking every pair of every entry took the controller 13.5 s). The
    /// `Arc` is kept, so an allocation is never reused by another chunk while it is here.
    ok_chunks: HashMap<usize, crate::datachunks::Chunk>,
    /// Per (file index, unit index) of the store: the unit is the current one (its file unchanged, or the unit's
    /// digest still in the current facts). An entry lists ~900 units on esphome, mostly the same for every test.
    unit_ok: FxMap<(u32, u32), u8>,
}

/// Outcomes whose results may be reused: never a failure.
pub fn reusable_outcome(outcome: &str) -> bool {
    matches!(outcome, "passed" | "skipped" | "xfailed")
}

impl Checker {
    pub fn new(cur: Current) -> Self {
        Checker {
            cur,
            content_now: FxMap::default(),
            data_now: FxMap::default(),
            env_all_now: None,
            set_checks: FxMap::default(),
            env_now: FxMap::default(),
            key_parts: FxMap::default(),
            fresh: HashMap::new(),
            parallel: false,
            defer_worker: false,
            worker_reads: HashMap::new(),
            ok_chunks: HashMap::new(),
            unit_ok: FxMap::default(),
        }
    }

    /// The reusable results whose recorded `PYTEST_XDIST_WORKER` differs from the worker `assign` gives them in this
    /// run's plan (or that have no worker there): `(nodeid, reason)`, in `nodeids` order. Their result depends on
    /// the worker they run on, and this run places them elsewhere.
    pub fn worker_check(&self, nodeids: &[String], assign: &HashMap<String, String>) -> Vec<(String, String)> {
        let mut out = Vec::new();
        for nid in nodeids {
            let Some(rec) = self.worker_reads.get(nid) else { continue };
            let now = assign.get(nid).map(|w| env_value_digest(Some(w)));
            if now.as_deref() != Some(rec.as_str()) {
                let w = assign.get(nid).map(|w| w.as_str()).unwrap_or("none");
                out.push((
                    nid.clone(),
                    format!("env: environment variable PYTEST_XDIST_WORKER (this run's plan places the test on {w})"),
                ));
            }
        }
        out
    }

    /// Current content digest of a code file (memoised for the session).
    pub fn content(&mut self, rel: &str) -> Option<String> {
        if let Some(d) = self.content_now.get(rel) {
            return d.clone();
        }
        let d = file_digest(&self.cur.root.join(rel));
        self.content_now.insert(rel.to_string(), d.clone());
        d
    }

    /// Paths of known code files whose content changed and still exist: the
    /// producer must supply their current facts with [`Checker::set_fresh`].
    pub fn changed_code_files(&mut self, store: &Store) -> Vec<(String, String)> {
        let mut seen = std::collections::BTreeMap::new();
        let mut paths: Vec<String> = store.files.iter().map(|f| f.path.clone()).collect();
        paths.sort();
        paths.dedup();
        for p in paths {
            if let Some(d) = self.content(&p) {
                let known = store.file_index(&p, &d).is_some();
                if !known {
                    seen.insert(p, d);
                }
            }
        }
        seen.into_iter().collect()
    }

    pub fn set_fresh(&mut self, f: CodeFile) {
        self.fresh.insert(f.path.clone(), f);
    }

    /// Facts of the current version of `rel`: from the store when the content
    /// is known, else from [`Checker::fresh`].
    fn now_facts<'s>(&'s mut self, store: &'s Store, rel: &str) -> Option<&'s CodeFile> {
        let d = self.content(rel)?;
        if let Some(i) = store.file_index(rel, &d) {
            return store.files.get(i as usize);
        }
        self.fresh.get(rel).filter(|f| f.content == d)
    }

    /// The state of a data dependency as this session's code saw it before creating the path itself (an exclusive
    /// create that found it missing, before the reuse decision): recorded dependencies on `path` are compared with
    /// `dep` instead of the file the session then created (review R-009b R2).
    pub fn observed(&mut self, path: &str, dep: &str) {
        let kind = if dep == "missing" { 'f' } else { dep.chars().next().unwrap_or('?') };
        self.data_now.entry(kind).or_default().insert(path.to_string(), dep.to_string());
    }

    fn data(&mut self, path: &str, recorded: &str) -> &str {
        if let Some((mode, real)) = probe_parts(path) {
            // probes are memoised under their own key (its prefix names the mode)
            let m = self.data_now.entry(PROBE).or_default();
            if !m.contains_key(path) {
                let v = probe_now(&self.cur.root.join(real), mode);
                m.insert(path.to_string(), v);
            }
            return &m[path];
        }
        let kind = recorded.chars().next().unwrap_or('?');
        let kind = if recorded == "missing" { 'f' } else { kind };
        if kind == 'V' {
            // one stat field (Node capture): several fields of one path are memoised apart ("V:<follow>:<field>")
            let mk = format!("{path}\0{}", recorded.rsplitn(2, ':').nth(1).unwrap_or(""));
            let m = self.data_now.entry('V').or_default();
            if !m.contains_key(&mk) {
                let v = data_now(&self.cur.root.join(path), recorded);
                m.insert(mk.clone(), v);
            }
            return &m[&mk];
        }
        let m = self.data_now.entry(kind).or_default();
        if !m.contains_key(path) {
            // a directory-level dependency is keyed by the directory and a suffix naming its kind
            let dir = match kind {
                't' => path.strip_suffix(KINDS_SUFFIX).unwrap_or(path),
                'T' => path.strip_suffix(TREE_SUFFIX).unwrap_or(path),
                'i' => path.strip_suffix(IMPORTABLE_SUFFIX).unwrap_or(path),
                'y' => path.strip_suffix(TIME_SUFFIX).or_else(|| path.strip_suffix(LTIME_SUFFIX)).unwrap_or(path),
                'x' => path.strip_suffix(FIELDS_SUFFIX).or_else(|| path.strip_suffix(LFIELDS_SUFFIX)).unwrap_or(path),
                'j' => path.strip_suffix(IMPORTABLE_NAME_SUFFIX).unwrap_or(path),
                _ => path,
            };
            let v = data_now(&self.cur.root.join(dir), recorded);
            m.insert(path.to_string(), v);
        }
        &m[path]
    }

    /// `content(rel) == Some(digest)` without copying the memoised digest.
    fn content_is(&mut self, rel: &str, digest: &str) -> bool {
        if !self.content_now.contains_key(rel) {
            let d = file_digest(&self.cur.root.join(rel));
            self.content_now.insert(rel.to_string(), d);
        }
        self.content_now[rel].as_deref() == Some(digest)
    }

    /// Check one dependency set: `t` 0 = whole contents, 1 = skeletons, 2 = hook surfaces (in this order, the first
    /// changed file of the set decides, as the per-entry loops did).
    fn check_set(&mut self, store: &Store, t: u8, id: u32) -> Result<Vec<String>, Miss> {
        let mut proven = Vec::new();
        for &i in store.set(id) {
            let Some(f) = store.files.get(i as usize) else { continue };
            if self.content_is(&f.path, &f.content) {
                continue;
            }
            if t == 0 {
                return Err(Miss { kind: "code", detail: format!("{} (content)", f.path) });
            }
            let path = f.path.clone();
            let ok = match self.now_facts(store, &path) {
                None => false,
                Some(n) => {
                    if t == 1 {
                        n.skeleton == f.skeleton
                    } else {
                        n.hooks == f.hooks
                    }
                }
            };
            if !ok {
                let what = if t == 1 { "module level" } else { "pytest hooks" };
                return Err(Miss { kind: "code", detail: format!("{path} ({what})") });
            }
            proven.push(path);
        }
        Ok(proven)
    }

    /// Reuse decision for `nodeid`.
    pub fn check(&mut self, store: &Store, nodeid: &str) -> Result<Receipt, Miss> {
        let Some(e) = store.tests.get(nodeid) else {
            return Err(Miss { kind: "new", detail: "no recorded result".into() });
        };
        if !reusable_outcome(&e.outcome) {
            return Err(Miss { kind: "failed-before", detail: format!("recorded outcome {}", e.outcome) });
        }
        if e.placement == PLACEMENT_PARALLEL && !self.parallel {
            // an unproven parallel result (P5: a proven one, PLACEMENT_PROVEN, is the serial result and is reused)
            return Err(Miss {
                kind: "placement",
                detail: "recorded in a worker of a parallel (-n) session: not offered to a serial session until the \
                         parallel-vs-serial proof (P5)"
                    .into(),
            });
        }
        if e.config != self.cur.config {
            return Err(Miss { kind: "config", detail: "pytest/detpy configuration or plugins changed".into() });
        }
        if e.runtime != self.cur.runtime {
            return Err(Miss { kind: "runtime", detail: "interpreter, platform or installed packages changed".into() });
        }
        if let Some(ep) = e.epoch {
            if ep != self.cur.epoch {
                return Err(Miss { kind: "clock", detail: "the test read the clock and the epoch changed".into() });
            }
        }
        if e.startup != self.cur.startup {
            return Err(Miss {
                kind: "startup",
                detail: "a process started at start-up gave back a different output or exit code".into(),
            });
        }
        for (k, v) in &e.env {
            let (k, v): (&str, &str) = (k, v);
            if k == "PYTEST_XDIST_WORKER" && self.defer_worker {
                self.worker_reads.insert(nodeid.to_string(), v.to_string());
                continue;
            }
            let now: &str = if k == "*" {
                if self.env_all_now.is_none() {
                    self.env_all_now = Some(env_all_digest(&self.cur.env));
                }
                self.env_all_now.as_deref().unwrap()
            } else {
                if !self.env_now.contains_key(k) {
                    let d = env_value_digest(self.cur.env.get(k).map(|s| s.as_str()));
                    self.env_now.insert(k.to_string(), d);
                }
                &self.env_now[k]
            };
            if now != v {
                return Err(Miss { kind: "env", detail: format!("environment variable {k}") });
            }
        }
        for c in e.data.chunks() {
            let key = std::sync::Arc::as_ptr(c) as *const (Str, Str) as usize;
            if self.ok_chunks.contains_key(&key) {
                continue;
            }
            for (p, dep) in c.iter() {
                if self.data(p, dep) != &**dep {
                    return Err(Miss { kind: "data", detail: format!("{p} ({})", dep.split(':').next().unwrap_or("")) });
                }
            }
            self.ok_chunks.insert(key, c.clone());
        }
        let mut proven = std::collections::BTreeSet::new();
        // whole-content, skeleton and hook dependencies: per set, memoised (sets are shared across entries)
        for (t, id) in [(0u8, e.content), (1, e.skeleton), (2, e.hooks)] {
            if !self.set_checks.contains_key(&(t, id)) {
                let r = self.check_set(store, t, id);
                self.set_checks.insert((t, id), r);
            }
            match &self.set_checks[&(t, id)] {
                Ok(p) => proven.extend(p.iter().cloned()),
                Err(m) => return Err(m.clone()),
            }
        }
        for c in e.units.chunks(2) {
            let Some(f) = store.files.get(c[0] as usize) else { continue };
            let Some(u) = f.units.get(c[1] as usize) else { continue };
            // 0: changed, 1: file unchanged, 2: file changed, unit unchanged (proven)
            match self.unit_ok.get(&(c[0], c[1])) {
                Some(0) => return Err(Miss { kind: "code", detail: format!("{}::{}", f.path, u.q) }),
                Some(1) => continue,
                Some(_) => {
                    proven.insert(f.path.clone());
                    continue;
                }
                None => {}
            }
            if self.content_is(&f.path, &f.content) {
                self.unit_ok.insert((c[0], c[1]), 1);
                continue;
            }
            let path = f.path.clone();
            let ok =
                self.now_facts(store, &path).map(|n| n.units.iter().any(|x| x.q == u.q && x.d == u.d)).unwrap_or(false);
            self.unit_ok.insert((c[0], c[1]), if ok { 2 } else { 0 });
            if !ok {
                return Err(Miss { kind: "code", detail: format!("{path}::{}", u.q) });
            }
            proven.insert(path);
        }
        Ok(Receipt {
            // the key recorded with the entry (`Store::record`: key_of over the same parts); recomputing it hashed every
            // pair of every reusable entry (esphome: ~5 GB per decision, most of the controller's 6 s)
            key: if e.key.is_empty() { store.key_of_with(nodeid, e, &mut self.key_parts) } else { e.key.clone() },
            run: e.run.clone(),
            outcome: e.outcome.clone(),
            fingerprint: e.fingerprint.clone(),
            duration: e.duration,
            config: e.config.clone(),
            runtime: e.runtime.clone(),
            epoch: e.epoch,
            n_units: e.units.len() / 2,
            n_skeleton: store.set(e.skeleton).len(),
            n_hooks: store.set(e.hooks).len(),
            n_content: store.set(e.content).len(),
            n_data: e.data.len(),
            n_env: e.env.len(),
            n_changed_files_proven: proven.len(),
        })
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn importable_name_digest_sees_only_that_name() {
        use super::*;
        let d = tempfile::tempdir().unwrap();
        let r = d.path();
        fs::write(r.join("test_x.py"), b"").unwrap();
        let p = r.join("optmod");
        let a = importable_name_digest(&p).unwrap();
        // another module, a data file of that name: no change
        fs::write(r.join("other.py"), b"").unwrap();
        fs::write(r.join("optmod.txt"), b"").unwrap();
        assert_eq!(importable_name_digest(&p).unwrap(), a);
        // the module itself, an extension of it, a package or namespace directory of that name: a change
        for f in ["optmod.py", "optmod.cpython-313-x86_64-linux-gnu.so"] {
            fs::write(r.join(f), b"").unwrap();
            assert_ne!(importable_name_digest(&p).unwrap(), a, "{f}");
            fs::remove_file(r.join(f)).unwrap();
        }
        fs::create_dir(r.join("optmod")).unwrap();
        assert_ne!(importable_name_digest(&p).unwrap(), a);
        assert_eq!(data_now(&r.join("nodir/optmod"), "j:x"), "j:missing");
        // many names of one directory: compacted into its whole importable digest, which covers each of them
        let rs = r.to_str().unwrap();
        let data: Vec<(String, String)> = (0..5).map(|i| (format!("{rs}/m{i}{IMPORTABLE_NAME_SUFFIX}"), "j:x".to_string())).collect();
        let c = compact_lookups(data.clone(), r, 5, &mut KindsMemo::new());
        assert_eq!(c.len(), 1);
        assert_eq!(c[0].0, format!("{rs}{IMPORTABLE_SUFFIX}"));
        assert!(c[0].1.starts_with("i:"));
        assert_eq!(compact_lookups(data, r, 6, &mut KindsMemo::new()).len(), 5);
    }

    use super::*;

    fn unit(q: &str, d: &str) -> Unit {
        Unit { q: q.into(), a: 1, b: 2, d: d.into() }
    }

    fn setup() -> (tempfile::TempDir, Store, Current) {
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path().to_path_buf();
        fs::write(root.join("m.py"), "def f():\n    return 1\n").unwrap();
        fs::write(root.join("data.txt"), "x").unwrap();
        let mut s = Store::new();
        let content = file_digest(&root.join("m.py")).unwrap();
        let fi = s.add_file(CodeFile {
            path: "m.py".into(),
            content,
            skeleton: "S1".into(),
            hooks: "H1".into(),
            units: vec![unit("f", "F1"), unit("g", "G1")],
            imports: vec![],
        });
        let mut env = BTreeMap::new();
        env.insert("HOME".to_string(), "/root".to_string());
        let cur = Current {
            root: root.clone(),
            config: "C".into(),
            runtime: "R".into(),
            epoch: 5,
            env,
            startup: String::new(),
        };
        s.record(
            "t::a",
            Observed {
                outcome: "passed".into(),
                config: "C".into(),
                runtime: "R".into(),
                env: vec![("HOME".into(), env_value_digest(Some("/root")))],
                data: vec![("data.txt".into(), format!("f:{}", file_digest(&root.join("data.txt")).unwrap()).into())],
                skeleton: vec![fi],
                units: vec![(fi, 0)],
                ..Default::default()
            },
        );
        (dir, s, cur)
    }

    #[test]
    fn many_existence_checks_of_one_directory_become_its_kinds() {
        let t = tempfile::tempdir().unwrap();
        let root = t.path();
        fs::create_dir(root.join("ex")).unwrap();
        for i in 0..3 {
            fs::write(root.join(format!("ex/{i}")), b"x").unwrap();
        }
        let data: Vec<(String, String)> = (0..3)
            .map(|i| (format!("ex/{i}"), "s:file".to_string()))
            .chain([("ex/9".to_string(), "s:missing".to_string()), ("ex/0x".to_string(), "f:1".to_string())])
            .collect();
        let c = compact_stats(data.clone(), root, 4);
        assert_eq!(c.len(), 2, "{c:?}");
        let (k, v) = c.iter().find(|(k, _)| k.ends_with(KINDS_SUFFIX)).unwrap();
        assert_eq!(k, &format!("ex{KINDS_SUFFIX}"));
        assert!(v.starts_with("t:"));
        assert_eq!(compact_stats(data, root, 5).len(), 5);
        let mut ch = Checker::new(Current { root: root.to_path_buf(), ..Default::default() });
        assert_eq!(ch.data(k, v), v.as_str());
        // the missing entry appears, or an entry changes kind: the kinds change
        fs::write(root.join("ex/9"), b"x").unwrap();
        let mut ch = Checker::new(Current { root: root.to_path_buf(), ..Default::default() });
        assert_ne!(ch.data(k, v), v.as_str());
        fs::remove_file(root.join("ex/9")).unwrap();
        fs::remove_file(root.join("ex/1")).unwrap();
        fs::create_dir(root.join("ex/1")).unwrap();
        let mut ch = Checker::new(Current { root: root.to_path_buf(), ..Default::default() });
        assert_ne!(ch.data(k, v), v.as_str());
        assert_eq!(data_now(&root.join("nodir"), "t:x"), "t:missing");
    }

    #[test]
    fn existence_checks_spread_over_a_tree_become_the_tree() {
        let t = tempfile::tempdir().unwrap();
        let root = t.path();
        let mut data = Vec::new();
        for l in 0..20 {
            fs::create_dir_all(root.join(format!("ex/l{l}"))).unwrap();
            for i in 0..4 {
                fs::write(root.join(format!("ex/l{l}/{i}")), b"x").unwrap();
                data.push((format!("ex/l{l}/{i}"), "s:file".to_string()));
            }
        }
        data.push(("other".to_string(), "s:missing".to_string()));
        let c = compact_stats(data, root, 8);
        assert_eq!(c.len(), 2, "{c:?}");
        let (k, v) = c.iter().find(|(k, _)| k.ends_with(TREE_SUFFIX)).unwrap();
        assert_eq!(k, &format!("ex{TREE_SUFFIX}"));
        let mut ch = Checker::new(Current { root: root.to_path_buf(), ..Default::default() });
        assert_eq!(ch.data(k, v), v.as_str());
        fs::write(root.join("ex/l3/new"), b"x").unwrap();
        let mut ch = Checker::new(Current { root: root.to_path_buf(), ..Default::default() });
        assert_ne!(ch.data(k, v), v.as_str());
        // the project root is never a tree
        let flat: Vec<(String, String)> = (0..100).map(|i| (format!("d{i}/x"), "s:missing".to_string())).collect();
        assert_eq!(compact_stats(flat, root, 8).len(), 100);
    }

    #[test]
    fn importable_entries_of_a_directory() {
        let t = tempfile::tempdir().unwrap();
        let r = t.path();
        fs::write(r.join("mod.py"), b"").unwrap();
        let d0 = importable_digest(r).unwrap();
        // a run's output files and non-identifier directories are not importable
        fs::write(r.join("out1.json"), b"{}").unwrap();
        fs::create_dir(r.join(".cache")).unwrap();
        fs::write(r.join("not-a-module.py"), b"").unwrap();
        assert_eq!(importable_digest(r).unwrap(), d0);
        // a module, an extension, a package directory, a kind change: all change it
        for (i, f) in ["new.py", "ext.cpython-313-x86_64-linux-gnu.so"].iter().enumerate() {
            fs::write(r.join(f), b"").unwrap();
            assert_ne!(importable_digest(r).unwrap(), d0, "{i}");
            fs::remove_file(r.join(f)).unwrap();
        }
        fs::create_dir(r.join("ns")).unwrap();
        assert_ne!(importable_digest(r).unwrap(), d0);
        fs::remove_dir(r.join("ns")).unwrap();
        fs::remove_file(r.join("mod.py")).unwrap();
        fs::create_dir(r.join("mod.py")).unwrap();
        assert_ne!(importable_digest(r).unwrap(), d0);
        assert_eq!(data_now(&r.join("nodir"), "i:x"), "i:missing");
        let sx = vec![".py".to_string()];
        fs::create_dir(r.join("pkg")).unwrap();
        assert_eq!(import_probe(r.to_str().unwrap(), "pkg", &sx), (false, true));
        fs::write(r.join("pkg/__init__.py"), b"").unwrap();
        assert_eq!(import_probe(r.to_str().unwrap(), "pkg", &sx), (true, true));
        assert_eq!(import_probe(r.to_str().unwrap(), "zz", &sx), (false, false));
    }

    #[test]
    fn lstat_kind_tells_a_dangling_link_from_a_missing_path() {
        let t = tempfile::tempdir().unwrap();
        let l = t.path().join("l");
        std::os::unix::fs::symlink(t.path().join("nowhere"), &l).unwrap();
        assert_eq!(stat_kind(&l), "missing");
        assert_eq!(lstat_kind(&l), "link");
        assert_eq!(data_now(&l, "l:link"), "l:link");
        fs::remove_file(&l).unwrap();
        assert_eq!(data_now(&l, "l:link"), "l:missing");
    }

    #[test]
    fn hit_when_nothing_changed_and_key_is_stable() {
        let (_d, s, cur) = setup();
        let mut c = Checker::new(cur);
        let r = c.check(&s, "t::a").unwrap();
        assert_eq!(r.key, s.tests["t::a"].key);
        assert_eq!((r.n_units, r.n_skeleton, r.n_data, r.n_env), (1, 1, 1, 1));
        assert_eq!(c.check(&s, "t::new").unwrap_err().kind, "new");
    }

    #[test]
    fn changed_unit_used_by_the_test_misses_other_unit_hits() {
        let (d, s, cur) = setup();
        fs::write(d.path().join("m.py"), "def f():\n    return 2\n").unwrap();
        let mut c = Checker::new(cur.clone());
        let changed = c.changed_code_files(&s);
        assert_eq!(changed.len(), 1);
        let content = changed[0].1.clone();
        // f changed
        c.set_fresh(CodeFile {
            path: "m.py".into(),
            content: content.clone(),
            skeleton: "S1".into(),
            hooks: "H1".into(),
            units: vec![unit("f", "F2"), unit("g", "G1")],
            imports: vec![],
        });
        let m = c.check(&s, "t::a").unwrap_err();
        assert_eq!((m.kind, m.detail.as_str()), ("code", "m.py::f"));
        // only g changed: proven unchanged for the test
        let mut c = Checker::new(cur.clone());
        c.set_fresh(CodeFile {
            path: "m.py".into(),
            content: content.clone(),
            skeleton: "S1".into(),
            hooks: "H1".into(),
            units: vec![unit("f", "F1"), unit("g", "G2")],
            imports: vec![],
        });
        let r = c.check(&s, "t::a").unwrap();
        assert_eq!(r.n_changed_files_proven, 1);
        assert_eq!(r.key, s.tests["t::a"].key);
        // module level changed
        let mut c = Checker::new(cur);
        c.set_fresh(CodeFile {
            path: "m.py".into(),
            content,
            skeleton: "S2".into(),
            hooks: "H1".into(),
            units: vec![unit("f", "F1"), unit("g", "G1")],
            imports: vec![],
        });
        assert_eq!(c.check(&s, "t::a").unwrap_err().detail, "m.py (module level)");
    }

    #[test]
    fn startup_processes_output_is_an_input_and_absent_keeps_the_key() {
        let (_d, s, cur) = setup();
        let key0 = s.tests["t::a"].key.clone();
        // an entry recorded without start-up processes: serialised and keyed as before
        assert!(!serde_json::to_string(&s.tests["t::a"]).unwrap().contains("startup"));
        let mut c = cur.clone();
        c.startup = "S1".into();
        assert_eq!(Checker::new(c.clone()).check(&s, "t::a").unwrap_err().kind, "startup");
        let mut s2 = s.clone();
        s2.record(
            "t::a",
            Observed {
                outcome: "passed".into(),
                config: "C".into(),
                runtime: "R".into(),
                startup: "S1".into(),
                ..Default::default()
            },
        );
        assert_ne!(s2.tests["t::a"].key, key0);
        assert!(Checker::new(c.clone()).check(&s2, "t::a").is_ok());
        assert_eq!(Checker::new(cur).check(&s2, "t::a").unwrap_err().kind, "startup");
        c.startup = "S2".into();
        assert_eq!(Checker::new(c).check(&s2, "t::a").unwrap_err().kind, "startup");
    }

    #[test]
    fn data_env_runtime_config_clock() {
        let (d, s, cur) = setup();
        fs::write(d.path().join("data.txt"), "y").unwrap();
        assert_eq!(Checker::new(cur.clone()).check(&s, "t::a").unwrap_err().kind, "data");
        fs::write(d.path().join("data.txt"), "x").unwrap();
        let mut c2 = cur.clone();
        c2.env.insert("HOME".into(), "/home/u".into());
        assert_eq!(Checker::new(c2).check(&s, "t::a").unwrap_err().kind, "env");
        let mut c3 = cur.clone();
        c3.env.remove("HOME");
        assert_eq!(Checker::new(c3).check(&s, "t::a").unwrap_err().kind, "env");
        let mut c4 = cur.clone();
        c4.runtime = "R2".into();
        assert_eq!(Checker::new(c4).check(&s, "t::a").unwrap_err().kind, "runtime");
        let mut c5 = cur.clone();
        c5.config = "C2".into();
        assert_eq!(Checker::new(c5).check(&s, "t::a").unwrap_err().kind, "config");
        // the epoch matters only to tests that read the clock
        let mut c6 = cur.clone();
        c6.epoch = 6;
        assert!(Checker::new(c6.clone()).check(&s, "t::a").is_ok());
        let mut s2 = s.clone();
        let mut e = s2.tests["t::a"].clone();
        e.epoch = Some(5);
        s2.tests.insert("t::a".into(), e);
        assert_eq!(Checker::new(c6).check(&s2, "t::a").unwrap_err().kind, "clock");
        assert!(Checker::new(cur).check(&s2, "t::a").is_ok());
    }

    #[test]
    fn memoised_checks_and_keys_match_the_unmemoised_ones() {
        // one checker over every entry (memo shared) vs a fresh checker per entry; and key_of_with vs key_of
        let (d, mut s, cur) = setup();
        for i in 0..5 {
            let mut o = Observed { outcome: "passed".into(), config: "C".into(), runtime: "R".into(), ..Default::default() };
            o.env = vec![("*".into(), env_all_digest(&cur.env)), ("HOME".into(), env_value_digest(None))];
            if i % 2 == 0 {
                o.env.pop();
            }
            s.record(&format!("t::g{i}"), o);
        }
        fs::write(d.path().join("m.py"), "def f():\n    return 3\n").unwrap();
        let ids: Vec<String> = s.tests.keys().cloned().collect();
        let mut shared = Checker::new(cur.clone());
        for id in &ids {
            let a = shared.check(&s, id);
            let b = Checker::new(cur.clone()).check(&s, id);
            assert_eq!(a, b, "{id}");
            if let Ok(r) = a {
                assert_eq!(r.key, s.key_of(id, &s.tests[id]));
            }
        }
    }

    #[test]
    fn failure_is_never_reused() {
        let (_d, mut s, cur) = setup();
        s.record(
            "t::f",
            Observed { outcome: "failed".into(), config: "C".into(), runtime: "R".into(), ..Default::default() },
        );
        assert_eq!(Checker::new(cur).check(&s, "t::f").unwrap_err().kind, "failed-before");
    }

    #[test]
    fn missing_file_and_listing_dependencies() {
        let (d, mut s, cur) = setup();
        let root = d.path();
        fs::create_dir(root.join("dir")).unwrap();
        fs::write(root.join("dir/a"), "").unwrap();
        s.record(
            "t::b",
            Observed {
                outcome: "passed".into(),
                config: "C".into(),
                runtime: "R".into(),
                data: vec![
                    ("nope.txt".into(), "missing".into()),
                    ("dir".into(), format!("d:{}", listing_digest(&root.join("dir")).unwrap()).into()),
                ],
                ..Default::default()
            },
        );
        assert!(Checker::new(cur.clone()).check(&s, "t::b").is_ok());
        fs::write(root.join("dir/b"), "").unwrap();
        assert_eq!(Checker::new(cur.clone()).check(&s, "t::b").unwrap_err().detail, "dir (d)");
        fs::remove_file(root.join("dir/b")).unwrap();
        fs::write(root.join("nope.txt"), "").unwrap();
        assert_eq!(Checker::new(cur).check(&s, "t::b").unwrap_err().kind, "data");
    }

    #[test]
    fn listing_digest_matches_python_convention() {
        let d = tempfile::tempdir().unwrap();
        fs::write(d.path().join("b"), "").unwrap();
        fs::write(d.path().join("a"), "").unwrap();
        assert_eq!(listing_digest(d.path()).unwrap(), digest_bytes(b"a\0b").short());
    }

    #[test]
    fn concurrent_sessions_merge() {
        let (d, s, cur) = setup();
        let dir = d.path().join("cache");
        s.clone().save(&dir).unwrap();
        // session 2 records t::x, session 3 removes t::a; both start from the same store
        let mut s2 = Store::load(&dir);
        let fi = s2.add_file(CodeFile {
            path: "n.py".into(),
            content: "c".into(),
            skeleton: "s".into(),
            hooks: "h".into(),
            units: vec![unit("u", "U")],
            imports: vec![],
        });
        s2.record(
            "t::x",
            Observed { outcome: "passed".into(), skeleton: vec![fi], units: vec![(fi, 0)], ..Default::default() },
        );
        s2.written.entry("out.txt".into()).or_default().insert("t|t::x".into());
        let mut s3 = Store::load(&dir);
        s3.remove("t::a");
        s2.save_merged(&dir, &["t::x".to_string()].into_iter().collect()).unwrap();
        s3.save_merged(&dir, &["t::a".to_string()].into_iter().collect()).unwrap();
        let m = Store::load(&dir);
        assert_eq!(m.tests.keys().collect::<Vec<_>>(), vec!["t::x"]);
        assert_eq!(m.key_of("t::x", &m.tests["t::x"]), s2.tests["t::x"].key);
        assert!(m.written["out.txt"].contains("t|t::x"));
        let _ = cur;
    }

    #[test]
    fn save_load_compact_roundtrip() {
        let (d, mut s, cur) = setup();
        s.add_file(CodeFile {
            path: "unused.py".into(),
            content: "x".into(),
            skeleton: "x".into(),
            hooks: "x".into(),
            units: vec![],
            imports: vec![],
        });
        let key = s.tests["t::a"].key.clone();
        let dir = d.path().join("cache");
        s.save(&dir).unwrap();
        let l = Store::load(&dir);
        assert_eq!(l.files.len(), 1);
        assert_eq!(l.key_of("t::a", &l.tests["t::a"]), key);
        assert_eq!(Checker::new(cur).check(&l, "t::a").unwrap().key, key);
    }

    // -- parallel sessions ------------------------------------------------------------------------------------------
    fn entry_reading(store: &mut Store, nid: &str, data: &[(&str, &str)]) {
        let o = Observed {
            outcome: "passed".into(),
            data: data.iter().map(|(k, d)| (Str::from(*k), Str::from(*d))).collect(),
            ..Default::default()
        };
        store.record(nid, o);
    }

    fn shard(worker: &str, entries: &[(&str, &[(&str, &str)])], written: &[(&str, &[&str])]) -> Shard {
        let mut st = Store::new();
        for (nid, data) in entries {
            entry_reading(&mut st, nid, data);
        }
        Shard {
            format: SHARD_FORMAT.into(),
            version: SHARD_VERSION,
            worker: worker.into(),
            touched: entries.iter().map(|(n, _)| n.to_string()).collect(),
            store: st,
            fixtures: BTreeMap::new(),
            written: written.iter().map(|(k, w)| (k.to_string(), w.iter().map(|s| s.to_string()).collect())).collect(),
            reads: BTreeMap::new(),
        }
    }

    #[test]
    fn shard_is_written_by_chunk_and_loads_the_same_entries() {
        // py-cache: shards were written pair by pair (esphome: 1.7 GB for one session, a runner out of memory)
        let d = tempfile::tempdir().unwrap();
        let common: Vec<(String, String)> = (0..3000).map(|i| (format!("lib/m{i}.py"), format!("f:{i}"))).collect();
        let mut entries: Vec<(String, Vec<(String, String)>)> = Vec::new();
        for t in 0..40 {
            let mut v = common.clone();
            v.push((format!("own{t}.txt"), format!("f:own{t}")));
            entries.push((format!("t.py::t{t}"), v));
        }
        let refs: Vec<Vec<(&str, &str)>> =
            entries.iter().map(|(_, v)| v.iter().map(|(a, b)| (a.as_str(), b.as_str())).collect()).collect();
        let es: Vec<(&str, &[(&str, &str)])> =
            entries.iter().zip(&refs).map(|((n, _), r)| (n.as_str(), r.as_slice())).collect();
        let mut s = shard("gw0", &es, &[]);
        let plain = serde_json::to_vec(&s).unwrap().len();
        let path = d.path().join("s.gw0.json");
        s.save(&path).unwrap();
        let size = fs::metadata(&path).unwrap().len() as usize;
        assert!(size * 5 < plain, "{size} vs {plain}");
        let back = Shard::load(&path).unwrap();
        assert_eq!(back.store.tests.len(), 40);
        for (nid, e) in &s.store.tests {
            assert_eq!(back.store.tests[nid].data, e.data, "{nid}");
            assert_eq!(back.store.tests[nid].env, e.env, "{nid}");
        }
        assert!(back.store.chunks.is_empty());
    }

    #[test]
    fn cross_worker_write_drops_the_reader() {
        let d = tempfile::tempdir().unwrap();
        // test_a (worker 0) writes /tmp/x; test_b (worker 1) reads it: b is not cached; c reads only its own file
        let mut shards = vec![
            shard("gw1", &[("t.py::b", &[("/tmp/x", "f:1")]), ("t.py::c", &[("data/c.txt", "f:2")])], &[]),
            shard("gw0", &[("t.py::a", &[("tests/value.txt", "f:3")])], &[("/tmp/x", &["t|t.py::a"])]),
        ];
        let m = merge_shards(d.path(), &mut shards, &[]).unwrap();
        assert_eq!(m.merged, 2);
        assert_eq!(m.dropped.len(), 1);
        assert_eq!(m.dropped[0].0, "t.py::b");
        let disk = Store::load(d.path());
        assert!(disk.tests.contains_key("t.py::a") && disk.tests.contains_key("t.py::c"));
        assert!(!disk.tests.contains_key("t.py::b"));
    }

    #[test]
    fn own_writes_and_shared_fixtures_are_credited() {
        let mut written = BTreeMap::new();
        written.insert("/tmp/own".to_string(), BTreeSet::from(["t|t.py::a".to_string()]));
        written.insert("/tmp/fx".to_string(), BTreeSet::from(["f|session||db".to_string()]));
        written.insert("/tmp/imp".to_string(), BTreeSet::from(["i".to_string(), "c|t.py".to_string(), "s".to_string()]));
        let dirs = BTreeMap::new();
        let data = |k: &str| vec![(Str::from(k), Str::from("f:1"))];
        assert_eq!(foreign_write("t.py::a", &[], &data("/tmp/own").into(), &written, &dirs), None);
        assert_eq!(foreign_write("t.py::a", &["f|session||db".into()], &data("/tmp/fx").into(), &written, &dirs), None);
        assert!(foreign_write("t.py::a", &[], &data("/tmp/fx").into(), &written, &dirs).is_some());
        assert_eq!(foreign_write("t.py::a", &[], &data("/tmp/imp").into(), &written, &dirs), None);
        assert!(foreign_write("t.py::b", &[], &data("/tmp/own").into(), &written, &dirs).is_some());
    }

    #[test]
    fn listing_of_the_project_root_another_test_wrote_into() {
        // py-cache (moto): rb.tmp written and removed at the root by one test while another listed the root
        let shards = vec![shard("gw0", &[], &[("rb.tmp", &["t|t.py::w"])])];
        let (written, dirs) = writer_union(&shards);
        let listing = vec![(Str::from("."), Str::from("d:abc"))];
        assert!(foreign_write("t.py::r", &[], &listing.into(), &written, &dirs).is_some());
        assert_eq!(parent_key("rb.tmp"), Some("."));
        assert_eq!(parent_key("pkg/x.py"), Some("pkg"));
        assert_eq!(parent_key("."), None);
    }

    #[test]
    fn listing_of_a_directory_another_test_wrote_into() {
        let shards = vec![shard("gw0", &[], &[("/tmp/d/new", &["t|t.py::w"])])];
        let (written, dirs) = writer_union(&shards);
        let listing = vec![(Str::from("/tmp/d"), Str::from("d:abc"))];
        assert!(foreign_write("t.py::r", &[], &listing.clone().into(), &written, &dirs).is_some());
        let file = vec![(Str::from("/tmp/d"), Str::from("missing"))];
        assert!(foreign_write("t.py::r", &[], &file.clone().into(), &written, &dirs).is_none());
    }

    #[test]
    fn merge_is_independent_of_shard_order_and_removes_touched_absent() {
        let a = tempfile::tempdir().unwrap();
        let b = tempfile::tempdir().unwrap();
        // an old entry for t.py::gone exists; this session touched it without recording (a failure)
        for d in [a.path(), b.path()] {
            let mut st = Store::new();
            entry_reading(&mut st, "t.py::gone", &[]);
            st.save(d).unwrap();
        }
        let mk = || {
            let mut s0 = shard("gw0", &[("t.py::a", &[])], &[("/tmp/x", &["t|t.py::a"])]);
            s0.touched.push("t.py::gone".into());
            let s1 = shard("gw1", &[("t.py::b", &[("/tmp/x", "f:1")])], &[]);
            (s0, s1)
        };
        let (s0, s1) = mk();
        let m1 = merge_shards(a.path(), &mut [s0, s1], &[]).unwrap();
        let (s0, s1) = mk();
        let m2 = merge_shards(b.path(), &mut [s1, s0], &[]).unwrap();
        assert_eq!(m1, m2);
        assert_eq!(fs::read(Store::path_in(a.path())).unwrap(), fs::read(Store::path_in(b.path())).unwrap());
        assert!(!Store::load(a.path()).tests.contains_key("t.py::gone"));
    }

    #[test]
    fn reused_result_whose_input_the_session_wrote_is_dropped() {
        let d = tempfile::tempdir().unwrap();
        let mut st = Store::new();
        entry_reading(&mut st, "t.py::hit", &[("/tmp/x", "f:1")]);
        entry_reading(&mut st, "t.py::ok", &[("/tmp/y", "f:1")]);
        st.save(d.path()).unwrap();
        let mut shards = vec![shard("gw0", &[], &[("/tmp/x", &["t|t.py::w"])])];
        let m = merge_shards(d.path(), &mut shards, &["t.py::hit".into(), "t.py::ok".into()]).unwrap();
        assert_eq!(m.stale, vec![("t.py::hit".to_string(), "/tmp/x".to_string())]);
        let disk = Store::load(d.path());
        assert!(!disk.tests.contains_key("t.py::hit") && disk.tests.contains_key("t.py::ok"));
    }

    #[test]
    fn whole_environment_digest_leaves_out_shell_and_xdist_variables() {
        let mut a = BTreeMap::new();
        a.insert("HOME".to_string(), "/root".to_string());
        let mut b = a.clone();
        b.insert("_".to_string(), "/usr/bin/python".to_string());
        b.insert("PYTEST_XDIST_WORKER".to_string(), "gw1".to_string());
        b.insert("PYTEST_XDIST_TESTRUNUID".to_string(), "abc".to_string());
        b.insert("PYTEST_XDIST_WORKER_COUNT".to_string(), "4".to_string());
        assert_eq!(env_all_digest(&a), env_all_digest(&b));
        b.insert("OTHER".to_string(), "1".to_string());
        assert_ne!(env_all_digest(&a), env_all_digest(&b));
    }
    // -- review R-023 ------------------------------------------------------------------------------------------------
    #[test]
    fn r023_f1_a_serial_session_does_not_reuse_a_parallel_entry() {
        let (_d, mut s, cur) = setup();
        s.tests.get_mut("t::a").unwrap().placement = PLACEMENT_PARALLEL.into();
        let mut c = Checker::new(cur.clone());
        assert_eq!(c.check(&s, "t::a").unwrap_err().kind, "placement");
        let mut c = Checker::new(cur);
        c.parallel = true;
        assert!(c.check(&s, "t::a").is_ok());
        // the placement is not part of the key: a serial entry keeps its key when it is recorded again in a worker
        let k = s.tests["t::a"].key.clone();
        assert_eq!(s.key_of("t::a", &s.tests["t::a"]), k);
    }

    #[test]
    fn r023_f3_worker_reads_are_checked_against_this_runs_plan() {
        let (_d, mut s, cur) = setup();
        {
            let e = s.tests.get_mut("t::a").unwrap();
            let mut env = e.env.to_vec();
            env.push(("PYTEST_XDIST_WORKER".into(), env_value_digest(Some("gw0")).into()));
            e.env = env.into();
        }
        let mut c = Checker::new(cur);
        c.parallel = true;
        c.defer_worker = true;
        assert!(c.check(&s, "t::a").is_ok()); // deferred: decided after the plan
        let on = |w: &str| HashMap::from([("t::a".to_string(), w.to_string())]);
        assert!(c.worker_check(&["t::a".into()], &on("gw0")).is_empty());
        let out = c.worker_check(&["t::a".into()], &on("gw1"));
        assert_eq!(out.len(), 1);
        assert!(out[0].1.contains("gw1"));
        assert_eq!(c.worker_check(&["t::a".into()], &HashMap::new()).len(), 1);
    }

    #[test]
    fn r023_f2_written_paths_outside_the_repository_persist_while_they_exist() {
        let d = tempfile::tempdir().unwrap();
        let kept = d.path().join("shared.txt");
        fs::write(&kept, "x").unwrap();
        let gone = d.path().join("gone.txt");
        assert!(persist_written("rel/in/repo.txt"));
        assert!(persist_written(kept.to_str().unwrap()));
        assert!(!persist_written(gone.to_str().unwrap()));
        let mut st = Store::new();
        st.written.insert(kept.to_str().unwrap().into(), BTreeSet::from(["t|a".to_string()]));
        st.written.insert(gone.to_str().unwrap().into(), BTreeSet::from(["t|a".to_string()]));
        let dir = tempfile::tempdir().unwrap();
        st.save(dir.path()).unwrap();
        let back = Store::load(dir.path());
        assert!(back.written.contains_key(kept.to_str().unwrap()));
        assert!(!back.written.contains_key(gone.to_str().unwrap()));
    }

    #[test]
    fn r023_f2_hits_whose_input_an_earlier_test_wrote() {
        let mut st = Store::new();
        entry_reading(&mut st, "t.py::b", &[("/tmp/x", "f:1")]);
        entry_reading(&mut st, "t.py::c", &[("/tmp/y", "f:1")]);
        entry_reading(&mut st, "t.py::f", &[("/tmp/z", "f:1")]);
        st.tests.get_mut("t.py::f").unwrap().fixtures = vec!["f|session||db".into()];
        let order: Vec<String> = ["t.py::a", "t.py::b", "t.py::c", "t.py::d", "t.py::f"].iter().map(|s| s.to_string()).collect();
        let shards = vec![shard("gw0", &[], &[("/tmp/x", &["t|t.py::a"]), ("/tmp/y", &["t|t.py::d"]),
                                              ("/tmp/z", &["f|session||db"])])];
        let (written, dirs) = writer_union(&shards);
        let hits: Vec<String> = ["t.py::b", "t.py::c", "t.py::f"].iter().map(|s| s.to_string()).collect();
        let out = hits_with_written_inputs(&st, &hits, &order, &written, &dirs);
        // b: written by a, which comes first; c: written by d, which comes after it (a serial run reads it before);
        // f: written by a fixture f used when it was recorded
        assert_eq!(out, vec![("t.py::b".to_string(), "/tmp/x".to_string(), "t|t.py::a".to_string())]);
    }

    #[test]
    fn r023_merge_notes_data_edges() {
        let d = tempfile::tempdir().unwrap();
        let mut shards = vec![
            shard("gw1", &[("t.py::b", &[("/tmp/x", "f:1")])], &[]),
            shard("gw0", &[("t.py::a", &[])], &[("/tmp/x", &["t|t.py::a"])]),
        ];
        let m = merge_shards(d.path(), &mut shards, &[]).unwrap();
        assert_eq!(m.edges, 1);
        assert!(Store::load(d.path()).edges.contains(&("t.py::a".to_string(), "t.py::b".to_string())));
    }
}
