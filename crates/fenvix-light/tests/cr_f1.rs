//! Code review round 1 (block F build, `claude/release-1..claude/block-f-build` at 35a74bc09): failing tests for the
//! defects found. Each test runs the real `fenvix-light` binary, as the T1 fixtures do, and asserts what serial (the
//! plain job) gives. Every one of them FAILS on 35a74bc09.
//!
//! Run: `cargo test -p fenvix-light --test cr_f1 -- --test-threads=1 --nocapture`
mod common;
use common::*;
use serde_json::json;
use std::os::unix::process::ExitStatusExt;

// ------------------------------------------------------------------------------------------------ helpers

fn host_ip() -> String {
    let ip = String::from_utf8(std::process::Command::new("hostname").arg("-I").output().unwrap().stdout).unwrap();
    ip.split_whitespace().next().expect("a non-loopback address").to_string()
}

/// A tiny HTTP server on this machine's non-loopback address that serves `<dir>/engine.txt` (read per request).
struct Srv {
    child: std::process::Child,
    dir: tempfile::TempDir,
    ip: String,
    port: u16,
}
impl Srv {
    fn new(port: u16, body: &str) -> Srv {
        let ip = host_ip();
        let dir = tempfile::tempdir_in("/tmp").unwrap();
        std::fs::write(dir.path().join("engine.txt"), body).unwrap();
        let child = std::process::Command::new(format!("{NODE22}/node"))
            .arg("-e")
            .arg(format!(
                "require('http').createServer((q,r)=>r.end(require('fs').readFileSync('{}/engine.txt'))).listen({port},'{ip}')",
                dir.path().display()
            ))
            .spawn()
            .unwrap();
        std::thread::sleep(std::time::Duration::from_millis(500));
        Srv { child, dir, ip, port }
    }
    fn set(&self, body: &str) {
        std::fs::write(self.dir.path().join("engine.txt"), body).unwrap();
    }
}
impl Drop for Srv {
    fn drop(&mut self) {
        let _ = self.child.kill();
    }
}

fn db_extra(t: &Toy, port: u16, setup: &[&str]) -> serde_json::Value {
    json!({
        "service": {
            "kind": "postgres", "bin": PGBIN, "port": port, "data": t.root.join("pgdata").display().to_string(),
            "os_user": "postgres", "user": "postgres", "image": "local-postgresql-16",
            "env": { "POSTGRES_USER": "postgres" }
        },
        "setup": setup.iter().map(|c| json!({ "run": c })).collect::<Vec<_>>(),
    })
}

fn db_env(port: u16) -> Vec<(&'static str, String)> {
    vec![("PGHOST", "127.0.0.1".into()), ("PGPORT", port.to_string()), ("PGUSER", "postgres".into()), ("PGDATABASE", "postgres".into())]
}

fn psql(t: &Toy, port: u16, sql: &str) -> String {
    let mut env = t.base_env();
    env.insert("PATH".into(), format!("{PGBIN}:/usr/bin:/bin"));
    let o = sh(&format!("psql -qAtX -h 127.0.0.1 -p {port} -U postgres -d postgres -c \"{sql}\""), &t.repo, &env);
    String::from_utf8_lossy(&o.stdout).trim().to_string() + &String::from_utf8_lossy(&o.stderr)
}

// ------------------------------------------------------------------------------------------------ D1

/// D1 (db.rs `full` + `build`: node_modules reads replaced by the install's full key). The install key stands for
/// node_modules only when the install's verdict is `copy`; on a `full_install` verdict (here: a non-deterministic
/// postinstall, MF-F14's) the tree is NOT a function of the key. The setup step reads that tree into the database.
/// serial: the seed row equals the job's own `node_modules/.rand`. light: job 2 restores the db copy built from job 1's
/// tree, so the row is job 1's value.
#[test]
fn cr_d1_db_node_reads_nondeterministic_install_output() {
    let port = 55591;
    let pj = pkg("crd1", r#""postinstall": "node -e \"require('fs').writeFileSync('node_modules/.rand', String(Math.random()).slice(2))\"""#);
    let setup = "v=$(node -p \"require('fs').readFileSync('node_modules/.rand','utf8')\"); psql -qX -c \"CREATE TABLE seed(v text); INSERT INTO seed VALUES ('$v')\"\n";
    let t = Toy::npm("crd1", &[("package.json", &pj), ("setup.sh", setup)]);
    let x = db_extra(&t, port, &["sh setup.sh"]);
    let de = db_env(port);
    let e: Vec<(&str, &str)> = de.iter().map(|(k, v)| (*k, v.as_str())).collect();
    // job 1: miss, full install, full load, build
    t.fresh();
    let j = t.job_with(&e, x.clone());
    j.install();
    j.dbsetup();
    j.build();
    let st = j.status();
    ok(&j.run("stop", &[]), "stop");
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "precondition (MF-F14): {st:#}");
    // job 2: a new full install (a new .rand), then dbsetup
    t.fresh();
    let j2 = t.job_with(&e, x);
    j2.install();
    j2.dbsetup();
    let st2 = j2.status();
    let row = psql(&t, port, "select v from seed");
    ok(&j2.run("stop", &[]), "stop");
    let tree = t.read("node_modules/.rand");
    eprintln!("CR-D1 build.db={} dbsetup={} ({}) row={row} tree={tree}", s(&st, "/build/db/verdict"), s(&st2, "/dbsetup/result"), s(&st2, "/dbsetup/reason"));
    assert_eq!(row, tree.trim(), "the job's database must equal serial (the row comes from this job's own install): {st2:#}");
}

// ------------------------------------------------------------------------------------------------ D2

/// D2 (db.rs `fingerprint`: unlogged relations are compared by presence only; pg_basebackup never copies an
/// unlogged table's data). A setup step fills an UNLOGGED table. serial: 1 row. light: the restored copy has 0 rows,
/// and the build's checks (copy vs #1, #1 vs #3) cannot see it.
#[test]
fn cr_d2_unlogged_table_data_lost_by_db_copy() {
    let port = 55592;
    let t = Toy::npm("crd2", &[("package.json", &pkg("crd2", "")), ("seed.sql", "CREATE UNLOGGED TABLE u(v text); INSERT INTO u VALUES ('x');\n")]);
    let x = db_extra(&t, port, &["psql -qX -f seed.sql"]);
    let de = db_env(port);
    let e: Vec<(&str, &str)> = de.iter().map(|(k, v)| (*k, v.as_str())).collect();
    t.fresh();
    let j = t.job_with(&e, x.clone());
    j.dbsetup();
    let serial = psql(&t, port, "select count(*) from u");
    j.build();
    let st = j.status();
    ok(&j.run("stop", &[]), "stop");
    t.fresh();
    let j2 = t.job_with(&e, x);
    j2.dbsetup();
    let st2 = j2.status();
    let light = psql(&t, port, "select count(*) from u");
    ok(&j2.run("stop", &[]), "stop");
    eprintln!("CR-D2 build.db={} ({}) dbsetup={} serial_rows={serial} light_rows={light}", s(&st, "/build/db/verdict"), s(&st, "/build/db/reason"), s(&st2, "/dbsetup/result"));
    assert_eq!(serial, "1", "precondition");
    assert_eq!(light, serial, "the restored database must equal a fresh load: {st2:#}");
}

// ------------------------------------------------------------------------------------------------ D3

/// D3 (lockfile.rs `pinned` + trace.rs `judge_net`): a postinstall downloads a mutable file whose URL path happens
/// to hold `7.0.0` (the version of an unrelated dependency, is-number, in the lockfile). It counts as pinned, the
/// verdict is `copy`, the URL string is the only thing keyed. The served file changes; job 2 restores the old one.
#[test]
fn cr_d3_version_token_pin_restores_stale_download() {
    let srv = Srv::new(19591, "engine=v1\n");
    let fetch = format!(
        "require('http').get('http://{}:{}/7.0.0/engine.txt', r => {{ let d = ''; r.on('data', x => d += x); r.on('end', () => require('fs').writeFileSync('node_modules/.engine', d)); }});\n",
        srv.ip, srv.port
    );
    let t = Toy::npm("crd3", &[("package.json", &pkg("crd3", r#""postinstall": "node fetch.js""#)), ("fetch.js", &fetch)]);
    let j = light_job(&t, &[]);
    j.build();
    let st = j.status();
    srv.set("engine=v2\n");
    let j2 = light_job(&t, &[]);
    let st2 = j2.status();
    let tree = t.read("node_modules/.engine");
    eprintln!("CR-D3 build.install={} ({}) pins={} job2={} tree={tree:?}", s(&st, "/build/install/verdict"), s(&st, "/build/install/reason"), s(&st, "/build/install/net/pins"), s(&st2, "/install/result"));
    assert_eq!(tree, "engine=v2\n", "serial downloads the current file; a restore must not stand in for it: {st2:#}");
}

// ------------------------------------------------------------------------------------------------ D4

/// D4 (trace.rs `judge_net`): a Node process makes one hooked request (a lockfile `resolved` URL, registry) and one
/// raw socket connection (`net.connect`, not seen by the hook) to a non-loopback server, and writes the answer into
/// node_modules. P-B3 rule 1 makes every strace connect network; rules 3-4 make a request without a lockfile URL or
/// a pin an offense. The code flags a Node pid only when it has zero hooked requests, so the verdict is `copy`.
#[test]
fn cr_d4_node_raw_connect_beside_a_hooked_request() {
    let srv = Srv::new(19592, "engine=v1\n");
    let fetch = format!(
        concat!(
            "require('https').get('https://registry.npmjs.org/is-number/-/is-number-7.0.0.tgz', r => r.resume()).on('error', () => {{}});\n",
            "const s = require('net').connect({port}, '{ip}', () => s.write('GET /engine.txt HTTP/1.0\\r\\nHost: x\\r\\n\\r\\n'));\n",
            "let d = ''; s.on('data', x => d += x);\n",
            "s.on('end', () => {{ require('fs').writeFileSync('node_modules/.engine', d.split('\\r\\n\\r\\n').slice(1).join('')); process.exit(0); }});\n"
        ),
        port = srv.port,
        ip = srv.ip
    );
    let t = Toy::npm("crd4", &[("package.json", &pkg("crd4", r#""postinstall": "node fetch.js""#)), ("fetch.js", &fetch)]);
    let j = light_job(&t, &[]);
    j.build();
    let st = j.status();
    srv.set("engine=v2\n");
    let j2 = light_job(&t, &[]);
    let st2 = j2.status();
    let tree = t.read("node_modules/.engine");
    eprintln!("CR-D4 build.install={} ({}) job2={} tree={tree:?}", s(&st, "/build/install/verdict"), s(&st, "/build/install/reason"), s(&st2, "/install/result"));
    assert_eq!(tree, "engine=v2\n", "serial fetches the current answer: {st2:#}");
}

// ------------------------------------------------------------------------------------------------ D5

/// D5 (build.rs `excluded` + install.rs `prestate`): reads under `npm_prefix` leave the key (P-B2: "paths under the
/// copy roots ... whose empty pre-state B5 checks"), but B5 checks the npm prefix only when the install itself created
/// it. A step before the install puts a tool in the prefix; the install's postinstall uses it. The build ran without
/// it (reset_tree removes the prefix), the key does not see it, the pre-state check does not see it.
#[test]
fn cr_d5_npm_prefix_content_unkeyed_and_unchecked() {
    let t = Toy::npm("crd5", &[("package.json", &pkg("crd5", r#""postinstall": "sh -c '(gen-tool || echo none) > node_modules/.gen'""#))]);
    let prefix = t.root.join("prefix");
    let path = format!("{}/bin:{}", prefix.display(), t.base_env()["PATH"]);
    let extra = json!({ "npm_prefix": prefix.display().to_string() });
    // job 1: no tool in the prefix; miss, build
    t.fresh();
    let _ = std::fs::remove_dir_all(&prefix);
    let j = t.job_with(&[("PATH", &path)], extra.clone());
    j.install();
    j.build();
    let st = j.status();
    // job 2: an earlier step installed `gen-tool` into the prefix
    t.fresh();
    std::fs::create_dir_all(prefix.join("bin")).unwrap();
    std::fs::write(prefix.join("bin/gen-tool"), "#!/bin/sh\necho v2\n").unwrap();
    std::fs::set_permissions(prefix.join("bin/gen-tool"), std::os::unix::fs::PermissionsExt::from_mode(0o755)).unwrap();
    let j2 = t.job_with(&[("PATH", &path)], extra);
    j2.install();
    let st2 = j2.status();
    let tree = t.read("node_modules/.gen");
    eprintln!("CR-D5 build.install={} ({}) job2={} ({}) tree={tree:?}", s(&st, "/build/install/verdict"), s(&st, "/build/install/reason"), s(&st2, "/install/result"), s(&st2, "/install/reason"));
    assert_eq!(tree.trim(), "v2", "serial runs the prefix's tool: {st2:#}");
}

// ------------------------------------------------------------------------------------------------ D6

/// D6 (install.rs `fallback`): with the switch on, an install killed by a signal exits 255 (`code().unwrap_or(-1)`);
/// with the switch off (`exec`) the caller sees the signal itself, as today's job does. "Exit codes passed through
/// unchanged" (the full-install fallback is the job's own command, unchanged).
#[test]
fn cr_d6_signal_exit_passed_through() {
    let td = tempfile::tempdir_in("/tmp").unwrap();
    let rec = td.path().join("rec");
    std::fs::create_dir_all(&rec).unwrap();
    let jp = rec.join("JOB.json");
    std::fs::write(
        &jp,
        serde_json::to_string(&json!({ "repository": "toy/crd6", "root": td.path().display().to_string(), "install": ["npm ci"], "record": rec.display().to_string() }))
            .unwrap(),
    )
    .unwrap();
    let run = |light: Option<&str>| {
        let mut c = std::process::Command::new(BIN);
        c.args(["install", "--job"]).arg(&jp).args(["--", "bash", "-c", "kill -TERM $$"]).env("FENVIX_LIGHT_STORE", td.path().join("store"));
        match light {
            Some(v) => c.env("FENVIX_LIGHT", v),
            None => c.env_remove("FENVIX_LIGHT"),
        };
        c.status().unwrap()
    };
    let off = run(None);
    let on = run(Some("step1"));
    eprintln!("CR-D6 off: code={:?} signal={:?}; step1: code={:?} signal={:?}", off.code(), off.signal(), on.code(), on.signal());
    assert_eq!((on.code(), on.signal()), (off.code(), off.signal()), "the install's own exit status, unchanged");
}

// ------------------------------------------------------------------------------------------------ D7

/// D7 (install.rs `cmd`): `install --job JOB.json -- <cmd>` keys and gates `JOB.json`'s `install`, but on a miss runs
/// `<cmd>`. When they differ, a hit restores the output of a command the job did not ask for, and `<cmd>` never runs.
#[test]
fn cr_d7_argv_not_the_keyed_command() {
    let t = Toy::npm("crd7", &[("package.json", &pkg("crd7", ""))]);
    build_copy(&t, &[]);
    t.fresh();
    let j2 = t.job(&[]);
    let o = j2.run("install", &["--", "bash", "-c", "npm ci --no-audit --no-fund && echo extra > node_modules/.extra"]);
    ok(&o, "install");
    let st2 = j2.status();
    let extra = t.read("node_modules/.extra");
    eprintln!("CR-D7 job2={} extra={extra:?}", s(&st2, "/install/result"));
    assert_eq!(extra.trim(), "extra", "the command given is the job's command (serial runs it): {st2:#}");
}
