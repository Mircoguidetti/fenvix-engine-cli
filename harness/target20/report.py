"""TABLE.md and REPORT.md from the built rows (rows.json, written by `pipeline.py build`).

Direction rule, the 20 and spares as the spec writes them; Amendment N1 items 5, 7 and 10 added.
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


def direction(q, ge30):
    """Pre-registered rule: leader by >= 3 wins; else the two best combined. Ties: most >= 30, then K1 > K2 > K3."""
    order = sorted(CATS, key=lambda k: (-q[k], -ge30[k], CATS.index(k)))
    a, b = order[0], order[1]
    if q[a] == 0:
        return None, order, "all counts 0"
    if q[a] - q[b] >= 3:
        return [a], order, f"{a} leads {b} by {q[a] - q[b]} (>= 3): direction {a}"
    return [a, b], order, f"no direction from counts: {a} leads {b} by {q[a] - q[b]} (< 3); {a} and {b} combined"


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


def main():
    rows = json.load(open(os.path.join(HERE, "rows.json")))
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip()
    st = P.summary(rows)
    screened, charged, counting = P.counts_of(rows)
    by = {k: [r for r in rows if r.get("category") == k] for k in CATS}
    q = {k: [r for r in by[k] if r.get("decision") == "qualifies"] for k in CATS}
    nq = {k: len(q[k]) for k in CATS}
    ge30 = {k: sum(1 for r in q[k] if dec(r) >= 30) for k in CATS}
    dirc, order, dline = direction(nq, ge30)
    pool = [r for k in (dirc or []) for r in q[k]]
    pool.sort(key=lambda r: (-dec(r), 0 if r.get("ci_parallel") == "no" else 1, r["url"]))
    long30 = [r for r in pool if dec(r) >= 30][:2]
    rest = [r for r in pool if r not in long30]
    ranked = long30 + rest
    twenty, spares = ranked[:20], ranked[20:25]
    done = dirc is not None and len(twenty) == 20 and len(long30) >= 2

    i5 = item5(rows)
    rep = json.load(open(os.path.join(HERE, "n1", "repick.json")))
    repicked_nt = {r for r, v in rep["rows"].items() if v == "node:test"}
    other_runner = sum(1 for v in rep["rows"].values() if str(v).startswith("other runner"))
    cf = sorted(P.canary_failed())

    def stop_of(k):
        if screened[k] >= 60:
            return f"stopped at 60 serial-today screened ({charged[k]} charged)"
        if charged[k] >= 300:
            return f"stopped at 300 charged ({screened[k]} screened; shortfall {60 - screened[k]})"
        return f"candidates ran out at {screened[k]} screened, {charged[k]} charged (shortfall {60 - screened[k]})"

    def n1_counts(k):
        rs = [r for r in by[k] if is_node_test(r["url"].split("github.com/")[1])]
        rp = [r for r in rs if r["url"].split("github.com/")[1] in repicked_nt]
        return {"node:test rows": len(rs), "re-picked": len(rp), "screened": sum(1 for r in rs if r.get("screened")),
                "dropped": sum(1 for r in rs if r.get("decision") == "dropped"),
                "qualifying": sum(1 for r in rs if r.get("decision") == "qualifies"),
                "live-required": sum(1 for r in rs if r.get("k3_classification") == "live-required"),
                "unknown": sum(1 for r in rs if r.get("k3_classification") == "unknown")}

    def c10_counts(k):
        d = [r for r in by[k] if r.get("decision") == "dropped"]
        return (sum(1 for r in d if r.get("n1_c10") == "parallel"), sum(1 for r in d if r.get("n1_c10") == "unknown"))

    def row_line(i, r, extra=""):
        return (f"| {i} | {link(r)} | {r['category']} | {r['DECLARED_min']} (n={r['n']}, {r['event']}) | "
                f"{r.get('ci_parallel')} | {r.get('k3_classification') or ''} | {extra}{(r.get('declared_api_url') or '').split()[0]} |")

    hdr = "| # | Repository | Category | DECLARED min (n, event) | ci_parallel | K3 class | DECLARED API URL |\n|---|---|---|---|---|---|---|"

    # ------------------------------------------------------------------ TABLE.md
    T = [f"# Target 20 — table (built at {head})", "",
         "All durations are DECLARED (median of per-run job sums over the last qualifying runs, from the Actions API "
         "URL given). Rows dropped by the Amendment N1 serial-today filter are charged but never screened.", "",
         "## Counts per category", "",
         "| Category | Charged | Screened (serial today) | Qualifying | Qualifying >= 30 min | live-required (excluded) | K3 unknown (excluded) | C10 dropped: parallel today | C10 dropped: ci_parallel unknown | Stop |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for k in CATS:
        s = st[k]
        cp, cu = c10_counts(k)
        T.append(f"| {NAMES[k]} | {charged[k]} | {screened[k]} | {nq[k]} | {ge30[k]} | {s['live_required']} | "
                 f"{s['k3_unknown']} | {cp} | {cu} | {stop_of(k)} |")
    T += ["", f"K3 `unknown` category (excluded, not charged): {st['unknown_category']}. "
              f"No category (Duration rule 1/3, tree not read, B error): {st['no_category']}. Pending: {st['pending']}.", "",
          "## N1 node:test (Amendment N1 item 7)", "",
          "| Category | node:test rows | of which re-picked | screened | dropped | qualifying | live-required | unknown |",
          "|---|---|---|---|---|---|---|---|"]
    for k in CATS:
        c = n1_counts(k)
        T.append(f"| {k} | " + " | ".join(str(v) for v in c.values()) + " |")
    T += ["", f"Rule 1/3: N before N1 = {rep['n_before']} (`none`/`error` picks just before the re-pick, at "
              f"{rep['head_before']}; the spec gives 208 at 517141d4), k re-picked as node:test = {len(repicked_nt)}; "
              f"N1 re-pick: other runner = {other_runner}.", "",
          "## Direction", "",
          "Rule (pre-registered): the category with the most qualifying repositories wins if it leads the second by >= 3; "
          "otherwise the two best are combined (\"no direction from counts\"). Ties: most DECLARED >= 30 min, then "
          "K1 > K2 > K3.", "",
          f"Qualifying: K1 {nq['K1']}, K2 {nq['K2']}, K3 {nq['K3']} (>= 30 min: K1 {ge30['K1']}, K2 {ge30['K2']}, "
          f"K3 {ge30['K3']}); live-required K3 {st['K3']['live_required']}, K3 unknown {st['K3']['k3_unknown']}.", "",
          f"**Direction: {dline}.**", "",
          "## The 20", "",
          "Order: the 2 longest with DECLARED >= 30 min first, then DECLARED descending (`ci_parallel` = no first on ties).", ""]
    if twenty:
        T += [hdr] + [row_line(i + 1, r) for i, r in enumerate(twenty)]
    else:
        T.append("None qualify.")
    T += ["", f"{len(twenty)} of 20; {len(long30)} with DECLARED >= 30 min (2 required).", "", "## Spares", ""]
    T += ([hdr] + [row_line(i + 21, r) for i, r in enumerate(spares)]) if spares else ["None."]
    open(os.path.join(HERE, "TABLE.md"), "w").write("\n".join(T) + "\n")

    # ------------------------------------------------------------------ near misses
    dir_rows = [r for k in (dirc or list(CATS)) for r in by[k]]
    near = []
    for r in dir_rows:
        f = failed_rules(r)
        if r.get("decision") == "fail" and len(f) == 1:
            repo = r["url"].split("github.com/")[1]
            tag = " (Long possibly under-measured: " + i5[repo][0] + ")" if f == ["long"] and repo in i5 else ""
            near.append((r, f[0] + tag))
    near.sort(key=lambda x: (-(dec(x[0]) or 0), x[0]["url"]))
    dropped_would = []
    for r in dir_rows:
        rs = r.get("reason") or ""
        if r.get("decision") == "dropped" and "read before N1 (qualifies" in rs:
            dropped_would.append(r)

    fail_tally = collections.Counter()
    for r in rows:
        for f in failed_rules(r):
            fail_tally[(r.get("category") or "-", f)] += 1
    dec_tally = collections.Counter((r.get("category") or "-", r.get("decision")) for r in rows)

    # ------------------------------------------------------------------ REPORT.md
    status = "DONE" if done else "NOT DONE"
    R = [status, "", f"# Target 20 — report (built at {head}, branch claude/target-20)", ""]
    if not done:
        why = []
        if dirc is None:
            why.append("all qualifying counts are 0")
        if len(twenty) < 20:
            why.append(f"{len(twenty)} repositories qualify in the chosen direction (20 required)")
        if len(long30) < 2:
            why.append(f"{len(long30)} with DECLARED >= 30 min (2 required)")
        R += ["Why: " + "; ".join(why) + ". No rule was relaxed; the near misses are listed below.", ""]
    R += ["## Phase 1 (passed, commit 554645f8c)", "",
          "| Repository | Test workflow | Event | DECLARED | n |", "|---|---|---|---|---|",
          "| getsentry/sentry | backend.yml (devservices) | push | 11.83 min | 5 |",
          "| outline/outline | replacement 1 | push | 3.73 min | 5 |",
          "| formbricks/formbricks | replacement 2 | merge_group | 17.53 min | 5 |", "",
          "Replaced: twentyhq/twenty (results/2.jsonl: merge_group, 0 qualifying of 30 runs examined, jobs read for 30 runs) "
          "and calcom/cal.com (results/2.jsonl: pull_request_target, 3 qualifying runs, fewer than 5). Replacements in the "
          "spec's order: outline/outline passed; n8n-io/n8n and documenso/documenso failed rule 1 (results/3.jsonl, "
          "commit 9ef3ceb02); formbricks/formbricks passed. "
          "Search route: `search` (route.json): code and issue search both returned 200 with total_count >= 1 for "
          "getsentry/sentry (285, 8374), outline/outline (31, 1152) and formbricks/formbricks (609, 1251) from the "
          "workflow token (results/1.jsonl). Interpretation, recorded: the route was decided on the final phase-1 set "
          "(calcom/cal.com, replaced, returned code total_count 0 and issues 422); a candidate whose canary fails uses "
          "the grep fallback.", "",
          "## Counts", ""]
    R += T[T.index("## Counts per category") + 2:T.index("## Direction")]
    R += ["## Direction and the 20", "", f"**{dline}.** The 20 and the spares are in TABLE.md: {len(twenty)} of 20, "
          f"{len(long30)} with DECLARED >= 30 min.", ""]
    R += ["## Shortfalls", ""] + [f"- {k}: {stop_of(k)}." for k in CATS] + [""]
    R += ["## Near misses (one failed rule each, chosen direction" + ("" if dirc else ": all categories") + ")", ""]
    if near:
        R += ["| Repository | Category | DECLARED min (n) | Failed rule |", "|---|---|---|---|"]
        R += [f"| {link(r)} | {r['category']} | {r['DECLARED_min']} ({r['n']}) | {f} |" for r, f in near]
    else:
        R.append("None.")
    R += ["", "Rows read before N1 that would qualify but are dropped by the serial-today filter (C10): "
          + (", ".join(f"{link(r)} ({r['category']}, {r['DECLARED_min']} min; {r.get('ci_parallel')})" for r in dropped_would)
             or "none") + ".", ""]
    R += ["## What failed and why", "", "Decisions per category:", "", "| Category | Decision | Rows |", "|---|---|---|"]
    R += [f"| {c} | {d} | {n} |" for (c, d), n in sorted(dec_tally.items(), key=lambda x: (x[0][0], str(x[0][1])))]
    R += ["", "Failed rules among screened rows that fail (a row can fail several):", "", "| Category | Rule | Rows |",
          "|---|---|---|"]
    R += [f"| {c} | {f} | {n} |" for (c, f), n in sorted(fail_tally.items())]
    R += ["", "## Amendment N1 item 5: node:test jobs not summed", ""]
    if i5:
        R += [f"- {k}: {v[0]} ({'; '.join(f'{p} job {j}' for p, j in v[1])})" for k, v in sorted(i5.items())]
    else:
        R.append("None found.")
    R += ["", "## What could not be checked", "",
          f"- K3 canary failed (route fallback to grep in the reader): {len(cf)} — " + (", ".join(cf) or "none") + ".",
          f"- K3 `unknown` (grep cap or no static evidence): category unknown {st['unknown_category']}, "
          f"K3 classification unknown {st['K3']['k3_unknown']}.",
          f"- Rows with no category from errors: " + str(sum(1 for r in rows if (r.get('reason') or '').startswith(('B error', 'tree not read')))) + ".",
          f"- Pending (A or pick done, B not read when phase 2 ended): {st['pending']}.",
          "- Never-read dropped rows: `long`, DECLARED, `n` and `event` are \"not read (N1 C10 drop)\" (acceptance "
          "criterion 2 does not apply to those cells, item 9d).", "",
          "## Known gaps (Amendment N1 item 10)", "",
          "`borp`; Windows `node.exe` or `.\\` paths; plain `node file.js` importing `node:test`; `node ${{ ... }} --test`; "
          "`tsx watch --test`; other Node options with a separate value (`--max-old-space-size 4096`); "
          "`--test-concurrency` in `NODE_OPTIONS`; script text past the 160 characters of the evidence; `make`/`tox`/`nox` "
          "bodies (not in the trail: a `-n` there is unseen); a `cd` inside a resolved script; a pytest config found from a "
          "test-path argument; `PYTEST_ADDOPTS` set at workflow level or via `$GITHUB_ENV`; a config only in a parent "
          "directory or merged by `mergeConfig`/`extends`; `--splits N --group ${{ matrix.<x> }}`, `x` no shard name.", "",
          "## Interpretations and incidents, recorded", "",
          "- K3 code searches run from the session (`k3session.py`, `gh api`, one code search per 6.5 s, waits on "
          "403/429, never parallel) and the B requests carry the result: the workflow token's code-search budget was far "
          "below 10/min. Request 18 spent 310 of its 350 minutes in 86 search/code 429 waits and was cancelled at the job "
          "timeout; its results were lost (`results/18.error.log`); request 19 replaced it. The reader step now has a "
          "330-minute deadline so partial results are committed.",
          "- A canary that fails in the session writes no K3 file; the row goes to the reader, which applies the grep "
          "fallback (`n1/canary_failed.json`).",
          "- Reusable workflows with several callers: one pick entry per caller (fix in commit c10872390).",
          "- Phase-2 pick order, applied as written without hand-tuning: among workflows with a Postgres test job, the "
          "one triggered by push first, then merge_group, pull_request, pull_request_target, then file name. So "
          "twentyhq/twenty gets `ci-main.yaml` -> `ci-example-app-hello-world.yaml` (not the server integration-test "
          "workflow of phase 1), and topoteretes/cognee gets `test_suites.yml` -> `e2e_tests.yml`, because none of its "
          "jobs there is flagged as end-to-end by the job/step text.",
          "- Amendment N1 applied from commit 8331e2fe: node:test runner, `ci_parallel` order, query 6, re-pick of the "
          "rule 1/3 rows, and the serial-today filter. Rows read by B before N1 keep every read cell; only decision "
          "and reason change (9f).", "",
          "## Commands and observed results", "",
          "Every reader request is `harness/target20/requests/<n>.json`, run by `.github/workflows/target20-reader.yml`; "
          "its result is `results/<n>.jsonl` (or `.error.log`), committed by the workflow with the run id in the commit "
          "message. Session commands: `python3 search.py` (6 queries x 10 pages = 6,000 hits, `hits/q1-q6.jsonl`), "
          "`python3 pipeline.py a0|next-a|pick|repick-n1|parallel-all|k3-todo|next-b|build`, `python3 k3session.py`, "
          "`python3 -m unittest -v test_n1` (53 tests OK, `n1/tests_after_item_9.txt`), `python3 report.py`.", "",
          "| Request | Mode | Entries | Result |", "|---|---|---|---|"]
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
    open(os.path.join(HERE, "REPORT.md"), "w").write("\n".join(R) + "\n")
    print(status, dline, f"twenty={len(twenty)} ge30={len(long30)} item5={len(i5)} near={len(near)}")


if __name__ == "__main__":
    main()
