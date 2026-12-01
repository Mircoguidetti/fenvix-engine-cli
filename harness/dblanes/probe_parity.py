"""Criterion 3 of the DB-lanes spec: the reference implementations of the review's probes (new-brain
dbl/probes/measure.sql and rule.py) against their ports in runner/dblanes.py.

    python3 harness/dblanes/probe_parity.py <new-brain>/gstack/projects/Mircoguidetti-new-brain/dbl/probes

1. measure.sql: the same statements (comment lines dropped), compared text for text.
2. rule.py: touched / widen / prove / chains / recheck on the P17 and P19 shapes and on 2000 random cases (seeded):
   the same results. dblanes.touched also returns "all" for a measurement missing CAT or LO (a truncated output):
   the random cases always carry both, so the comparison is over the reference's own domain.
Prints one line per check and exits 1 on any difference.
"""
import importlib.util
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runner"))
import dblanes as D  # noqa: E402

probes = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("rule", probes / "rule.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
bad = 0


def stmts(text):
    body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("--"))
    return [s.strip() for s in body.split(";\n") if s.strip()]


a, b = stmts((probes / "measure.sql").read_text()), stmts(D.MEASURE_SQL)
print(f"measure.sql: {len(a)} statements, port: {len(b)}; identical: {a == b}")
bad += a != b

rnd = random.Random(20261201)
TABLES = ["s.a", "s.b", "s.c", "s.seq"]


def meas(base=None):
    c = {t: (rnd.randint(0, 5), rnd.randint(0, 5)) for t in TABLES}
    if base:
        c = {t: (base[t][0] + rnd.choice([0, 0, 1]), base[t][1] + rnd.choice([0, 0, 1])) for t in TABLES}
        if rnd.random() < 0.05:
            c["s.a"] = (c["s.a"][0] - 1, c["s.a"][1])
    f = {t: rnd.choice(["1", "1", "2"]) for t in TABLES}
    lines = [f"ACT {rnd.choice(['0'] * 9 + ['1'])}", f"RESET {rnd.choice(['-'] * 19 + ['x'])}"]
    lines += [f"C {t} {r} {w}" for t, (r, w) in c.items()] + [f"F {t} {v}" for t, v in f.items()]
    lines += [f"CAT {rnd.choice(['k'] * 19 + ['z'])}", f"LO {rnd.choice(['l'] * 19 + ['m'])}"]
    if rnd.random() < 0.02:
        lines.append("ERROR:  boom")
    return "\n".join(lines) + "\n", c


diff = 0
for _ in range(2000):
    t1, c1 = meas()
    t2, _ = meas(c1)
    diff += R.touched(t1, t2) != D.touched(t1, t2)
print(f"touched: 2000 random pairs, differences: {diff}")
bad += diff > 0

diff = 0
for _ in range(2000):
    files = [f"f{i}" for i in range(rnd.randint(1, 8))]
    nl = rnd.randint(1, 3)
    lanes = [[] for _ in range(nl)]
    for f in files:
        lanes[rnd.randrange(nl)].append(f)
    lane = {f: k for k, l in enumerate(lanes) for f in l}

    def rs():
        s = set(rnd.sample(TABLES, rnd.randint(0, 2)))
        return {R.ALL} if rnd.random() < 0.1 else s
    rw = {f: (rs(), rs()) for f in files}
    pre = {k: (rs(), rs()) for k in range(nl)}
    w1, w2 = R.widen(lanes, rw, pre), D.widen(lanes, rw, pre)
    p1, wr1 = R.prove(files, lane, w1)
    p2, wr2 = D.prove(files, lane, w2)
    c1, c2 = R.chains(files, w1, wr1, p1), D.chains(files, w2, wr2, p2)
    rw_re = {f: (rs(), rs()) for f in files}
    k1 = [R.recheck(files, c, rw_re, wr1) for c in c1]
    k2 = [D.recheck(files, c, rw_re, wr2) for c in c2]
    diff += (w1, p1, wr1, c1, k1) != (w2, p2, wr2, c2, k2)
print(f"widen/prove/chains/recheck: 2000 random plans, differences: {diff}")
bad += diff > 0
print("PARITY OK" if not bad else "PARITY DIFFERS")
sys.exit(1 if bad else 0)
