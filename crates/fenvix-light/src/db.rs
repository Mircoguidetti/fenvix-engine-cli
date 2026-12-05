//! The database copy (component 9; F-2, F-2b, P-B4, P-I1). `dbsetup` owns the PostgreSQL start on the copy path: it
//! never writes into a running server's directory. The fingerprint is a Rust port of `svcfp.py`'s canon (over
//! `fp2.sh`'s items), checked against it on one server (`tests/db.rs`).

use crate::job::{may_build, step1_on, step_env, Job, Service};
use crate::key::{self, KeySpec};
use crate::md5::md5_hex;
use crate::store;
use crate::trace;
use crate::util::{canon_key, cmd_out, secs, under, Env};
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::Instant;

/// F-2b's named noise: the catalog items two fresh loads may differ in (the SCRAM salt of a role's password). Any
/// other differing item fails the copy (the db analogue of F-1f's named lines).
pub const NAMED_NOISE: [&str; 1] = ["pg_authid"];

fn as_user(svc: &Service, prog: &str, args: &[String]) -> Command {
    let mut c = Command::new(if Path::new("/usr/sbin/runuser").exists() { "/usr/sbin/runuser" } else { "/sbin/runuser" });
    c.arg("-u").arg(&svc.os_user).arg("--").arg(Path::new(&svc.bin).join(prog)).args(args);
    c.env_clear().env("PATH", "/usr/sbin:/usr/bin:/sbin:/bin").env("LANG", "C.UTF-8").stdin(std::process::Stdio::null());
    c
}

fn run_quiet(mut c: Command) -> Result<(), String> {
    let o = c.output().map_err(|e| e.to_string())?;
    if o.status.success() {
        Ok(())
    } else {
        Err(format!("{}{}", String::from_utf8_lossy(&o.stdout).trim(), String::from_utf8_lossy(&o.stderr).trim()))
    }
}

fn logfile(svc: &Service) -> String {
    format!("/tmp/fenvix-light-pg-{}.log", svc.port)
}

/// Stop the service on its data directory. Err when a server may still run there (L7): `pg_ctl stop` failed and
/// `postmaster.pid` is still present. The caller then never touches the directory.
pub fn stop(svc: &Service) -> Result<(), String> {
    let pid = Path::new(&svc.data).join("postmaster.pid");
    if pid.exists() {
        let r = run_quiet(as_user(svc, "pg_ctl", &["-D".into(), svc.data.clone(), "-m".into(), "fast".into(), "-w".into(), "-t".into(), "60".into(), "stop".into()]));
        if pid.exists() {
            // R2-4: refuse only when a server really runs there: the pid is alive and is a postgres process of this
            // data directory. A dead (or reused) pid is a stale file: remove it and go on.
            let n: Option<i32> = std::fs::read_to_string(&pid).ok().and_then(|t| t.lines().next().and_then(|l| l.trim().parse().ok()));
            if let Some(n) = n.filter(|n| *n > 0) {
                if server_of(n, &svc.data) {
                    return Err(format!("the service did not stop (L7), its directory is left as it is: {}", r.err().unwrap_or_default().trim()));
                }
            }
            std::fs::remove_file(&pid).map_err(|e| format!("remove the stale postmaster.pid: {e}"))?;
        }
    }
    Ok(())
}

/// Process `pid` is alive and is a postgres server whose working directory is `data` (postgres runs in its data
/// directory).
fn server_of(pid: i32, data: &str) -> bool {
    let alive = unsafe { libc::kill(pid, 0) } == 0 || std::io::Error::last_os_error().raw_os_error() == Some(libc::EPERM);
    if !alive {
        return false;
    }
    let cmd = std::fs::read(format!("/proc/{pid}/cmdline")).unwrap_or_default();
    let first = cmd.split(|c| *c == 0).next().unwrap_or(&[]);
    let name = String::from_utf8_lossy(first);
    let is_pg = name.ends_with("postgres") || name.ends_with("postmaster") || String::from_utf8_lossy(&cmd).starts_with("postgres");
    let cwd = std::fs::read_link(format!("/proc/{pid}/cwd")).ok();
    let want = std::fs::canonicalize(data).ok();
    is_pg && cwd.is_some() && cwd == want
}

/// An empty data directory owned by the service user (a mount point is kept and emptied).
fn clear(svc: &Service) -> Result<(), String> {
    stop(svc)?;
    let d = Path::new(&svc.data);
    crate::util::empty_dir(d).map_err(|e| format!("empty {}: {e}", d.display()))?;
    std::fs::create_dir_all(d).map_err(|e| e.to_string())?;
    let o = Command::new("chown").arg(format!("{}:", svc.os_user)).arg(d).output().map_err(|e| e.to_string())?;
    if !o.status.success() {
        return Err(String::from_utf8_lossy(&o.stderr).into());
    }
    let _ = Command::new("chmod").arg("0700").arg(d).output();
    Ok(())
}

/// initdb as the `postgres` image's entrypoint does it: the superuser `POSTGRES_USER` (the service's user), its
/// password from `POSTGRES_PASSWORD` set at init (a SCRAM verifier with a fresh salt: F-2b's pg_authid noise).
pub fn init(svc: &Service) -> Result<(), String> {
    clear(svc)?;
    let mut args: Vec<String> = vec!["-D".into(), svc.data.clone(), "-U".into(), svc.user.clone(), "-A".into(), "trust".into()];
    let pw = svc.env.get("POSTGRES_PASSWORD").cloned();
    let pwfile = format!("/tmp/fenvix-light-pw-{}-{}", svc.port, std::process::id());
    if let Some(p) = &pw {
        // L8: readable by the service user only
        crate::util::write_atomic(Path::new(&pwfile), format!("{p}\n").as_bytes(), 0o600).map_err(|e| e.to_string())?;
        let o = Command::new("chown").arg(format!("{}:", svc.os_user)).arg(&pwfile).output().map_err(|e| e.to_string())?;
        if !o.status.success() {
            let _ = std::fs::remove_file(&pwfile);
            return Err(format!("chown the password file: {}", String::from_utf8_lossy(&o.stderr).trim()));
        }
        args.push(format!("--pwfile={pwfile}"));
    }
    let r = run_quiet(as_user(svc, "initdb", &args)).map_err(|e| format!("initdb: {e}"));
    let _ = std::fs::remove_file(&pwfile);
    r
}

/// After the first start, as the image's entrypoint: `POSTGRES_DB` is created when it is not the user's default.
fn image_db(svc: &Service) -> Result<(), String> {
    if let Some(db) = svc.env.get("POSTGRES_DB") {
        if db != "postgres" {
            // the image creates it from the `postgres` database, which initdb always makes
            let exists = psql(svc, "postgres", &format!("select 1 from pg_database where datname = '{}'", db.replace('\'', "''")))?;
            if exists.trim().is_empty() {
                psql(svc, "postgres", &format!("CREATE DATABASE \"{}\"", db.replace('"', "\"\""))).map(|_| ())?;
            }
        }
    }
    Ok(())
}

pub fn start(svc: &Service) -> Result<(), String> {
    let opts = format!("-p {} -k /tmp -c listen_addresses=127.0.0.1", svc.port);
    let lf = logfile(svc);
    let _ = std::fs::remove_file(&lf);
    run_quiet(as_user(svc, "pg_ctl", &["-D".into(), svc.data.clone(), "-o".into(), opts, "-w".into(), "-t".into(), "60".into(), "-l".into(), lf, "start".into()]))
        .map_err(|e| format!("start: {e}"))
}

/// A fresh service with the setup steps (today's job, and every full load).
fn fresh_load(job: &Job, svc: &Service, env: &Env, log: Option<&Path>) -> (i32, String) {
    if let Err(e) = init(svc) {
        return (1, e); // nothing of ours runs: never stop again here (L7: the directory may hold a live server)
    }
    if let Err(e) = start(svc).and_then(|_| image_db(svc)) {
        let _ = stop(svc);
        return (1, e);
    }
    let (rc, _) = crate::util::run_steps(&job.setup_steps(), &job.root(), env, log);
    (rc, String::new())
}

// ---------------------------------------------------------------- the fingerprint (port of svcfp.py canon)

fn psql(svc: &Service, db: &str, sql: &str) -> Result<String, String> {
    let o = Command::new(Path::new(&svc.bin).join("psql"))
        .args(["-h", "127.0.0.1", "-p", &svc.port.to_string(), "-U", &svc.user, "-d", db, "-qAtX", "-c", sql])
        .env_clear()
        .env("PATH", "/usr/bin:/bin")
        .env("PGPASSWORD", "x")
        .output()
        .map_err(|e| e.to_string())?;
    if !o.status.success() {
        return Err(String::from_utf8_lossy(&o.stderr).trim().to_string());
    }
    Ok(String::from_utf8_lossy(&o.stdout).into_owned())
}

fn gen_sql(sdb: &str) -> String {
    format!(
        "select string_agg(q, ' union all ') from (
 select format('select %L||%L||md5(coalesce(string_agg(t::text, %L order by t.ctid),%L)) from %s t', c.oid::regclass::text, ' ', '|', '', c.oid::regclass) q
   from pg_class c join pg_namespace n on n.oid=c.relnamespace
  where c.relkind in ('r','m') and n.nspname not in ('pg_catalog','information_schema','pg_toast') and c.relpersistence='p'
 union all
 select format('select %L||%L||last_value::text||is_called::text from %s', c.oid::regclass::text, ' ', c.oid::regclass)
   from pg_class c where c.relkind='S' and c.relpersistence='p'
 union all
 select format('select %L||%L||md5(coalesce(string_agg(r, %L order by r),%L)) from (select (%s)::text r from %s) s', c.relname, ' ', '|', '',
        coalesce((select string_agg(quote_ident(a.attname), ',' order by a.attnum) from pg_attribute a where a.attrelid=c.oid and a.attnum>0 and not a.attisdropped
           and a.attname not in ('relpages','reltuples','relallvisible','relfrozenxid','relminmxid','datfrozenxid','datminmxid')), 'null'), c.oid::regclass)
   from pg_class c where c.relnamespace='pg_catalog'::regnamespace and c.relkind='r' and c.relname not in ('pg_statistic','pg_statistic_ext_data')
     and (c.relisshared = false or current_database()='{}')
) x",
        sdb.replace('\'', "''")
    )
}

pub struct Fp {
    /// "plain <db> <hash>", "canon <db> <hash>", "unlogged|temp <db> <rel>" lines, in svcfp.py's order
    pub lines: Vec<String>,
    /// "<db> <item>" -> hash, with the canonical pg_class item (the items the F-2 checks compare)
    pub items: BTreeMap<String, String>,
}

pub fn fingerprint(svc: &Service) -> Result<Fp, String> {
    let sdb = &svc.maint_db;
    let dbs: Vec<String> = psql(svc, sdb, "select datname from pg_database where datallowconn order by 1")?.split_whitespace().map(String::from).collect();
    let cols: Vec<String> = psql(svc, sdb, "select attname from pg_attribute where attrelid='pg_class'::regclass and attnum>0 and not attisdropped order by attnum")?
        .split_whitespace()
        .filter(|x| !matches!(*x, "relpages" | "reltuples" | "relallvisible" | "relfrozenxid" | "relminmxid"))
        .map(String::from)
        .collect();
    let mut lines = vec![];
    let mut all = BTreeMap::new();
    for db in &dbs {
        let sql = psql(svc, db, &gen_sql(sdb))?;
        let mut items: Vec<String> = psql(svc, db, sql.trim())?.lines().map(|l| format!("item {db} {l}")).collect();
        items.sort();
        let md5_12 = |ls: &[String]| md5_hex(format!("{}\n", ls.join("\n")).as_bytes())[..12].to_string();
        lines.push(format!("plain {db} {}", md5_12(&items)));
        // canon pg_class: rows without relfilenode, each marked "jobstart" (the job-start map is taken at this
        // moment, as the prototype's fingerprint() did: every row is at its job-start relfilenode)
        let pgc_sql = format!("select c.oid, c.relfilenode, ({})::text from pg_class c", cols.iter().filter(|a| *a != "relfilenode").map(|a| format!("c.{a}")).collect::<Vec<_>>().join(","));
        let mut rows: Vec<String> = psql(svc, db, &pgc_sql)?
            .lines()
            .filter_map(|l| l.splitn(3, '|').nth(2).map(|row| format!("{row} jobstart")))
            .collect();
        rows.sort();
        let pgc = format!("item {db} pg_class {}", md5_hex(rows.join("|").as_bytes()));
        let mut canon: Vec<String> = items.iter().filter(|x| !x.starts_with(&format!("item {db} pg_class "))).cloned().collect();
        canon.push(pgc);
        canon.sort();
        lines.push(format!("canon {db} {}", md5_12(&canon)));
        for it in &canon {
            let rest = it.strip_prefix("item ").unwrap_or(it);
            if let Some((k, v)) = rest.rsplit_once(' ') {
                all.insert(k.to_string(), v.to_string());
            }
        }
        for l in psql(svc, db, "select c.relpersistence, n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relpersistence in ('u', 't') and c.relkind in ('r', 'p', 'm', 'S') order by 2")?.lines() {
            if let Some((k, rel)) = l.split_once('|') {
                lines.push(format!("{} {db} {rel}", if k == "u" { "unlogged" } else { "temp" }));
                all.insert(format!("{db} {} {rel}", if k == "u" { "unlogged" } else { "temp" }), "present".into());
            }
        }
    }
    Ok(Fp { lines, items: all })
}

fn item_diff(a: &BTreeMap<String, String>, b: &BTreeMap<String, String>) -> Vec<String> {
    let ks: BTreeSet<&String> = a.keys().chain(b.keys()).collect();
    ks.into_iter().filter(|k| a.get(*k) != b.get(*k)).cloned().collect()
}

fn named(item: &str) -> bool {
    let name = item.split_whitespace().nth(1).unwrap_or("");
    NAMED_NOISE.contains(&name)
}

// ---------------------------------------------------------------- keys

/// The db declared key (the index): the setup commands, the service identity and its env.
fn declared(job: &Job, svc: &Service) -> (String, Value) {
    let v = json!({ "repository": job.repository, "setup": job.setup_steps(), "service": {
        "kind": svc.kind, "bin": svc.bin, "image": svc.image, "env": svc.env, "user": svc.user, "data": svc.data } });
    (canon_key(&v), v)
}

/// The image identity and the extensions it offers (the control files of the share directory).
fn image(svc: &Service) -> Value {
    let e = Env::new();
    let version = cmd_out(&Path::new(&svc.bin).join("postgres").display().to_string(), &["--version"], &e, Path::new("/"));
    let share = cmd_out(&Path::new(&svc.bin).join("pg_config").display().to_string(), &["--sharedir"], &e, Path::new("/"));
    let mut ext: Vec<String> = std::fs::read_dir(Path::new(&share).join("extension"))
        .map(|rd| rd.flatten().map(|x| x.file_name().to_string_lossy().into_owned()).filter(|n| n.ends_with(".control")).collect())
        .unwrap_or_default();
    ext.sort();
    json!({ "image": svc.image, "postgres": version, "extensions": ext })
}

#[derive(serde::Serialize, serde::Deserialize, Default, Clone)]
struct DbSpec {
    key: KeySpec,
    uses_node: bool,
    psql: bool,
    network: bool,
}

fn full(job: &Job, svc: &Service, dk: &str, spec: &DbSpec, env: &Env, install_key: Option<&str>) -> (String, Value) {
    let (k, mut v) = key::full(dk, &spec.key, env);
    let _ = k;
    v["image"] = image(svc);
    v["service_env"] = json!(svc.env);
    if spec.psql {
        v["psql"] = json!(cmd_out(&Path::new(&svc.bin).join("psql").display().to_string(), &["--version"], &Env::new(), Path::new("/")));
    }
    if spec.uses_node {
        v["install_key"] = json!(install_key);
    }
    let _ = job;
    (canon_key(&v), v)
}

// ---------------------------------------------------------------- dbsetup

pub fn cmd_dbsetup(job: &Job) -> i32 {
    let Some(svc) = job.service.clone() else {
        eprintln!("fenvix-light dbsetup: the job has no service");
        return 2;
    };
    if !step1_on() {
        // today's job: a fresh service, then the setup steps, with the environment as it is
        let env = crate::util::proc_env();
        let (rc, e) = fresh_load(job, &svc, &env, None);
        if !e.is_empty() {
            eprintln!("fenvix-light dbsetup: {e}");
        }
        return rc;
    }
    let t0 = Instant::now();
    let env = step_env();
    job.write_env("dbsetup.env.json", &env);
    let mut rec = json!({ "restore_hash": "n/a" });
    let mut sec = serde_json::Map::new();
    let tk = Instant::now();
    let st = job.store();
    let (dk, _) = declared(job, &svc);
    let mut reason = String::new();
    let mut hit: Option<(PathBuf, Value)> = None;
    match crate::util::read_json(&store::index_path(&st, "db", &dk)).and_then(|i| serde_json::from_value::<DbSpec>(i["spec"].clone()).ok()) {
        None => reason = "no db index entry for the setup steps and the service (no build yet, or they changed)".into(),
        Some(spec) if spec.network => reason = "a setup step reaches the network (F-2): full load".into(),
        Some(spec) => {
            let irec = job.read_rec("install.json");
            let ik = irec.as_ref().and_then(|r| r["full_key"].as_str().filter(|s| !s.is_empty()).map(String::from));
            // R2-1: the install key stands for this job's tree only when this job's install restored that copy (a stored
            // `copy` verdict is not enough: after a B5 pre-state miss the tree came from another pre-state)
            let trusted = |_k: &str| irec.as_ref().map(|r| r["result"] == "restored").unwrap_or(false);
            if spec.uses_node && ik.is_none() {
                reason = "a setup step runs Node and the install has no full key (a declared-key miss): full load".into();
            } else if spec.uses_node && !trusted(ik.as_deref().unwrap_or("")) {
                reason = "a setup step runs Node and this job's install did not restore a copy (D1, R2-1): full load".into();
            } else {
                let (fk, _) = full(job, &svc, &dk, &spec, &env, ik.as_deref());
                rec["key"] = json!(fk);
                let dir = store::copy_dir(&st, "db", &fk);
                match store::verdict(&dir) {
                    None => reason = "no db copy for the key".into(),
                    Some(v) if v["verdict"] == "copy" => {
                        let c = crate::util::read_json(&dir.join("copy.json")).unwrap_or(Value::Null);
                        hit = Some((dir, c))
                    }
                    Some(v) => reason = format!("the db copy's verdict is {}: {}", v["verdict"].as_str().unwrap_or("?"), v["reason"].as_str().unwrap_or("")),
                }
            }
        }
    }
    sec.insert("key".into(), json!(secs(tk)));
    let mut restored = false;
    if let Some((dir, copy)) = hit {
        let tr = Instant::now();
        let r = clear(&svc).and_then(|_| {
            store::tar_extract(&dir.join("base.tar"), Path::new(&svc.data), copy["sha256"].as_str().unwrap_or("")).map_err(|e| {
                rec["restore_hash"] = json!(if e.starts_with("mismatch") { "mismatch" } else { "not checked: the restore stopped" });
                e
            })
        });
        let r = r.and_then(|_| start(&svc));
        sec.insert("restore".into(), json!(secs(tr)));
        match r {
            Ok(()) => {
                restored = true;
                rec["restore_hash"] = json!("ok");
            }
            Err(e) => {
                // P-I1: stop the server, delete the restored directory, then a fresh service and the setup steps
                match stop(&svc) {
                    Ok(()) => {
                        let _ = crate::util::empty_dir(Path::new(&svc.data));
                        reason = format!("restore failed, the restored directory deleted: {e}");
                    }
                    Err(se) => reason = format!("restore failed: {e}; {se}"),
                }
            }
        }
    }
    let mut exit = 0;
    if !restored {
        let tl = Instant::now();
        let penv = crate::util::proc_env();
        let (rc, e) = fresh_load(job, &svc, &penv, None);
        if !e.is_empty() {
            eprintln!("fenvix-light dbsetup: {e}");
            reason = if reason.is_empty() { format!("the full load failed: {e}") } else { format!("{reason}; the full load failed: {e}") };
        }
        sec.insert("load".into(), json!(secs(tl)));
        exit = rc;
    }
    sec.insert("total".into(), json!(secs(t0)));
    rec["result"] = json!(if restored { "restored" } else { "full_load" });
    rec["reason"] = json!(reason);
    rec["declared_key"] = json!(dk);
    rec["exit"] = json!(exit);
    rec["seconds"] = Value::Object(sec);
    rec["summary"] = json!(if restored { "database reused".to_string() } else { format!("full load: {reason}") });
    job.write_rec("dbsetup.json", &rec);
    exit
}

// ---------------------------------------------------------------- the db build

/// The install's full key for the db key: this job's record, or (on the build after a declared-key miss) the full
/// key over the clean tree from the index the install build just wrote, with the install step's environment.
fn install_full_key(job: &Job, ienv: Option<&Env>) -> Option<String> {
    if let Some(k) = job.read_rec("install.json").and_then(|r| r["full_key"].as_str().filter(|s| !s.is_empty()).map(String::from)) {
        return Some(k);
    }
    let ie = ienv?;
    let (dk, _) = key::declared(&job.repository, &job.install, &job.root(), ie);
    let idx = crate::util::read_json(&store::index_path(&job.store(), "install", &dk))?;
    let spec: KeySpec = serde_json::from_value(idx["spec"].clone()).ok()?;
    Some(key::full(&dk, &spec, ie).0)
}

fn load_fp(job: &Job, svc: &Service, env: &Env, log: &Path) -> Result<Fp, String> {
    let (rc, e) = fresh_load(job, svc, env, Some(log));
    if rc != 0 {
        let _ = stop(svc);
        return Err(format!("the setup steps failed (exit {rc}) {e}"));
    }
    let fp = fingerprint(svc);
    fp
}

pub fn build(job: &Job, env: &Env, sha: &str) -> Value {
    let svc = job.service.clone().unwrap();
    let st = job.store();
    let root = job.root();
    let logd = Path::new(&job.record).join("build-logs");
    let mut out = json!({ "built": false });
    let mut sec = serde_json::Map::new();
    if let Err(e) = may_build(job, env) {
        out["reason"] = json!(e);
        return out;
    }
    if let Err(e) = crate::build::reset_tree(job, sha, env) {
        out["reason"] = json!(format!("cannot reset the tree (L5): {e}"));
        return out;
    }
    let (dk, _) = declared(job, &svc);
    let ienv = job.read_env("install.env.json");
    let ik = install_full_key(job, ienv.as_ref());
    if let Some(spec) = crate::util::read_json(&store::index_path(&st, "db", &dk)).and_then(|i| serde_json::from_value::<DbSpec>(i["spec"].clone()).ok()) {
        let (fk, _) = full(job, &svc, &dk, &spec, env, ik.as_deref());
        if let Some(v) = store::verdict(&store::copy_dir(&st, "db", &fk)) {
            out["reason"] = json!("a db verdict exists for this key: nothing built");
            out["verdict"] = v["verdict"].clone();
            return out;
        }
    }
    let _ = stop(&svc); // the job is over: its service stops
    let tmp = match store::temp_dir(&st, "db") {
        Ok(t) => t,
        Err(e) => {
            out["reason"] = json!(format!("store: {e}"));
            return out;
        }
    };
    let mut reasons: Vec<String> = vec![];
    // the setup steps ran on the tree the job gave them: after the job's install when this job installed (its
    // install record), on the checkout otherwise. Every load here runs on that same tree.
    if !job.install.is_empty() && job.read_rec("install.json").is_some() {
        let Some(ie) = &ienv else {
            let _ = std::fs::remove_dir_all(&tmp);
            out["reason"] = json!("no install environment record: the setup steps' tree cannot be rebuilt");
            return out;
        };
        let ti = Instant::now();
        let (rc, _) = crate::util::run_steps(&job.install_steps(), &root, ie, Some(&logd.join("db-install.log")));
        sec.insert("install_for_setup".into(), json!(secs(ti)));
        if rc != 0 {
            let _ = std::fs::remove_dir_all(&tmp);
            let _ = crate::build::reset_tree(job, sha, env);
            out["reason"] = json!(format!("the install for the setup steps failed (exit {rc})"));
            return out;
        }
    }
    // #1: untraced, the copy's source: pg_basebackup after the setup steps, before any test command (F-7)
    let t1 = Instant::now();
    let fp1 = load_fp(job, &svc, env, &logd.join("db-1.log"));
    sec.insert("load_1".into(), json!(secs(t1)));
    let fp1 = match fp1 {
        Ok(f) => f,
        Err(e) => {
            let _ = stop(&svc);
            let _ = std::fs::remove_dir_all(&tmp);
            out["reason"] = json!(format!("load #1: {e}"));
            return out;
        }
    };
    let tb = Instant::now();
    let base = tmp.join("base");
    let mut sha256 = String::new();
    let bb = (|| -> Result<(), String> {
        std::fs::create_dir_all(&base).map_err(|e| e.to_string())?;
        run_quiet({
            let mut c = Command::new("chown");
            c.arg(format!("{}:", svc.os_user)).arg(&tmp).arg(&base);
            c
        })?;
        run_quiet(as_user(&svc, "pg_basebackup", &["-h".into(), "127.0.0.1".into(), "-p".into(), svc.port.to_string(), "-U".into(), svc.user.clone(), "-D".into(), base.display().to_string(), "-X".into(), "stream".into(), "-c".into(), "fast".into()]))
            .map_err(|e| format!("pg_basebackup: {e}"))?;
        // the tar holds the data directory's entries, relative to it
        let mut entries = vec![];
        collect(&base, &base, &mut entries);
        let list = tmp.join("base.list0");
        let mut body = vec![];
        for e in &entries {
            body.extend_from_slice(e.as_bytes());
            body.push(0);
        }
        std::fs::write(&list, body).map_err(|e| e.to_string())?;
        sha256 = tar_rel(&base, &list, &tmp.join("base.tar"))?;
        Ok(())
    })();
    let _ = stop(&svc);
    let _ = std::fs::remove_dir_all(&base);
    sec.insert("basebackup_tar".into(), json!(secs(tb)));
    if let Err(e) = bb {
        let _ = std::fs::remove_dir_all(&tmp);
        out["reason"] = json!(e);
        return out;
    }
    // #T traced: the read set, the network, the writes
    let hook = trace::hook_file(&st).unwrap_or_default();
    let tdir = tmp.join("trace");
    let tt = Instant::now();
    let tr = match init(&svc).and_then(|_| start(&svc)).and_then(|_| image_db(&svc)) {
        Ok(()) => Some(trace::run(&job.setup_steps(), &root, env, &tdir, &hook, &logd.join("db-T.log"))),
        Err(e) => {
            reasons.push(format!("#T: {e}"));
            None
        }
    };
    let fpt = fingerprint(&svc).ok();
    let _ = stop(&svc);
    sec.insert("load_T".into(), json!(secs(tt)));
    // #2 with the F-1h names changed (P-B4's proof), #3 with the same env
    let t2 = Instant::now();
    let fp2 = load_fp(job, &svc, &key::f1h_changed(env), &logd.join("db-2.log")).ok();
    let _ = stop(&svc);
    sec.insert("load_2".into(), json!(secs(t2)));
    let t3 = Instant::now();
    let fp3 = load_fp(job, &svc, env, &logd.join("db-3.log"));
    let _ = stop(&svc);
    sec.insert("load_3".into(), json!(secs(t3)));
    // the restore check: the copy into an empty directory, started, fingerprinted
    let trs = Instant::now();
    let fpr = clear(&svc)
        .and_then(|_| store::tar_extract(&tmp.join("base.tar"), Path::new(&svc.data), &sha256))
        .and_then(|_| start(&svc))
        .and_then(|_| fingerprint(&svc));
    let _ = stop(&svc);
    let _ = clear(&svc);
    sec.insert("restore".into(), json!(secs(trs)));
    match &fpr {
        Err(e) => reasons.push(format!("the db restore check failed: {e}")),
        Ok(r) => {
            let d = item_diff(&fp1.items, &r.items);
            if !d.is_empty() {
                reasons.push(format!("the copy differs from its source load in {}", d.join(", ")));
            }
        }
    }
    let noise = match &fp3 {
        Ok(f3) => item_diff(&fp1.items, &f3.items),
        Err(e) => {
            reasons.push(format!("load #3: {e}"));
            vec![]
        }
    };
    let unnamed: Vec<String> = noise.iter().filter(|i| !named(i)).cloned().collect();
    if !unnamed.is_empty() {
        reasons.push(format!("two fresh loads (#1, #3) differ in {} outside the named noise (F-2b)", unnamed.join(", ")));
    }
    let nset: BTreeSet<&String> = noise.iter().collect();
    match &fpt {
        Some(t) => {
            let ex: Vec<String> = item_diff(&fp1.items, &t.items).into_iter().filter(|i| !nset.contains(i)).collect();
            if !ex.is_empty() {
                reasons.push(format!("#T differs from #1 in {} (P-B5)", ex.join(", ")));
            }
        }
        None => reasons.push("#T gave no fingerprint".into()),
    }
    let proof = match &fp2 {
        Some(f2) => item_diff(&fp1.items, &f2.items).into_iter().all(|i| nset.contains(&i)),
        None => false,
    };
    let mut spec = DbSpec::default();
    let mut net_v = json!(null);
    if let Some(tr) = &tr {
        if tr.exit != 0 {
            reasons.push(format!("the traced setup #T failed (exit {})", tr.exit));
        }
        if let Some(e) = &tr.parse_error {
            reasons.push(format!("no trace (L4): {e}"));
        }
        let locks = crate::lockfile::read(&root, &key::declared_files(&root, env), env);
        let p = svc.port;
        let local_ok: Vec<String> = vec![format!("127.0.0.1:{p}"), format!("localhost:{p}"), format!("[::1]:{p}"), format!("::1:{p}"), format!("unix:/tmp/.s.PGSQL.{p}"), format!("unix:/var/run/postgresql/.s.PGSQL.{p}")];
        let net = trace::judge_net(tr, env, &locks, &local_ok);
        spec.network = !net.offenses.is_empty() || net.requests > 0;
        if spec.network {
            reasons.push(format!("a setup step reaches the network (F-2): {}", net.offenses.iter().take(3).cloned().collect::<Vec<_>>().join("; ")));
        }
        net_v = json!({ "requests": net.requests, "offenses": net.offenses });
        let mut allowed: Vec<String> = vec![svc.data.clone(), tdir.display().to_string(), logfile(&svc)];
        allowed.extend(job.caches.iter().cloned());
        let outside = trace::writes_outside(&tr.parsed, &allowed, &[]);
        if !outside.is_empty() {
            reasons.push(format!("the setup steps write outside the database (the copy would not hold it): {}", outside.iter().take(5).cloned().collect::<Vec<_>>().join(", ")));
        }
        let progs = trace::programs(&tr.parsed);
        spec.uses_node = !tr.hook.env.is_empty();
        spec.psql = progs.contains("psql");
        let mut excluded = vec![svc.data.clone(), hook.display().to_string(), tdir.display().to_string(), st.display().to_string(), logfile(&svc)];
        excluded.extend(job.caches.iter().cloned());
        excluded.extend(job.home_state.iter().cloned());
        let mut reads: Vec<String> = trace::keyed_reads(&tr.parsed, &excluded).into_keys().collect();
        if spec.uses_node {
            // node_modules (and Node itself) are keyed through the install's full key
            reads.retain(|r| !r.split_once(' ').map(|(_, p)| p.split('/').any(|c| c == "node_modules")).unwrap_or(false));
        }
        spec.key = KeySpec {
            reads,
            unset_read: trace::env_names_read(&tr.hook).into_iter().filter(|n| !env.contains_key(n)).collect(),
            f1h_dropped: proof,
            pins: vec![],
            roots: json!({ "root": job.root, "data": svc.data }),
        };
    }
    let _ = std::fs::remove_dir_all(&tdir);
    if let Err(e) = crate::build::reset_tree(job, sha, env) {
        let _ = std::fs::remove_dir_all(&tmp);
        out["reason"] = json!(format!("reset failed after the loads (L5): {e}"));
        return out;
    }
    if spec.uses_node && ik.is_none() {
        reasons.push("a setup step runs Node and the install has no full key".into());
    }
    if spec.uses_node {
        if let Some(k) = &ik {
            let v = store::verdict(&store::copy_dir(&st, "install", k));
            if v.as_ref().map(|v| v["verdict"] != "copy").unwrap_or(true) {
                reasons.push(format!(
                    "a setup step runs Node and the install's verdict is {} (D1): the tree it read is not a function of the key",
                    v.as_ref().and_then(|v| v["verdict"].as_str()).unwrap_or("missing")
                ));
            }
        }
    }
    // D2: pg_basebackup never copies an unlogged relation's data, and a temp relation is a session's
    let transient: Vec<String> = fp1.items.keys().filter(|k| k.contains(" unlogged ") || k.contains(" temp ")).cloned().collect();
    if !transient.is_empty() {
        reasons.push(format!("unlogged or temp relations, which a copy does not hold (D2): {}", transient.join(", ")));
    }
    let (fk, inputs) = full(job, &svc, &dk, &spec, env, ik.as_deref());
    let verdict = if reasons.is_empty() { "copy" } else { "full_load" };
    if verdict != "copy" {
        let _ = std::fs::remove_file(tmp.join("base.tar"));
    }
    let _ = std::fs::remove_file(tmp.join("base.list0"));
    let _ = crate::util::write_json(&tmp.join("copy.json"), &json!({ "sha256": sha256 }));
    let _ = crate::util::write_json(&tmp.join("key_inputs.json"), &store::redact_inputs(&inputs));
    let reason = reasons.join("; ");
    let v = json!({ "verdict": verdict, "reason": reason, "f1h_proof": if proof { "passed" } else { "failed" } });
    let dest = store::copy_dir(&st, "db", &fk);
    let published = match store::publish(&tmp, &dest, &v) {
        Ok(()) => "published",
        Err(e) if e == "exists" => "exists",
        Err(e) => {
            out["reason"] = json!(format!("store: {e}"));
            return out;
        }
    };
    let _ = crate::util::write_json(&store::index_path(&st, "db", &dk), &json!({ "spec": spec, "key": fk }));
    out["built"] = json!(published == "published");
    out["verdict"] = json!(verdict);
    out["reason"] = json!(reason);
    out["key"] = json!(fk);
    out["noise"] = json!(noise);
    out["f1h_proof"] = json!(if proof { "passed" } else { "failed" });
    out["uses_node"] = json!(spec.uses_node);
    out["reads_keyed"] = json!(spec.key.reads.len());
    out["net"] = net_v;
    out["seconds"] = Value::Object(sec);
    let _ = under;
    out
}

fn collect(base: &Path, p: &Path, out: &mut Vec<String>) {
    if let Ok(rd) = std::fs::read_dir(p) {
        let mut kids: Vec<_> = rd.flatten().map(|e| e.path()).collect();
        kids.sort();
        for k in kids {
            let rel = k.strip_prefix(base).unwrap().display().to_string();
            out.push(rel);
            if std::fs::symlink_metadata(&k).map(|m| m.is_dir()).unwrap_or(false) {
                collect(base, &k, out);
            }
        }
    }
}

/// tar of the entries listed (relative to `dir`), hashed while written.
fn tar_rel(dir: &Path, list: &Path, out: &Path) -> Result<String, String> {
    use sha2::{Digest, Sha256};
    use std::io::{Read, Write};
    let mut child = Command::new("tar")
        .args(["--numeric-owner", "--no-recursion", "--null", "-cpf", "-", "-C"])
        .arg(dir)
        .arg("-T")
        .arg(list)
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::piped())
        .spawn()
        .map_err(|e| e.to_string())?;
    let mut so = child.stdout.take().unwrap();
    let mut f = std::fs::File::create(out).map_err(|e| e.to_string())?;
    let mut h = Sha256::new();
    let mut buf = vec![0u8; 1 << 20];
    loop {
        let n = so.read(&mut buf).map_err(|e| e.to_string())?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
        f.write_all(&buf[..n]).map_err(|e| e.to_string())?;
    }
    let o = child.wait_with_output().map_err(|e| e.to_string())?;
    if !o.status.success() {
        return Err(format!("tar: {}", String::from_utf8_lossy(&o.stderr).trim()));
    }
    Ok(crate::util::hex(&h.finalize()))
}

pub fn cmd_stop(job: &Job) -> i32 {
    if let Some(s) = &job.service {
        if let Err(e) = stop(s) {
            eprintln!("fenvix-light stop: {e}");
            return 1;
        }
    }
    0
}

pub fn cmd_fingerprint(job: &Job) -> i32 {
    let Some(s) = &job.service else { return 2 };
    match fingerprint(s) {
        Ok(f) => {
            for l in f.lines {
                println!("{l}");
            }
            0
        }
        Err(e) => {
            eprintln!("fenvix-light fingerprint: {e}");
            1
        }
    }
}
