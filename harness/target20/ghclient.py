"""GitHub REST GET client for the target-20 reader (workflow token).

Every request is a GET. Rate limits (spec "The reader workflow"): on a 403/429 rate-limit response the client waits
until ``x-ratelimit-reset`` (or ``retry-after``) and resumes; it never gives up on a rate limit. Search calls are paced
and never parallel: code search at most one call per 6.5 s (10/min), other search at most one per 2.1 s (30/min).
Transport errors and 5xx are tried 4 times, then the last answer is returned and the caller records it.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
UA = "fenvix-research"
CORE_GAP = 0.15
CODE_SEARCH_GAP = 6.5
SEARCH_GAP = 2.1


def log(msg: str) -> None:
    sys.stderr.write(time.strftime("%H:%M:%S ") + msg + "\n")
    sys.stderr.flush()


class Client:
    def __init__(self, token: str):
        if not token:
            raise RuntimeError("GITHUB_TOKEN missing")
        self.token = token
        self.n = 0
        self.last = {"core": 0.0, "code": 0.0, "search": 0.0}

    def url(self, path: str, params: dict | None = None) -> str:
        u = path if path.startswith("http") else f"{API}/{path.lstrip('/')}"
        if params:
            u += ("&" if "?" in u else "?") + urllib.parse.urlencode(params)
        return u

    def _kind(self, u: str) -> str:
        p = urllib.parse.urlparse(u).path
        if p.startswith("/search/code"):
            return "code"
        if p.startswith("/search/"):
            return "search"
        return "core"

    def _raw(self, u: str):
        req = urllib.request.Request(u, method="GET", headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
                return r.status, {k.lower(): v for k, v in r.headers.items()}, json.loads(body or b"null")
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                data = {"raw": body[:500]}
            return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, data
        except Exception as e:  # network error
            return 0, {}, {"exception": repr(e)[:300]}

    def get(self, path: str, params: dict | None = None):
        """Return (status, data, headers, url)."""
        u = self.url(path, params)
        kind = self._kind(u)
        gap = {"core": CORE_GAP, "code": CODE_SEARCH_GAP, "search": SEARCH_GAP}[kind]
        fails = 0
        while True:
            w = gap - (time.time() - self.last[kind])
            if w > 0:
                time.sleep(w)
            self.last[kind] = time.time()
            self.n += 1
            st, hd, data = self._raw(u)
            if st in (403, 429):
                msg = json.dumps(data)[:400].lower()
                if st == 429 or hd.get("x-ratelimit-remaining") == "0" or "rate limit" in msg or "abuse" in msg:
                    ra = int(hd.get("retry-after") or 0)
                    reset = int(hd.get("x-ratelimit-reset") or 0)
                    wait = ra + 1 if ra else (max(reset - time.time(), 0) + 3 if reset else 60)
                    log(f"rate limit {st} on {u[:140]}: waiting {wait:.0f}s until x-ratelimit-reset {reset}")
                    time.sleep(wait)
                    continue
            if st == 0 or st >= 500:
                fails += 1
                if fails < 4:
                    log(f"transport {st} on {u[:140]}: retry {fails}")
                    time.sleep(5 * fails)
                    continue
            return st, data, hd, u

    def pages(self, path: str, params: dict | None = None, max_pages: int = 10**6, key: str | None = None,
              stop=None):
        """Yield (page_no, items, status, url) for ``per_page=100`` pages until an empty or short page,
        ``max_pages`` or ``stop(items)`` returns True."""
        params = dict(params or {})
        params.setdefault("per_page", 100)
        for page in range(1, max_pages + 1):
            params["page"] = page
            st, data, hd, u = self.get(path, params)
            if st != 200:
                yield page, None, st, u
                return
            items = data.get(key, []) if key else data
            yield page, items, st, u
            if len(items) < params["per_page"] or (stop and stop(items)):
                return
