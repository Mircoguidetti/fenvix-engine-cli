"""Source q9 (coordinator 2026-12-03, T3 extension): CI workflows that run Postgres tests serially on purpose.
Global code search, session route, one call at a time (never parallel, never alongside K3). Organization owners only.
Writes hits/q9.jsonl (pipeline hits) and appends every call to hits/log.txt. Resumable per query (hits/slices_q9.jsonl).
Source q10 (2026-12-05, Node only, toward 20): other ways a workflow runs Jest/Vitest/node:test next to Postgres.
Usage: python3 search_serial.py [10]"""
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
Q10_TERMS = ['"node --test"', '"--test-concurrency=1"', '"npx jest"', '"npx vitest"', '"yarn jest"', '"pnpm vitest"', '"pnpm jest"', '"turbo run test"',
             '"turbo test"', '"nx affected"', '"nx run-many"', '"vitest run"', '"jest --ci"', '"test:integration"',
             '"test:e2e:api"', '"test:db"', '"prisma migrate"', '"drizzle-kit"']
Q10_BASE = "postgres {t} language:YAML path:.github/workflows"
# q12 (2026-12-05): repos whose own test config or scripts opt into serial runs (the filter most Node rows fail)
Q12_TERMS = ['"fileParallelism: false" filename:vitest.config', '"singleFork: true" filename:vitest.config',
             '"maxWorkers: 1" filename:vitest.config', '"maxWorkers: 1" filename:jest.config',
             '"--runInBand" "pg" filename:package.json', '"--no-file-parallelism" filename:package.json',
             '"--test-concurrency=1" filename:package.json', '"fileParallelism: false" filename:vitest.workspace',
             '"maxWorkers: 1" filename:vitest.workspace', '"--runInBand" "postgres" filename:package.json']
Q12_BASE = "{t}"


def append(path, lines):
    if lines:
        with open(path, "a") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines))


def main(qn=9):
    global HITS, DONE
    terms, base = TERMS, BASE
    if qn == 10:
        HITS, DONE = os.path.join(OUT, "q10.jsonl"), os.path.join(OUT, "slices_q10.jsonl")
        terms, base = Q10_TERMS, Q10_BASE
    if qn == 12:
        HITS, DONE = os.path.join(OUT, "q12.jsonl"), os.path.join(OUT, "slices_q12.jsonl")
        terms, base = Q12_TERMS, Q12_BASE
    done = {json.loads(l)["term"] for l in open(DONE)} if os.path.exists(DONE) else set()
    logp = os.path.join(OUT, "log.txt")
    for term in terms:
        if term in done:
            continue
        q, out, n, st, pages, total = base.format(t=term), [], 0, 200, 0, None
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
                    out.append({"q": qn, "repo": rp["full_name"], "path": it["path"], "fork": rp.get("fork"),
                                "owner_type": "Organization", "html_url": it["html_url"], "term": term})
            if len(items) < 100:
                break
        append(HITS, out)
        append(DONE, [{"term": term, "status": st, "total_count": total, "pages": pages, "items": n, "kept": len(out)}])
        print(term, st, total, pages, n, len(out), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 9)
