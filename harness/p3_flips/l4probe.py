#!/usr/bin/env python3
"""P3 step C/D, time cause (L4): which clock settings clear the cases step B found clearing only at L4.

For every row of rows.jsonl with clears_at == "L4" (or the levels given with --at) (P3b's five L4 cases were run by hand: L4.md), the row's own file set
is run under `--det --det-workers=1` with every control on, once per variant and twice each, on the engine
FENVIX_ENGINE points at (ladder.Ctx.det: tree reset, emptied TMPDIR, runs recorded under <out>/<repo>/runs.jsonl).
A case clears under a variant when both runs give its plain outcome (passed).

Variants (none is a default: each is a flag a run can already pass):
  det   no extra flag (the reference: the case must still fail here to mean anything)
  M2    --det-tick-adapt=0                    fixed tick (no doubling after 1000 reads with no other event)
  M1    --det-tick=100000                     100 us per clock read, adaptive as by default
  C1    --det-tick=100000 --det-tick-adapt=0  100 us per read, fixed
  C2    --det-tick=1000000 --det-tick-adapt=0 1 ms per read, fixed
  M4, M4M2, M4C1  the same with DETJS_EXP_WALL_CONT=1: the wall clock does not restart at the epoch for every test.
        That switch exists only in an experiment build of src/clock.js (wallMs), not in the engine: run these
        variants (--variants M4,M4M2,M4C1) only against such a build.

  PM_WORK=/tmp/pm-p3 FENVIX_ENGINE=<engine> python3 harness/p3_flips/l4probe.py --repo codex-multi-auth \
      --find /tmp/pm-p3/find --out /tmp/pm-p3/l4probe
Writes <out>/<repo>/l4probe.json (per case: per variant the two outcomes and whether it clears).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ladder  # noqa: E402

VARIANTS = [
    ("det", [], {}),
    ("M2", ["--det-tick-adapt=0"], {}),
    ("M1", ["--det-tick=100000"], {}),
    ("C1", ["--det-tick=100000", "--det-tick-adapt=0"], {}),
    ("C2", ["--det-tick=1000000", "--det-tick-adapt=0"], {}),
    ("M4", [], {"DETJS_EXP_WALL_CONT": "1"}),
    ("M4M2", ["--det-tick-adapt=0"], {"DETJS_EXP_WALL_CONT": "1"}),
    ("M4C1", ["--det-tick=100000", "--det-tick-adapt=0"], {"DETJS_EXP_WALL_CONT": "1"}),
]
DEFAULT = ["det", "M2", "M1", "C1", "C2"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--find", required=True, help="the step-B find directory (holds <repo>/cases.json)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--rows", default=os.path.join(HERE, "rows.jsonl"))
    ap.add_argument("--at", default="L4", help="the step-B ladder level the rows clear at (default L4); comma-separated")
    ap.add_argument("--variants", default="", help="comma-separated subset of " + ",".join(v for v, _, _ in VARIANTS) + " (default: the first five)")
    o = ap.parse_args()
    want = set(filter(None, o.variants.split(","))) or set(DEFAULT)
    rows = [json.loads(x) for x in open(o.rows)]
    levels = set(o.at.split(","))
    rows = [r for r in rows if r["repo"] == o.repo and r.get("clears_at") in levels]
    ctx = ladder.Ctx(argparse.Namespace(repo=o.repo, find=o.find))
    ctx.work = os.path.join(o.out, o.repo)
    os.makedirs(ctx.work, exist_ok=True)
    sets = {}
    for r in rows:
        key = tuple(r["set"]["files"])
        sets.setdefault(key, []).append(r["test_id"])
    res = {}
    for files, ids in sets.items():
        h = hashlib.sha1("\n".join(files).encode()).hexdigest()[:10]
        for v, flags, extra in VARIANTS:
            if v not in want:
                continue
            base_env = ctx.env
            ctx.env = {**base_env, **extra}
            try:
                outs = [ctx.det(f"{h}.{v}.r{i}", list(files), flags) for i in (1, 2)]
            finally:
                ctx.env = base_env
            for tid in ids:
                oc = [x["outcomes"].get(tid) for x in outs]
                c = res.setdefault(tid, {"files": list(files), "variants": {}})
                c["variants"][v] = {"outcomes": oc, "clears": all(x == "passed" for x in oc),
                                    "exc": [x["exc"].get(tid) for x in outs], "wall_s": [x["wall_s"] for x in outs]}
            print(f"{h} {v}: " + " ".join(f"{res[t]['variants'][v]['outcomes']}" for t in ids), flush=True)
    out = os.path.join(ctx.work, "l4probe.json")
    if os.path.exists(out):  # earlier variants of the same cases are kept
        old = json.load(open(out)).get("cases", {})
        for tid, c in res.items():
            if tid in old:
                c["variants"] = {**old[tid]["variants"], **c["variants"]}
        res = {**old, **res}
    with open(out, "w") as f:
        json.dump({"repo": o.repo, "engine": ladder.pins.engine_commit(), "cases": res}, f, indent=1)
    n = {v: sum(1 for c in res.values() if c["variants"].get(v, {}).get("clears")) for v, _, _ in VARIANTS if v in want}
    print(json.dumps({"repo": o.repo, "cases": len(res), "clears": n}))


if __name__ == "__main__":
    main()
