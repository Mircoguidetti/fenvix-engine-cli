"""Step 1 final per test: p1 probes + p2 combos, all-on repeats, race alone, whole suite in serial order."""
import json, os, sys, collections
sys.path.insert(0, "/home/user/fenvix-engine-cli/harness/exam")
import reports
rows = json.load(open("/root/exam/reds/step13.json"))
P2 = "/root/exam/reds/p2"
def res(p, i):
    if not os.path.exists(p): return "not run"
    r = json.load(open(p))["results"]; return reports.align([r], {i})[0].get(i, "absent")
for r in rows:
    fd = r["file"].replace("/", "_")
    cd = os.path.join(P2, "combo", fd)
    r["combo"] = {s: res(os.path.join(cd, s, "probe.json"), r["id"]) for s in (os.listdir(cd) if os.path.isdir(cd) else [])}
    ad = os.path.join(P2, "again", fd)
    r["again"] = {s: res(os.path.join(ad, s, "probe.json"), r["id"]) for s in (sorted(os.listdir(ad)) if os.path.isdir(ad) else [])}
    r["order_whole"] = res(os.path.join(P2, "order/whole/probe.json"), r["id"])
json.dump(rows, open("/root/exam/reds/step1.json", "w"), indent=1)
for r in rows:
    print(r["cause1"][:28].ljust(28), r["probe"]["on"][:6], "combo", r["combo"], "again", r["again"], "order", r["order_whole"], r["id"][-60:])
