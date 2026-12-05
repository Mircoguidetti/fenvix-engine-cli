//! T1, the install key (plan components 2-4, F-1, F-1a, F-1b, P-B1, P-B2, P-I2). Each fixture: job 1 misses and
//! builds the copy; job 2 changes one input and must miss (a new key, a full install), or must hit when nothing the
//! install depends on changed.
mod common;
use common::*;

/// MP-F3 (toy form): a second job with the same inputs hits, the restore equals a fresh install, and the tests
/// equal a no-light run.
/// protects: the copy path itself (component 4, 6; F-1e).
/// fails_when: the second job does not hit, or the restored tree differs from a fresh install by one path.
/// no_claim: says nothing about backenly or rekey (MP-F3 on the apps is the exam, `REPORT-F-BUILD.md`).
#[test]
fn mp_f3_toy_hit_restore_equals_fresh() {
    let t = Toy::npm("mpf3", &[("package.json", &pkg("mpf3", r#""test": "node --test""#)), ("a.test.js", "require('node:test')('a', () => require('is-number'));\n")]);
    build_copy(&t, &[]);
    let j2 = light_job(&t, &[]);
    let st = j2.status();
    assert_eq!(s(&st, "/install/result"), "restored", "{st:#}");
    assert_eq!(s(&st, "/install/restore_hash"), "ok");
    let restored = t.manifest();
    let tests_light = t.node_test();
    t.fresh();
    ok(&sh(t.install_cmd(), &t.repo, &t.base_env()), "plain install");
    assert_eq!(restored, t.manifest(), "restored tree equals a fresh install");
    assert_eq!(tests_light, t.node_test());
}

/// MF-F3: the lockfile changed by one byte.
/// protects: FM1 (a stale copy restored over a changed lockfile).
/// fails_when: job 2 restores the old copy after a one-byte lockfile change.
/// no_claim: does not test which byte; any byte changes the declared key.
#[test]
fn mf_f3_lockfile_byte_new_key() {
    let t = Toy::npm("mff3", &[("package.json", &pkg("mff3", ""))]);
    build_copy(&t, &[]);
    let lock = t.read("package-lock.json");
    t.write("package-lock.json", &format!("{lock}\n"));
    t.commit("lock byte");
    let st = light_job(&t, &[]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("declared key"), "{st:#}");
}

/// MF-F4: rekey's case, `pnpm-lock.yaml` changed by one byte.
/// protects: FM1 for pnpm.
/// fails_when: a pnpm job restores the old copy after a one-byte `pnpm-lock.yaml` change.
/// no_claim: rekey itself is the exam's.
#[test]
fn mf_f4_pnpm_lock_byte_new_key() {
    let t = Toy::pnpm("mff4", &[("package.json", &pkg("mff4", ""))]);
    build_copy(&t, &[]);
    let lock = t.read("pnpm-lock.yaml");
    t.write("pnpm-lock.yaml", &format!("{lock}\n"));
    t.commit("lock byte");
    let st = light_job(&t, &[]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("declared key"), "{st:#}");
}

const READS_SCHEMA: &str = r#""postinstall": "node -e \"require('fs').writeFileSync('node_modules/.schema', require('fs').readFileSync('prisma/schema.prisma'))\"""#;

/// MF-F5: a repository file the install reads but no declaration names (backenly's `prisma/schema.prisma`).
/// protects: FM2 (F-1b, the traced read set).
/// fails_when: a one-byte change to a traced-read, undeclared file still hits.
/// no_claim: does not cover a file the install never reads (MF-F1 does).
#[test]
fn mf_f5_traced_read_byte_new_key() {
    let t = Toy::npm("mff5", &[("package.json", &pkg("mff5", READS_SCHEMA)), ("prisma/schema.prisma", "model A { id Int @id }\n")]);
    build_copy(&t, &[]);
    t.write("prisma/schema.prisma", "model A { id Int @id }\n ");
    t.commit("schema byte");
    let st = light_job(&t, &[]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("full key"), "{st:#}");
    assert!(t.read("node_modules/.schema").ends_with(" "), "the full install read the new schema");
}

/// MF-F6: a new `.npmrc` at a path the install probed and found absent (HOME).
/// protects: FM3 (`absent` is a keyed state).
/// fails_when: creating `~/.npmrc` after the build still hits.
/// no_claim: a repository `.npmrc` is a declared file (MF-F3's rule), not this fixture.
#[test]
fn mf_f6_absent_probe_new_key() {
    let t = Toy::npm("mff6", &[("package.json", &pkg("mff6", ""))]);
    build_copy(&t, &[]);
    t.fresh();
    std::fs::write(t.home.join(".npmrc"), "fund=false\n").unwrap();
    let j = t.job(&[]);
    j.install();
    let st = j.status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("full key"), "{st:#}");
}

/// MF-F7: a different Node version (backenly: v20.20.1 against the build's).
/// protects: FM4 (tools in the declared key).
/// fails_when: a job on Node 24 restores a copy built on Node 22.
/// no_claim: a patch-level difference is the same rule; this machine has Node 22.23.5 and 24.22.3 (MEASURED `node -v`).
#[test]
fn mf_f7_node_version_new_key() {
    let t = Toy::npm("mff7", &[("package.json", &pkg("mff7", ""))]);
    build_copy(&t, &[]);
    let st = light_job(&t, &[("PATH", &format!("{NODE24}:/usr/local/bin:/usr/bin:/bin"))]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("declared key"), "{st:#}");
}

/// MF-F7b: rekey's case, pnpm with a different Node version.
/// protects: FM4 for pnpm.
/// fails_when: a pnpm job on Node 24 restores a copy built on Node 22.
/// no_claim: rekey itself is the exam's.
#[test]
fn mf_f7b_pnpm_node_version_new_key() {
    let t = Toy::pnpm("mff7b", &[("package.json", &pkg("mff7b", ""))]);
    build_copy(&t, &[]);
    // pnpm stays the toy's 9.12.0; the node binary found first is Node 24
    let st = light_job(&t, &[("PATH", &format!("{}{NODE24}:{NODE22}:/usr/local/bin:/usr/bin:/bin", t.tools_path()))]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
}

/// MF-F8: a changed `npm_config_registry` value.
/// protects: FM5 (env values in the key).
/// fails_when: a job with a different registry setting restores the copy.
/// no_claim: the registry is the same host here (a trailing-slash spelling), so the install still succeeds.
#[test]
fn mf_f8_env_value_new_key() {
    let t = Toy::npm("mff8", &[("package.json", &pkg("mff8", ""))]);
    build_copy(&t, &[]);
    let st = light_job(&t, &[("npm_config_registry", "https://registry.npmjs.org/")]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert!(s(&st, "/install/reason").contains("full key"), "{st:#}");
}

/// fx1 (reviewer, P-B1): a postinstall reads an env value through `sh`, which no Node process reads.
/// protects: P-B1 (the whole environment is in the key).
/// fails_when: job 2 with `TOY_FLAVOR=broken` restores the copy built without it (serial fails, light passes).
/// no_claim: does not test a variable the F-1h proof removes (MF-F9 does).
#[test]
fn fx1_shell_env_read_new_key() {
    let t = Toy::npm(
        "fx1",
        &[
            ("package.json", &pkg("fx1", r#""postinstall": "sh ./gen.sh", "test": "node --test""#)),
            ("gen.sh", "echo \"flavor=${TOY_FLAVOR:-default}\" > node_modules/.toy-flavor\n"),
            ("flavor.test.js", "const fs=require('fs');require('node:test')('flavor',()=>require('assert').notStrictEqual(fs.readFileSync('node_modules/.toy-flavor','utf8').trim(),'flavor=broken'));\n"),
        ],
    );
    build_copy(&t, &[]);
    let st = light_job(&t, &[("TOY_FLAVOR", "broken")]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert_eq!(t.read("node_modules/.toy-flavor").trim(), "flavor=broken");
    assert_eq!(t.node_test(), "# pass 0 # fail 1", "the job's result equals serial: the test fails");
}

/// fx2 (reviewer, P-B2): a postinstall reads a machine file outside the repository.
/// protects: P-B2 (reads outside the repository, `/tmp`, `/etc`, HOME and the toolchain are keyed).
/// fails_when: the machine file changes and job 2 still restores the copy.
/// no_claim: `/proc`, `/sys`, `/dev` are not keyed by design (P-B2); a fixture there would not fail this.
#[test]
fn fx2_machine_file_new_key() {
    let probe_dir = tempfile::tempdir_in("/tmp").unwrap();
    let conf = probe_dir.path().join("toy.conf");
    std::fs::write(&conf, "openssl=3.0\n").unwrap();
    let script = format!(r#""postinstall": "node -e \"require('fs').writeFileSync('node_modules/.engine', require('fs').readFileSync('{}'))\"""#, conf.display());
    let t = Toy::npm("fx2", &[("package.json", &pkg("fx2", &script))]);
    build_copy(&t, &[]);
    std::fs::write(&conf, "openssl=1.1\n").unwrap();
    let st = light_job(&t, &[]).status();
    assert_eq!(s(&st, "/install/result"), "full_install", "{st:#}");
    assert_eq!(t.read("node_modules/.engine"), "openssl=1.1\n");
}

/// P-I2 (probe): a variable set only in the install step shows in both the key and the copy.
/// protects: P-I2 (#1, #T, #2, #3 and the key use the job record's environment, not the build's own).
/// fails_when: the build runs without the step-only variable, so the copy or the key lacks it.
/// no_claim: does not cover the db setup steps (fx5 does).
#[test]
fn p_i2_step_only_env_in_key_and_copy() {
    let t = Toy::npm("pi2", &[("package.json", &pkg("pi2", r#""postinstall": "sh -c 'echo $STEP_ONLY > node_modules/.step'""#))]);
    t.fresh();
    let mut j = t.job(&[]);
    j.set("STEP_ONLY", "from-the-step");
    j.install();
    // the build runs later, from a shell that does not have the step's variable
    let mut b = Job { path: j.path.clone(), rec: j.rec.clone(), env: j.env.clone(), repo: j.repo.clone() };
    b.unset("STEP_ONLY");
    let o = b.run("build", &[]);
    ok(&o, "build");
    let st = j.status();
    assert_eq!(s(&st, "/build/install/verdict"), "copy", "{st:#}");
    assert!(s(&st, "/build/install/env_names").contains("STEP_ONLY"), "the key's env part names STEP_ONLY: {st:#}");
    // the next job with the same step env hits and restores the copy that holds the step's value
    let st2 = light_job(&t, &[("STEP_ONLY", "from-the-step")]).status();
    assert_eq!(s(&st2, "/install/result"), "restored", "{st2:#}");
    assert_eq!(t.read("node_modules/.step").trim(), "from-the-step");
    // a different value is a different key
    let st3 = light_job(&t, &[("STEP_ONLY", "other")]).status();
    assert_eq!(s(&st3, "/install/result"), "full_install", "{st3:#}");
}

/// pnpm 10 (the machine's 10.28.0, not rekey's 9.12.0) writes `node_modules/.pnpm-workspace-state-v1.json` with a
/// time in it: two fresh installs differ inside the tree, so the verdict is `full_install` (F-1i, F-1f name only
/// `.modules.yaml`'s two lines).
/// protects: FM11 on a real package manager (found while building MF-F4: MEASURED in the first run of the suite).
/// fails_when: the verdict is `copy`.
/// no_claim: says nothing about pnpm 9.12.0 (rekey's), which MF-F4 uses and which gives `copy` on the toy.
#[test]
fn pnpm10_workspace_state_full_install() {
    let t = Toy::pnpm10("pnpm10", &[("package.json", &pkg("pnpm10", ""))]);
    let j = light_job(&t, &[]);
    j.build();
    let st = j.status();
    assert_eq!(s(&st, "/build/install/verdict"), "full_install", "{st:#}");
    assert!(s(&st, "/build/install/reason").contains(".pnpm-workspace-state"), "{st:#}");
}
