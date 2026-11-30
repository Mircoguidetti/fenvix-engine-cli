"""Part A pool, stage 2 driver (PREREG.md sections 2-4): one sequential loop, so a timed run never overlaps an install.
Takes the next stage-1 pass in rank order, installs it (pool_install.py's rule via run_repo.py install), and when it
installs runs S1 at once; S1 in 180-3600 s makes it a pool member (pool/members.csv). Stops at TARGET members.

    python3 pool_select.py TARGET
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys

import pool_install as pi

HERE = pi.HERE
POOL = pi.POOL


def members():
    try:
        with open(os.path.join(POOL, "members.csv")) as fh:
            return [r["repo"] for r in csv.DictReader(fh)]
    except OSError:
        return []


def s1_done():
    try:
        with open(os.path.join(POOL, "skips.csv")) as fh:
            skipped = {r["repo"] for r in csv.DictReader(fh)}
    except OSError:
        skipped = set()
    return skipped | set(members())


def main(target: int):
    while len(members()) < target:
        d = pi.done()
        todo = [(rk, repo) for rk, repo in pi.passes() if repo not in d]
        ready = [(int(r["rank"]), repo) for repo, r in d.items() if r["ok"] == "True" and repo not in s1_done()]
        if ready:
            rk, repo = min(ready)
        elif todo:
            rk, repo = min(todo)
            name = repo.replace("/", "__")
            r = subprocess.run([sys.executable, os.path.join(HERE, "run_repo.py"), "install", name,
                                f"https://github.com/{repo}"], capture_output=True, text=True)
            try:
                res = json.loads(r.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                res = {"ok": False, "reason": f"runner_error:{r.stderr.strip()[-200:]}"}
            pi.append(os.path.join(POOL, "install.csv"), ["rank", "repo", "ok", "reason", "collected", "commit",
                                                          "steps", "install_s"],
                      [rk, repo, res.get("ok"), res.get("reason", ""), res.get("collected", ""), res.get("commit", ""),
                       "+".join(res.get("steps", [])), ""])
            print(rk, repo, "install", res.get("ok"), res.get("reason", res.get("collected")), flush=True)
            if not res.get("ok"):
                pi.append(os.path.join(POOL, "skips.csv"), ["rank", "repo", "stage", "reason"],
                          [rk, repo, "install", res.get("reason")])
                subprocess.run(["rm", "-rf", f"/root/pp/venv/{name}"])
                continue
        else:
            print("no more stage-1 passes", flush=True)
            return
        name = repo.replace("/", "__")
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_repo.py"), "run", name, "S1"],
                           capture_output=True, text=True)
        row = json.loads(r.stdout.strip().splitlines()[-1])
        s = row["wall_s"]
        print(rk, repo, "S1", s, row["status"], row["counts"], flush=True)
        if row["status"] == "timeout" or s > 3600:
            pi.append(os.path.join(POOL, "skips.csv"), ["rank", "repo", "stage", "reason"],
                      [rk, repo, "s1", f"serial_too_long:{round(s)}"])
            subprocess.run(["rm", "-rf", f"/root/pp/venv/{name}"])
        elif s < 180:
            pi.append(os.path.join(POOL, "skips.csv"), ["rank", "repo", "stage", "reason"],
                      [rk, repo, "s1", f"serial_too_short:{round(s)}"])
            subprocess.run(["rm", "-rf", f"/root/pp/venv/{name}"])
        else:
            pi.append(os.path.join(POOL, "members.csv"), ["rank", "repo", "s1_s"], [rk, repo, s])


if __name__ == "__main__":
    main(int(sys.argv[1]))
