#!/usr/bin/env python3
"""F-10 (measure only): where rekey's per-file imports go, per module, for 3 files at the median and the slowest file.

Inputs (one profile run, `fcopy.py f10 rekey-dev__rekey K`): runs/<app>/f10-K.json (per-file Vitest fields), the
main-process serving times (logs/<app>/f10-K.vn.jsonl, vitest_config_f3.mjs) and the worker's per-module times
(logs/<app>/f10-K.worker/*.jsonl, vn_worker_hook.mjs). Per module request made in a file's setup window
(end of the previous file, start of this file's tests]:
  eval    the module's own top-level code (runModule, minus the nested module requests made inside it)
  rpc     the worker's fetchModule round trip (contains the main process's serving)
  serving the main process's _fetchModule for that module id in the window
  ext     Node's own import of an externalized dependency (cached by Node per process)
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = "/root/lm/rekey-dev__rekey/src/"


def short(m):
    m = m.replace(SRC, "")
    i = m.find("node_modules/.pnpm/")
    if i >= 0:
        rest = m[i + len("node_modules/.pnpm/"):]
        pkg, _, tail = rest.partition("/node_modules/")
        return "dep:" + tail
    return m


def main(app, k):
    rec = json.load(open(os.path.join(HERE, "runs", app, f"f10-{k}.json")))
    files = sorted([f for f in rec["file_records"] if f.get("start_ms")], key=lambda f: f["start_ms"])
    wev = []
    for p in glob.glob(f"/root/lf/logs/{app}/f10-{k}.worker/*.jsonl"):
        for l in open(p):
            if l.strip():
                try:
                    wev.append(json.loads(l))
                except ValueError:
                    pass
    sev = [json.loads(l) for l in open(f"/root/lf/logs/{app}/f10-{k}.vn.jsonl") if l.strip()]
    wev.sort(key=lambda e: e["s"])
    sev.sort(key=lambda e: e["s"])
    rows, prev_end = [], None
    import bisect
    ws = [e["s"] for e in wev]
    ss = [e["s"] for e in sev]
    for f in files:
        st = float(f["start_ms"])
        end = st + float(f.get("duration") or 0)
        lo = prev_end if prev_end is not None else st - 120000
        a, b = bisect.bisect_right(ws, lo), bisect.bisect_right(ws, st)
        mods = wev[a:b]
        a2, b2 = bisect.bisect_right(ss, lo), bisect.bisect_right(ss, st)
        serv = {}
        tr = 0.0
        for e in sev[a2:b2]:
            if e["k"] == "fetch":
                serv[e["id"]] = serv.get(e["id"], 0.0) + (e["e"] - e["s"])
            else:
                tr += e["e"] - e["s"]
        imports = float(f.get("setupDuration") or 0) + float(f.get("collectDuration") or 0)
        per = {}
        for e in mods:
            m = per.setdefault(e["id"], {"eval": 0.0, "rpc": 0.0, "ext": 0.0, "n": 0})
            m["eval"] += e["eval"]
            m["rpc"] += e["rpc"]
            m["ext"] += e["ext"]
            m["n"] += 1
        for mid, m in per.items():
            m["serving"] = serv.get(mid, serv.get(mid.replace("/root/lm/rekey-dev__rekey/src", ""), 0.0))
        rows.append({"file": f["file"], "imports_ms": imports, "transform_ms_in_window": tr, "n_modules": len(per),
                     "eval_ms": sum(m["eval"] for m in per.values()), "rpc_ms": sum(m["rpc"] for m in per.values()),
                     "serving_ms": sum(serv.values()), "ext_ms": sum(m["ext"] for m in per.values()), "modules": per})
        prev_end = end
    body = sorted(rows[1:], key=lambda r: r["imports_ms"])
    mid = len(body) // 2
    pick = body[mid - 1:mid + 2] + [body[-1]]
    out = {"app": app, "k": k, "files_in_run": len(rows), "test_wall_s": rec["test"]["test_wall_s"], "commit": rec["commit"],
           "machine": rec["machine"], "counts": rec["counts"],
           "run_totals_s": {x: sum(r[x] for r in rows) / 1000.0 for x in ("imports_ms", "eval_ms", "rpc_ms", "serving_ms", "ext_ms", "transform_ms_in_window")},
           "picked": []}
    for r in pick:
        top = sorted(r["modules"].items(), key=lambda kv: -(kv[1]["eval"] + kv[1]["rpc"] + kv[1]["ext"]))[:20]
        out["picked"].append({k2: v for k2, v in r.items() if k2 != "modules"} | {
            "role": "slowest" if r is pick[-1] else "median",
            "top20": [{"module": short(m), "eval_ms": round(v["eval"], 2), "rpc_ms": round(v["rpc"], 2), "serving_ms": round(v["serving"], 2),
                       "ext_ms": round(v["ext"], 2), "requests": v["n"]} for m, v in top]})
    # across the whole run: the modules with the most time summed over every file
    agg = {}
    for r in rows[1:]:
        for m, v in r["modules"].items():
            a = agg.setdefault(short(m), {"eval": 0.0, "rpc": 0.0, "ext": 0.0, "files": 0})
            a["eval"] += v["eval"]
            a["rpc"] += v["rpc"]
            a["ext"] += v["ext"]
            a["files"] += 1
    out["run_top20"] = [{"module": m, "eval_s": round(v["eval"] / 1000, 2), "rpc_s": round(v["rpc"] / 1000, 2), "ext_s": round(v["ext"] / 1000, 2),
                         "files": v["files"]} for m, v in sorted(agg.items(), key=lambda kv: -(kv[1]["eval"] + kv[1]["rpc"] + kv[1]["ext"]))[:20]]
    json.dump(out, open(os.path.join(HERE, "runs", app, f"f10-{k}.profile.json"), "w"), indent=1)
    print(json.dumps({x: out[x] for x in ("run_totals_s", "counts", "test_wall_s")}, indent=1))
    for p in out["picked"]:
        print(p["role"], p["file"], {x: round(p[x], 1) for x in ("imports_ms", "eval_ms", "rpc_ms", "serving_ms", "ext_ms", "transform_ms_in_window")}, p["n_modules"])
        for t in p["top20"][:8]:
            print("   ", t)
    print("run top")
    for t in out["run_top20"][:20]:
        print("   ", t)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
