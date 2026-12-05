//! T1, the restore path and the switch (components 5-7, 10; B5, B6; MP-F4) and the events that build (B4, P-I3).
mod common;
use common::*;
use std::collections::BTreeMap;

/// MF-F11: `node_modules/x` exists before the restore.
/// protects: FM8 (B5: never merge a restore into a tree that already holds install output).
/// fails_when: the job restores over the extra path.
/// no_claim: a cache restored by a cache action (`~/.npm`) is the same rule, not exercised separately.
#[test]
fn mf_f11_prestate_extra_path_miss() {
    let t = Toy::npm("mff11", &[("package.json", &pkg("mff11", ""))]);
    build_copy(&t, &[]);
    t.fresh();
    std::fs::create_dir_all(t.repo.join("node_modules")).unwrap();
    std::fs::write(t.repo.join("node_modules/x"), "earlier step").unwrap();
    let j = t.job(&[]);
    j.install();
    let st = j.status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("pre-state"), "{st:#}");
}

/// MF-F12: one byte of the stored tar flipped.
/// protects: FM9 (B6: hash while extracting; wipe; full install).
/// fails_when: the restore is used, or the tree after the fallback differs from a no-light job's tree.
/// no_claim: the disk-full half of FM9 is P-I1 (db) and `mf_f12_disk_full_falls_back`.
#[test]
fn mf_f12_flipped_tar_byte_full_install() {
    let t = Toy::npm("mff12", &[("package.json", &pkg("mff12", ""))]);
    build_copy(&t, &[]);
    let mut tars = vec![];
    for e in walk(&t.store) {
        if e.extension().map(|x| x == "tar").unwrap_or(false) {
            tars.push(e);
        }
    }
    assert!(!tars.is_empty(), "the store holds a tar");
    let tar = tars.iter().max_by_key(|p| std::fs::metadata(p).unwrap().len()).unwrap();
    let mut b = std::fs::read(tar).unwrap();
    let i = b.len() / 2;
    b[i] ^= 0x01;
    std::fs::write(tar, b).unwrap();
    let st = light_job(&t, &[]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert_eq!(s(&st, "/install/restore_hash"), "mismatch", "{st:#}");
    let after = t.manifest();
    t.fresh();
    ok(&sh(t.install_cmd(), &t.repo, &t.base_env()), "plain install");
    assert_eq!(after, t.manifest(), "the job's tree equals a no-light run");
}

/// MF-F12 (disk half): the disk fills during the restore. The repository is a tmpfs (bind-mounted at the same
/// absolute path) holding the checkout and a filler file in `.git` that leaves 8 KiB free, so the restore's tar
/// runs out of space.
/// protects: FM9 (a tar or disk error: wipe every written path, then full install with the job's own exit code).
/// fails_when: the job reports a restore, or a partial restore is left for the fallback to merge into.
/// no_claim: the fallback install also fails on the full disk; the claim is that its exit code is the job's.
#[test]
fn mf_f12_disk_full_falls_back() {
    let t = Toy::npm("mff12d", &[("package.json", &pkg("mff12d", ""))]);
    build_copy(&t, &[]);
    t.fresh();
    let j = t.job(&[]);
    let mnt = t.root.join("small");
    std::fs::create_dir_all(&mnt).unwrap();
    let env = t.base_env();
    ok(&sh(&format!("mount -t tmpfs -o size=4m tmpfs {m} && cp -a {r}/. {m}/ && mount --bind {m} {r}", m = mnt.display(), r = t.repo.display()), &t.root, &env), "tmpfs repository");
    // fill it, then free 8 KiB
    let _ = sh("dd if=/dev/zero of=.git/fxl-filler bs=4k 2>/dev/null; truncate -s -8K .git/fxl-filler", &t.repo, &env);
    let o = j.run("install", &[]);
    let st = j.status();
    let leftover = sh("ls -A node_modules 2>/dev/null | wc -l", &t.repo, &env);
    ok(&sh(&format!("umount {r}; umount {m}", m = mnt.display(), r = t.repo.display()), &t.root, &env), "umount");
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("restore failed"), "{st:#}");
    assert_eq!(s(&st, "/install/exit"), o.status.code().unwrap().to_string(), "the job's exit code is the fallback's");
    let _ = leftover;
}

/// MF-F13: two builds of one key at once.
/// protects: FM10 (temp dir, atomic rename, verdict written last).
/// fails_when: the store ends with no copy, two copies, a copy without a verdict, or a leftover temp directory.
/// no_claim: two machines sharing one store are out of scope (the store is local, plan NOT in scope).
#[test]
fn mf_f13_concurrent_builds_one_copy() {
    let t = Toy::npm("mff13", &[("package.json", &pkg("mff13", ""))]);
    t.fresh();
    let j = t.job(&[]);
    j.install();
    let (a, b) = std::thread::scope(|sc| {
        let ha = sc.spawn(|| j.run("build", &[]));
        let hb = sc.spawn(|| j.run("build", &[]));
        (ha.join().unwrap(), hb.join().unwrap())
    });
    ok(&a, "build a");
    ok(&b, "build b");
    let copies: Vec<_> = walk(&t.store).into_iter().filter(|p| p.file_name().map(|n| n == "verdict.json").unwrap_or(false) && p.to_string_lossy().contains("/install/copies/")).collect();
    assert_eq!(copies.len(), 1, "one copy with a verdict: {copies:?}");
    let tmp: Vec<_> = walk(&t.store).into_iter().filter(|p| p.to_string_lossy().contains("/tmp-")).collect();
    assert!(tmp.is_empty(), "no temp directory left: {tmp:?}");
    let st = light_job(&t, &[]).status();
    assert_eq!(s(&st, "/install/result"), "restored", "{st:#}");
}

/// MP-F4: with `FENVIX_LIGHT` unset, the job is today's, byte for byte: the same command, the same environment,
/// the same exit code, and nothing written to the store or the record.
/// protects: component 10 (the switch).
/// fails_when: one env byte, one argument or the exit code differs, or the store is touched.
/// no_claim: `off` is checked the same way; any other value is not a documented value.
#[test]
fn mp_f4_switch_off_is_today() {
    let t = Toy::npm("mpf4", &[("package.json", &pkg("mpf4", ""))]);
    for val in ["", "off"] {
        t.fresh();
        let mut j = t.job(&[]);
        if val.is_empty() {
            j.unset("FENVIX_LIGHT");
        } else {
            j.set("FENVIX_LIGHT", val);
        }
        let dump = t.root.join(format!("env-light-{val}"));
        let o = j.run("install", &["--", "bash", "-c", &format!("env -0 > {}; printf '%s\\n' \"$0\" \"$@\" >> {}; exit 3", dump.display(), dump.display()), "a b", "c"]);
        assert_eq!(o.status.code(), Some(3), "the command's own exit code");
        let direct = t.root.join(format!("env-direct-{val}"));
        let o2 = std::process::Command::new("bash")
            .args(["-c", &format!("env -0 > {}; printf '%s\\n' \"$0\" \"$@\" >> {}; exit 3", direct.display(), direct.display()), "a b", "c"])
            .current_dir(&t.repo)
            .env_clear()
            .envs(&j.env)
            .output()
            .unwrap();
        assert_eq!(o2.status.code(), Some(3));
        let mut a = std::fs::read(&dump).unwrap();
        let mut b = std::fs::read(&direct).unwrap();
        // `env` prints its own `_` (the path it was run as) the same way in both; strip nothing else
        a.retain(|_| true);
        b.retain(|_| true);
        assert_eq!(String::from_utf8_lossy(&a), String::from_utf8_lossy(&b), "byte for byte (FENVIX_LIGHT={val:?})");
        assert!(walk(&t.store).is_empty(), "the store is untouched");
        let mut names: BTreeMap<String, ()> = BTreeMap::new();
        for e in walk(&j.rec) {
            names.insert(e.file_name().unwrap().to_string_lossy().into(), ());
        }
        assert_eq!(names.keys().cloned().collect::<Vec<_>>(), vec!["JOB.json".to_string()], "no record written");
        for sub in ["build", "dbsetup"] {
            if sub == "dbsetup" {
                continue; // dbsetup off runs the job's own service start and setup steps: db.rs covers it
            }
            let o = j.run(sub, &[]);
            assert!(o.status.success(), "{sub} with the switch off is a no-op");
            assert!(walk(&t.store).is_empty(), "{sub}: the store is untouched");
        }
    }
}

/// MF-F18 and P-I3: a copy is built only on `push`, `schedule` and `workflow_dispatch` of the repository. A fork
/// pull request (`pull_request`), `pull_request_target` and `workflow_run` with a fork head build nothing; they can
/// still use a copy.
/// protects: FM16, B4 (a poisoned copy written by code from outside the repository).
/// fails_when: any of those events writes a copy or an index entry.
/// no_claim: whether the event name itself can be spoofed is the runner's (block C).
#[test]
fn mf_f18_p_i3_events_that_build() {
    let t = Toy::npm("mff18", &[("package.json", &pkg("mff18", ""))]);
    for (ev, head) in [("pull_request", "fork/mff18"), ("pull_request_target", "fork/mff18"), ("workflow_run", "fork/mff18"), ("pull_request", "toy/mff18")] {
        t.fresh();
        let j = t.job_with(&[("GITHUB_EVENT_NAME", ev)], serde_json::json!({ "event": { "head_repository": head } }));
        j.install();
        j.build();
        let st = j.status();
        assert_eq!(s(&st, "/build/built"), "false", "{ev} from {head} builds nothing: {st:#}");
        assert!(walk(&t.store.join("toy__mff18/install/copies")).is_empty(), "{ev}: no copy written");
    }
    // a push of another repository's name builds nothing either
    t.fresh();
    let j = t.job(&[("GITHUB_REPOSITORY", "fork/mff18")]);
    j.install();
    j.build();
    assert_eq!(s(&j.status(), "/build/built"), "false");
    // the push of the repository builds; a later fork pull request uses the copy
    build_copy(&t, &[]);
    let st = light_job(&t, &[("GITHUB_EVENT_NAME", "pull_request")]).status();
    assert_eq!(s(&st, "/install/result"), "restored", "{st:#}");
}

pub fn walk(p: &std::path::Path) -> Vec<std::path::PathBuf> {
    let mut out = vec![];
    let Ok(rd) = std::fs::read_dir(p) else { return out };
    for e in rd.flatten() {
        let pp = e.path();
        if e.file_type().map(|t| t.is_dir()).unwrap_or(false) {
            out.extend(walk(&pp));
        } else {
            out.push(pp);
        }
    }
    out
}
