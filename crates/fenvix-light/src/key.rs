//! The install keys (components 2 and 3): the declared key (the index) and the full key (F-1, F-1a, F-1h, P-B1,
//! P-B2).

use crate::fsx::{state, Kind};
use crate::util::{canon_key, cmd_out, Env};
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;

/// F-1h (amendment 3, corrected): the names a runner changes on every run. They leave the key only on a passed
/// proof (#2 with every one of them changed equals #1 under F-1f and F-1i).
pub const F1H_EXACT: [&str; 15] = [
    "GITHUB_RUN_ID",
    "GITHUB_RUN_NUMBER",
    "GITHUB_RUN_ATTEMPT",
    "GITHUB_JOB",
    "GITHUB_ACTION",
    "GITHUB_ACTION_PATH",
    "GITHUB_ACTION_REF",
    "GITHUB_ACTION_REPOSITORY",
    "RUNNER_TRACKING_ID",
    "GITHUB_SHA",
    "GITHUB_HEAD_REF",
    "GITHUB_BASE_REF",
    "INVOCATION_ID",
    "JOURNAL_STREAM",
    "GITHUB_REF",
];
pub const F1H_PREFIX: [&str; 2] = ["GITHUB_REF", "GITHUB_EVENT_"];

pub fn is_f1h(n: &str) -> bool {
    F1H_EXACT.contains(&n) || F1H_PREFIX.iter().any(|p| n.starts_with(p))
}

/// The marker every changed F-1h value carries in #2 (L2 looks for it in #2's HOME state).
pub const F1H_MARK: &str = "fenvix-f1h";

/// #2's environment: every listed name changed; the exact names that are unset are set (unset -> set is a change).
pub fn f1h_changed(env: &Env) -> Env {
    let mut e = env.clone();
    for (k, v) in env {
        if is_f1h(k) {
            e.insert(k.clone(), format!("{v}-fenvix-f1h"));
        }
    }
    for k in F1H_EXACT.iter().chain(["GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH"].iter()) {
        if !e.contains_key(*k) {
            e.insert((*k).to_string(), "fenvix-f1h".into());
        }
    }
    // the event name decides what builds (P-I3), not what installs; it is changed like the others
    e
}

/// Files the install reads by declaration (lockfiles, every package.json, rc files, patches), from `git ls-files`
/// (the same list as `fcopy.py:declared_files`).
pub fn declared_files(root: &Path, env: &Env) -> Vec<String> {
    let out = std::process::Command::new("git").args(["-C", &root.display().to_string(), "ls-files", "-z"]).env_clear().envs(env).output();
    let mut v = vec![];
    if let Ok(o) = out {
        for p in o.stdout.split(|c| *c == 0) {
            let p = String::from_utf8_lossy(p).into_owned();
            if p.is_empty() {
                continue;
            }
            let b = p.rsplit('/').next().unwrap_or(&p);
            if matches!(
                b,
                "package.json" | "package-lock.json" | "npm-shrinkwrap.json" | "pnpm-lock.yaml" | "yarn.lock" | "pnpm-workspace.yaml" | ".npmrc" | ".pnpmrc"
                    | ".yarnrc" | ".yarnrc.yml" | ".pnpmfile.cjs"
            ) || p.starts_with("patches/")
                || p.ends_with(".patch")
            {
                v.push(p);
            }
        }
    }
    v.sort();
    v
}

/// Tool versions (Node, the package managers the commands name, OS, arch, libc), run with the step's environment.
pub fn tools(cmds: &[String], env: &Env, root: &Path) -> Value {
    let mut t = BTreeMap::new();
    t.insert("node".to_string(), cmd_out("node", &["--version"], env, root));
    t.insert("npm".to_string(), cmd_out("npm", &["--version"], env, root));
    let joined = cmds.join("\n");
    for pm in ["pnpm", "yarn"] {
        if joined.split_whitespace().any(|w| w == pm || w.starts_with(&format!("{pm}@"))) {
            t.insert(pm.to_string(), cmd_out(pm, &["--version"], env, root));
        }
    }
    t.insert("os".into(), cmd_out("uname", &["-s"], env, root));
    t.insert("arch".into(), cmd_out("uname", &["-m"], env, root));
    let libc = cmd_out("ldd", &["--version"], env, root);
    t.insert("libc".into(), libc.lines().next().unwrap_or("").to_string());
    json!(t)
}

/// The declared key (the index): commands, tools, repository identity (B4), the content of every declared file.
pub fn declared(repository: &str, cmds: &[String], root: &Path, env: &Env) -> (String, Value) {
    let files: BTreeMap<String, String> = declared_files(root, env).into_iter().map(|rel| {
        let s = state(&root.join(&rel), Kind::Content);
        (rel, s)
    }).collect();
    let v = json!({ "repository": repository, "cmds": cmds, "tools": tools(cmds, env, root), "files": files });
    (canon_key(&v), v)
}

/// What the index entry records for the full key, from the build.
#[derive(Clone, Debug, serde::Serialize, serde::Deserialize, Default)]
pub struct KeySpec {
    /// "kind path" of every keyed read (P-B2)
    pub reads: Vec<String>,
    /// names a Node process read while they were unset (P-B1)
    pub unset_read: Vec<String>,
    /// the F-1h proof passed: the listed names leave the key
    pub f1h_dropped: bool,
    /// pinned download URLs (F-1g)
    pub pins: Vec<String>,
    /// the absolute roots (F-1a)
    pub roots: Value,
}

/// The env part (P-B1): every name present with its value, sorted, plus the names read while unset as `<unset>`; the
/// F-1h names only when the proof did not pass.
pub fn env_part(env: &Env, unset_read: &[String], f1h_dropped: bool) -> BTreeMap<String, String> {
    let mut m: BTreeMap<String, String> = env.iter().filter(|(k, _)| !(f1h_dropped && is_f1h(k))).map(|(k, v)| (k.clone(), v.clone())).collect();
    for n in unset_read {
        if f1h_dropped && is_f1h(n) {
            continue;
        }
        m.entry(n.clone()).or_insert_with(|| "<unset>".into());
    }
    m
}

/// The full key over the tree as it is now.
pub fn full(declared_key: &str, spec: &KeySpec, env: &Env) -> (String, Value) {
    let mut reads = BTreeMap::new();
    for r in &spec.reads {
        let (k, p) = r.split_once(' ').unwrap_or(("content", r));
        let kind = Kind::from_tag(k).unwrap_or(Kind::Content);
        reads.insert(r.clone(), state(Path::new(p), kind));
    }
    let v = json!({
        "declared": declared_key,
        "reads": reads,
        "env": env_part(env, &spec.unset_read, spec.f1h_dropped),
        "pins": spec.pins,
        "roots": spec.roots,
    });
    (canon_key(&v), v)
}

/// A one-line summary of which key inputs differ between two key-input documents (for the record's reason).
pub fn what_differs(a: &Value, b: &Value) -> Vec<String> {
    let mut out = vec![];
    let (Some(a), Some(b)) = (a.as_object(), b.as_object()) else { return out };
    let keys: BTreeSet<&String> = a.keys().chain(b.keys()).collect();
    for k in keys {
        match (a.get(k), b.get(k)) {
            (Some(Value::Object(x)), Some(Value::Object(y))) => {
                let ks: BTreeSet<&String> = x.keys().chain(y.keys()).collect();
                for kk in ks {
                    if x.get(kk) != y.get(kk) {
                        out.push(format!("{k}.{kk}"));
                    }
                }
            }
            (x, y) if x != y => out.push(k.clone()),
            _ => {}
        }
    }
    out
}
