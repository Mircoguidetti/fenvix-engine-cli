#!/usr/bin/env python3
"""light-measure driver (harness only; the engine is never used).

Every install, prepare, test and fixture run goes through run_detached(): the command starts in its own process
group with a pid file, the driver polls until it exits, and on timeout kills the group through the pid file.

Usage:
  measure.py fixtures [F1 ... F8]     run the fixture acceptance (writes fixtures/runs/ and fixtures/results.json)
  measure.py app <owner__repo>             run every run of one app from apps/<app>/job.json (writes runs/<app>/)
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formulas as F  # noqa: E402
import machine  # noqa: E402
import node_test as NT  # noqa: E402

LM_ROOT = "/root/lm"
VITEST_REPORTER = os.path.join(HERE, "vitest_reporter.mjs")
VITEST_CONFIG = os.path.join(HERE, "vitest_config.mjs")
JEST_REPORTER = os.path.join(HERE, "jest_reporter.js")
JEST_GS = os.path.join(HERE, "jest_global_setup.js")
PLUGIN_DIR = os.path.join(HERE, "pytest_plugin")
NO_SUCH = "light_measure_no_such_test"


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def commit_sha():
    try:
        return subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "UNKNOWN"


# ------------------------------------------------------------------ detached execution

def run_detached(cmd, cwd, env, timeout_s, logpath, shell=False):
    """Start cmd detached (own session/process group), write its pid file, poll until exit; on timeout kill the
    process group through the pid file. Returns dict(exit, wall_s, timed_out, launch_ns)."""
    os.makedirs(os.path.dirname(logpath), exist_ok=True)
    pidfile = logpath + ".pid"
    env = dict(env)
    with open(logpath, "ab") as lf:
        lf.write(("\n$ " + (cmd if shell else " ".join(cmd)) + "\n").encode())
        lf.flush()
        launch_ns = time.time_ns()
        env["LM_LAUNCH_NS"] = str(launch_ns)
        t0 = time.monotonic()
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             start_new_session=True, shell=shell)
        with open(pidfile, "w") as pf:
            pf.write(str(p.pid))
        timed_out = False
        while True:
            rc = p.poll()
            if rc is not None:
                break
            if timeout_s and time.monotonic() - t0 > timeout_s:
                timed_out = True
                try:
                    pgid = int(open(pidfile).read())
                    os.killpg(pgid, signal.SIGKILL)
                except (OSError, ValueError):
                    pass
                rc = p.wait()
                break
            time.sleep(0.05)
        wall = time.monotonic() - t0
    try:
        os.remove(pidfile)
    except OSError:
        pass
    return {"exit": rc, "wall_s": wall, "timed_out": timed_out, "launch_ns": launch_ns}


def tail(path, n=200):
    try:
        with open(path, errors="replace") as f:
            return "".join(f.readlines()[-n:])
    except OSError:
        return ""


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def read_jsonl(path):
    out = []
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
    except OSError:
        pass
    return out


def gs_duration(gs_path):
    """(setup seconds, teardown seconds) of the app's globalSetup from the wrapper's timestamps."""
    ev = {e["k"]: e["t"] for e in read_jsonl(gs_path)}
    setup = (ev["setup_end"] - ev["setup_start"]) / 1000.0 if "setup_start" in ev and "setup_end" in ev else None
    tear = (ev["teardown_end"] - ev["teardown_start"]) / 1000.0 if "teardown_start" in ev and "teardown_end" in ev else None
    return setup, tear


# ------------------------------------------------------------------ pinned commands

SHARD_FLAGS = ("--shard", "--splits", "--group", "--splitting-algorithm")
WORKER_FLAGS = ("-n", "--numprocesses", "--dist", "--maxWorkers", "-w", "--max-workers", "--maxThreads", "--maxForks",
                "--minWorkers", "--poolOptions.threads.maxThreads", "--poolOptions.forks.maxForks", "--runInBand", "-i",
                "--no-file-parallelism", "--fileParallelism", "--isolate", "--no-isolate", "--maxworkers")
VALUE_FLAGS = {"--shard", "--splits", "--group", "--splitting-algorithm", "-n", "--numprocesses", "--dist",
               "--maxWorkers", "-w", "--max-workers", "--maxThreads", "--maxForks", "--minWorkers", "--maxworkers",
               "--poolOptions.threads.maxThreads", "--poolOptions.forks.maxForks"}


def drop_flags(args):
    """Remove shard and worker flags (with their values). Returns (kept, dropped)."""
    kept, dropped, i = [], [], 0
    while i < len(args):
        a = args[i]
        name = a.split("=", 1)[0]
        if name in SHARD_FLAGS or name in WORKER_FLAGS or re.match(r"^-n\d+$", a):
            if "=" not in a and name in VALUE_FLAGS and i + 1 < len(args) and not re.match(r"^-n\d+$", a):
                dropped += [a, args[i + 1]]
                i += 2
                continue
            dropped.append(a)
            i += 1
            continue
        kept.append(a)
        i += 1
    return kept, dropped


def pinned(job, kind, ctx):
    """The pinned command (list) for a run kind of a job, and extra env."""
    runner, args, cwd = job["runner"], list(job.get("test_args", [])), ctx["cwd"]
    env = {}
    if runner == "vitest":
        bin_ = job.get("runner_bin") or os.path.join(cwd, "node_modules", ".bin", "vitest")
        if job.get("vitest_isolate") is False:
            # A2 point 6: the workflow already shares modules: serial runs --no-isolate, the extra runs --isolate
            # (a workflow --pool=... is left out of the extra --isolate runs)
            iso = "--isolate" if kind == "iso" else "--no-isolate"
            if kind == "iso":
                args = [a for a in args if not a.startswith("--pool")]
        else:
            iso = "--no-isolate" if kind == "noiso" else "--isolate"
        cmd = [bin_, "run", "--no-file-parallelism", iso] + args
        if ctx.get("wrapper", True):
            cmd += ["--config", VITEST_CONFIG]
            if job.get("app_config"):
                env["LM_APP_CONFIG"] = os.path.join(cwd, job["app_config"])
        elif job.get("app_config"):
            cmd += ["--config", os.path.join(cwd, job["app_config"])]
        cmd += ["--reporter=default", f"--reporter={VITEST_REPORTER}"]
        return cmd, env
    if runner == "jest":
        bin_ = job.get("runner_bin") or os.path.join(cwd, "node_modules", ".bin", "jest")
        cmd = [bin_, "--runInBand"] + args + ["--reporters=default", f"--reporters={JEST_REPORTER}"]
        if ctx.get("wrapper", True):
            cmd.append(f"--globalSetup={JEST_GS}")
            if job.get("app_global_setup"):
                env["LM_APP_GLOBAL_SETUP"] = job["app_global_setup"]
        return cmd, env
    if runner == "pytest":
        py = ctx["python"]
        cmd = [py, "-m", "pytest"] + args
        if kind in ("collect", "importtime"):
            cmd = [py] + (["-X", "importtime"] if kind == "importtime" else []) + ["-m", "pytest", "--collect-only", "-q"] + args
            cmd += ["-p", "light_measure_plugin"]
            if ctx.get("xdist_installed"):
                cmd += ["-n", "0"]
            return cmd, {"PYTHONPATH": _pp(ctx)}
        if kind in ("par", "trunc"):
            cmd += ["-n", "4"]
        elif ctx.get("xdist_installed"):
            cmd += ["-n", "0"]
        cmd += ["-p", "light_measure_plugin", "--durations=0"]
        if kind == "trunc":
            cmd += ["-k", NO_SUCH]
        return cmd, {"PYTHONPATH": _pp(ctx)}
    # other runners: the workflow's own command
    return job["workflow_test_cmd"], env


def _pp(ctx):
    old = ctx.get("env", {}).get("PYTHONPATH") or ""
    return PLUGIN_DIR + (os.pathsep + old if old else "")


# ------------------------------------------------------------------ parsing a test-command run into phases

def parse_vitest(out, gs_path, launch_ns, wall):
    d = read_json(out, {}) or {}
    files = d.get("files", [])
    p4 = sum(F.vitest_file_p4(f) for f in files)
    p5 = sum(F.vitest_file_p5(f) for f in files)
    gs, gs_tear = gs_duration(gs_path) if gs_path else (None, None)
    starts = [f.get("queued_ms") or f.get("main_start_ms") for f in files if (f.get("queued_ms") or f.get("main_start_ms"))]
    first = (min(starts) - launch_ns / 1e6) / 1000.0 if starts else None
    p3 = wall - p4 - p5
    startup = (first - (gs or 0)) if first is not None else None
    rest = p3 - (startup or 0) - (gs or 0) if startup is not None else None
    first_p4 = None
    if files:
        ff = min(files, key=lambda f: f.get("queued_ms") or f.get("main_start_ms") or float("inf"))
        first_p4 = F.vitest_file_p4(ff)
    return {
        "phases": {"p3": {"total": p3, "startup_to_first_file": startup, "in_runner_db_setup": gs,
                          "session_fixtures": None, "rest": rest, "globalsetup_teardown": gs_tear},
                   "p4": p4, "p5": p5, "isolation": (p4 - first_p4) if first_p4 is not None else None},
        "files": files, "tests": d.get("tests", {}), "runner_version": d.get("version"),
    }


def parse_jest(out, gs_path, launch_ns, wall):
    d = read_json(out, {}) or {}
    files = d.get("files", [])
    parts = [F.jest_file_parts(f) for f in files]
    p4u = sum(p["upper"] for p in parts)
    p4l = sum(p["lower"] for p in parts)
    p5 = sum(p["assertions"] for p in parts)
    gs, _ = gs_duration(gs_path) if gs_path else (None, None)
    starts = [f.get("loadTestEnvironmentStart") for f in files if f.get("loadTestEnvironmentStart")]
    first = (min(starts) - launch_ns / 1e6) / 1000.0 if starts else None
    p3 = wall - p4u - p5
    startup = (first - (gs or 0)) if first is not None else None
    rest = p3 - (startup or 0) - (gs or 0) if startup is not None else None
    lo, up = F.jest_bounds(files)
    fi = F.jest_first_index(files)
    for f, p in zip(files, parts):
        f["lm_parts"] = p
    return {
        "phases": {"p3": {"total": p3, "startup_to_first_file": startup, "in_runner_db_setup": gs,
                          "session_fixtures": None, "rest": rest},
                   "p4": p4u, "p4_lower": p4l, "p5": p5,
                   "isolation": (p4u - parts[fi]["upper"]) if fi is not None else None,
                   "jest_removable_lower": lo, "jest_removable_upper": up},
        "files": files, "tests": d.get("tests", {}), "runner_version": d.get("version"),
    }


def parse_pytest(out, launch_ns, wall):
    ev = read_jsonl(out)
    coll = [e for e in ev if e.get("ev") == "collection_finished"]
    t_coll = (coll[0]["t_ns"] - launch_ns) / 1e9 if coll else None
    sf = [e for e in ev if e.get("ev") == "session_fixture"]
    db = sum(e["dur_s"] for e in sf if e["name"] == "django_db_setup")
    other = sum(e["dur_s"] for e in sf if e["name"] != "django_db_setup")
    reps = [e for e in ev if e.get("ev") == "report"]
    setup_td = sum(e["dur_s"] for e in reps if e["when"] in ("setup", "teardown"))
    p4 = setup_td - db - other
    p5 = sum(e["dur_s"] for e in reps if e["when"] == "call")
    p3 = wall - p4 - p5
    rest = p3 - (t_coll or 0) - db - other if t_coll is not None else None
    tests = {}
    for e in reps:
        i, w, o = e["id"], e["when"], e["outcome"]
        cur = tests.get(i)
        if o == "failed":
            tests[i] = "error" if w != "call" else "failed"
        elif o == "skipped":
            if cur is None:
                tests[i] = "skipped"
        elif w == "call" and cur is None:
            tests[i] = "passed"
        elif cur is None and w == "setup":
            pass
    xd = [e for e in ev if e.get("ev") == "xdist_collected"]
    xlast = (max(e["t_ns"] for e in xd) - launch_ns) / 1e9 if xd else None
    conf = [e for e in ev if e.get("ev") == "configure"]
    return {
        "phases": {"p3": {"total": p3, "startup_to_first_file": t_coll, "launch_to_collection_finished": t_coll,
                          "in_runner_db_setup": db, "session_fixtures": other, "rest": rest},
                   "p4": p4, "p5": p5, "isolation": None},
        "files": [], "tests": tests, "xdist_last_collected_s": xlast,
        "xdist_nodes": [{"node": e.get("node"), "s": (e["t_ns"] - launch_ns) / 1e9, "n": e.get("n")} for e in xd],
        "collected": coll[0].get("n") if coll else None,
        "pytest_version": conf[0].get("pytest_version") if conf else None,
        "runner_version": conf[0].get("pytest_version") if conf else None,
    }


def test_command_run(job, ctx, kind, k, timeout_s, rundir, extra_env=None, tag=None):
    """Run the pinned test command of a run kind once and parse it. Returns a partial run record.
    tag names the output files (default: the kind)."""
    os.makedirs(rundir, exist_ok=True)
    tag = tag or kind
    out = os.path.join(rundir, f"{tag}-{k}.out")
    gs = os.path.join(rundir, f"{tag}-{k}.gs")
    for p in (out, gs):
        if os.path.exists(p):
            os.remove(p)
    logp = os.path.join(rundir, f"{tag}-{k}.log")
    cmd, penv = pinned(job, kind, ctx)
    env = dict(ctx["env"])
    env.update(penv)
    env.update(extra_env or {})
    env["LM_OUT"] = out
    env["LM_GS_OUT"] = gs
    runner = job["runner"]
    if runner not in ("vitest", "jest", "pytest") and job.get("test_steps"):
        return other_steps_run(job, ctx, env, timeout_s, logp)
    shell = isinstance(cmd, str)
    r = run_detached(cmd, ctx["cwd"], env, timeout_s, logp, shell=shell)
    if runner == "vitest":
        parsed = parse_vitest(out, gs if ctx.get("wrapper", True) else None, r["launch_ns"], r["wall_s"])
    elif runner == "jest":
        parsed = parse_jest(out, gs if ctx.get("wrapper", True) else None, r["launch_ns"], r["wall_s"])
    elif runner == "pytest":
        parsed = parse_pytest(out, r["launch_ns"], r["wall_s"])
    else:
        parsed = {"phases": {"p3": {"total": r["wall_s"]}, "p4": None, "p5": None}, "files": [], "tests": {}}
    rec = {"cmd": cmd if shell else " ".join(cmd), "exit": r["exit"], "timed_out": r["timed_out"],
           "test_wall_s": r["wall_s"], "log_tail": tail(logp), "log_path": logp}
    rec.update(parsed)
    return rec


def other_steps_run(job, ctx, env, timeout_s, logp):
    """Other runners (spec: phases 1-2 and the test-command total only): the job's test steps in order, each timed;
    the test-command wall is their sum. Every step runs (a failing step is recorded with its exit code)."""
    steps, total, t_end = [], 0.0, time.monotonic() + timeout_s
    timed_out = False
    for st in job["test_steps"]:
        left = t_end - time.monotonic()
        if left <= 0:
            timed_out = True
            break
        wd = os.path.join(ctx["root"], st.get("cwd", ""))
        r = run_detached(["bash", "-eo", "pipefail", "-c", st["run"]], wd, env, left, logp)
        total += r["wall_s"]
        steps.append({"name": st["name"], "cmd": st["run"], "cwd": st.get("cwd", ""), "wall_s": r["wall_s"],
                      "exit": r["exit"], "timed_out": r["timed_out"], "runs_tests": st.get("runs_tests", True)})
        timed_out |= r["timed_out"]
    ex = next((x["exit"] for x in steps if x["exit"] != 0), 0)
    return {"cmd": " ; ".join(f"[{x['name']}] {x['run']}" for x in job["test_steps"]), "exit": ex, "timed_out": timed_out,
            "test_wall_s": total, "log_tail": tail(logp), "log_path": logp, "test_steps": steps,
            "phases": {"p3": {"total": total}, "p4": None, "p5": None}, "files": [], "tests": {}}


def finalize(rec, app, kind, k, ctx):
    rec.update({"app": app, "kind": kind, "k": k, "machine": machine.record(), "commit": commit_sha(),
                "engine": "not used", "toolchain": ctx.get("toolchain", {}), "postgres": ctx.get("postgres", {}),
                "cache": ctx.get("cache", "cold"), "started_at": rec.get("started_at")})
    if "wall_s" not in rec:
        rec["wall_s"] = rec.get("test_wall_s")
    return rec


def write_run(path, rec):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
    os.replace(path + ".tmp", path)


# ------------------------------------------------------------------ fixtures

FIX = os.path.join(HERE, "fixtures")
FIX_VENV = os.path.join(LM_ROOT, "fixtures", "venv")


def fixture_job(name):
    return {
        "F1": {"runner": "vitest", "dir": "f1_vitest", "test_args": [], "app_config": "vitest.config.mjs"},
        "F2": {"runner": "jest", "dir": "f2_jest", "test_args": []},
        "F3": {"runner": "pytest", "dir": "f3_pytest", "test_args": ["tests"]},
        "F4": {"runner": "pytest", "dir": "f3_pytest", "test_args": ["tests"]},
        "F5": {"runner": "vitest", "dir": "f5_vitest", "test_args": [], "app_config": "vitest.config.mjs"},
    }[name]


def fixture_ctx(job):
    cwd = os.path.join(FIX, job["dir"])
    env = dict(os.environ)
    env.pop("LM_DELAY_MS", None)
    ctx = {"cwd": cwd, "env": env, "cache": "warm (fixture: installed once from its lockfile)", "wrapper": True}
    if job["runner"] == "pytest":
        ctx["python"] = os.path.join(FIX_VENV, "bin", "python")
        ctx["xdist_installed"] = True
        env["VIRTUAL_ENV"] = FIX_VENV
        env["PATH"] = os.path.join(FIX_VENV, "bin") + os.pathsep + env["PATH"]
        ctx["toolchain"] = {"python": subprocess.run([ctx["python"], "--version"], capture_output=True, text=True).stdout.strip()}
    else:
        ctx["toolchain"] = {"node": subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()}
    return ctx


def fixture_runs(name):
    """The (kind, delay_ms) series of each fixture; 3 runs each."""
    return {
        "F1": [("serial", 0), ("serial", 2000)],
        "F2": [("serial", 0), ("serial", 2000)],
        "F3": [("serial", 0), ("serial", 2000)],
        "F4": [("trunc", 0), ("trunc", 2000), ("collect", 0), ("collect", 2000)],
        # amendment A1 (coordinator, 2026-12-01): F5 is a difference of medians with and without the delay
        "F5": [("serial", 1000), ("noiso", 1000), ("serial", 0), ("noiso", 0)],
    }[name]


def run_fixture(name, attempt):
    job = fixture_job(name)
    ctx = fixture_ctx(job)
    base = os.path.join(FIX, "runs", name, f"attempt-{attempt}")
    logs = os.path.join(LM_ROOT, "fixtures", "logs", name, f"attempt-{attempt}")
    recs = {}
    for kind, delay in fixture_runs(name):
        for k in (1, 2, 3):
            tag = f"{kind}-d{delay}"
            log(f"{name} attempt {attempt}: {tag} #{k}")
            rec = test_command_run(job, ctx, kind, k, 600, logs, {"LM_DELAY_MS": str(delay)}, tag=tag)
            rec["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            rec = finalize(rec, f"fixture:{name}", tag, k, ctx)
            rec["delay_ms"] = delay
            write_run(os.path.join(base, f"{tag}-{k}.json"), rec)
            recs.setdefault(tag, []).append(rec)
    return recs


def _per_file(recs, key):
    """{file: [values over runs]} from Vitest/Jest run records."""
    out = {}
    for r in recs:
        for f in r["files"]:
            out.setdefault(f["file"], []).append(key(f))
    return out


def check_fixture(name, recs):
    """Returns (pass, detail dict) per the spec's fixture table."""
    M = F.med
    if name == "F1":
        w4 = _per_file(recs["serial-d2000"], F.vitest_file_p4)
        o4 = _per_file(recs["serial-d0"], F.vitest_file_p4)
        w5 = _per_file(recs["serial-d2000"], F.vitest_file_p5)
        o5 = _per_file(recs["serial-d0"], F.vitest_file_p5)
        rows, ok = {}, len(w4) == 5
        for f in sorted(w4):
            d4 = M(w4[f]) - M(o4.get(f, []) or [float("nan")])
            d5 = M(w5[f]) - M(o5.get(f, []) or [float("nan")])
            good = 1.8 <= d4 <= 2.2 and abs(d5) < 0.2
            ok &= good
            rows[f] = {"p4_with": w4[f], "p4_without": o4.get(f), "delta_p4_median": d4, "delta_p5_median": d5, "pass": good}
        return ok, {"per_file": rows, "expected": "delta p4 = 2.0 s per file (1.8-2.2), |delta p5| < 0.2 s"}
    if name == "F2":
        sf = lambda f: F.jest_file_parts(f)["setupFiles"]  # noqa: E731
        w, o = _per_file(recs["serial-d2000"], sf), _per_file(recs["serial-d0"], sf)
        rows, ok = {}, len(w) == 5
        for f in sorted(w):
            d = M(w[f]) - M(o.get(f, []) or [float("nan")])
            good = 1.8 <= d <= 2.2
            ok &= good
            rows[f] = {"setupFiles_with": w[f], "setupFiles_without": o.get(f), "delta_median": d, "pass": good}
        return ok, {"per_file": rows, "expected": "setupFiles part of phase 4 grows by 2.0 s per file (1.8-2.2)"}
    if name == "F3":
        w = [r["phases"]["p3"]["launch_to_collection_finished"] for r in recs["serial-d2000"]]
        o = [r["phases"]["p3"]["launch_to_collection_finished"] for r in recs["serial-d0"]]
        d = M(w) - M(o)
        return 1.8 <= d <= 2.2, {"with": w, "without": o, "delta_median": d,
                                 "expected": "launch to collection finished grows by 2.0 s (1.8-2.2)"}
    if name == "F4":
        tw = [r["xdist_last_collected_s"] for r in recs["trunc-d2000"]]
        to = [r["xdist_last_collected_s"] for r in recs["trunc-d0"]]
        cw = [r["phases"]["p3"]["launch_to_collection_finished"] for r in recs["collect-d2000"]]
        co = [r["phases"]["p3"]["launch_to_collection_finished"] for r in recs["collect-d0"]]
        ran = [sum(1 for v in r["tests"].values() if v != "skipped") for r in recs["trunc-d2000"] + recs["trunc-d0"]]
        if None in tw + to + cw + co:
            return False, {"error": "missing timestamps", "T_last_with": tw, "T_last_without": to, "collect_with": cw, "collect_without": co}
        d = M(tw) - M(to)
        rem = M(tw) - M(cw)
        ok = 1.8 <= d <= 2.2 and 0 < rem < 2.0 and not any(ran)
        return ok, {"T_last_with": tw, "T_last_without": to, "delta_T_last_median": d, "T_single_with": cw,
                    "T_single_without": co, "removable_wall_with_delay": rem, "tests_run_in_trunc": ran,
                    "trunc_exits": [r["exit"] for r in recs["trunc-d2000"] + recs["trunc-d0"]],
                    "expected": "T_last grows by 1.8-2.2 s (not 8 s); 0 < removable_wall < 2.0 s"}
    if name == "F5":
        # amendment A1 (coordinator, 2026-12-01): removable(delay 1000) - removable(delay 0), each a difference of
        # medians of 3 isolated vs 3 --no-isolate runs; expected 4.0 s, tolerance 3.6-4.4 s
        iso = [r["test_wall_s"] for r in recs["serial-d1000"]]
        no = [r["test_wall_s"] for r in recs["noiso-d1000"]]
        iso0 = [r["test_wall_s"] for r in recs["serial-d0"]]
        no0 = [r["test_wall_s"] for r in recs["noiso-d0"]]
        rem1, rem0 = M(iso) - M(no), M(iso0) - M(no0)
        d = rem1 - rem0
        return 3.6 <= d <= 4.4, {"isolated_walls_d1000": iso, "noiso_walls_d1000": no, "removable_d1000": rem1,
                                 "isolated_walls_d0": iso0, "noiso_walls_d0": no0, "removable_d0": rem0,
                                 "removable_delta": d,
                                 "expected": "amendment A1 (coordinator, 2026-12-01): removable(1000) - removable(0) = 4.0 s (3.6-4.4)"}
    raise ValueError(name)


# ------------------------------------------------------------------ node:test fixtures (amendment A2 point 8)

NODE_FIX = {"F6": ("f6_node_test", "LM_DELAY_MS", [("serial", 0), ("serial", 1000)]),
            "F7": ("f6_node_test", "LM_DELAY_MS", [("serial", 0), ("none", 0), ("serial", 1000), ("none", 1000)]),
            "F8": ("f8_node_test_hooks", "LM_HOOK_MS", [("serial", 0), ("none", 0), ("serial", 200), ("none", 200)])}
NODE_FIX_CMD = "node --test tests/*.test.mjs"


def run_node_fixture(name, attempt):
    d, var, series = NODE_FIX[name]
    root = os.path.join(FIX, d)
    base = os.path.join(FIX, "runs", name, f"attempt-{attempt}")
    logs = os.path.join(LM_ROOT, "fixtures", "logs", name, f"attempt-{attempt}")
    recs = {}
    for kind, val in series:
        for k in (1, 2, 3):
            env = {k2: v for k2, v in os.environ.items() if not k2.startswith("LM_") and not AGENT_VAR.match(k2)}
            env[var] = str(val)
            env["PATH"] = os.path.join(TOOLS, "node-v22.23.5-linux-x64", "bin") + os.pathsep + env["PATH"]  # A2: v22.23.5 pinned
            ctx = {"root": root, "env": env}
            tag = f"{kind}-{var.split('_')[1].lower()}{val}"
            log(f"{name} attempt {attempt}: {tag} #{k}")
            # fixture timeout 600 s per run, no 2x kill (A2 point 8)
            sr = node_step_run({"run": NODE_FIX_CMD, "cwd": "", "name": name}, 1, ctx,
                               "process" if kind == "serial" else "none", f"{tag}-{k}", 600, logs)
            sr = {kk: v for kk, v in sr.items() if kk != "log_path"}
            rec = finalize({"cmd": sr["cmd"], "exit": sr["exit"], "test_wall_s": sr["wall_s"], "wall_s": sr["wall_s"],
                            "steps": [sr], "tests": sr["tests"], "runner_version": sr["node"],
                            "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
                           f"fixture:{name}", tag, k, {"toolchain": {"node": sr["node"]},
                                                       "cache": "none (fixture has no dependencies)"})
            rec[var] = val
            write_run(os.path.join(base, f"{tag}-{k}.json"), rec)
            recs.setdefault(tag, []).append(rec)
    return recs


def check_node_fixture(name, recs):
    M = F.med
    st = lambda r: r["steps"][0]  # noqa: E731
    if name == "F6":
        def per_file(rs):
            out = {}
            for r in rs:
                for f in st(r)["files"]:
                    out.setdefault(f["file"], []).append(f.get("p4_s"))
            return out
        w, o = per_file(recs["serial-delay1000"]), per_file(recs["serial-delay0"])
        p5w = [st(r)["phases"]["p5"] for r in recs["serial-delay1000"]]
        p5o = [st(r)["phases"]["p5"] for r in recs["serial-delay0"]]
        d5 = M(p5w) - M(p5o)
        rows, ok = {}, len(w) == 5 and abs(d5) < 0.2
        for f in sorted(w):
            d4 = M(w[f]) - M(o.get(f) or [float("nan")])
            good = 0.9 <= d4 <= 1.1
            ok &= good
            rows[f] = {"p4_with": w[f], "p4_without": o.get(f), "delta_p4_median": d4, "pass": good}
        return ok, {"per_file": rows, "p5_sum_with": p5w, "p5_sum_without": p5o, "delta_p5_sum_median": d5,
                    "expected": "per file phase 4 grows by 1.0 s (0.9-1.1); |delta phase 5| < 0.2 s"}
    if name == "F7":
        wall = lambda tag: [r["test_wall_s"] for r in recs[tag]]  # noqa: E731
        rem1 = M(wall("serial-delay1000")) - M(wall("none-delay1000"))
        rem0 = M(wall("serial-delay0")) - M(wall("none-delay0"))
        d = rem1 - rem0
        n_files = len(st(recs["serial-delay0"][0])["files"])
        return 3.6 <= d <= 4.4, {"serial_walls_d1000": wall("serial-delay1000"), "none_walls_d1000": wall("none-delay1000"),
                                 "serial_walls_d0": wall("serial-delay0"), "none_walls_d0": wall("none-delay0"),
                                 "removable_d1000": rem1, "removable_d0": rem0, "removable_delta": d,
                                 "removable_d0_per_file": rem0 / n_files if n_files else None,
                                 "expected": "removable(1000) - removable(0) = 4.0 s (3.6-4.4)"}
    if name == "F8":
        out, ok = {}, True
        for v, want in ((0, False), (200, True)):
            s = [st(r)["phases"]["p5"] for r in recs[f"serial-hook{v}"]]
            n = [st(r)["phases"]["p5"] for r in recs[f"none-hook{v}"] if not st(r)["truncated"]]
            fires, delta = F.hook_rule(s, n)
            ok &= fires == want
            out[f"LM_HOOK_MS={v}"] = {"serial_p5": s, "none_p5": n, "delta_median": delta, "fires": fires,
                                      "serial_walls": [r["test_wall_s"] for r in recs[f"serial-hook{v}"]],
                                      "none_walls": [r["test_wall_s"] for r in recs[f"none-hook{v}"]]}
        return ok, dict(out, expected="the hook rule fires at LM_HOOK_MS=200 and not at 0 (walls about 2.4 s process, 4.5 s none)")
    raise ValueError(name)


def cmd_fixtures(names):
    results = read_json(os.path.join(FIX, "results.json"), {}) or {}
    for name in names:
        prev = results.get(name, {"attempts": []})
        attempt = len(prev["attempts"]) + 1
        if name in NODE_FIX:
            recs = run_node_fixture(name, attempt)
            ok, detail = check_node_fixture(name, recs)
        else:
            recs = run_fixture(name, attempt)
            ok, detail = check_fixture(name, recs)
        any_rec = next(iter(recs.values()))[0]
        prev["attempts"].append({"attempt": attempt, "pass": ok, "detail": detail, "commands": {t: v[0]["cmd"] for t, v in recs.items()},
                                 "exits": {t: [r["exit"] for r in v] for t, v in recs.items()},
                                 "machine": any_rec["machine"], "commit": any_rec["commit"],
                                 "runner_version": any_rec.get("runner_version"), "toolchain": any_rec.get("toolchain")})
        prev["pass"] = ok
        results[name] = prev
        with open(os.path.join(FIX, "results.json"), "w") as f:
            json.dump(results, f, indent=1, sort_keys=True)
        log(f"{name} attempt {attempt}: {'PASS' if ok else 'FAIL'} {json.dumps(detail)[:400]}")


# ------------------------------------------------------------------ apps

def docker_ok():
    r = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if r.returncode == 0:
        return True
    if shutil.which("dockerd"):
        subprocess.Popen(["dockerd"], stdout=open("/root/dockerd.log", "ab"), stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(30):
            time.sleep(1)
            if subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
                return True
    return False


def pg_start(job, name, logp):
    """Start every service of the job (Docker first, then local binaries for Postgres). Returns (info, error)."""
    infos = []
    for svc in job.get("services", []):
        image, env, ports = svc["image"], svc.get("env", {}), svc.get("ports", [])
        cname = f"lm-{name}-{svc['name']}"
        t0 = time.monotonic()
        if docker_ok():
            cmd = ["docker", "run", "--rm", "-d", "--name", cname]
            for k, v in env.items():
                cmd += ["-e", f"{k}={v}"]
            for p in ports:
                cmd += ["-p", p]
            for o in svc.get("options", []):
                cmd += o
            cmd.append(image)
            r = run_detached(cmd, LM_ROOT, os.environ, 900, logp)
            if r["exit"] == 0:
                if svc.get("kind") == "postgres":
                    ready = False
                    t1 = time.monotonic()
                    while time.monotonic() - t1 < 120:
                        if subprocess.run(["docker", "exec", cname, "pg_isready", "-U", env.get("POSTGRES_USER", "postgres")],
                                          capture_output=True).returncode == 0:
                            ready = True
                            break
                        time.sleep(0.5)
                    if not ready:
                        return infos, f"pg_isready timeout on {image}"
                    # the image's entrypoint restarts the server once after init: wait for the final server
                    t1 = time.monotonic()
                    while time.monotonic() - t1 < 60:
                        lg = subprocess.run(["docker", "logs", cname], capture_output=True, text=True)
                        if (lg.stdout + lg.stderr).count("database system is ready to accept connections") >= 2 or \
                                "Skipping initialization" in (lg.stdout + lg.stderr):
                            break
                        time.sleep(0.3)
                else:
                    time.sleep(svc.get("wait_s", 3))
                infos.append({"service": svc["name"], "mode": "docker", "image": image, "name": cname,
                              "startup_s": time.monotonic() - t0})
                continue
        return infos, f"service {svc['name']}: docker run failed ({tail(logp, 3).strip()})"
    return infos, None


def pg_stop(infos, logp):
    for i in infos:
        if i["mode"] == "docker":
            run_detached(["docker", "stop", i["name"]], LM_ROOT, os.environ, 120, logp)


# ---------------------------------------------------------------- toolchains

TOOLS = os.path.join(LM_ROOT, "toolchains")


def node_toolchain(major):
    """bin dir of the latest Node <major>.x (downloaded from nodejs.org into /root/lm/toolchains). (bin, version)."""
    import urllib.request
    idx = json.load(urllib.request.urlopen("https://nodejs.org/dist/index.json", timeout=60))
    vers = [v["version"] for v in idx if v["version"].split(".")[0] == f"v{major}"]
    if not vers:
        raise RuntimeError(f"no node {major}")
    ver = vers[0]
    d = os.path.join(TOOLS, f"node-{ver}-linux-x64")
    if not os.path.isdir(d):
        os.makedirs(TOOLS, exist_ok=True)
        tgz = d + ".tar.xz"
        r = run_detached(["curl", "-fsSL", "-o", tgz, f"https://nodejs.org/dist/{ver}/node-{ver}-linux-x64.tar.xz"], TOOLS, os.environ, 900, os.path.join(TOOLS, "dl.log"))
        if r["exit"] != 0:
            raise RuntimeError(f"node download failed: {tail(os.path.join(TOOLS, 'dl.log'), 3)}")
        r = run_detached(["tar", "-xJf", tgz, "-C", TOOLS], TOOLS, os.environ, 900, os.path.join(TOOLS, "dl.log"))
        if r["exit"] != 0:
            raise RuntimeError("node extract failed")
    return os.path.join(d, "bin"), ver


def python_toolchain(minor):
    """Path of a CPython <minor> interpreter (uv-managed). (python, version)."""
    r = subprocess.run(["uv", "python", "find", minor], capture_output=True, text=True)
    if r.returncode != 0:
        subprocess.run(["uv", "python", "install", minor], capture_output=True, text=True)
        r = subprocess.run(["uv", "python", "find", minor], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"no python {minor}: {r.stderr.strip()[-200:]}")
    py = r.stdout.strip()
    v = subprocess.run([py, "--version"], capture_output=True, text=True).stdout.strip()
    return py, v


# ---------------------------------------------------------------- apps

def app_paths(app):
    base = os.path.join(LM_ROOT, app)
    return {"base": base, "src": os.path.join(base, "src"), "venv": os.path.join(base, "venv"),
            "npm": os.path.join(base, "npm-global"), "logs": os.path.join(base, "logs"),
            "runs": os.path.join(HERE, "runs", app), "job": os.path.join(HERE, "apps", app, "job.json"),
            "target": os.path.join(HERE, "apps", app, "target.json")}


AGENT_VAR = re.compile(r"^(CLAUDE|CLAUDECODE$|AI_AGENT$|ANTHROPIC_|CCR_PRELOAD|CODEX|CURSOR_AGENT|GEMINI_CLI)")


def build_env(job, P, cache_tag):
    """Environment of every step of an app run: the job's env, run-specific empty caches, the venv and the per-app
    npm prefix first on PATH, the declared Node bin dir."""
    # A GitHub runner has none of this session's agent variables; tools react to them (aws-cdk prints
    # "AI agent detected" into `cdk ls` output when AI_AGENT / CLAUDECODE is set), so they are dropped.
    env = {k: v for k, v in os.environ.items() if not k.startswith("LM_") and not AGENT_VAR.match(k)}
    env.update({k: str(v) for k, v in (job.get("env") or {}).items()})
    for k in job.get("unset_env") or []:   # A2 point 5: fenvix-app sets no TMPDIR
        env.pop(k, None)
    cache = os.path.join(P["base"], "cache", cache_tag)
    for k, sub in (("npm_config_cache", "npm"), ("YARN_CACHE_FOLDER", "yarn"), ("npm_config_store_dir", "pnpm"),
                   ("PIP_CACHE_DIR", "pip"), ("UV_CACHE_DIR", "uv"), ("POETRY_CACHE_DIR", "poetry"),
                   ("COREPACK_HOME", "corepack")):
        env[k] = os.path.join(cache, sub)
    env["npm_config_prefix"] = P["npm"]
    path = [os.path.join(P["npm"], "bin")]
    if job.get("python_minor"):
        path.insert(0, os.path.join(P["venv"], "bin"))
        env["VIRTUAL_ENV"] = P["venv"]
    if job.get("node_bin"):
        path.append(job["node_bin"])
    # a declared tool version that another copy earlier on this machine's PATH would shadow (e.g. bun)
    path = list(job.get("path_prepend") or []) + path
    env["PATH"] = os.pathsep.join(path + [env.get("PATH", "")])
    env["CI"] = env.get("CI", "true")
    return env, cache


def reset_tree(job, P, cache):
    """git clean -xdff, fresh venv and npm prefix, empty caches (before each full serial run)."""
    for d in (cache, P["npm"], P["venv"]):
        if os.path.isdir(d):
            shutil.rmtree(d)
    os.makedirs(cache, exist_ok=True)
    os.makedirs(P["npm"], exist_ok=True)
    r = subprocess.run(["git", "-C", P["src"], "clean", "-xdff"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("git clean failed: " + r.stderr.strip()[-200:])
    subprocess.run(["git", "-C", P["src"], "checkout", "-f", job["sha"]], capture_output=True, text=True)
    if job.get("python_minor"):
        r = subprocess.run([job["python_bin"], "-m", "venv", P["venv"]], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("venv failed: " + r.stderr.strip()[-200:])


def run_steps(steps, cwd, env, logp, timeout_s=1800):
    """Run shell steps in order; returns (total wall, per-step list, failed step or None)."""
    total, out = 0.0, []
    for st in steps:
        c = st["run"] if isinstance(st, dict) else st
        wd = os.path.join(cwd, st.get("cwd", "")) if isinstance(st, dict) else cwd
        r = run_detached(["bash", "-eo", "pipefail", "-c", c], wd, env, timeout_s, logp)
        total += r["wall_s"]
        out.append({"cmd": c, "wall_s": r["wall_s"], "exit": r["exit"], "timed_out": r["timed_out"]})
        if r["exit"] != 0:
            return total, out, out[-1]
    return total, out, None


class AppFailed(Exception):
    def __init__(self, reason, line=""):
        super().__init__(reason)
        self.reason, self.line = reason, line


def fail_line(logp):
    lines = [l for l in tail(logp, 60).splitlines() if l.strip()]
    for l in reversed(lines):
        if re.search(r"(?i)error|fail|refused|denied|not found", l):
            return l.strip()[:300]
    return lines[-1].strip()[:300] if lines else ""


def app_ctx(job, P, cache_tag):
    env, cache = build_env(job, P, cache_tag)
    cwd = os.path.join(P["src"], job.get("workdir", ""))
    rt = os.path.join(P["base"], "runner_temp")
    os.makedirs(rt, exist_ok=True)
    env.setdefault("RUNNER_TEMP", rt)
    for k2, v2 in (job.get("env_paths") or {}).items():
        env[k2] = os.path.join(P["base"], v2)
    ctx = {"cwd": cwd, "root": P["src"], "env": env, "cache": "cold", "wrapper": job.get("wrapper", True),
           "toolchain": job.get("toolchain", {}), "cache_dir": cache}
    if job.get("python_minor"):
        ctx["python"] = os.path.join(P["venv"], "bin", "python")
        ctx["xdist_installed"] = job.get("xdist_installed", False)
    return ctx


def with_services(job, P, name, fn):
    logp = os.path.join(P["logs"], f"services-{name}.log")
    infos, err = pg_start(job, name, logp)
    try:
        if err:
            raise AppFailed(f"no Postgres {job.get('pg_major', '?')}" if "postgres" in err.lower() or "pg_" in err else "service failed", err)
        return fn(infos)
    finally:
        pg_stop(infos, logp)


def install_and_prepare(job, P, ctx, kind, k, timed):
    """Install (twice at most) and prepare (twice at most). Returns (install wall, prepare wall, prepare steps)."""
    logp = os.path.join(P["logs"], f"{kind}-{k}.log")
    I = None
    for attempt in (1, 2):
        I, steps, bad = run_steps(job.get("install", []), P["src"], ctx["env"], logp)
        if not bad:
            break
        if attempt == 2:
            raise AppFailed("install fails twice", fail_line(logp))
    for attempt in (1, 2):
        Pw, psteps, bad = run_steps(job.get("prepare", []), P["src"], ctx["env"], logp)
        if not bad:
            return I, Pw, psteps
        if attempt == 2:
            raise AppFailed("prepare fails twice", fail_line(logp))


def cleanup(job, P, ctx, tag):
    """The job's own clean-up commands (containers or processes its prepare steps start), before and after a run;
    their exit codes are ignored (nothing to clean is not an error)."""
    for c in job.get("cleanup", []):
        run_detached(["bash", "-c", c], P["src"], ctx["env"], 300, os.path.join(P["logs"], f"cleanup-{tag}.log"))


def timeout_serial(target):
    G = (target or {}).get("G_s")
    return max(3 * G, 1800) if G else 5400


def save(P, kind, k, rec, ctx):
    rec = finalize(rec, P["app"], kind, k, ctx)
    write_run(os.path.join(P["runs"], f"{kind}-{k}.json"), {k2: v for k2, v in rec.items() if k2 != "log_path"})
    return rec


def write_status(P, failed, reason="", line="", extra=None):
    st = {"failed": failed, "reason": reason, "error_line": line}
    st.update(extra or {})
    write_run(os.path.join(P["runs"], "STATUS.json"), st)


def required_kinds(job, runs_present):
    req = [("serial", k) for k in (1, 2, 3)]
    if job["runner"] == "vitest" and job.get("isolate_control", True):
        req += [("iso" if job.get("vitest_isolate") is False else "noiso", k) for k in (1, 2, 3)]
    if job["runner"] == "pytest":
        req += [("collect", k) for k in (1, 2, 3)] + [("importtime", 1)]
        if not job.get("xdist_incompatible"):
            req += [("par", k) for k in (1, 2, 3)]
    return req


def cmd_app(app):
    P = app_paths(app)
    P["app"] = app
    job = read_json(P["job"])
    target = read_json(P["target"]) or next((a for a in (read_json(os.path.join(HERE, "apps", "TARGET20.json"), {}) or {}).get("apps", [])
                                             if a["app"] == app), {})
    os.makedirs(P["logs"], exist_ok=True)
    os.makedirs(P["runs"], exist_ok=True)
    boot = machine.record()["boot_id"]
    # resume / boot rule
    old = [read_json(p) for p in glob_runs(P)]
    if any(r and r["machine"]["boot_id"] != boot for r in old):
        log(f"{app}: boot id changed; deleting its run files")
        for p in glob_runs(P):
            os.remove(p)
        old = []
    have = {(r["kind"], r["k"]) for r in old if r}
    st = read_json(os.path.join(P["runs"], "STATUS.json"), {})
    if st.get("failed") and st.get("boot_id") == boot:
        log(f"{app}: already failed on this boot: {st['reason']}")
        return
    if job.get("needs_docker") and not docker_ok():
        write_status(P, True, "docker daemon cannot start", tail("/root/dockerd.log", 3).strip(), {"boot_id": boot})
        return
    try:
        _measure_app(app, job, target, P, have)
        write_status(P, False, extra={"boot_id": boot})
    except AppFailed as e:
        log(f"{app}: FAILED {e.reason}: {e.line}")
        write_status(P, True, e.reason, e.line, {"boot_id": boot})


def glob_runs(P):
    import glob
    return [p for p in glob.glob(os.path.join(P["runs"], "*.json")) if not p.endswith("STATUS.json")]


def sub_view(job, sj):
    """The job as one of its sub-jobs sees it (a workflow whose G sums several test jobs, coordinator batch 1)."""
    v = dict(job)
    v["env"] = {**(job.get("env") or {}), **(sj.get("env") or {})}
    for key in ("services", "prepare", "test_args", "cleanup", "install"):
        if key in sj:
            v[key] = sj[key]
    v["subjobs"] = None
    return v


def merge_sub(recs, names):
    """One run record from the sub-jobs' records of one run: phases, walls and collection times summed; tests merged
    (ids prefixed with the sub-job); every sub-job's record kept under `subjobs`."""
    out = {"subjobs": [], "tests": {}, "files": []}
    keys_p = ("install", "prepare", "p4", "p5")
    keys_p3 = ("total", "startup_to_first_file", "launch_to_collection_finished", "in_runner_db_setup", "session_fixtures", "rest")
    ph = {k: 0.0 for k in keys_p}
    p3 = {k: 0.0 for k in keys_p3}
    steps, wall, test_wall, xlast, ex, to = [], 0.0, 0.0, 0.0, 0, False
    for name, r in zip(names, recs):
        for k in keys_p:
            v = r["phases"].get(k)
            ph[k] = None if (v is None or ph[k] is None) else ph[k] + v
        for k in keys_p3:
            v = (r["phases"].get("p3") or {}).get(k)
            p3[k] = None if (v is None or p3[k] is None) else p3[k] + v
        steps += [dict(s, subjob=name) for s in r["phases"].get("prepare_steps") or []]
        test_wall += r["test_wall_s"]
        wall += r.get("wall_s") or r["test_wall_s"]
        x = r.get("xdist_last_collected_s")
        xlast = None if (x is None or xlast is None) else xlast + x
        ex = ex or r["exit"]
        to = to or r.get("timed_out")
        out["tests"].update({f"[{name}] {i}": o for i, o in r["tests"].items()})
        out["subjobs"].append({"name": name, "cmd": r["cmd"], "exit": r["exit"], "timed_out": r.get("timed_out"),
                               "test_wall_s": r["test_wall_s"], "phases": r["phases"],
                               "xdist_last_collected_s": x, "xdist_nodes": r.get("xdist_nodes"),
                               "collected": r.get("collected"), "log_tail": tail(r["log_path"], 40)})
    ph["prepare_steps"] = steps
    ph["p3"] = p3
    ph["isolation"] = None
    last = recs[-1]
    out.update({"phases": ph, "cmd": " ; ".join(f"[{n}] {r['cmd']}" for n, r in zip(names, recs)), "exit": ex,
                "timed_out": to, "test_wall_s": test_wall, "wall_s": wall, "xdist_last_collected_s": xlast,
                "log_tail": last["log_tail"], "pytest_version": last.get("pytest_version"),
                "runner_version": last.get("runner_version"), "started_at": recs[0].get("started_at")})
    return out


def _measure_multi(app, job, target, P, have):
    """A test command made of several sub-jobs run one after the other (each a full reproduction of its GitHub job:
    fresh tree, cold install, its services, its prepare, its pinned test command)."""
    T_serial = timeout_serial(target)
    subs = job["subjobs"]
    names = [s["name"] for s in subs]

    def one(kind, k, timeout_s, full):
        recs, t_end = [], time.monotonic() + timeout_s
        ctx = None
        for sj in subs:
            v = sub_view(job, sj)
            ctx = app_ctx(v, P, f"{kind}-{k}-{sj['name']}" if full else "serial-3")
            if full:
                reset_tree(v, P, ctx["cache_dir"])
            started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

            def body(infos, v=v, ctx=ctx, sj=sj):
                ctx["postgres"] = {"mode": v.get("postgres_mode"), "version": v.get("pg_version"), "services": infos}
                cleanup(v, P, ctx, f"{kind}-{k}-{sj['name']}")
                try:
                    if full:
                        I, Pw, psteps = install_and_prepare(v, P, ctx, kind, k, True)
                    else:
                        I = Pw = None
                        psteps = []
                        keep_svc = kind not in ("collect", "importtime") or sj.get("collect_needs_services")
                        steps = [s for s in v.get("prepare", []) if keep_svc or not (isinstance(s, dict) and s.get("service_step"))]
                        _, psteps, bad = run_steps(steps, P["src"], ctx["env"], os.path.join(P["logs"], f"{kind}-{k}.log"))
                        if bad:
                            raise AppFailed("prepare fails", bad["cmd"])
                    left = max(t_end - time.monotonic(), 1)
                    r = test_command_run(v, ctx, kind, k, left, P["logs"], tag=f"{kind}-{sj['name']}")
                    r["phases"].update({"install": I, "prepare": Pw, "prepare_steps": psteps if full else []})
                    r["wall_s"] = (I or 0) + (Pw or 0) + r["test_wall_s"]
                    r["started_at"] = started
                    return r
                finally:
                    cleanup(v, P, ctx, f"{kind}-{k}-{sj['name']}")
            if kind in ("collect", "importtime") and not sj.get("collect_needs_services"):
                r = body([])
            else:
                r = with_services(v, P, f"{kind}-{k}-{sj['name']}", body)
            recs.append(r)
            if r["timed_out"]:
                break
        rec = merge_sub(recs, names[:len(recs)])
        if not full:
            rec["wall_s"] = rec["test_wall_s"]
        ctx["cache"] = "cold" if full else "warm (reuses serial-3 environment)"
        return save(P, kind, k, rec, ctx), ctx

    serial_recs = []
    for k in (1, 2, 3):
        if ("serial", k) in have:
            serial_recs.append(read_json(os.path.join(P["runs"], f"serial-{k}.json")))
            continue
        rec, _ = one("serial", k, T_serial, True)
        if rec["timed_out"]:
            raise AppFailed(f"serial run exceeds its timeout ({T_serial:.0f} s)", "")
        if not rec["tests"]:
            raise AppFailed("runner cannot start", rec["log_tail"].strip().splitlines()[-1][:300] if rec["log_tail"].strip() else "")
        serial_recs.append(rec)
    walls = [r["test_wall_s"] for r in serial_recs]
    mt = F.med_tests([r["tests"] for r in serial_recs])
    failed = sum(1 for v in mt.values() if v in ("failed", "error"))
    if F.too_many_failed(failed, len(mt)):
        raise AppFailed(f"serial suite does not pass here ({failed} of {len(mt)})", "")

    def extra(kind, k, timeout_s):
        if (kind, k) in have:
            return read_json(os.path.join(P["runs"], f"{kind}-{k}.json"))
        return one(kind, k, timeout_s, False)[0]

    t_coll = max(3 * F.med([r["phases"]["p3"]["launch_to_collection_finished"] or 0 for r in serial_recs]), 600)
    coll = [extra("collect", k, t_coll) for k in (1, 2, 3)]
    extra("importtime", 1, t_coll)
    if job.get("xdist_incompatible"):
        return
    ensure_xdist(job, P, app_ctx(job, P, "serial-3"))
    par = [extra("par", k, 2 * F.med(walls)) for k in (1, 2, 3)]
    ref = F.reference_set([r["tests"] for r in serial_recs])
    ok, _ = F.par_ok(ref, [r["tests"] for r in par], [r["test_wall_s"] for r in par], walls,
                     killed=any(r.get("timed_out") for r in par))
    if not ok:
        for k in (1, 2, 3):
            extra("trunc", k, max(3 * F.med([r["test_wall_s"] for r in coll]), 600))


# ------------------------------------------------------------------ node:test (amendment A2)

def _bin_path(cwd, root):
    """node_modules/.bin of the step's directory and its parents up to the repository root, as `npm run` sets PATH."""
    out, d = [], os.path.abspath(cwd)
    root = os.path.abspath(root)
    while True:
        out.append(os.path.join(d, "node_modules", ".bin"))
        if d == root or d == os.path.dirname(d):
            break
        d = os.path.dirname(d)
    return out


def node_bin_of(env):
    return shutil.which("node", path=env.get("PATH"))


def node_step_run(st, idx, ctx, mode, tag, timeout_s, rundir, check=False):
    """One `node --test` call (A2 point 2) in `mode`, or (check=True) the workflow's own command with only the
    reporter flags replaced (point 7). Returns the step record."""
    os.makedirs(rundir, exist_ok=True)
    out = os.path.join(rundir, f"{tag}.jsonl")
    if os.path.exists(out):
        os.remove(out)
    logp = os.path.join(rundir, f"{tag}.log")
    wd = os.path.join(ctx["root"], st.get("cwd", ""))
    env = dict(ctx["env"])
    env["PATH"] = os.pathsep.join(_bin_path(wd, ctx["root"]) + [env["PATH"]])
    node = node_bin_of(env)
    help_text = NT.node_help(node)
    iso = NT.iso_flag(help_text)
    p = NT.parse_cmd(st["run"], NT.value_opts(help_text))
    version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    bad = NT.type_stripping_problem(p, version)
    if bad:
        raise AppFailed(bad, st["run"])
    mode = mode or p["mode"]          # serial runs: the workflow's own mode
    rec = {"index": idx, "name": st.get("name"), "step": st.get("step"), "cwd": st.get("cwd", ""),
           "workflow_cmd": st["run"], "workflow_mode": p["mode"], "mode": mode, "dropped_flags": p["dropped_flags"],
           "flags": NT.flags(p), "node": version, "iso_flag": iso, "check": check}
    if iso is None:
        rec["iso_unknown"] = f"no isolation control in node {version}"
    if check:
        cmd = NT.check_cmd(p, out)
        rec["mode"] = p["mode"]
    else:
        cmd = NT.pinned(p, iso or ISO_FALLBACK, mode, out)
    rec["cmd"] = cmd
    selected = NT.expand_selection(p, wd, env)
    r = run_detached(["sh", "-c", cmd], wd, env, timeout_s, logp)
    parsed = NT.parse_events(NT.read_lines(out), wd, selected, rec["mode"], r["wall_s"], r["launch_ns"] / 1e6,
                             global_setup=p["global_setup"])
    rec.update({"exit": r["exit"], "timed_out": r["timed_out"], "wall_s": r["wall_s"], "n_selected": len(selected),
                "reporter_file_bytes": os.path.getsize(out) if os.path.exists(out) else None,
                "log_tail": tail(logp, 60), "log_path": logp})
    rec.update(parsed)
    return rec


ISO_FALLBACK = "--experimental-test-isolation"


def node_steps_of(job):
    return [(i, c) for i, c in enumerate([c for c in job["commands"] if c["kind"] == "node_test"], start=1)]


def _node_serial(job, P, ctx, k, T_serial):
    """One full serial run of a node:test job: install, prepare (each step timed), then every command in job order;
    node:test calls in the workflow's own mode (A2 points 2, 3, 5). Every command runs (exit codes recorded)."""
    I, Pw, psteps = install_and_prepare(job, P, ctx, "serial", k, True)
    logp = os.path.join(P["logs"], f"serial-{k}.log")
    others, steps, tests = [], [], {}
    total_cmds, i_node = 0.0, 0
    for c in job["commands"]:
        if c["kind"] == "node_test":
            i_node += 1
            sr = node_step_run(c, i_node, ctx, None, f"serial-{k}-s{i_node}", T_serial, P["logs"])
            steps.append(sr)
            total_cmds += sr["wall_s"]
            tests.update({f"[s{i_node}] {t}": o for t, o in sr["tests"].items()})
        else:
            wd = os.path.join(ctx["root"], c.get("cwd", ""))
            r = run_detached(["bash", "-eo", "pipefail", "-c", c["run"]], wd, ctx["env"], T_serial, logp)
            others.append({"step": c.get("step"), "cmd": c["run"], "cwd": c.get("cwd", ""), "wall_s": r["wall_s"],
                           "exit": r["exit"], "timed_out": r["timed_out"]})
            total_cmds += r["wall_s"]
    others_s = sum(o["wall_s"] for o in others)
    rep = sum(s["wall_s"] for s in steps)
    sum_or_none = lambda key: sum(s["phases"][key] for s in steps) if all(s["phases"].get(key) is not None for s in steps) else None  # noqa: E731
    p3 = {"total": sum(s["phases"]["p3"]["total"] for s in steps)}
    ph = {"install": I, "prepare": Pw, "prepare_steps": psteps, "other_commands": others, "other_commands_s": others_s,
          "P": Pw + others_s, "p3": p3, "p4": sum_or_none("p4"), "p5": sum_or_none("p5"),
          "isolation": sum_or_none("isolation")}
    ex = next((s["exit"] for s in steps if s["exit"] != 0), 0) or next((o["exit"] for o in others if o["exit"] != 0), 0)
    return {"cmd": " ; ".join(f"[s{s['index']}] {s['cmd']}" for s in steps), "exit": ex,
            "timed_out": any(s["timed_out"] for s in steps) or any(o["timed_out"] for o in others),
            "test_wall_s": rep, "wall_s": I + Pw + total_cmds, "phases": ph, "steps": steps, "tests": tests,
            "files": [], "runner_version": steps[0]["node"] if steps else None, "log_tail": tail(logp, 60), "log_path": logp}


def _strip_step(sr):
    return {k: v for k, v in sr.items() if k != "log_path"}


def _measure_node(app, job, target, P, have):
    T_serial = timeout_serial(target)
    serial_recs = [read_json(os.path.join(P["runs"], f"serial-{k}.json")) for k in (1, 2, 3) if ("serial", k) in have]
    for k in (1, 2, 3):
        if ("serial", k) in have:
            continue
        ctx = app_ctx(job, P, f"serial-{k}")
        reset_tree(job, P, ctx["cache_dir"])
        started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        def body(infos, k=k, ctx=ctx):
            ctx["postgres"] = {"mode": job.get("postgres_mode"), "version": job.get("pg_version"), "services": infos}
            cleanup(job, P, ctx, f"serial-{k}")
            try:
                rec = _node_serial(job, P, ctx, k, T_serial)
            finally:
                cleanup(job, P, ctx, f"serial-{k}")
            rec["started_at"] = started
            rec["steps"] = [_strip_step(s) for s in rec["steps"]]
            return save(P, "serial", k, rec, ctx)
        serial_recs.append(with_services(job, P, f"serial-{k}", body))
    mt = F.med_tests([r["tests"] for r in serial_recs])
    failed = sum(1 for v in mt.values() if v in ("failed", "error"))
    if F.too_many_failed(failed, len(mt)):
        raise AppFailed(f"serial suite does not pass here ({failed} of {len(mt)})", "")
    ctx = app_ctx(job, P, "serial-3")   # extra runs reuse serial-3's checkout and install as they stand
    ctx["cache"] = "warm (reuses serial-3 checkout and install)"
    service = [s for s in job.get("prepare", []) if isinstance(s, dict) and s.get("service")]
    for i, st in node_steps_of(job):
        s_walls = [next(s for s in r["steps"] if s["index"] == i)["wall_s"] for r in serial_recs]
        s_tests = [next(s for s in r["steps"] if s["index"] == i)["tests"] for r in serial_recs]
        ref = F.reference_set(s_tests)
        own = next(s for s in serial_recs[0]["steps"] if s["index"] == i)["workflow_mode"]
        runs = [("extra", kk, NT.other_mode(own), False) for kk in (1, 2, 3)] + [("check", 1, own, True)]
        for kind, kk, mode, is_check in runs:
            if (f"{kind}-{i}", kk) in have:
                continue

            def body(infos, kind=kind, kk=kk, mode=mode, is_check=is_check):
                ctx["postgres"] = {"mode": job.get("postgres_mode"), "version": job.get("pg_version"), "services": infos}
                tag = f"{kind}-{i}-{kk}"
                cleanup(job, P, ctx, tag)
                try:
                    _, _, bad = run_steps(service, P["src"], ctx["env"], os.path.join(P["logs"], f"{tag}.log"))
                    if bad:
                        raise AppFailed("service step fails", bad["cmd"][:200])
                    to = 2 * F.med(s_walls) if not is_check else max(3 * F.med(s_walls), 600)
                    sr = node_step_run(st, i, ctx, mode, tag, to, P["logs"], check=is_check)
                finally:
                    cleanup(job, P, ctx, tag)
                if sr["mode"] == "none" and sr["truncated"]:
                    sr["tests_parsed"] = sr["tests"]
                    sr["tests"] = F.truncated_tests(ref)    # A2 point 4: every reference test counts as failed
                rec = {"cmd": sr["cmd"], "exit": sr["exit"], "timed_out": sr["timed_out"], "test_wall_s": sr["wall_s"],
                       "wall_s": sr["wall_s"], "steps": [_strip_step(sr)], "tests": sr["tests"], "files": [],
                       "phases": sr["phases"], "runner_version": sr["node"], "step_index": i,
                       "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                return save(P, f"{kind}-{i}", kk, rec, ctx)
            with_services(job, P, f"{kind}-{i}-{kk}", body)


def _measure_app(app, job, target, P, have):
    if job.get("subjobs"):
        return _measure_multi(app, job, target, P, have)
    if job["runner"] == "node_test":
        return _measure_node(app, job, target, P, have)
    T_serial = timeout_serial(target)
    serial_recs = [read_json(os.path.join(P["runs"], f"serial-{k}.json")) for k in (1, 2, 3) if ("serial", k) in have]
    for k in (1, 2, 3):
        if ("serial", k) in have:
            continue
        ctx = app_ctx(job, P, f"serial-{k}")
        reset_tree(job, P, ctx["cache_dir"])
        started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        def body(infos, k=k, ctx=ctx):
            ctx["postgres"] = {"mode": job.get("postgres_mode"), "version": job.get("pg_version"), "services": infos}
            cleanup(job, P, ctx, f"serial-{k}")
            try:
                return body2(infos, k, ctx)
            finally:
                cleanup(job, P, ctx, f"serial-{k}")

        def body2(infos, k, ctx):
            I, Pw, psteps = install_and_prepare(job, P, ctx, "serial", k, True)
            if job["runner"] == "vitest" and "vitest_isolate" not in job:
                vitest_detect(job, P, ctx)
            rec = None
            for attempt in (1, 2):
                rec = test_command_run(job, ctx, "serial", k, T_serial, P["logs"])
                if rec["timed_out"]:
                    raise AppFailed(f"serial run exceeds its timeout ({T_serial:.0f} s)", fail_line(rec["log_path"]))
                if rec["tests"] or job["runner"] not in ("vitest", "jest", "pytest"):
                    break
                if attempt == 2:
                    raise AppFailed("runner cannot start twice", fail_line(rec["log_path"]))
            rec["phases"].update({"install": I, "prepare": Pw, "prepare_steps": psteps})
            rec["wall_s"] = I + Pw + rec["test_wall_s"]
            rec["started_at"] = started
            if job.get("python_minor"):
                rec["pytest_version"] = rec.get("pytest_version")
            return save(P, "serial", k, rec, ctx)
        serial_recs.append(with_services(job, P, f"serial-{k}", body))
    walls = [r["test_wall_s"] for r in serial_recs]
    mt = F.med_tests([r["tests"] for r in serial_recs])
    failed = sum(1 for v in mt.values() if v in ("failed", "error"))
    if F.too_many_failed(failed, len(mt)):
        raise AppFailed(f"serial suite does not pass here ({failed} of {len(mt)})", "")
    ctx = app_ctx(job, P, "serial-3")   # extra runs reuse serial-3's environment as it stands

    def extra(kind, k, timeout_s, prepare=True):
        if (kind, k) in have:
            return read_json(os.path.join(P["runs"], f"{kind}-{k}.json"))

        def body(infos):
            ctx["postgres"] = {"mode": job.get("postgres_mode"), "version": job.get("pg_version"), "services": infos}
            ctx["cache"] = "warm (reuses serial-3 environment)"
            # the job's own clean-up before and after, as in serial runs (containers a prepare step starts)
            cleanup(job, P, ctx, f"{kind}-{k}")
            try:
                if prepare:
                    _, _, bad = run_steps(job.get("prepare", []), P["src"], ctx["env"], os.path.join(P["logs"], f"{kind}-{k}.log"))
                    if bad:
                        raise AppFailed("prepare fails", bad["cmd"])
                rec = test_command_run(job, ctx, kind, k, timeout_s, P["logs"])
            finally:
                cleanup(job, P, ctx, f"{kind}-{k}")
            rec["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            rec["wall_s"] = rec["test_wall_s"]
            return save(P, kind, k, rec, ctx)
        if kind in ("collect", "importtime"):
            return body([])
        return with_services(job, P, f"{kind}-{k}", body)

    if job["runner"] == "vitest" and job.get("isolate_control", True):
        for k in (1, 2, 3):
            extra("iso" if job.get("vitest_isolate") is False else "noiso", k, 2 * F.med(walls))
    if job["runner"] == "pytest":
        coll = [extra("collect", k, max(3 * F.med([r["phases"]["p3"]["launch_to_collection_finished"] or 0 for r in serial_recs]), 600)) for k in (1, 2, 3)]
        extra("importtime", 1, max(3 * F.med([r["phases"]["p3"]["launch_to_collection_finished"] or 0 for r in serial_recs]), 600))
        if job.get("xdist_incompatible"):
            return
        ensure_xdist(job, P, ctx)
        par = [extra("par", k, 2 * F.med(walls)) for k in (1, 2, 3)]
        ref = F.reference_set([r["tests"] for r in serial_recs])
        ok, _ = F.par_ok(ref, [r["tests"] for r in par], [r["test_wall_s"] for r in par], walls,
                         killed=any(r.get("timed_out") for r in par))
        if not ok:
            for k in (1, 2, 3):
                extra("trunc", k, max(3 * F.med([r["test_wall_s"] for r in coll]), 600))


def vitest_detect(job, P, ctx):
    """A2 point 6: read the resolved Vitest config (and its projects) once, after serial-1's install; the result
    goes into job.json (vitest_isolate True / False / None, lanes, no_lanes_why, the detector's raw output)."""
    out = os.path.join(P["base"], "vitest-detect.json")
    env = dict(ctx["env"])
    if job.get("app_config"):
        env["LM_APP_CONFIG"] = os.path.join(ctx["cwd"], job["app_config"])
    r = run_detached(["node", os.path.join(HERE, "vitest_detect.mjs"), out], ctx["cwd"], env, 300,
                     os.path.join(P["logs"], "vitest-detect.log"))
    raw = read_json(out, {}) or {}
    wf = list(job.get("dropped_flags") or []) + list(job.get("test_args") or [])
    if raw.get("test") is None:
        d = {"isolate": None, "why": "project config not read", "lanes": True, "no_lanes_why": None}
    else:
        d = F.vitest_isolation({"test": raw["test"]}, raw.get("major") or 3, wf, raw.get("projects"),
                               postgres=job.get("postgres_mode") not in (None, "none"))
    job.update({"vitest_isolate": d["isolate"], "vitest_isolation_why": d["why"], "lanes": d["lanes"],
                "no_lanes_why": d["no_lanes_why"], "vitest_detect": {"exit": r["exit"], **raw}})
    with open(P["job"], "w") as f:
        json.dump(job, f, indent=1)


def ensure_xdist(job, P, ctx):
    """pytest-xdist into the app's venv if absent, with pytest pinned by a constraint file."""
    py = ctx["python"]
    r = subprocess.run([py, "-c", "import xdist, sys; print(xdist.__version__)"], capture_output=True, text=True, env=ctx["env"])
    if r.returncode == 0:
        job["xdist_version"] = r.stdout.strip()
        return
    pv = subprocess.run([py, "-c", "import pytest; print(pytest.__version__)"], capture_output=True, text=True, env=ctx["env"]).stdout.strip()
    cons = os.path.join(P["base"], "xdist-constraint.txt")
    with open(cons, "w") as f:
        f.write(f"pytest=={pv}\n")
    logp = os.path.join(P["logs"], "xdist-install.log")
    has_pip = subprocess.run([py, "-m", "pip", "--version"], capture_output=True, env=ctx["env"]).returncode == 0
    inst = [py, "-m", "pip", "install"] if has_pip else ["uv", "pip", "install", "--python", py]   # uv-synced venvs have no pip
    rr = run_detached(inst + ["pytest-xdist", "-c", cons], P["src"], ctx["env"], 1800, logp)
    if rr["exit"] != 0:
        job["xdist_incompatible"] = f"xdist incompatible with pytest {pv}"
        with open(P["job"], "w") as f:
            json.dump(job, f, indent=1)
        raise AppFailed(job["xdist_incompatible"], fail_line(logp))
    job["xdist_version"] = subprocess.run([py, "-c", "import xdist; print(xdist.__version__)"], capture_output=True, text=True, env=ctx["env"]).stdout.strip()
    job.setdefault("notes", "")
    job["notes"] += f" pytest-xdist {job['xdist_version']} installed by the harness for par/trunc."
    with open(P["job"], "w") as f:
        json.dump(job, f, indent=1)


def cmd_fixtures_report(env_notes):
    """Write FIXTURES.md from fixtures/results.json (every attempt, its 3-run values, medians, PASS/FAIL)."""
    res = read_json(os.path.join(FIX, "results.json"), {})
    L = []
    n_pass = sum(1 for v in res.values() if v.get("pass"))
    L.append(f"# Fixtures: {n_pass} of {len(res)} PASS")
    L.append("")
    L.append("All values MEASURED with the harness of `claude/light-measure` (engine not used); medians of 3 runs; each "
             "fixture ran through `measure.py` (`test_command_run`, the same pinned-command, reporter and phase path as "
             "an app). Raw run files: `fixtures/runs/<F>/attempt-<n>/`; summary: `fixtures/results.json`.")
    L.append("")
    L.append(env_notes)
    L.append("")
    for name in sorted(res):
        v = res[name]
        L.append(f"## {name}: {'PASS' if v['pass'] else 'FAIL'} ({len(v['attempts'])} attempt(s))")
        L.append("")
        for a in v["attempts"]:
            m = a["machine"]
            L.append(f"### attempt {a['attempt']}: {'PASS' if a['pass'] else 'FAIL'}")
            L.append("")
            L.append(f"- machine: {m['cpu_model']}, {m['nproc']} vCPU, MemTotal {m['mem_total_kb']} kB, host {m['host']}, boot {m['boot_id']}; commit {a['commit'][:12]}; engine not used")
            L.append(f"- tool versions: runner {a.get('runner_version')}, toolchain {json.dumps(a.get('toolchain'))}")
            for tag, c in a["commands"].items():
                L.append(f"- command `{tag}` (env LM_DELAY_MS per tag): `{c}`; exits {a['exits'][tag]}")
            L.append(f"- expected / tolerance: {a['detail'].get('expected')}")
            L.append("- values:")
            L.append("")
            L.append("```json")
            L.append(json.dumps({k: v2 for k, v2 in a["detail"].items() if k != "expected"}, indent=1))
            L.append("```")
            L.append("")
    with open(os.path.join(HERE, "FIXTURES.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    return n_pass


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "fixtures-report":
        print(cmd_fixtures_report(open(sys.argv[2]).read()))
    elif len(sys.argv) >= 2 and sys.argv[1] == "fixtures":
        cmd_fixtures(sys.argv[2:] or ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"])
    elif len(sys.argv) in (3, 4) and sys.argv[1] == "app":
        if len(sys.argv) == 4 and sys.argv[3] == "--fresh":
            # a harness fix invalidates the app's earlier runs: they are deleted and all its runs measured again
            Pf = app_paths(sys.argv[2])
            for p in glob_runs(Pf) + [os.path.join(Pf["runs"], "STATUS.json")]:
                if os.path.exists(p):
                    os.remove(p)
        cmd_app(sys.argv[2])
    else:
        print(__doc__)
        sys.exit(2)
