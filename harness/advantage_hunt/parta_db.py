#!/usr/bin/env python3
"""Part A for the 3 database-bound pytest suites (PREREG 4.1-4.2): serial x3, plain parallel (pytest-xdist -n W) x10,
sharding N=2 and N=4 x10 (test files sorted by path, file k to shard k mod N, each shard its own database and Redis db),
engine arm NOT AVAILABLE (no per-lane Postgres at 028dfbf6). Per-test outcomes from --junitxml. Before every run the
working tree is reset (`git checkout -- . && git clean -fdq`, ignored files such as the venv kept), the suite's
databases are dropped and re-created, and Redis is flushed. Rows go to OUT/rows.jsonl (same schema as parta.py).

Usage: parta_db.py --name RetryRail --cores 4 --out harness/advantage_hunt/parta
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ap = argparse.ArgumentParser()
ap.add_argument("--name", required=True)
ap.add_argument("--cores", type=int, default=4)
ap.add_argument("--out", required=True)
ap.add_argument("--runs", type=int, default=10)
ap.add_argument("--timeout", type=int, default=3 * 3600)
ap.add_argument("--arms", default="serial,plain,shard2,shard4")
o = ap.parse_args()

DB = "/root/pm/db"
SPECS = {
    "RetryRail": {"repo": "https://github.com/abhinavrathee/RetryRail", "root": f"{DB}/RetryRail",
                  "cwd": f"{DB}/RetryRail", "cmd": ["uv", "run", "--frozen", "pytest"], "owner": "retryrail",
                  "db": "retryrail_test",
                  "env": lambda db, r: {"RETRYRAIL_TEST_DATABASE_URL":
                                        f"postgresql+psycopg://retryrail:ci-only-password@localhost:5432/{db}"},
                  "ci": "uv run pytest --cov=retryrail (coverage left out in every arm)"},
    "TradingOS-2.0": {"repo": "https://github.com/Ashfaque386/TradingOS-2.0", "root": f"{DB}/TradingOS-2.0",
                      "cwd": f"{DB}/TradingOS-2.0/backend", "cmd": ["/root/pm/venv/tradingos/bin/python", "-m",
                                                                    "pytest", "-q"], "owner": "tradingos",
                      "db": "tradingos_test", "keep": ["backend/config"],
                      "env": lambda db, r: {"DATABASE_URL": f"postgresql+asyncpg://tradingos:tradingos@localhost:5432/{db}",
                                            "REDIS_URL": f"redis://localhost:6379/{r}"},
                      "ci": "pytest -q --cov=src ... (coverage left out in every arm)"},
    "mpmv": {"repo": "https://github.com/bertalan/mpmv", "root": f"{DB}/mpmv", "cwd": f"{DB}/mpmv",
             "cmd": ["uv", "run", "--frozen", "pytest", "-m", "unit or integration"], "owner": "mpmv", "db": "mpmv",
             "env": lambda db, r: {"DJANGO_SETTINGS_MODULE": "mpmv.settings.test",
                                   "DATABASE_URL": f"postgres://mpmv@localhost:5432/{db}"},
             "ci": "uv run pytest -n auto --dist loadgroup -m 'unit or integration', 4 CI shards (MPMV_TEST_SHARD): "
                   "its CI is parallel today, not serial"},
}
S = SPECS[o.name]
W = o.cores
out = os.path.abspath(os.path.join(o.out, o.name))
os.makedirs(out, exist_ok=True)
rows_f = os.path.join(os.path.abspath(o.out), "rows.jsonl")
log = os.path.join(out, "runs.log")
HEAD = subprocess.run(["git", "-C", S["root"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
CPU = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "")
BOOT = open("/proc/sys/kernel/random/boot_id").read().strip()


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def reset(dbs):
    keep = []
    for k in S.get("keep", []):
        keep += ["-e", k]
    sh(["git", "-C", S["root"], "checkout", "--", "."])
    sh(["git", "-C", S["root"], "clean", "-fdq"] + keep)
    for db in dbs:
        for pre in ("", "test_"):
            sh(["su", "postgres", "-c", f"dropdb --if-exists --force {pre}{db}"])
        sh(["su", "postgres", "-c", f"createdb -O {S['owner']} {db}"])
    sh(["redis-cli", "FLUSHALL"])


def busy():
    def rd():
        v = list(map(int, open("/proc/stat").readline().split()[1:]))
        return sum(v), v[3] + v[4]
    t0, i0 = rd()
    time.sleep(1)
    t1, i1 = rd()
    return round(100 * (1 - (i1 - i0) / max(1, t1 - t0)), 1)


def junit(path):
    oc = {}
    if not os.path.exists(path):
        return oc
    for tc in ET.parse(path).getroot().iter("testcase"):
        k = f"{tc.get('classname')}::{tc.get('name')}"
        st = "passed"
        for ch in tc:
            if ch.tag in ("failure", "error"):
                st = "failed"
                break
            if ch.tag == "skipped":
                st = "skipped"
        if k in oc and oc[k] != st:  # an error in teardown after a pass: failed wins
            st = "failed" if "failed" in (st, oc[k]) else st
        oc[k] = st
    return oc


def run_pytest(tag, extra, dbsuffix="", redis=0):
    xml = f"{out}/{tag}.junit.xml"
    env = {**os.environ, **S["env"](S["db"] + dbsuffix, redis)}
    for v in ("PYTEST_ADDOPTS", "CI", "GITHUB_ACTIONS"):
        env.pop(v, None)
    cmd = S["cmd"] + ["-p", "no:cacheprovider", f"--junitxml={xml}"] + extra
    b = busy()
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=S["cwd"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           errors="replace", timeout=o.timeout)
        code, text = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e:
        code, text = 124, (e.output or "") if isinstance(e.output, str) else ""
    dt = round(time.time() - t0, 2)
    with open(log, "a") as f:
        f.write(f"\n$ (cd {S['cwd']} && {' '.join(cmd)})  # exit {code}, {dt} s\n{text[-6000:]}\n")
    oc = junit(xml)
    if os.path.exists(xml):
        os.remove(xml)
    return {"exit": code, "wall_s": dt, "busy_before_pct": b, "noisy": b > 80, "cmd": " ".join(cmd)}, oc


def store(tag, oc):
    with gzip.open(f"{out}/{tag}.outcomes.json.gz", "wt") as f:
        json.dump(oc, f, sort_keys=True)


def row(arm, run, r, tag, **extra):
    line = {"repo": o.name, "commit": HEAD, "runner": "pytest", "arm": arm, "cores": W, "run": run,
            "engine_commit": None, "engine": "NOT AVAILABLE (per-lane Postgres not at 028dfbf6)", "cpu_model": CPU,
            "nproc": os.cpu_count(), "container_boot": BOOT, "outcomes": f"{o.name}/{tag}.outcomes.json.gz",
            "ci": S["ci"], "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **r, **extra}
    with open(rows_f, "a") as f:
        f.write(json.dumps(line) + "\n")
    print(json.dumps({k: line.get(k) for k in ("repo", "arm", "run", "exit", "wall_s", "tests")}), flush=True)


done = set()
if os.path.exists(rows_f):
    for line in open(rows_f):
        r = json.loads(line)
        done.add((r["repo"], r["arm"], r["cores"], r["run"]))

arms = o.arms.split(",")
if "serial" in arms:
    for i in range(1, 4):
        if (o.name, "serial", W, i) in done:
            continue
        reset([S["db"]])
        r, oc = run_pytest(f"serial{i}", ["-p", "no:xdist"])
        store(f"serial{i}", oc)
        row("serial", i, r, f"serial{i}", tests=len(oc))

files = None
for i in range(1, o.runs + 1):
    if "plain" in arms and (o.name, "plain", W, i) not in done:
        reset([S["db"]])
        r, oc = run_pytest(f"plain{i}w{W}", ["-n", str(W)])
        store(f"plain{i}w{W}", oc)
        row("plain", i, r, f"plain{i}w{W}", tests=len(oc))
    for n in (2, 4):
        arm = f"shard{n}"
        if arm not in arms or (o.name, arm, W, i) in done:
            continue
        if files is None:
            reset([S["db"]])
            p = subprocess.run(S["cmd"] + ["--collect-only", "-q", "-p", "no:cacheprovider", "-p", "no:xdist"],
                               cwd=S["cwd"], env={**os.environ, **S["env"](S["db"], 0)}, capture_output=True, text=True)
            files = sorted({ln.split("::", 1)[0] for ln in p.stdout.splitlines() if "::" in ln})
            with open(f"{out}/collected_files.json", "w") as f:
                json.dump(files, f)
        shards = [[f for j, f in enumerate(files) if j % n == k] for k in range(n)]
        reset([f"{S['db']}_s{k + 1}" for k in range(n)])
        merged, walls, exits, cmds = {}, [], [], []
        for k in range(n):
            r, oc = run_pytest(f"{arm}r{i}s{k + 1}", ["-p", "no:xdist"] + shards[k], dbsuffix=f"_s{k + 1}", redis=k + 1)
            walls.append(r["wall_s"])
            exits.append(r["exit"])
            cmds.append(r["cmd"][:300] + f" ... ({len(shards[k])} files)")
            merged.update(oc)
        store(f"{arm}r{i}", merged)
        row(arm, i, {"exit": max(exits), "wall_s": round(sum(walls), 2), "shard_walls_s": walls,
                     "slowest_shard_s": max(walls), "cmd": " ;; ".join(cmds)}, f"{arm}r{i}", tests=len(merged), shards=n)
print("done", o.name, flush=True)
