//! T1, the database copy (plan component 9; F-2, F-2b, F-7, P-B4, P-I1). The service is a local PostgreSQL 16
//! started by `fenvix-light dbsetup` (it owns the start on the copy path, P-I1).
mod common;
use common::*;
use serde_json::json;

fn db_toy(name: &str, port: u16, files: &[(&str, &str)], setup: &[&str]) -> (Toy, serde_json::Value) {
    let mut all: Vec<(&str, &str)> = vec![];
    let p = pkg(name, "");
    all.push(("package.json", &p));
    all.extend_from_slice(files);
    let t = Toy::npm(name, &all);
    let extra = json!({
        "service": {
            "kind": "postgres", "bin": PGBIN, "port": port, "data": t.root.join("pgdata").display().to_string(),
            "os_user": "postgres", "user": "postgres", "image": "local-postgresql-16",
            "env": { "POSTGRES_USER": "postgres" }
        },
        "setup": setup.iter().map(|c| json!({ "run": c })).collect::<Vec<_>>(),
    });
    (t, extra)
}

fn db_env(port: u16) -> Vec<(&'static str, String)> {
    vec![("PGHOST", "127.0.0.1".into()), ("PGPORT", port.to_string()), ("PGUSER", "postgres".into()), ("PGDATABASE", "postgres".into())]
}

/// A job on the db path: fresh start, `dbsetup`. The service is left running for the job's own steps.
fn db_job(t: &Toy, extra: &serde_json::Value, port: u16, env: &[(&str, &str)]) -> Job {
    t.fresh();
    let de = db_env(port);
    let mut e: Vec<(&str, &str)> = de.iter().map(|(k, v)| (*k, v.as_str())).collect();
    e.extend_from_slice(env);
    let j = t.job_with(&e, extra.clone());
    j.dbsetup();
    j
}

fn psql(t: &Toy, port: u16, sql: &str) -> String {
    let mut env = t.base_env();
    env.insert("PATH".into(), format!("{PGBIN}:/usr/bin:/bin"));
    let o = sh(&format!("psql -qAtX -h 127.0.0.1 -p {port} -U postgres -d postgres -c \"{sql}\""), &t.repo, &env);
    String::from_utf8_lossy(&o.stdout).trim().to_string() + &String::from_utf8_lossy(&o.stderr)
}

fn stop(j: &Job) {
    ok(&j.run("stop", &[]), "stop service");
}

/// Job 1: miss, full load, then the build; the db verdict must be `want`.
fn db_build(t: &Toy, extra: &serde_json::Value, port: u16, env: &[(&str, &str)], want: &str) -> serde_json::Value {
    let j = db_job(t, extra, port, env);
    let st = j.status();
    assert_eq!(s(&st, "/dbsetup/result"), "full_load", "first job is a miss: {st:#}");
    j.build();
    let st = j.status();
    stop(&j);
    assert_eq!(s(&st, "/build/db/verdict"), want, "db verdict: {st:#}");
    st
}

const SEED_SQL: &str = "CREATE TABLE seed(v text); INSERT INTO seed VALUES ('one');\n";

/// fx5 (reviewer, P-B4): the setup step reads an env value. A job with `SEED_FLAVOR=broken` must not restore the copy
/// loaded without it.
/// protects: P-B4 (the db key holds the setup steps' whole environment).
/// fails_when: job 2 restores the copy (serial fails, light passes).
/// no_claim: the F-1h names on the db side (the proof on the second load) are not exercised here.
#[test]
fn fx5_setup_env_new_db_key() {
    let port = 55501;
    let (t, x) = db_toy("fx5", port, &[("setup.sh", "psql -qX -c \"CREATE TABLE seed(v text); INSERT INTO seed VALUES ('${SEED_FLAVOR:-default}')\"\n")], &["sh setup.sh"]);
    db_build(&t, &x, port, &[], "copy");
    let j = db_job(&t, &x, port, &[("SEED_FLAVOR", "broken")]);
    let st = j.status();
    let v = psql(&t, port, "select v from seed");
    stop(&j);
    assert_eq!(s(&st, "/dbsetup/result"), "full_load", "{st:#}");
    assert_eq!(v, "broken", "the job's database equals serial");
}

/// MF-F1 (F-7): a migration that no setup step reads changes by one byte. The db key is unchanged (hit), and the
/// job's own migration step, run after the restore, records the new file's checksum.
/// protects: FM13 (the copy never holds the job's own migration state).
/// fails_when: the key changes (a needless miss is not the failure) or the recorded checksum is the old file's.
/// no_claim: rekey's `_prisma_migrations` row is the exam's; this toy records sha256 in `_migrations`.
#[test]
fn mf_f1_unread_migration_key_unchanged_job_applies_it() {
    let port = 55502;
    let migrate = "set -e; f=migrations/001.sql; psql -qX -f $f; psql -qX -c \"CREATE TABLE IF NOT EXISTS _migrations(name text, checksum text); INSERT INTO _migrations VALUES ('001', '$(sha256sum $f | cut -c1-64)')\"\n";
    let (t, x) = db_toy("mff1", port, &[("schema.sql", SEED_SQL), ("migrations/001.sql", "ALTER TABLE seed ADD COLUMN w int;\n"), ("migrate.sh", migrate)], &["psql -qX -f schema.sql"]);
    db_build(&t, &x, port, &[], "copy");
    t.write("migrations/001.sql", "ALTER TABLE seed ADD COLUMN w int; \n");
    t.commit("migration byte");
    let j = db_job(&t, &x, port, &[]);
    let st = j.status();
    let mut env = t.base_env();
    env.insert("PATH".into(), format!("{PGBIN}:/usr/bin:/bin"));
    for (k, v) in db_env(port) {
        env.insert(k.into(), v);
    }
    ok(&sh("sh migrate.sh", &t.repo, &env), "the job's own migration step");
    let row = psql(&t, port, "select checksum from _migrations where name='001'");
    stop(&j);
    assert_eq!(s(&st, "/dbsetup/result"), "restored", "the key does not cover an unread file: {st:#}");
    let want = String::from_utf8(sh("sha256sum migrations/001.sql | cut -c1-64", &t.repo, &env).stdout).unwrap();
    assert_eq!(row, want.trim(), "the job's row carries the new checksum");
}

/// MF-F2: a setup step that reads the migration folder. A one-byte change gives a new db key.
/// protects: FM12 (the db key covers the traced reads).
/// fails_when: job 2 restores the copy.
/// no_claim: a file the step does not read is MF-F1's.
#[test]
fn mf_f2_setup_reads_migrations_new_key() {
    let port = 55503;
    let (t, x) = db_toy("mff2", port, &[("migrations/001.sql", SEED_SQL)], &["cat migrations/*.sql | psql -qX"]);
    db_build(&t, &x, port, &[], "copy");
    t.write("migrations/001.sql", "CREATE TABLE seed(v text); INSERT INTO seed VALUES ('two');\n");
    t.commit("migration byte");
    let j = db_job(&t, &x, port, &[]);
    let st = j.status();
    let v = psql(&t, port, "select v from seed");
    stop(&j);
    assert_eq!(s(&st, "/dbsetup/result"), "full_load", "{st:#}");
    assert_eq!(v, "two");
}

/// MF-F15: a seed file changed by one byte.
/// protects: FM12.
/// fails_when: job 2 restores the copy.
/// no_claim: the seed is read by `psql -f`; a seed read by Node goes through the same trace.
#[test]
fn mf_f15_seed_byte_new_key() {
    let port = 55504;
    let (t, x) = db_toy("mff15", port, &[("seed.sql", SEED_SQL)], &["psql -qX -f seed.sql"]);
    db_build(&t, &x, port, &[], "copy");
    t.write("seed.sql", "CREATE TABLE seed(v text); INSERT INTO seed VALUES ('onf');\n");
    t.commit("seed byte");
    let j = db_job(&t, &x, port, &[]);
    let st = j.status();
    let v = psql(&t, port, "select v from seed");
    stop(&j);
    assert_eq!(s(&st, "/dbsetup/result"), "full_load", "{st:#}");
    assert_eq!(v, "onf");
}

/// MF-F16: a setup step writes `now()` into a table: the copy differs from another fresh load outside the named
/// fresh-against-fresh noise.
/// protects: FM14 (F-2b).
/// fails_when: the verdict is `copy`.
/// no_claim: `pg_authid` noise is MP-F2's.
#[test]
fn mf_f16_now_in_table_full_load() {
    let port = 55505;
    let (t, x) = db_toy("mff16", port, &[], &["psql -qX -c 'CREATE TABLE t(at timestamptz); INSERT INTO t VALUES (clock_timestamp())'"]);
    let st = db_build(&t, &x, port, &[], "full_load");
    assert!(s(&st, "/build/db/reason").contains("fresh load"), "{st:#}");
}

/// MP-F2: rekey's case, where only `pg_authid` differs between two fresh loads (the SCRAM salt of a password set at
/// load). The verdict is `copy`, and the next job restores it.
/// protects: F-2b without a false "never hits".
/// fails_when: the verdict is `full_load`, or job 2 misses.
/// no_claim: rekey's own copy is the exam's.
#[test]
fn mp_f2_pg_authid_only_copy() {
    let port = 55506;
    let (t, x) = db_toy("mpf2", port, &[("seed.sql", SEED_SQL)], &["psql -qX -c \"ALTER ROLE postgres PASSWORD 'pw'\" && psql -qX -f seed.sql"]);
    let st = db_build(&t, &x, port, &[], "copy");
    assert!(s(&st, "/build/db/noise").contains("pg_authid"), "the measured noise is pg_authid: {st:#}");
    let j = db_job(&t, &x, port, &[]);
    let st = j.status();
    let v = psql(&t, port, "select v from seed");
    stop(&j);
    assert_eq!(s(&st, "/dbsetup/result"), "restored", "{st:#}");
    assert_eq!(s(&st, "/dbsetup/restore_hash"), "ok");
    assert_eq!(v, "one");
}

/// P-I1 (probe, byte): one byte flipped in the stored db copy. The restore hash fails; dbsetup stops, deletes the
/// restored directory, starts a fresh service and runs the setup steps. The job's database equals a no-light run.
/// protects: FM9 on the db side (P-I1).
/// fails_when: the server starts on the corrupt copy, or the database differs from a fresh load.
/// no_claim: the byte is flipped in the stored tar, which holds every relation file; one position, mid-file.
#[test]
fn p_i1_flipped_db_byte_full_load() {
    let port = 55507;
    let (t, x) = db_toy("pi1", port, &[("seed.sql", SEED_SQL)], &["psql -qX -f seed.sql"]);
    db_build(&t, &x, port, &[], "copy");
    let tar = common_walk(&t.store).into_iter().find(|p| p.to_string_lossy().contains("/db/copies/") && p.extension().map(|e| e == "tar").unwrap_or(false)).expect("db tar");
    let mut b = std::fs::read(&tar).unwrap();
    let i = b.len() / 3;
    b[i] ^= 0x10;
    std::fs::write(&tar, b).unwrap();
    let j = db_job(&t, &x, port, &[]);
    let st = j.status();
    let v = psql(&t, port, "select v from seed");
    let fp_light = String::from_utf8(j.run("fingerprint", &[]).stdout).unwrap();
    stop(&j);
    assert_eq!(s(&st, "/dbsetup/result"), "full_load", "{st:#}");
    assert_eq!(s(&st, "/dbsetup/restore_hash"), "mismatch", "{st:#}");
    assert_eq!(v, "one");
    // a no-light run of the same job
    t.fresh();
    let mut jo = t.job_with(&db_env(port).iter().map(|(k, v)| (*k, v.as_str())).collect::<Vec<_>>(), x.clone());
    jo.unset("FENVIX_LIGHT");
    ok(&jo.run("dbsetup", &[]), "dbsetup off");
    let fp_off = String::from_utf8(jo.run("fingerprint", &[]).stdout).unwrap();
    stop(&jo);
    assert_eq!(canon_lines(&fp_light), canon_lines(&fp_off), "the job's database equals a no-light run");
}

/// P-I1 (probe, disk): the disk fills during the restore. The data directory is a 256 MiB tmpfs at its absolute
/// path; a helper waits for the restore's first entry, then fills the filesystem (`fallocate`, leaving 32 KiB) with a
/// file inside the directory being restored. The restore's tar gets ENOSPC; dbsetup stops, deletes the restored
/// directory (the filler with it), starts a fresh service and runs the setup steps. The job's database equals a
/// no-light run.
/// protects: FM9 on the db side (P-I1: never a server on a partial directory).
/// fails_when: the server starts on a partial restore, or the database differs from a fresh load.
/// no_claim: a static size cannot stand for this: on tmpfs the copy uses 40157184 B and a running fresh load
/// 40226816 B (MEASURED), so a disk too small for the restore is too small for the fallback too.
#[test]
fn p_i1_disk_full_db_full_load() {
    let port = 55508;
    let (t, x) = db_toy("pi1d", port, &[("seed.sql", SEED_SQL)], &["psql -qX -f seed.sql"]);
    db_build(&t, &x, port, &[], "copy");
    let env = t.base_env();
    let data = t.root.join("pgdata");
    // the no-light run's fingerprint
    t.fresh();
    let mut jo = t.job_with(&db_env(port).iter().map(|(k, v)| (*k, v.as_str())).collect::<Vec<_>>(), x.clone());
    jo.unset("FENVIX_LIGHT");
    ok(&jo.run("dbsetup", &[]), "dbsetup off");
    let fp_off = String::from_utf8(jo.run("fingerprint", &[]).stdout).unwrap();
    stop(&jo);
    let _ = std::fs::remove_dir_all(&data);
    std::fs::create_dir_all(&data).unwrap();
    ok(&sh(&format!("mount -t tmpfs -o size=256m,mode=0700,uid=$(id -u postgres),gid=$(id -g postgres) tmpfs {}", data.display()), &t.root, &env), "tmpfs");
    let filled = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
    let helper = {
        let data = data.clone();
        let filled = filled.clone();
        std::thread::spawn(move || {
            // one shot, in-process: at the restore's first entry, take all but a quarter of the copy's size
            let t0 = std::time::Instant::now();
            while t0.elapsed() < std::time::Duration::from_secs(120) {
                if std::fs::read_dir(&data).map(|mut d| d.next().is_some()).unwrap_or(false) {
                    // 1 MiB at a time until the first ENOSPC, then close at once (the space stays allocated
                    // until dbsetup deletes the restored directory, the filler with it)
                    let f = std::fs::File::create(data.join("zz-filler")).unwrap();
                    use std::os::unix::io::AsRawFd;
                    let mut off: i64 = 0;
                    let mut rc = 0;
                    while rc == 0 && off < (1i64 << 33) {
                        rc = unsafe { libc::fallocate(f.as_raw_fd(), 0, off as libc::off_t, 1 << 20) };
                        if rc == 0 {
                            off += 1 << 20;
                        }
                    }
                    let err = std::io::Error::last_os_error();
                    drop(f);
                    eprintln!("helper: filled {off} B, then {err}");
                    let rc = if err.raw_os_error() == Some(libc::ENOSPC) && off > 0 { 0 } else { -1 };
                    filled.store(rc == 0, std::sync::atomic::Ordering::SeqCst);
                    return;
                }
                std::hint::spin_loop();
            }
        })
    };
    let j = db_job(&t, &x, port, &[]);
    helper.join().unwrap();
    let st = j.status();
    let fp_light = String::from_utf8(j.run("fingerprint", &[]).stdout).unwrap();
    let filler_left = std::fs::read_dir(&data).map(|d| d.flatten().any(|e| e.file_name().to_string_lossy().starts_with("zz-filler"))).unwrap_or(false);
    stop(&j);
    ok(&sh(&format!("umount {}", data.display()), &t.root, &env), "umount");
    assert!(filled.load(std::sync::atomic::Ordering::SeqCst), "the helper filled the disk during the restore");
    assert_eq!(s(&st, "/dbsetup/result"), "full_load", "{st:#}");
    assert!(s(&st, "/dbsetup/reason").contains("restore failed"), "{st:#}");
    // GNU tar names a full disk either way: "No space left on device", or a short write ("Wrote only 512 of 10240
    // bytes") when the write is partial (MEASURED in run 5 of the suite)
    let r = s(&st, "/dbsetup/reason");
    assert!(r.contains("No space left") || r.contains("Wrote only"), "the restore failed on a full disk: {st:#}");
    assert!(!filler_left, "the restored directory was deleted before the fresh load");
    assert_eq!(canon_lines(&fp_light), canon_lines(&fp_off), "the job's database equals a no-light run");
}

/// T5 port check: the Rust fingerprint (`fenvix-light fingerprint`) equals `svcfp.py` (the prototype's, copied in
/// `tests/ref/`) on the same server: every `plain` and `canon` line.
/// protects: the canon fingerprint port (plan component 9).
/// fails_when: one line differs.
/// no_claim: one server, one schema with a sequence, a table and an index; svcfp.py runs here as a reference only.
#[test]
fn db_fingerprint_port_equals_svcfp() {
    let port = 55509;
    let (t, x) = db_toy("fpport", port, &[("seed.sql", "CREATE TABLE seed(id serial primary key, v text); INSERT INTO seed(v) VALUES ('a'),('b'); CREATE TABLE other(x int); CREATE DATABASE second;\n")], &["psql -qX -f seed.sql"]);
    let mut jo = t.job_with(&db_env(port).iter().map(|(k, v)| (*k, v.as_str())).collect::<Vec<_>>(), x);
    jo.unset("FENVIX_LIGHT");
    ok(&jo.run("dbsetup", &[]), "dbsetup off");
    let rust = String::from_utf8(jo.run("fingerprint", &[]).stdout).unwrap();
    let mut env = t.base_env();
    env.insert("PATH".into(), format!("{PGBIN}:/usr/bin:/bin"));
    for (k, v) in [("FP_USER", "postgres"), ("FP_PASSWORD", "x"), ("FP_DB", "postgres"), ("FP_HOST", "127.0.0.1")] {
        env.insert(k.into(), v.into());
    }
    let refd = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/ref");
    let js = t.root.join("jobstart");
    ok(&sh(&format!("python3 {refd}/svcfp.py {port} {} --jobstart", js.display()), &t.root, &env), "svcfp jobstart");
    let py = sh(&format!("python3 {refd}/svcfp.py {port} {}", js.display()), &t.root, &env);
    ok(&py, "svcfp");
    stop(&jo);
    let py = String::from_utf8(py.stdout).unwrap();
    let pick = |s: &str| s.lines().filter(|l| l.starts_with("plain ") || l.starts_with("canon ")).map(String::from).collect::<Vec<_>>();
    assert!(!pick(&py).is_empty());
    assert_eq!(pick(&rust), pick(&py));
}

fn canon_lines(s: &str) -> Vec<String> {
    s.lines().filter(|l| l.starts_with("canon ")).map(String::from).collect()
}

fn common_walk(p: &std::path::Path) -> Vec<std::path::PathBuf> {
    let mut out = vec![];
    let Ok(rd) = std::fs::read_dir(p) else { return out };
    for e in rd.flatten() {
        let pp = e.path();
        if e.file_type().map(|t| t.is_dir()).unwrap_or(false) {
            out.extend(common_walk(&pp));
        } else {
            out.push(pp);
        }
    }
    out
}

/// The service as the `postgres` image starts it (the apps' jobs depend on it): `POSTGRES_PASSWORD` set at init and
/// `POSTGRES_DB` created. Two fresh loads then differ in exactly `pg_authid` (the salt), so the verdict is `copy`
/// with that noise, and the next job restores a copy that has the database.
/// protects: F-2b on the apps' service shape (rekey's MP-F2 case: the noise is pg_authid only).
/// fails_when: the database is missing, the verdict is `full_load`, or the noise is not exactly pg_authid.
/// no_claim: the real image (docker) is not run on this machine (no docker daemon: MEASURED `docker ps`).
#[test]
fn service_env_like_the_image() {
    let port = 55510;
    let t = Toy::npm("svcenv", &[("package.json", &pkg("svcenv", "")), ("seed.sql", SEED_SQL)]);
    let x = json!({
        "service": {
            "kind": "postgres", "bin": PGBIN, "port": port, "data": t.root.join("pgdata").display().to_string(),
            "os_user": "postgres", "user": "rekey", "maint_db": "rekey", "image": "local-postgresql-16",
            "env": { "POSTGRES_USER": "rekey", "POSTGRES_PASSWORD": "rekey", "POSTGRES_DB": "rekey" }
        },
        "setup": [{ "run": "psql -qX -h 127.0.0.1 -U rekey -d rekey -f seed.sql" }],
    });
    let e = [("PGPORT", port.to_string())];
    let env: Vec<(&str, &str)> = e.iter().map(|(k, v)| (*k, v.as_str())).collect();
    t.fresh();
    let j = t.job_with(&env, x.clone());
    j.dbsetup();
    j.build();
    let st = j.status();
    stop(&j);
    assert_eq!(s(&st, "/build/db/verdict"), "copy", "{st:#}");
    assert_eq!(s(&st, "/build/db/noise"), "[\"rekey pg_authid\"]", "{st:#}");
    t.fresh();
    let j2 = t.job_with(&env, x);
    j2.dbsetup();
    let st2 = j2.status();
    let mut penv = t.base_env();
    penv.insert("PATH".into(), format!("{PGBIN}:/usr/bin:/bin"));
    let v = sh(&format!("psql -qAtX -h 127.0.0.1 -p {port} -U rekey -d rekey -c 'select v from seed'"), &t.repo, &penv);
    stop(&j2);
    assert_eq!(s(&st2, "/dbsetup/result"), "restored", "{st2:#}");
    assert_eq!(String::from_utf8_lossy(&v.stdout).trim(), "one");
}

/// A setup step that runs Node on the installed tree (backenly's `npx prisma db push`). The db build must load on
/// the tree the job's setup ran on (its install), the db key holds the install's full key, and a job whose install
/// missed on its declared key is a db miss.
/// protects: component 9 ("the install's full key when a setup step runs Node") and the build's own loads (found on
/// backenly: the build's load ran on a clean tree and `npx` fetched another prisma, MEASURED).
/// fails_when: the build's load #1 fails, the db verdict is not `copy`, job 2 misses, or job 3 (lockfile byte)
/// restores the db copy.
/// no_claim: Prisma itself is not in the toy.
#[test]
fn db_setup_runs_node_on_the_install() {
    let port = 55511;
    let (t, x) = db_toy("dbnode", port, &[("seed.sql", SEED_SQL)], &["node -e \"require('is-number')\" && psql -qX -f seed.sql"]);
    let de = db_env(port);
    let e: Vec<(&str, &str)> = de.iter().map(|(k, v)| (*k, v.as_str())).collect();
    t.fresh();
    let j = t.job_with(&e, x.clone());
    j.install();
    j.dbsetup();
    j.build();
    let st = j.status();
    stop(&j);
    assert_eq!(s(&st, "/build/install/verdict"), "copy", "{st:#}");
    assert_eq!(s(&st, "/build/db/verdict"), "copy", "{st:#}");
    assert_eq!(s(&st, "/build/db/uses_node"), "true", "{st:#}");
    t.fresh();
    let j2 = t.job_with(&e, x.clone());
    j2.install();
    j2.dbsetup();
    let st2 = j2.status();
    stop(&j2);
    assert_eq!(s(&st2, "/install/result"), "restored", "{st2:#}");
    assert_eq!(s(&st2, "/dbsetup/result"), "restored", "{st2:#}");
    let lock = t.read("package-lock.json");
    t.write("package-lock.json", &format!("{lock}\n"));
    t.commit("lock byte");
    t.fresh();
    let j3 = t.job_with(&e, x);
    j3.install();
    j3.dbsetup();
    let st3 = j3.status();
    stop(&j3);
    assert_eq!(s(&st3, "/dbsetup/result"), "full_load", "{st3:#}");
    assert!(s(&st3, "/dbsetup/reason").contains("no full key"), "{st3:#}");
}
