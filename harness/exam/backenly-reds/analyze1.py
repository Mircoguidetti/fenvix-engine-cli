"""Step 1.3 result per test: its outcome in its file's probes (all on; one control off each)."""
import json, os, sys, collections
sys.path.insert(0, "/home/user/fenvix-engine-cli/harness/exam")
import reports
rows = json.load(open("/root/exam/reds/rows.json"))
P = "/root/exam/reds/p1"
CS = ["on", "seeds", "time", "timers", "fs", "net"]
out = []
for r in rows:
    d = os.path.join(P, r["file"].replace("/", "_"))
    st = {}
    for c in CS:
        p = os.path.join(d, c, "probe.json")
        if not os.path.exists(p):
            st[c] = "not run"; continue
        res = json.load(open(p))["results"]
        res = reports.align([res], {r["id"]})[0]
        st[c] = res.get(r["id"], "absent")
    green = [c for c in CS[1:] if st[c] == "passed"]
    if st["on"] == "passed":
        cause = "green alone with every control on (file context)"
    elif len(green) == 1:
        cause = green[0]
    elif green:
        cause = "+".join(green) + " (each alone)"
    else:
        cause = "no single switch"
    out.append({**r, "probe": st, "green_with_off": green, "cause1": cause})
json.dump(out, open("/root/exam/reds/step13.json", "w"), indent=1)
c = collections.Counter(o["cause1"] for o in out)
print(dict(c))
byfile = collections.defaultdict(collections.Counter)
for o in out: byfile[o["file"]][o["cause1"]] += 1
for f, cc in sorted(byfile.items()): print(f, dict(cc))
