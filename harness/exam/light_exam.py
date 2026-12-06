#!/usr/bin/env python3
"""Block F exam (BUILD.md step 4, coordinator 2026-12-05 16:31; new-brain main-eng-review-block-f-build-plan
"Amendment after the build report"): one app, its job through the ``fenvix-light`` binary.

    python3 harness/exam/light_exam.py --suite <name> --bin <fenvix-light> --out <dir> [--resume]

Runs, in this order (each one a whole job from a clean start, as a runner starts):
  serial-1..3   FENVIX_LIGHT unset: install, dbsetup, stop through the binary (today's job, byte for byte, MP-F4)
  light-1..3    FENVIX_LIGHT=step1, and after each job ``fenvix-light build`` (as a runner would; timed apart, outside
                the job wall)
Every job then runs the rest of the suite's prepare steps and the suite's serial test command (the exam's), and the
per-test results of the two arms are compared with the exam's own rules (rules.candidates / rules.differences,
10 extra serial runs of each file with a difference, FENVIX_LIGHT unset). Job time is split as the coordinator
asked: install, database load (dbsetup), rest (checkout, other services, the other prepare steps, the test step).

How a job differs from an engine exam's (job.run_job), each the same in both arms:
  * the checkout is at a fixed path per suite (/srv/lfx/<suite>/src) and npm's prefix and git config live beside it:
    the key holds the root (F-1a), so jobs at different paths could never share a copy, as on a runner whose
    workspace path is fixed;
  * the package caches are the runner's own under an empty HOME (~/.npm, pnpm's store), not the exam's per-run cache
    directories; HOME is GitHub's /home/runner, recreated per job (job_env);
  * PostgreSQL is the light's service: this machine's PostgreSQL 16 binaries started as the image's entrypoint starts
    it (the build session's stand-in, REPORT-F-BUILD section 5), data at /srv/lfx-pg/<suite>/pgdata, removed before
    each job; the suite's other services (Redis) run in Docker as in every exam;
  * GITHUB_EVENT_NAME=push, GITHUB_REPOSITORY, GITHUB_RUN_ID/NUMBER, RUNNER_TRACKING_ID per job (a run without an
    event builds nothing, deviation 8; the run ids are F-1h names).
The store (FENVIX_LIGHT_STORE) is /srv/lfx/<suite>-store, emptied when the exam starts (not with --resume).
Writes <out>/runs/<tag>/{record.json,job.log,status.json,rec/}, <out>/runs/<tag>.report.<ext>, <out>/result.json and
<out>/RESULT.md."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import exam  # noqa: E402
import job  # noqa: E402
import reports  # noqa: E402
import rules  # noqa: E402

N = 3
N_RERUN = exam.N_RERUN if hasattr(exam, "N_RERUN") else 10
LFX = os.environ.get("EXAM_LFX", "/srv/lfx")
PG_BIN = "/usr/lib/postgresql/16/bin"
DROP_CACHE_VARS = ("npm_config_cache", "npm_config_store_dir", "YARN_CACHE_FOLDER", "XDG_CACHE_HOME")


def paths(spec: dict) -> dict:
    w = os.path.join(LFX, spec["name"])
    return {"w": w, "src": os.path.join(w, "src"), "prefix": os.path.join(w, "npm-global"),
            "pgdata": os.path.join(LFX + "-pg", spec["name"], "pgdata"), "store": os.path.join(LFX, spec["name"] + "-store")}


def pg_service(spec: dict) -> dict | None:
    return next((s for s in spec.get("services", []) if s.get("kind") == "postgres"), None)


def other_services(spec: dict) -> dict:
    return {**spec, "services": [s for s in spec.get("services", []) if s.get("kind") != "postgres"]}


def job_json(spec: dict, p: dict, rec_dir: str, home: str) -> dict:
    pg = pg_service(spec)
    steps = [job._step(s) for s in spec.get("prepare", [])]
    pnpm_global = any(" -g " in f" {c} " for c in spec.get("install", []))
    j = {
        "repository": spec["repo"], "root": p["src"], "sha": spec["sha"], "install": list(spec.get("install", [])),
        "home_state": [os.path.join(home, x) for x in (".cache/prisma", ".cache/checkpoint-nodejs", ".config/prisma-nodejs",
                                                       ".cache/prisma-nodejs")],
        "caches": [os.path.join(home, x) for x in (".npm", ".cache/pnpm", ".local/share/pnpm")],
        "setup": [{"run": s["run"], "cwd": s.get("cwd", "")} for s in steps if s.get("db")],
        "record": rec_dir,
    }
    if pnpm_global:
        j["npm_prefix"] = p["prefix"]
    if pg:
        env = pg.get("env") or {}
        j["service"] = {"kind": "postgres", "bin": PG_BIN, "port": 5432, "data": p["pgdata"], "os_user": "postgres",
                        "user": env.get("POSTGRES_USER", "postgres"), "maint_db": env.get("POSTGRES_DB", "postgres"),
                        "image": f"{pg['image']} (stand-in: this machine's PostgreSQL 16 binaries; the image is not run)",
                        "env": env}
    return j


def light_env(spec: dict, p: dict, n: int, light: bool) -> dict:
    for d in (p["prefix"], os.path.join(p["w"], "cache"), os.path.join(p["w"], "gitconfig"), os.path.join(p["w"], "venv")):
        if os.path.isdir(d):
            shutil.rmtree(d)
        elif os.path.exists(d):
            os.remove(d)
    env = job.job_env(spec, p["w"], p["src"])
    for k in DROP_CACHE_VARS:
        env.pop(k, None)
    # job_env makes the npm prefix; a runner has none before the job (an existing prefix is a pre-state miss, D5)
    shutil.rmtree(p["prefix"], ignore_errors=True)
    env.update({"GITHUB_EVENT_NAME": "push", "GITHUB_REPOSITORY": spec["repo"], "GITHUB_RUN_ID": str(7000 + n),
                "GITHUB_RUN_NUMBER": str(n), "RUNNER_TRACKING_ID": f"github_{n}"})
    env.pop("FENVIX_LIGHT", None)
    env.pop("FENVIX_LIGHT_STORE", None)
    if light:
        env["FENVIX_LIGHT"] = "step1"
        env["FENVIX_LIGHT_STORE"] = p["store"]
    return env


def fresh_checkout(spec: dict, p: dict, log) -> int:
    if os.path.exists(p["src"]):
        shutil.rmtree(p["src"])
    os.makedirs(p["w"], exist_ok=True)
    m = job.mirror(spec)
    code = subprocess.run(["git", "clone", "-q", "--no-checkout", m, p["src"]], stdout=log, stderr=subprocess.STDOUT).returncode
    return code or subprocess.run(["git", "-C", p["src"], "checkout", "-q", spec["sha"]], stdout=log,
                                  stderr=subprocess.STDOUT).returncode


def clear_pg(p: dict, binp: str, jj: str, env: dict, log) -> None:
    if os.path.exists(jj):
        subprocess.run([binp, "stop", "--job", jj], env=env, stdout=log, stderr=subprocess.STDOUT)
    if os.path.exists(os.path.dirname(p["pgdata"])):
        shutil.rmtree(os.path.dirname(p["pgdata"]))
    os.makedirs(os.path.dirname(p["pgdata"]))


def hand_over(spec: dict, p: dict, run_dir: str, env: dict, log) -> str | None:
    user = spec.get("test_user")
    if not user:
        return None
    t0 = time.monotonic()
    targets = [p["w"], run_dir]
    if env.get("HOME") == job.RUNNER_HOME:
        targets.append(job.RUNNER_HOME)
    subprocess.run(["chown", "-R", f"{user}:{user}", *targets], check=True)
    shutil.chown(os.path.dirname(run_dir.rstrip("/")), user, user)
    log.write(f"\n[light-exam] checkout and run directory handed to {user} for the test step "
              f"({time.monotonic() - t0:.1f} s, not timed)\n")
    return user


def run_one(spec: dict, binp: str, out: str, tag: str, n: int, light: bool, *, test: bool = True) -> dict:
    p = paths(spec)
    rd = os.path.join(out, "runs", tag)
    if os.path.exists(rd):
        shutil.rmtree(rd)
    rec_dir = os.path.join(rd, "rec")
    os.makedirs(rec_dir)
    log = open(os.path.join(rd, "job.log"), "w")
    ext = "json" if spec["report_format"] == "jest-json" else "xml"
    report = os.path.join(out, "runs", f"{tag}.report.{ext}")
    if os.path.exists(report):
        os.remove(report)
    rec = {"tag": tag, "light": light, "machine": job.machine(), "run_dir": rd, "checkout": p["src"], "phases": {},
           "test_exit": None, "failed_at": None, "report": report, "bin": binp, "exits": {}}
    sub = other_services(spec)
    jj = os.path.join(rec_dir, "JOB.json")
    prev = os.path.join(out, "runs", "_last_job.json")
    env0 = {k: v for k, v in os.environ.items()}
    clear_pg(p, binp, prev if os.path.exists(prev) else jj, env0, log)
    if job.ensure_images(sub, log):
        rec["failed_at"] = "setup: service image pull"
        return finish(rec, log, sub, rd)
    t0 = time.monotonic()
    code = fresh_checkout(spec, p, log)
    rec["phases"]["checkout"] = time.monotonic() - t0
    if code:
        rec["failed_at"] = "checkout"
        return finish(rec, log, sub, rd)
    # CR-1: the customer's job limit (job.job_limit), the same in every arm, recorded
    limit, rec["limit_source"] = job.job_limit(spec, p["src"])
    rec["limit_s"] = limit
    log.write(f"[light-exam] job limit {limit:.0f} s: {rec['limit_source']}\n")
    env = light_env(spec, p, n, light)
    json.dump(job_json(spec, p, rec_dir, env["HOME"]), open(jj, "w"), indent=1)
    shutil.copy(jj, prev)
    t0 = time.monotonic()
    code = job.start_services(sub, log)
    rec["phases"]["setup"] = time.monotonic() - t0
    if code:
        rec["failed_at"] = "setup"
        return finish(rec, log, sub, rd)
    for phase, cmd in (("install", f"{shlex.quote(binp)} install --job {shlex.quote(jj)}"),
                       ("db_load", f"{shlex.quote(binp)} dbsetup --job {shlex.quote(jj)}")):
        if phase == "db_load" and not pg_service(spec):
            continue
        c, dt = job.sh(cmd, p["src"], env, log, limit, info=rec)
        rec["phases"][phase] = dt
        rec["exits"][phase] = c
        if c:
            rec["failed_at"] = phase
            return finish(rec, log, sub, rd, binp, jj, env)
    total = 0.0
    for s in map(job._step, spec.get("prepare", [])):
        if s.get("db"):
            continue
        c, dt = job.sh(s["run"], os.path.join(p["src"], s.get("cwd", "")), env, log, limit, info=rec)
        total += dt
        if c and s.get("nonfatal"):
            rec.setdefault("nonfatal_failed", []).append({"run": s["run"], "exit": c})
            continue
        if c:
            rec["phases"]["prepare_rest"] = total
            rec["failed_at"] = f"prepare: {s['run'][:200]}"
            return finish(rec, log, sub, rd, binp, jj, env)
    rec["phases"]["prepare_rest"] = total
    rec["env_light"] = env.get("FENVIX_LIGHT")
    rec["_env"] = env
    if not test:
        rec["prepared_only"] = True
        log.close()
        json.dump({k: v for k, v in rec.items() if k != "_env"}, open(os.path.join(rd, "record.json"), "w"), indent=1)
        return rec
    user = hand_over(spec, p, rd, env, log)
    rec["test_user"] = user
    full, _ = exam.serial_cmd(spec, report)
    os.makedirs(os.path.dirname(report), exist_ok=True)
    if user:
        shutil.chown(os.path.dirname(report), user, user)
    c, dt = job.sh(job.launch(spec, full), os.path.join(p["src"], spec.get("workdir", "")), env, log, limit, user, info=rec)
    rec["phases"]["test"] = dt
    rec["test_exit"] = c
    return finish(rec, log, sub, rd, binp, jj, env, build=light)


def finish(rec, log, sub, rd, binp=None, jj=None, env=None, build=False) -> dict:
    rec.pop("_env", None)
    if binp and jj:
        t0 = time.monotonic()
        c = subprocess.run([binp, "stop", "--job", jj], env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        rec["phases"]["stop"] = time.monotonic() - t0
        rec["exits"]["stop"] = c
    rec["wall"] = sum(rec["phases"].values())
    job.stop_services(sub)
    if build and rec["failed_at"] is None:
        # the test step ran as the suite's test user, who now owns the checkout: the build (root, as the job's steps)
        # resets it with git, which refuses a tree another user owns ("dubious ownership"; backenly light-1,
        # 2026-12-05: no copy was built). The checkout is given back first (not timed).
        if rec.get("test_user"):
            subprocess.run(["chown", "-R", "root:root", os.path.dirname(rec["checkout"])], check=False)
        log.write("\n[light-exam] fenvix-light build (after the job; outside the job wall)\n")
        log.flush()
        t0 = time.monotonic()
        with open(os.path.join(rd, "build.out"), "w") as bo:
            c = subprocess.run([binp, "build", "--job", jj], env=env, stdout=bo, stderr=subprocess.STDOUT).returncode
        rec["build_s"] = time.monotonic() - t0
        rec["exits"]["build"] = c
    if binp and jj:
        with open(os.path.join(rd, "status.json"), "w") as so:
            subprocess.run([binp, "status", "--job", jj], env=env, stdout=so, stderr=subprocess.DEVNULL)
    log.close()
    json.dump(rec, open(os.path.join(rd, "record.json"), "w"), indent=1)
    return rec


def results(spec: dict, rec: dict) -> dict:
    base = os.path.join(rec["checkout"], spec.get("workdir", ""))
    return reports.read(spec["report_format"], rec["report"], base) if os.path.exists(rec["report"]) else {}


def reruns_of(spec: dict, binp: str, out: str, files: list[str]) -> dict:
    """10 extra serial runs of each file, FENVIX_LIGHT unset, on one more prepared job's checkout (the fixed path is
    reused by every job, so no earlier checkout is kept); a fresh service and the db steps (dbsetup, switch off)
    before each run, as job.rerun_file does."""
    if not files:
        return {}
    prep = run_one(spec, binp, out, "rerun-prep", 99, False, test=False)
    if prep["failed_at"]:
        print(f"[light-exam] rerun preparation failed at {prep['failed_at']}", file=sys.stderr)
        return {}
    p = paths(spec)
    env = light_env_keep(spec, p, 99)
    jj = os.path.join(prep["run_dir"], "rec", "JOB.json")
    sub = other_services(spec)
    ext = "json" if spec["report_format"] == "jest-json" else "xml"
    out_runs = {}
    for f in files:
        out_runs[f] = []
        for k in range(1, N_RERUN + 1):
            d = os.path.join(out, "reruns", f.replace("/", "__"), str(k))
            os.makedirs(d, exist_ok=True)
            rep = os.path.join(d + f".report.{ext}")
            log = open(os.path.join(d, "job.log"), "w")
            subprocess.run([binp, "stop", "--job", jj], env=env, stdout=log, stderr=subprocess.STDOUT)
            shutil.rmtree(os.path.dirname(p["pgdata"]), ignore_errors=True)
            os.makedirs(os.path.dirname(p["pgdata"]))
            job.start_services(sub, log)
            c, _ = job.sh(f"{shlex.quote(binp)} dbsetup --job {shlex.quote(jj)}", p["src"], env, log, 3600)
            user = hand_over(spec, p, d, env, log) if not c else None
            if user:
                shutil.chown(os.path.dirname(rep), user, user)
            if not c:
                job.sh(job.launch(spec, exam.one_file_cmd(spec, rep, f)), os.path.join(p["src"], spec.get("workdir", "")),
                       env, log, 3600, user)
            log.close()
            job.stop_services(sub)
            base = os.path.join(p["src"], spec.get("workdir", ""))
            out_runs[f].append(reports.read(spec["report_format"], rep, base) if os.path.exists(rep) else {})
    subprocess.run([binp, "stop", "--job", jj], env=env)
    return out_runs


def light_env_keep(spec: dict, p: dict, n: int) -> dict:
    """The job environment without resetting the prepared tree's prefix and caches (re-runs on a prepared checkout)."""
    env = job.job_env(spec, p["w"] + "-rerun-env", p["src"])
    for k in DROP_CACHE_VARS:
        env.pop(k, None)
    env.update({"GITHUB_EVENT_NAME": "push", "GITHUB_REPOSITORY": spec["repo"], "GITHUB_RUN_ID": str(7000 + n),
                "GITHUB_RUN_NUMBER": str(n), "RUNNER_TRACKING_ID": f"github_{n}",
                "NPM_CONFIG_PREFIX": p["prefix"]})
    env["PATH"] = env["PATH"].replace(os.path.join(p["w"] + "-rerun-env", "npm-global", "bin"), os.path.join(p["prefix"], "bin"))
    env.pop("FENVIX_LIGHT", None)
    return env


def status_line(rd: str) -> dict:
    try:
        return json.load(open(os.path.join(rd, "status.json")))
    except Exception:
        return {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True)
    ap.add_argument("--bin", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args(argv)
    spec = exam.load_suite(a.suite)
    out = os.path.abspath(a.out)
    binp = os.path.abspath(a.bin)
    os.makedirs(os.path.join(out, "runs"), exist_ok=True)
    p = paths(spec)
    if not a.resume and os.path.exists(p["store"]):
        shutil.rmtree(p["store"])
    os.makedirs(p["store"], exist_ok=True)
    bin_sha = subprocess.run(["git", "-C", os.path.dirname(os.path.dirname(os.path.dirname(binp))), "rev-parse", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
    json.dump({"suite": spec["_path"], "bin": binp, "bin_commit": bin_sha, "argv": sys.argv,
               "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, open(os.path.join(out, "invocation.json"), "w"), indent=1)
    recs = {}
    for arm, light in (("serial", False), ("light", True)):
        for i in range(1, N + 1):
            tag = f"{arm}-{i}"
            rp = os.path.join(out, "runs", tag, "record.json")
            if a.resume and os.path.exists(rp) and json.load(open(rp)).get("test_exit") is not None:
                recs[tag] = json.load(open(rp))
                print(f"[light-exam] reuse {tag}", flush=True)
                continue
            print(f"[light-exam] {tag} (FENVIX_LIGHT={'step1' if light else 'unset'}) {time.strftime('%H:%M:%SZ', time.gmtime())}", flush=True)
            recs[tag] = run_one(spec, binp, out, tag, i + (N if light else 0), light)
            r = recs[tag]
            print(f"[light-exam] {tag}: failed_at {r['failed_at']} test_exit {r['test_exit']} wall {r['wall']:.1f} s "
                  f"phases { {k: round(v, 1) for k, v in r['phases'].items()} } build {r.get('build_s')}", flush=True)
    sres = [results(spec, recs[f"serial-{i}"]) for i in range(1, N + 1)]
    lres = [results(spec, recs[f"light-{i}"]) for i in range(1, N + 1)]
    cand = rules.candidates(sres, lres)
    files = sorted({rules.file_of(t) for t in cand["outcome"]})
    rr = reruns_of(spec, binp, out, files)
    d = rules.differences(cand, rr)
    walls = {arm: [recs[f"{arm}-{i}"]["wall"] if recs[f"{arm}-{i}"]["failed_at"] is None else None for i in range(1, N + 1)]
             for arm in ("serial", "light")}

    def split(r):
        ph = r["phases"]
        rest = sum(v for k, v in ph.items() if k not in ("install", "db_load"))
        return {"install": ph.get("install"), "db_load": ph.get("db_load"), "rest": rest}
    res = {
        "suite": spec["name"], "app": f"{spec['repo']}@{spec['sha']}", "bin": binp, "bin_commit": bin_sha,
        "machine": job.machine(),
        "tests_per_run": {"serial": [len(x) for x in sres], "light": [len(x) for x in lres]},
        "tests_compared": cand["compared"], "differences": d["differences"], "unstable": d["unstable"],
        "missing": d["missing"], "count": d["count"], "serial_variable": cand["serial_variable"],
        "test_exits": {arm: [recs[f"{arm}-{i}"]["test_exit"] for i in range(1, N + 1)] for arm in ("serial", "light")},
        "failed_at": {arm: [recs[f"{arm}-{i}"]["failed_at"] for i in range(1, N + 1)] for arm in ("serial", "light")},
        "walls": walls, "median": {k: rules.median(v) for k, v in walls.items()},
        "phase_split": {f"{arm}-{i}": split(recs[f"{arm}-{i}"]) for arm in ("serial", "light") for i in range(1, N + 1)},
        "build_s": [recs[f"light-{i}"].get("build_s") for i in range(1, N + 1)],
        "status": {f"{arm}-{i}": status_line(recs[f"{arm}-{i}"]["run_dir"]) for arm in ("serial", "light") for i in range(1, N + 1)},
        "rerun_files": files,
    }
    json.dump(res, open(os.path.join(out, "result.json"), "w"), indent=1)
    print(f"[light-exam] {spec['name']}: compared {cand['compared']}, differences {len(d['differences'])}, missing "
          f"{len(d['missing'])}, unstable {len(d['unstable'])}; walls {walls}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
