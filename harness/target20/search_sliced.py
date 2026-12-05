"""Wave 2 widening, source q8: size-sliced global code search (session route, one call at a time, never parallel).

Why: queries q1-q6 stopped at GitHub's 1,000-result cap (DECLARED totals up to 53,120). Adding `size:lo..hi` slices
the same query so each slice returns <= 1,000 results; a slice whose total is above the cap is split in two.
Only hits whose owner is an Organization are kept (every other owner fails the company_product rule).

Writes hits/q8.jsonl (one line per kept item), hits/slices_q8.jsonl (not q*.jsonl: that glob is the hits) (one line per finished slice: query, range,
total_count, pages read, items, kept), and every call to hits/log.txt. Resumable: finished slices are skipped.
Usage: python3 search_sliced.py
"""
from __future__ import annotations

import json
import os
import sys
import time

import search as S

TERMS = ["vitest", '"node --test"', '"npm test"', '"pnpm test"', '"yarn test"', "jest"]  # W2-4 Node first; W2-9: pytest retired
BASE = "postgres services {t} language:YAML path:.github/workflows"
CAP = 1000
MAX_SIZE = 400000  # code search indexes files below 384 KB
OUT = S.OUT
HITS, SLICES = os.path.join(OUT, "q8.jsonl"), os.path.join(OUT, "slices_q8.jsonl")
COUNTS = os.path.join(OUT, "counts_q8.jsonl")  # cached slice totals (not q*.jsonl)


def slices(total_of, lo=0, hi=MAX_SIZE):
    """Ranges [lo, hi] covering lo..hi whose total is <= CAP (or a single size that cannot be split), in order."""
    t = total_of(lo, hi)
    if t <= CAP or hi <= lo:
        return [(lo, hi, t)]
    mid = (lo + hi) // 2
    return slices(total_of, lo, mid) + slices(total_of, mid + 1, hi)


def q_of(term, lo, hi):
    return BASE.format(t=term) + f" size:{lo}..{hi}"


def append(path, lines):
    """Open, append, close: a git checkout that replaces the file between writes cannot orphan them (W23c)."""
    if lines:
        with open(path, "a") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines))


Q11_TERMS = ['"node --test"', '"vitest run"', '"test:integration"', '"prisma migrate"', '"npx vitest"', '"test:db"',
             '"drizzle-kit"', '"npx jest"']  # q10 terms capped at 1,000 (2026-12-05), Node first
Q11_BASE = "postgres {t} language:YAML path:.github/workflows"


Q13_TERMS = ['"fileParallelism: false" DATABASE_URL filename:vitest.config',
             '"fileParallelism: false" postgres filename:vitest.config', '"singleFork" postgres filename:vitest.config',
             '"maxWorkers: 1" DATABASE_URL filename:vitest.config', '"maxWorkers: 1" DATABASE_URL filename:jest.config',
             '"maxWorkers: 1" postgres filename:jest.config', '"--test-concurrency=1" "pg" filename:package.json',
             '"--runInBand" "postgres" filename:package.json', '"--runInBand" "pg" filename:package.json']
# 2026-12-05: q12 hits mostly had no Postgres (400 of 404 picks: no Postgres test job), so q13 keeps only terms
# that tie the serial setting to Postgres in the same file; the two terms already sliced stay in slices_q13.jsonl
Q13_BASE = "{t}"  # q12 terms that hit the 1,000 cap, size-sliced (2026-12-05)


def main(qn=8):
    global TERMS, BASE, HITS, SLICES, COUNTS
    if qn == 11:  # size-sliced q10 terms (toward 20 Node apps)
        TERMS, BASE = Q11_TERMS, Q11_BASE
        HITS, SLICES, COUNTS = (os.path.join(OUT, f) for f in ("q11.jsonl", "slices_q11.jsonl", "counts_q11.jsonl"))
    if qn == 13:
        TERMS, BASE = Q13_TERMS, Q13_BASE
        HITS, SLICES, COUNTS = (os.path.join(OUT, f) for f in ("q13.jsonl", "slices_q13.jsonl", "counts_q13.jsonl"))
    os.makedirs(OUT, exist_ok=True)
    logp = os.path.join(S.OUT, "log.txt")
    done = set()
    if os.path.exists(SLICES):
        done = {(d["term"], d["lo"], d["hi"]) for d in map(json.loads, open(SLICES)) if d.get("status") == 200}
    counts = {}
    if os.path.exists(COUNTS):
        counts = {(d["term"], d["lo"], d["hi"]): d["total_count"] for d in map(json.loads, open(COUNTS))}

    def call(q, page, per_page=100):
        time.sleep(S.GAP)
        st, data, err = S.call(q, page, per_page)
        items = data.get("items", []) if isinstance(data, dict) else []
        append(logp, [{"q": q, "page": page, "status": st, "total_count": data.get("total_count"),
                       "incomplete_results": data.get("incomplete_results"), "n": len(items),
                       "stderr": err[:200], "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}])
        return st, data, items, err

    for term in TERMS:
        def total_of(lo, hi):
            if (term, lo, hi) in counts:
                return counts[(term, lo, hi)]
            st, data, _, err = call(q_of(term, lo, hi), 1, per_page=1)
            if st != 200:
                sys.stderr.write(f"count {term} {lo}..{hi}: status {st} {err[:200]} {str(data)[:200]}\n")
                return 0
            t = data.get("total_count") or 0
            append(COUNTS, [{"term": term, "lo": lo, "hi": hi, "total_count": t}])
            return t
        plan = slices(total_of)
        print(term, "slices:", len(plan), "DECLARED total:", sum(t for _, _, t in plan), flush=True)
        for lo, hi, t in plan:
            if (term, lo, hi) in done or t == 0:
                continue
            q, n, st, pages, out = q_of(term, lo, hi), 0, 200, 0, []
            for page in range(1, 11):
                st, data, items, err = call(q, page)
                pages = page
                if st != 200:
                    sys.stderr.write(f"{q} page {page}: status {st} {err[:200]} {str(data)[:200]}\n")
                    break
                for it in items:
                    rp = it["repository"]
                    n += 1
                    if rp["owner"]["type"] == "Organization":
                        out.append({"q": qn, "repo": rp["full_name"], "path": it["path"], "fork": rp.get("fork"),
                                    "owner_type": rp["owner"]["type"], "html_url": it["html_url"],
                                    "slice": f"{term} size:{lo}..{hi}"})
                if len(items) < 100:
                    break
            append(HITS, out)   # a slice's hits, then its log line: a slice in SLICES has all its hits in HITS
            append(SLICES, [{"term": term, "lo": lo, "hi": hi, "total_count": t, "status": st, "pages": pages,
                             "items": n, "kept": len(out)}])
            print(term, lo, hi, t, st, pages, n, len(out), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
