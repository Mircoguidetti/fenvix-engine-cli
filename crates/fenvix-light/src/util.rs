//! Small shared helpers: hashing, canonical JSON, atomic writes, running commands.

use serde_json::Value;
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::io::Read;
use std::path::Path;
use std::process::{Command, Stdio};
use std::time::Instant;

pub type Env = BTreeMap<String, String>;

pub fn sha256_hex(b: &[u8]) -> String {
    hex(&Sha256::digest(b))
}

pub fn hex(b: &[u8]) -> String {
    const H: &[u8; 16] = b"0123456789abcdef";
    let mut s = String::with_capacity(b.len() * 2);
    for x in b {
        s.push(H[(x >> 4) as usize] as char);
        s.push(H[(x & 15) as usize] as char);
    }
    s
}

pub fn sha256_file(p: &Path) -> std::io::Result<String> {
    let mut f = std::fs::File::open(p)?;
    let mut h = Sha256::new();
    let mut buf = vec![0u8; 1 << 20];
    loop {
        let n = f.read(&mut buf)?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
    }
    Ok(hex(&h.finalize()))
}

/// Canonical JSON: object keys sorted at every level, no whitespace (independent of serde_json's map order feature).
pub fn canon(v: &Value) -> String {
    let mut s = String::new();
    canon_into(v, &mut s);
    s
}

fn canon_into(v: &Value, s: &mut String) {
    match v {
        Value::Object(m) => {
            let mut keys: Vec<&String> = m.keys().collect();
            keys.sort();
            s.push('{');
            for (i, k) in keys.iter().enumerate() {
                if i > 0 {
                    s.push(',');
                }
                s.push_str(&serde_json::to_string(k).unwrap());
                s.push(':');
                canon_into(&m[*k], s);
            }
            s.push('}');
        }
        Value::Array(a) => {
            s.push('[');
            for (i, x) in a.iter().enumerate() {
                if i > 0 {
                    s.push(',');
                }
                canon_into(x, s);
            }
            s.push(']');
        }
        other => s.push_str(&serde_json::to_string(other).unwrap()),
    }
}

/// sha256 of the canonical JSON.
pub fn canon_key(v: &Value) -> String {
    sha256_hex(canon(v).as_bytes())
}

pub fn write_atomic(p: &Path, bytes: &[u8], mode: u32) -> std::io::Result<()> {
    use std::os::unix::fs::OpenOptionsExt;
    if let Some(d) = p.parent() {
        std::fs::create_dir_all(d)?;
    }
    let tmp = p.with_file_name(format!(
        ".{}.tmp-{}-{}",
        p.file_name().unwrap().to_string_lossy(),
        std::process::id(),
        nanos()
    ));
    {
        use std::io::Write;
        let mut f = std::fs::OpenOptions::new().write(true).create_new(true).mode(mode).open(&tmp)?;
        f.write_all(bytes)?;
        f.sync_all()?;
    }
    std::fs::rename(&tmp, p)
}

pub fn write_json(p: &Path, v: &Value) -> std::io::Result<()> {
    write_atomic(p, serde_json::to_string_pretty(v).unwrap().as_bytes(), 0o644)
}

pub fn read_json(p: &Path) -> Option<Value> {
    let b = std::fs::read(p).ok()?;
    serde_json::from_slice(&b).ok()
}

pub fn nanos() -> u128 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_nanos()).unwrap_or(0)
}

pub fn secs(t: Instant) -> f64 {
    (t.elapsed().as_secs_f64() * 1000.0).round() / 1000.0
}

/// Run one shell step as a GitHub `run:` step runs it (`bash --noprofile --norc -eo pipefail -c`), with exactly
/// `env`. Output goes to `log` when given, else it is inherited. Returns the exit code (-1: killed or not started).
pub fn run_step(cmd: &str, cwd: &Path, env: &Env, log: Option<&Path>) -> i32 {
    let mut c = Command::new("bash");
    c.args(["--noprofile", "--norc", "-eo", "pipefail", "-c", cmd]).current_dir(cwd).env_clear().envs(env).stdin(Stdio::null());
    if let Some(l) = log {
        if let Some(d) = l.parent() {
            let _ = std::fs::create_dir_all(d);
        }
        let f = std::fs::OpenOptions::new().create(true).append(true).open(l);
        match f {
            Ok(f) => {
                use std::io::Write;
                let mut f2 = f.try_clone().unwrap();
                let _ = writeln!(f2, "\n$ {cmd}");
                c.stdout(f.try_clone().unwrap()).stderr(f);
            }
            Err(_) => {
                c.stdout(Stdio::null()).stderr(Stdio::null());
            }
        }
    }
    match c.status() {
        Ok(s) => exit_code(&s),
        Err(_) => -1,
    }
}

/// Run steps in order; stop at the first failure. Returns (exit code, seconds).
pub fn run_steps(cmds: &[(String, String)], root: &Path, env: &Env, log: Option<&Path>) -> (i32, f64) {
    let t = Instant::now();
    for (cmd, cwd) in cmds {
        let wd = if cwd.is_empty() { root.to_path_buf() } else { root.join(cwd) };
        let rc = run_step(cmd, &wd, env, log);
        if rc != 0 {
            return (rc, secs(t));
        }
    }
    (0, secs(t))
}

/// Output of a short command (trimmed stdout), or "ERR <stderr tail>".
pub fn cmd_out(prog: &str, args: &[&str], env: &Env, cwd: &Path) -> String {
    match Command::new(prog).args(args).env_clear().envs(env).current_dir(cwd).stdin(Stdio::null()).output() {
        Ok(o) if o.status.success() => String::from_utf8_lossy(&o.stdout).trim().to_string(),
        Ok(o) => {
            let e = String::from_utf8_lossy(&o.stderr);
            format!("ERR {}", e.trim().chars().rev().take(200).collect::<String>().chars().rev().collect::<String>())
        }
        Err(e) => format!("ERR {e}"),
    }
}

/// The process environment, lossily decoded.
pub fn proc_env() -> Env {
    std::env::vars_os().map(|(k, v)| (k.to_string_lossy().into_owned(), v.to_string_lossy().into_owned())).collect()
}

/// Remove a path whatever it is (file, link, directory tree). Missing is fine.
pub fn remove_any(p: &Path) -> std::io::Result<()> {
    match std::fs::symlink_metadata(p) {
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(e) => Err(e),
        Ok(m) if m.is_dir() => std::fs::remove_dir_all(p),
        Ok(_) => std::fs::remove_file(p),
    }
}

/// Remove everything inside a directory, keep the directory (it may be a mount point).
pub fn empty_dir(p: &Path) -> std::io::Result<()> {
    let rd = match std::fs::read_dir(p) {
        Ok(r) => r,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(e) => return Err(e),
    };
    for e in rd {
        remove_any(&e?.path())?;
    }
    Ok(())
}

/// `a` is `b` or lies under it.
pub fn under(a: &str, b: &str) -> bool {
    if b == "/" {
        return a.starts_with('/');
    }
    a == b || (a.starts_with(b) && a.as_bytes().get(b.len()) == Some(&b'/'))
}

/// An exit status as a shell shows it: the code, or 128 + the signal that killed the process (D6).
pub fn exit_code(s: &std::process::ExitStatus) -> i32 {
    use std::os::unix::process::ExitStatusExt;
    match (s.code(), s.signal()) {
        (Some(c), _) => c,
        (None, Some(sig)) => 128 + sig,
        _ => -1,
    }
}
