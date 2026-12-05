//! File states: the keyed state of a traced read (P-B2's kinds), and the tree manifest the build's checks compare
//! (paths, type, mode, owner, content sha256, link target; never mtimes, F-1).

use crate::util::{hex, sha256_file};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::Path;

/// The kinds of a traced read (P-B2): content, link target, listing, existence (stat), absent (any kind whose path
/// is missing).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Kind {
    Content,
    Meta,
    LMeta,
    List,
}

impl Kind {
    pub fn tag(self) -> &'static str {
        match self {
            Kind::Content => "content",
            Kind::Meta => "meta",
            Kind::LMeta => "lmeta",
            Kind::List => "list",
        }
    }
    pub fn from_tag(s: &str) -> Option<Kind> {
        Some(match s {
            "content" => Kind::Content,
            "meta" => Kind::Meta,
            "lmeta" => Kind::LMeta,
            "list" => Kind::List,
            _ => return None,
        })
    }
}

fn ftype(m: &std::fs::Metadata) -> char {
    let t = m.file_type();
    if t.is_symlink() {
        'l'
    } else if t.is_dir() {
        'd'
    } else if t.is_file() {
        'f'
    } else {
        'o'
    }
}

/// The state of one read path, by kind. Files: mode and content sha256 (for content and existence alike: the
/// stronger of the two). Directories: mode, or the sorted listing (names and types) for a listing read. Links: the
/// target (lmeta), else the followed state. Missing: `absent`.
pub fn state(p: &Path, kind: Kind) -> String {
    let lm = match std::fs::symlink_metadata(p) {
        Ok(m) => m,
        Err(_) => return "absent".into(),
    };
    if lm.file_type().is_symlink() {
        let target = std::fs::read_link(p).map(|t| t.to_string_lossy().into_owned()).unwrap_or_default();
        if kind == Kind::LMeta {
            return format!("l:{target}");
        }
        return match std::fs::metadata(p) {
            Ok(m) => format!("l:{target}>{}", followed(p, &m, kind)),
            Err(_) => format!("l:{target}>absent"),
        };
    }
    followed(p, &lm, kind)
}

fn followed(p: &Path, m: &std::fs::Metadata, kind: Kind) -> String {
    let mode = m.permissions().mode() & 0o7777;
    match ftype(m) {
        'd' if kind == Kind::List => match std::fs::read_dir(p) {
            Ok(rd) => {
                let mut names: Vec<String> = rd
                    .flatten()
                    .map(|e| {
                        let t = e.file_type().map(|t| if t.is_dir() { 'd' } else if t.is_symlink() { 'l' } else if t.is_file() { 'f' } else { 'o' }).unwrap_or('?');
                        format!("{t} {}", e.file_name().to_string_lossy())
                    })
                    .collect();
                names.sort();
                format!("ls:{}", crate::util::sha256_hex(names.join("\n").as_bytes()))
            }
            Err(e) => format!("ls:error:{}", e.kind()),
        },
        'd' => format!("d:{mode:o}"),
        'f' => match sha256_file(p) {
            Ok(h) => format!("f:{mode:o}:{h}"),
            Err(e) => format!("f:{mode:o}:error:{}", e.kind()),
        },
        _ => format!("o:{mode:o}"),
    }
}

pub type Manifest = BTreeMap<String, String>;

/// F-1f: `.modules.yaml` is compared without exactly its `prunedAt` and `storeDir` lines, nothing else.
fn f1f_hash(p: &Path) -> std::io::Result<String> {
    let b = std::fs::read(p)?;
    let kept: Vec<&[u8]> = b.split(|c| *c == b'\n').filter(|l| !l.starts_with(b"prunedAt:") && !l.starts_with(b"storeDir:")).collect();
    let mut h = Sha256::new();
    h.update(kept.join(&b"\n"[..]));
    Ok(format!("F-1f:{}", hex(&h.finalize())))
}

/// Walk the given roots (absolute paths, not following links) into a manifest keyed by absolute path. A root's
/// `skip` prefixes are left out, except the `keep` prefixes under them (the repository's `.git` except
/// `.git/hooks`). Files are hashed on all CPUs.
pub fn manifest(roots: &[String], skip: &[String], keep: &[String]) -> Manifest {
    let mut entries: Vec<(String, std::fs::Metadata)> = vec![];
    for r in roots {
        walk(Path::new(r), skip, keep, &mut entries);
    }
    let files: Vec<usize> = entries.iter().enumerate().filter(|(_, (_, m))| m.file_type().is_file()).map(|(i, _)| i).collect();
    let n = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(4).min(16);
    let hashes: Vec<(usize, String)> = std::thread::scope(|sc| {
        let chunks: Vec<Vec<usize>> = (0..n).map(|k| files.iter().copied().skip(k).step_by(n).collect()).collect();
        let hs: Vec<_> = chunks
            .into_iter()
            .map(|ch| {
                let entries = &entries;
                sc.spawn(move || {
                    ch.into_iter()
                        .map(|i| {
                            let p = Path::new(&entries[i].0);
                            let h = if p.file_name().map(|n| n == ".modules.yaml").unwrap_or(false) { f1f_hash(p) } else { sha256_file(p) };
                            (i, h.unwrap_or_else(|e| format!("error:{}", e.kind())))
                        })
                        .collect::<Vec<_>>()
                })
            })
            .collect();
        hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
    });
    let mut hmap: BTreeMap<usize, String> = hashes.into_iter().collect();
    let mut out = Manifest::new();
    for (i, (p, m)) in entries.iter().enumerate() {
        let mode = m.permissions().mode() & 0o7777;
        let own = format!("{}:{}", m.uid(), m.gid());
        let v = match ftype(m) {
            'l' => format!("l {own} {}", std::fs::read_link(p).map(|t| t.to_string_lossy().into_owned()).unwrap_or_default()),
            'd' => format!("d {mode:o} {own}"),
            'f' => format!("f {mode:o} {own} {}", hmap.remove(&i).unwrap_or_default()),
            _ => format!("o {mode:o} {own}"),
        };
        out.insert(p.clone(), v);
    }
    out
}

fn walk(p: &Path, skip: &[String], keep: &[String], out: &mut Vec<(String, std::fs::Metadata)>) {
    let s = p.to_string_lossy().into_owned();
    let skipped = skip.iter().any(|x| crate::util::under(&s, x));
    let kept = keep.iter().any(|k| crate::util::under(&s, k));
    let leads_to_keep = keep.iter().any(|k| crate::util::under(k, &s));
    if skipped && !kept && !leads_to_keep {
        return;
    }
    let m = match std::fs::symlink_metadata(p) {
        Ok(m) => m,
        Err(_) => return,
    };
    if !skipped || kept {
        out.push((s.clone(), m.clone()));
    }
    if m.file_type().is_dir() {
        if let Ok(rd) = std::fs::read_dir(p) {
            let mut kids: Vec<_> = rd.flatten().map(|e| e.path()).collect();
            kids.sort();
            for k in kids {
                walk(&k, skip, keep, out);
            }
        }
    }
}

/// Paths whose entry differs (or exists on one side only).
pub fn diff(a: &Manifest, b: &Manifest) -> Vec<String> {
    let mut d = vec![];
    for (k, v) in a {
        if b.get(k) != Some(v) {
            d.push(k.clone());
        }
    }
    for k in b.keys() {
        if !a.contains_key(k) {
            d.push(k.clone());
        }
    }
    d.sort();
    d.dedup();
    d
}
