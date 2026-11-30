#!/usr/bin/env python3
"""Part A runs (PREREG section 4) for one Node repository of harness/parallel_measure/specs.json, at W cores:
serial x3 (runner, one file at a time), plain parallel x10, engine x10 (engine serial S_i + engine parallel P_i + verify),
sharding N=2 and N=4 x10 (shards one after another, each serial inside). Per-test outcomes of every run are stored
gzip'ed under OUT/<repo>/, one line per run appended to OUT/rows.jsonl. Resumable: (repo, arm, cores, run) rows that
exist are skipped.

Uses the helpers of the engine checkout's harness/parallel_measure/measure.py (tree reset, vitest ids reporter, runner
JSON parsing, trace parsing, timing), so the engine run is the checkout's own (ENGINE below).

Usage: parta.py --engine /home/user/fx-eng --name drydock --cores 4 --out harness/advantage_hunt/parta
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--cores", type=int, default=4)
ap.add_argument("--out", required=True)
ap.add_argument("--timeout", type=int, default=7200)
ap.add_argument("--arms", default="serial,plain,engine,shard2,shard4")
ap.add_argument("--runs", type=int, default=10)
o = ap.parse_args()

sys.path.insert(0, os.path.join(o.engine, "harness", "parallel_measure"))
import measure as M  # noqa: E402

SPEC = json.load(open(os.path.join(o.engine, "harness", "parallel_measure", "specs.json")))[o.name]
cwd = os.path.expandvars(SPEC["dir"])
out = os.path.abspath(os.path.join(o.out, o.name))
os.makedirs(out, exist_ok=True)
rows_f = os.path.join(os.path.abspath(o.out), "rows.jsonl")
log = os.path.join(out, "runs.log")
env = {k: v for k, v in os.environ.items() if k not in M.VOLATILE}
env.update({k: os.path.expandvars(v) for k, v in SPEC.get("env", {}).items()})
env = M.tmp_env(env, M.run_tmpdir(o.name))
runner = SPEC["runner"]
args = SPEC.get("args", [])
assert runner in ("vitest", "jest"), runner
W = o.cores
ENGINE_COMMIT = M.engine_commit()
fenvix = [os.path.expandvars(SPEC.get("python") or SPEC["fenvix_python"]), "-m", "detpy.fenvix"]

direct = ["npx", "--no-install", runner] + (["run"] if runner == "vitest" else []) + args
one = ["--no-file-parallelism"] if runner == "vitest" else ["--runInBand"]


def reporters(tag):
    f = f"{out}/{tag}.runner.json"
    if runner == "vitest":
        return ["--reporter=default", "--reporter=json", f"--outputFile.json={f}",
                f"--reporter={os.path.join(cwd, M.REPORTER_IN_REPO)}"], f
    return ["--json", f"--outputFile={f}"], f


done = set()
if os.path.exists(rows_f):
    for line in open(rows_f):
        r = json.loads(line)
        done.add((r["repo"], r["arm"], r["cores"], r["run"]))


def clean():
    M.reset_tree(cwd, SPEC)
    b = M.build_after_reset(cwd, SPEC.get("build"), env, log)
    if runner == "vitest":
        M.place_reporter(cwd)
    return b


def store(tag, oc):
    with gzip.open(f"{out}/{tag}.outcomes.json.gz", "wt") as f:
        json.dump(oc, f, sort_keys=True)
    for ext in (".runner.json", ".ids.json"):
        p = f"{out}/{tag}{ext}"
        if os.path.exists(p):
            os.remove(p)


def row(arm, run, r, tag, **extra):
    line = {"repo": o.name, "commit": SPEC.get("commit"), "runner": runner, "arm": arm, "cores": W, "run": run,
            "engine_commit": ENGINE_COMMIT, "cpu_model": M.CPU_MODEL, "nproc": M.NPROC, "host": M.HOST,
            "container_boot": M.CONTAINER_BOOT, "outcomes": f"{o.name}/{tag}.outcomes.json.gz",
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **r, **extra}
    with open(rows_f, "a") as f:
        f.write(json.dumps(line) + "\n")
    print(json.dumps({k: line.get(k) for k in ("repo", "arm", "cores", "run", "exit", "wall_s", "tests")}), flush=True)


def runner_run(tag, extra_args):
    clean()
    rep, f = reporters(tag)
    cmd = direct + extra_args + rep
    r, text = M.run(cmd, cwd, {**env, "PM_IDS_OUT": f"{out}/{tag}.ids.json"}, log, o.timeout)
    oc = M.runner_outcomes(f, cwd)
    r["cmd"] = " ".join(cmd)
    return r, oc


arms = o.arms.split(",")
if "serial" in arms:
    for i in range(1, 4):
        if (o.name, "serial", W, i) in done:
            continue
        tag = f"serial{i}"
        r, oc = runner_run(tag, one)
        store(tag, oc)
        row("serial", i, r, tag, tests=len(oc))

for i in range(1, o.runs + 1):
    if "plain" in arms and (o.name, "plain", W, i) not in done:
        tag = f"plain{i}w{W}"
        r, oc = runner_run(tag, [f"--maxWorkers={W}"] + (["--fileParallelism"] if runner == "vitest" else []))
        store(tag, oc)
        row("plain", i, r, tag, tests=len(oc))
    for n in (2, 4):
        arm = f"shard{n}"
        if arm not in arms or (o.name, arm, W, i) in done:
            continue
        merged, walls, exits, cmds = {}, [], [], []
        for k in range(1, n + 1):
            tag = f"{arm}r{i}s{k}"
            r, oc = runner_run(tag, one + [f"--shard={k}/{n}"])
            walls.append(r["wall_s"])
            exits.append(r["exit"])
            cmds.append(r["cmd"])
            merged.update(oc)
            for ext in (".runner.json", ".ids.json"):
                p = f"{out}/{tag}{ext}"
                if os.path.exists(p):
                    os.remove(p)
        tag = f"{arm}r{i}"
        store(tag, merged)
        row(arm, i, {"exit": max(exits), "wall_s": round(sum(walls), 2), "shard_walls_s": walls,
                     "slowest_shard_s": max(walls), "cmd": " ;; ".join(cmds)}, tag, tests=len(merged), shards=n)
    if "engine" in arms and (o.name, "engine", W, i) not in done:
        base = ["node", M.DETJS, runner] + (["run"] if runner == "vitest" else []) + args
        S, P = f"{out}/S{i}.jsonl", f"{out}/P{i}w{W}.jsonl"
        clean()
        scmd = base + ["--det", "--det-workers=1", f"--det-trace={S}"] + (M.epoch_args(f"{out}/S1.jsonl") if i > 1 else [])
        rs, _ = M.run(scmd, cwd, env, log, o.timeout)
        clean()
        pcmd = base + ["--det", f"--det-workers={W}", f"--det-trace={P}"] + M.epoch_args(S)
        rp, _ = M.run(pcmd, cwd, env, log, o.timeout)
        clean()
        vcmd = fenvix + ["verify", S, P, "--json"]
        rv, text = M.run(vcmd, cwd, env, log, o.timeout)
        try:
            rep = json.loads(text[text.index("{"):])
        except ValueError:
            rep = {"unparsed": text[-2000:]}
        _, ts = M.trace_tests(S)
        _, tp = M.trace_tests(P)
        status = {t["nodeid"]: t.get("status") for t in rep.get("tests", [])}
        eng = {k: {"outcome": v[0], "serial_outcome": ts.get(k, (None,))[0], "status": status.get(k)} for k, v in tp.items()}
        with gzip.open(f"{out}/verify{i}w{W}.json.gz", "wt") as f:
            json.dump(rep, f)
        for p in (S, P):
            if os.path.exists(p):
                with open(p, "rb") as a, gzip.open(p + ".gz", "wb") as b:
                    b.write(a.read())
        if i > 1 and os.path.exists(P):
            os.remove(P)
        if i > 1 and os.path.exists(S):
            os.remove(S)  # S1 kept (epoch source)
        tag = f"engine{i}w{W}"
        store(tag, eng)
        row("engine", i, {"exit": rp["exit"], "wall_s": round(rp["wall_s"] + rv["wall_s"], 2), "par_s": rp["wall_s"],
                          "verify_s": rv["wall_s"], "engine_serial_s": rs["wall_s"], "engine_serial_exit": rs["exit"],
                          "busy_before_pct": rp.get("busy_before_pct"), "cmd": " ".join(pcmd),
                          "verify_cmd": " ".join(vcmd), "serial_cmd": " ".join(scmd)}, tag,
            tests=len(eng), summary=rep.get("summary"))
print("done", o.name, flush=True)
