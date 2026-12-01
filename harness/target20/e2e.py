"""End-to-end jobs of the picked test workflow (founder 2026-12-01, item 4; information, not a rule).

An e2e job: a job of the test workflow (and of the caller, for a reusable one), not a picked test job, whose steps run
`playwright test`, `cypress run` / the Cypress action or `wdio run`, or whose id/name says e2e / end-to-end /
playwright / cypress and whose run steps name e2e or test (gate jobs without such a step are not e2e jobs).
parallel: "parallel" when the job is a matrix of more than one entry (shards) or Playwright runs with its default
workers or fullyParallel; "serial" for Cypress without --parallel, or Playwright with --workers=1 / workers: 1 on CI
(process.env.CI is true on GitHub Actions); "unknown" otherwise. Minutes come from the B read (reader.runs_b, the same
qualifying runs as the suite): DECLARED job-time sum and wall time, medians.
"""
from __future__ import annotations

import re

import yaml

import yamlpick as Y

TOOL = [("playwright", re.compile(r"\bplaywright\s+test\b", re.I)),
        ("cypress", re.compile(r"\bcypress\s+run\b|cypress-io/github-action", re.I)),
        ("webdriverio", re.compile(r"\bwdio\s+run\b", re.I))]
RUNS_TESTS = re.compile(r"(?i)\b(e2e|test|tests)\b")
E2E_NAME = re.compile(r"(?i)\be2e\b|end[- ]to[- ]end|playwright|cypress")


def _steps_text(job):
    out = []
    for s in job.get("steps") or []:
        if isinstance(s, dict):
            out.append(str(s.get("run") or ""))
            out.append(str(s.get("uses") or ""))
            if isinstance(s.get("with"), dict):
                out.append(" ".join(str(v) for v in s["with"].values()))
    return "\n".join(out)


def _matrix_size(job):
    m = (job.get("strategy") or {}).get("matrix")
    if not isinstance(m, dict):
        return 1 if not m else 0  # an expression matrix: size unknown
    n = 1
    for k, v in m.items():
        if k in ("include", "exclude"):
            continue
        if isinstance(v, list):
            n *= max(len(v), 1)
        else:
            return 0
    inc = m.get("include")
    if isinstance(inc, list) and len(m) == 1:
        n = len(inc)
    return n


def _pw_config(rp, wd):
    for base in ([wd] if wd not in (None, "", ".") else []) + [""]:
        for ext in ("ts", "js", "mjs", "cjs", "mts"):
            p = (base.rstrip("/") + "/" if base else "") + f"playwright.config.{ext}"
            t = rp.get(p)
            if t:
                return p, t
    return None, None


def _rx(name, prefix):
    parts = re.split(r"(\$\{\{.*?\}\})", str(name))
    rx = "".join(".*?" if p.startswith("${{") else re.escape(p) for p in parts)
    rx += r"( \(.*\))?"
    return (re.escape(prefix) + " / " + rx) if prefix else rx


def e2e_other(rp, pick):
    """e2e jobs in the repository's other push/PR-triggered workflows (measured later, for the 20 only, from that
    workflow's own runs)."""
    seen = {pick["test_workflow_file"], pick.get("workflow_path")}
    out = []
    for path in sorted(p for p in rp.kept if re.match(r"^\.github/workflows/[^/]+\.ya?ml$", p) and p not in seen):
        try:
            y = yaml.safe_load(rp.get(path) or "") or {}
        except Exception:
            continue
        if not isinstance(y, dict) or not (set(Y.on_of(y)) & {"push", "pull_request", "merge_group", "pull_request_target"}):
            continue
        fake = {"test_workflow_file": path, "workflow_path": path, "caller_job": None, "jobs": []}
        out += e2e_jobs(rp, fake)
    return out


def e2e_jobs(rp, pick):
    picked = {j.get("job_id") for j in pick.get("jobs") or []}
    files = [(pick["test_workflow_file"], pick.get("caller_job") and (pick.get("workflow_path") != pick["test_workflow_file"]))]
    if pick.get("workflow_path") and pick["workflow_path"] != pick["test_workflow_file"]:
        files.append((pick["workflow_path"], False))
    out = []
    for path, is_callee in files:
        text = rp.get(path) or ""
        try:
            y = yaml.safe_load(text) or {}
        except Exception:
            continue
        prefix = None
        if is_callee:
            try:
                cy = yaml.safe_load(rp.get(pick["workflow_path"]) or "") or {}
                cj = (cy.get("jobs") or {}).get(pick["caller_job"]) or {}
                prefix = cj.get("name") or pick["caller_job"]
            except Exception:
                prefix = pick["caller_job"]
        for jid, job in ((y.get("jobs") or {}) if isinstance(y, dict) else {}).items():
            if not isinstance(job, dict) or "steps" not in job or (path == pick["test_workflow_file"] and jid in picked):
                continue
            body = _steps_text(job)
            tool = next((t for t, rx in TOOL if rx.search(body)), None)
            if not tool:
                runs = "\n".join(str(st.get("run") or "") for st in job.get("steps") or [] if isinstance(st, dict))
                if not (E2E_NAME.search(f"{jid} {job.get('name') or ''}") and RUNS_TESTS.search(runs)):
                    continue
                tool = next((t for t in ("playwright", "cypress", "puppeteer", "selenium") if t in body.lower()), "other")
            n = _matrix_size(job)
            ev = Y.raw_url(rp.repo, rp.sha, path)
            par, why = "unknown", ""
            if n > 1 or re.search(r"--shard\b", body):
                par, why = "parallel", f"matrix of {n} jobs" if n > 1 else "--shard"
            elif tool == "cypress":
                par, why = ("parallel", "cypress --parallel") if re.search(r"--parallel\b", body) else ("serial", "cypress runs spec files one at a time")
            elif tool == "playwright":
                m = re.search(r"--workers[ =]['\"]?(\S+?)['\"]?(\s|$)", body)
                if m:
                    par, why = ("serial" if m.group(1) == "1" else "parallel"), f"--workers={m.group(1)}"
                else:
                    wd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory")
                    cp, ct = _pw_config(rp, wd)
                    lines = [l for l in (ct or "").splitlines() if not l.strip().startswith(("//", "/*", "*"))]
                    txt = "\n".join(lines)
                    w = re.search(r"\bworkers\s*:\s*([^,\n}]+)", txt)
                    if w:
                        v = w.group(1).strip()
                        mm = re.match(r"process\.env\.CI\s*\?\s*([^:]+?)\s*:\s*(.+)$", v)
                        v = mm.group(1).strip() if mm else v
                        par = "serial" if v.strip("'\"") == "1" else "parallel"
                        why = f"{cp} workers: {w.group(1).strip()}"
                        ev = Y.raw_url(rp.repo, rp.sha, cp)
                    elif cp and re.search(r"fullyParallel\s*:\s*true", txt):
                        par, why, ev = "parallel", f"{cp} fullyParallel: true", Y.raw_url(rp.repo, rp.sha, cp)
                    else:
                        par, why = "parallel", "Playwright default workers (half the runner's cores)" + (f", {cp}" if cp else "")
            ro = job.get("runs-on")
            out.append({"job_id": jid, "name": job.get("name") or jid, "file": path, "tool": tool, "parallel": par,
                        "runs_on": ro if isinstance(ro, (str, list, dict)) else None,
                        "why": why, "evidence": ev, "regex": _rx(job.get("name") or jid, prefix), "matrix_jobs": n})
    return out
