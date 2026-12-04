"""Step 2 per test: outcome under the order's H1+H3 (p4, de3d8437) and under the candidate rule (p3, 9a13b12)."""
import json, os, sys, glob
sys.path.insert(0, "/home/user/fenvix-engine-cli/harness/exam")
import reports
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "step1.json")))
ids = {r["id"] for r in rows}
def load(b):
    res = {}
    for f in glob.glob(f"/root/exam/reds/{b}/*/on/probe.json"): res.update(json.load(open(f))["results"])
    return reports.align([res], ids | set(res))[0]
p3, p4 = load("p3"), load("p4")
out = {"order": {i: p4.get(i, "absent") for i in ids}, "candidate": {i: p3.get(i, "absent") for i in ids},
       "new_reds": {"order": sorted(i for i, v in p4.items() if v == "failed" and i not in ids),
                    "candidate": sorted(i for i, v in p3.items() if v == "failed" and i not in ids)}}
json.dump(out, open(os.path.join(HERE, "step2.json"), "w"), indent=1)
print({k: sum(1 for v in out[k].values() if v == "passed") for k in ("order", "candidate")})
