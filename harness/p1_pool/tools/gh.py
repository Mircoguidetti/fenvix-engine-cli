"""Thin wrapper around `gh api` with rate-limit waits (stderr is kept, never silenced)."""
import json, subprocess, sys, time

def api(path, params=None, method="GET", raw=False, accept=None, retries=6):
    cmd = ["gh", "api", "-X", method, "-i", path]
    for k, v in (params or {}).items():
        cmd += ["-f", f"{k}={v}"]
    if accept:
        cmd += ["-H", f"Accept: {accept}"]
    for attempt in range(retries):
        p = subprocess.run(cmd, capture_output=True, text=True)
        out = p.stdout
        head, _, body = out.partition("\r\n\r\n")
        if not body and "\n\n" in out:
            head, _, body = out.partition("\n\n")
        status = int(head.split()[1]) if head.startswith("HTTP") else 0
        hdr = {}
        for line in head.splitlines()[1:]:
            if ":" in line:
                k, v = line.split(":", 1); hdr[k.strip().lower()] = v.strip()
        if status in (403, 429) and ("rate limit" in body.lower() or hdr.get("x-ratelimit-remaining") == "0" or "retry-after" in hdr):
            reset = int(hdr.get("x-ratelimit-reset", time.time() + 60))
            wait = max(int(hdr.get("retry-after", 0)), reset - int(time.time())) + 3
            print(f"[gh] {status} rate limited on {path}; waiting {wait}s", file=sys.stderr, flush=True)
            time.sleep(min(wait, 3700)); continue
        if status >= 500 or status == 0:
            print(f"[gh] {status} on {path}: {p.stderr.strip()[:300]}; retry", file=sys.stderr, flush=True)
            time.sleep(5 * (attempt + 1)); continue
        if raw:
            return status, body, hdr
        try:
            data = json.loads(body) if body.strip() else None
        except json.JSONDecodeError:
            data = body
        return status, data, hdr
    return status, None, hdr
