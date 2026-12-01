"""pays_for_ci: does the picked test job run on a runner the team pays for? (wave 2; founder 2026-12-01: a requirement)

From the test job's `runs-on` in the picked workflow YAML (raw at the SHA, cached in T20_CACHE):
  third-party:<vendor>                 a label starting with a paid runner vendor (blacksmith, buildjet, depot,
                                       namespace/nscloud, ubicloud, warp, runs-on, cirun, actuated)
  self-hosted                          a label `self-hosted`
  larger-or-self-hosted (group: <g>)   a runner group (larger runners and self-hosted runners use groups)
  larger-or-self-hosted (custom label) any other literal label: GitHub larger runners (e.g. ubuntu-latest-8-cores,
                                       macos-14-xlarge) and self-hosted runners both use custom names; static YAML
                                       cannot tell them apart, and both are paid
  github-hosted                        the standard free labels only
  expression                           a `${{ ... }}` left after resolving `matrix.<x>` (first matrix entry) and
                                       `inputs.<x>` (the caller's literal `with:`) -> value unknown
value: yes for the first four, no for github-hosted, unknown for expression. Evidence: raw URL #L<runs-on line>.
"""
from __future__ import annotations

import re

import yaml

import yamlpick as Y

VENDOR = re.compile(r"(?i)^(blacksmith|buildjet|depot|namespace|nscloud|ubicloud|warp|runs-on|cirun|actuated)")
STANDARD = {"ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04", "ubuntu-20.04", "ubuntu-24.04-arm", "ubuntu-22.04-arm",
            "ubuntu-slim", "windows-latest", "windows-2025", "windows-2022", "windows-2019", "windows-11-arm",
            "macos-latest", "macos-26", "macos-15", "macos-15-intel", "macos-14", "macos-13"}
EXPR = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")


def _first(v):
    if isinstance(v, list):
        return v[0] if v else None
    return v


def _resolve(s, job, caller_with):
    def sub(m):
        inner = m.group(1)
        mm = re.fullmatch(r"matrix\.([\w-]+)", inner)
        if mm:
            mat = ((job.get("strategy") or {}).get("matrix") or {})
            if isinstance(mat, dict):
                v = _first(mat.get(mm.group(1)))
                if v is None and isinstance(mat.get("include"), list) and mat["include"]:
                    v = (mat["include"][0] or {}).get(mm.group(1))
                if isinstance(v, (str, int, float)) and "${{" not in str(v):
                    return str(v)
        mm = re.fullmatch(r"inputs\.([\w-]+)", inner)
        if mm and isinstance(caller_with, dict):
            v = caller_with.get(mm.group(1))
            if isinstance(v, (str, int, float)) and "${{" not in str(v):
                return str(v)
        return m.group(0)
    return EXPR.sub(sub, s)


def _labels(ro, job, caller_with):
    """(labels, group) with expressions resolved where literal."""
    if isinstance(ro, str):
        r = _resolve(ro, job, caller_with)
        if r.strip().startswith("[") and r != ro:
            try:
                v = yaml.safe_load(r)
                if isinstance(v, list):
                    return [str(x) for x in v], None
            except Exception:
                pass
        return [r], None
    if isinstance(ro, list):
        return [_resolve(str(x), job, caller_with) for x in ro], None
    if isinstance(ro, dict):
        g = ro.get("group")
        lb = ro.get("labels")
        lb = [lb] if isinstance(lb, str) else (lb or [])
        return [_resolve(str(x), job, caller_with) for x in lb], (_resolve(str(g), job, caller_with) if g else None)
    return [], None


def classify(labels, group):
    for l in labels:
        m = VENDOR.match(l.strip())
        if m:
            v = m.group(1).lower()
            return "yes", "third-party:" + ("namespace" if v == "nscloud" else v)
    if any("${{" in l for l in labels) or (group and "${{" in group):
        return "unknown", "expression"
    if any(l.strip().lower() == "self-hosted" for l in labels):
        return "yes", "self-hosted"
    if group:
        return "yes", f"larger-or-self-hosted (group: {group})"
    if labels and all(l.strip().lower() in STANDARD for l in labels):
        return "no", "github-hosted"
    if not labels:
        return "unknown", "no runs-on"
    return "yes", "larger-or-self-hosted (custom label)"


def _line(text, jid):
    lines = text.splitlines()
    start = next((i for i, x in enumerate(lines) if re.match(rf"^\s+['\"]?{re.escape(str(jid))}['\"]?\s*:", x)), None)
    if start is None:
        return None
    ind = len(lines[start]) - len(lines[start].lstrip())
    for i in range(start + 1, len(lines)):
        x = lines[i]
        if x.strip() and (len(x) - len(x.lstrip())) <= ind:
            break
        if re.match(r"^\s*runs-on\s*:", x):
            return i + 1
    return None


def pays_for_ci(rp, pick):
    tw = pick["test_workflow_file"]
    text = rp.get(tw) or ""
    try:
        y = yaml.safe_load(text) or {}
    except Exception:
        y = {}
    caller_with = None
    if pick.get("caller_job") and pick.get("workflow_path") and pick["workflow_path"] != tw:
        try:
            cy = yaml.safe_load(rp.get(pick["workflow_path"]) or "") or {}
            caller_with = ((cy.get("jobs") or {}).get(pick["caller_job"]) or {}).get("with")
        except Exception:
            caller_with = None
    found = []
    for j in pick.get("jobs") or []:
        jid = j.get("job_id")
        job = ((y.get("jobs") or {}) if isinstance(y, dict) else {}).get(jid) or {}
        ro = job.get("runs-on")
        labels, group = _labels(ro, job, caller_with)
        val, kind = classify(labels, group)
        ln = _line(text, jid)
        found.append({"value": val, "kind": kind, "label": " ".join(labels) + (f" group={group}" if group else ""),
                      "runs_on": ro if isinstance(ro, (str, list, dict)) else None, "job_id": jid,
                      "evidence": Y.raw_url(rp.repo, rp.sha, tw) + (f"#L{ln}" if ln else "")})
    if not found:
        return {"value": "unknown", "kind": "no test job", "label": "", "evidence": Y.raw_url(rp.repo, rp.sha, tw)}
    for want in ("yes", "unknown", "no"):
        hit = next((f for f in found if f["value"] == want), None)
        if hit:
            out = dict(hit)
            out["jobs"] = found
            return out
