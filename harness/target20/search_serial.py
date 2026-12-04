"""Source q9 (coordinator 2026-12-03, T3 extension): CI workflows that run Postgres tests serially on purpose.
Global code search, session route, one call at a time (never parallel, never alongside K3). Organization owners only.
Writes hits/q9.jsonl (pipeline hits) and appends every call to hits/log.txt. Resumable per query (hits/slices_q9.jsonl).
Usage: python3 search_serial.py"""
from __future__ import annotations

import json
import os
import sys
import time

import search as S

TERMS = ['"--runInBand"', '"--no-file-parallelism"', '"--maxWorkers=1"', '"--test-concurrency=1"',
         '"--maxWorkers 1"', '"--poolOptions.forks.singleFork"', '"-w 1"', '"--workers=1"']
BASE = "postgres {t} language:YAML path:.github/workflows"
OUT = S.OUT
HITS, DONE = os.path.join(OUT, "q9.jsonl"), os.path.join(OUT, "slices_q9.jsonl")


def append(path, lines):
    if lines:
        with open(path, "a") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines))


def main():
    done = {json.loads(l)["term"] for l in open(DONE)} if os.path.exists(DONE) else set()
    logp = os.path.join(OUT, "log.txt")
    for term in TERMS:
        if term in done:
            continue
        q, out, n, st, pages, total = BASE.format(t=term), [], 0, 200, 0, None
        for page in range(1, 11):
            time.sleep(S.GAP)
            st, data, err = S.call(q, page)
            items = data.get("items", []) if isinstance(data, dict) else []
            total = data.get("total_count") if isinstance(data, dict) else None
            append(logp, [{"q": q, "page": page, "status": st, "total_count": total, "n": len(items),
                           "stderr": err[:200], "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}])
            pages = page
            if st != 200:
                sys.stderr.write(f"{q} page {page}: status {st} {err[:200]}\n")
                break
            for it in items:
                rp = it["repository"]
                n += 1
                if rp["owner"]["type"] == "Organization":
                    out.append({"q": 9, "repo": rp["full_name"], "path": it["path"], "fork": rp.get("fork"),
                                "owner_type": "Organization", "html_url": it["html_url"], "term": term})
            if len(items) < 100:
                break
        append(HITS, out)
        append(DONE, [{"term": term, "status": st, "total_count": total, "pages": pages, "items": n, "kept": len(out)}])
        print(term, st, total, pages, n, len(out), flush=True)


if __name__ == "__main__":
    main()
