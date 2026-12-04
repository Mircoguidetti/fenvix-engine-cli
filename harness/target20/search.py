"""Phase 2 hits (session route): global code search, one query at a time, never parallel.

Writes harness/target20/hits/<q>.jsonl (one line per item) and hits/log.txt (every call, its status and total_count).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

QUERIES = ["postgres services pytest", "postgres services jest", "postgres services vitest",
           'postgres services "npm test"', 'postgres services "pnpm test"',
           'postgres services "node --test"']  # query 6: Amendment N1 item 4 (q1-q5 are not re-run: .done markers)
SUFFIX = " language:YAML path:.github/workflows"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "hits")
GAP = 6.5


def call(q, page, per_page=100):
    while True:
        p = subprocess.run(["gh", "api", "-X", "GET", "-i", "search/code", "-f", f"q={q}", "-f", f"per_page={per_page}",
                            "-f", f"page={page}"], capture_output=True, text=True)
        head, _, body = p.stdout.partition("\r\n\r\n")
        if not body:
            head, _, body = p.stdout.partition("\n\n")
        status = int(head.split()[1]) if head.startswith("HTTP") else 0
        hd = {l.split(":", 1)[0].lower(): l.split(":", 1)[1].strip() for l in head.splitlines()[1:] if ":" in l}
        if status in (403, 429) or (status == 0 and "rate limit" in (p.stderr + body).lower()):
            reset = int(hd.get("x-ratelimit-reset") or 0)
            ra = int(hd.get("retry-after") or 0)
            wait = ra + 1 if ra else max(reset - time.time(), 0) + 3 if reset else 60
            sys.stderr.write(f"{status} on page {page} of {q!r}: waiting {wait:.0f}s; stderr={p.stderr.strip()[:200]}\n")
            time.sleep(wait)
            continue
        try:
            data = json.loads(body)
        except Exception:
            data = {"raw": body[:300]}
        return status, data, p.stderr.strip()


def main():
    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(OUT, "log.txt"), "a")
    for qi, q0 in enumerate(QUERIES):
        if "pytest" in q0:
            continue  # W2-9 founder D2 = A (2026-12-04): pytest is off-target; the query is retired
        q = q0 + SUFFIX
        fn = os.path.join(OUT, f"q{qi + 1}.jsonl")
        if os.path.exists(fn + ".done"):
            continue
        with open(fn, "w") as f:
            for page in range(1, 11):
                time.sleep(GAP)
                st, data, err = call(q, page)
                items = data.get("items", []) if isinstance(data, dict) else []
                log.write(json.dumps({"q": q, "page": page, "status": st, "total_count": data.get("total_count"),
                                      "incomplete_results": data.get("incomplete_results"), "n": len(items),
                                      "stderr": err[:200], "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
                log.flush()
                print(q, page, st, data.get("total_count"), len(items), err[:120], flush=True)
                for it in items:
                    rp = it["repository"]
                    f.write(json.dumps({"q": qi + 1, "repo": rp["full_name"], "path": it["path"], "fork": rp.get("fork"),
                                        "owner_type": rp["owner"]["type"], "html_url": it["html_url"]}) + "\n")
                if st != 200 or len(items) < 100:
                    break
        open(fn + ".done", "w").write("ok\n")


if __name__ == "__main__":
    main()
