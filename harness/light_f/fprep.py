#!/usr/bin/env python3
"""light_f F-9 (card amendment 4): prototype of speed step 2, as a measurement.

The prepare commands that read only repository files are traced like the install. An eligible step (no network, no
external service, every write restorable at the same path) joins the install copy: its writes go into the copy and
its read set, commands and env reads into the key, under F-1, F-1f and F-1i. Any other prepare step stays a full
run, in the job's order.

Usage:
  fprep.py trace APP          trace every non-database prepare step on a restored install; eligibility per step
  fprep.py build APP          fresh install + eligible steps (#1, the copy), #2 with the listed variables changed,
                              #3 with the same environment; restore; verdict (F-1, F-1f, F-1i)
  fprep.py run APP K          the job with the combined copy (writes runs/APP/prep-K.json)
  fprep.py fixture APP        one byte in a file only an eligible prepare step reads
"""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fcopy as F  # noqa: E402
from fcopy import M, LF, STORE, jdump, jload, log, canon, run  # noqa: E402

# FX_WHATIF=telemetry (information only, never a verdict the job uses): steps whose only blocker is telemetry (Prisma's
# checkpoint GET; turbo's 2 connects, which vanish with TURBO_TELEMETRY_DISABLED=1, MEASURED) are treated as
# eligible, to measure what the copy would give and whether it would be equal
WHATIF = os.environ.get("FX_WHATIF") == "telemetry"
PSTORE = os.path.join(STORE, "prep-whatif" if WHATIF else "prep")
SUFFIX = "-whatif" if WHATIF else ""
EXTERNAL_PROGS = ("docker", "sudo", "apt-get", "apt", "dpkg", "curl", "wget")


def steps(job):
    """Non-database prepare steps: (index in prepare, command, cwd)."""
    out = []
    for i, s in enumerate(job.get("prepare", [])):
        if isinstance(s, dict) and s.get("service_step"):
            continue
        out.append((i, s["run"] if isinstance(s, dict) else s, s.get("cwd", "") if isinstance(s, dict) else ""))
    return out


def classify_writes(writes, P, ctx):
    cats, home_roots, bad = {}, set(), []
    rt = os.path.join(P["base"], "runner_temp")
    for w in writes:
        if w.startswith(P["src"] + "/") or w == P["src"]:
            c = "repo tree"
        elif w.startswith(P["npm"]):
            c = "npm prefix"
        elif w.startswith(ctx["cache_dir"]):
            c = "package cache (emptied at job start, never copied)"
        elif w.startswith(("/tmp/", "/dev/", "/proc/")) or w.startswith(os.path.join(LF, "trace")):
            c = "temporary"
        elif w.startswith(("/root/.cache/", "/root/.config/", "/root/.local/share/")):
            parts = w.split("/")
            if len(parts) >= 4:
                home_roots.add("/".join(parts[:4]))
            c = "HOME (restorable at the same path)"
        elif w.startswith(rt):
            c = "runner temp (restorable at the same path)"
        else:
            c = "outside what the copy restores"
            bad.append(w)
        cats[c] = cats.get(c, 0) + 1
    return cats, sorted(home_roots), bad


def cmd_trace(app):
    F.frozen_env()
    job, P, ctx = F.ctx_of(app)
    F.reset_tree(job, P, ctx)
    lk = F.lookup_install(job, P, ctx)
    if not lk["hit"]:
        raise RuntimeError("no install copy: " + lk["why"])
    F.restore_copy(P, lk["key"])
    res = {"app": app, "machine": F.machine.record(), "commit": M.commit_sha(), "install_key": lk["key"], "steps": []}
    port = F.proxy_port()
    for i, c, cwd in steps(job):
        tdir = os.path.join(LF, "trace", app, f"prep-{i}")
        rc, wall, t = F.traced([c], P["src"], ctx["env"], tdir, os.path.join(LF, "logs", app, f"prep-trace-{i}.log"), {0: cwd})
        s = F.ftrace.summarize(t)
        nv = F.net_view(s, port)
        docker_sock = [x for x in s["connects"] if x["addr"] and "docker.sock" in x["addr"]]
        ext = sorted({p for p in s["programs"] if os.path.basename(p) in EXTERNAL_PROGS})
        cats, roots, bad = classify_writes(t["writes"], P, ctx)
        reads = {}
        for p, kind in t["reads"].items():
            if p.startswith(P["src"] + "/"):
                rel = os.path.relpath(p, P["src"])
                if "node_modules" not in rel.split("/") and not rel.startswith(".git/"):
                    reads[rel] = kind
        non_node = sorted({p for p in s["programs"] if os.path.basename(p) not in ("node", "bash", "sh", "dirname", "uname", "sed")
                           and "node_modules/.bin" not in p and not p.endswith("/npx") and not p.endswith("/pnpm")})
        reasons = []
        if rc:
            reasons.append(f"exit {rc}")
        if nv["requests"] or nv["outbound_connects"]:
            reasons.append("reaches the network (%d requests, %d outbound connects)" % (nv["requests"], nv["outbound_connects"]))
        if docker_sock or ext:
            reasons.append("uses an external service or system tool (%s)" % ", ".join(ext + (["docker.sock"] if docker_sock else [])))
        if bad:
            reasons.append("writes outside what the copy restores (%s)" % ", ".join(bad[:3]))
        res["steps"].append({"index": i, "cmd": c, "cwd": cwd, "exit": rc, "wall_traced_s": wall, "programs": s["programs"],
                             "non_node_programs": non_node, "env_names": s["env_names"], "n_enum": len(s["enum_procs"]),
                             "net": nv, "write_categories": cats, "home_roots": roots, "unrestorable": bad[:50],
                             "reads": reads, "eligible": not reasons, "why_not": reasons})
        log(f"{app}: prepare step {i}: eligible {not reasons} {reasons}")
    F.reset_tree(job, P, ctx)
    jdump(os.path.join(HERE, "runs", app, "prep-trace.json"), res)


# ---------------------------------------------------------------- the combined copy

def eligible(app):
    tr = jload(os.path.join(HERE, "runs", app, "prep-trace.json"))
    # an eligible step runs in the copy only if every step before it in the prepare order is eligible too or is a
    # database step: a non-eligible step's outputs could be read by a later step
    out = []
    for s in tr["steps"]:
        ok = s["eligible"]
        if WHATIF and not ok and len(s["why_not"]) == 1 and s["why_not"][0].startswith("reaches the network"):
            urls = [r["url"] for r in s["net"]["other_requests"]]
            prisma_only = urls and all("checkpoint.prisma.io" in u for u in urls) and s["net"]["outbound_connects"] == len(urls)
            turbo_only = not urls and any(os.path.basename(p) == "turbo" for p in s["programs"])
            ok = bool(prisma_only or turbo_only)
        if not ok:
            break
        out.append(s)
    return tr, out


def home_roots(app):
    tr, el = eligible(app)
    return sorted(set(F.HOME_STATE) | {r for s in el for r in s["home_roots"]})


def set_home(app):
    """The HOME roots the combined copy holds (and every job clears at its start, F-1d)."""
    F.HOME_STATE = tuple(home_roots(app))


def prep_key(app, job, P, ctx, inst_key):
    tr, el = eligible(app)
    inst_idx = None
    env_names = set()
    files = {}
    for s in el:
        env_names |= set(s["env_names"])
        for rel, kind in s["reads"].items():
            files[rel] = F.file_state(P["src"], rel, kind)
        if s["non_node_programs"]:
            # a non-Node program's env reads are not traced: every env value is in the key (minus the F-1h names,
            # which the check's varied install proves or puts back)
            env_names |= {n for n in ctx["ienv"]}
    env = {n: ctx["ienv"].get(n, "<unset>") for n in sorted(env_names) if not F.listed(n)}
    inp = {"install_key": inst_key, "steps": [(s["cmd"], s["cwd"]) for s in el], "files": files, "env": env,
           "tools": F.tool_versions(job, ctx), "home_roots": home_roots(app)}
    return canon(inp), inp


def run_eligible(app, job, P, env, logp):
    tr, el = eligible(app)
    tot = 0.0
    for s in el:
        rc, w = run(s["cmd"], os.path.join(P["src"], s["cwd"]), env, logp)
        tot += w
        if rc:
            raise RuntimeError(f"prepare step failed: {s['cmd'][:80]}")
    return tot


def fresh_full(app, job, P, ctx, tag, env_install, env_prep):
    """Clean tree, cold caches, the install and the eligible prepare steps."""
    F.reset_tree(job, P, ctx)
    pre = F.tree_manifest(P)
    logp = os.path.join(LF, "logs", app, f"prep-fresh-{tag}.log")
    ti = 0.0
    for c in job["install"]:
        rc, w = run(c, P["src"], env_install, logp)
        ti += w
        if rc:
            raise RuntimeError("install failed")
    tp = run_eligible(app, job, P, env_prep, logp)
    return {"pre": pre, "post": F.tree_manifest(P), "install_s": ti, "prep_s": tp}


def cmd_build(app):
    F.frozen_env()
    set_home(app)
    job, P, ctx = F.ctx_of(app)
    tr, el = eligible(app)
    out = os.path.join(HERE, "runs", app, f"prep-check{SUFFIX}.json")
    res = {"app": app, "machine": F.machine.record(), "commit": M.commit_sha(), "eligible_steps": [s["cmd"] for s in el],
           "home_roots": list(F.HOME_STATE), "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    F.reset_tree(job, P, ctx)
    lk = F.lookup_install(job, P, ctx)
    k, kin = prep_key(app, job, P, ctx, lk["key"])
    log(f"{app}: F-9 fresh #1 (install + {len(el)} prepare steps)")
    f1 = fresh_full(app, job, P, ctx, "1", ctx["ienv"], ctx["env"])
    d = os.path.join(PSTORE, k)
    if os.path.isdir(d):
        shutil.rmtree(d)
    res["copy"] = F.make_copy(P, f1["pre"], f1["post"], d)
    jdump(os.path.join(d, "key_inputs.json"), kin)
    log(f"{app}: F-9 fresh #2 (listed variables changed)")
    f2 = fresh_full(app, job, P, ctx, "2", F.varied_env(ctx["ienv"], "B"), F.varied_env(ctx["env"], "B"))
    log(f"{app}: F-9 fresh #3 (same environment)")
    f3 = fresh_full(app, job, P, ctx, "3", ctx["ienv"], ctx["env"])
    F.reset_tree(job, P, ctx)
    t0 = time.monotonic()
    restore_s = restore(P, k)
    mr = F.tree_manifest(P)
    res.update({"key": k, "fresh_s": [(f["install_s"], f["prep_s"]) for f in (f1, f2, f3)], "restore_s": restore_s,
                "restored_vs_fresh1": F.diff_manifests(mr, f1["post"]), "fresh1_vs_fresh3": F.diff_manifests(f1["post"], f3["post"]),
                "fresh1_vs_fresh2": F.diff_manifests(f1["post"], f2["post"])})
    noise = {x["path"] for x in res["fresh1_vs_fresh3"]["first"]}
    why = []
    in_tree = sorted(p for p in noise if not p.startswith("home:"))
    if in_tree:
        why.append("two fresh runs differ inside the tree (%s)" % ", ".join(in_tree[:6]))
    if res["restored_vs_fresh1"]["n"]:
        why.append("the restored copy differs from its source")
    d2 = {x["path"] for x in res["fresh1_vs_fresh2"]["first"]}
    proof = d2 <= noise and res["fresh1_vs_fresh2"]["n"] == len(d2)
    res["f1h_proof"] = {"passed": proof, "outside_noise": sorted(d2 - noise)[:20]}
    if not proof:
        why.append("F-1h proof failed: listed variables would stay in the key")
    res["noise_paths"] = sorted(noise)[:50]
    res["verdict"] = {"copy": not why, "why": "; ".join(why)}
    jdump(os.path.join(PSTORE, "verdict", k + ".json"), res["verdict"])
    F.reset_tree(job, P, ctx)
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jdump(out, res)
    log(f"{app}: F-9 verdict {res['verdict']} restore {restore_s:.2f}")


def restore(P, key):
    d = os.path.join(PSTORE, key)
    t0 = time.monotonic()
    for root, n in ((P["src"], "src"), (P["npm"], "npm"), ("/", "home")):
        tp = os.path.join(d, n + ".tar")
        if os.path.exists(tp):
            subprocess.run(["tar", "--numeric-owner", "-xpf", tp, "-C", root], check=True)
    return time.monotonic() - t0


def lookup(app, job, P, ctx):
    t0 = time.monotonic()
    lk = F.lookup_install(job, P, ctx)
    if not lk["hit"]:
        return {"hit": False, "why": "install: " + lk["why"], "key": None, "key_s": time.monotonic() - t0}
    k, _ = prep_key(app, job, P, ctx, lk["key"])
    v = jload(os.path.join(PSTORE, "verdict", k + ".json"))
    hit = bool(v and v.get("copy")) and os.path.exists(os.path.join(PSTORE, k, "copy.tar"))
    why = "" if hit else ("no copy for the key" if not v else "verdict: " + v.get("why", ""))
    return {"hit": hit, "why": why, "key": k, "key_s": time.monotonic() - t0}


def cmd_run(app, k):
    F.frozen_env()
    set_home(app)
    job, P, ctx = F.ctx_of(app)
    tr, el = eligible(app)
    out = os.path.join(HERE, "runs", app, f"prep-{k}.json")
    rec = {"app": app, "k": k, "machine": F.machine.record(), "commit": M.commit_sha(),
           "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    F.reset_tree(job, P, ctx)
    ph = {}
    logp = os.path.join(LF, "logs", app, f"prep-{k}.log")
    lk = lookup(app, job, P, ctx)
    rec["lookup"] = lk
    ph["key_s"] = lk["key_s"]
    done = set()
    if lk["hit"]:
        ph["restore_s"] = restore(P, lk["key"])
        done = {s["index"] for s in el}
    else:
        tot = 0.0
        for c in job["install"]:
            rc, w = run(c, P["src"], ctx["ienv"], logp)
            tot += w
        ph["install_full_s"] = tot
    ld = F.lookup_db(app, job, P, ctx, F.lookup_install(job, P, ctx)["key"])
    rec["db_lookup"] = ld
    if ld["hit"]:
        jobdir = os.path.join(LF, "jobs", app, f"prep-{k}")
        os.makedirs(jobdir, exist_ok=True)
        pgd, rs = F.restore_db(ld["key"], jobdir)
        infos, st = F.svc_start(job, f"prep{k}", logp, pgdata=pgd)
        ph["db_restore_s"], ph["database_load"] = rs, ld["key_s"] + rs
    else:
        infos, st = F.svc_start(job, f"prep{k}", logp)
        rc, w, _ = F.run_db_steps(job, P, ctx, logp)
        ph["database_load"] = ld["key_s"] + w
    ph["svc_start_s"] = st
    try:
        rest = [s for s in job.get("prepare", []) if not (isinstance(s, dict) and s.get("service_step"))]
        rest = [s for i, s in enumerate(job["prepare"]) if not (isinstance(s, dict) and s.get("service_step")) and i not in done]
        w0, psteps, bad = M.run_steps(rest, P["src"], ctx["env"], logp)
        if bad:
            raise RuntimeError("prepare failed: " + bad["cmd"][:200])
        ph["prepare_rest_s"], rec["prepare_steps_run"] = w0, psteps
        ph["prepare_skipped"] = sorted(done)
        ctx["postgres"] = {"mode": job.get("postgres_mode"), "version": job.get("pg_version"), "services": infos}
        t = M.test_command_run(job, ctx, "prep", k, 5400, os.path.join(LF, "logs", app), tag="prep")
    finally:
        F.svc_stop(infos)
    rec["phases"] = ph
    rec["test"] = {x: t[x] for x in ("cmd", "exit", "timed_out", "test_wall_s", "phases") if x in t}
    rec["tests"] = t.get("tests", {})
    rec["counts"] = {s: sum(1 for v in rec["tests"].values() if v == s) for s in ("passed", "failed", "skipped", "error")}
    rec["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jdump(out, rec)
    log(f"{app}: prep-{k}: {ph} tests {rec['counts']} wall {t['test_wall_s']:.1f}")


def cmd_fixture(app):
    """One byte in a file that only an eligible prepare step reads (in its traced read set, not the install's)."""
    F.frozen_env()
    set_home(app)
    job, P, ctx = F.ctx_of(app)
    tr, el = eligible(app)
    F.reset_tree(job, P, ctx)
    idx = jload(os.path.join(STORE, "install", "index", F.declared_key(job, P, ctx) + ".json"))
    inst_reads = set(idx["readset"]) | set(F.declared_files(P))
    cands = sorted({rel for s in el for rel, kind in s["reads"].items() if kind == "ok" and rel not in inst_reads
                    and os.path.isfile(os.path.join(P["src"], rel)) and not os.path.islink(os.path.join(P["src"], rel))
                    and subprocess.run(["git", "-C", P["src"], "ls-files", "--error-unmatch", rel], capture_output=True).returncode == 0})
    rec = {"app": app, "machine": F.machine.record(), "commit": M.commit_sha(), "candidates": len(cands)}
    before = lookup(app, job, P, ctx)
    rec["key_before"] = before["key"]
    if not cands:
        rec["result"] = "no tracked file is read only by an eligible prepare step"
    else:
        f = next((c for c in cands if c.endswith((".ts", ".prisma", ".json", ".js"))), cands[0])
        p = os.path.join(P["src"], f)
        b = bytearray(open(p, "rb").read())
        # one byte: the last byte becomes a space when it is a newline, else a newline is not added: flip the last
        # letter's case
        if b[-1:] == b"\n":
            b[-1] = ord(" ")
        else:
            j = max(i for i, c in enumerate(b) if 65 <= c <= 90 or 97 <= c <= 122)
            b[j] ^= 0x20
        open(p, "wb").write(bytes(b))
        rec["changed"] = f
        rec["diff"] = subprocess.run(["git", "-C", P["src"], "diff", "--stat"], capture_output=True, text=True).stdout.strip()
        after = lookup(app, job, P, ctx)
        rec["lookup_after"] = after
        rec["new_key"] = after["key"] != before["key"]
        # the path taken: no hit -> the install from its own copy (unchanged) and the prepare steps as a full run
        logp = os.path.join(LF, "logs", app, "prep-fixture.log")
        if not after["hit"]:
            li = F.lookup_install(job, P, ctx)
            if li["hit"]:
                F.restore_copy(P, li["key"])
                rec["install_path"] = "install copy"
            else:
                for c in job["install"]:
                    run(c, P["src"], ctx["ienv"], logp)
                rec["install_path"] = "full install"
            rec["prepare_full_s"] = run_eligible(app, job, P, ctx["env"], logp)
            rec["prepare_path"] = "full run"
        else:
            rec["prepare_path"] = "copy (WRONG)"
    F.reset_tree(job, P, ctx)
    jdump(os.path.join(HERE, "runs", app, "prep-fixture.json"), rec)
    log(f"{app}: F-9 fixture: {rec.get('changed')} new key {rec.get('new_key')} -> {rec.get('prepare_path')}")


if __name__ == "__main__":
    a = sys.argv[1:]
    {"trace": lambda: cmd_trace(a[1]), "build": lambda: cmd_build(a[1]), "run": lambda: cmd_run(a[1], int(a[2])),
     "fixture": lambda: cmd_fixture(a[1])}[a[0]]()
