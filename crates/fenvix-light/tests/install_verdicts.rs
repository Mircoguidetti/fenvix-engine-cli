//! T1, the build's verdict rules (plan component 8: F-1, F-1c, F-1f, F-1i, F-1h, P-B3, P-B5, MF-F19).
mod common;
use common::*;

fn verdict_of(t: &Toy, env: &[(&str, &str)]) -> serde_json::Value {
    let j = light_job(t, env);
    j.build();
    j.status()
}

/// MF-F9 (F-1h proof passes): install #2 with every per-run name changed equals #1 under F-1f and F-1i, so the
/// per-run names leave the key. MP-F1 on the same toy: two jobs whose per-run values differ get the same key and the
/// second hits.
/// protects: F-1h (a key that would never hit on a runner) without a false green.
/// fails_when: the proof is not run, or it passes while #2 differs, or the second job misses.
/// no_claim: backenly's and rekey's keys (`26e3e158...`, `2b30a4ff...`) are the exam's, not this toy's.
#[test]
fn mf_f9_mp_f1_f1h_proof_passes_and_hits() {
    let t = Toy::npm("mff9", &[("package.json", &pkg("mff9", ""))]);
    let j1 = build_copy(&t, &[]);
    let st = j1.status();
    assert_eq!(s(&st, "/build/install/f1h_proof"), "passed", "{st:#}");
    let k1 = s(&st, "/build/install/key");
    let j2 = light_job(&t, &[("GITHUB_RUN_ID", "999999"), ("RUNNER_TRACKING_ID", "github_other"), ("GITHUB_SHA", "0000000000000000000000000000000000000000")]);
    let st2 = j2.status();
    assert_eq!(s(&st2, "/install/result"), "restored", "{st2:#}");
    assert_eq!(s(&st2, "/install/full_key"), k1);
}

/// MF-F9 (F-1h proof fails): a postinstall writes a listed variable into the tree. #2 differs from #1, so the names
/// stay in the key and a job with another run id misses.
/// protects: FM6 (a per-run name dropped without proof).
/// fails_when: the proof passes, or the job with another run id hits.
/// no_claim: does not test the HOME-only noise rule (F-1i), only the tree.
#[test]
fn mf_f9_f1h_proof_fails_keeps_names() {
    let t = Toy::npm("mff9b", &[("package.json", &pkg("mff9b", r#""postinstall": "sh -c 'echo $GITHUB_RUN_ID > node_modules/.run'""#))]);
    let j1 = build_copy(&t, &[]);
    let st = j1.status();
    assert_eq!(s(&st, "/build/install/f1h_proof"), "failed", "{st:#}");
    let st2 = light_job(&t, &[("GITHUB_RUN_ID", "424242")]).status();
    assert_eq!(s(&st2, "/install/result"), "full_install", "{st2:#}");
    assert_eq!(t.read("node_modules/.run").trim(), "424242");
}

/// MF-F10: a postinstall (Node) fetches an unpinned URL (the registry host, but not a lockfile `resolved` URL).
/// protects: FM7, P-B3 rules 3 and 4.
/// fails_when: the verdict is `copy`.
/// no_claim: a pinned download (a lockfile version in the URL) is not exercised here.
#[test]
fn mf_f10_node_unpinned_fetch_full_install() {
    let t = Toy::npm(
        "mff10",
        &[("package.json", &pkg("mff10", r#""postinstall": "node -e \"fetch('https://registry.npmjs.org/is-odd/latest').then(r=>r.text()).then(t=>require('fs').writeFileSync('node_modules/.latest',t))\"""#))],
    );
    let st = verdict_of(&t, &[]);
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("network"), "{st:#}");
}

/// fx3 (reviewer, P-B3): `curl` (not Node) fetches from the registry host, then Node fetches another unpinned URL.
/// protects: P-B3 rules 2 and 3 (a non-Node connect; the registry host is not the registry).
/// fails_when: the verdict is `copy`.
/// no_claim: whether the proxy or a direct connection carried the request; both are counted.
#[test]
fn fx3_curl_registry_host_full_install() {
    let t = Toy::npm(
        "fx3",
        &[("package.json", &pkg("fx3", r#""postinstall": "curl -fsS -o node_modules/.latest https://registry.npmjs.org/is-number/latest""#))],
    );
    let st = verdict_of(&t, &[]);
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("network"), "{st:#}");
}

/// fx4 (reviewer, P-B3): a postinstall fetches an unpinned file with `curl` from a non-loopback address.
/// protects: P-B3 rule 1 and 2 (strace `connect`, pid kept; not Node).
/// fails_when: the verdict is `copy`; then serial and the restored copy differ when the served file changes.
/// no_claim: the server is this machine's own non-loopback address (192.0.2.2 here, MEASURED `hostname -I`).
#[test]
fn fx4_curl_non_loopback_full_install() {
    let ip = String::from_utf8(std::process::Command::new("hostname").arg("-I").output().unwrap().stdout).unwrap();
    let ip = ip.split_whitespace().next().expect("a non-loopback address").to_string();
    let srv = tempfile::tempdir_in("/tmp").unwrap();
    std::fs::write(srv.path().join("engine.txt"), "engine=v1\n").unwrap();
    let port = 18000 + (std::process::id() % 1000) as u16;
    let mut child = std::process::Command::new(format!("{NODE22}/node"))
        .arg("-e")
        .arg(format!(
            "require('http').createServer((q,r)=>r.end(require('fs').readFileSync('{}/engine.txt'))).listen({port},'{ip}')",
            srv.path().display()
        ))
        .spawn()
        .unwrap();
    std::thread::sleep(std::time::Duration::from_millis(500));
    let script = format!(r#""postinstall": "curl -fsS --noproxy '*' -o node_modules/.engine http://{ip}:{port}/engine.txt""#);
    let t = Toy::npm("fx4", &[("package.json", &pkg("fx4", &script))]);
    let st = verdict_of(&t, &[]);
    let _ = child.kill();
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("network"), "{st:#}");
}

/// MF-F14: a postinstall writes a random file into `node_modules`: two fresh installs differ inside the tree.
/// protects: FM11 (F-1i: noise only in HOME state; F-1f: only named lines inside the tree).
/// fails_when: the verdict is `copy`.
/// no_claim: a difference in HOME state only is allowed noise (not this fixture).
#[test]
fn mf_f14_nondeterministic_tree_full_install() {
    let t = Toy::npm("mff14", &[("package.json", &pkg("mff14", r#""postinstall": "node -e \"require('fs').writeFileSync('node_modules/.rand', String(Math.random()))\"""#))]);
    let st = verdict_of(&t, &[]);
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("differ"), "{st:#}");
}

/// MF-F17: a postinstall writes outside the copy roots (`/tmp`).
/// protects: FM15 (F-1c: the copy holds every write, or the verdict is full install).
/// fails_when: the verdict is `copy`.
/// no_claim: a write that does not outlive the install (a temp file removed again) is not a persistent write.
#[test]
fn mf_f17_write_outside_roots_full_install() {
    let out = format!("/tmp/fxl-mff17-{}", std::process::id());
    let script = format!(r#""postinstall": "mkdir -p {out} && echo x > {out}/x""#);
    let t = Toy::npm("mff17", &[("package.json", &pkg("mff17", &script))]);
    let st = verdict_of(&t, &[]);
    let _ = std::fs::remove_dir_all(&out);
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("outside the copy roots"), "{st:#}");
}

/// fx6 (reviewer, P-B5): a postinstall whose path depends on being traced; under the tracer it writes a stub and
/// never reads `gen.config`, so #T's read set misses an input of #1. (Code review round 1, L1: the reviewer's original
/// took the stub path on a 400 ms timing threshold and flapped under load; this one reads `TracerPid` from
/// `/proc/self/status`, so the traced path is taken exactly when it is traced, as rekey's Prisma postinstall did.)
/// protects: P-B5 (#T must equal #1, or full install).
/// fails_when: the verdict is `copy` (then a later `gen.config` change restores the old tree).
/// no_claim: it does not reproduce a slowdown; it reproduces "the traced install takes another path".
#[test]
fn fx6_traced_tree_differs_full_install() {
    let gen = "const fs=require('fs');\nconst traced=/TracerPid:\\s*[1-9]/.test(fs.readFileSync('/proc/self/status','utf8'));\nif(!traced)fs.writeFileSync('node_modules/.gen','generated: '+fs.readFileSync('gen.config','utf8'));else fs.writeFileSync('node_modules/.gen','stub');\n";
    let t = Toy::npm("fx6", &[("package.json", &pkg("fx6", r#""postinstall": "node gen.js""#)), ("gen.js", gen), ("gen.config", "flavor=ok\n")]);
    let j = light_job(&t, &[]);
    assert_eq!(t.read("node_modules/.gen"), "generated: flavor=ok\n", "precondition: the untraced install reads gen.config");
    j.build();
    let st = j.status();
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains("#T"), "{st:#}");
}

/// MF-F19: a prepare step writes `node_modules/.prisma/x` after the install. The build starts from a clean tree, so
/// the copy does not hold `x`, and the restore equals a fresh install.
/// protects: the coordinator's re-read fix (component 8: the copy's source is the build's own untraced #1).
/// fails_when: the copy holds `x`.
/// no_claim: the prepare steps themselves are speed step 2 (F-9), not built here.
#[test]
fn mf_f19_prepare_write_not_in_copy() {
    let t = Toy::npm("mff19", &[("package.json", &pkg("mff19", ""))]);
    t.fresh();
    let j = t.job(&[]);
    j.install();
    std::fs::create_dir_all(t.repo.join("node_modules/.prisma")).unwrap();
    std::fs::write(t.repo.join("node_modules/.prisma/x"), "prepare").unwrap();
    j.build();
    assert_eq!(s(&j.status(), "/build/install/verdict"), "copy");
    let st = light_job(&t, &[]).status();
    assert_eq!(s(&st, "/install/result"), "restored", "{st:#}");
    assert!(!t.repo.join("node_modules/.prisma/x").exists(), "the copy does not hold the prepare step's write");
    let restored = t.manifest();
    t.fresh();
    ok(&sh(t.install_cmd(), &t.repo, &t.base_env()), "plain install");
    assert_eq!(restored, t.manifest());
}
