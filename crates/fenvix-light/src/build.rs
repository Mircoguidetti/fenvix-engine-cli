//! `fenvix-light build`: after the job (B2), on a miss, at the same absolute paths. A clean tree at the job's sha;
//! #1 untraced, tarred right after; #T traced; #2 with the F-1h names changed; #3 the same env; the restore check;
//! the verdict rules (F-1, F-1c, F-1f, F-1i, F-1h, P-B3, P-B5); the atomic store (component 8). Then the database
//! (component 9, `db::build`).

use crate::fsx::{diff, manifest, Manifest};
use crate::install::manifest_roots;
use crate::job::{may_build, step1_on, Job};
use crate::key::{self, KeySpec};
use crate::store;
use crate::trace;
use crate::util::{remove_any, run_steps, secs, under, Env};
use serde_json::{json, Value};
use std::collections::BTreeSet;
use std::path::Path;
use std::time::Instant;

/// The pre-state of F-1d at the same absolute paths: the job's commit, no untracked or ignored file, `.git/hooks` as
/// a checkout leaves it (only `*.sample`), no HOME state root, empty caches, no npm prefix.
pub fn reset_tree(job: &Job, sha: &str, env: &Env) -> Result<(), String> {
    let root = job.root();
    for args in [vec!["checkout", "-q", "--force", sha], vec!["clean", "-qffdx"]] {
        let o = std::process::Command::new("git").arg("-C").arg(&root).args(&args).env_clear().envs(env).output().map_err(|e| e.to_string())?;
        if !o.status.success() {
            return Err(format!("git {}: {}", args.join(" "), String::from_utf8_lossy(&o.stderr).trim()));
        }
    }
    if let Ok(rd) = std::fs::read_dir(root.join(".git/hooks")) {
        for e in rd.flatten() {
            if !e.file_name().to_string_lossy().ends_with(".sample") {
                let _ = remove_any(&e.path());
            }
        }
    }
    for p in job.home_state.iter().chain(job.caches.iter()).chain(job.npm_prefix.iter()) {
        remove_any(Path::new(p)).map_err(|e| format!("remove {p}: {e}"))?;
    }
    Ok(())
}

fn mani(job: &Job) -> Manifest {
    let (r, s, k) = manifest_roots(job);
    manifest(&r, &s, &k)
}

fn first(v: &[String], n: usize) -> String {
    let mut s = v.iter().take(n).cloned().collect::<Vec<_>>().join(", ");
    if v.len() > n {
        s.push_str(&format!(" (+{} more)", v.len() - n));
    }
    s
}

pub fn cmd(job: &Job) -> i32 {
    if !step1_on() {
        return 0;
    }
    let t0 = Instant::now();
    let mut rec = json!({});
    let ienv = job.read_env("install.env.json");
    let irec = job.read_rec("install.json");
    let env_for_event = ienv.clone().or_else(|| job.read_env("dbsetup.env.json")).unwrap_or_default();
    if let Err(why) = may_build(job, &env_for_event) {
        rec["built"] = json!(false);
        rec["reason"] = json!(why);
        job.write_rec("build.json", &rec);
        return 0;
    }
    let st = job.store();
    let _lock = match store::lock(&st) {
        Ok(l) => l,
        Err(e) => {
            rec["built"] = json!(false);
            rec["reason"] = json!(format!("cannot lock the store: {e}"));
            job.write_rec("build.json", &rec);
            return 0;
        }
    };
    store::sweep_tmp(&st, "install");
    store::sweep_tmp(&st, "db");
    let mut built = false;
    let mut reasons = vec![];
    match (ienv, irec) {
        (Some(env), Some(ir)) => {
            if ir["result"] == "restored" || ir["needs_build"] == false {
                reasons.push(format!("install: nothing to build ({})", if ir["result"] == "restored" { "the job restored a copy".to_string() } else { ir["reason"].as_str().unwrap_or("").to_string() }));
            } else {
                let sha = ir["sha"].as_str().unwrap_or("HEAD").to_string();
                let r = build_install(job, &env, &sha);
                built |= r["built"] == true;
                rec["install"] = r;
            }
        }
        _ => reasons.push("install: no install record for this job".into()),
    }
    if job.service.is_some() {
        match (job.read_env("dbsetup.env.json"), job.read_rec("dbsetup.json")) {
            (Some(env), Some(dr)) => {
                if dr["result"] == "restored" {
                    reasons.push("db: nothing to build (the job restored a copy)".into());
                } else {
                    let sha = job.read_rec("install.json").and_then(|r| r["sha"].as_str().map(String::from)).unwrap_or_else(|| job.job_sha(&env));
                    let r = crate::db::build(job, &env, &sha);
                    built |= r["built"] == true;
                    rec["db"] = r;
                }
            }
            _ => reasons.push("db: no dbsetup record for this job".into()),
        }
    }
    rec["built"] = json!(built);
    rec["reason"] = json!(reasons.join("; "));
    rec["build_s"] = json!(secs(t0));
    job.write_rec("build.json", &rec);
    0
}

fn build_install(job: &Job, env: &Env, sha: &str) -> Value {
    let st = job.store();
    let root = job.root();
    let logd = Path::new(&job.record).join("build-logs");
    let mut sec = serde_json::Map::new();
    let mut out = json!({ "built": false });
    if let Err(c) = crate::gate::frozen(&job.install) {
        out["reason"] = json!(format!("not frozen: {c}"));
        return out;
    }
    if let Err(e) = reset_tree(job, sha, env) {
        out["reason"] = json!(format!("cannot reset the tree: {e}"));
        return out;
    }
    let (dk, _) = key::declared(&job.repository, &job.install, &root, env);
    // a copy (or a verdict) for this key already: nothing to build
    if let Some(idx) = crate::util::read_json(&store::index_path(&st, "install", &dk)) {
        if let Ok(spec) = serde_json::from_value::<KeySpec>(idx["spec"].clone()) {
            let (fk, _) = key::full(&dk, &spec, env);
            if let Some(v) = store::verdict(&store::copy_dir(&st, "install", &fk)) {
                out["reason"] = json!("a verdict exists for this key: nothing built");
                out["verdict"] = v["verdict"].clone();
                out["key"] = json!(fk);
                return out;
            }
        }
    }
    let steps = job.install_steps();
    let tm = Instant::now();
    let pre = mani(job);
    let mut man_s = secs(tm);
    // #1: untraced, the copy's source, tarred right after (B3)
    let (rc1, s1) = run_steps(&steps, &root, env, Some(&logd.join("install-1.log")));
    sec.insert("install_1".into(), json!(s1));
    if rc1 != 0 {
        out["reason"] = json!(format!("install #1 failed (exit {rc1}); nothing stored"));
        let _ = reset_tree(job, sha, env);
        return out;
    }
    let tm = Instant::now();
    let post1 = mani(job);
    man_s += secs(tm);
    let mut reasons: Vec<String> = vec![];
    let changed = diff(&pre, &post1);
    let modified: Vec<String> = changed.iter().filter(|p| pre.contains_key(*p)).cloned().collect();
    if !modified.is_empty() {
        reasons.push(format!("the install changes or removes paths that exist before it: {}", first(&modified, 5)));
    }
    let new: Vec<String> = changed.iter().filter(|p| !pre.contains_key(*p)).cloned().collect();
    let newset: BTreeSet<&String> = new.iter().collect();
    let created_top: Vec<String> = new
        .iter()
        .filter(|p| {
            let parent = Path::new(p.as_str()).parent().map(|x| x.display().to_string()).unwrap_or_default();
            !newset.contains(&parent)
        })
        .cloned()
        .collect();
    let tmp = match store::temp_dir(&st, "install") {
        Ok(t) => t,
        Err(e) => {
            out["reason"] = json!(format!("store: {e}"));
            return out;
        }
    };
    let tt = Instant::now();
    let (roots, _, _) = manifest_roots(job);
    let mut tars = vec![];
    for (i, r) in roots.iter().enumerate() {
        let group: Vec<String> = new.iter().filter(|p| under(p, r)).cloned().collect();
        if group.is_empty() {
            continue;
        }
        let f = format!("{i}.tar");
        match store::tar_create(&group, &tmp.join(&f)) {
            Ok(h) => tars.push(json!({ "file": f, "root": r, "sha256": h, "paths": group.len() })),
            Err(e) => {
                let _ = std::fs::remove_dir_all(&tmp);
                out["reason"] = json!(format!("tar: {e}"));
                return out;
            }
        }
    }
    sec.insert("tar".into(), json!(secs(tt)));
    // #T: traced (strace + hook), the read set only (B3)
    if let Err(e) = reset_tree(job, sha, env) {
        let _ = std::fs::remove_dir_all(&tmp);
        out["reason"] = json!(format!("reset failed between the build's installs (L5): {e}"));
        return out;
    }
    let hook = trace::hook_file(&st).unwrap_or_default();
    let tdir = tmp.join("trace");
    let tr = trace::run(&steps, &root, env, &tdir, &hook, &logd.join("install-T.log"));
    sec.insert("install_T".into(), json!(tr.secs));
    if tr.exit != 0 {
        reasons.push(format!("the traced install #T failed (exit {})", tr.exit));
    }
    if let Some(e) = &tr.parse_error {
        reasons.push(format!("no trace (L4): {e}"));
    }
    let tm = Instant::now();
    let post_t = mani(job);
    man_s += secs(tm);
    let allowed: Vec<String> = roots.iter().cloned().chain(job.caches.iter().cloned()).chain([tdir.display().to_string(), format!("{}/.git/hooks", job.root)]).collect();
    let denied = vec![format!("{}/.git", job.root)];
    let outside = trace::writes_outside(&tr.parsed, &allowed, &denied);
    // #2: every F-1h name changed; #3: the same env
    if let Err(e) = reset_tree(job, sha, env) {
        let _ = std::fs::remove_dir_all(&tmp);
        out["reason"] = json!(format!("reset failed between the build's installs (L5): {e}"));
        return out;
    }
    let (rc2, s2) = run_steps(&steps, &root, &key::f1h_changed(env), Some(&logd.join("install-2.log")));
    sec.insert("install_2".into(), json!(s2));
    // L2: a per-run value written into HOME state by #2 (the changed values carry the marker) fails the proof even
    // when the file is in the #1/#3 noise
    let marked = files_holding(&job.home_state, key::F1H_MARK.as_bytes());
    let tm = Instant::now();
    let post2 = mani(job);
    man_s += secs(tm);
    if let Err(e) = reset_tree(job, sha, env) {
        let _ = std::fs::remove_dir_all(&tmp);
        out["reason"] = json!(format!("reset failed between the build's installs (L5): {e}"));
        return out;
    }
    let (rc3, s3) = run_steps(&steps, &root, env, Some(&logd.join("install-3.log")));
    sec.insert("install_3".into(), json!(s3));
    let tm = Instant::now();
    let post3 = mani(job);
    man_s += secs(tm);
    if rc3 != 0 {
        reasons.push(format!("install #3 failed (exit {rc3})"));
    }
    // the restore into a clean tree
    if let Err(e) = reset_tree(job, sha, env) {
        let _ = std::fs::remove_dir_all(&tmp);
        out["reason"] = json!(format!("reset failed between the build's installs (L5): {e}"));
        return out;
    }
    let copy = json!({ "tars": tars, "created_top": created_top, "paths": new.len() });
    let tr0 = Instant::now();
    let restore_ok = crate::install::restore(&tmp, &copy);
    sec.insert("restore".into(), json!(secs(tr0)));
    let tm = Instant::now();
    let post_r = mani(job);
    man_s += secs(tm);
    let restore_diff = diff(&post1, &post_r);
    match restore_ok {
        Err(e) => reasons.push(format!("the restore check failed: {e}")),
        Ok(()) if !restore_diff.is_empty() => reasons.push(format!("the restored copy differs from #1 in {} paths: {}", restore_diff.len(), first(&restore_diff, 5))),
        Ok(()) => {}
    }
    // F-1i: the noise of two fresh installs with the same env, allowed only in HOME state
    let noise = diff(&post1, &post3);
    let in_tree: Vec<String> = noise.iter().filter(|p| !job.home_state.iter().any(|h| under(p, h))).cloned().collect();
    if !in_tree.is_empty() {
        reasons.push(format!("two fresh installs (#1, #3) differ inside the tree (F-1i, F-1f): {}", first(&in_tree, 5)));
    }
    let nset: BTreeSet<&String> = noise.iter().collect();
    let t_extra: Vec<String> = diff(&post1, &post_t).into_iter().filter(|p| !nset.contains(p)).collect();
    if !t_extra.is_empty() {
        reasons.push(format!("#T differs from #1 (P-B5): {}", first(&t_extra, 5)));
    }
    let p_extra: Vec<String> = diff(&post1, &post2).into_iter().filter(|p| !nset.contains(p)).collect();
    let proof = rc2 == 0 && p_extra.is_empty() && marked.is_empty();
    // P-B3 and F-1c
    let locks = crate::lockfile::read(&root, &key::declared_files(&root, env), env);
    let net = trace::judge_net(&tr, env, &locks, &[]);
    reasons.extend(net.offenses.iter().take(5).cloned());
    if !outside.is_empty() {
        reasons.push(format!("a write outside the copy roots (F-1c, FM15): {}", first(&outside, 5)));
    }
    // the key, over the clean tree
    if let Err(e) = reset_tree(job, sha, env) {
        let _ = std::fs::remove_dir_all(&tmp);
        out["reason"] = json!(format!("reset failed between the build's installs (L5): {e}"));
        return out;
    }
    let mut excluded: Vec<String> = created_top.clone();
    excluded.extend(job.home_state.iter().cloned());
    excluded.extend(job.caches.iter().cloned());
    excluded.extend(job.npm_prefix.iter().cloned());
    excluded.push(hook.display().to_string());
    excluded.push(tdir.display().to_string());
    excluded.push(st.display().to_string());
    let reads: Vec<String> = trace::keyed_reads(&tr.parsed, &excluded).into_keys().collect();
    let unset_read: Vec<String> = trace::env_names_read(&tr.hook).into_iter().filter(|n| !env.contains_key(n)).collect();
    let spec = KeySpec {
        reads,
        unset_read,
        f1h_dropped: proof,
        pins: net.pins.clone(),
        roots: json!({ "root": job.root, "npm_prefix": job.npm_prefix, "home_state": job.home_state, "caches": job.caches }),
    };
    let tk = Instant::now();
    let (fk, inputs) = key::full(&dk, &spec, env);
    sec.insert("key".into(), json!(secs(tk)));
    sec.insert("manifests".into(), json!((man_s * 1000.0).round() / 1000.0));
    let verdict = if reasons.is_empty() { "copy" } else { "full_install" };
    let reason = reasons.join("; ");
    let env_names: Vec<String> = key::env_part(env, &spec.unset_read, proof).into_keys().collect();
    let _ = std::fs::remove_dir_all(&tdir);
    if verdict != "copy" {
        for t in copy["tars"].as_array().into_iter().flatten() {
            let _ = std::fs::remove_file(tmp.join(t["file"].as_str().unwrap_or("")));
        }
    }
    let _ = crate::util::write_json(&tmp.join("copy.json"), &copy);
    let _ = crate::util::write_json(&tmp.join("key_inputs.json"), &store::redact_inputs(&inputs));
    let v = json!({ "verdict": verdict, "reason": reason, "f1h_proof": if proof { "passed" } else { "failed" }, "sha": sha });
    let dest = store::copy_dir(&st, "install", &fk);
    let published = match store::publish(&tmp, &dest, &v) {
        Ok(()) => "published",
        Err(e) if e == "exists" => "exists",
        Err(e) => {
            out["reason"] = json!(format!("store: {e}"));
            return out;
        }
    };
    let _ = crate::util::write_json(&store::index_path(&st, "install", &dk), &json!({ "spec": spec, "key": fk }));
    out["built"] = json!(published == "published");
    out["store"] = json!(published);
    out["verdict"] = json!(verdict);
    out["reason"] = json!(reason);
    out["key"] = json!(fk);
    out["declared_key"] = json!(dk);
    out["f1h_proof"] = json!(if proof { "passed" } else { "failed" });
    out["f1h_proof_extra"] = json!(p_extra.iter().take(10).collect::<Vec<_>>());
    out["f1h_proof_marked"] = json!(marked.iter().take(10).collect::<Vec<_>>());
    out["noise"] = json!(noise.iter().take(20).collect::<Vec<_>>());
    out["noise_paths"] = json!(noise.len());
    out["t_extra"] = json!(t_extra.iter().take(20).collect::<Vec<_>>());
    out["restore_equal_paths"] = json!(restore_diff.len());
    out["copy_paths"] = json!(new.len());
    out["reads_keyed"] = json!(spec.reads.len());
    out["env_names"] = json!(env_names);
    out["unset_read"] = json!(spec.unset_read);
    out["net"] = json!({ "requests": net.requests, "registry_requests": net.registry_requests, "pins": net.pins, "offenses": net.offenses });
    out["writes_outside"] = json!(outside.iter().take(20).collect::<Vec<_>>());
    out["seconds"] = Value::Object(sec);
    out
}

/// Files under the roots whose bytes contain `needle`.
fn files_holding(roots: &[String], needle: &[u8]) -> Vec<String> {
    fn walk(p: &Path, needle: &[u8], out: &mut Vec<String>) {
        let Ok(m) = std::fs::symlink_metadata(p) else { return };
        if m.is_dir() {
            if let Ok(rd) = std::fs::read_dir(p) {
                for e in rd.flatten() {
                    walk(&e.path(), needle, out);
                }
            }
        } else if m.is_file() {
            if let Ok(b) = std::fs::read(p) {
                if b.windows(needle.len()).any(|w| w == needle) {
                    out.push(p.display().to_string());
                }
            }
        }
    }
    let mut out = vec![];
    for r in roots {
        walk(Path::new(r), needle, &mut out);
    }
    out.sort();
    out
}
