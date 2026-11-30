#!/usr/bin/env python3
"""Volume per candidate (PREREG 6.2) from volume/cells.jsonl, volume/sample.jsonl and the stored files.

T_c = sum over drawn days and L in L_c of (days in interval / D) x total_count(d, L) x marked(d, L) / read(d, L).
95% interval: cluster bootstrap over drawn days (2,000 replicates, random.Random(11)), percentiles 2.5 / 97.5.
Writes volume/markers.jsonl (one row per read repository) and prints / returns the table.

Usage: volume.py [--dir harness/advantage_hunt/volume] [--json]
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from markers import LANGS_OF, analyse  # noqa: E402

DAYS_IN_INTERVAL = (dt.date(2026, 11, 30) - dt.date(2010, 1, 1)).days + 1
CANDS = [f"c{i}" for i in range(1, 18)] + ["c1_20", "c17_nomocks"]
BAR = 5000


def load(vdir):
    cells = [json.loads(x) for x in open(os.path.join(vdir, "cells.jsonl"))]
    sample = [json.loads(x) for x in open(os.path.join(vdir, "sample.jsonl"))]
    marks = {}
    for s in sample:
        if "error" in s:
            continue
        d = os.path.join(vdir, "files", s["repo"].replace("/", "__"))
        tree = gzip.open(os.path.join(d, "tree.txt.gz"), "rt").read().splitlines()
        files = json.load(gzip.open(os.path.join(d, "files.json.gz"), "rt"))
        marks[(s["day"], s["language"], s["repo"])] = analyse(tree, files)
    return cells, sample, marks


def per_day(cells, sample, marks):
    """day -> {cand: estimated marked repositories in that day's cells (sum over languages)}."""
    by_cell = {}
    for (day, lang, repo), m in marks.items():
        by_cell.setdefault((day, lang), []).append(m)
    out = {}
    for c in cells:
        key = (c["day"], c["language"])
        ms = by_cell.get(key, [])
        d = out.setdefault(c["day"], {k: 0.0 for k in CANDS})
        if not ms:
            continue  # total_count 0, or every read failed (counted as errors)
        for k in CANDS:
            if c["language"] in LANGS_OF[k]:
                d[k] += c["total_count"] * sum(bool(m[k]) for m in ms) / len(ms)
    return out


def estimate(days):
    D = len(days)
    keys = sorted(days)
    point = {k: DAYS_IN_INTERVAL / D * sum(days[d][k] for d in keys) for k in CANDS}
    rng = random.Random(11)
    reps = {k: [] for k in CANDS}
    for _ in range(2000):
        pick = [keys[rng.randrange(D)] for _ in range(D)]
        for k in CANDS:
            reps[k].append(DAYS_IN_INTERVAL / D * sum(days[d][k] for d in pick))
    res = {}
    for k in CANDS:
        v = sorted(reps[k])
        res[k] = {"point": round(point[k]), "lo": round(v[int(0.025 * 2000)]), "hi": round(v[int(0.975 * 2000) - 1]),
                  "meets_bar": v[int(0.025 * 2000)] >= BAR}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(HERE, "volume"))
    ap.add_argument("--json", action="store_true")
    o = ap.parse_args()
    cells, sample, marks = load(o.dir)
    with open(os.path.join(o.dir, "markers.jsonl"), "w") as f:
        for (day, lang, repo), m in sorted(marks.items()):
            f.write(json.dumps({"day": day, "language": lang, "repo": repo, **m}) + "\n")
    days = per_day(cells, sample, marks)
    res = estimate(days)
    errors = sum(1 for s in sample if "error" in s)
    head = {"days": len(days), "cells": len(cells), "read": len(marks), "errors": errors}
    if o.json:
        print(json.dumps({"head": head, "volume": res}))
        return
    print(f"days {head['days']}, cells {head['cells']}, repositories read {head['read']}, read errors {errors}")
    print("| candidate | marked in sample | point | 95% interval | lower bound >= 5,000 |")
    print("|---|---|---|---|---|")
    for k in CANDS:
        n = sum(bool(m[k]) for (d, l, r), m in marks.items() if l in LANGS_OF[k])
        r = res[k]
        print(f"| {k} | {n} | {r['point']:,} | {r['lo']:,}-{r['hi']:,} | {'yes' if r['meets_bar'] else 'no'} |")


if __name__ == "__main__":
    main()
