"""K3 code searches from the session (search route), for the B requests.

The workflow token's code-search budget is far below 10/min: request 18 spent 310 of its 350 minutes waiting on
search/code 429 responses (86 waits; results/18 was lost when the job timed out). The session token runs the same
calls at one per 6.5 s. This script runs reader.k3_check unchanged (canary `filename:<test workflow>`, then the six
terms paged to 10 pages, TEST_PATH filter) through a `gh api` client with the same pacing and the same wait on
403/429, never in parallel, and writes k3/<owner>__<repo>.json. When the canary fails (route fallback), nothing is
written and the reader does the grep fallback in the workflow as before.

Usage: python3 k3session.py [--redo-errors] <repo> [<repo> ...]   (entries from the picks and the A results)
  --redo-errors  re-runs, once, the given repos whose K3 file says k3 "unknown", reason "search error" (wave 2 item
                 6h); the new file carries "retried": true
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reader  # noqa: E402

OUT = os.path.join(HERE, "k3")
CODE_GAP, SEARCH_GAP = 6.5, 2.1


class GhClient:
    """Same interface as ghclient.Client.get, over `gh api` with the session token."""

    def __init__(self):
        self.n = 0
        self.last = {"code": 0.0, "search": 0.0}

    def get(self, path, params=None):
        q = urllib.parse.urlencode(params or {})
        u = f"https://api.github.com/{path}" + (f"?{q}" if q else "")
        kind = "code" if path.startswith("search/code") else "search"
        gap = CODE_GAP if kind == "code" else SEARCH_GAP
        fails = 0
        while True:
            w = gap - (time.time() - self.last[kind])
            if w > 0:
                time.sleep(w)
            self.last[kind] = time.time()
            self.n += 1
            args = ["gh", "api", "-X", "GET", "-i", path]
            for k, v in (params or {}).items():
                args += ["-f", f"{k}={v}"]
            p = subprocess.run(args, capture_output=True, text=True)
            head, _, body = p.stdout.partition("\r\n\r\n")
            if not body:
                head, _, body = p.stdout.partition("\n\n")
            st = int(head.split()[1]) if head.startswith("HTTP") else 0
            hd = {l.split(":", 1)[0].lower(): l.split(":", 1)[1].strip() for l in head.splitlines()[1:] if ":" in l}
            try:
                data = json.loads(body) if body.strip() else None
            except Exception:
                data = {"raw": body[:300]}
            if p.stderr.strip():
                sys.stderr.write(f"gh stderr ({st}) {u[:140]}: {p.stderr.strip()[:200]}\n")
            if st in (403, 429):
                msg = json.dumps(data)[:400].lower()
                if st == 429 or hd.get("x-ratelimit-remaining") == "0" or "rate limit" in msg or "abuse" in msg:
                    ra = int(hd.get("retry-after") or 0)
                    reset = int(hd.get("x-ratelimit-reset") or 0)
                    wait = ra + 1 if ra else (max(reset - time.time(), 0) + 3 if reset else 60)
                    sys.stderr.write(f"rate limit {st} on {u[:140]}: waiting {wait:.0f}s\n")
                    time.sleep(wait)
                    continue
            if st == 0 or st >= 500:
                fails += 1
                if fails < 4:
                    time.sleep(5 * fails)
                    continue
            return st, data, hd, u


def redo_errors(repos):
    """Repos whose K3 file is a search error not yet retried."""
    out = []
    for r in repos:
        fn = os.path.join(OUT, r.replace("/", "__") + ".json")
        if os.path.exists(fn):
            d = json.load(open(fn))
            if d.get("k3") == "unknown" and d.get("reason") == "search error" and not d.get("retried"):
                out.append(r)
    return out


def entry(repo):
    import pipeline as P
    p = P.load_pick(repo)
    a = P.results("A")[repo]
    return {"repo": repo, "sha": a["sha"], "test_workflow_file": p["test_workflow_file"]}


def main():
    os.makedirs(OUT, exist_ok=True)
    # the session cannot read per-repo REST: a failed canary is left to the reader's grep fallback
    reader.fetch_tree = lambda c, r, sha: (None, {"status": "not read in session"})
    c = GhClient()
    args = sys.argv[1:]
    redo = set()
    if args and args[0] == "--redo-errors":
        args = args[1:]
        redo = set(redo_errors(args))
        args = [r for r in args if r in redo]
    for repo in args:
        fn = os.path.join(OUT, repo.replace("/", "__") + ".json")
        if os.path.exists(fn) and repo not in redo:
            continue
        t0 = time.time()
        res = reader.k3_check(c, entry(repo), "search")
        res["by"] = "session (gh api, k3session.py)"
        res["read_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if repo in redo:
            res["retried"] = True
        if res.get("route") != "search":
            cf_f = os.path.join(HERE, "n1", "canary_failed.json")
            os.makedirs(os.path.dirname(cf_f), exist_ok=True)
            cf = json.load(open(cf_f)) if os.path.exists(cf_f) else []
            if repo not in cf:
                json.dump(sorted(cf + [repo]), open(cf_f, "w"), indent=0)
            print(f"{repo}: canary failed ({json.dumps(res.get('canary'))[:200]}); grep fallback left to the reader",
                  flush=True)
            continue
        json.dump(res, open(fn, "w"), indent=0)
        print(f"{repo}: k3={res['k3']} hits={len(res.get('hits') or [])} {time.time() - t0:.0f}s calls={c.n}", flush=True)


if __name__ == "__main__":
    main()
