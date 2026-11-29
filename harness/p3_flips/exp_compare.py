#!/usr/bin/env python3
"""P3 option builds against the final engine (founder D1 = A, 2026-11-28): what each option clears and what it breaks.

  python3 harness/p3_flips/exp_compare.py <option> [--work /tmp/pm-p3]

Reads the base find ($work/find-f/<repo>/flips.json: the final engine 65874de1) and the option's ($work/find-x/<option>/
<repo>/flips.json, same plain runs, its own two --det runs) for codex-multi-auth and ironcurtain, and prints per
repository: the counts, the base cases the option clears (with their step-B cause from rows.jsonl), the cases it adds
(a test the base passes in both --det runs that the option fails, or any other new case), and the six-repo AC3 table
(harness/det_host_values/proof.py over trunk = base, branch = option) when both wall views exist.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPOS = ["codex-multi-auth", "ironcurtain"]
KINDS = ["flips", "mixed_in_det", "skipped_in_det", "absent_in_det"]


def cases(path):
    d = json.load(open(path))
    out = {}
    for k in KINDS:
        for t in d.get(k) or []:
            out[t if isinstance(t, str) else t["id"]] = k
    return d, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("option")
    ap.add_argument("--work", default=os.environ.get("PM_WORK", "/tmp/pm-p3"))
    o = ap.parse_args()
    rows = {(r["repo"], r["test_id"]): r for r in map(json.loads, open(os.path.join(HERE, "rows.jsonl")))}
    print(f"# option {o.option} against the base (final engine)\n")
    for repo in REPOS:
        bp, xp = f"{o.work}/find-f/{repo}/flips.json", f"{o.work}/find-x/{o.option}/{repo}/flips.json"
        if not os.path.exists(xp):
            print(f"## {repo}: no find for {o.option} yet\n")
            continue
        bd, base = cases(bp)
        xd, opt = cases(xp)
        print(f"## {repo}\n")
        print("| | flips | mixed | skipped in --det | absent | --det counts (run 1) |")
        print("|---|---|---|---|---|---|")
        for name, d in (("base", bd), (o.option, xd)):
            print(f"| {name} | {d['n_flips']} | {d['n_mixed_in_det']} | {d['n_skipped_in_det']} | {d['n_absent_in_det']} | {d['det_counts'][0]} |")
        cleared = sorted(set(base) - set(opt))
        added = sorted(set(opt) - set(base))
        print(f"\ncleared by {o.option}: {len(cleared)}")
        for t in cleared:
            r = rows.get((repo, t))
            print(f"- `{t}` ({base[t]}; step B: {r['reason'] if r else 'not a step-B row'})")
        print(f"\nnew under {o.option}: {len(added)}")
        for t in added:
            print(f"- `{t}` ({opt[t]})")
        print()
    vb, vx = f"{o.work}/p1/wall", f"{o.work}/p1/wall"
    view = f"{o.work}/p1/wall/view-{o.option}"
    have = False
    for tag, rset in (("x1", ["nestjs-pino", "agentsys", "claudekit", "sqlectron", "ironcurtain"]), ("x3", ["codex-multi-auth"])):
        for repo in rset:
            b, x = f"{vb}/{tag}-base/{repo}/run", f"{vx}/{tag}-{o.option}/{repo}/run"
            # 3 reps of a repository whose 1-rep wall ratio missed (exp_measure.sh wall3b) replace its 1-rep reading
            b3, x3 = f"{vb}/x3b-base/{repo}/run", f"{vx}/x3b-{o.option}/{repo}/run"
            if os.path.isdir(b3) and os.path.isdir(x3):
                b, x = b3, x3
            if os.path.isdir(b) and os.path.isdir(x):
                os.makedirs(f"{view}/{repo}", exist_ok=True)
                for name, tgt in (("trunk", b), ("branch", x)):
                    p = f"{view}/{repo}/{name}"
                    if os.path.islink(p):
                        os.unlink(p)
                    os.symlink(tgt, p)
                have = True
    if have:
        print("## six-repo proof / wall (trunk = base, branch = option)\n")
        r = subprocess.run([sys.executable, os.path.join(HERE, "..", "det_host_values", "proof.py"), view],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(r.stdout)


if __name__ == "__main__":
    main()
