"""Wave 2 pool (plan item 1): dbsc candidates -> hits/q7.jsonl.

Source: `git show 85b36b24:harness/db_serial_count/results/candidates.jsonl` (branch claude/db-serial-count).
Keeps rows with a postgres pair of the 10 runner terms (pytest, jest, vitest, node --test, npm test, pnpm test,
yarn test, tox, nox, make test), drops names already in q1-q6 (lowercase), writes the dbsc spelling.
Usage: python3 import_pool.py
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REV = "85b36b24"
SRC = "harness/db_serial_count/results/candidates.jsonl"
TERMS = ("pytest", "jest", "vitest", "node --test", "npm test", "pnpm test", "yarn test", "tox", "nox", "make test")
PAIRS = {f"postgres x {t}" for t in TERMS}


def select(rows, seen_lower):
    out, seen = [], set(seen_lower)
    for d in rows:
        pairs = [p for p in d.get("pairs") or [] if p in PAIRS]
        if not pairs or d["repo"].lower() in seen:
            continue
        seen.add(d["repo"].lower())
        out.append({"repo": d["repo"], "pairs": pairs, "paths": d.get("paths") or [], "source": f"dbsc@{REV}"})
    return out


def main():
    p = subprocess.run(["git", "show", f"{REV}:{SRC}"], capture_output=True, text=True, cwd=HERE)
    if p.returncode != 0:
        sys.stderr.write(p.stderr)
        sys.exit(p.returncode)
    rows = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
    seen = set()
    for f in sorted(glob.glob(os.path.join(HERE, "hits", "q[1-6].jsonl"))):
        seen |= {json.loads(l)["repo"].lower() for l in open(f) if l.strip()}
    out = select(rows, seen)
    with open(os.path.join(HERE, "hits", "q7.jsonl"), "w") as f:
        for d in out:
            f.write(json.dumps(d) + "\n")
    print(f"dbsc rows {len(rows)}; q1-q6 names {len(seen)}; q7 written {len(out)}")


if __name__ == "__main__":
    main()
