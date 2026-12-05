"""Diff the documented builtin surface of two Node releases (docs/api/all.json of nodejs.org/dist).

Block J, J-2. Data only: the JSON is parsed, nothing in it is run. Prints the (module, name) pairs present in one
release and not the other. Usage: python3 -I docdiff.py <old all.json> <new all.json>
"""
import json
import sys


def walk(node, mod, out, prefix=""):
    for key in ("methods", "properties", "classes", "classMethods", "ctors", "events", "modules", "miscs", "signatures"):
        for x in node.get(key, []) or []:
            name = x.get("name") or ""
            if key == "modules":
                sub = x.get("name", "")
                walk(x, mod or sub, out)
                continue
            if key in ("miscs", "signatures"):
                walk(x, mod, out, prefix)
                continue
            full = f"{prefix}{name}" if not prefix or not name.startswith(prefix) else name
            out.add((mod, key[:-1] if key != "classMethods" else "classMethod", full))
            if key == "classes":
                walk(x, mod, out, prefix=f"{name}.")
            else:
                walk(x, mod, out, prefix)


def surface(path):
    data = json.load(open(path))
    out = set()
    for m in data.get("modules", []):
        walk(m, m.get("name", ""), out)
    for g in data.get("globals", []):
        out.add(("<global>", "global", g.get("name", "")))
        walk(g, "<global>", out, prefix=f"{g.get('name','')}.")
    return out


a, b = surface(sys.argv[1]), surface(sys.argv[2])
only_a = sorted(a - b)
only_b = sorted(b - a)
print(f"# {sys.argv[1]}: {len(a)} names; {sys.argv[2]}: {len(b)} names")
print(f"## only in {sys.argv[1]} ({len(only_a)})")
for m, k, n in only_a:
    print(f"{m}\t{k}\t{n}")
print(f"## only in {sys.argv[2]} ({len(only_b)})")
for m, k, n in only_b:
    print(f"{m}\t{k}\t{n}")
