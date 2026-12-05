"""One job run from a clean checkout: services, checkout, install, database preparation, test step.

Each phase is wall-timed (MEASURED). The same function runs the serial arm, the engine arm and the 10 extra serial
runs of a file, so the arms differ only in the test command.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import time
import urllib.request

WORK = os.environ.get("EXAM_WORK", "/root/exam")
# variables of this agent session that a GitHub runner does not have (tools react to them: light_measure REPORT 4).
# GLOBAL_AGENT_*: this container's proxy settings for the global-agent package; a GitHub runner sets none. With them,
# onnxruntime-node's postinstall (global-agent 4.1.3) opened TLS to the proxy port and was reset, failing `npm ci`
# (ironcurtain, scan-b 2026-12-05; coordinator decision under rule 10).
AGENT_VARS = re.compile(r"^(CLAUDE|ANTHROPIC_|AI_AGENT|CLAUDECODE|CODEX_|MCP_|GLOBAL_AGENT_)")


def machine() -> dict:
    model = "?"
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
        mem = next(l.split()[1] for l in open("/proc/meminfo") if l.startswith("MemTotal"))
        mem = f"{int(mem) // 1024} MiB"
    except (OSError, StopIteration):
        mem = "?"
    boot = open("/proc/sys/kernel/random/boot_id").read().strip() if os.path.exists("/proc/sys/kernel/random/boot_id") else "?"
    return {"cpus": os.cpu_count(), "cpu_model": model, "memory": mem, "kernel": platform.release(), "boot_id": boot}


def sh(cmd: str, cwd: str, env: dict, log, timeout: float | None = None, user: str | None = None) -> tuple[int, float]:
    """Run ``cmd`` with bash -e -o pipefail (as a GitHub run step), output appended to the log file object. With
    ``user``, as that user (``runuser -m``: the job's environment is kept)."""
    log.write(f"\n$ ({cwd}){' [as ' + user + ']' if user else ''} {cmd}\n")
    log.flush()
    argv = ["bash", "-eo", "pipefail", "-c", cmd]
    if user:
        argv = ["runuser", "-m", "-u", user, "--", *argv]
    t0 = time.monotonic()
    try:
        p = subprocess.run(argv, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
        code = p.returncode
    except subprocess.TimeoutExpired:
        code = 124
        log.write(f"[exam] timeout after {timeout} s\n")
    dt = time.monotonic() - t0
    log.write(f"[exam] exit {code} in {dt:.2f} s\n")
    log.flush()
    return code, dt


# ---------------------------------------------------------------- toolchain


def node_bin(version: str | None) -> str | None:
    """Directory of a Node toolchain of the declared major (latest of that line from nodejs.org), cached in WORK."""
    if not version:
        return None
    root = os.path.join(WORK, "toolchains")
    os.makedirs(root, exist_ok=True)
    have = sorted(d for d in os.listdir(root) if d.startswith(f"node-v{version}.") and d.endswith("-linux-x64"))
    if have:
        return os.path.join(root, have[-1], "bin")
    idx = json.load(urllib.request.urlopen("https://nodejs.org/dist/index.json", timeout=60))
    v = next(e["version"] for e in idx if e["version"].startswith(f"v{version}."))
    tar = os.path.join(root, f"node-{v}-linux-x64.tar.xz")
    urllib.request.urlretrieve(f"https://nodejs.org/dist/{v}/node-{v}-linux-x64.tar.xz", tar)
    subprocess.run(["tar", "-xJf", tar, "-C", root], check=True)
    os.unlink(tar)
    return os.path.join(root, f"node-{v}-linux-x64", "bin")


def mirror(spec: dict) -> str:
    """A local bare copy of the app at the pinned commit (fetched once; every checkout is cloned from it)."""
    d = os.path.join(WORK, "mirrors", spec["repo"].replace("/", "__") + ".git")
    if not os.path.isdir(d):
        subprocess.run(["git", "init", "-q", "--bare", d], check=True)
    have = subprocess.run(["git", "-C", d, "cat-file", "-e", spec["sha"] + "^{commit}"], capture_output=True)
    if have.returncode != 0:
        # fetch "full": the whole history and the tags (a suite whose tests read tags, e.g. plur's v0.15.0);
        # otherwise the pinned commit alone, as actions/checkout's default fetch-depth 1
        depth = [] if spec.get("fetch") == "full" else ["--depth", "1"]
        tags = ["--tags"] if spec.get("fetch") == "full" else []
        subprocess.run(["git", "-C", d, "fetch", "-q", *depth, *tags, spec.get("url") or f"https://github.com/{spec['repo']}",
                        spec["sha"]], check=True)
    if spec.get("fetch") == "full" and not subprocess.run(["git", "-C", d, "for-each-ref", "refs/upstream/"],
                                                          capture_output=True, text=True).stdout:
        # every upstream branch too: a test may fetch an older release by id from origin (backenly's
        # selfhost-upgrade fetches 645679e2, which is on no ancestor of the pinned commit)
        subprocess.run(["git", "-C", d, "fetch", "-q", "--tags", spec.get("url") or f"https://github.com/{spec['repo']}",
                        "+refs/heads/*:refs/upstream/*"], check=True)
    # GitHub serves any commit by id to `git fetch origin <sha>`; a local bare repository only when told to
    subprocess.run(["git", "-C", d, "config", "uploadpack.allowAnySHA1InWant", "true"], check=True)
    # a ref, so `git clone` of the mirror carries the commit
    subprocess.run(["git", "-C", d, "update-ref", f"refs/heads/exam-{spec['sha'][:12]}", spec["sha"]], check=True)
    return d


# ---------------------------------------------------------------- services


def ensure_images(spec: dict, log) -> int:
    """Service images in the local image cache before the timed run (a GitHub runner pulls them in "Initialize
    containers"; here they are pulled once and reused, as in light_measure). Docker Hub answers 429 to anonymous
    pulls from this network at times: then the same image is pulled from mirror.gcr.io (Google's Docker Hub mirror)
    and tagged with the job's name."""
    for s in spec.get("services", []):
        img = s["image"]
        if subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode == 0:
            continue
        if subprocess.run(["docker", "pull", "-q", img], stdout=log, stderr=subprocess.STDOUT).returncode == 0:
            continue
        hub = img if "/" in img.split(":")[0] else f"library/{img}"
        alt = f"mirror.gcr.io/{hub}"
        log.write(f"[exam] docker pull {img} failed; pulling {alt}\n")
        if subprocess.run(["docker", "pull", "-q", alt], stdout=log, stderr=subprocess.STDOUT).returncode:
            return 1
        subprocess.run(["docker", "tag", alt, img], check=True)
    return 0


def stop_services(spec: dict) -> None:
    # -v: the image's anonymous volumes go with the container (postgres:16 declares one per run; 882 of them filled
    # the session's disk on 2026-12-04, 31.5 GB)
    for s in spec.get("services", []):
        subprocess.run(["docker", "rm", "-f", "-v", f"exam-{s['name']}"], capture_output=True)


def start_services(spec: dict, log) -> int:
    """Fresh containers (a fresh database each run), as the job's ``services:``; waits until each is ready."""
    stop_services(spec)
    for s in spec.get("services", []):
        cmd = ["docker", "run", "-d", "--name", f"exam-{s['name']}"]
        for k, v in (s.get("env") or {}).items():
            cmd += ["-e", f"{k}={v}"]
        for p in s.get("ports", []):
            cmd += ["-p", p]
        cmd += [*s.get("options", []), s["image"], *s.get("args", [])]
        log.write("\n$ " + shlex.join(cmd) + "\n")
        r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        if r.returncode:
            return r.returncode
    for s in spec.get("services", []):
        name = f"exam-{s['name']}"
        if s.get("kind") == "postgres":
            user = (s.get("env") or {}).get("POSTGRES_USER", "postgres")
            for _ in range(240):
                r = subprocess.run(["docker", "exec", name, "pg_isready", "-h", "127.0.0.1", "-U", user],
                                   capture_output=True)
                if r.returncode == 0:
                    break
                time.sleep(0.5)
            else:
                log.write(f"[exam] {name} not ready after 120 s\n")
                return 1
        time.sleep(float(s.get("wait_s", 0)))
    return 0


# ---------------------------------------------------------------- environment


def job_env(spec: dict, run_dir: str, checkout: str) -> dict:
    env = {k: v for k, v in os.environ.items() if not AGENT_VARS.match(k)}
    prefix = os.path.join(run_dir, "npm-global")
    tmp = os.path.join(run_dir, "runner_temp")
    for d in (prefix, tmp, os.path.join(run_dir, "cache")):
        os.makedirs(d, exist_ok=True)
    # <run>/venv/bin first: a suite whose job pip-installs into the runner's Python makes its venv there
    path = [os.path.join(run_dir, "venv", "bin"), os.path.join(prefix, "bin")]
    nb = node_bin((spec.get("toolchain") or {}).get("node"))
    if nb:
        path.append(nb)
    path.append(os.path.join(WORK, "fenvix-home", "bin"))
    gh = spec.get("github_checkout")
    if gh:
        # GitHub's runner image has a current git (a step may use options git 2.43, this container's, lacks:
        # capir's get350NextProtocol.ts calls `git --no-lazy-fetch`, git >= 2.44); built from Ubuntu's pool source
        gt = os.path.join(WORK, "toolchains", "git-2.53.0", "bin")
        if os.path.isdir(gt):
            path.insert(0, gt)
    env.update({
        "PATH": ":".join(path + [env.get("PATH", "")]),
        "CI": "true", "GITHUB_ACTIONS": "true", "GITHUB_SHA": spec["sha"], "GITHUB_WORKSPACE": checkout,
        "RUNNER_TEMP": tmp, "TMPDIR": tmp,
        "NPM_CONFIG_PREFIX": prefix,
        # cold package caches on every run (no cache restore is reproduced)
        "npm_config_cache": os.path.join(run_dir, "cache", "npm"),
        "npm_config_store_dir": os.path.join(run_dir, "cache", "pnpm-store"),
        "YARN_CACHE_FOLDER": os.path.join(run_dir, "cache", "yarn"),
        "XDG_CACHE_HOME": os.path.join(run_dir, "cache", "xdg"),
        "GIT_CONFIG_GLOBAL": os.path.join(run_dir, "gitconfig"),
        # the engine's cache starts empty on every run (same clean start as serial)
        "FENVIX_CACHE_ROOT": os.path.join(run_dir, "cache", "fenvix"),
        "FENVIX_HOME": os.path.join(WORK, "fenvix-home"),
    })
    with open(env["GIT_CONFIG_GLOBAL"], "a") as g:
        # origin is the local mirror, owned by root; a test step run as test_user reads it (git refuses a repository
        # owned by another user unless it is named here; on GitHub origin is https and the question does not arise)
        g.write(f"[safe]\n\tdirectory = {os.path.join(WORK, 'mirrors', spec['repo'].replace('/', '__') + '.git')}\n")
    # the job's declared services (work order 20261204-backenly-reds, Amendment 1): the engine runs such a job on the
    # real clock and real timers, with no cache (node/src/session.js); without it, its guard makes a run that talks to
    # a service "not proven: undeclared service". The suite spec's `services:` is the exam's services.sh.
    if spec.get("services"):
        env["FENVIX_JOB_SERVICES"] = str(len(spec["services"]))
    if gh:
        # the variables of a push run (actions/checkout on GitHub; coordinator decision 2026-12-04 on capir)
        ref = gh.get("ref", "refs/heads/main")
        owner = spec["repo"].split("/")[0]
        env.update({"GITHUB_REPOSITORY": spec["repo"], "GITHUB_REPOSITORY_OWNER": owner, "GITHUB_REF": ref,
                    "GITHUB_REF_NAME": ref.rsplit("/", 1)[-1], "GITHUB_REF_TYPE": "branch", "GITHUB_EVENT_NAME": "push",
                    "GITHUB_SERVER_URL": "https://github.com", "GITHUB_WORKFLOW": gh.get("workflow", "CI")})
    env["GITHUB_ENV"] = os.path.join(tmp, "github_env")  # written by steps, not read back (as light_measure)
    env["GITHUB_PATH"] = os.path.join(tmp, "github_path")
    # a spec value may name the run's temp directory as $RUNNER_TEMP
    env.update({k: str(v).replace("$RUNNER_TEMP", tmp) for k, v in (spec.get("env") or {}).items()})
    return env


def _step(s) -> dict:
    return {"run": s} if isinstance(s, str) else s


# ---------------------------------------------------------------- the run


def hand_to_test_user(spec: dict, run_dir: str, env: dict, log) -> str | None:
    """``test_user`` in a spec: GitHub's runner runs jobs as a user that is not root (``runner``); some suites refuse
    root (initdb). The test step then runs as that user: the run directory (checkout, caches, engine output) and the
    directory of the report become its own, and HOME is a directory of the run. Not timed (outside every phase)."""
    user = spec.get("test_user")
    if not user:
        return None
    home = os.path.join(run_dir, "home")
    os.makedirs(home, exist_ok=True)
    env["HOME"] = home
    t0 = time.monotonic()
    subprocess.run(["chown", "-R", f"{user}:{user}", run_dir], check=True)
    shutil.chown(os.path.dirname(run_dir.rstrip("/")), user, user)
    log.write(f"\n[exam] run directory handed to {user} for the test step ({time.monotonic() - t0:.1f} s, not timed)\n")
    return user


def run_job(spec: dict, run_dir: str, test_cmd: str, *, keep_checkout: bool = False, timeout: float = 5400) -> dict:
    """Clean checkout, services, install, prepare, test. ``test_cmd`` is final (placeholders already filled), run in
    the suite's workdir. Returns phases (s, MEASURED wall), exit codes and paths."""
    if os.path.exists(run_dir):
        shutil.rmtree(run_dir)
    os.makedirs(run_dir)
    checkout = os.path.join(run_dir, "src")
    log = open(os.path.join(run_dir, "job.log"), "w")
    rec = {"machine": machine(), "run_dir": run_dir, "checkout": checkout, "phases": {}, "steps": [], "test_exit": None, "failed_at": None,
           "test_cmd": test_cmd}
    m = mirror(spec)
    if ensure_images(spec, log):
        rec["failed_at"] = "setup: service image pull"
        return _end(rec, log)
    t0 = time.monotonic()
    code = subprocess.run(["git", "clone", "-q", "--no-checkout", m, checkout], stdout=log, stderr=subprocess.STDOUT).returncode
    if not code and spec.get("fetch") == "full":
        # from origin (the mirror) with its refspec: naming the mirror's path asks for its HEAD, which a bare mirror of
        # fetched refs does not have ("couldn't find remote ref HEAD")
        code = subprocess.run(["git", "-C", checkout, "fetch", "-q", "--tags", "origin"], stdout=log,
                              stderr=subprocess.STDOUT).returncode
    code = code or subprocess.run(["git", "-C", checkout, "checkout", "-q", spec["sha"]], stdout=log,
                                  stderr=subprocess.STDOUT).returncode
    gh = spec.get("github_checkout")
    if not code and gh:
        # as actions/checkout leaves it on a push run: the branch at the sha, origin = the GitHub URL (not timed:
        # local bookkeeping, no network)
        branch = gh.get("ref", "refs/heads/main").rsplit("/", 1)[-1]
        code = subprocess.run(["git", "-C", checkout, "checkout", "-q", "-B", branch, spec["sha"]], stdout=log,
                              stderr=subprocess.STDOUT).returncode
        code = code or subprocess.run(["git", "-C", checkout, "remote", "set-url", "origin",
                                       f"https://github.com/{spec['repo']}.git"], stdout=log, stderr=subprocess.STDOUT).returncode
    rec["phases"]["checkout"] = time.monotonic() - t0
    if code:
        rec["failed_at"] = "checkout"
        return _end(rec, log)
    t0 = time.monotonic()
    env = job_env(spec, run_dir, checkout)
    code = start_services(spec, log)
    rec["phases"]["setup"] = time.monotonic() - t0
    if code:
        rec["failed_at"] = "setup"
        return _end(rec, log, spec)
    for phase, key in (("install", "install"), ("db_prepare", "prepare")):
        total = 0.0
        for s in spec.get(key, []):
            s = _step(s)
            cwd = os.path.join(checkout, s.get("cwd", ""))
            c, dt = sh(s["run"], cwd, env, log, timeout)
            total += dt
            rec["steps"].append({"phase": phase, "run": s["run"], "cwd": s.get("cwd", ""), "exit": c, "s": dt})
            if c and s.get("nonfatal"):
                # a step whose failure is the app's own today and runs no test (coordinator decision 2026-12-04 on
                # codex-multi-auth's `npm run audit:ci`): recorded, not fatal, in every serial and engine run alike
                rec.setdefault("nonfatal_failed", []).append({"run": s["run"], "exit": c, "why": s["nonfatal"]})
                log.write(f"[exam] non-fatal step failed (exit {c}), recorded and continued: {s['nonfatal']}\n")
                continue
            if c:
                rec["phases"][phase] = total
                rec["failed_at"] = f"{phase}: {s['run'][:200]}"
                return _end(rec, log, spec)
        rec["phases"][phase] = total
    user = hand_to_test_user(spec, run_dir, env, log)
    code, dt = sh(test_cmd, os.path.join(checkout, spec.get("workdir", "")), env, log, timeout, user)
    rec["phases"]["test"] = dt
    rec["test_exit"] = code
    return _end(rec, log, spec, keep_checkout)


def _end(rec, log, spec=None, keep_checkout=False):
    rec["wall"] = sum(rec["phases"].values())
    log.close()
    if spec:
        stop_services(spec)
    if not keep_checkout and os.path.isdir(rec["checkout"]):
        shutil.rmtree(rec["checkout"], ignore_errors=True)
        rec["checkout_removed"] = True
    return rec


def rerun_file(spec: dict, checkout: str, run_dir: str, test_cmd: str, env_dir: str) -> dict:
    """One extra serial run of one file on a kept, installed checkout: fresh services, the database steps of prepare
    (``db: true``) again, then ``test_cmd`` (already restricted to the file)."""
    os.makedirs(run_dir, exist_ok=True)
    log = open(os.path.join(run_dir, "job.log"), "w")
    env = job_env(spec, env_dir, checkout)
    rec = {"run_dir": run_dir, "machine": machine(), "test_exit": None, "failed_at": None}
    if start_services(spec, log):
        rec["failed_at"] = "setup"
    else:
        for s in map(_step, spec.get("prepare", [])):
            if s.get("db"):
                c, _ = sh(s["run"], os.path.join(checkout, s.get("cwd", "")), env, log)
                if c:
                    rec["failed_at"] = "db_prepare"
                    break
        if not rec["failed_at"]:
            user = hand_to_test_user(spec, run_dir, env, log)
            rec["test_exit"], rec["test_s"] = sh(test_cmd, os.path.join(checkout, spec.get("workdir", "")), env, log,
                                                 user=user)
    log.close()
    stop_services(spec)
    return rec
