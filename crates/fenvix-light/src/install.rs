//! `fenvix-light install`: the gate, the lookup, the pre-state check, the restore with hash, the full-install
//! fallback (components 1, 4-7), and the job record.

use crate::job::{step1_on, step_env, Job};
use crate::key;
use crate::store;
use crate::util::{remove_any, secs, Env};
use serde_json::{json, Value};
use std::path::Path;
use std::time::Instant;

/// The copy roots the manifests walk: the repository (its `.git` left out except `.git/hooks`), the npm prefix, the
/// HOME state roots.
pub fn manifest_roots(job: &Job) -> (Vec<String>, Vec<String>, Vec<String>) {
    let mut roots = vec![job.root.clone()];
    if let Some(p) = &job.npm_prefix {
        roots.push(p.clone());
    }
    roots.extend(job.home_state.iter().cloned());
    (roots, vec![format!("{}/.git", job.root)], vec![format!("{}/.git/hooks", job.root)])
}

/// The lookup (component 4). Ok(copy dir, declared key, full key) or Err(reason, declared key, full key).
pub fn lookup(job: &Job, env: &Env) -> Result<(std::path::PathBuf, String, String), (String, String, String)> {
    let store = job.store();
    let root = job.root();
    let (dk, _) = key::declared(&job.repository, &job.install, &root, env);
    let Some(idx) = crate::util::read_json(&store::index_path(&store, "install", &dk)) else {
        return Err(("no index entry for the declared key (a lockfile, package.json, rc file, patch, command or tool changed, or no build yet)".into(), dk, String::new()));
    };
    let spec: key::KeySpec = match serde_json::from_value(idx.get("spec").cloned().unwrap_or(Value::Null)) {
        Ok(s) => s,
        Err(e) => return Err((format!("unreadable index entry: {e}"), dk, String::new())),
    };
    let (fk, inputs) = key::full(&dk, &spec, env);
    let dir = store::copy_dir(&store, "install", &fk);
    match store::verdict(&dir) {
        None => {
            // name what differs from the build's key, for the record (never values)
            let mut why = "no copy for the full key".to_string();
            if let Some(built) = idx.get("key").and_then(|k| k.as_str()) {
                if let Some(bi) = crate::util::read_json(&store::copy_dir(&store, "install", built).join("key_inputs.json")) {
                    let d = key::what_differs(&store::redact_inputs(&inputs), &bi);
                    if !d.is_empty() {
                        why = format!("no copy for the full key (differs in: {})", d.into_iter().take(8).collect::<Vec<_>>().join(", "));
                    }
                }
            }
            Err((why, dk, fk))
        }
        Some(v) if v.get("verdict").and_then(|x| x.as_str()) == Some("copy") => Ok((dir, dk, fk)),
        Some(v) => Err((format!("the copy's verdict is {}: {}", v["verdict"].as_str().unwrap_or("?"), v["reason"].as_str().unwrap_or("")), dk, fk)),
    }
}

/// B5: every copy root in the pre-state the source install started from.
pub fn prestate(job: &Job, copy: &Value) -> Result<(), String> {
    for p in copy["created_top"].as_array().into_iter().flatten().filter_map(|x| x.as_str()) {
        if std::fs::symlink_metadata(p).is_ok() {
            return Err(format!("pre-state (B5): {p} exists before the restore"));
        }
    }
    for h in &job.home_state {
        if std::fs::symlink_metadata(h).is_ok() {
            return Err(format!("pre-state (B5): the HOME state root {h} exists"));
        }
    }
    // D5: the build's pre-state has no npm prefix (its reset removes it); a prefix that exists now holds something an
    // earlier step put there, which the key does not see
    if let Some(p) = &job.npm_prefix {
        if std::fs::symlink_metadata(p).is_ok() {
            return Err(format!("pre-state (B5): the npm prefix {p} exists"));
        }
    }
    for c in &job.caches {
        if let Ok(mut rd) = std::fs::read_dir(c) {
            if rd.next().is_some() {
                return Err(format!("pre-state (B5): the cache {c} is not empty"));
            }
        }
    }
    Ok(())
}

/// Restore every tar (hash while extracting); on any error wipe every path the copy writes.
pub fn restore(dir: &Path, copy: &Value) -> Result<(), String> {
    for t in copy["tars"].as_array().into_iter().flatten() {
        let f = dir.join(t["file"].as_str().unwrap_or(""));
        if let Err(e) = store::tar_extract(&f, Path::new("/"), t["sha256"].as_str().unwrap_or("")) {
            wipe(copy);
            return Err(e);
        }
    }
    Ok(())
}

pub fn wipe(copy: &Value) {
    for p in copy["created_top"].as_array().into_iter().flatten().filter_map(|x| x.as_str()) {
        let _ = remove_any(Path::new(p));
    }
}

/// The job's own install, unchanged and untraced, with its own exit status (component 7). Returns (exit code as a
/// shell shows it, the signal that killed the command if any, seconds).
fn fallback(job: &Job, argv: &Option<Vec<String>>) -> (i32, Option<i32>, f64) {
    use std::os::unix::process::ExitStatusExt;
    let t = Instant::now();
    let (rc, sig) = match argv {
        Some(a) if !a.is_empty() => match std::process::Command::new(&a[0]).args(&a[1..]).status() {
            Ok(s) => (crate::util::exit_code(&s), s.signal()),
            Err(_) => (127, None),
        },
        _ => {
            let env = crate::util::proc_env();
            (crate::util::run_steps(&job.install_steps(), &job.root(), &env, None).0, None)
        }
    };
    (rc, sig, secs(t))
}

/// D7: the light path is taken only when the argv given is exactly the keyed command.
fn argv_is_keyed(job: &Job, argv: &Option<Vec<String>>) -> bool {
    match argv {
        None => true,
        Some(a) if a.is_empty() => true,
        Some(a) => {
            job.install.len() == 1
                && (a.join(" ") == job.install[0]
                    || (a.len() == 3 && a[0] == "bash" && a[1] == "-c" && a[2] == job.install[0]))
        }
    }
}

/// Exec the given command (or the job's install steps) as today's job does: same argv, same env, same exit code.
fn today(job: &Job, argv: &Option<Vec<String>>) -> i32 {
    use std::os::unix::process::CommandExt;
    match argv {
        Some(a) if !a.is_empty() => {
            let e = std::process::Command::new(&a[0]).args(&a[1..]).exec();
            eprintln!("fenvix-light: exec {}: {e}", a[0]);
            127
        }
        _ => {
            let env = crate::util::proc_env();
            crate::util::run_steps(&job.install_steps(), &job.root(), &env, None).0
        }
    }
}

pub fn cmd(job: &Job, argv: Option<Vec<String>>) -> i32 {
    if !step1_on() {
        return today(job, &argv);
    }
    let t0 = Instant::now();
    let env = step_env();
    job.write_env("install.env.json", &env);
    let sha = job.job_sha(&env);
    let mut rec = json!({ "sha": sha, "restore_hash": "n/a" });
    let mut seconds = serde_json::Map::new();
    let reason: String;
    let gate = crate::gate::frozen(&job.install);
    let mut restored = false;
    let keyed = argv_is_keyed(job, &argv);
    match gate {
        _ if !keyed => {
            reason = format!("the command given differs from JOB.json install (D7): it runs as given, with no copy: {}", argv.as_ref().map(|a| a.join(" ")).unwrap_or_default());
            rec["needs_build"] = json!(false);
        }
        Err(c) => {
            reason = format!("the install is not frozen (F-1): {c}");
            rec["needs_build"] = json!(false);
        }
        Ok(()) => {
            let tk = Instant::now();
            let lk = lookup(job, &env);
            seconds.insert("key".into(), json!(secs(tk)));
            match lk {
                Err((why, dk, fk)) => {
                    reason = why;
                    rec["declared_key"] = json!(dk);
                    rec["full_key"] = json!(fk);
                    rec["needs_build"] = json!(true);
                }
                Ok((dir, dk, fk)) => {
                    rec["declared_key"] = json!(dk);
                    rec["full_key"] = json!(fk);
                    let copy = crate::util::read_json(&dir.join("copy.json")).unwrap_or(Value::Null);
                    let tp = Instant::now();
                    let pre = prestate(job, &copy);
                    seconds.insert("prestate".into(), json!(secs(tp)));
                    match pre {
                        Err(e) => {
                            reason = e;
                            rec["needs_build"] = json!(false);
                        }
                        Ok(()) => {
                            let tr = Instant::now();
                            let r = restore(&dir, &copy);
                            seconds.insert("restore".into(), json!(secs(tr)));
                            match r {
                                Ok(()) => {
                                    restored = true;
                                    reason = String::new();
                                    rec["restore_hash"] = json!("ok");
                                }
                                Err(e) => {
                                    rec["restore_hash"] = json!(if e.starts_with("mismatch") { "mismatch" } else { "not checked: the restore stopped" });
                                    reason = format!("restore failed, every written path wiped: {e}");
                                    rec["needs_build"] = json!(false);
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    let mut signal = None;
    let exit = if restored {
        0
    } else {
        let (rc, sig, s) = fallback(job, &argv);
        seconds.insert("install".into(), json!(s));
        signal = sig;
        rc
    };
    seconds.insert("total".into(), json!(secs(t0)));
    rec["result"] = json!(if restored { "restored" } else { "full_install" });
    rec["reason"] = json!(reason);
    rec["exit"] = json!(exit);
    rec["seconds"] = Value::Object(seconds);
    rec["summary"] = json!(if restored { "preparation reused".to_string() } else { format!("full install: {reason}") });
    if let Some(sig) = signal {
        rec["signal"] = json!(sig);
    }
    job.write_rec("install.json", &rec);
    if let Some(sig) = signal {
        // D6: the install was killed by a signal: the caller sees the same signal (as with exec, switch off)
        unsafe {
            libc::signal(sig, libc::SIG_DFL);
            libc::raise(sig);
        }
    }
    exit
}
