"""Step 1b: the five code-search queries of the spec, paged per_page=100&page=N up to the API cap. Serial, never parallel."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from gh import api

QUERIES = ['"postgres:" "services:" "npm test"', '"postgres:" "services:" "pnpm test"',
           '"postgres:" "services:" "vitest"', '"postgres:" "services:" "jest"', '"postgres:" "services:" "pytest"']
SUFFIX = " language:YAML path:.github/workflows"
out = sys.argv[1]
done = set()
if os.path.exists(out):
    for l in open(out):
        r = json.loads(l); done.add((r["query"], r["page"]))
with open(out, "a") as f:
    for q in QUERIES:
        page = 1
        while True:
            if (q, page) in done:
                page += 1; continue
            st, data, hdr = api("search/code", {"q": q + SUFFIX, "per_page": 100, "page": page})
            if st == 422 or (st == 200 and not data.get("items")):
                print(f"{q} page {page}: end (HTTP {st})", file=sys.stderr); break
            if st != 200:
                print(f"{q} page {page}: HTTP {st} {str(data)[:300]}", file=sys.stderr); break
            hits = [{"repo": i["repository"]["full_name"], "owner_type": i["repository"]["owner"]["type"],
                     "path": i["path"], "html_url": i["html_url"]} for i in data["items"]]
            f.write(json.dumps({"query": q + SUFFIX, "page": page, "total_count": data["total_count"],
                                "incomplete": data.get("incomplete_results"), "hits": hits}) + "\n"); f.flush()
            print(f"{q} page {page}: {len(hits)} hits, total_count {data['total_count']}", file=sys.stderr, flush=True)
            if page * 100 >= min(1000, data["total_count"]):
                break
            page += 1
            time.sleep(6.5)
