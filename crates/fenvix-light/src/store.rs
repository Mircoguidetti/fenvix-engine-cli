//! The local store (`$FENVIX_LIGHT_STORE/<owner>__<repo>/`, B4: per repository), its tars (sha256 taken while
//! writing, checked while extracting: B6), the atomic publish (temp dir, rename, verdict written last: FM10) and the
//! build lock.
//!
//! Layout, per kind (`install`, `db`):
//!   <kind>/index/<declared key>.json      the build's key spec (read set, env names, flags)
//!   <kind>/copies/<full key>/              copy.json, <n>.tar..., key_inputs.json (env values hashed), verdict.json

use crate::util::{sha256_hex, write_json};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

pub fn index_path(store: &Path, kind: &str, dk: &str) -> PathBuf {
    store.join(kind).join("index").join(format!("{dk}.json"))
}
pub fn copy_dir(store: &Path, kind: &str, fk: &str) -> PathBuf {
    store.join(kind).join("copies").join(fk)
}

/// A new temp directory for one build under `<kind>/` (same filesystem as `copies/`, so the rename is atomic).
pub fn temp_dir(store: &Path, kind: &str) -> std::io::Result<PathBuf> {
    let d = store.join(kind).join(format!("tmp-{}-{}", std::process::id(), crate::util::nanos()));
    std::fs::create_dir_all(&d)?;
    Ok(d)
}

/// `tar -c` of the given absolute paths (relative to `/`, no recursion: every path is listed), its stream hashed
/// while written. Returns the sha256.
pub fn tar_create(paths: &[String], out: &Path) -> Result<String, String> {
    let list = out.with_extension("list0");
    let mut body = Vec::new();
    for p in paths {
        body.extend_from_slice(p.trim_start_matches('/').as_bytes());
        body.push(0);
    }
    std::fs::write(&list, &body).map_err(|e| format!("write list: {e}"))?;
    let mut child = Command::new("tar")
        .args(["--numeric-owner", "--no-recursion", "--null", "-cpf", "-", "-C", "/", "-T"])
        .arg(&list)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("spawn tar: {e}"))?;
    let mut so = child.stdout.take().unwrap();
    let mut f = std::fs::File::create(out).map_err(|e| format!("create {}: {e}", out.display()))?;
    let mut h = Sha256::new();
    let mut buf = vec![0u8; 1 << 20];
    loop {
        let n = so.read(&mut buf).map_err(|e| format!("read tar: {e}"))?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
        f.write_all(&buf[..n]).map_err(|e| format!("write tar: {e}"))?;
    }
    f.sync_all().map_err(|e| format!("sync tar: {e}"))?;
    let o = child.wait_with_output().map_err(|e| format!("tar: {e}"))?;
    let _ = std::fs::remove_file(&list);
    if !o.status.success() {
        return Err(format!("tar -c failed: {}", String::from_utf8_lossy(&o.stderr).trim()));
    }
    Ok(crate::util::hex(&h.finalize()))
}

/// `tar -x` into `dir` (numeric owners, modes, links), the stored file hashed while it is streamed in (B6). Err on a
/// hash mismatch (`mismatch: ...`), a tar error or a disk error; the caller wipes what was written.
pub fn tar_extract(tar: &Path, dir: &Path, want: &str) -> Result<(), String> {
    let mut f = std::fs::File::open(tar).map_err(|e| format!("open {}: {e}", tar.display()))?;
    let mut child = Command::new("tar")
        .args(["--numeric-owner", "-xpf", "-", "-C"])
        .arg(dir)
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("spawn tar: {e}"))?;
    let mut si = child.stdin.take().unwrap();
    let mut h = Sha256::new();
    let mut buf = vec![0u8; 1 << 20];
    let mut write_err = None;
    loop {
        let n = match f.read(&mut buf) {
            Ok(n) => n,
            Err(e) => {
                write_err = Some(format!("read {}: {e}", tar.display()));
                break;
            }
        };
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
        if let Err(e) = si.write_all(&buf[..n]) {
            write_err = Some(format!("tar -x stopped reading: {e}"));
            break;
        }
    }
    drop(si);
    let o = child.wait_with_output().map_err(|e| format!("tar: {e}"))?;
    if !o.status.success() {
        let e = String::from_utf8_lossy(&o.stderr);
        return Err(format!("tar -x failed: {}", e.trim().lines().take(2).collect::<Vec<_>>().join(" / ")));
    }
    if let Some(e) = write_err {
        return Err(e);
    }
    let got = crate::util::hex(&h.finalize());
    if got != want {
        return Err(format!("mismatch: the tar's sha256 is {got}, the build recorded {want}"));
    }
    Ok(())
}

/// Publish a finished temp dir as `copies/<fk>`: atomic rename, then the verdict, last. Err("exists") when another
/// build already published this key (the temp dir is removed).
pub fn publish(tmp: &Path, dest: &Path, verdict: &Value) -> Result<(), String> {
    if let Some(p) = dest.parent() {
        std::fs::create_dir_all(p).map_err(|e| e.to_string())?;
    }
    if let Err(e) = std::fs::rename(tmp, dest) {
        let _ = std::fs::remove_dir_all(tmp);
        return Err(if dest.exists() { "exists".into() } else { format!("rename: {e}") });
    }
    write_json(&dest.join("verdict.json"), verdict).map_err(|e| format!("verdict: {e}"))
}

/// The verdict of a published copy, if it has one.
pub fn verdict(dir: &Path) -> Option<Value> {
    crate::util::read_json(&dir.join("verdict.json"))
}

/// An exclusive lock on the repository's store, held while a build runs (two builds at the same absolute paths would
/// trample each other's trees; the second waits, then finds the copy).
pub struct Lock(#[allow(dead_code)] std::fs::File);
pub fn lock(store: &Path) -> std::io::Result<Lock> {
    std::fs::create_dir_all(store)?;
    let f = std::fs::OpenOptions::new().create(true).truncate(false).write(true).open(store.join("build.lock"))?;
    use std::os::unix::io::AsRawFd;
    let rc = unsafe { libc::flock(f.as_raw_fd(), libc::LOCK_EX) };
    if rc != 0 {
        return Err(std::io::Error::last_os_error());
    }
    Ok(Lock(f))
}

/// Key inputs as stored next to a copy: env values hashed (the store may be read by others; the record keeps them).
pub fn redact_inputs(v: &Value) -> Value {
    let mut v = v.clone();
    if let Some(env) = v.get_mut("env").and_then(|e| e.as_object_mut()) {
        for (_, x) in env.iter_mut() {
            if let Some(s) = x.as_str() {
                if s != "<unset>" {
                    *x = json!(format!("sha256:{}", &sha256_hex(s.as_bytes())[..16]));
                }
            }
        }
    }
    v
}

/// Remove leftover temp dirs of dead builds (called under the lock).
pub fn sweep_tmp(store: &Path, kind: &str) {
    if let Ok(rd) = std::fs::read_dir(store.join(kind)) {
        for e in rd.flatten() {
            if e.file_name().to_string_lossy().starts_with("tmp-") {
                let _ = std::fs::remove_dir_all(e.path());
            }
        }
    }
}
