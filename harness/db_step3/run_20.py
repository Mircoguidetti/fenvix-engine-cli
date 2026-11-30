#!/usr/bin/env python3
"""Part A runner: the 20 DB-bound suites, 3 serial runs then 3 plain-parallel runs, no engine.

Rules: harness/db_step3/PREREG.md (verbatim from the spec). One repository at a time.
Per-repository job reproduction lives in harness/db_step3/repos/<owner>__<name>.json:

  repo, kind (pytest|django|jest|mocha|go), sha (recorded at clone), wd (job working directory),
  services: [{name, image, env, ports, args?, cmd?, ready?}]  -- fresh containers before every run
  env: {...}                     -- job env (workflow + job + test step), $WORK expands to the clone dir
  setup: [shell]                 -- once per repository (install steps of the job)
  before_each: [shell]           -- after fresh services, before each run (the job's migration steps)
  test: "shell with {args}"      -- the job's test command; {args} receives serial/parallel + report flags
  does_not_run: "reason"         -- set when the job cannot be reproduced (secret, install failure)

Outputs: runs/<slug>/<run>.json = {"run", "wall_s", "exit", "tests": {id: passed|failed|skipped|error}}
plus runs/<slug>/<run>.log (last 2000 lines) and runs/<slug>/meta.json.

Usage: run_20.py [--only SLUG] [--setup-only] [--no-commit]
"""
import argparse
import json
import os
import re
import shlex
import signal
import socket
import statistics
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
WORK = Path(os.environ.get("DB3_WORK", "/home/user/db3work"))
SERIAL_TIMEOUT_S = 180 * 60
RUNS = ["serial-1", "serial-2", "serial-3", "parallel-1", "parallel-2", "parallel-3"]

SERIAL_ARGS = {
    "pytest": "{noxdist} --junitxml={xml}",
    "django": "--parallel 1",
    "jest": "--runInBand --reporters=default --reporters=jest-junit",
    "mocha": "--reporter mocha-junit-reporter --reporter-options mochaFile={xml}",
    "go": "-p 1 -json",
}
PARALLEL_ARGS = {
    "pytest": "-n 4 --junitxml={xml}",
    "django": "--parallel 4",
    "jest": "--maxWorkers=4 --reporters=default --reporters=jest-junit",
    "mocha": "--parallel --jobs 4 --reporter mocha-junit-reporter --reporter-options mochaFile={xml}",
    "go": "-p 4 -json",
}


def sh(cmd, cwd, env, log, timeout=None):
    """Run a shell command in its own process group; return (exit, wall_s, timed_out)."""
    t0 = time.monotonic()
    log.write(f"\n$ {cmd}\n")
    log.flush()
    p = subprocess.Popen(["bash", "-o", "pipefail", "-c", cmd], cwd=cwd, env=env, stdout=log,
                         stderr=subprocess.STDOUT, start_new_session=True)
    timed_out = False
    try:
        rc = p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        rc = 124
    return rc, time.monotonic() - t0, timed_out


def docker(*args, check=True):
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=check)


class InfraError(RuntimeError):
    """Docker daemon unreachable: a fault of this machine, never a does_not_run."""


def ensure_docker():
    for _ in range(3):
        if subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
            return
        subprocess.Popen("setsid nohup dockerd >/home/user/db3work/dockerd.log 2>&1 &", shell=True)
        for _ in range(30):
            time.sleep(2)
            if subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
                return
    raise InfraError("docker daemon not reachable")


def stop_services(slug):
    ids = docker("ps", "-aq", "--filter", f"label=db3={slug}", check=False).stdout.split()
    if ids:
        docker("rm", "-f", "-v", *ids, check=False)


def wait_tcp(port, deadline):
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", int(port)), timeout=2):
                return True
        except OSError:
            time.sleep(1)
    return False


def start_services(slug, services, log):
    ensure_docker()
    stop_services(slug)
    for s in services:
        cmd = ["run", "-d", "--label", f"db3={slug}", "--name", f"db3-{slug.lower()}-{s['name']}"]
        for k, v in (s.get("env") or {}).items():
            cmd += ["-e", f"{k}={v}"]
        for p in s.get("ports") or []:
            cmd += ["-p", f"127.0.0.1:{p}" if ":" in str(p) else f"127.0.0.1:{p}:{p}"]
        cmd += s.get("args") or []
        cmd += [s["image"]] + (s.get("cmd") or [])
        r = docker(*cmd, check=False)
        log.write(f"docker {' '.join(cmd)} -> {r.returncode} {r.stdout.strip()} {r.stderr.strip()}\n")
        if r.returncode != 0:
            raise RuntimeError(f"service {s['name']} did not start: {r.stderr.strip()[-300:]}")
    deadline = time.monotonic() + 600
    for s in services:
        name = f"db3-{slug.lower()}-{s['name']}"
        if "postgres" in s["image"] or "pgvector" in s["image"] or "postgis" in s["image"]:
            env = s.get("env") or {}
            user = env.get("POSTGRES_USER", "postgres")
            db = env.get("POSTGRES_DB", user)
            # TCP inside the container only answers after the init restart.
            while time.monotonic() < deadline:
                r = docker("exec", "-e", f"PGPASSWORD={env.get('POSTGRES_PASSWORD', '')}", name, "psql", "-h",
                           "127.0.0.1", "-U", user, "-d", db, "-tAc", "select 1", check=False)
                if r.stdout.strip() == "1":
                    break
                time.sleep(1)
            else:
                raise RuntimeError(f"postgres {name} not ready in 600 s")
        elif s.get("ready"):
            while time.monotonic() < deadline:
                r = subprocess.run(["bash", "-c", s["ready"]], capture_output=True)
                if r.returncode == 0:
                    break
                time.sleep(2)
            else:
                raise RuntimeError(f"service {name} not ready in 600 s: {s['ready']}")
        else:
            for p in s.get("ports") or []:
                host = str(p).split(":")[0]
                if not wait_tcp(host, deadline):
                    raise RuntimeError(f"service {name} port {host} not open")
            time.sleep(s.get("settle_s", 3))


def build_env(cfg, clone):
    env = dict(os.environ)
    env.update({"CI": "true", "GITHUB_ACTIONS": "true", "RUNNER_TEMP": str(WORK / "runner_temp"),
                "GITHUB_WORKSPACE": str(clone), "PYTHONUNBUFFERED": "1", "FORCE_COLOR": "0"})
    venv = WORK / "venvs" / clone.name
    if (venv / "bin").exists():
        env["VIRTUAL_ENV"] = str(venv)
        env["PATH"] = f"{venv / 'bin'}:{env['PATH']}"
    for k, v in (cfg.get("env") or {}).items():
        env[k] = str(v).replace("$WORK", str(clone))
    for p in cfg.get("path_prepend") or []:
        env["PATH"] = p.replace("$WORK", str(clone)) + ":" + env["PATH"]
    (WORK / "runner_temp").mkdir(parents=True, exist_ok=True)
    return env


def parse_junit(path):
    tests = {}
    rank = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}
    for f in sorted(Path(path).parent.glob(Path(path).name)) if "*" in str(path) else [Path(path)]:
        if not f.exists():
            continue
        root = ET.parse(f).getroot()
        for tc in root.iter("testcase"):
            tid = f"{tc.get('classname', '')}::{tc.get('name', '')}"
            if tc.find("failure") is not None:
                o = "failed"
            elif tc.find("error") is not None:
                o = "error"
            elif tc.find("skipped") is not None:
                o = "skipped"
            else:
                o = "passed"
            if tid not in tests or rank[o] > rank[tests[tid]]:
                tests[tid] = o
    return tests


def parse_go_json(path):
    tests = {}
    for line in Path(path).read_text(errors="replace").splitlines():
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("Test") and ev.get("Action") in ("pass", "fail", "skip"):
            tests[f"{ev['Package']}::{ev['Test']}"] = {"pass": "passed", "fail": "failed", "skip": "skipped"}[ev["Action"]]
    return tests


def first_error_line(log_path, test_id):
    name = test_id.split("::")[-1]
    lines = Path(log_path).read_text(errors="replace").splitlines()
    for i, l in enumerate(lines):
        if name in l and re.search(r"(FAILED|ERROR|FAIL|failed|Error)", l):
            for j in range(i, min(i + 60, len(lines))):
                if re.match(r"^\s*E\s+|Error:|Exception|assert", lines[j]):
                    return lines[j].strip()[:240]
            return l.strip()[:240]
    return ""


def tail_file(p, n=2000):
    lines = Path(p).read_text(errors="replace").splitlines()
    if len(lines) > n:
        Path(p).write_text("[... truncated to last %d lines ...]\n" % n + "\n".join(lines[-n:]) + "\n")


def run_one(cfg, slug, clone, run, timeout_s, outdir):
    kind = cfg["kind"]
    cwd = clone / cfg.get("wd", "")
    xml = WORK / "junit" / slug / f"{run}.xml"
    xml.parent.mkdir(parents=True, exist_ok=True)
    for old in xml.parent.glob(f"{run}*.xml"):
        old.unlink()
    env = build_env(cfg, clone)
    log_path = outdir / f"{run}.log"
    with open(log_path, "w") as log:
        start_services(slug, cfg.get("services") or [], log)
        for c in cfg.get("before_each") or []:
            rc, _, _ = sh(c, cwd, env, log, timeout=1800)
            if rc != 0:
                raise RuntimeError(f"before_each failed (exit {rc}): {c}")
        args = (SERIAL_ARGS if run.startswith("serial") else PARALLEL_ARGS)[kind]
        if kind == "pytest":
            noxdist = "-p no:xdist" if cfg.get("xdist_installed") else ""
            args = args.format(noxdist=noxdist, xml=xml)
        elif kind == "mocha":
            args = args.format(xml=xml)
        elif kind == "jest":
            env["JEST_JUNIT_OUTPUT_FILE"] = str(xml)
        elif kind == "django":
            env["DB3_JUNIT_XML"] = str(xml)
        if cfg.get("args_override", {}).get(run.split("-")[0]):
            args = cfg["args_override"][run.split("-")[0]].format(xml=xml)
        cmd = cfg["test"].replace("{args}", args)
        if kind == "go":
            cmd = f"({cmd}) > {shlex.quote(str(xml))}.jsonl"
        rc, wall, timed_out = sh(cmd, cwd, env, log, timeout=timeout_s)
        log.write(f"\n[db3] exit={rc} wall_s={wall:.1f} timed_out={timed_out}\n")
        for c in cfg.get("after_each") or []:
            sh(c, cwd, env, log, timeout=600)
    stop_services(slug)
    if kind == "go":
        tests = parse_go_json(f"{xml}.jsonl")
        with open(log_path, "a") as log:
            for line in Path(f"{xml}.jsonl").read_text(errors="replace").splitlines():
                try:
                    ev = json.loads(line)
                    if ev.get("Output"):
                        log.write(ev["Output"])
                except json.JSONDecodeError:
                    log.write(line + "\n")
    elif kind == "django":
        tests = parse_junit(xml.parent / f"{run}*.xml") if not xml.exists() else parse_junit(xml)
        if not tests:
            tests = parse_junit(str(xml.parent / "django-out" / run / "*.xml"))
    else:
        tests = parse_junit(xml)
    tail_file(log_path)
    res = {"run": run, "wall_s": round(wall, 1), "exit": rc, "timed_out": timed_out, "tests": tests}
    (outdir / f"{run}.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    print(f"  {run}: exit={rc} wall={wall:.0f}s tests={len(tests)} "
          f"failed={sum(1 for v in tests.values() if v in ('failed', 'error'))} timed_out={timed_out}", flush=True)
    return res


def verdict(results):
    """E1 verbatim: broken = a test passing in all 3 serial runs that fails in >=1 parallel run,
    or a parallel run not finishing within 3x the serial median."""
    serial = [results[r] for r in RUNS[:3]]
    par = [results[r] for r in RUNS[3:]]
    smed = statistics.median(r["wall_s"] for r in serial)
    ids = set().union(*(r["tests"] for r in serial + par))
    stable = {t for t in ids if all(r["tests"].get(t) == "passed" for r in serial)}
    unstable = sorted(t for t in ids if t in set().union(*(r["tests"] for r in serial)) and t not in stable)
    breaking = []
    for t in sorted(stable):
        for r in par:
            if r["tests"].get(t) != "passed":
                breaking.append((t, r["run"], r["tests"].get(t, "missing")))
                break
    timeouts = [r["run"] for r in par if r.get("timed_out")]
    v = "broken" if breaking or timeouts else "parallel_ok"
    return {"verdict": v, "serial_median_s": smed, "parallel_median_s": statistics.median(r["wall_s"] for r in par),
            "breaking": breaking, "parallel_timeouts": timeouts, "serial_unstable": unstable,
            "stable_count": len(stable)}


def git_commit(paths, msg):
    subprocess.run(["git", "add", *map(str, paths)], cwd=REPO_ROOT, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=REPO_ROOT).returncode != 0:
        subprocess.run(["git", "commit", "-qm", msg], cwd=REPO_ROOT, check=True)
        for i in range(4):
            if subprocess.run(["git", "push", "-q", "origin", "HEAD"], cwd=REPO_ROOT).returncode == 0:
                break
            time.sleep(2 ** (i + 1))


def do_repo(cfg_path, args):
    cfg = json.loads(cfg_path.read_text())
    slug = cfg_path.stem
    clone = WORK / slug
    outdir = HERE / "runs" / slug
    outdir.mkdir(parents=True, exist_ok=True)
    if all((outdir / f"{r}.json").exists() for r in RUNS):
        print(f"{slug}: all 6 run files present, skipped (resume)")
        return
    meta_p = outdir / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    meta.update({"repo": cfg["repo"], "sha": subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, capture_output=True,
                                                             text=True).stdout.strip(), "kind": cfg["kind"]})
    if cfg.get("does_not_run"):
        meta["status"] = "does_not_run"
        meta["reason"] = cfg["does_not_run"]
        meta_p.write_text(json.dumps(meta, indent=1) + "\n")
        print(f"{slug}: does_not_run: {cfg['does_not_run']}")
        if not args.no_commit:
            git_commit([outdir, cfg_path], f"db-step3 A: {slug} does_not_run")
        return
    print(f"{slug}: start", flush=True)
    env = build_env(cfg, clone)
    if not meta.get("setup_ok"):
        with open(outdir / "setup.log", "w") as log:
            for c in cfg.get("setup") or []:
                rc, wall, _ = sh(c, clone / cfg.get("wd", ""), build_env(cfg, clone), log, timeout=3600)
                if rc != 0:
                    tail_file(outdir / "setup.log")
                    meta.update({"status": "does_not_run", "reason": f"setup failed (exit {rc}): {c}"})
                    meta_p.write_text(json.dumps(meta, indent=1) + "\n")
                    print(f"{slug}: setup failed: {c}")
                    return
        tail_file(outdir / "setup.log")
        meta["setup_ok"] = True
        meta_p.write_text(json.dumps(meta, indent=1) + "\n")
    if args.setup_only:
        return
    if cfg["kind"] == "pytest":
        env = build_env(cfg, clone)
        probe = cfg.get("python_probe", "python")
        r = subprocess.run(f"{probe} -c 'import xdist,sys;print(xdist.__version__)'", shell=True, cwd=clone / cfg.get("wd", ""),
                           env=env, capture_output=True, text=True)
        cfg["xdist_installed"] = meta.get("xdist_preinstalled", r.returncode == 0)
        meta.setdefault("xdist_preinstalled", r.returncode == 0)
    results = {}
    for run in RUNS:
        p = outdir / f"{run}.json"
        if p.exists():
            results[run] = json.loads(p.read_text())
            continue
        if run.startswith("serial"):
            timeout = SERIAL_TIMEOUT_S
        else:
            if meta.get("status") == "does_not_run":
                break
            timeout = 3 * statistics.median(results[r]["wall_s"] for r in RUNS[:3])
            if cfg["kind"] == "pytest" and not meta.get("xdist_version"):
                with open(outdir / "setup.log", "a") as log:
                    if not meta["xdist_preinstalled"]:
                        sh(cfg.get("install_xdist", "pip install pytest-xdist"), clone / cfg.get("wd", ""), env, log, 900)
                r = subprocess.run(f"{cfg.get('python_probe', 'python')} -c 'import xdist;print(xdist.__version__)'", shell=True,
                                   cwd=clone / cfg.get("wd", ""), env=env, capture_output=True, text=True)
                meta["xdist_version"] = r.stdout.strip() or f"import failed: {r.stderr.strip()[-200:]}"
                meta_p.write_text(json.dumps(meta, indent=1) + "\n")
                cfg["xdist_installed"] = True
        attempts = 0
        while True:
            attempts += 1
            try:
                res = run_one(cfg, slug, clone, run, timeout, outdir)
            except InfraError as e:
                print(f"  {run}: infrastructure error, stopping (not a verdict): {e}", flush=True)
                sys.exit(3)
            except RuntimeError as e:
                stop_services(slug)
                print(f"  {run}: harness/setup error: {e}", flush=True)
                if attempts < 2:
                    continue
                meta.update({"status": "does_not_run", "reason": f"{run}: {e}"})
                break
            # A serial run that fails for setup reasons (no test outcome at all) gets a second attempt.
            if run.startswith("serial") and not res["tests"] and attempts < 2:
                print(f"  {run}: no test outcome, attempt 2", flush=True)
                (outdir / f"{run}.json").unlink()
                continue
            if run.startswith("serial") and not res["tests"]:
                (outdir / f"{run}.json").unlink()
                meta.update({"status": "does_not_run", "reason": f"{run}: no test outcome after 2 attempts (exit {res['exit']}), see {run}.log"})
            break
        meta_p.write_text(json.dumps(meta, indent=1) + "\n")
        if meta.get("status") == "does_not_run":
            break
        results[run] = res
    if len(results) == 6:
        v = verdict(results)
        meta.update({"status": v["verdict"], **{k: v[k] for k in v if k != "verdict"}})
        if v["breaking"]:
            t, run, _ = v["breaking"][0]
            meta["first_breaking_error"] = first_error_line(outdir / f"{run}.log", t)
    meta_p.write_text(json.dumps(meta, indent=1) + "\n")
    print(f"{slug}: {meta.get('status')}", flush=True)
    if not args.no_commit:
        git_commit([outdir, cfg_path], f"db-step3 A: {slug} {meta.get('status')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--setup-only", action="store_true")
    ap.add_argument("--no-commit", action="store_true")
    args = ap.parse_args()
    order = [l.split("https://github.com/")[1].split(" ")[0].replace("/", "__")
             for l in (HERE / "PREREG.md").read_text().splitlines() if re.match(r"^\d+\. https://github.com/", l)]
    for slug in order:
        if args.only and args.only != slug:
            continue
        p = HERE / "repos" / f"{slug}.json"
        if not p.exists():
            print(f"{slug}: no config yet")
            continue
        do_repo(p, args)


if __name__ == "__main__":
    main()
