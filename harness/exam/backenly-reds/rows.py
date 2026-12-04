"""Step 1.1-1.2: one row per engine-only red (file, test id, first failure line per engine run), grouped."""
import json, re, sys, collections
E = "/root/exam/q2/backenly-engine"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
diff = json.load(open(f"{E}/result.json"))["differences"]

def blocks(log):
    """First '●' block per (file, title) in the order Jest printed them; file from the last 'FAIL <path>' line."""
    out, cur, f, it = {}, None, None, iter(open(log, errors="replace"))
    lines = [ANSI.sub("", l.rstrip("\n")) for l in it]
    for i, l in enumerate(lines):
        m = re.match(r"^\s*(FAIL|PASS) (\S+)", l)
        if m:
            f = m.group(2); continue
        m = re.match(r"^\s*● (.+)$", l)
        if m and f and " › " in m.group(1) or (m and f):
            title = m.group(1).strip()
            first = next((x.strip() for x in lines[i + 1:i + 40] if x.strip()), "")
            out.setdefault((f, title), (first, i + 1))
    return out

runs = {k: blocks(f"{E}/runs/{k}/job.log") for k in ("engine-1", "engine-2", "engine-3")}
rows = []
for tid, v in diff.items():
    f, _, rest = tid.partition("::")
    title = rest.replace(" > ", " › ")
    per = []
    for k, b in runs.items():
        hit = [val for (ff, t), val in b.items() if ff.endswith(f) and (t == title or t.endswith(title) or title.endswith(t))]
        per.append(hit[0] if hit else None)
    first = next((p[0] for p in per if p), None)
    rows.append({"id": tid, "file": f, "engine": v["engine"], "first_line": first,
                 "where": [(k, p[1]) for k, p in zip(runs, per) if p]})
json.dump(rows, open("/root/exam/reds/rows.json", "w"), indent=1)
g = collections.Counter(r["first_line"] for r in rows)
print(len(rows), "rows;", sum(1 for r in rows if not r["first_line"]), "without a failure line;", len(g), "groups")
for line, n in g.most_common(): print(n, repr(line)[:150])
