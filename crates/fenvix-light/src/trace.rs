//! The traced run (#T): `strace -f` (the engine's parser, `detpy_core::strace`, decision B1) plus the Node hook
//! (`hook/trace_hook.cjs`, loaded with `NODE_OPTIONS=--require`). From it: the read set (P-B2), the env names read
//! while unset (P-B1), the network (P-B3) and the persistent writes outside the copy roots (F-1c, FM15).

use crate::fsx::Kind;
use crate::lockfile::{normalize, pinned, Locks};
use crate::util::{under, Env};
use detpy_core::strace::{self, Addr, Parsed};
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::time::Instant;

pub const HOOK: &str = include_str!("../hook/trace_hook.cjs");

#[derive(Default, Debug)]
pub struct HookRec {
    /// pid -> env names read
    pub env: BTreeMap<String, BTreeSet<String>>,
    /// pid -> (method, url, module)
    pub net: BTreeMap<String, Vec<(String, String, String)>>,
    pub enum_pids: BTreeSet<String>,
    /// pid -> socket id -> (destination, the request it serves or None for a raw socket, attempted and peer addresses)
    pub socks: BTreeMap<String, BTreeMap<String, Sock>>,
    /// pid -> UDP send destinations
    pub dgram: BTreeMap<String, Vec<String>>,
    /// pid -> names passed to dns.lookup (R2-3)
    pub lookups: BTreeMap<String, BTreeSet<String>>,
    /// pid -> dns.resolve* / Resolver queries (R2-3)
    pub dnsq: BTreeMap<String, Vec<String>>,
}

#[derive(Default, Debug, Clone)]
pub struct Sock {
    pub dest: String,
    pub req: Option<String>,
    pub addrs: BTreeSet<String>,
}

pub struct Traced {
    pub exit: i32,
    pub secs: f64,
    pub parsed: Parsed,
    pub hook: HookRec,
    pub dir: PathBuf,
    pub hook_path: String,
    /// L4: the strace log could not be read or parsed (no trace is never an empty read set)
    pub parse_error: Option<String>,
}

/// Write the hook once per store (its path is excluded from the read set).
pub fn hook_file(store: &Path) -> std::io::Result<PathBuf> {
    let p = store.join("hook").join(format!("trace_hook-{}.cjs", &crate::util::sha256_hex(HOOK.as_bytes())[..12]));
    if !p.exists() {
        crate::util::write_atomic(&p, HOOK.as_bytes(), 0o644)?;
    }
    Ok(p)
}

/// Run the steps (each in its own `bash`, as the job runs them) under one strace, with the hook.
pub fn run(steps: &[(String, String)], root: &Path, env: &Env, dir: &Path, hook: &Path, log: &Path) -> Traced {
    let _ = std::fs::remove_dir_all(dir);
    std::fs::create_dir_all(dir).unwrap();
    let mut e = env.clone();
    e.insert("FX_TRACE_DIR".into(), dir.display().to_string());
    let no = e.get("NODE_OPTIONS").cloned().unwrap_or_default();
    e.insert("NODE_OPTIONS".into(), format!("{no} --require {}", hook.display()).trim().to_string());
    // one bash per step, each with the step's own cwd, stopping at the first failure
    let mut script = String::from("set -e\n");
    for (i, (_, cwd)) in steps.iter().enumerate() {
        let wd = if cwd.is_empty() { root.to_path_buf() } else { root.join(cwd) };
        script.push_str(&format!("cd {} && bash --noprofile --norc -eo pipefail -c \"${}\"\n", shq(&wd.display().to_string()), i + 1));
    }
    let slog = dir.join("strace.log");
    let mut argv = strace::args(&slog.display().to_string());
    argv.extend(["bash".into(), "--noprofile".into(), "--norc".into(), "-c".into(), script, "fenvix-light-trace".into()]);
    for (c, _) in steps {
        argv.push(c.clone());
    }
    let t = Instant::now();
    let mut c = std::process::Command::new(&argv[0]);
    c.args(&argv[1..]).current_dir(root).env_clear().envs(&e).stdin(std::process::Stdio::null());
    if let Some(d) = log.parent() {
        let _ = std::fs::create_dir_all(d);
    }
    if let Ok(f) = std::fs::OpenOptions::new().create(true).append(true).open(log) {
        c.stdout(f.try_clone().unwrap()).stderr(f);
    }
    let exit = c.status().map(|s| s.code().unwrap_or(-1)).unwrap_or(-1);
    let secs = crate::util::secs(t);
    let (parsed, parse_error) = match strace::parse(&slog, &root.display().to_string()) {
        Ok(p) if p.lines > 0 => (p, None),
        Ok(p) => (p, Some(format!("the strace log {} holds no system call", slog.display()))),
        Err(e) => (Parsed::default(), Some(format!("the strace log {}: {e}", slog.display()))),
    };
    let hook_rec = read_hook(dir);
    Traced { exit, secs, parsed, hook: hook_rec, dir: dir.to_path_buf(), hook_path: hook.display().to_string(), parse_error }
}

fn shq(s: &str) -> String {
    format!("'{}'", s.replace('\'', "'\\''"))
}

fn read_hook(dir: &Path) -> HookRec {
    let mut h = HookRec::default();
    let Ok(rd) = std::fs::read_dir(dir) else { return h };
    for e in rd.flatten() {
        let name = e.file_name().to_string_lossy().into_owned();
        let Some(pid) = name.strip_prefix("node-").and_then(|r| r.strip_suffix(".jsonl")) else { continue };
        let pid = pid.to_string();
        h.env.entry(pid.clone()).or_default();
        let Ok(t) = std::fs::read_to_string(e.path()) else { continue };
        for line in t.lines() {
            let Ok(v) = serde_json::from_str::<serde_json::Value>(line) else { continue };
            if let Some(n) = v.get("env").and_then(|x| x.as_str()) {
                h.env.entry(pid.clone()).or_default().insert(n.to_string());
            }
            if v.get("enum").is_some() {
                h.enum_pids.insert(pid.clone());
            }
            if let Some(id) = v.get("sock").and_then(|x| x.as_str()) {
                let e = h.socks.entry(pid.clone()).or_default().entry(id.to_string()).or_default();
                if let Some(d) = v.get("dest").and_then(|x| x.as_str()) {
                    e.dest = d.to_string();
                }
                if let Some(r) = v.get("req").and_then(|x| x.as_str()) {
                    e.req = Some(r.to_string());
                }
                for k in ["attempt", "peer"] {
                    if let Some(a) = v.get(k).and_then(|x| x.as_str()) {
                        e.addrs.insert(norm_addr(a));
                    }
                }
                continue;
            }
            if let Some(h0) = v.get("lookup").and_then(|x| x.as_str()) {
                h.lookups.entry(pid.clone()).or_default().insert(h0.to_ascii_lowercase());
                continue;
            }
            if let Some(q) = v.get("dnsq").and_then(|x| x.as_str()) {
                let n = v.get("name").and_then(|x| x.as_str()).unwrap_or("");
                h.dnsq.entry(pid.clone()).or_default().push(format!("{q}({n})"));
                continue;
            }
            if let Some(d) = v.get("dgram").and_then(|x| x.as_str()) {
                h.dgram.entry(pid.clone()).or_default().push(d.to_string());
                continue;
            }
            if let Some(u) = v.get("url").and_then(|x| x.as_str()) {
                let m = v.get("net").and_then(|x| x.as_str()).unwrap_or("GET").to_string();
                let module = v.get("mod").and_then(|x| x.as_str()).unwrap_or("").to_string();
                h.net.entry(pid.clone()).or_default().push((m, u.to_string(), module));
            }
        }
    }
    h
}

/// Every observed read of the run, by kind.
pub fn reads(p: &Parsed) -> BTreeSet<(Kind, String)> {
    let mut out = BTreeSet::new();
    for d in p.segments.values() {
        for x in &d.content {
            out.insert((Kind::Content, x.clone()));
        }
        for x in &d.meta {
            out.insert((Kind::Meta, x.clone()));
        }
        for x in &d.lmeta {
            out.insert((Kind::LMeta, x.clone()));
        }
        for x in &d.lists {
            out.insert((Kind::List, x.clone()));
        }
        for x in &d.execs {
            out.insert((Kind::Content, x.clone()));
        }
    }
    out
}

/// P-B2: every traced read is keyed by state, except the step's own outputs, `/proc`, `/sys`, `/dev`, and the
/// paths under the copy roots and the caches whose empty pre-state B5 checks (plus our own hook and trace dir).
pub fn keyed_reads(p: &Parsed, excluded: &[String]) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    for (k, path) in reads(p) {
        if p.is_output(&path) {
            continue;
        }
        if ["/proc", "/sys", "/dev"].iter().any(|x| under(&path, x)) {
            continue;
        }
        if excluded.iter().any(|x| under(&path, x)) {
            continue;
        }
        out.insert(format!("{} {path}", k.tag()), String::new());
    }
    out
}

/// Every name any Node process read (P-B1: the names read while unset join the key as `<unset>`).
pub fn env_names_read(h: &HookRec) -> BTreeSet<String> {
    h.env.values().flatten().cloned().collect()
}

fn loopback(ip: &str) -> bool {
    ip.starts_with("127.") || ip == "::1" || ip.starts_with("::ffff:127.") || ip == "0.0.0.0" || ip == "::"
}

/// The proxy endpoints the step's environment names: a connection to one of them is network, even on loopback.
fn proxies(env: &Env) -> BTreeSet<(String, u16)> {
    let mut out = BTreeSet::new();
    for k in ["HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy", "npm_config_https_proxy", "npm_config_proxy"] {
        let Some(v) = env.get(k) else { continue };
        let rest = v.split_once("://").map(|x| x.1).unwrap_or(v);
        let hostport = rest.split('/').next().unwrap_or("").rsplit('@').next().unwrap_or("");
        if let Some((h, p)) = hostport.rsplit_once(':') {
            if let Ok(p) = p.parse::<u16>() {
                let h = h.trim_matches(['[', ']']);
                let h = if h == "localhost" { "127.0.0.1" } else { h };
                out.insert((h.to_string(), p));
            }
        }
    }
    out
}

pub struct Net {
    pub offenses: Vec<String>,
    pub pins: Vec<String>,
    pub registry_requests: usize,
    pub requests: usize,
}

/// The host of a normalized URL.
fn host_of(u: &str) -> Option<String> {
    let rest = u.split_once("://")?.1;
    let hp = rest.split('/').next()?;
    let h = if let Some(x) = hp.strip_prefix('[') { x.split(']').next()? } else { hp.rsplit_once(':').map(|(h, _)| h).unwrap_or(hp) };
    Some(h.to_ascii_lowercase())
}

/// `ip:port` with an IPv4-mapped IPv6 prefix removed.
fn norm_addr(a: &str) -> String {
    a.strip_prefix("::ffff:").unwrap_or(a).to_string()
}


/// P-B3, mechanical, with code review round 1 (D4, L10):
/// 1. network is every Node-hook request, every hooked socket, and every strace connect/sendto: to a non-loopback
///    address, to a proxy the env names, to a loopback port or a unix socket (a local daemon is an input too, L10).
///    Excepted: DNS to the resolver (port 53 of a `/etc/resolv.conf` nameserver), the run's own listeners, and the
///    endpoints in `local_ok` (the job's own service, for the db setup steps).
/// 2. a connect from a process that is not Node is an offense;
/// 3. every connect of a Node process must match a hooked socket that serves a hooked request (D4); a raw socket
///    (no request) is an offense, and so is a UDP send;
/// 4. a request is registry only when its URL is a lockfile `resolved` URL with integrity; any other request must
///    be pinned by a whole 40+ hex commit present in a lockfile (D3).
pub fn judge_net(t: &Traced, env: &Env, locks: &Locks, local_ok: &[String]) -> Net {
    let mut off: Vec<String> = vec![];
    let push = |o: String, off: &mut Vec<String>| {
        if !off.contains(&o) {
            off.push(o);
        }
    };
    let px = proxies(env);
    // R2-3: the Node processes whose port-53 traffic is name resolution for their judged requests only
    let mut dns_ok: BTreeSet<String> = BTreeSet::new();
    for pid in t.hook.env.keys() {
        let hosts: BTreeSet<String> = t.hook.net.get(pid).into_iter().flatten().filter_map(|(_, u, m)| host_of(&normalize(u, m))).collect();
        let queries = t.hook.dnsq.get(pid).map(|v| !v.is_empty()).unwrap_or(false);
        let all_judged = t.hook.lookups.get(pid).map(|l| l.iter().all(|h| hosts.contains(h))).unwrap_or(true);
        if !queries && all_judged {
            dns_ok.insert(pid.clone());
        }
    }
    for (pid, qs) in &t.hook.dnsq {
        off.push(format!("network: DNS queries of Node process {pid}: {} (R2-3)", qs.iter().take(3).cloned().collect::<Vec<_>>().join(", ")));
    }
    let node: BTreeSet<String> = t.hook.env.keys().cloned().collect();
    let allowed_local = |ep: &str| local_ok.iter().any(|x| x == ep);
    // Node: the addresses of its sockets that serve a request
    let mut served: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for (pid, socks) in &t.hook.socks {
        for (id, sk) in socks {
            match &sk.req {
                Some(_) => {
                    served.entry(pid.clone()).or_default().extend(sk.addrs.iter().cloned());
                    if sk.dest.starts_with("unix:") {
                        served.entry(pid.clone()).or_default().insert(sk.dest.clone());
                    }
                }
                None => {
                    let ep = if sk.dest.starts_with("unix:") { sk.dest.clone() } else { sk.addrs.iter().next().cloned().unwrap_or_else(|| sk.dest.clone()) };
                    if !allowed_local(&ep) && !allowed_local(&sk.dest) {
                        push(format!("network: a raw socket of Node process {pid} (socket {id}) to {} serves no hooked request", sk.dest), &mut off);
                    }
                }
            }
        }
    }
    for (pid, ds) in &t.hook.dgram {
        for d in ds {
            let lo = d.split_whitespace().any(|w| loopback(w) || w == "localhost");
            if !lo {
                push(format!("network: a UDP send of Node process {pid} ({d})"), &mut off);
            }
        }
    }
    for (pid, a) in &t.parsed.net_calls {
        let proc_ = t.parsed.process_of(pid);
        let exe = || t.parsed.pid_execs.get(&proc_).and_then(|v| v.last()).cloned().unwrap_or_else(|| "?".into());
        let (ep, local) = match a {
            Addr::Inet(ip, port) => {
                let ip = norm_addr(ip);
                // R2-3: port 53 is name resolution only for a Node process with no dns.resolve*/Resolver query whose
                // every looked-up name is the host of one of its judged requests; anything else falls to the rules
                if *port == 53 && node.contains(&proc_) && dns_ok.contains(&proc_) {
                    continue;
                }
                if *port == 0 {
                    continue; // getaddrinfo's address sorting (RFC 3484): a UDP connect that sends nothing
                }
                let is_proxy = px.contains(&(ip.clone(), *port)) || (loopback(&ip) && px.iter().any(|(h, p)| loopback(h) && p == port));
                if loopback(&ip) && !is_proxy && t.parsed.bound_ports.contains(port) {
                    continue; // the run's own listener
                }
                let ep = if ip.contains(':') { format!("[{ip}]:{port}") } else { format!("{ip}:{port}") };
                if loopback(&ip) && !is_proxy && (allowed_local(&ep) || allowed_local(&format!("localhost:{port}"))) {
                    continue;
                }
                (ep, loopback(&ip) && !is_proxy)
            }
            Addr::Unix(p) => {
                if t.parsed.bound_unix.contains(p) || allowed_local(&format!("unix:{p}")) {
                    continue;
                }
                (format!("unix:{p}"), true)
            }
        };
        let what = if local { "a local endpoint (L10)" } else { "the network" };
        if node.contains(&proc_) {
            let plain = ep.trim_start_matches('[').replace("]:", ":");
            let ok = served.get(&proc_).map(|s| s.contains(&plain) || s.contains(&ep)).unwrap_or(false);
            if !ok {
                push(format!("network: Node process {proc_} reached {what} at {ep} on a socket that serves no hooked request (D4)"), &mut off);
            }
        } else {
            push(format!("network: {} (not Node, pid {proc_}) connected to {what} at {ep}", exe()), &mut off);
        }
    }
    let mut pins = vec![];
    let mut reg = 0;
    let mut n = 0;
    for (pid, reqs) in &t.hook.net {
        for (m, u, module) in reqs {
            n += 1;
            let nu = normalize(u, module);
            if locks.registry.contains(&nu) {
                reg += 1;
                continue;
            }
            match pinned(&nu, locks) {
                Some(_) => pins.push(nu),
                None => off.push(format!("network: {m} {nu} (pid {pid}) is outside the registry and not pinned")),
            }
        }
    }
    off.dedup();
    pins.sort();
    pins.dedup();
    Net { offenses: off, pins, registry_requests: reg, requests: n }
}

/// F-1c, FM15: every path the run created or changed that still exists after it and lies outside the allowed
/// roots (the copy roots, the caches, the trace dir, /dev, /proc, /sys).
pub fn writes_outside(p: &Parsed, allowed: &[String], denied: &[String]) -> Vec<String> {
    let mut out = BTreeSet::new();
    for w in p.touched.iter().chain(p.outputs.iter()) {
        if ["/dev", "/proc", "/sys"].iter().any(|x| under(w, x)) {
            continue;
        }
        // the most specific root decides: `<repo>/.git` is denied, `<repo>/.git/hooks` (in the copy) is allowed
        let in_allowed = allowed.iter().any(|a| under(w, a) && !denied.iter().any(|d| under(w, d) && d.len() > a.len()));
        if in_allowed {
            continue;
        }
        if std::fs::symlink_metadata(w).is_err() {
            continue; // did not outlive the run
        }
        out.insert(w.clone());
    }
    out.into_iter().collect()
}

/// The programs the run executed (basenames).
pub fn programs(p: &Parsed) -> BTreeSet<String> {
    p.pid_execs.values().flatten().map(|x| x.rsplit('/').next().unwrap_or(x).to_string()).collect()
}
