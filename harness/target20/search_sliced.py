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

TERMS = ["pytest", "jest", "vitest", '"npm test"', '"pnpm test"', '"node --test"', '"yarn test"']
BASE = "postgres services {t} language:YAML path:.github/workflows"
CAP = 1000
MAX_SIZE = 400000  # code search indexes files below 384 KB
OUT = S.OUT
HITS, SLICES = os.path.join(OUT, "q8.jsonl"), os.path.join(OUT, "slices_q8.jsonl")


def slices(total_of, lo=0, hi=MAX_SIZE):
    """Ranges [lo, hi] covering lo..hi whose total is <= CAP (or a single size that cannot be split), in order."""
    t = total_of(lo, hi)
    if t <= CAP or hi <= lo:
        return [(lo, hi, t)]
    mid = (lo + hi) // 2
    return slices(total_of, lo, mid) + slices(total_of, mid + 1, hi)


def q_of(term, lo, hi):
    return BASE.format(t=term) + f" size:{lo}..{hi}"


def main():
    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(S.OUT, "log.txt"), "a")
    done = set()
    if os.path.exists(SLICES):
        done = {(d["term"], d["lo"], d["hi"]) for d in map(json.loads, open(SLICES)) if d.get("status") == 200}
    hits, sl = open(HITS, "a"), open(SLICES, "a")

    def call(q, page, per_page=100):
        time.sleep(S.GAP)
        st, data, err = S.call(q, page, per_page)
        items = data.get("items", []) if isinstance(data, dict) else []
        log.write(json.dumps({"q": q, "page": page, "status": st, "total_count": data.get("total_count"),
                              "incomplete_results": data.get("incomplete_results"), "n": len(items),
                              "stderr": err[:200], "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
        log.flush()
        return st, data, items, err

    for term in TERMS:
        def total_of(lo, hi):
            st, data, _, err = call(q_of(term, lo, hi), 1, per_page=1)
            if st != 200:
                sys.stderr.write(f"count {term} {lo}..{hi}: status {st} {err[:200]} {str(data)[:200]}\n")
                return 0
            return data.get("total_count") or 0
        plan = slices(total_of)
        print(term, "slices:", len(plan), "DECLARED total:", sum(t for _, _, t in plan), flush=True)
        for lo, hi, t in plan:
            if (term, lo, hi) in done or t == 0:
                continue
            q, n, kept, st, pages = q_of(term, lo, hi), 0, 0, 200, 0
            for page in range(1, 11):
                st, data, items, err = call(q, page)
                pages = page
                if st != 200:
                    sys.stderr.write(f"{q} page {page}: status {st} {err[:200]} {str(data)[:200]}\n")
                    break
                for it in items:
                    rp = it["repository"]
                    n += 1
                    if rp["owner"]["type"] != "Organization":
                        continue
                    kept += 1
                    hits.write(json.dumps({"q": 8, "repo": rp["full_name"], "path": it["path"], "fork": rp.get("fork"),
                                           "owner_type": rp["owner"]["type"], "html_url": it["html_url"],
                                           "slice": f"{term} size:{lo}..{hi}"}) + "\n")
                hits.flush()
                if len(items) < 100:
                    break
            sl.write(json.dumps({"term": term, "lo": lo, "hi": hi, "total_count": t, "status": st, "pages": pages,
                                 "items": n, "kept": kept}) + "\n")
            sl.flush()
            print(term, lo, hi, t, st, pages, n, kept, flush=True)


if __name__ == "__main__":
    main()
