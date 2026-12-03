"""GitHub side of the speed number (work order point 5): DECLARED job durations from the Actions API.

GitHub = median of ``started_at`` to ``completed_at`` of the job in the last 10 successful runs of the job's workflow
on the default branch, with the run URLs. A matrix job (several jobs matching ``name_regex`` in one run) is combined
per run as the suite spec says: ``sum`` (the shards' work, each paying its own setup) or ``max`` (the run's critical
path). Any API failure -> UNKNOWN with the reason; there is no fallback number.

The HTTP client is ``harness/target20/ghclient.py`` (branch claude/target-20 at 2255ca7), copied here as
``ghclient.py`` so the exam directory stays self-contained under its manifest.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import statistics

import ghclient

N_RUNS = 10


def _ts(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def job_seconds(job: dict) -> float | None:
    if not job.get("started_at") or not job.get("completed_at"):
        return None
    return (_ts(job["completed_at"]) - _ts(job["started_at"])).total_seconds()


def combine(jobs: list[dict], how: str) -> float | None:
    secs = [job_seconds(j) for j in jobs]
    if not secs or None in secs:
        return None
    return sum(secs) if how == "sum" else max(secs)


def declared(spec: dict, client=None) -> dict:
    gh = spec.get("github") or {}
    out = {"label": "UNKNOWN", "median_s": None, "runs": [], "reason": None, "how": gh.get("combine", "max")}
    try:
        client = client or ghclient.Client(os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "")
    except RuntimeError as e:
        out["reason"] = str(e)
        return out
    repo = spec["repo"]
    st, info, _, u = client.get(f"repos/{repo}")
    if st != 200:
        out["reason"] = f"GET {u} -> {st}: {str(info.get('message') if isinstance(info, dict) else info)[:200]}"
        return out
    branch = info["default_branch"]
    wf = os.path.basename(spec["workflow"])
    rx = re.compile(gh["name_regex"])
    for _, runs, st, u in client.pages(f"repos/{repo}/actions/workflows/{wf}/runs",
                                       {"branch": branch, "event": gh.get("event", "push")}, key="workflow_runs",
                                       max_pages=5):
        if runs is None:
            out["reason"] = f"GET {u} -> {st}"
            return out
        for r in runs:
            if r.get("head_branch") != branch:
                continue
            st2, data, _, u2 = client.get(f"repos/{repo}/actions/runs/{r['id']}/jobs", {"per_page": 100,
                                                                                        "filter": "latest"})
            if st2 != 200:
                out["reason"] = f"GET {u2} -> {st2}"
                return out
            jobs = [j for j in data.get("jobs", []) if rx.fullmatch(j.get("name", ""))]
            if not jobs or any(j.get("conclusion") != "success" for j in jobs):
                continue
            s = combine(jobs, out["how"])
            if s is None:
                continue
            out["runs"].append({"run": r["html_url"], "jobs": [j["html_url"] for j in jobs], "seconds": s,
                                "created_at": r.get("created_at")})
            if len(out["runs"]) == N_RUNS:
                break
        if len(out["runs"]) == N_RUNS:
            break
    if not out["runs"]:
        out["reason"] = f"no successful run of a job matching {gh['name_regex']!r} on {branch}"
        return out
    out["median_s"] = statistics.median(r["seconds"] for r in out["runs"])
    out["label"] = f"DECLARED (GitHub Actions API, n={len(out['runs'])}, {out['how']} per run)"
    if len(out["runs"]) < N_RUNS:
        out["reason"] = f"only {len(out['runs'])} successful runs found (asked {N_RUNS})"
    return out
