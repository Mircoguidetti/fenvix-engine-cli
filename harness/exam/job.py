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
# git configuration given through the environment (this session: GIT_CONFIG_COUNT/KEY_n/VALUE_n with
# url.https://github.com/.insteadOf rewrites, which turned a test's ssh origin into https; ironcurtain, scan-b
# 2026-12-05, coordinator decision under rule 10). A GitHub runner sets none; the job's own GIT_CONFIG_GLOBAL is set
# after this filter.
GIT_CONFIG_VARS = re.compile(r"^GIT_CONFIG")
# GitHub's runner layout (coordinator 2026-12-05 03:50, rule 10): HOME is /home/runner (with `work`), RUNNER_TEMP and
# TMPDIR are /home/runner/work/_temp. Recreated empty at the start of every run (per-run isolation); the run's own
# directory keeps the log, the record and the checkout. One run at a time on a machine: two runs at once would share
# this directory (the exam runs one suite at a time; nothing else may run a job meanwhile).
RUNNER_HOME = os.environ.get("EXAM_RUNNER_HOME", "/home/runner")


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


GROUP_GRACE_S = 10  # CR-5: SIGTERM to a timed-out step's group, then SIGKILL after this many seconds


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _kill_group(pgid: int, log) -> None:
    """CR-5: the whole process group of a timed-out step: SIGTERM, up to GROUP_GRACE_S for it to go, then SIGKILL."""
    import signal
    for sig, wait in ((signal.SIGTERM, GROUP_GRACE_S), (signal.SIGKILL, 5)):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            return
        end = time.monotonic() + wait
        while time.monotonic() < end and _group_alive(pgid):
            time.sleep(0.2)
        if not _group_alive(pgid):
            log.write(f"[exam] the step's process group {pgid} is gone after {sig.name}\n")
            return
    log.write(f"[exam] the step's process group {pgid} still has a process after SIGKILL\n")


def sh(cmd: str, cwd: str, env: dict, log, timeout: float | None = None, user: str | None = None,
       info: dict | None = None) -> tuple[int, float]:
    """Run ``cmd`` with bash -e -o pipefail (as a GitHub run step), output appended to the log file object. With
    ``user``, as that user (``runuser -m``: the job's environment is kept). CR-5: the step runs in a session (process
    group) of its own; on timeout the whole group is stopped (SIGTERM, then SIGKILL), as the runner stops a job, and
    ``info["killed_group"]`` is set. Before, only bash was killed and the step's children went on as orphans."""
    log.write(f"\n$ ({cwd}){' [as ' + user + ']' if user else ''} {cmd}\n")
    log.flush()
    argv = ["bash", "-eo", "pipefail", "-c", cmd]
    if user:
        argv = ["runuser", "-m", "-u", user, "--", *argv]
    t0 = time.monotonic()
    p = subprocess.Popen(argv, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        code = p.wait(timeout=timeout)
        # a step whose shell ended may leave children in its group (a daemon it started): left as GitHub leaves
        # them until the job ends; only a timed-out step is stopped here
    except subprocess.TimeoutExpired:
        code = 124
        log.write(f"[exam] timeout after {timeout} s\n")
        _kill_group(p.pid, log)
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        if info is not None:
            info["killed_group"] = True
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


def searchable(d: str, user: str | None) -> bool:
    """Whether ``user`` (root when None) can search every directory on the way to ``d`` (as the kernel checks a PATH
    lookup: x permission on each component)."""
    if not user or not os.path.isabs(d):
        return True
    import grp
    import pwd
    try:
        pw = pwd.getpwnam(user)
    except KeyError:
        return True
    if pw.pw_uid == 0:
        return True
    gids = {pw.pw_gid} | {g.gr_gid for g in grp.getgrall() if user in g.gr_mem}
    cur = "/"
    for part in [p for p in d.split("/") if p]:
        cur = os.path.join(cur, part)
        try:
            st = os.stat(cur)
        except OSError:
            return True  # a PATH entry that does not exist is skipped by a lookup, as on any machine
        mode = st.st_mode
        if st.st_uid == pw.pw_uid:
            ok = mode & 0o100
        elif st.st_gid in gids:
            ok = mode & 0o010
        else:
            ok = mode & 0o001
        if not ok:
            return False
    return True


# The harness removes the runner home only when it made it: a home without this marker (another tool's checkouts:
# 6.4 GB of scan apps on scan-b's machine, 2026-12-05) stops the run instead.
RUNNER_HOME_MARKER = ".fenvix-exam-home"


class RunnerHomeNotOurs(RuntimeError):
    pass


def fresh_runner_home() -> tuple[str, str]:
    """GitHub's layout, empty: HOME (with ``work``) and the temp directory ``work/_temp``. An existing home is removed
    only if it carries the marker the harness writes; otherwise RunnerHomeNotOurs names the path and nothing is
    touched (an empty directory is taken as is)."""
    home = RUNNER_HOME
    if os.path.lexists(home):
        if os.path.islink(home) or not os.path.isdir(home):
            raise RunnerHomeNotOurs(f"{home} is not a directory the exam made: move it aside, then run again")
        if os.listdir(home) and not os.path.isfile(os.path.join(home, RUNNER_HOME_MARKER)):
            raise RunnerHomeNotOurs(f"{home} exists without the exam's marker {RUNNER_HOME_MARKER}: it was not made by "
                                    "the exam harness and is left untouched; move it aside, then run again")
        shutil.rmtree(home)
    tmp = os.path.join(home, "work", "_temp")
    os.makedirs(tmp)
    with open(os.path.join(home, RUNNER_HOME_MARKER), "w") as f:
        f.write("made by harness/exam/job.py: removed and recreated at every run\n")
    return home, tmp


def job_env(spec: dict, run_dir: str, checkout: str) -> dict:
    env = {k: v for k, v in os.environ.items() if not AGENT_VARS.match(k) and not GIT_CONFIG_VARS.match(k)}
    # the session's PATH entries the test user cannot search (this session's rm-guard directory under /root/.claude:
    # a spawn of a command that is not found elsewhere failed EACCES there instead of ENOENT; ironcurtain, scan-b). A
    # runner has none
    user = spec.get("test_user")
    env["PATH"] = ":".join(d for d in env.get("PATH", "").split(":") if d and searchable(d, user))
    prefix = os.path.join(run_dir, "npm-global")
    home, tmp = fresh_runner_home()
    for d in (prefix, os.path.join(run_dir, "cache")):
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
        "HOME": home, "RUNNER_TEMP": tmp, "TMPDIR": tmp,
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


# The package manager a workflow's test step runs the test command through (coordinator 2026-12-05 03:50, rule 10): it
# puts node_modules/.bin (of the package and the directories above it) on PATH, so a test that spawns a dependency's
# command by name finds it (ironcurtain: `mcp-server-filesystem`). Both arms and the extra serial runs of a file run
# their test command through the same launcher, so they still differ only in the command.
#   npm   `npm test` / `npm run <x>` / `npx <bin>`: `npm exec -c 'unset npm_config_call; <cmd>'` (npm's run-script PATH,
#         no package install). `-c` sets npm's `call` config, which npm exports as `npm_config_call`: a nested
#         `npx -y <pkg>` of the app then failed EUSAGE (ironcurtain on 2140fe86, scan-b a461e431b: 27 reds), so the
#         command runs without it. The positional form `npm exec -- <bin> <args>` (GitHub's `npx vitest run`) cannot run
#         the engine arm: a command that is not a bin of the project (`fenvix-run`) is fetched from the registry by
#         that name, and a path (`node_modules/.bin/vitest`) is read as a package directory (MEASURED); with `call`
#         unset the command's environment equals the positional form's but for npm_lifecycle_script and a repeated
#         first PATH entry (MEASURED, env diff), in both arms alike.
#   pnpm  `pnpm <script>` / `pnpm exec <bin>`: `pnpm exec bash -eo pipefail -c <cmd>` (pnpm exports no call config:
#         a nested npm/npx/pnpm in the command works, tested)
LAUNCHERS = {
    "npm": lambda c: f"npm exec -c {shlex.quote('unset npm_config_call; ' + c)}",
    "pnpm": lambda c: f"pnpm exec bash -eo pipefail -c {shlex.quote(c)}",
}


def launch(spec: dict, cmd: str) -> str:
    """The test command as the workflow's step runs it (``serial.launcher`` of the spec), or as is."""
    name = (spec.get("serial") or {}).get("launcher")
    if not name:
        return cmd
    if name not in LAUNCHERS:
        raise ValueError(f"unknown launcher {name!r} (one of {sorted(LAUNCHERS)})")
    return LAUNCHERS[name](cmd)


def _step(s) -> dict:
    return {"run": s} if isinstance(s, str) else s


# ---------------------------------------------------------------- the run


def hand_to_test_user(spec: dict, run_dir: str, env: dict, log) -> str | None:
    """``test_user`` in a spec: GitHub's runner runs jobs as a user that is not root (``runner``); some suites refuse
    root (initdb). The test step then runs as that user: the run directory (checkout, caches, engine output) and the
    directory of the report become its own, and so does HOME (``RUNNER_HOME``, GitHub's /home/runner, set by
    ``job_env``). Not timed (outside every phase)."""
    user = spec.get("test_user")
    if not user:
        return None
    t0 = time.monotonic()
    targets = [run_dir]
    # HOME is handed over only when it is the runner home job_env made, never whatever HOME the caller's environment
    # holds (a chown -R of /root gave the test user root's files once, in a unit test of this change, 2026-12-05)
    home = os.path.realpath(RUNNER_HOME)
    if env.get("HOME") == RUNNER_HOME and home not in ("/", "/root", os.path.realpath(os.path.expanduser("~root"))):
        targets.append(RUNNER_HOME)
    subprocess.run(["chown", "-R", f"{user}:{user}", *targets], check=True)
    shutil.chown(os.path.dirname(run_dir.rstrip("/")), user, user)
    log.write(f"\n[exam] run directory handed to {user} for the test step ({time.monotonic() - t0:.1f} s, not timed)\n")
    return user


GITHUB_DEFAULT_MINUTES = 360  # GitHub's limit for a job that sets no timeout-minutes


def job_limit(spec: dict, checkout: str) -> tuple[float, str]:
    """CR-1 (new-brain main-eng-review-detjs-cold-run-limit-20261206): the exam's limit is the customer's job limit,
    read from the app's workflow at the pinned commit: the test step's ``timeout-minutes``, else the test job's, else
    GitHub's default of 360 minutes. Returns (seconds, source). The job is the first word of ``spec["job"]`` (or
    ``spec["job_id"]``); the test step is the job's step whose ``run`` is ``spec["test_step"]`` (default: the suite's
    serial command). A limit that cannot be read (no workflow, a matrix or reusable workflow, an expression) is the
    default, and the source says so: that lengthens a run, it never turns a red green."""
    wf = spec.get("workflow")
    default = (GITHUB_DEFAULT_MINUTES * 60.0, f"limit not read, default {GITHUB_DEFAULT_MINUTES} min")
    if not wf:
        return default[0], f"{default[1]} (no workflow in the suite)"
    path = os.path.join(checkout, wf)
    try:
        import yaml
        with open(path) as f:
            doc = yaml.safe_load(f)
        text = open(path).read().split("\n")
    except Exception as e:  # noqa: BLE001
        return default[0], f"{default[1]} ({wf}: {type(e).__name__})"
    job_id = spec.get("job_id") or str(spec.get("job", "")).split()[0] if (spec.get("job_id") or spec.get("job")) else None
    jobs = (doc or {}).get("jobs") or {}
    j = jobs.get(job_id) if job_id else None
    if not isinstance(j, dict):
        return default[0], f"{default[1]} ({wf}: job {job_id!r} not found)"
    want = str(spec.get("test_step") or spec.get("serial") or "").strip()
    step = next((st for st in j.get("steps") or [] if isinstance(st, dict) and str(st.get("run", "")).strip() == want), None)

    def line_of(pattern, start=0):
        for i in range(start, len(text)):
            if pattern(text[i]):
                return i + 1
        return None
    job_line = line_of(lambda l: l.rstrip() == f"  {job_id}:" or l.strip() == f"{job_id}:")
    for where, obj in (("step", step), ("job", j)):
        if obj is None or "timeout-minutes" not in obj:
            continue
        v = obj["timeout-minutes"]
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            ln = line_of(lambda l: "timeout-minutes" in l, job_line or 0)
            return float(v) * 60.0, f"{wf}:{ln}: the test {where}'s timeout-minutes: {v}"
        return default[0], f"{default[1]} ({wf}: the test {where}'s timeout-minutes is {v!r}, not a number)"
    step_line = line_of(lambda l: l.strip().startswith("- run:") and l.strip()[len("- run:"):].strip() == want, job_line or 0) if want else None
    return default[0], (f"{wf}:{job_line}: job {job_id!r}" + (f" (test step at line {step_line})" if step_line else "")
                        + f" sets no timeout-minutes: GitHub's default {GITHUB_DEFAULT_MINUTES} min")


def run_job(spec: dict, run_dir: str, test_cmd: str, *, keep_checkout: bool = False, timeout: float | None = None) -> dict:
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
    # CR-1: the customer's job limit, the same in both arms (an explicit `timeout` is a test's)
    if timeout is None:
        timeout, rec["limit_source"] = job_limit(spec, checkout)
    else:
        rec["limit_source"] = "given by the caller"
    rec["limit_s"] = timeout
    log.write(f"[exam] job limit {timeout:.0f} s: {rec['limit_source']}\n")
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
            c, dt = sh(s["run"], cwd, env, log, timeout, info=rec)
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
    code, dt = sh(launch(spec, test_cmd), os.path.join(checkout, spec.get("workdir", "")), env, log, timeout, user, info=rec)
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
            rec["test_exit"], rec["test_s"] = sh(launch(spec, test_cmd), os.path.join(checkout, spec.get("workdir", "")), env, log,
                                                 user=user)
    log.close()
    stop_services(spec)
    return rec
