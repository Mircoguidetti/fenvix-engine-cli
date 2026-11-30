"""Part A pool, stage 1 (PREREG.md section 2): walk the saved search pages in order and keep a repository when one
workflow file under .github/workflows/ mentions `pytest` and none of postgres, mysql, redis, mongo, services:.

    python3 harness/python_parallel/pool_walk.py PAGE_JSON... > /dev/null

Writes pool/workflow_pass.csv (rank, repo, workflow file) and appends stage-1 skips to pool/skips.csv. Reads each
repository's workflow files with a shallow sparse git clone; the files that mention pytest are saved under pool/workflows/<owner>__<repo>/ for audit.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
POOL = os.path.join(HERE, "pool")
DB_WORDS = ("postgres", "mysql", "redis", "mongo", "services:")


def check(full: str):
    """(workflow file that passes | None, reason when None). Reads the default branch's .github/workflows through a
    shallow sparse git clone (the REST API is not available to this session for repositories it has not attached)."""
    import shutil
    import tempfile

    tmp = tempfile.mkdtemp(prefix="wf-")
    try:
        r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse",
                            f"https://github.com/{full}", tmp + "/r"], capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            return None, "clone_failed"
        subprocess.run(["git", "-C", tmp + "/r", "sparse-checkout", "set", "--no-cone", "/.github/workflows/*"],
                       capture_output=True, text=True, timeout=300)
        wdir = os.path.join(tmp, "r", ".github", "workflows")
        names = sorted(n for n in (os.listdir(wdir) if os.path.isdir(wdir) else []) if n.endswith((".yml", ".yaml")))
        if not names:
            return None, "no_workflows_dir"
        save = os.path.join(POOL, "workflows", full.replace("/", "__"))
        os.makedirs(save, exist_ok=True)
        seen_pytest_db = []
        for n in names:
            try:
                with open(os.path.join(wdir, n), encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            low = text.lower()
            if "pytest" not in low:
                continue
            shutil.copy(os.path.join(wdir, n), os.path.join(save, n))
            bad = [w for w in DB_WORDS if w in low]
            if not bad:
                return n, None
            seen_pytest_db.append(f"{n}:{bad[0]}")
        if seen_pytest_db:
            return None, "db_service:" + ";".join(seen_pytest_db)
        return None, "no_workflow_with_pytest"
    except subprocess.TimeoutExpired:
        return None, "clone_timeout"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(pages: list[str]) -> None:
    rows, skips = [], []
    rank = 0
    for p in pages:
        with open(p) as fh:
            items = json.load(fh)["items"]
        for it in items:
            rank += 1
            full = it["full_name"]
            wf, why = check(full)
            if wf:
                rows.append((rank, full, wf, it.get("default_branch", "")))
            else:
                skips.append((rank, full, "workflow", why))
            print(rank, full, wf or why, file=sys.stderr, flush=True)
    with open(os.path.join(POOL, "workflow_pass.csv"), "a", newline="") as fh:
        w = csv.writer(fh)
        if fh.tell() == 0:
            w.writerow(["rank", "repo", "workflow", "default_branch"])
        w.writerows(rows)
    path = os.path.join(POOL, "skips.csv")
    with open(path, "a", newline="") as fh:
        w = csv.writer(fh)
        if fh.tell() == 0:
            w.writerow(["rank", "repo", "stage", "reason"])
        w.writerows(skips)


if __name__ == "__main__":
    main(sys.argv[1:])
