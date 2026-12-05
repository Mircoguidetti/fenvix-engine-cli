//! What the lockfiles say about the network (P-B3 rules 3 and 4): the registry URLs (a lockfile `resolved` URL with
//! integrity) and the versions and commits a pinned download may name.

use std::collections::BTreeSet;
use std::path::Path;

pub struct Locks {
    /// normalized URLs that count as the registry
    pub registry: BTreeSet<String>,
    /// every lockfile's text (a pinned URL's version or commit must appear in it)
    pub text: String,
}

/// Lowercase scheme and host, default port dropped, query and fragment dropped. `//host/...` (an http request
/// given as options without a protocol) takes the module's scheme.
pub fn normalize(url: &str, module: &str) -> String {
    let mut u = url.trim().to_string();
    if u.starts_with("//") {
        u = format!("{}:{u}", if module == "http" { "http" } else { "https" });
    }
    if let Some(i) = u.find(['?', '#']) {
        u.truncate(i);
    }
    let Some((scheme, rest)) = u.split_once("://") else { return u };
    let scheme = scheme.to_ascii_lowercase();
    let (host, path) = match rest.find('/') {
        Some(i) => (&rest[..i], &rest[i..]),
        None => (rest, "/"),
    };
    let mut host = host.to_ascii_lowercase();
    if (scheme == "https" && host.ends_with(":443")) || (scheme == "http" && host.ends_with(":80")) {
        host.truncate(host.rfind(':').unwrap());
    }
    format!("{scheme}://{host}{path}")
}

fn registry_base(env: &crate::util::Env) -> String {
    let r = env.get("npm_config_registry").or_else(|| env.get("NPM_CONFIG_REGISTRY")).cloned().unwrap_or_else(|| "https://registry.npmjs.org/".into());
    if r.ends_with('/') {
        r
    } else {
        format!("{r}/")
    }
}

pub fn read(root: &Path, declared: &[String], env: &crate::util::Env) -> Locks {
    let mut registry = BTreeSet::new();
    let mut text = String::new();
    let reg = registry_base(env);
    for rel in declared {
        let base = rel.rsplit('/').next().unwrap_or(rel);
        let p = root.join(rel);
        let Ok(t) = std::fs::read_to_string(&p) else { continue };
        match base {
            "package-lock.json" | "npm-shrinkwrap.json" => {
                if let Ok(v) = serde_json::from_str::<serde_json::Value>(&t) {
                    npm_lock(&v, &mut registry);
                }
            }
            "pnpm-lock.yaml" => pnpm_lock(&t, &reg, &mut registry),
            "yarn.lock" => yarn_lock(&t, &mut registry),
            _ => continue,
        }
        text.push_str(&t);
        text.push('\n');
    }
    Locks { registry, text }
}

fn npm_lock(v: &serde_json::Value, out: &mut BTreeSet<String>) {
    if let Some(pk) = v.get("packages").and_then(|p| p.as_object()) {
        for e in pk.values() {
            if let (Some(r), Some(_)) = (e.get("resolved").and_then(|x| x.as_str()), e.get("integrity")) {
                out.insert(normalize(r, "https"));
            }
        }
    }
    fn deps(v: &serde_json::Value, out: &mut BTreeSet<String>) {
        if let Some(d) = v.get("dependencies").and_then(|p| p.as_object()) {
            for e in d.values() {
                if let (Some(r), Some(_)) = (e.get("resolved").and_then(|x| x.as_str()), e.get("integrity")) {
                    out.insert(normalize(r, "https"));
                }
                deps(e, out);
            }
        }
    }
    deps(v, out);
}

/// pnpm-lock.yaml (v6 and v9): a package key `name@version:` under `packages:` followed by
/// `resolution: {integrity: ...}` gives the registry tarball URL; `resolution: {tarball: URL, integrity: ...}` gives
/// that URL.
fn pnpm_lock(t: &str, reg: &str, out: &mut BTreeSet<String>) {
    let mut in_packages = false;
    let mut cur: Option<(String, String)> = None;
    for line in t.lines() {
        if !line.starts_with(' ') && !line.is_empty() {
            in_packages = line.trim_end() == "packages:";
            cur = None;
            continue;
        }
        if !in_packages {
            continue;
        }
        if line.starts_with("  ") && !line.starts_with("   ") && line.trim_end().ends_with(':') {
            let k = line.trim().trim_end_matches(':').trim_matches(['\'', '"']).trim_start_matches('/');
            // name@version, name may be scoped (@scope/name@version); a peer suffix "(...)" is dropped
            let k = k.split('(').next().unwrap_or(k);
            let at = if let Some(rest) = k.strip_prefix('@') { rest.find('@').map(|i| i + 1) } else { k.find('@') };
            cur = at.map(|i| (k[..i].to_string(), k[i + 1..].to_string()));
            continue;
        }
        let l = line.trim();
        if let Some(r) = l.strip_prefix("resolution:") {
            if !r.contains("integrity:") {
                continue;
            }
            if let Some(i) = r.find("tarball:") {
                let u = r[i + 8..].trim().trim_end_matches('}').split(',').next().unwrap_or("").trim().trim_matches(['\'', '"']);
                out.insert(normalize(u, "https"));
            } else if let Some((name, ver)) = &cur {
                let base = name.rsplit('/').next().unwrap_or(name);
                out.insert(normalize(&format!("{reg}{name}/-/{base}-{ver}.tgz"), "https"));
            }
        }
    }
}

fn yarn_lock(t: &str, out: &mut BTreeSet<String>) {
    let mut pending: Option<String> = None;
    for line in t.lines() {
        let l = line.trim();
        if let Some(r) = l.strip_prefix("resolved ") {
            pending = Some(r.trim_matches('"').to_string());
        } else if l.starts_with("integrity ") {
            if let Some(u) = pending.take() {
                out.insert(normalize(&u, "https"));
            }
        } else if !line.starts_with(' ') {
            pending = None;
        }
    }
}

/// P-B3 rule 4, as amended by code review round 1 (D3): a URL is pinned only by a whole path token of 40 or more
/// hex characters (a commit) that occurs as a whole token in a lockfile. A version string never pins. The query is
/// never looked at.
pub fn pinned(url: &str, locks: &Locks) -> Option<String> {
    let path = url.split_once("://").map(|(_, r)| r.find('/').map(|i| &r[i..]).unwrap_or("")).unwrap_or(url);
    for seg in path.split('/') {
        if seg.len() >= 40 && seg.bytes().all(|c| c.is_ascii_hexdigit()) {
            let t = seg.to_ascii_lowercase();
            if whole_token(&locks.text.to_ascii_lowercase(), &t) {
                return Some(t);
            }
        }
    }
    None
}

/// `tok` occurs in `text` with no letter or digit on either side.
fn whole_token(text: &str, tok: &str) -> bool {
    let b = text.as_bytes();
    let mut from = 0;
    while let Some(i) = text[from..].find(tok) {
        let s = from + i;
        let e = s + tok.len();
        let before = s == 0 || !b[s - 1].is_ascii_alphanumeric();
        let after = e >= b.len() || !b[e].is_ascii_alphanumeric();
        if before && after {
            return true;
        }
        from = s + 1;
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn normalize_urls() {
        assert_eq!(normalize("https://registry.npmjs.org:443/a/-/a-1.0.0.tgz?x=1", "https"), "https://registry.npmjs.org/a/-/a-1.0.0.tgz");
        assert_eq!(normalize("//Registry.npmjs.org/a", "https"), "https://registry.npmjs.org/a");
    }
    #[test]
    fn pnpm_urls_and_pins() {
        let t = "lockfileVersion: '9.0'\n\npackages:\n\n  is-number@7.0.0:\n    resolution: {integrity: sha512-abc}\n    engines: {node: '>=0.12.0'}\n\n  '@scope/x@1.2.3':\n    resolution: {integrity: sha512-def}\n\nsnapshots:\n";
        let mut s = BTreeSet::new();
        pnpm_lock(t, "https://registry.npmjs.org/", &mut s);
        assert!(s.contains("https://registry.npmjs.org/is-number/-/is-number-7.0.0.tgz"), "{s:?}");
        assert!(s.contains("https://registry.npmjs.org/@scope/x/-/x-1.2.3.tgz"), "{s:?}");
        let l = Locks { registry: s, text: format!("{t}\n@prisma/engines-version 5.22.0-44.605197351a3c8bdd595af2d2a9bc3025bca48ea2") };
        assert!(pinned("https://binaries.prisma.sh/all_commits/605197351a3c8bdd595af2d2a9bc3025bca48ea2/x", &l).is_some());
        assert!(pinned("https://checkpoint.prisma.io/v1/check/prisma?version=5.22.0", &l).is_none());
        assert!(pinned("https://registry.npmjs.org/is-odd/latest", &l).is_none());
        // D3: a version never pins, and a commit must be a whole token in the lockfile
        assert!(pinned("http://h/7.0.0/engine.txt", &l).is_none());
        assert!(pinned("https://binaries.prisma.sh/all_commits/605197351a3c8bdd595af2d2a9bc3025bca48ea/x", &l).is_none());
        let l2 = Locks { registry: BTreeSet::new(), text: "x605197351a3c8bdd595af2d2a9bc3025bca48ea2".into() };
        assert!(pinned("https://binaries.prisma.sh/all_commits/605197351a3c8bdd595af2d2a9bc3025bca48ea2/x", &l2).is_none());
    }
}
