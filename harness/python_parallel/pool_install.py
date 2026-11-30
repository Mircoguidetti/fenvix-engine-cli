"""Part A pool, stage 2a (PREREG.md sections 2-3): install the stage-1 passes in rank order (untimed), as stage 1
reports them in pool/walk.log, until TARGET repositories installed. Results: pool/install.csv; failures also go to
pool/skips.csv (stage "install").

    python3 pool_install.py TARGET
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
POOL = os.path.join(HERE, "pool")


def passes():
    out = []
    try:
        with open(os.path.join(POOL, "walk.log")) as fh:
            for line in fh:
                m = re.match(r"(\d+) (\S+) (\S+\.ya?ml)$", line.strip())
                if m:
                    out.append((int(m.group(1)), m.group(2)))
    except OSError:
        pass
    return out


def done():
    try:
        with open(os.path.join(POOL, "install.csv")) as fh:
            return {r["repo"]: r for r in csv.DictReader(fh)}
    except OSError:
        return {}


def append(path, header, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(header)
        w.writerow(row)


def main(target: int):
    while True:
        d = done()
        ok = sum(1 for r in d.values() if r["ok"] == "True")
        if ok >= target:
            return
        todo = [(rk, repo) for rk, repo in passes() if repo not in d]
        if not todo:
            walking = subprocess.run(["pgrep", "-f", "pool_walk.py"], capture_output=True).returncode == 0
            if not walking:
                return
            time.sleep(30)
            continue
        rk, repo = min(todo)
        name = repo.replace("/", "__")
        t0 = time.perf_counter()
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_repo.py"), "install", name,
                            f"https://github.com/{repo}"], capture_output=True, text=True)
        try:
            res = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            res = {"ok": False, "reason": f"runner_error:{r.stderr.strip()[-200:]}"}
        append(os.path.join(POOL, "install.csv"), ["rank", "repo", "ok", "reason", "collected", "commit", "steps",
                                                   "install_s"],
               [rk, repo, res.get("ok"), res.get("reason", ""), res.get("collected", ""), res.get("commit", ""),
                "+".join(res.get("steps", [])), round(time.perf_counter() - t0, 1)])
        if not res.get("ok"):
            append(os.path.join(POOL, "skips.csv"), ["rank", "repo", "stage", "reason"],
                   [rk, repo, "install", res.get("reason")])
            subprocess.run(["rm", "-rf", f"/root/pp/venv/{name}"])  # disk: the failed venv is not needed
        print(rk, repo, res.get("ok"), res.get("reason", res.get("collected")), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]))
