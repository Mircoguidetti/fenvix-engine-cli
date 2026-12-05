//! Shared helpers for the block F build fixtures (T1). Every fixture runs the real `fenvix-light` binary on a toy
//! repository in its own temp directory: its own HOME (so the npm and pnpm caches start empty, as on a runner), its
//! own store, its own job records. Nothing here mocks the binary.
//!
//! Requirements of the machine (MEASURED present on the build machine): `git`, `npm`/`pnpm` (Node 22 under
//! /opt/node22, Node 24 under /opt/node24), `strace`, the npm registry, PostgreSQL 16 binaries under
//! /usr/lib/postgresql/16/bin, root (for `runuser -u postgres` and the tmpfs of P-I1).
#![allow(dead_code)]

use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::process::{Command, Output, Stdio};
use std::sync::atomic::{AtomicUsize, Ordering};

pub const BIN: &str = env!("CARGO_BIN_EXE_fenvix-light");
pub const NODE22: &str = "/opt/node22/bin";
pub const NODE24: &str = "/opt/node24/bin";
pub const PGBIN: &str = "/usr/lib/postgresql/16/bin";

static SEQ: AtomicUsize = AtomicUsize::new(0);

pub const PKG_DEP: &str = r#""dependencies": { "is-number": "7.0.0" }"#;

/// A package.json with one registry dependency and the given scripts (JSON object body, may be empty).
pub fn pkg(name: &str, scripts: &str) -> String {
    format!("{{\n  \"name\": \"{name}\",\n  \"version\": \"1.0.0\",\n  \"private\": true,\n  \"scripts\": {{ {scripts} }},\n  {PKG_DEP}\n}}\n")
}

pub fn sh(cmd: &str, cwd: &Path, env: &BTreeMap<String, String>) -> Output {
    let o = Command::new("bash")
        .arg("-c")
        .arg(cmd)
        .current_dir(cwd)
        .env_clear()
        .envs(env)
        .stdin(Stdio::null())
        .output()
        .expect("spawn bash");
    o
}

pub fn ok(o: &Output, what: &str) {
    assert!(
        o.status.success(),
        "{what} failed ({:?})\nstdout:\n{}\nstderr:\n{}",
        o.status.code(),
        String::from_utf8_lossy(&o.stdout),
        String::from_utf8_lossy(&o.stderr)
    );
}

pub struct Toy {
    pub root: PathBuf,
    pub repo: PathBuf,
    pub home: PathBuf,
    pub store: PathBuf,
    pub name: String,
    pub pm: &'static str,
    pub node: &'static str,
    keep: Option<tempfile::TempDir>,
}

impl Drop for Toy {
    fn drop(&mut self) {
        if std::env::var("FENVIX_LIGHT_KEEP").is_ok() {
            if let Some(k) = self.keep.take() {
                eprintln!("kept: {}", k.keep().display());
            }
        }
    }
}

impl Toy {
    /// A toy npm repository (lockfile generated once, committed).
    pub fn npm(name: &str, files: &[(&str, &str)]) -> Toy {
        Toy::new(name, "npm", NODE22, files)
    }
    /// A toy pnpm repository on rekey's pnpm (9.12.0), installed once into the toy's own toolchain directory
    /// (`<root>/tools`, on PATH like Node itself; its version is in the declared key).
    pub fn pnpm(name: &str, files: &[(&str, &str)]) -> Toy {
        Toy::new(name, "pnpm", NODE22, files)
    }
    /// The machine's pnpm (10.28.0 under /opt/node22, MEASURED `pnpm -v`).
    pub fn pnpm10(name: &str, files: &[(&str, &str)]) -> Toy {
        Toy::new(name, "pnpm10", NODE22, files)
    }

    pub fn new(name: &str, pm: &'static str, node: &'static str, files: &[(&str, &str)]) -> Toy {
        let td = tempfile::Builder::new().prefix(&format!("fxl-{name}-")).tempdir_in("/tmp").unwrap();
        let root = td.path().to_path_buf();
        // the postgres user must reach data directories under the fixture root
        std::fs::set_permissions(&root, std::os::unix::fs::PermissionsExt::from_mode(0o755)).unwrap();
        let repo = root.join("repo");
        let home = root.join("home");
        let store = root.join("store");
        for d in [&repo, &home, &store] {
            std::fs::create_dir_all(d).unwrap();
        }
        let t = Toy { root, repo, home, store, name: name.into(), pm, node, keep: Some(td) };
        for (p, c) in files {
            t.write(p, c);
        }
        let env = t.base_env();
        if pm == "pnpm" {
            ok(&sh(&format!("npm install -g --prefix {} pnpm@9.12.0 --no-audit --no-fund", t.root.join("tools").display()), &t.root, &env), "pnpm 9.12.0 toolchain");
            ok(&sh("pnpm --version | grep -qx 9.12.0", &t.root, &env), "pnpm 9.12.0 on PATH");
        }
        ok(&sh("git init -q -b main . && git config user.email t@t && git config user.name t", &t.repo, &env), "git init");
        let lock = match pm {
            "npm" => "npm install --package-lock-only --no-audit --no-fund --ignore-scripts",
            "pnpm" | "pnpm10" => "pnpm install --lockfile-only --ignore-scripts",
            _ => unreachable!(),
        };
        if !files.iter().any(|(p, _)| p.ends_with("lock.json") || p.ends_with("lock.yaml")) {
            ok(&sh(lock, &t.repo, &env), "lockfile");
        }
        t.commit("init");
        t.fresh();
        t
    }

    pub fn write(&self, rel: &str, content: &str) {
        let p = self.repo.join(rel);
        std::fs::create_dir_all(p.parent().unwrap()).unwrap();
        std::fs::write(&p, content).unwrap();
    }

    pub fn read(&self, rel: &str) -> String {
        std::fs::read_to_string(self.repo.join(rel)).unwrap_or_else(|_| "<absent>".into())
    }

    pub fn commit(&self, msg: &str) {
        ok(&sh(&format!("git add -A && git commit -q --allow-empty -m '{msg}'"), &self.repo, &self.base_env()), "commit");
    }

    pub fn sha(&self) -> String {
        String::from_utf8(sh("git rev-parse HEAD", &self.repo, &self.base_env()).stdout).unwrap().trim().into()
    }

    /// `<root>/tools/bin:` for the pnpm toys (their pnpm), empty otherwise.
    pub fn tools_path(&self) -> String {
        if self.pm == "pnpm" {
            format!("{}:", self.root.join("tools/bin").display())
        } else {
            String::new()
        }
    }

    pub fn install_cmd(&self) -> &'static str {
        match self.pm {
            "npm" => "npm ci --no-audit --no-fund",
            _ => "pnpm install --frozen-lockfile",
        }
    }

    pub fn caches(&self) -> Vec<String> {
        vec![
            self.home.join(".npm").display().to_string(),
            self.home.join(".cache/pnpm").display().to_string(),
            self.home.join(".local/share/pnpm").display().to_string(),
        ]
    }

    /// The environment of a GitHub job step (constants as a GitHub job sets them, amendment 3), without per-run
    /// values; `job()` adds those.
    pub fn base_env(&self) -> BTreeMap<String, String> {
        let mut e = BTreeMap::new();
        e.insert("PATH".into(), format!("{}{}:/usr/local/bin:/usr/bin:/bin", self.tools_path(), self.node));
        e.insert("HOME".into(), self.home.display().to_string());
        e.insert("CI".into(), "true".into());
        e.insert("GITHUB_ACTIONS".into(), "true".into());
        e.insert("RUNNER_OS".into(), "Linux".into());
        e.insert("RUNNER_ARCH".into(), "X64".into());
        e.insert("GITHUB_REPOSITORY".into(), format!("toy/{}", self.name));
        e.insert("GITHUB_EVENT_NAME".into(), "push".into());
        e.insert("LANG".into(), "C.UTF-8".into());
        // this machine reaches the registry through a TLS-inspecting proxy whose CA Node does not trust by default
        // (MEASURED: SELF_SIGNED_CERT_IN_CHAIN without it); a runner without one has no such variable
        if let Ok(ca) = std::env::var("FENVIX_TEST_NODE_CA").or_else(|_| {
            if Path::new("/root/.ccr/ca-bundle.crt").exists() { Ok("/root/.ccr/ca-bundle.crt".to_string()) } else { Err(()) }
        }) {
            e.insert("NODE_EXTRA_CA_CERTS".into(), ca);
        }
        e
    }

    /// The state a job starts from on a runner: a clean checkout of HEAD, no install output, empty caches.
    pub fn fresh(&self) {
        ok(&sh("git checkout -q --force HEAD && git clean -qffdx", &self.repo, &self.base_env()), "reset");
        let _ = std::fs::remove_dir_all(&self.home);
        std::fs::create_dir_all(&self.home).unwrap();
    }

    /// A new job: its own record directory and JOB.json. `env` overrides the base env (value "" removes a name).
    pub fn job(&self, env: &[(&str, &str)]) -> Job {
        self.job_with(env, json!({}))
    }

    pub fn job_with(&self, env: &[(&str, &str)], extra: Value) -> Job {
        let n = SEQ.fetch_add(1, Ordering::SeqCst);
        let rec = self.root.join(format!("rec-{n}"));
        std::fs::create_dir_all(&rec).unwrap();
        let mut e = self.base_env();
        e.insert("GITHUB_RUN_ID".into(), format!("{}", 1000 + n));
        e.insert("GITHUB_RUN_NUMBER".into(), format!("{}", 7 + n));
        e.insert("GITHUB_SHA".into(), self.sha());
        e.insert("RUNNER_TRACKING_ID".into(), format!("github_{n}"));
        for (k, v) in env {
            if v.is_empty() {
                e.remove(*k);
            } else {
                e.insert((*k).into(), (*v).into());
            }
        }
        let mut j = json!({
            "repository": format!("toy/{}", self.name),
            "root": self.repo.display().to_string(),
            "sha": self.sha(),
            "install": [self.install_cmd()],
            "home_state": [self.home.join(".cache/prisma").display().to_string()],
            "caches": self.caches(),
            "record": rec.display().to_string(),
        });
        if let (Some(o), Some(x)) = (j.as_object_mut(), extra.as_object()) {
            for (k, v) in x {
                o.insert(k.clone(), v.clone());
            }
        }
        let path = rec.join("JOB.json");
        std::fs::write(&path, serde_json::to_string_pretty(&j).unwrap()).unwrap();
        let mut env = e;
        env.insert("FENVIX_LIGHT".into(), "step1".into());
        env.insert("FENVIX_LIGHT_STORE".into(), self.store.display().to_string());
        Job { path, rec, env, repo: self.repo.clone() }
    }

    /// path -> (type, mode, sha256|target) of the repository (without .git) and HOME (without the caches): the
    /// tree a test sees.
    pub fn manifest(&self) -> BTreeMap<String, String> {
        let o = sh(
            "find . -path ./.git -prune -o -printf '%y %m %p %l\\n' | sort; find . -path ./.git -prune -o -type f -print0 | sort -z | xargs -0 -r sha256sum",
            &self.repo,
            &self.base_env(),
        );
        let mut m = BTreeMap::new();
        for l in String::from_utf8_lossy(&o.stdout).lines() {
            m.insert(l.to_string(), String::new());
        }
        m
    }

    /// `node --test` in the repository: "pass N fail M".
    pub fn node_test(&self) -> String {
        let o = sh("node --test 2>&1 | grep -E '^# (pass|fail)' | tr '\\n' ' '", &self.repo, &self.base_env());
        String::from_utf8_lossy(&o.stdout).trim().to_string()
    }
}

pub struct Job {
    pub path: PathBuf,
    pub rec: PathBuf,
    pub env: BTreeMap<String, String>,
    pub repo: PathBuf,
}

impl Job {
    pub fn set(&mut self, k: &str, v: &str) {
        self.env.insert(k.into(), v.into());
    }
    pub fn unset(&mut self, k: &str) {
        self.env.remove(k);
    }
    pub fn run(&self, sub: &str, extra: &[&str]) -> Output {
        Command::new(BIN)
            .arg(sub)
            .arg("--job")
            .arg(&self.path)
            .args(extra)
            .current_dir(&self.repo)
            .env_clear()
            .envs(&self.env)
            .stdin(Stdio::null())
            .output()
            .expect("spawn fenvix-light")
    }
    pub fn install(&self) -> Output {
        let o = self.run("install", &[]);
        ok(&o, "fenvix-light install");
        o
    }
    pub fn dbsetup(&self) -> Output {
        let o = self.run("dbsetup", &[]);
        ok(&o, "fenvix-light dbsetup");
        o
    }
    pub fn build(&self) -> Output {
        let o = self.run("build", &[]);
        ok(&o, "fenvix-light build");
        o
    }
    pub fn status(&self) -> Value {
        let o = self.run("status", &[]);
        ok(&o, "fenvix-light status");
        let v: Value = serde_json::from_slice(&o.stdout).expect("status is JSON");
        // the observed record, one line per status read (shown with --nocapture; REPORT-F-BUILD.md cites it)
        let th = std::thread::current();
        let line = |p: &str| s(&v, p);
        eprintln!(
            "OBSERVED {} | install={} ({}) | dbsetup={} ({}) | build.install={} ({}) f1h={} | build.db={} ({}) noise={}",
            th.name().unwrap_or("?"),
            line("/install/result"),
            line("/install/reason"),
            line("/dbsetup/result"),
            line("/dbsetup/reason"),
            line("/build/install/verdict"),
            line("/build/install/reason"),
            line("/build/install/f1h_proof"),
            line("/build/db/verdict"),
            line("/build/db/reason"),
            line("/build/db/noise"),
        );
        v
    }
}

pub fn s(v: &Value, ptr: &str) -> String {
    match v.pointer(ptr) {
        Some(Value::String(x)) => x.clone(),
        Some(x) => x.to_string(),
        None => "<missing>".into(),
    }
}

/// One job on the light path: fresh start, install. Returns the job.
pub fn light_job(t: &Toy, env: &[(&str, &str)]) -> Job {
    t.fresh();
    let j = t.job(env);
    j.install();
    j
}

/// Job 1 misses and builds the copy; the verdict must be `copy`.
pub fn build_copy(t: &Toy, env: &[(&str, &str)]) -> Job {
    let j = light_job(t, env);
    let st = j.status();
    assert_eq!(s(&st, "/install/result"), "full_install", "first job is a miss: {st:#}");
    j.build();
    let st = j.status();
    assert_eq!(s(&st, "/build/install/verdict"), "copy", "build verdict: {st:#}");
    j
}
