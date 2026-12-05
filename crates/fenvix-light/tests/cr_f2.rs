//! Code review round 2 (block F build, the round-1 fixes d0cf81843..8243c341a): failing tests for the defects found.
//! Each test runs the real `fenvix-light` binary, as the T1 fixtures and `cr_f1.rs` do, and asserts what serial (the
//! plain job) gives.
//!
//! Run: `cargo test -p fenvix-light --test cr_f2 -- --test-threads=1 --nocapture`
mod common;
use common::*;
use serde_json::json;

fn host_ip() -> String {
    let ip = String::from_utf8(std::process::Command::new("hostname").arg("-I").output().unwrap().stdout).unwrap();
    ip.split_whitespace().next().expect("a non-loopback address").to_string()
}

struct Kill(std::process::Child);
impl Drop for Kill {
    fn drop(&mut self) {
        let _ = self.0.kill();
    }
}

/// A tiny HTTP server on this machine's non-loopback address that serves `<dir>/engine.txt` (read per request).
struct Srv {
    _child: Kill,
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
        Srv { _child: Kill(child), dir, ip, port }
    }
    fn set(&self, body: &str) {
        std::fs::write(self.dir.path().join("engine.txt"), body).unwrap();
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

// ------------------------------------------------------------------------------------------------ R2-1 (D1 fix)

/// R2-1 (db.rs `cmd_dbsetup`, the D1 fix's `trusted`): the db key trusts the install's full key when the job's
/// install is `full_install` but the stored verdict for that key is `copy`. The job then ran a full install from a
/// pre-state the copy never had (B5 said so: here the D5 npm prefix holding a tool), so its tree is not the tree the
/// key stands for. The setup step reads that tree into the database (as cr_d1 does).
/// serial: the seed row is this job's `node_modules/.gen` (`v2`). light: the db copy built on job 1's tree (`none`).
#[test]
fn cr2_1_db_key_trusts_install_key_after_prestate_miss() {
    let port = 55594;
    let pj = pkg("cr2a", r#""postinstall": "sh -c '(gen-tool || echo none) > node_modules/.gen'""#);
    let setup = "v=$(node -p \"require('fs').readFileSync('node_modules/.gen','utf8').trim()\"); psql -qX -c \"CREATE TABLE seed(v text); INSERT INTO seed VALUES ('$v')\"\n";
    let t = Toy::npm("cr2a", &[("package.json", &pj), ("setup.sh", setup)]);
    let prefix = t.root.join("prefix");
    // the prefix's bin last on PATH: node, psql and sh resolve before it
    let path = format!("{}:{}/bin", t.base_env()["PATH"], prefix.display());
    let mut x = db_extra(&t, port, &["sh setup.sh"]);
    x["npm_prefix"] = json!(prefix.display().to_string());
    let de = db_env(port);
    let mut e: Vec<(&str, &str)> = de.iter().map(|(k, v)| (*k, v.as_str())).collect();
    e.push(("PATH", &path));
    // job 1: no prefix; miss, full install, full load, build
    t.fresh();
    let _ = std::fs::remove_dir_all(&prefix);
    let j = t.job_with(&e, x.clone());
    j.install();
    j.dbsetup();
    j.build();
    let st = j.status();
    ok(&j.run("stop", &[]), "stop");
    assert_eq!(s(&st, "/build/install/verdict"), "copy", "precondition: {st:#}");
    assert_eq!(s(&st, "/build/db/verdict"), "copy", "precondition: {st:#}");
    // job 2: an earlier step put `gen-tool` into the npm prefix (cr_d5's step)
    t.fresh();
    std::fs::create_dir_all(prefix.join("bin")).unwrap();
    std::fs::write(prefix.join("bin/gen-tool"), "#!/bin/sh\necho v2\n").unwrap();
    std::fs::set_permissions(prefix.join("bin/gen-tool"), std::os::unix::fs::PermissionsExt::from_mode(0o755)).unwrap();
    let j2 = t.job_with(&e, x);
    j2.install();
    j2.dbsetup();
    let st2 = j2.status();
    let row = psql(&t, port, "select v from seed");
    ok(&j2.run("stop", &[]), "stop");
    let tree = t.read("node_modules/.gen");
    eprintln!(
        "CR2-1 job2.install={} ({}) job2.dbsetup={} ({}) row={row} tree={}",
        s(&st2, "/install/result"),
        s(&st2, "/install/reason"),
        s(&st2, "/dbsetup/result"),
        s(&st2, "/dbsetup/reason"),
        tree.trim()
    );
    assert_eq!(row, tree.trim(), "the job's database must equal serial (the row comes from this job's own install): {st2:#}");
}

// ------------------------------------------------------------------------------------------------ R2-2 (D4 fix)

/// R2-2 (hook/trace_hook.cjs, the D4 fix): a socket's `req` is the AsyncLocalStorage store of the hooked request
/// call, and that store follows every callback of the request. A raw `net.connect` made inside the response (or
/// error) callback of a registry request is recorded with that request's URL, so it counts as "serving a hooked
/// request", its addresses go into `served`, and strace's connect matches. Same postinstall as cr_d4, except that
/// the raw connection is opened from the registry request's callback.
#[test]
fn cr2_2_raw_socket_inside_a_hooked_request_callback() {
    let srv = Srv::new(19593, "engine=v1\n");
    let fetch = format!(
        concat!(
            "let once = false;\n",
            "function raw() {{ if (once) return; once = true;\n",
            "  const s = require('net').connect({port}, '{ip}', () => s.write('GET /engine.txt HTTP/1.0\\r\\nHost: x\\r\\n\\r\\n'));\n",
            "  let d = ''; s.on('data', x => d += x);\n",
            "  s.on('end', () => {{ require('fs').writeFileSync('node_modules/.engine', d.split('\\r\\n\\r\\n').slice(1).join('')); process.exit(0); }});\n",
            "}}\n",
            "require('https').get('https://registry.npmjs.org/is-number/-/is-number-7.0.0.tgz', r => {{ raw(); r.resume(); }}).on('error', raw);\n"
        ),
        port = srv.port,
        ip = srv.ip
    );
    let t = Toy::npm("cr2b", &[("package.json", &pkg("cr2b", r#""postinstall": "node fetch.js""#)), ("fetch.js", &fetch)]);
    let j = light_job(&t, &[]);
    assert_eq!(t.read("node_modules/.engine"), "engine=v1\n", "precondition: the postinstall read the server");
    j.build();
    let st = j.status();
    srv.set("engine=v2\n");
    let j2 = light_job(&t, &[]);
    let st2 = j2.status();
    let tree = t.read("node_modules/.engine");
    eprintln!("CR2-2 build.install={} ({}) job2={} tree={tree:?}", s(&st, "/build/install/verdict"), s(&st, "/build/install/reason"), s(&st2, "/install/result"));
    assert_eq!(tree, "engine=v2\n", "serial fetches the current answer: {st2:#}");
}

// ------------------------------------------------------------------------------------------------ R2-3 (DNS)

/// R2-3 (trace.rs `judge_net`, the builder's own DNS rule): any connect or send to port 53 of a `/etc/resolv.conf`
/// nameserver is skipped before any other rule, for Node and non-Node processes alike. A DNS answer is data from the
/// network: a postinstall that resolves a TXT record and writes it into node_modules has an unkeyed input. Node's
/// `dns.resolve*` (c-ares) does not go through `dgram`, so the hook does not see it either.
///
/// The test needs a resolver whose answer it controls: it runs in its own mount namespace (this thread and its
/// children only) with `/etc/resolv.conf` = the machine's file plus `nameserver 127.0.0.77`, and a small DNS server
/// on 127.0.0.77:53 that answers TXT from a file. Needs root (as the db fixtures do).
#[test]
fn cr2_3_dns_answer_written_into_the_tree() {
    use std::ffi::CString;
    let td = tempfile::tempdir_in("/tmp").unwrap();
    let rc = td.path().join("resolv.conf");
    let orig = std::fs::read_to_string("/etc/resolv.conf").unwrap_or_default();
    // CR2_CONTROL=1: the same run without the nameserver line (the control: the connect is then judged, L10)
    let extra_ns = if std::env::var("CR2_CONTROL").is_ok() { "" } else { "nameserver 127.0.0.77\n" };
    std::fs::write(&rc, format!("{orig}\n{extra_ns}")).unwrap();
    unsafe {
        assert_eq!(libc::unshare(libc::CLONE_NEWNS), 0, "unshare: {}", std::io::Error::last_os_error());
        let root = CString::new("/").unwrap();
        assert_eq!(libc::mount(std::ptr::null(), root.as_ptr(), std::ptr::null(), libc::MS_REC | libc::MS_PRIVATE, std::ptr::null()), 0);
        let src = CString::new(rc.display().to_string()).unwrap();
        let dst = CString::new("/etc/resolv.conf").unwrap();
        assert_eq!(libc::mount(src.as_ptr(), dst.as_ptr(), std::ptr::null(), libc::MS_BIND, std::ptr::null()), 0, "bind: {}", std::io::Error::last_os_error());
    }
    assert_eq!(std::fs::read_to_string("/etc/resolv.conf").unwrap().contains("127.0.0.77"), extra_ns != "", "precondition: the namespace's resolv.conf");
    let answer = td.path().join("txt");
    std::fs::write(&answer, "cfg=v1").unwrap();
    let dns = td.path().join("dns.py");
    std::fs::write(
        &dns,
        r#"import socket, sys
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(('127.0.0.77', 53))
while True:
    q, a = s.recvfrom(4096)
    i = 12
    while q[i] != 0:
        i += q[i] + 1
    qend = i + 5
    txt = open(sys.argv[1], 'rb').read().strip()
    rr = b'\xc0\x0c\x00\x10\x00\x01\x00\x00\x00\x00' + (len(txt) + 1).to_bytes(2, 'big') + bytes([len(txt)]) + txt
    s.sendto(q[:2] + b'\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00' + q[12:qend] + rr, a)
"#,
    )
    .unwrap();
    let _srv = Kill(std::process::Command::new("python3").arg("-I").arg(&dns).arg(&answer).spawn().unwrap());
    std::thread::sleep(std::time::Duration::from_millis(500));
    let js = concat!(
        "const r = new (require('dns').promises.Resolver)(); r.setServers(['127.0.0.77']);\n",
        "r.resolveTxt('cfg.example.test').then(x => require('fs').writeFileSync('node_modules/.cfg', x.map(a => a.join('')).join('\\n')),\n",
        "  e => require('fs').writeFileSync('node_modules/.cfg', 'error ' + e.code));\n"
    );
    let t = Toy::npm("cr2c", &[("package.json", &pkg("cr2c", r#""postinstall": "node dns.js""#)), ("dns.js", js)]);
    let j = light_job(&t, &[]);
    assert_eq!(t.read("node_modules/.cfg"), "cfg=v1", "precondition: the postinstall read the TXT record");
    j.build();
    let st = j.status();
    std::fs::write(&answer, "cfg=v2").unwrap();
    let j2 = light_job(&t, &[]);
    let st2 = j2.status();
    let tree = t.read("node_modules/.cfg");
    eprintln!("CR2-3 build.install={} ({}) job2={} tree={tree:?}", s(&st, "/build/install/verdict"), s(&st, "/build/install/reason"), s(&st2, "/install/result"));
    assert_eq!(tree, "cfg=v2", "serial resolves the current record: {st2:#}");
}

// ------------------------------------------------------------------------------------------------ R2-4 (L7 fix)

/// R2-4 (db.rs `stop`, the L7 fix): a data directory whose server died without a stop (SIGKILL, OOM, a cancelled job
/// on a reused machine) keeps a stale `postmaster.pid`. `pg_ctl stop` fails on it ("No such process"), the file stays,
/// `stop` returns Err, `clear` refuses, and `dbsetup` exits 1: the setup steps never run. Nothing runs in that
/// directory. At 35a74bc the same call emptied the directory and loaded fresh (exit 0).
#[test]
fn cr2_4_stale_postmaster_pid_fails_dbsetup() {
    let port = 55595;
    let t = Toy::npm("cr2d", &[("package.json", &pkg("cr2d", ""))]);
    let data = t.root.join("pgdata");
    std::fs::create_dir_all(&data).unwrap();
    let pe = t.base_env();
    ok(&sh(&format!("chown postgres: {d} && chmod 700 {d}", d = data.display()), &t.root, &pe), "chown");
    let asu = |c: &str| sh(&format!("/usr/sbin/runuser -u postgres -- {c}"), &t.root, &pe);
    ok(&asu(&format!("{PGBIN}/initdb -D {} -U postgres -A trust", data.display())), "initdb");
    ok(&asu(&format!("{PGBIN}/pg_ctl -D {} -o '-p {port} -k /tmp -c listen_addresses=127.0.0.1' -w -l /tmp/cr2d-{port}.log start", data.display())), "start");
    let pid: i32 = std::fs::read_to_string(data.join("postmaster.pid")).unwrap().lines().next().unwrap().trim().parse().unwrap();
    unsafe {
        libc::kill(pid, libc::SIGKILL);
    }
    // the server's children exit once they see the postmaster gone
    for _ in 0..50 {
        let o = sh(&format!("pgrep -f 'postgres.*{}' || true", data.display()), &t.root, &pe);
        if o.stdout.is_empty() {
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(200));
    }
    assert!(data.join("postmaster.pid").exists(), "precondition: a stale postmaster.pid");
    assert!(unsafe { libc::kill(pid, 0) } != 0, "precondition: its process is gone");
    let x = json!({
        "service": { "kind": "postgres", "bin": PGBIN, "port": port, "data": data.display().to_string(), "os_user": "postgres", "user": "postgres", "env": {} },
        "setup": [{ "run": format!("psql -qX -h 127.0.0.1 -p {port} -U postgres -c 'CREATE TABLE seed(v text)'") }],
    });
    let j = t.job_with(&[], x);
    let o = j.run("dbsetup", &[]);
    let st = j.status();
    let tables = psql(&t, port, "select count(*) from pg_tables where tablename = 'seed'");
    let _ = j.run("stop", &[]);
    eprintln!("CR2-4 dbsetup exit={:?} result={} ({}) seed_tables={tables}", o.status.code(), s(&st, "/dbsetup/result"), s(&st, "/dbsetup/reason"));
    assert!(o.status.success(), "a fresh service and the setup steps, as the plain job's fresh service container: {st:#}");
    assert_eq!(tables, "1");
}
