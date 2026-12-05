#!/usr/bin/env python3
"""F-3 (measure only): rekey's per-file setup broken into transform, environment creation and imports, per file.

Inputs: runs/<app>/f3-<k>.json (the per-file Vitest fields from light-measure's reporter) and the run's
.vn.jsonl (vite-node module serving and transforms in the main process, from vitest_config_f3.mjs).
Per file i (files run one after the other in one fork: pool forks, singleFork):
  setup window   = (end of file i-1, start of file i's tests]   where end = startTime + duration
  environment    = environmentLoad                               (Vitest's own field)
  prepare        = prepareDuration                               (Vitest's own field)
  transform      = union of the main-process transform intervals (_transformRequest, cache misses) in the window
  imports        = setupDuration + collectDuration - transform   (the setup file and the test file with every
                   module they import: worker-side evaluation, rpc, plus the cached-module serving below)
  served         = union of the main-process module-serving intervals (_fetchModule, cached or not) in the window
Phase 4 of the file (light-measure's formula) = environment + prepare + setupDuration + collectDuration.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def union(iv):
    iv = sorted(iv)
    tot, cs, ce = 0.0, None, None
    for s, e in iv:
        if cs is None or s > ce:
            if cs is not None:
                tot += ce - cs
            cs, ce = s, e
        else:
            ce = max(ce, e)
    if cs is not None:
        tot += ce - cs
    return tot


def clip(ev, lo, hi):
    return [(max(s, lo), min(e, hi)) for s, e in ev if e > lo and s < hi]


def main(app, k):
    rec = json.load(open(os.path.join(HERE, "runs", app, f"f3-{k}.json")))
    vn = f"/root/lf/logs/{app}/f3-{k}.vn.jsonl"
    ev = [json.loads(l) for l in open(vn) if l.strip()]
    tr = [(e["s"], e["e"]) for e in ev if e["k"] == "transform"]
    fe = [(e["s"], e["e"]) for e in ev if e["k"] == "fetch"]
    files = sorted([f for f in rec["file_records"] if f.get("start_ms")], key=lambda f: f["start_ms"])
    rows, prev_end = [], None
    for f in files:
        st = float(f["start_ms"])
        end = st + float(f.get("duration") or 0)
        lo = prev_end if prev_end is not None else st - (sum(float(f.get(x) or 0) for x in ("environmentLoad", "prepareDuration", "setupDuration", "collectDuration")) + 60000)
        env, prep = float(f.get("environmentLoad") or 0), float(f.get("prepareDuration") or 0)
        sc = float(f.get("setupDuration") or 0) + float(f.get("collectDuration") or 0)
        t_ms = union(clip(tr, lo, st))
        rows.append({"file": f["file"], "p4_ms": env + prep + sc, "environment_ms": env, "prepare_ms": prep,
                     "setup_ms": float(f.get("setupDuration") or 0), "collect_ms": float(f.get("collectDuration") or 0),
                     "transform_ms": t_ms, "imports_ms": sc - t_ms, "served_ms": union(clip(fe, lo, st)),
                     "n_served": sum(1 for s, e in fe if lo < s <= st), "n_transformed": sum(1 for s, e in tr if lo < s <= st),
                     "transform_in_tests_ms": union(clip(tr, st, end)), "window_ms": st - lo})
        prev_end = end
    tot = {k2: sum(r[k2] for r in rows) / 1000.0 for k2 in ("p4_ms", "environment_ms", "prepare_ms", "setup_ms", "collect_ms",
                                                              "transform_ms", "imports_ms", "served_ms", "transform_in_tests_ms")}
    first, rest = rows[:1], rows[1:]
    out = {"app": app, "k": k, "files": len(rows), "total_s": tot,
           "first_file": first[0] if first else None,
           "rest_s": {k2: sum(r[k2] for r in rest) / 1000.0 for k2 in ("p4_ms", "environment_ms", "prepare_ms", "transform_ms", "imports_ms", "served_ms")},
           "median_file_ms": {k2: sorted(r[k2] for r in rows)[len(rows) // 2] for k2 in ("p4_ms", "environment_ms", "prepare_ms", "transform_ms", "imports_ms", "served_ms", "n_served", "n_transformed")},
           "events": {"fetch": len(fe), "transform": len(tr), "transform_total_s": sum(e - s for s, e in tr) / 1000.0,
                      "transform_union_s": union(tr) / 1000.0},
           "test_wall_s": rec["test"]["test_wall_s"], "machine": rec["machine"], "commit": rec["commit"], "rows": rows}
    json.dump(out, open(os.path.join(HERE, "runs", app, f"f3-{k}.breakdown.json"), "w"), indent=1)
    print(json.dumps({k2: v for k2, v in out.items() if k2 not in ("rows", "machine")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
