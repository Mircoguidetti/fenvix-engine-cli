//! Code review round 1, the later list items the plan turns into tests (L4, L5, L7, L2, L10). A red test makes the
//! item a defect of this round, fixed in the same change.
mod common;
use common::*;
use serde_json::json;

/// L4: a strace that leaves no log (here a `strace` first on PATH that runs the command untraced).
/// protects: P-B2 (no trace must never mean an empty read set, which would key nothing).
/// fails_when: the verdict is `copy`.
/// no_claim: a truncated log is the same path only when the parser fails; a log that parses is judged as it is.
#[test]
fn l4_no_trace_full_install() {
    let t = Toy::npm("l4", &[("package.json", &pkg("l4", ""))]);
    let fake = t.root.join("fakebin");
    std::fs::create_dir_all(&fake).unwrap();
    std::fs::write(fake.join("strace"), "#!/bin/sh\nwhile [ \"$1\" != \"--\" ]; do shift; done\nshift\nexec \"$@\"\n").unwrap();
    std::fs::set_permissions(fake.join("strace"), std::os::unix::fs::PermissionsExt::from_mode(0o755)).unwrap();
    let path = format!("{}:{}", fake.display(), t.base_env()["PATH"]);
    let j = light_job(&t, &[("PATH", &path)]);
    j.build();
    let st = j.status();
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("no trace"), "{st:#}");
}

/// L5: a reset between the build's installs fails. The install locks a file in node_modules (immutable) only when a
/// marker exists; the marker is created after the job's own install, so the build's first reset succeeds and the reset
/// after #1 fails.
/// protects: the build's clean-tree rule (component 8); a dirty tree must fail the build with its reason.
/// fails_when: the build publishes a copy or a verdict, or the reason is not the reset.
/// no_claim: the job's own install is unaffected (it ran before the marker).
#[test]
fn l5_reset_error_fails_the_build() {
    let marker = format!("/tmp/fxl-l5-marker-{}", std::process::id());
    let script = format!(r#""postinstall": "sh -c 'if [ -e {marker} ]; then echo x > node_modules/.locked && chattr +i node_modules/.locked; fi'""#);
    let t = Toy::npm("l5", &[("package.json", &pkg("l5", &script))]);
    let j = light_job(&t, &[]);
    std::fs::write(&marker, "on").unwrap();
    let o = j.run("build", &[]);
    let st = j.status();
    let _ = std::fs::remove_file(&marker);
    let _ = sh("chattr -i node_modules/.locked", &t.repo, &t.base_env());
    assert!(o.status.success(), "build exits 0 (it never fails the job)");
    assert_eq!(s(&st, "/build/install/built"), "false", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("reset"), "{st:#}");
    let copies = t.store.join("toy__l5/install/copies");
    assert!(std::fs::read_dir(&copies).map(|d| d.count()).unwrap_or(0) == 0, "nothing published");
}

/// L7 (extended in code review round 2, R2-4): `pg_ctl stop` fails while a server really runs in the directory. A
/// real cluster is started on the job's data directory and its postmaster is stopped with SIGSTOP, so `pg_ctl stop`
/// times out (60 s) and the server stays alive. dbsetup must not touch the directory, and the result is `full_load`
/// with the reason. (A stale `postmaster.pid`, whose pid is dead, is R2-4's `cr2_4`: it is removed and dbsetup goes on.)
/// protects: P-I1 ("never writes into a running server's directory" rests on the stop).
/// fails_when: the directory is emptied or written after the failed stop.
/// no_claim: pg_ctl's 60 s stop timeout is part of the test's run time.
#[test]
fn l7_failed_stop_leaves_the_directory() {
    let port = 55593;
    let t = Toy::npm("l7", &[("package.json", &pkg("l7", "")), ("seed.sql", "CREATE TABLE seed(v text);\n")]);
    let data = t.root.join("pgdata");
    std::fs::create_dir_all(&data).unwrap();
    let env = t.base_env();
    let d = data.display();
    ok(&sh(&format!("chown postgres: {d} && chmod 700 {d} && /usr/sbin/runuser -u postgres -- {PGBIN}/initdb -D {d} -A trust -U postgres >/dev/null && /usr/sbin/runuser -u postgres -- {PGBIN}/pg_ctl -D {d} -o '-p {port} -k /tmp -c listen_addresses=127.0.0.1' -w -l /tmp/fxl-l7-{port}.log start >/dev/null"), &t.root, &env), "a live cluster");
    std::fs::write(data.join("marker"), "kept").unwrap();
    let pid: i32 = std::fs::read_to_string(data.join("postmaster.pid")).unwrap().lines().next().unwrap().trim().parse().unwrap();
    unsafe { libc::kill(pid, libc::SIGSTOP) };
    let x = json!({
        "service": { "kind": "postgres", "bin": PGBIN, "port": port, "data": data.display().to_string(), "os_user": "postgres", "user": "postgres", "env": {} },
        "setup": [{ "run": "psql -qX -h 127.0.0.1 -p 55593 -U postgres -f seed.sql" }],
    });
    let j = t.job_with(&[], x);
    let o = j.run("dbsetup", &[]);
    let st = j.status();
    let marker = std::fs::read_to_string(data.join("marker")).unwrap_or_default();
    let pidfile = data.join("postmaster.pid").exists();
    let version = data.join("PG_VERSION").exists();
    unsafe { libc::kill(pid, libc::SIGCONT) };
    let _ = sh(&format!("/usr/sbin/runuser -u postgres -- {PGBIN}/pg_ctl -D {d} -m immediate -w stop"), &t.root, &env);
    assert!(!o.status.success(), "the setup cannot run");
    assert_eq!(s(&st, "/dbsetup/result"), "full_load", "{st:#}");
    assert!(s(&st, "/dbsetup/reason").contains("did not stop"), "{st:#}");
    assert_eq!(marker, "kept", "the directory is not touched");
    assert!(pidfile && version, "the cluster is left as it is");
}

/// L2: a HOME state file that is noisy (#1 vs #3) and also holds a per-run value. The F-1h proof must fail, so the
/// per-run names stay in the key.
/// protects: FM6 (a per-run name dropped without proof), through the F-1i noise set.
/// fails_when: the proof passes, or a job with another run id restores the copy.
/// no_claim: a per-run value inside the tree is MF-F9's fixture.
#[test]
fn l2_noisy_home_file_with_run_value_fails_proof() {
    let script = r#""postinstall": "node -e \"const p=process.env.HOME+'/.cache/prisma';require('fs').mkdirSync(p,{recursive:true});require('fs').writeFileSync(p+'/state',process.env.GITHUB_RUN_ID+' '+Math.random())\"""#;
    let t = Toy::npm("l2", &[("package.json", &pkg("l2", script))]);
    let j = light_job(&t, &[]);
    j.build();
    let st = j.status();
    assert_eq!(s(&st, "/build/install/verdict"), "copy", "HOME-only noise (F-1i): {st:#}");
    assert_eq!(s(&st, "/build/install/f1h_proof"), "failed", "{st:#}");
    let st2 = light_job(&t, &[("GITHUB_RUN_ID", "777777")]).status();
    assert_eq!(s(&st2, "/install/result"), "full_install", "{st2:#}");
}

/// L10: a postinstall reads a loopback daemon (curl to 127.0.0.1) or a unix socket (curl --unix-socket). Both are
/// inputs the key cannot see.
/// protects: P-B3 (loopback is excluded as "not network", but a local daemon's answer is still an input).
/// fails_when: either verdict is `copy`.
/// no_claim: the job's own service on its declared port is allowed for the db setup steps (db.rs), not here.
#[test]
fn l10_loopback_and_unix_socket_full_install() {
    let srv = tempfile::tempdir_in("/tmp").unwrap();
    let sock = srv.path().join("d.sock");
    let port = 19000 + (std::process::id() % 900) as u16;
    struct Kill(std::process::Child);
    impl Drop for Kill {
        fn drop(&mut self) {
            let _ = self.0.kill();
        }
    }
    let _child = Kill(std::process::Command::new(format!("{NODE22}/node"))
        .arg("-e")
        .arg(format!(
            "const h=(q,r)=>r.end('daemon\\n');require('http').createServer(h).listen({port},'127.0.0.1');require('http').createServer(h).listen('{}')",
            sock.display()
        ))
        .spawn()
        .unwrap());
    std::thread::sleep(std::time::Duration::from_millis(500));
    let mut verdicts = vec![];
    for (name, cmd) in [
        ("l10a", format!("curl -fsS --noproxy '*' -o node_modules/.d http://127.0.0.1:{port}/")),
        ("l10b", format!("curl -fsS --unix-socket {} -o node_modules/.d http://x/", sock.display())),
    ] {
        let script = format!(r#""postinstall": "{cmd}""#);
        let t = Toy::npm(name, &[("package.json", &pkg(name, &script))]);
        let j = light_job(&t, &[]);
        assert_eq!(t.read("node_modules/.d"), "daemon\n", "precondition: the postinstall read the daemon");
        j.build();
        let st = j.status();
        verdicts.push((name, s(&st, "/build/install/verdict"), s(&st, "/build/install/reason")));
    }
    for (name, v, r) in &verdicts {
        assert_eq!(v, "full_install", "{name}: {r}");
    }
}
