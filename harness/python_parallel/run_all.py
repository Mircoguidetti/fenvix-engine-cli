"""Part A: the remaining runs for every pool member, one repository at a time (PREREG.md section 4):
P1 E1 S2 P2 E2 S3 P3 E3 (timed), then SDET (untimed) and verify. Resumable: a run already in results/ is skipped."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ["P1", "E1", "S2", "P2", "E2", "S3", "P3", "E3", "SDET"]


def have(name):
    p = os.path.join(HERE, "results", f"{name}.jsonl")
    if not os.path.exists(p):
        return set()
    with open(p) as fh:
        return {json.loads(line)["run"] for line in fh if line.strip()}


with open(os.path.join(HERE, "pool", "members.csv")) as fh:
    repos = [r["repo"] for r in csv.DictReader(fh)]
for repo in repos:
    name = repo.replace("/", "__")
    for rid in ORDER:
        if rid in have(name):
            continue
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_repo.py"), "run", name, rid],
                           capture_output=True, text=True)
        row = json.loads(r.stdout.strip().splitlines()[-1])
        print(name, rid, row["wall_s"], row["status"], row["exit"], row["counts"], flush=True)
    if not os.path.exists(os.path.join(HERE, "results", "verify", f"{name}.json")):
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_repo.py"), "verify", name],
                           capture_output=True, text=True)
        print(name, "verify", r.stdout.strip()[-300:], r.stderr.strip()[-300:], flush=True)
