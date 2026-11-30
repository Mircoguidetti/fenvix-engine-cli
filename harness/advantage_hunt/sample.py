#!/usr/bin/env python3
"""Volume sample (PREREG section 6): cluster sample by creation day, 5 languages, k=4 repositories per cell, read with a
shallow blobless git clone. Appends to cells.jsonl and sample.jsonl (resumable: a (day, language) cell already in
cells.jsonl is skipped). Markers are computed by markers.py from the stored file contents (files/<owner>__<repo>/).

Usage: sample.py --out DIR --days 100 [--deadline 2026-12-04T12:00:00Z]
"""
from __future__ import annotations

import argparse
import gzip
import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time

LANGS = ["JavaScript", "TypeScript", "Python", "Go", "Java"]
WINDOW_START = "2026-09-01"
START, END = dt.date(2010, 1, 1), dt.date(2026, 11, 30)
K = 4
ROOT_FILES = re.compile(
    r"^(package\.json|pyproject\.toml|requirements[^/]*\.txt|setup\.py|setup\.cfg|tox\.ini|pytest\.ini|"
    r"(jest|vitest|vite|playwright|cypress)\.config\.[^/]+|\.mocharc\.[^/]+|go\.mod|Makefile|pom\.xml|"
    r"build\.gradle(\.kts)?|gradle\.properties|src/test/resources/junit-platform\.properties|nx\.json|turbo\.json|"
    r"lerna\.json|pnpm-workspace\.yaml|rush\.json|pants\.toml|MODULE\.bazel|WORKSPACE(\.bazel)?|"
    r"\.github/workflows/[^/]+\.ya?ml|\.github/copilot-instructions\.md|\.coderabbit\.ya?ml)$")
MAX_FILE = 400_000


def days_drawn(n):
    all_days = [START + dt.timedelta(i) for i in range((END - START).days + 1)]
    return random.Random(7).sample(all_days, n)


def gh_search(q, page):
    for attempt in range(6):
        p = subprocess.run(["gh", "api", "-X", "GET", "search/repositories", "-f", f"q={q}", "-f", "per_page=100",
                            "-f", f"page={page}"], capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout)
        msg = (p.stdout + p.stderr)[-400:]
        if "rate limit" in msg.lower() or "403" in msg or "429" in msg:
            time.sleep(20 * (attempt + 1))
            continue
        if "422" in msg:
            return {"total_count": None, "items": [], "error": msg}
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"search failed: {q} page {page}: {msg}")


def cell_items(day, lang):
    """All results of the cell (S1: split by stars when > 1,000). Returns total_count, items, requests."""
    base = f"language:{lang} stars:>=10 pushed:>={WINDOW_START} archived:false fork:false created:{day}"
    reqs = 0

    def fetch(q):
        nonlocal reqs
        items, total, page = [], None, 1
        while True:
            r = gh_search(q, page)
            reqs += 1
            time.sleep(2.1)  # 30 search requests per minute
            total = r.get("total_count") if total is None else total
            items += r.get("items", [])
            if not r.get("items") or len(items) >= min(total or 0, 1000) or page >= 10:
                return total or 0, items
            page += 1

    total, items = fetch(base)
    if total > 1000:
        total, items = 0, []
        for s in ("stars:10..99", "stars:100..999", "stars:>=1000"):
            t, it = fetch(base.replace("stars:>=10", s))
            total += t
            items += it
    return total, items, reqs


def excluded(full):
    return full.split("/")[0].lower() == "mircoguidetti" or "fenvix" in full.lower()


def read_repo(full, dest, tmp):
    """Shallow blobless clone; store the tree listing and the PREREG 6.3 files."""
    d = os.path.join(tmp, "c")
    shutil.rmtree(d, ignore_errors=True)
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    t0 = time.time()
    p = subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
                        f"https://github.com/{full}.git", d], capture_output=True, text=True, timeout=120, env=env)
    if p.returncode != 0:
        return {"error": "clone: " + (p.stderr or p.stdout)[-300:]}
    tree = subprocess.run(["git", "-C", d, "ls-tree", "-r", "-l", "HEAD"], capture_output=True, text=True,
                          timeout=120).stdout.splitlines()
    paths, sizes = [], {}
    for line in tree:
        meta, path = line.split("\t", 1)
        parts = meta.split()
        paths.append(path)
        sizes[path] = int(parts[3]) if parts[3].isdigit() else 0
    want = [p for p in paths if ROOT_FILES.match(p) and sizes.get(p, 0) <= MAX_FILE]
    os.makedirs(dest, exist_ok=True)
    if want:
        subprocess.run(["git", "-C", d, "checkout", "-q", "HEAD", "--"] + want, capture_output=True, text=True,
                       timeout=180, env=env)
    files = {}
    for w in want:
        f = os.path.join(d, w)
        if os.path.isfile(f):
            with open(f, "rb") as fh:
                files[w] = fh.read().decode("utf-8", "replace")
    head = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    with gzip.open(os.path.join(dest, "tree.txt.gz"), "wt") as f:
        f.write("\n".join(paths))
    with gzip.open(os.path.join(dest, "files.json.gz"), "wt") as f:
        json.dump(files, f)
    shutil.rmtree(d, ignore_errors=True)
    return {"head": head, "n_paths": len(paths), "n_files": len(files), "clone_s": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--days", type=int, default=100)
    ap.add_argument("--deadline", default="2026-12-04T12:00:00Z")
    ap.add_argument("--tmp", default="/home/user/ah_work/sample_tmp")
    o = ap.parse_args()
    deadline = dt.datetime.fromisoformat(o.deadline.replace("Z", "+00:00"))
    cells_f = os.path.join(o.out, "cells.jsonl")
    sample_f = os.path.join(o.out, "sample.jsonl")
    done = set()
    if os.path.exists(cells_f):
        for line in open(cells_f):
            r = json.loads(line)
            done.add((r["day"], r["language"]))
    os.makedirs(o.tmp, exist_ok=True)
    for di, day in enumerate(days_drawn(o.days)):
        for lang in LANGS:
            if (str(day), lang) in done:
                continue
            if dt.datetime.now(dt.timezone.utc) > deadline:
                print("deadline reached", flush=True)
                return
            total, items, reqs = cell_items(day, lang)
            items = [i for i in items if not excluded(i["full_name"])]
            pool = sorted({i["full_name"] for i in items})
            pick = random.Random(f"{day}|{lang}").sample(pool, min(K, len(pool)))
            read, errors = 0, 0
            for full in pick:
                dest = os.path.join(o.out, "files", full.replace("/", "__"))
                try:
                    r = read_repo(full, dest, o.tmp)
                except subprocess.TimeoutExpired:
                    r = {"error": "timeout 120 s"}
                row = {"day": str(day), "day_index": di, "language": lang, "repo": full,
                       "read_date": dt.date.today().isoformat(), **r}
                with open(sample_f, "a") as f:
                    f.write(json.dumps(row) + "\n")
                if "error" in r:
                    errors += 1
                else:
                    read += 1
            cell = {"day": str(day), "day_index": di, "language": lang, "total_count": total,
                    "listed": len(pool), "picked": len(pick), "read": read, "errors": errors,
                    "search_requests": reqs, "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            with open(cells_f, "a") as f:
                f.write(json.dumps(cell) + "\n")
            print(json.dumps(cell), flush=True)


if __name__ == "__main__":
    main()
