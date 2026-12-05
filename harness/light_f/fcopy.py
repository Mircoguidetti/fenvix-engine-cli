#!/usr/bin/env python3
"""light_f driver: the prototype of block F's step 1 (card decision F-5) on backenly and rekey.
Harness code (a measurement), reusing light-measure's driver (`../light_measure/measure.py`) for the job's
environment, services, prepare steps and the pinned test command. The product build is Rust (step 3); nothing here
ships.

Usage:
  fcopy.py build APP           fresh install #1 (traced) -> install key + copy; fresh load #1 (traced) -> db key + copy
  fcopy.py check APP           fresh install #2 vs #1; restored copy vs fresh #2; fresh load #2 vs restored db copy
  fcopy.py run APP K           the job with the copies (restore install, start the db from its copy, prepare steps
                               that are not db setup, the pinned serial test command); writes runs/APP/copy-K.json
  fcopy.py fixture APP NAME    must-fail fixture: lockfile | migration | nodepatch
  fcopy.py key APP             print the install and db keys of the tree as it is
"""
import glob
import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LMD = os.path.join(os.path.dirname(HERE), "light_measure")
sys.path.insert(0, LMD)
sys.path.insert(0, HERE)
import measure as M  # noqa: E402
import machine  # noqa: E402
import ftrace  # noqa: E402

LF = "/root/lf"
FLAGS = {}
STORE = os.path.join(LF, "store")
HOOK = os.path.join(HERE, "trace_hook.cjs")
VENDOR = os.path.join(HERE, "vendor")
FROZEN = ("npm ci", "pnpm install --frozen-lockfile", "yarn install --immutable")

APPS = {
    "backenly__backenly": {"lock": "package-lock.json", "db": {"user": "postgres", "password": "postgres", "maint": "postgres"},
                           "migration_file": "prisma/schema.prisma", "other_node": "v20.20.1"},
    "rekey-dev__rekey": {"lock": "pnpm-lock.yaml", "db": {"user": "rekey", "password": "rekey", "maint": "rekey"},
                         "migration_file": "prisma/migrations/0_init/migration.sql", "other_node": "v24.22.3"},
}


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jdump(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as f:
        json.dump(o, f, indent=1, sort_keys=True)
    os.replace(p + ".tmp", p)


def jload(p, d=None):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return d


def redact(v):
    """Env values go into the key; only a digest of each goes into files that are committed."""
    return v if v == "<unset>" else "sha256:" + hashlib.sha256(v.encode()).hexdigest()[:12]


def canon(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run(cmd, cwd, env, logp, timeout=3600, shell=True):
    """One command in its own process group; killed on timeout. Returns (exit, wall_s)."""
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    with open(logp, "ab") as lf:
        lf.write(("\n$ " + (cmd if isinstance(cmd, str) else " ".join(cmd)) + "\n").encode())
        lf.flush()
        t0 = time.monotonic()
        p = subprocess.Popen(cmd if not shell else ["bash", "-eo", "pipefail", "-c", cmd], cwd=cwd, env=env,
                             stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            rc = -9
        return rc, time.monotonic() - t0


# ---------------------------------------------------------------- app context

def ctx_of(app, node_bin=None):
    P = M.app_paths(app)
    P["app"] = app
    job = M.read_json(P["job"])
    if node_bin:
        job["node_bin"] = node_bin
    ctx = M.app_ctx(job, P, "f")   # one fixed cache path (emptied before every fresh install): a stable env
    ctx["ienv"] = dict(ctx["env"], **GITHUB_CONSTANTS)   # the install's environment (and its key's)
    return job, P, ctx


def reset_tree(job, P, ctx):
    """Clean checkout at the job's sha, empty npm prefix and caches (the state every job starts from)."""
    M.reset_tree(job, P, ctx["cache_dir"])
    for d in HOME_STATE:
        if os.path.isdir(d):
            shutil.rmtree(d)
    for d in (os.path.join(P["base"], "runner_temp"),):
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d, exist_ok=True)


def tool_versions(job, ctx):
    env = ctx["env"]
    v = {}
    for k, c in (("node", "node --version"), ("npm", "npm --version")):
        r = subprocess.run(["bash", "-c", c], env=env, capture_output=True, text=True, cwd=ctx["root"])
        v[k] = r.stdout.strip() or ("ERR " + r.stderr.strip()[-200:])
    # a package manager the install commands install themselves is pinned by the command (e.g. pnpm@9.12.0)
    for c in job.get("install", []):
        for w in c.split():
            if "@" in w and w.split("@")[0] in ("pnpm", "yarn"):
                v[w.split("@")[0]] = w.split("@", 1)[1] + " (pinned by the install command)"
    libc = subprocess.run(["ldd", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    v.update({"os": platform.system(), "arch": platform.machine(), "libc": libc})
    return v


def frozen(job):
    """F-1: only a frozen install keeps a copy. Every install command is either a frozen install or a pinned
    global install of the package manager itself (`npm install -g pnpm@<exact>`)."""
    for c in job.get("install", []):
        if any(c.strip() == f for f in FROZEN):
            continue
        ws = c.split()
        if ws[:3] == ["npm", "install", "-g"] and len(ws) == 4 and "@" in ws[3] and ws[3].split("@", 1)[1][:1].isdigit():
            continue
        return False, c
    return True, None


def declared_files(P):
    """Files the install reads by declaration (lockfile, every package.json, rc files, patches): from git."""
    r = subprocess.run(["git", "-C", P["src"], "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
    out = []
    for p in r:
        b = os.path.basename(p)
        if b in ("package.json", "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock",
                 "pnpm-workspace.yaml", ".npmrc", ".pnpmrc", ".yarnrc", ".yarnrc.yml", ".pnpmfile.cjs") \
                or p.startswith("patches/") or p.endswith(".patch"):
            out.append(p)
    return sorted(out)


def file_state(root, rel, kind="dir"):
    """The state the key holds for one read: content for a file, the target for a link, the listing for a directory
    the step listed (kind 'dir'), existence for a directory it only looked up (stat), 'absent' for a missing path."""
    p = rel if rel.startswith("/") else os.path.join(root, rel)
    if os.path.islink(p):
        return "link:" + os.readlink(p)
    if os.path.isdir(p) and kind != "dir":
        return "dir-exists"
    if os.path.isdir(p):
        try:
            return "dir:" + hashlib.sha256("\n".join(sorted(os.listdir(p))).encode()).hexdigest()
        except OSError:
            return "dir:?"
    if os.path.isfile(p):
        return sha256_file(p)
    return "absent"


# ---------------------------------------------------------------- traced read set -> key inputs

HARNESS = os.path.dirname(os.path.dirname(HERE))
# state a job's tools write under HOME outside the tree (Prisma's engine cache, its telemetry state and command
# history): a GitHub runner starts without it, so every job here starts without it too (removed in reset_tree)
HOME_STATE = ("/root/.cache/prisma", "/root/.cache/checkpoint-nodejs", "/root/.config/prisma-nodejs",
              "/root/.cache/prisma-nodejs")
INSTALL_HOME_STATE = HOME_STATE   # the install key's HOME roots (fprep.py widens HOME_STATE for its own copy)
SYSTEM = ("/proc/", "/sys/", "/dev/", "/usr/", "/lib", "/bin/", "/sbin/", "/etc/", "/tmp/", "/run/", "/var/", "/opt/")


def classify_reads(reads, P, ctx, job):
    """Split a traced read set: keyed (under the repo, outside node_modules and .git internals; rc files and
    project files outside the repo), covered (toolchain, npm prefix, caches: in the key by version or by being
    the step's own output), system (not keyed, counted)."""
    src = P["src"]
    tool = os.path.dirname(job.get("node_bin") or "/nonexistent")
    keyed, cats = {}, {}

    def cat(c):
        cats[c] = cats.get(c, 0) + 1
    for p, kind in reads.items():
        if p.startswith(src + "/") or p == src:
            rel = os.path.relpath(p, src)
            parts = rel.split("/")
            if "node_modules" in parts:
                cat("repo node_modules (the install's own output; in the copy)")
                continue
            if parts[0] == ".git":
                cat("repo .git internals")
                continue
            keyed[rel] = kind
            continue
        if p.startswith(tool + "/") or p.startswith(os.path.dirname(tool) + "/"):
            cat("node toolchain (keyed by node and npm version)")
            continue
        if p.startswith(P["npm"] + "/") or p == P["npm"]:
            cat("npm prefix (output of the global package-manager install; in the copy)")
            continue
        if p.startswith(ctx["cache_dir"]):
            cat("package cache (empty at start; the step's own writes)")
            continue
        if p.startswith(P["base"] + "/runner_temp"):
            cat("runner temp")
            continue
        if p.startswith(HARNESS + "/") or p == HARNESS or p in ("/home", "/home/user"):
            cat("harness (the trace hook itself)")
            continue
        if any(p.startswith(x) for x in HOME_STATE):
            cat("home caches cleared at every job start (" + p.split("/")[2] + "/" + p.split("/")[3] + ")")
            continue
        b = os.path.basename(p)
        if (src.startswith(os.path.dirname(p) + "/") and b in ("node_modules", "package.json", ".npmrc", ".pnpmrc", ".yarnrc", ".yarnrc.yml")) \
                or b in (".npmrc", "npmrc", ".pnpmrc", ".yarnrc", ".yarnrc.yml", "package.json", ".env") \
                or (p.startswith("/root/") and not p.startswith(("/root/lf/", "/root/lm/"))):
            keyed[p] = kind
            continue
        if p.startswith(SYSTEM) or p in ("/", "/root", "/etc", "/root/lm", "/root/lm/toolchains"):
            cat("system (" + "/" + p.split("/")[1] + ")")
            continue
        cat("other outside the repo (listed)")
        cats.setdefault("_other_paths", [])
        if isinstance(cats["_other_paths"], list) and len(cats["_other_paths"]) < 60:
            cats["_other_paths"].append(p)
    return keyed, cats


def install_key(job, P, ctx, readset, env_names, net_pins):
    """F-1 key over the tree as it is now (before the install)."""
    src = P["src"]
    files = {}
    rs = readset if isinstance(readset, dict) else {r: "dir" for r in readset}
    for rel in sorted(set(declared_files(P)) | set(rs)):
        files[rel] = file_state(src, rel, rs.get(rel, "ok"))
    env = {n: ctx["ienv"].get(n, "<unset>") for n in sorted(env_names)}
    inp = {"cmds": job.get("install", []), "tools": tool_versions(job, ctx), "files": files, "env": env,
           "net_pins": sorted(net_pins),
           # F-1a: the copy is restored at the absolute paths it was built at; they are part of the key
           "paths": {"src": P["src"], "npm": P["npm"], "home": list(INSTALL_HOME_STATE)}}
    return canon(inp), inp


def declared_key(job, P, ctx):
    """The index key (before the traced read set is known): declared files, commands, tools."""
    src = P["src"]
    inp = {"cmds": job.get("install", []), "tools": tool_versions(job, ctx),
           "files": {rel: file_state(src, rel) for rel in declared_files(P)}}
    return canon(inp)


def lookup_install(job, P, ctx, ignore_verdict=False):
    """(hit, full key or None, index entry). The index maps the declared key to the traced read set and env names
    of the build that made the copy; the full key is taken over that read set as the tree is now."""
    t0 = time.monotonic()
    dk = declared_key(job, P, ctx)
    idx = jload(os.path.join(STORE, "install", "index", dk + ".json"))
    if not idx:
        return {"hit": False, "declared_key": dk, "key": None, "why": "no index entry for the declared key",
                "key_s": time.monotonic() - t0}
    k, _ = install_key(job, P, ctx, idx["readset"], idx["env_names_key"], idx["net_pins"])
    hit = os.path.exists(os.path.join(STORE, "install", k, "copy.tar"))
    why = "" if hit else "no copy for the full key"
    v = jload(os.path.join(STORE, "install", "verdict", k + ".json"))
    if hit and not ignore_verdict:
        if not v:
            hit, why = False, "the copy has no check verdict yet: full install"
        elif v.get("full_install"):
            hit, why = False, "F-1: %s: full install" % v.get("why", "")
    return {"hit": hit, "declared_key": dk, "key": k, "why": why, "key_s": time.monotonic() - t0}


# ---------------------------------------------------------------- manifests and the copy

def walk(root, skip_git=True):
    """{relpath: (type, mode, sha256|target)}; mtimes left out. .git is skipped except .git/hooks."""
    out = {}
    for d, dirs, files in os.walk(root):
        rd = os.path.relpath(d, root)
        if rd == ".":
            if skip_git and ".git" in dirs:
                dirs.remove(".git")
                hk = os.path.join(root, ".git", "hooks")
                if os.path.isdir(hk):
                    for k, v in walk(hk, False).items():
                        out[os.path.normpath(os.path.join(".git/hooks", k))] = v
        for n in dirs + files:
            p = os.path.join(d, n)
            rel = os.path.normpath(os.path.join(rd, n))
            st = os.lstat(p)
            mode = oct(st.st_mode & 0o7777)
            if os.path.islink(p):
                out[rel] = ("l", mode, os.readlink(p))
                if n in dirs:
                    dirs.remove(n)
            elif os.path.isdir(p):
                out[rel] = ("d", mode, "")
            elif os.path.isfile(p) and n == ".modules.yaml":
                # F-1f: the identity leaves out exactly the prunedAt and storeDir lines of .modules.yaml
                lines = [l for l in open(p, "rb").read().split(b"\n") if not l.startswith((b"prunedAt:", b"storeDir:"))]
                out[rel] = ("f", mode, "F-1f:" + hashlib.sha256(b"\n".join(lines)).hexdigest())
            elif os.path.isfile(p):
                out[rel] = ("f", mode, sha256_file(p))
            else:
                out[rel] = ("o", mode, "")
    return out


def tree_manifest(P):
    """The install's whole observable tree: the repo (with .git/hooks) and the npm prefix."""
    m = {"src:" + k: v for k, v in walk(P["src"]).items()}
    if os.path.isdir(P["npm"]):
        m.update({"npm:" + k: v for k, v in walk(P["npm"], False).items()})
    # F-1c: the install's writes under HOME (Prisma's engine cache, telemetry state, command history)
    for h in HOME_STATE:
        if os.path.isdir(h):
            m["home:" + h.lstrip("/")] = ("d", oct(os.lstat(h).st_mode & 0o7777), "")
            m.update({"home:" + os.path.join(h.lstrip("/"), k): v for k, v in walk(h, False).items()})
    return m


def diff_manifests(a, b, limit=200):
    keys = sorted(set(a) | set(b))
    d = []
    for k in keys:
        if a.get(k) != b.get(k):
            d.append({"path": k, "a": a.get(k), "b": b.get(k)})
    return {"n": len(d), "first": d[:limit]}


def make_copy(P, pre, post, outdir):
    """The copy: every path the install created or changed (tar, numeric owners, modes; one tar per root), and the
    tracked paths it removed."""
    os.makedirs(outdir, exist_ok=True)
    changed = sorted(k for k in post if pre.get(k) != post[k])
    removed = sorted(k for k in pre if k not in post)
    for root, pfx in ((P["src"], "src:"), (P["npm"], "npm:"), ("/", "home:")):
        lst = [k[len(pfx):] for k in changed if k.startswith(pfx)]
        lp = os.path.join(outdir, pfx[:-1] + ".list")
        with open(lp, "w") as f:
            f.write("\n".join(lst) + ("\n" if lst else ""))
        if lst:
            subprocess.run(["tar", "--numeric-owner", "--no-recursion", "-cpf", os.path.join(outdir, pfx[:-1] + ".tar"),
                            "-C", root, "-T", lp], check=True)
    jdump(os.path.join(outdir, "removed.json"), removed)
    open(os.path.join(outdir, "copy.tar"), "w").write("marker: src.tar + npm.tar\n")
    return {"changed": len(changed), "removed": len(removed),
            "home_paths": len([k for k in changed if k.startswith("home:")]),
            "bytes": sum(os.path.getsize(os.path.join(outdir, f)) for f in ("src.tar", "npm.tar", "home.tar") if os.path.exists(os.path.join(outdir, f)))}


def restore_copy(P, key):
    d = os.path.join(STORE, "install", key)
    t0 = time.monotonic()
    for root, n in ((P["src"], "src"), (P["npm"], "npm"), ("/", "home")):
        tp = os.path.join(d, n + ".tar")
        if os.path.exists(tp):
            os.makedirs(root, exist_ok=True)
            subprocess.run(["tar", "--numeric-owner", "-xpf", tp, "-C", root], check=True)
    for k in jload(os.path.join(d, "removed.json"), []):
        root = {"src": P["src"], "npm": P["npm"], "home": "/"}[k.split(":", 1)[0]]
        p = os.path.join(root, k.split(":", 1)[1])
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        elif os.path.lexists(p):
            os.remove(p)
    return time.monotonic() - t0


# ---------------------------------------------------------------- traced step

def traced(cmds, cwd, env, tdir, logp, step_cwds=None):
    """Run shell steps under strace (-ff, one file per process) with the Node hook; returns (exit, wall, parsed)."""
    if os.path.isdir(tdir):
        shutil.rmtree(tdir)
    os.makedirs(tdir)
    e = dict(env)
    e["FX_TRACE_DIR"] = tdir
    e["NODE_OPTIONS"] = (e.get("NODE_OPTIONS", "") + " --require " + HOOK).strip()
    total, rc = 0.0, 0
    for i, c in enumerate(cmds):
        wd = os.path.join(cwd, (step_cwds or {}).get(i, ""))
        rc, w = run(["strace", "-f", "-ff", "-qq", "-y", "-s", "4096", "-e", "trace=" + ftrace.TRACED,
                     "-o", os.path.join(tdir, "st"), "bash", "-eo", "pipefail", "-c", c], wd, e, logp, shell=False)
        total += w
        if rc != 0:
            break
    return rc, total, ftrace.parse(tdir)


def net_view(summary, proxy_port):
    """Network the step reached: HTTP(S) requests seen by the Node hook, and TCP connects to the agent proxy (every
    outbound connection here goes through it) or to a non-local address."""
    reg = ("registry.npmjs.org", "registry.yarnpkg.com")
    reqs = summary["net"]
    other = [r for r in reqs if not any(h in r["url"] for h in reg)]
    outbound = [c for c in summary["connects"] if c["addr"] and (c["port"] == proxy_port or
                                                                 not (c["addr"].startswith("127.") or c["addr"] in ("::1",) or c["addr"].startswith("/")))]
    return {"requests": len(reqs), "registry_requests": len(reqs) - len(other), "other_requests": other,
            "outbound_connects": len(outbound)}


def proxy_port():
    u = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or ""
    try:
        return int(u.rsplit(":", 1)[1].strip("/"))
    except (IndexError, ValueError):
        return None


# ---------------------------------------------------------------- services and the database copy

def svc_start(job, name, logp, pgdata=None):
    """The job's services as light-measure starts them; with pgdata, the Postgres service runs on that data
    directory (the image's entrypoint skips initialisation when PG_VERSION exists). Returns (infos, times)."""
    infos, times = [], {}
    for svc in job.get("services", []):
        cname = f"lf-{name}-{svc['name']}"
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
        t0 = time.monotonic()
        cmd = ["docker", "run", "--rm", "-d", "--name", cname]
        for k, v in svc.get("env", {}).items():
            cmd += ["-e", f"{k}={v}"]
        for p in svc.get("ports", []):
            cmd += ["-p", p]
        if pgdata and svc.get("kind") == "postgres":
            cmd += ["-v", f"{pgdata}:/var/lib/postgresql/data"]
        cmd.append(svc["image"])
        rc, _ = run(cmd, LF, os.environ, logp, shell=False)
        if rc != 0:
            raise RuntimeError(f"service {svc['name']} failed to start (see {logp})")
        if svc.get("kind") == "postgres":
            u = svc.get("env", {}).get("POSTGRES_USER", "postgres")
            while subprocess.run(["docker", "exec", cname, "pg_isready", "-U", u], capture_output=True).returncode:
                time.sleep(0.1)
            if not pgdata:  # init restarts the server once
                while True:
                    lg = subprocess.run(["docker", "logs", cname], capture_output=True, text=True)
                    if (lg.stdout + lg.stderr).count("database system is ready to accept connections") >= 2:
                        break
                    time.sleep(0.1)
            # ready from the host's port too
            while subprocess.run(["pg_isready", "-q", "-h", "localhost", "-p", "5432"]).returncode:
                time.sleep(0.05)
        else:
            time.sleep(svc.get("wait_s", 3))
        times[svc["name"]] = time.monotonic() - t0
        infos.append({"service": svc["name"], "name": cname, "image": svc["image"], "kind": svc.get("kind")})
    return infos, times


def svc_stop(infos):
    for i in infos:
        subprocess.run(["docker", "rm", "-f", i["name"]], capture_output=True)


def pg_info(infos):
    return next(i for i in infos if i["kind"] == "postgres")


def image_digest(image):
    r = subprocess.run(["docker", "image", "inspect", image, "--format", "{{json .RepoDigests}} {{.Id}}"], capture_output=True, text=True)
    return r.stdout.strip()


def extensions(app, image):
    """The extensions the image offers (pg_available_extensions), once per image digest."""
    dg = image_digest(image)
    p = os.path.join(STORE, "db", "ext", canon(dg) + ".json")
    e = jload(p)
    if e is None:
        c = "lf-ext"
        subprocess.run(["docker", "rm", "-f", c], capture_output=True)
        subprocess.run(["docker", "run", "-d", "--rm", "--name", c, "-e", "POSTGRES_PASSWORD=x", image], capture_output=True, check=True)
        try:
            for _ in range(600):
                r = subprocess.run(["docker", "exec", "-u", "postgres", c, "psql", "-qAtX", "-c",
                                    "select name||' '||default_version from pg_available_extensions order by 1"], capture_output=True, text=True)
                if r.returncode == 0 and r.stdout.strip():
                    e = r.stdout.split("\n")
                    break
                time.sleep(0.2)
        finally:
            subprocess.run(["docker", "rm", "-f", c], capture_output=True)
        jdump(p, e)
    return dg, e


def db_steps(job):
    return [(i, s) for i, s in enumerate(job.get("prepare", [])) if isinstance(s, dict) and s.get("service_step")]


def other_prepare(job):
    return [s for s in job.get("prepare", []) if not (isinstance(s, dict) and s.get("service_step"))]


def db_key(app, job, P, ctx, readset, uses_node, inst_key, programs):
    src = P["src"]
    pg = next(s for s in job["services"] if s.get("kind") == "postgres")
    dg, ext = extensions(app, pg["image"])
    inp = {"cmds": [(s["run"], s.get("cwd", "")) for _, s in db_steps(job)],
           "files": {rel: file_state(src, rel, (readset.get(rel, "ok") if isinstance(readset, dict) else "dir")) for rel in sorted(readset)},
           "image": pg["image"], "image_digest": dg, "extensions": ext, "service_env": pg.get("env", {})}
    if uses_node:
        inp["install_key"] = inst_key   # node_modules and Node itself, as the setup steps ran them
    if any(os.path.basename(p) == "psql" for p in programs):
        inp["psql"] = subprocess.run(["psql", "--version"], capture_output=True, text=True).stdout.strip()
    return canon(inp), inp


def fingerprint(app, tag):
    """svcfp.py canon/plain lines of the job's Postgres on localhost:5432 (jobstart taken just before)."""
    d = APPS[app]["db"]
    js = os.path.join(LF, "fp", app, tag + ".jobstart")
    os.makedirs(os.path.dirname(js), exist_ok=True)
    env = dict(os.environ, FP_USER=d["user"], FP_PASSWORD=d["password"], FP_DB=d["maint"], FP_HOST="127.0.0.1")
    subprocess.run([sys.executable, os.path.join(VENDOR, "svcfp.py"), "5432", js, "--jobstart"], env=env, check=True, capture_output=True)
    items = js.replace(".jobstart", ".items")
    r = subprocess.run([sys.executable, os.path.join(VENDOR, "svcfp.py"), "5432", js], env=dict(env, FP_ITEMS=items),
                       capture_output=True, text=True, check=True)
    lines = r.stdout.split("\n")
    srv = subprocess.run(["sh", os.path.join(VENDOR, "fp2.sh"), "127.0.0.1", "5432", d["user"], d["maint"]],
                         env=dict(env, PGPASSWORD=d["password"]), capture_output=True, text=True).stdout
    return {"canon": sorted(x for x in lines if x.startswith("canon ")), "plain": sorted(x for x in lines if x.startswith("plain ")),
            "other": sorted(x for x in lines if x and not x.startswith(("canon ", "plain "))),
            "server": [x for x in srv.split("\n") if x.startswith("server ")], "items": items}


def item_diff(a, b):
    """svcfp's hashed items (and the canonical pg_class item) that differ between two fingerprints."""
    import re as _re

    def rd(p):
        out = {}
        for ln in open(p):
            if ln.startswith(("item ", "citem ")):
                ln = _re.sub(r" (n|lv)=\S*$", "", ln.strip())
                k, v = ln.rsplit(" ", 1)
                out[k] = v
        return out
    if not a or not b:
        return None
    x, y = rd(a), rd(b)
    return sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))


def pgcopy(app, job, infos, out):
    d = APPS[app]["db"]
    pg = pg_info(infos)
    env = dict(os.environ, DBUSER=d["user"], DBPASS=d["password"], DBMAINT=d["maint"], HOSTPGPORT="5432")
    t0 = time.monotonic()
    r = subprocess.run(["bash", os.path.join(VENDOR, "pgcopy.sh"), pg["name"], pg["image"], out], env=env, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("pgcopy.sh failed: " + (r.stdout + r.stderr)[-500:])
    return time.monotonic() - t0, r.stdout


def restore_db(key, jobdir):
    """The db copy into a job-private data directory (cp -a keeps owner and modes); the kept copy is untouched."""
    t0 = time.monotonic()
    dst = os.path.join(jobdir, "pgdata")
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    subprocess.run(["cp", "-a", os.path.join(STORE, "db", key, "base"), dst], check=True)
    return dst, time.monotonic() - t0


def lookup_db(app, job, P, ctx, inst_key, ignore_verdict=False):
    t0 = time.monotonic()
    idx = jload(os.path.join(STORE, "db", "index", app + ".json"))
    if not idx:
        return {"hit": False, "key": None, "why": "no db index", "key_s": time.monotonic() - t0}
    if idx.get("network"):
        return {"hit": False, "key": None, "why": "a setup step reads the network: full load", "key_s": time.monotonic() - t0}
    k, _ = db_key(app, job, P, ctx, idx["readset"], idx["uses_node"], inst_key, idx["programs"])
    hit = os.path.exists(os.path.join(STORE, "db", k, "base", "PG_VERSION"))
    why = "" if hit else "no copy for the key"
    v = jload(os.path.join(STORE, "db", "verdict", k + ".json"))
    if hit and not ignore_verdict and not (v and v.get("pass")):
        hit, why = False, "F-2b: no passing check for the copy: full load"
    return {"hit": hit, "key": k, "why": why, "key_s": time.monotonic() - t0}


# ---------------------------------------------------------------- commands

def fresh_install(app, job, P, ctx, tag, trace=False):
    """Clean tree, cold caches, the job's install commands (traced or not). Returns record."""
    reset_tree(job, P, ctx)
    pre = tree_manifest(P)
    logp = os.path.join(LF, "logs", app, f"install-{tag}.log")
    if trace:
        tdir = os.path.join(LF, "trace", app, "install-" + tag)
        pre_key_tools = tool_versions(job, ctx)
        rc, wall, t = traced(job["install"], P["src"], ctx["ienv"], tdir, logp)
    else:
        total, rc = 0.0, 0
        for c in job["install"]:
            rc, w = run(c, P["src"], ctx["ienv"], logp)
            total += w
            if rc:
                break
        wall, t, pre_key_tools = total, None, None
    if rc:
        raise RuntimeError(f"install failed ({rc}), see {logp}")
    post = tree_manifest(P)
    return {"pre": pre, "post": post, "wall": wall, "trace": t, "tools": pre_key_tools, "log": logp}


def run_db_steps(job, P, ctx, logp, trace_dir=None):
    """The job's database setup steps (service steps), in order, on the running services."""
    steps = db_steps(job)
    cmds = [s["run"] for _, s in steps]
    cwds = {i: s.get("cwd", "") for i, (_, s) in enumerate(steps)}
    if trace_dir:
        return traced(cmds, P["src"], ctx["env"], trace_dir, logp, cwds)
    total = 0.0
    for i, c in enumerate(cmds):
        rc, w = run(c, os.path.join(P["src"], cwds[i]), ctx["env"], logp)
        total += w
        if rc:
            return rc, total, None
    return 0, total, None


def db_readset(t, P):
    keyed, cats = {}, {}
    for p, kind in t["reads"].items():
        if p.startswith(P["src"] + "/"):
            rel = os.path.relpath(p, P["src"])
            parts = rel.split("/")
            if "node_modules" in parts:
                cats["repo node_modules (keyed through the install key)"] = cats.get("repo node_modules (keyed through the install key)", 0) + 1
                continue
            if parts[0] == ".git":
                cats["repo .git internals"] = cats.get("repo .git internals", 0) + 1
                continue
            keyed[rel] = kind
        else:
            c = "outside the repo (/" + p.split("/")[1] + ")"
            cats[c] = cats.get(c, 0) + 1
    return keyed, cats


def cmd_build(app):
    job, P, ctx = ctx_of(app)
    ok, bad = frozen(job)
    res = {"app": app, "machine": machine.record(), "commit": M.commit_sha(), "frozen": ok, "not_frozen_cmd": bad,
           "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    out = os.path.join(HERE, "runs", app, "build.json")
    if not ok:
        jdump(out, res)
        log(f"{app}: install is not frozen ({bad}): full install every time")
        return
    reset_tree(job, P, ctx)
    dk = declared_key(job, P, ctx)
    log(f"{app}: fresh install #1 (traced)")
    ft = fresh_install(app, job, P, ctx, "trace", trace=True)
    traced_post = ft["post"]
    summ = ftrace.summarize(ft["trace"])
    keyed, cats = classify_reads(ft["trace"]["reads"], P, ctx, job)
    nv = net_view(summ, proxy_port())
    writes_out = sorted({w for w in ft["trace"]["writes"] if not (w.startswith(P["src"]) or w.startswith(P["npm"]) or
                                                                   w.startswith(ctx["cache_dir"]) or w.startswith(("/tmp/", "/dev/", "/proc/")))})
    # F-1c: every write outside the repo, the npm prefix, the caches and /tmp must be under a HOME root the copy holds
    unrestorable = [w for w in writes_out if not w.startswith(HOME_STATE) and not w.startswith(os.path.join(LF, "trace"))]
    env_key = [n for n in summ["env_names"] if not listed(n)]
    # the copy comes from an untraced fresh install (#1): tracing slows the install, and a slower install does not
    # always give the same tree (rekey: @prisma/client's postinstall then misses the Prisma CLI and leaves its stub)
    log(f"{app}: fresh install #1 (untraced, the copy's source)")
    fi = fresh_install(app, job, P, ctx, "1")
    fi["trace"] = ft["trace"]
    tmp = os.path.join(STORE, "install", "tmp-" + app)
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    cp = make_copy(P, fi["pre"], fi["post"], tmp)
    # pinned downloads go into the key by URL; Prisma's checkpoint telemetry (a GET whose answer is written only to
    # ~/.cache/checkpoint-nodejs, outside the tree and cleared at every job start) is listed, not keyed
    pins = sorted({r["url"] for r in nv["other_requests"] if "checkpoint.prisma.io" not in r["url"]})
    res["install"] = {"declared_key": dk, "net_pins": pins, "unrestorable_writes": unrestorable,
                      "listed_env_read": [n for n in summ["env_names"] if listed(n)], "env_names": summ["env_names"], "n_enum_procs": len(summ["enum_procs"]),
                      "enum_procs": summ["enum_procs"][:20], "programs": summ["programs"], "node_procs": summ["node_procs"],
                      "net": nv, "read_categories": cats, "keyed_reads": keyed, "writes_outside": writes_out[:200],
                      "wall_traced_s": ft["wall"], "fresh1_install_s": fi["wall"], "manifest_entries": len(fi["post"]),
                      "copy": cp, "traced_vs_fresh1": diff_manifests(traced_post, fi["post"], 40)}
    jdump(out, res)
    # the database: fresh services, the setup steps (traced), fingerprint, pgcopy.sh
    log(f"{app}: fresh load #1 (traced)")
    logp = os.path.join(LF, "logs", app, "db-build.log")
    infos, st = svc_start(job, "build", logp)
    try:
        rc, wall, t = run_db_steps(job, P, ctx, logp, os.path.join(LF, "trace", app, "db-1"))
        if rc:
            raise RuntimeError(f"db setup failed ({rc}), see {logp}")
        ds = ftrace.summarize(t)
        dread, dcats = db_readset(t, P)
        dnet = net_view(ds, proxy_port())
        network = bool(dnet["requests"] or dnet["outbound_connects"])
        uses_node = any(os.path.basename(p) == "node" for p in ds["programs"]) or ds["node_procs"] > 0
        fp1 = fingerprint(app, "build")
        tmpdb = os.path.join(STORE, "db", "tmp-" + app)
        if os.path.isdir(tmpdb):
            shutil.rmtree(tmpdb)
        pct, pout = (None, "") if network else pgcopy(app, job, infos, tmpdb)
    finally:
        svc_stop(infos)
    res["db"] = {"svc_start_s": st, "setup_wall_traced_s": wall, "programs": ds["programs"], "env_names": ds["env_names"],
                 "net": dnet, "network": network, "uses_node": uses_node, "keyed_reads": dread, "read_categories": dcats,
                 "fp_fresh1": fp1, "pgcopy_s": pct, "pgcopy_out": pout}
    # keys are taken over the clean tree (the state at job start)
    reset_tree(job, P, ctx)
    k, kin = install_key(job, P, ctx, keyed, env_key, pins)
    dst = os.path.join(STORE, "install", k)
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    os.rename(tmp, dst)
    jdump(os.path.join(dst, "manifest.json"), fi["post"])
    jdump(os.path.join(dst, "key_inputs.json"), kin)
    jdump(os.path.join(STORE, "install", "index", dk + ".json"),
          {"readset": keyed, "env_names": summ["env_names"], "env_names_key": env_key, "net_pins": pins, "key": k,
           "unrestorable": unrestorable, "f1h_proof": "pending"})
    res["install"]["key"] = k
    res["install"]["key_inputs"] = {"cmds": kin["cmds"], "tools": kin["tools"], "n_files": len(kin["files"]),
                                    "env_names_set": sorted(n for n, v in kin["env"].items() if v != "<unset>"),
                                    "env_names_unset": len([1 for v in kin["env"].values() if v == "<unset>"]),
                                    "env_values_digest": canon(kin["env"])}
    dbk, dkin = db_key(app, job, P, ctx, dread, uses_node, k, ds["programs"])
    if not network:
        ddst = os.path.join(STORE, "db", dbk)
        if os.path.isdir(ddst):
            shutil.rmtree(ddst)
        os.rename(tmpdb, ddst)
        jdump(os.path.join(ddst, "key_inputs.json"), dkin)
    jdump(os.path.join(STORE, "db", "index", app + ".json"),
          {"readset": dread, "uses_node": uses_node, "programs": ds["programs"], "network": network, "key": dbk})
    res["db"]["key"] = dbk
    res["db"]["key_inputs"] = {k2: v for k2, v in dkin.items() if k2 != "extensions"}
    res["db"]["key_inputs"]["n_extensions"] = len(dkin["extensions"] or [])
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jdump(out, res)
    log(f"{app}: build done: install key {k[:12]}, db key {dbk[:12]} (network {network})")


def cmd_check(app):
    """F-1 and F-2 must-pass checks."""
    job, P, ctx = ctx_of(app)
    out = os.path.join(HERE, "runs", app, "check.json")
    res = jload(out, {}) or {}
    res.update({"app": app, "machine": machine.record(), "commit": M.commit_sha(),
                "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    reset_tree(job, P, ctx)
    lk = lookup_install(job, P, ctx, ignore_verdict=True)
    if not lk["hit"]:
        raise RuntimeError("no install copy for this tree: run build first " + json.dumps(lk))
    m1 = jload(os.path.join(STORE, "install", lk["key"], "manifest.json"))
    m1 = {k: tuple(v) for k, v in m1.items()}
    log(f"{app}: fresh install #2 (every F-1h listed variable changed)")
    ctx_b = dict(ctx, ienv=varied_env(ctx["ienv"], "B"))
    fi = fresh_install(app, job, P, ctx_b, "2")
    m2 = fi["post"]
    res["fresh2_install_s"] = fi["wall"]
    res["fresh1_vs_fresh2"] = diff_manifests(m1, m2)
    # fresh load #2 (on the fresh tree #2)
    logp = os.path.join(LF, "logs", app, "db-check.log")
    infos, st = svc_start(job, "check", logp)
    try:
        rc, wall, _ = run_db_steps(job, P, ctx, logp)
        if rc:
            raise RuntimeError(f"db setup failed ({rc}), see {logp}")
        res["fresh2_svc_start_s"], res["fresh2_db_setup_s"] = st, wall
        res["fp_fresh2"] = fingerprint(app, "fresh2")
    finally:
        svc_stop(infos)
    # the restored copy
    reset_tree(job, P, ctx)
    lk = lookup_install(job, P, ctx, ignore_verdict=True)
    res["lookup"] = lk
    res["restore_s"] = restore_copy(P, lk["key"])
    mr = tree_manifest(P)
    res["restored_vs_fresh2"] = diff_manifests(mr, m2)
    res["restored_vs_fresh1"] = diff_manifests(mr, m1)
    ld = lookup_db(app, job, P, ctx, lk["key"], ignore_verdict=True)
    res["db_lookup"] = ld
    if ld["hit"]:
        jobdir = os.path.join(LF, "jobs", app, "check")
        os.makedirs(jobdir, exist_ok=True)
        pgd, rs = restore_db(ld["key"], jobdir)
        infos, st = svc_start(job, "checkr", logp, pgdata=pgd)
        try:
            res["db_restore_s"], res["restored_svc_start_s"] = rs, st
            res["fp_restored"] = fingerprint(app, "restored")
        finally:
            svc_stop(infos)
        b = jload(os.path.join(HERE, "runs", app, "build.json"), {})
        f1 = b.get("db", {}).get("fp_fresh1", {})
        res["db_item_diff"] = {"restored_vs_fresh2": item_diff(res["fp_restored"]["items"], res["fp_fresh2"]["items"]),
                               "restored_vs_fresh1": item_diff(res["fp_restored"]["items"], f1.get("items")),
                               "fresh1_vs_fresh2": item_diff(f1.get("items"), res["fp_fresh2"]["items"])}
        res["db_canon_equal"] = {"restored_vs_fresh2": res["fp_restored"]["canon"] == res["fp_fresh2"]["canon"],
                                 "restored_vs_fresh1": res["fp_restored"]["canon"] == f1.get("canon"),
                                 "fresh1_vs_fresh2": f1.get("canon") == res["fp_fresh2"]["canon"],
                                 "server_restored_vs_fresh2": res["fp_restored"]["server"] == res["fp_fresh2"]["server"]}
    res["install_equal"] = {"fresh1_vs_fresh2": res["fresh1_vs_fresh2"]["n"] == 0,
                            "restored_vs_fresh2": res["restored_vs_fresh2"]["n"] == 0,
                            "restored_vs_fresh1": res["restored_vs_fresh1"]["n"] == 0}
    # F-1i (amendment 3): the install's own noise, measured in this check: install #3 with the unchanged environment.
    # noise = the paths two same-env fresh installs (#1, #3) differ in; allowed only under HOME, never in the tree.
    log(f"{app}: fresh install #3 (unchanged env)")
    f3i = fresh_install(app, job, P, ctx, "3")
    res["fresh3_install_s"] = f3i["wall"]
    res["fresh1_vs_fresh3"] = diff_manifests(m1, f3i["post"])
    noise = {d["path"] for d in res["fresh1_vs_fresh3"]["first"]}
    dk = lk["declared_key"]
    ipath = os.path.join(STORE, "install", "index", dk + ".json")
    idx = jload(ipath)
    key = lk["key"]
    why = []
    in_tree_noise = sorted(p for p in noise if not p.startswith("home:"))
    if in_tree_noise or res["fresh1_vs_fresh3"]["n"] > len(res["fresh1_vs_fresh3"]["first"]):
        why.append("two fresh installs differ inside the tree (%s)" % ", ".join(in_tree_noise[:5]))
    # F-1h proof: install #2 (every listed per-run variable changed) vs the copy, within the noise
    d2 = {d["path"] for d in res["fresh1_vs_fresh2"]["first"]}
    proof = res["fresh1_vs_fresh2"]["n"] == len(d2) and d2 <= noise
    res["f1h_proof"] = {"passed": proof, "varied": sorted(set(LISTED_VARY) | {n for n in ctx["ienv"] if listed(n)}),
                        "outside_noise": sorted(d2 - noise)}
    res["noise_paths"] = sorted(noise)
    if not proof:
        reset_tree(job, P, ctx)
        idx["env_names_key"] = idx["env_names"]
        k2, kin2 = install_key(job, P, ctx, idx["readset"], idx["env_names_key"], idx["net_pins"])
        if k2 != key:
            os.rename(os.path.join(STORE, "install", key), os.path.join(STORE, "install", k2))
            jdump(os.path.join(STORE, "install", k2, "key_inputs.json"), kin2)
            key = k2
    idx["f1h_proof"] = "passed" if proof else "failed"
    idx["key"] = key
    jdump(ipath, idx)
    if res["restored_vs_fresh1"]["n"]:
        why.append("the restored copy differs from its source (%s)" % ", ".join(d["path"] for d in res["restored_vs_fresh1"]["first"][:5]))
    if idx.get("unrestorable"):
        why.append("writes outside what the copy restores (%s)" % ", ".join(idx["unrestorable"][:5]))
    jdump(os.path.join(STORE, "install", "verdict", key + ".json"), {"full_install": bool(why), "why": "; ".join(why),
                                                                     "noise": sorted(noise)})
    res["install_verdict"] = {"key": key, "copy": not why, "why": "; ".join(why)}
    # the key on two jobs whose listed variables differ
    reset_tree(job, P, ctx)
    ka = lookup_install(job, P, ctx)
    kb = lookup_install(job, P, dict(ctx, ienv=varied_env(ctx["ienv"], "C")))
    res["key_two_jobs"] = {"job_a": {"key": ka["key"], "hit": ka["hit"]}, "job_b_listed_changed": {"key": kb["key"], "hit": kb["hit"]},
                           "equal": ka["key"] == kb["key"]}
    # F-2b: the db copy passes when it equals its source load and differs from a second fresh load in no more items
    # than two fresh loads differ from each other
    if res.get("db_item_diff"):
        di = res["db_item_diff"]
        ok = di["restored_vs_fresh1"] == [] and set(di["restored_vs_fresh2"]) <= set(di["fresh1_vs_fresh2"])
        res["db_verdict"] = {"pass": ok, "key": ld["key"]}
        jdump(os.path.join(STORE, "db", "verdict", ld["key"] + ".json"), {"pass": ok, "diff": di})
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jdump(out, res)
    log(f"{app}: check: install {res['install_equal']} verdict {res['install_verdict']} two-job keys equal "
        f"{res['key_two_jobs']['equal']} db {res.get('db_verdict')}")


def cmd_run(app, k, f3=False, f10=False, f13=None):
    """The job with the copies, timed per phase. f3: the F-3 measurement run (rekey), with vite-node's module
    serving timed by vitest_config_f3.mjs (written to the run's .vn.jsonl)."""
    job, P, ctx = ctx_of(app)
    f3 = f3 or f10
    tag = "f10" if f10 else ("f3" if f3 else ("f13" + f13 if f13 else "copy"))
    out = os.path.join(HERE, "runs", app, f"{tag}-{k}.json")
    if f3:
        M.VITEST_CONFIG = os.path.join(HERE, "vitest_config_f3.mjs")
        vn = os.path.join(LF, "logs", app, f"{tag}-{k}.vn.jsonl")
        if os.path.exists(vn):
            os.remove(vn)
        ctx["env"]["FX_VN_OUT"] = vn

    rec = {"app": app, "k": k, "machine": machine.record(), "commit": M.commit_sha(),
           "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    reset_tree(job, P, ctx)
    ph = {}
    lk = lookup_install(job, P, ctx)
    ph["install_key_s"] = lk["key_s"]
    if lk["hit"]:
        ph["install_restore_s"] = restore_copy(P, lk["key"])
        ph["install"] = ph["install_key_s"] + ph["install_restore_s"]
    else:
        tot = 0.0
        for c in job["install"]:
            rc, w = run(c, P["src"], ctx["ienv"], os.path.join(LF, "logs", app, f"copy-{k}.log"))
            tot += w
            if rc:
                raise RuntimeError("install failed")
        ph["install_full_s"] = tot
        ph["install"] = ph["install_key_s"] + tot
    rec["install_lookup"] = lk
    ld = lookup_db(app, job, P, ctx, lk["key"])
    rec["db_lookup"] = ld
    logp = os.path.join(LF, "logs", app, f"copy-{k}.log")
    ph["db_key_s"] = ld["key_s"]
    if ld["hit"]:
        jobdir = os.path.join(LF, "jobs", app, f"copy-{k}")
        os.makedirs(jobdir, exist_ok=True)
        pgd, rs = restore_db(ld["key"], jobdir)
        infos, st = svc_start(job, f"copy{k}", logp, pgdata=pgd)
        ph["db_restore_s"], ph["svc_start_s"] = rs, st
        ph["db_setup_s"] = 0.0
        ph["database_load"] = ph["db_key_s"] + rs
    else:
        infos, st = svc_start(job, f"copy{k}", logp)
        rc, w, _ = run_db_steps(job, P, ctx, logp)
        if rc:
            svc_stop(infos)
            raise RuntimeError("db setup failed")
        ph["svc_start_s"], ph["db_setup_s"] = st, w
        ph["database_load"] = ph["db_key_s"] + w
    try:
        w0, steps, bad = M.run_steps(other_prepare(job), P["src"], ctx["env"], logp)
        if bad:
            raise RuntimeError("prepare failed: " + bad["cmd"][:200])
        ph["prepare_other_s"], rec["prepare_steps"] = w0, steps
        if f13:
            # F-13 (amendment 5): speed step 3 prototypes, measured; (a) one batch per file, (b) a V8 compile cache
            M.VITEST_CONFIG = os.path.join(HERE, "vitest_config_f13.mjs")
            wd = os.path.join(LF, "logs", app, f"{tag}-{k}.stats")
            if os.path.isdir(wd):
                shutil.rmtree(wd)
            os.makedirs(wd)
            vt = os.path.realpath(os.path.join(P["src"], job.get("workdir", ""), "node_modules", "vitest"))
            ctx["env"].update({"FX_F13": f13, "FX_F13_DIR": wd, "FX_F13_SOCK": f"/tmp/fx13-{os.getpid()}.sock",
                               "FX_VN_CLIENT": os.path.join(os.path.dirname(vt), "vite-node", "dist", "client.mjs")})
            ctx["env"]["NODE_OPTIONS"] = (ctx["env"].get("NODE_OPTIONS", "") + " --import " + os.path.join(HERE, "vn_f13_hook.mjs")).strip()
        if f10:
            wd = os.path.join(LF, "logs", app, f"f10-{k}.worker")
            if os.path.isdir(wd):
                shutil.rmtree(wd)
            os.makedirs(wd)
            vt = os.path.realpath(os.path.join(P["src"], job.get("workdir", ""), "node_modules", "vitest"))
            ctx["env"]["FX_VNW_DIR"] = wd
            ctx["env"]["FX_VN_CLIENT"] = os.path.join(os.path.dirname(vt), "vite-node", "dist", "client.mjs")
            ctx["env"]["NODE_OPTIONS"] = (ctx["env"].get("NODE_OPTIONS", "") + " --import " + os.path.join(HERE, "vn_worker_hook.mjs")).strip()
        ctx["postgres"] = {"mode": job.get("postgres_mode"), "version": job.get("pg_version"), "services": infos}
        if FLAGS.get("FX_SMOKE"):   # a short check of this driver: the first test file only
            ta = job.get("test_args", [])
            job["test_args"] = (ta[:2] if ta[:1] == ["--runTestsByPath"] else ta + [FLAGS["FX_SMOKE"]])
            tag = "smoke"
            out = os.path.join(HERE, "runs", app, f"smoke-{k}.json")
        t = M.test_command_run(job, ctx, "copy", k, 5400, os.path.join(LF, "logs", app), tag=tag)
    finally:
        svc_stop(infos)
    rec["phases"] = ph
    rec["test"] = {kk: t[kk] for kk in ("cmd", "exit", "timed_out", "test_wall_s", "phases", "runner_version") if kk in t}
    tests = t.get("tests", {})
    rec["tests"] = tests
    rec["counts"] = {s: sum(1 for v in tests.values() if v == s) for s in ("passed", "failed", "skipped", "error")}
    rec["files"] = len(t.get("files", []))
    if f13:
        rec["f13_stats"] = [jload(p) for p in sorted(glob.glob(os.path.join(LF, "logs", app, f"{tag}-{k}.stats", "*.json")))]
    if f3:
        rec["file_records"] = t.get("files", [])
    rec["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jdump(out, rec)
    log(f"{app}: copy-{k}: {ph} tests {rec['counts']} wall {t['test_wall_s']:.1f}")


def node_version_bin(ver):
    d = os.path.join(M.TOOLS, f"node-{ver}-linux-x64")
    if not os.path.isdir(d):
        tgz = d + ".tar.xz"
        subprocess.run(["curl", "-fsSL", "-o", tgz, f"https://nodejs.org/dist/{ver}/node-{ver}-linux-x64.tar.xz"], check=True)
        subprocess.run(["tar", "-xJf", tgz, "-C", M.TOOLS], check=True)
    return os.path.join(d, "bin")


def mutate_one_byte(path, comment):
    """Change exactly one byte. Lockfile: the final newline becomes a space (the file stays valid). Schema or
    migration: one letter of the first comment line changes case."""
    b = bytearray(open(path, "rb").read())
    if comment is None:
        assert b[-1:] == b"\n"
        b[-1] = ord(" ")
        where = len(b) - 1
    else:
        lines = b.split(b"\n")
        off = 0
        for ln in lines:
            s = ln.lstrip()
            if s.startswith(comment.encode()):
                for j in range(len(ln)):
                    c = ln[j]
                    if (65 <= c <= 90 or 97 <= c <= 122) and j > ln.index(comment.encode()) + len(comment):
                        b[off + j] = c ^ 0x20
                        where = off + j
                        break
                break
            off += len(ln) + 1
    open(path, "wb").write(bytes(b))
    return where


def cmd_fixture(app, name):
    a = APPS[app]
    node_bin = node_version_bin(a["other_node"]) if name == "nodepatch" else None
    job, P, ctx = ctx_of(app, node_bin)
    out = os.path.join(HERE, "runs", app, f"fixture-{name}.json")
    rec = {"app": app, "fixture": name, "machine": machine.record(), "commit": M.commit_sha(),
           "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    reset_tree(job, P, ctx)
    # the keys of the unchanged tree (from the build) for comparison
    b = jload(os.path.join(HERE, "runs", app, "build.json"), {})
    rec["build_keys"] = {"install": b.get("install", {}).get("key"), "db": b.get("db", {}).get("key")}
    if name == "lockfile":
        rec["changed"] = {"file": a["lock"], "offset": mutate_one_byte(os.path.join(P["src"], a["lock"]), None)}
    elif name == "migration":
        f = a["migration_file"]
        rec["changed"] = {"file": f, "offset": mutate_one_byte(os.path.join(P["src"], f), "--" if f.endswith(".sql") else "//")}
    elif name == "nodepatch":
        rec["changed"] = {"node_bin": node_bin}
    rec["diff"] = subprocess.run(["git", "-C", P["src"], "diff", "--stat"], capture_output=True, text=True).stdout.strip()
    lk = lookup_install(job, P, ctx)
    rec["install_lookup"] = lk
    logp = os.path.join(LF, "logs", app, f"fixture-{name}.log")
    if lk["hit"]:
        rec["install_path"] = "copy"
        restore_copy(P, lk["key"])
    else:
        tot = 0.0
        for c in job["install"]:
            rc, w = run(c, P["src"], ctx["ienv"], logp)
            tot += w
            if rc:
                rec["install_full_exit"] = rc
                break
        rec["install_path"] = "full install"
        rec["install_full_s"] = tot
    # the full key of the changed tree (what the index's read set gives) vs the build's
    idx = jload(os.path.join(STORE, "install", "index", b["install"]["declared_key"] + ".json"))
    reset_keep = None
    ld = lookup_db(app, job, P, ctx, lk["key"] or ("declared-miss:" + lk["declared_key"]))
    rec["db_lookup"] = ld
    if ld["hit"]:
        rec["db_path"] = "copy"
    else:
        infos, st = svc_start(job, f"fx{name}", logp)
        try:
            rc, w, _ = run_db_steps(job, P, ctx, logp)
            rec["db_path"] = "full load"
            rec["db_full_s"], rec["db_full_exit"] = w, rc
        finally:
            svc_stop(infos)
    rec["new_install_key"] = (lk["key"] != rec["build_keys"]["install"])
    rec["new_db_key"] = (ld["key"] != rec["build_keys"]["db"])
    rec["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    reset_tree(job, P, ctx)
    jdump(out, rec)
    log(f"{app}: fixture {name}: install {rec['install_path']} (new key {rec['new_install_key']}), db {rec['db_path']} (new key {rec['new_db_key']})")


# F-1h (amendment 2): per-run runner variables that leave the key only by proof (the check's second fresh install
# runs with every one of them changed and must equal the copy)
# (amendment 3: GITHUB_ACTION* is exactly the four GITHUB_ACTION names; GITHUB_ACTIONS is a constant, kept by value)
LISTED_EXACT = ("GITHUB_RUN_ID", "GITHUB_RUN_NUMBER", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "RUNNER_TRACKING_ID",
                "GITHUB_SHA", "GITHUB_HEAD_REF", "GITHUB_BASE_REF", "INVOCATION_ID", "JOURNAL_STREAM",
                "GITHUB_ACTION", "GITHUB_ACTION_PATH", "GITHUB_ACTION_REF", "GITHUB_ACTION_REPOSITORY")
LISTED_PREFIX = ("GITHUB_REF", "GITHUB_EVENT_")
# amendment 3: every install runs with the GitHub constants a GitHub job sets (the same on every job; in the key)
GITHUB_CONSTANTS = {"GITHUB_ACTIONS": "true", "CI": "true", "RUNNER_OS": "Linux", "RUNNER_ARCH": "X64"}
# the names the varied install sets when they are not in the environment already (the prefixes' usual members)
LISTED_VARY = LISTED_EXACT + ("GITHUB_REF", "GITHUB_REF_NAME", "GITHUB_REF_TYPE", "GITHUB_REF_PROTECTED",
                              "GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH")


def listed(n):
    return n in LISTED_EXACT or n.startswith(LISTED_PREFIX)


def varied_env(env, tag):
    e = dict(env)
    for n in set(LISTED_VARY) | {k for k in env if listed(k)}:
        e[n] = f"fx-varied-{tag}-{n.lower()}"
    return e


RUN_FLAGS = ("FX_SMOKE",)   # driver flags kept through the snapshot (never passed to a job's steps)


def frozen_env():
    """Every driver invocation runs with one environment snapshot (/root/lf/env.json, taken at the first call), so
    the env part of the key does not change between invocations of this harness (OLDPWD, SHLVL...)."""
    p = os.path.join(LF, "env.json")
    snap = jload(p)
    if snap is None:
        snap = {k: v for k, v in os.environ.items() if k not in ("OLDPWD",)}
        snap["PWD"] = HERE
        jdump(p, snap)
    flags = {k: os.environ[k] for k in RUN_FLAGS if k in os.environ}
    os.environ.clear()
    os.environ.update(snap)
    globals()["FLAGS"] = flags
    os.chdir(HERE)


def main():
    frozen_env()
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    {"build": lambda: cmd_build(a[1]), "check": lambda: cmd_check(a[1]), "run": lambda: cmd_run(a[1], int(a[2])),
     "f3": lambda: cmd_run(a[1], int(a[2]), f3=True),
     "f10": lambda: cmd_run(a[1], int(a[2]), f10=True),
     "f13a": lambda: cmd_run(a[1], int(a[2]), f13="a"),
     "f13b": lambda: cmd_run(a[1], int(a[2]), f13="b"),
     "fixture": lambda: cmd_fixture(a[1], a[2])}[a[0]]()


if __name__ == "__main__":
    main()
