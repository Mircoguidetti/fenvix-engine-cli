//! JOB.json (the job's description, written by the exam machine today and by the hookup later) and the per-job
//! record directory.

use crate::util::{read_json, write_atomic, write_json, Env};
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

#[derive(Deserialize, Clone, Debug)]
pub struct Step {
    pub run: String,
    #[serde(default)]
    pub cwd: String,
}

#[derive(Deserialize, Clone, Debug)]
pub struct Service {
    #[serde(default = "pg")]
    pub kind: String,
    /// the PostgreSQL binaries (initdb, pg_ctl, pg_basebackup, postgres, psql)
    pub bin: String,
    pub port: u16,
    /// the data directory (absolute; the copy is restored at this path)
    pub data: String,
    #[serde(default = "pguser")]
    pub os_user: String,
    #[serde(default = "pguser")]
    pub user: String,
    #[serde(default = "pguser")]
    pub maint_db: String,
    /// the service's image identity (a digest for a container image)
    #[serde(default)]
    pub image: String,
    #[serde(default)]
    pub env: BTreeMap<String, String>,
}
fn pg() -> String {
    "postgres".into()
}
fn pguser() -> String {
    "postgres".into()
}

#[derive(Deserialize, Clone, Debug, Default)]
pub struct Event {
    #[serde(default)]
    pub head_repository: Option<String>,
}

#[derive(Deserialize, Clone, Debug)]
pub struct Job {
    pub repository: String,
    /// the checkout path (absolute; F-1a: part of the key)
    pub root: String,
    #[serde(default)]
    pub sha: Option<String>,
    #[serde(default)]
    pub event: Event,
    #[serde(default)]
    pub install: Vec<String>,
    #[serde(default)]
    pub npm_prefix: Option<String>,
    #[serde(default)]
    pub home_state: Vec<String>,
    #[serde(default)]
    pub caches: Vec<String>,
    #[serde(default)]
    pub setup: Vec<Step>,
    #[serde(default)]
    pub service: Option<Service>,
    pub record: String,
}

impl Job {
    pub fn load(p: &Path) -> Result<Job, String> {
        let b = std::fs::read(p).map_err(|e| format!("read {}: {e}", p.display()))?;
        let j: Job = serde_json::from_slice(&b).map_err(|e| format!("parse {}: {e}", p.display()))?;
        if !j.root.starts_with('/') {
            return Err("root must be absolute".into());
        }
        Ok(j)
    }
    pub fn root(&self) -> PathBuf {
        PathBuf::from(&self.root)
    }
    pub fn rec(&self, name: &str) -> PathBuf {
        Path::new(&self.record).join(name)
    }
    pub fn read_rec(&self, name: &str) -> Option<Value> {
        read_json(&self.rec(name))
    }
    pub fn write_rec(&self, name: &str, v: &Value) {
        if let Err(e) = write_json(&self.rec(name), v) {
            eprintln!("fenvix-light: cannot write the job record {name}: {e}");
        }
    }
    /// The step's whole environment (P-I2), private to the runner's user.
    pub fn write_env(&self, name: &str, env: &Env) {
        let v = serde_json::to_vec_pretty(env).unwrap();
        if let Err(e) = write_atomic(&self.rec(name), &v, 0o600) {
            eprintln!("fenvix-light: cannot write the job's environment {name}: {e}");
        }
    }
    pub fn read_env(&self, name: &str) -> Option<Env> {
        let v = self.read_rec(name)?;
        serde_json::from_value(v).ok()
    }
    /// `$FENVIX_LIGHT_STORE`, else `$FENVIX_HOME/light`, else `$HOME/.fenvix/light`; per repository (B4).
    pub fn store(&self) -> PathBuf {
        let base = std::env::var("FENVIX_LIGHT_STORE").ok().filter(|s| !s.is_empty()).map(PathBuf::from).unwrap_or_else(|| {
            match std::env::var("FENVIX_HOME") {
                Ok(h) if !h.is_empty() => Path::new(&h).join("light"),
                _ => Path::new(&std::env::var("HOME").unwrap_or_else(|_| "/root".into())).join(".fenvix/light"),
            }
        });
        base.join(self.repository.replace('/', "__"))
    }
    pub fn job_sha(&self, env: &Env) -> String {
        if let Some(s) = &self.sha {
            return s.clone();
        }
        crate::util::cmd_out("git", &["-C", &self.root, "rev-parse", "HEAD"], env, Path::new("/"))
    }
    pub fn setup_steps(&self) -> Vec<(String, String)> {
        self.setup.iter().map(|s| (s.run.clone(), s.cwd.clone())).collect()
    }
    pub fn install_steps(&self) -> Vec<(String, String)> {
        self.install.iter().map(|c| (c.clone(), String::new())).collect()
    }
}

/// The switch (component 10): `FENVIX_LIGHT=step1` (or a list holding it) turns step 1 on. Unset, `off` or anything
/// else is today's job.
pub fn step1_on() -> bool {
    match std::env::var("FENVIX_LIGHT") {
        Ok(v) => v.split(',').any(|x| x.trim() == "step1"),
        Err(_) => false,
    }
}

/// The step's environment as it goes into the record and the key: the process environment without our own
/// `FENVIX_*` names (the switch and the store are ours, not the job's).
pub fn step_env() -> Env {
    crate::util::proc_env().into_iter().filter(|(k, _)| !k.starts_with("FENVIX_")).collect()
}

/// B4, P-I3: a copy is built only on `push`, `schedule` and `workflow_dispatch` of the repository itself. Every
/// other event (pull requests, `pull_request_target`, `workflow_run`, ...) can use a copy and builds nothing.
pub fn may_build(job: &Job, env: &Env) -> Result<(), String> {
    let ev = env.get("GITHUB_EVENT_NAME").map(String::as_str).unwrap_or("");
    if !matches!(ev, "push" | "schedule" | "workflow_dispatch") {
        return Err(format!("event {ev:?} builds no copy (P-I3: only push, schedule and workflow_dispatch build)"));
    }
    let repo = env.get("GITHUB_REPOSITORY").map(String::as_str).unwrap_or("");
    if repo != job.repository {
        return Err(format!("GITHUB_REPOSITORY {repo:?} is not the job's repository {:?} (B4)", job.repository));
    }
    if let Some(h) = &job.event.head_repository {
        if h != &job.repository {
            return Err(format!("the head repository {h:?} is not the job's repository (B4)"));
        }
    }
    Ok(())
}
