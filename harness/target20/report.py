"""TABLE.md and REPORT.md from the built rows (rows.json, written by `pipeline.py build`).

Wave 2 (T3): all categories ranked by DECLARED; the 20, spares, per-app details and e2e jobs.
Reads only local files and the raw cache (item 5 re-analyses the cached workflow YAML of each pick; nothing measured is
read again). Usage: python3 report.py   (after `python3 pipeline.py build`)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pipeline as P  # noqa: E402
import yamlpick as Y  # noqa: E402
import yaml  # noqa: E402

CATS = ("K1", "K2", "K3")
NAMES = {"K1": "K1 Node (Jest, Vitest, node:test)", "K2": "K2 Python (pytest)", "K3": "K3 AI term in test files"}


def dec(r):
    try:
        return float(r.get("DECLARED_min"))
    except (TypeError, ValueError):
        return None


def node_test_jobs(repo, sha, kept):
    """Amendment N1 item 5: (workflow path, job id) of every job that starts Postgres and runs node:test (not e2e),
    from the cached raw workflow YAML."""
    rp = Y.Repo(repo, sha, kept)
    out = []
    for p in sorted(x for x in kept if Y.re.match(r"^\.github/workflows/[^/]+\.ya?ml$", x)):
        t = rp.get(p)
        try:
            y = yaml.safe_load(t) if t else None
        except Exception:
            y = None
        if not isinstance(y, dict):
            continue
        for jid, job in (y.get("jobs") or {}).items():
            if not isinstance(job, dict) or "steps" not in job:
                continue
            try:
                a = rp.analyze_job(jid, job, p, t)
            except Exception:
                continue
            if a["postgres"] and a["runner"] == "node:test" and not a["e2e"]:
                out.append((p, jid))
    return out


def item5(rows):
    """{repo: "N1: node:test job not summed" | "N1: node:test job not summed in another workflow"}."""
    A = P.results("A")
    out = {}
    for r in rows:
        repo = r["url"].split("github.com/")[1]
        p = P.load_pick(repo)
        if not p or p.get("none") or p.get("error") or repo not in A:
            continue
        a = A[repo]
        jobs = node_test_jobs(repo, a["sha"], a["tree"]["kept"])
        summed = {(p["test_workflow_file"], j["job_id"]) for j in p["jobs"]}
        chosen = [x for x in jobs if x[0] == p["test_workflow_file"] and x not in summed]
        other = [x for x in jobs if x[0] != p["test_workflow_file"]]
        if chosen:
            out[repo] = ("N1: node:test job not summed", chosen)
        elif other:
            out[repo] = ("N1: node:test job not summed in another workflow", other)
    return out


def is_node_test(repo):
    p = P.load_pick(repo)
    return bool(p and not p.get("none") and not p.get("error") and any(j.get("runner") == "node:test" for j in p["jobs"]))


def failed_rules(r):
    rs = r.get("reason") or ""
    return [x.strip() for x in rs.split("failed: ", 1)[1].split(",")] if rs.startswith("failed: ") else []


def rank_t3(rows):
    """T3 (founder 2026-12-01): all qualifying rows of K1, K2 and K3 by DECLARED descending (ties: ci_parallel = no
    first, then URL); the 20 = the first 20 (they include the 2 longest >= 30 whenever 2 exist); spares = the next 5.
    Returns (status, twenty, spares, line)."""
    q = [r for r in rows if r.get("decision") == "qualifies"]
    q.sort(key=lambda r: (-float(r["DECLARED_min"]), 0 if r.get("ci_parallel") == "no" else 1, r["url"]))
    twenty, spares = q[:20], q[20:25]
    n30 = sum(1 for r in twenty if float(r["DECLARED_min"]) >= 30)
    done = len(twenty) == 20 and n30 >= 2
    line = (f"{len(q)} qualifying (K1 {sum(1 for r in q if r['category'] == 'K1')}, K2 "
            f"{sum(1 for r in q if r['category'] == 'K2')}, K3 {sum(1 for r in q if r['category'] == 'K3')}); "
            f"{n30} of the 20 with DECLARED >= 30 min; spares: {len(spares)} of 5")
    if not done:
        line += "; the dbsc frame ran out"
    return ("DONE" if done else "NOT DONE"), twenty, spares, line


def link(r):
    return f"[{r['url'].split('github.com/')[1]}]({r['url']})"


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def short(s, n=220):
    s = str(s or "")
    return s if len(s) <= n else s[:n - 3] + "..."


def engine_note(r):
    """Where the engine should win or may not: an assessment from the recorded cells (nothing new is measured)."""
    d = dec(r)
    wins = [f"serial today, {r['DECLARED_min']} min DECLARED (n={r['n']}) in the Postgres test job"]
    if d is not None and d >= 30:
        wins.append(">= 30 min: the largest headroom")
    risks = []
    e2 = num(r.get("e2e_max_min"))
    if e2 is not None and d is not None and e2 > d:
        risks.append(f"e2e jobs take longer ({e2} min DECLARED job sum, longest e2e workflow) and are not the Postgres test job")
    if r.get("pays_for_ci") == "yes":
        risks.append("already on a paid runner (" + short(r.get("pays_for_ci_evidence"), 60).split(" http")[0] + ")")
    if d is not None and d < 15:
        risks.append("under 15 min: a smaller gain ceiling")
    if str(r.get("n_label") or "").startswith("n < 5") or (num(r.get("n")) or 0) < 5:
        risks.append(f"n={r['n']} runs only")
    if r.get("affected_only"):
        risks.append("affected-only runs: the measured runs may not be the full suite")
    if r.get("category") == "K3":
        risks.append(f"AI term in test files ({r.get('k3_classification')})")
    return "; ".join(wins), ("; ".join(risks) or "none recorded")


def e2e_cell(r):
    if r.get("e2e_jobs") in (None, "", "not computed"):
        return "not computed"
    if r["e2e_jobs"] == "none in the test workflow":
        return "none in the test workflow" + (f"; other workflows: {r['e2e_other_min']}" if r.get("e2e_other_min") else "")
    par = "parallel" if ", yes:" in r["e2e_jobs"] else ("serial" if ", no:" in r["e2e_jobs"] else "unknown")
    out = f"{r.get('e2e_min') or 'not measured'}; {par}"
    return out + (f"; other workflows: {r['e2e_other_min']}" if r.get("e2e_other_min") else "")


def t3_section(here=HERE):
    """W2-7: the T3 extension (T3.md, built by t3.py) appended to REPORT.md as its own section."""
    p = os.path.join(here, "T3.md")
    return [""] + open(p).read().rstrip("\n").splitlines() if os.path.exists(p) else []


def main():
    rows = json.load(open(os.path.join(HERE, "rows.json")))
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip()
    status, twenty, spares, tline = rank_t3(rows)
    pool = sum(1 for _ in open(os.path.join(HERE, "hits", "q7.jsonl")))
    a0 = P.results("A0")
    w2read = sum(1 for k, v in a0.items() if P.is_wave2(v))
    if w2read < pool:
        tline = tline.replace("the dbsc frame ran out", f"pool reads in progress (A0 {w2read} of {pool})")
    dtally = collections.Counter(str(r.get("decision")).split(":")[0] for r in rows)
    unknown = [r for r in rows if str(r.get("decision")).startswith("unknown")]
    rerr = [r for r in unknown if str(r.get("decision")).startswith("unknown: read error")]
    waves = collections.Counter(r.get("wave") for r in rows)

    hdr = ("| # | Repository | Category | Language / runner | DECLARED min (n, event) | Serial today | "
           "Company product | Pays for CI | E2E jobs (DECLARED min; serial/parallel) |\n|---|---|---|---|---|---|---|---|---|")

    def row_line(i, r):
        return (f"| {i} | {link(r)} | {r['category']} | {r.get('language')} | {r['DECLARED_min']} (n={r['n']}, "
                f"{r['event']}) | {'yes' if r.get('ci_parallel') == 'no' else r.get('ci_parallel')} | {r.get('company_product')} | {r.get('pays_for_ci')} | "
                f"{e2e_cell(r)} |")

    T = [f"# Target 20 — table (built at {head})", "",
         "Durations are DECLARED: the median of per-run job sums over the qualifying runs of the repository's own CI "
         "(Actions API URLs in REPORT.md). E2E minutes come from the same runs, the same method and the same n.", "",
         f"Status: **{status}** — {tline}.", "", "## The 20", ""]
    T += ([hdr] + [row_line(i + 1, r) for i, r in enumerate(twenty)]) if twenty else ["None qualify yet."]
    T += ["", "## Spares", ""]
    T += ([hdr] + [row_line(i + 21, r) for i, r in enumerate(spares)]) if spares else ["None."]
    open(os.path.join(HERE, "TABLE.md"), "w").write("\n".join(T) + "\n")

    e2_known = [r for r in twenty if num(r.get("e2e_max_min")) is not None]
    e2_longer = [r for r in e2_known if num(r["e2e_max_min"]) > dec(r)]
    e2_none = [r for r in twenty if r.get("e2e_jobs") == "none in the test workflow"]

    R = [status, "", f"# Target 20 — report (built at {head}, branch claude/target-20)", "",
         "Rules: DECLARED >= 10 min in the repository's own CI, at least 2 of the 20 >= 30 min; serial today; Postgres "
         "in the test job; Jest, Vitest, node:test or pytest; a real, active application with human contributors; the "
         "app is a company's product (Organization owner + a paid offer, evidence URL). Pays-for-CI is information only. "
         "No category race: all categories ranked together by DECLARED, longest first.", "",
         f"**{status}: {tline}.**", ""]
    R += ["## E2E jobs against the Postgres test job", "",
          f"- E2E jobs measured (test workflow's runs, or the e2e workflow's own runs, same method and n): {len(e2_known)} of {len(twenty)}.",
          f"- E2E longer than the Postgres unit-test job (DECLARED job sums): **{len(e2_longer)} of {len(twenty)}**"
          + (" — " + ", ".join(link(r) for r in e2_longer) if e2_longer else "") + ".",
          f"- No e2e job in the test workflow: {len(e2_none)} (e2e jobs in other push/PR workflows are listed per app).", ""]
    R += ["## The 20, one by one", ""]
    for i, r in enumerate(twenty + spares):
        repo = r["url"].split("github.com/")[1]
        d = P.a0_of(repo) or {}
        e = P.load_e2e(repo) or {}
        win, risk = engine_note(r)
        tag = "spare " + str(i - 19) if i >= 20 else str(i + 1)
        R += [f"### {tag}. {link(r)}", "",
              f"- What it is: {short(d.get('description') or 'no description', 300)} ({d.get('homepage') or 'no homepage'}; "
              f"{r.get('stars')} stars, {r.get('owner_type')}).",
              f"- Category {r['category']}; language / runner: {r.get('language')}.",
              f"- DECLARED: {r['DECLARED_min']} min, n={r['n']} ({r['event']}); runs: {short(r.get('declared_api_url'), 400)}.",
              f"- Why serial: {short(r.get('ci_parallel_evidence'), 400)}.",
              f"- Postgres: {short(r.get('postgres_evidence'), 300)}.",
              f"- Company product: {short(r.get('company_product_evidence'), 300)}.",
              f"- Pays for CI (information only): {r.get('pays_for_ci')} — {short(r.get('pays_for_ci_evidence'), 300)}.",
              f"- E2E jobs: {short(r.get('e2e_jobs') or 'not computed', 600)}; minutes: {r.get('e2e_min') or 'not measured'}.",
              "- E2E in other push/PR workflows: " + ("; ".join(f"{x['file']} job {x['job_id']} [{x['tool']}, "
                                                                  f"{x['parallel']}, {x.get('runs_on')}]"
                                                                  for x in e.get("other_workflows") or []) or "none")
              + (f"; minutes from their own runs: {r['e2e_other_min']}" if r.get("e2e_other_min") else "") + ".",
              f"- Engine should win: {win}.", f"- Engine may not win (assessment, not measured): {risk}.", ""]
    R += ["## Search, pool and reads", "",
          f"- Wave 1 (q1-q6 search, commit 94ed5371f): rows {waves.get(1, 0)}; its report is in that commit.",
          f"- Wave 2 pool: `hits/q7.jsonl`, {pool} repositories from dbsc@85b36b24 (postgres x runner-term pairs; "
          f"`import_pool.py`). A0 read so far: {w2read}.",
          "- Sources: q1-q6 (GitHub code search), dbsc@85b36b24 (wave 2).", "",
          "Decisions over all rows: " + ", ".join(f"{k} {v}" for k, v in sorted(dtally.items())) + ".", "",
          f"Read errors (unknown, never a fail; one retry each): {len(rerr)}"
          + (" — " + ", ".join(link(r) + f" ({r['reason']})" for r in rerr[:40]) if rerr else "") + ".",
          f"Other unknowns (not read yet, e.g. homepage): {len(unknown) - len(rerr)}.", "",
          "## Requests", "", "| Request | Mode | Entries | Result |", "|---|---|---|---|"]
    for f in sorted(glob.glob(os.path.join(HERE, "requests", "*.json")), key=lambda x: int(os.path.basename(x)[:-5])):
        n = int(os.path.basename(f)[:-5])
        e = json.load(open(f))
        ents = e.get("entries") if isinstance(e, dict) else e
        mode = e.get("mode") if isinstance(e, dict) else ""
        res = os.path.join(HERE, "results", f"{n}.jsonl")
        err = os.path.join(HERE, "results", f"{n}.error.log")
        if os.path.exists(res):
            out = f"results/{n}.jsonl, {sum(1 for _ in open(res))} lines"
        elif os.path.exists(err):
            out = f"results/{n}.error.log: " + open(err).read().strip().splitlines()[-1][:160]
        else:
            out = "no result"
        R.append(f"| {n} | {mode} | {len(ents or [])} | {out} |")
    R += t3_section()
    open(os.path.join(HERE, "REPORT.md"), "w").write("\n".join(R) + "\n")
    print(status, tline)


if __name__ == "__main__":
    main()
