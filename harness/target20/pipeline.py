"""Phase 2 driver (session side). Subcommands:

  a0              write the next A0 request(s) for deduped hits without an A0 result
  next-a N        write an A request for the next N pre-filtered candidates (star order) without an A result
  pick            run the YAML pick for every candidate with an A result and no pick yet
  next-b N        write a B request for the next N picked candidates (star order) with run_for = counting categories
  build           write candidates.csv, TABLE.md and print the counts
  status          print the counts
"""
from __future__ import annotations

import csv
import datetime as dt
import glob
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yamlpick as Y  # noqa: E402
import rules as RL  # noqa: E402

NOW = dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc)
REQ, RES, PICKS = (os.path.join(HERE, d) for d in ("requests", "results", "picks"))
PHASE1 = {"getsentry/sentry", "twentyhq/twenty", "calcom/cal.com"}
os.makedirs(PICKS, exist_ok=True)


def results(mode):
    out = {}
    for f in sorted(glob.glob(os.path.join(RES, "*.jsonl")), key=lambda x: int(re.sub(r"\D", "", os.path.basename(x).split(".")[0]) or 0)):
        n = int(os.path.basename(f).split(".")[0])
        try:
            req = json.load(open(os.path.join(REQ, f"{n}.json")))
        except Exception:
            continue
        if req.get("mode") != mode or req.get("phase1") or n in (1, 2):
            continue
        for l in open(f):
            if l.strip():
                d = json.loads(l)
                d["_request"] = n
                out[d["repo"]] = d
    return out


def next_n():
    ns = [int(os.path.basename(f).split(".")[0]) for f in glob.glob(os.path.join(REQ, "*.json"))]
    return max(ns or [0]) + 1


def write_req(obj):
    n = next_n()
    json.dump(obj, open(os.path.join(REQ, f"{n}.json"), "w"), indent=0)
    print(f"request {n}: mode {obj['mode']} {len(obj['entries'])} entries")
    return n


def route():
    return json.load(open(os.path.join(HERE, "route.json")))["route"]


def hits_repos():
    seen, order = set(), []
    for f in sorted(glob.glob(os.path.join(HERE, "hits", "q*.jsonl"))):
        for l in open(f):
            d = json.loads(l)
            if d["repo"] not in seen:
                seen.add(d["repo"])
                order.append(d["repo"])
    return order


def prefiltered():
    a0 = results("A0")
    out = []
    for r in hits_repos():
        d = a0.get(r)
        if not d or d.get("status") != 200:
            continue
        pushed = RL.iso(d["pushed_at"])
        if (d["owner_type"] == "Organization" or d["stars"] >= 50) and (NOW - pushed).days <= 30 \
                and not d["fork"] and not d["archived"]:
            out.append(d)
    out.sort(key=lambda d: (-d["stars"], d["full_name"].lower()))
    return out


def ls_remote(repo):
    p = subprocess.run(["git", "ls-remote", f"https://github.com/{repo}", "HEAD"], capture_output=True, text=True, timeout=120)
    if p.returncode != 0 or not p.stdout.strip():
        sys.stderr.write(f"ls-remote {repo}: rc={p.returncode} {p.stderr.strip()[:200]}\n")
        return None
    return p.stdout.split()[0]


def load_pick(repo):
    f = os.path.join(PICKS, repo.replace("/", "__") + ".json")
    return json.load(open(f)) if os.path.exists(f) else None


K3DIR = os.path.join(HERE, "k3")
PARDIR = os.path.join(HERE, "parallel")
CANARY_FAILED = os.path.join(HERE, "n1", "canary_failed.json")


def load_k3(repo):
    f = os.path.join(K3DIR, repo.replace("/", "__") + ".json")
    return json.load(open(f)) if os.path.exists(f) else None


def load_par(repo):
    f = os.path.join(PARDIR, repo.replace("/", "__") + ".json")
    return json.load(open(f)) if os.path.exists(f) else None


def canary_failed():
    return set(json.load(open(CANARY_FAILED))) if os.path.exists(CANARY_FAILED) else set()


def c10(par):
    """Amendment N1 item 9d: (dropped?, reason)."""
    if not par:
        return False, ""
    if par["value"] == "yes":
        return True, "N1: runs parallel today (C10)"
    if par["value"] == "unknown":
        return True, "N1: ci_parallel unknown, config not literal (C10)"
    return False, ""


def write_par(r, p, rp, n_kept):
    """Item 9a: parallel/<owner>__<repo>.json = {value, evidence, config_url, note}."""
    os.makedirs(PARDIR, exist_ok=True)
    rp.n_kept = n_kept or 0
    d = Y.parallel_n1(p, rp)
    d["repo"] = r
    json.dump(d, open(os.path.join(PARDIR, r.replace("/", "__") + ".json"), "w"), indent=1)
    return d


def cmd_parallel_all():
    A = results("A")
    n = 0
    for f in sorted(glob.glob(os.path.join(PICKS, "*.json"))):
        p = json.load(open(f))
        if p.get("none") or p.get("error"):
            continue
        r = next((x for x in A if x.replace("/", "__") + ".json" == os.path.basename(f)), None)
        if r is None:
            continue
        a = A[r]
        d = write_par(r, p, Y.Repo(r, a["sha"], a["tree"]["kept"]), a["tree"].get("n_kept"))
        n += 1
        print(r, d["value"], d["evidence"][:100], d.get("note", ""), flush=True)
    print("parallel files:", n)


def cmd_a0():
    have = results("A0")
    todo = [r for r in hits_repos() if r not in have]
    for i in range(0, len(todo), 300):
        write_req({"mode": "A0", "entries": [{"repo": r} for r in todo[i:i + 300]]})


def cmd_next_a(n):
    have = results("A")
    pending = set()
    for f in glob.glob(os.path.join(REQ, "*.json")):
        q = json.load(open(f))
        if q["mode"] == "A" and not os.path.exists(os.path.join(RES, os.path.basename(f)[:-5] + ".jsonl")):
            pending |= {e["repo"] for e in q["entries"]}
    ent = []
    for d in prefiltered():
        if d["full_name"] in have or d["full_name"] in pending:
            continue
        sha = ls_remote(d["full_name"])
        if not sha:
            continue
        ent.append({"repo": d["full_name"], "sha": sha, "default_branch": d["default_branch"]})
        if len(ent) >= n:
            break
    if ent:
        write_req({"mode": "A", "route": route(), "entries": ent})


def cmd_pick():
    A = results("A")
    for r, a in A.items():
        if load_pick(r) is not None or "tree" not in a or not (a["tree"] or {}).get("kept"):
            continue
        try:
            rp = Y.Repo(r, a["sha"], a["tree"]["kept"])
            p = rp.pick(results("A0")[r]["default_branch"])
        except Exception as e:
            p = {"error": repr(e)[:300]}
        if p is None:
            p = {"none": True}
        else:
            if "error" not in p:
                p["ci_parallel"] = Y.parallel_of(p, rp)
        json.dump(p, open(os.path.join(PICKS, r.replace("/", "__") + ".json"), "w"), indent=1, default=str)
        if not p.get("none") and not p.get("error"):
            write_par(r, p, rp, a["tree"].get("n_kept"))
        print(r, "->", p.get("workflow_file"), p.get("test_workflow_file"), p.get("runner"), p.get("error", ""))


def node_test_pick(p):
    """Amendment N1 item 5: a pick is kept on re-pick only if a test job runs node:test or its runner evidence has a
    `node --run` hop."""
    return any(j.get("runner") == "node:test" or any(" node --run " in x for x in j["evidence"].get("runner", []))
               for j in p.get("jobs") or [])


def cmd_repick_n1():
    """Amendment N1 item 5: re-pick only the `Duration rule 1/3` rows (pick `none`/`error`); other pick files stay."""
    A, a0 = results("A"), results("A0")
    out_f = os.path.join(HERE, "n1", "repick.json")
    os.makedirs(os.path.dirname(out_f), exist_ok=True)
    done = json.load(open(out_f)) if os.path.exists(out_f) else {"rows": {}}
    rows = done["rows"]
    files = sorted(glob.glob(os.path.join(PICKS, "*.json")))
    before = [f for f in files if (lambda q: q.get("none") or q.get("error"))(json.load(open(f)))]
    done.setdefault("n_before", len(before))
    done.setdefault("head_before", subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                                                  text=True, cwd=HERE).stdout.strip())
    for f in before:
        old = json.load(open(f))
        r = next((x for x in A if x.replace("/", "__") + ".json" == os.path.basename(f)), None)
        if r is None or r in rows:
            continue
        a = A[r]
        try:
            rp = Y.Repo(r, a["sha"], a["tree"]["kept"])
            p = rp.pick(a0[r]["default_branch"])
        except Exception as e:
            p = {"error": repr(e)[:300]}
        if p is None:
            outcome = "none"
        elif p.get("error"):
            outcome = "error: " + p["error"][:200]
        elif node_test_pick(p):
            outcome = "node:test"
            p["ci_parallel"] = Y.parallel_of(p, rp)
            p["n1_repick"] = {"before": "none" if old.get("none") else "error: " + str(old.get("error"))[:200]}
            json.dump(p, open(f, "w"), indent=1, default=str)
            if os.path.isdir(PARDIR):
                write_par(r, p, rp, a["tree"].get("n_kept"))
        else:
            outcome = f"other runner ({p.get('runner')}, {p.get('test_workflow_file')})"
        rows[r] = outcome
        json.dump(done, open(out_f, "w"), indent=1)
        print(r, "->", outcome, flush=True)
    c = {}
    for v in rows.values():
        k = v.split(" ")[0].rstrip(":")
        c[k] = c.get(k, 0) + 1
    done["counts"] = c
    json.dump(done, open(out_f, "w"), indent=1)
    print("N before:", done["n_before"], "at", done["head_before"], "outcomes:", c)


def base_category(p):
    return "K2" if p.get("runner") == "pytest" else "K1"


def counts_of(rows):
    """(screened, charged, counting) from evaluated rows. Item 9e: a category stops at 60 serial-today screened or
    300 charged (dropped rows included)."""
    screened = {k: 0 for k in ("K1", "K2", "K3")}
    charged = {k: 0 for k in ("K1", "K2", "K3")}
    for r in rows:
        c = r.get("category")
        if c in charged and r.get("charged"):
            charged[c] += 1
            if r.get("screened"):
                screened[c] += 1
    return screened, charged, still_counting(screened, charged)


def still_counting(screened, charged):
    return [k for k in ("K1", "K2", "K3") if screened[k] < 60 and charged[k] < 300]


def counting_state():
    """Counts per category from the built rows; returns (screened, charged, counting set)."""
    return counts_of(evaluate())


def b_entry(r, A, a0, p, counting):
    return {"repo": r, "sha": A[r]["sha"], "default_branch": a0[r]["default_branch"],
            "workflow_file": p["workflow_file"], "test_workflow_file": p["test_workflow_file"],
            "caller_job": p["caller_job"], "test_job_names": p["test_job_names"],
            "events": [{"event": e["event"], "fork_ok": e.get("fork_ok")} for e in p["events"]],
            "base_category": base_category(p), "run_for": list(counting)}


def pending_b():
    pending = set()
    for f in glob.glob(os.path.join(REQ, "*.json")):
        q = json.load(open(f))
        stem = os.path.join(RES, os.path.basename(f)[:-5])
        if q["mode"] == "B" and not q.get("phase1") and not os.path.exists(stem + ".jsonl") \
                and not os.path.exists(stem + ".error.log"):
            pending |= {e["repo"] for e in q["entries"]}
    return pending


def plan_b(n, dry=False):
    """Entries of the next B request (Amendment N1 items 9d-9f), in star order.
    Returns (entries, k3_todo, counting, screened, charged), this batch's slots counted.

    - a row dropped by the serial-today filter with a K3 file: no entry (evaluate() has charged it already, note a);
    - a dropped row whose K3 canary failed (no K3 file): an entry with "c10_drop": true (only the K3 check is read);
    - a serial-today row: a normal entry, carrying its K3 file; its category's slot is counted at once;
    - a B result whose runs the old stop rule skipped, serial today, in a counting category: an entry carrying its
      stored k3 result (9f); it was charged already, so it adds to screened only (note a);
    - a row with no K3 file whose K3 check has not run: the plan stops there (k3_todo) unless dry, so the session K3
      check (k3session.py) runs first, in star order.
    """
    B, A, a0 = results("B"), results("A"), results("A0")
    pending = pending_b()
    screened, charged, counting = counts_of(evaluate())
    cf = canary_failed()
    ent, todo, would = [], [], 0
    for d in prefiltered():
        if not counting or len(ent) + would >= n:
            break
        r = d["full_name"]
        if r in pending or r not in A:
            continue
        p = load_pick(r)
        if p is None:
            break  # keep star order: stop at the first candidate not yet picked
        if p.get("none") or p.get("error"):
            continue
        par = load_par(r)
        if par is None:
            break  # every pick has its parallel/ file after step 2b
        drop, dreason = c10(par)
        if r in B:
            b = B[r]
            runs = b.get("runs") or {}
            if not drop and not b.get("error") and str(runs.get("skipped", "")).startswith("category ") \
                    and b.get("category") in counting:
                e = b_entry(r, A, a0, p, counting)
                e["k3"] = b["k3"]
                e["n1_9f"] = "runs skipped by the old stop rule; serial today; category still counting"
                ent.append(e)
                screened[b["category"]] += 1
                counting = still_counting(screened, charged)
            continue
        k3 = load_k3(r)
        if k3 is None and r not in cf:
            todo.append(r)
            if not dry:
                break
            if not drop:
                would += 1
            continue
        if drop:
            if k3 is not None:
                continue  # charged only, by evaluate()
            e = b_entry(r, A, a0, p, counting)
            e["c10_drop"] = True
            e["c10_reason"] = dreason
            ent.append(e)
            continue
        e = b_entry(r, A, a0, p, counting)
        if k3 is not None:
            e["k3"] = k3
            cat = "K3" if k3.get("k3") == "K3" else base_category(p)
            if cat in counting:
                screened[cat] += 1
                charged[cat] += 1
                counting = still_counting(screened, charged)
        ent.append(e)
    return ent, todo, counting, screened, charged


def cmd_next_b(n):
    ent, todo, counting, _, _ = plan_b(n)
    if ent:
        write_req({"mode": "B", "route": route(), "entries": ent})
    print("counting:", counting, "| K3 check still to run (star order):", len(todo))


def cmd_k3_todo(n):
    """Rows the next cmd_next_b reaches that have no K3 file yet, in star order (for k3session.py)."""
    todo = plan_b(n, dry=True)[1]
    print(" ".join(todo))


# ------------------------------------------------------------------ evaluation
COLS = ["url", "sha", "stars", "owner_type", "category", "base_runner", "test_workflow", "event", "DECLARED_min", "n",
        "declared_api_url", "ci_parallel", "ci_parallel_evidence", "affected_only", "k3_classification", "k3_evidence",
        "search_route", "real_app", "real_app_evidence", "humans", "humans_evidence", "last_commit",
        "last_commit_evidence", "closed_90d", "closed_90d_evidence", "org_or_50", "org_or_50_evidence",
        "agents", "agents_evidence", "postgres", "postgres_evidence", "runner", "runner_evidence", "long",
        "long_evidence", "k3_eligible", "decision", "reason"]


def evaluate():
    a0, A, B = results("A0"), results("A"), results("B")
    rows = []
    for d in prefiltered():
        r = d["full_name"]
        if r not in A:
            continue
        a = A[r]
        row = {"url": f"https://github.com/{r}", "sha": a.get("sha"), "stars": d["stars"], "owner_type": d["owner_type"],
               "search_route": None}
        p = load_pick(r)
        if p is None:
            continue
        sha = a.get("sha")
        if "tree" not in a or (a.get("tree") or {}).get("status") != 200:
            row.update(decision="fail", reason=f"tree not read: {a.get('error') or a.get('tree')}", category="")
            rows.append(row)
            continue
        if p.get("none") or p.get("error"):
            row.update(category="", postgres="fail", runner="fail", decision="fail",
                       reason="Duration rule 1/3: no test job that starts Postgres and runs pytest/jest/vitest/node:test (not e2e)"
                       + (f" ({p.get('error')})" if p.get("error") else ""))
            rows.append(row)
            continue
        j0 = p["jobs"][0]
        row.update(base_runner=p["runner"], test_workflow=raw_wf(r, sha, p),
                   postgres="pass", postgres_evidence=" | ".join(j["postgres"] for j in p["jobs"]),
                   runner="pass", runner_evidence=" -> ".join(j0["evidence"]["runner"]),
                   ci_parallel=p["ci_parallel"][0], ci_parallel_evidence=p["ci_parallel"][1],
                   affected_only="affected-only CI " + next((j["affected"] for j in p["jobs"] if j.get("affected")), "")
                   if any(j.get("affected") for j in p["jobs"]) else "")
        ra = RL.real_app(r, sha, a["tree"]["kept"], d)
        pro = RL.professional(d, a)
        ag = RL.agents(r, sha, a)
        row.update(real_app=pf(ra), real_app_evidence=ev(ra))
        for k, c in pro.items():
            row[k], row[k + "_evidence"] = pf(c), ev(c)
        row.update(agents=pf(ag), agents_evidence=ev(ag))
        par = load_par(r)
        drop, dreason = c10(par)
        if par:
            row.update(ci_parallel=par["value"], ci_parallel_evidence=par["evidence"]
                       + (f" (config {par['config_url']})" if par.get("config_url") and par["config_url"] not in par["evidence"] else "")
                       + (f" - {par['note']}" if par.get("note") else ""))
        b = B.get(r)
        k3f = load_k3(r)
        if b and b.get("error"):
            row.update(category="", decision="fail", reason=f"B error {b['error'][:200]}", charged=False)
            rows.append(row)
            continue
        if not b and not (drop and k3f is not None):
            row.update(category=base_category(p), decision="pending", charged=False,
                       reason="B not read" if not drop else "N1 C10 drop: K3 check not run yet")
            rows.append(row)
            continue
        k3 = b["k3"] if b else k3f
        row["search_route"] = k3.get("route")
        cat = b["category"] if b else ("K3" if k3f.get("k3") == "K3" else base_category(p))
        row["category"] = cat
        row["charged"] = cat in ("K1", "K2", "K3")
        if cat == "unknown":
            row.update(k3_classification="unknown", k3_evidence=k3.get("reason", ""), decision="excluded",
                       reason="K3 unknown (" + k3.get("reason", "") + ")", charged=False)
            rows.append(row)
            continue
        runs = (b or {}).get("runs") or {}
        if drop:
            # Amendment N1 item 9d-9f: charged, never screened; a row never read keeps "not read" cells
            row["n1_c10"] = "unknown" if par["value"] == "unknown" else "parallel"
            if not b or runs.get("skipped"):
                NR = "not read (N1 C10 drop)"
                row.update(long=NR, DECLARED_min=NR, n=NR, event=NR)
                if cat == "K3":
                    row.update(k3_classification="not classified (N1 C10 drop)",
                               k3_evidence=((k3.get("hits") or [{}])[0]).get("url", ""))
                else:
                    row.update(k3_classification="n/a (no K3 term in test files)",
                               k3_evidence=(k3.get("canary") or {}).get("url", ""))
                row.update(decision="dropped", reason=dreason, screened=False)
                rows.append(row)
                continue
        if runs.get("skipped"):
            row.update(decision="not screened", reason=runs["skipped"], screened=False)
            rows.append(row)
            continue
        if cat == "K3":
            kc, kev = RL.k3_class(r, sha, k3, a, p)
            row.update(k3_classification=kc, k3_evidence=kev, k3_eligible="pass" if kc in ("mocked", "recorded", "skipped") else "fail")
        else:
            row.update(k3_classification="n/a (no K3 term in test files)", k3_evidence=" ".join(
                (k3.get("canary") or {}).get("url", "") for _ in [0]), k3_eligible="n/a")
        if runs.get("chosen_event"):
            row.update(event=runs["chosen_event"], DECLARED_min=runs["declared_min"], n=runs["n"],
                       declared_api_url=" ".join(x["api_url"] for x in runs["runs"]),
                       long="pass" if runs["declared_min"] >= 10 else "fail",
                       long_evidence=f"DECLARED median of {runs['n']} runs = {runs['declared_min']} min")
            if any(x.get("label") for x in runs["runs"]):
                row["event"] += " (some runs: base unverified (fork PR))"
        else:
            tried = "; ".join(f"{e['event']}: {len(e['qualifying'])} qualifying of {len(e['examined'])} examined"
                              for e in runs.get("events", []))
            row.update(DECLARED_min="", n=runs.get("n", 0), long="fail", event="",
                       long_evidence=f"fewer than 3 qualifying runs ({tried}; jobs read for {runs.get('jobs_runs_fetched')} runs)",
                       declared_api_url=" ".join(u for e in runs.get("events", []) for u in e.get("list_urls", [])[:1]))
        row["screened"] = not drop
        checks = ["real_app", "humans", "last_commit", "closed_90d", "org_or_50", "agents", "postgres", "runner", "long"]
        if cat == "K3":
            checks.append("k3_eligible")
        failed = [c for c in checks if row.get(c) != "pass"]
        if cat == "K3" and row.get("k3_classification") in ("live-required", "unknown"):
            row.update(decision="excluded", reason=f"K3 {row['k3_classification']}; failed: {', '.join(failed) or 'none'}")
        elif failed:
            row.update(decision="fail", reason="failed: " + ", ".join(failed))
        else:
            row.update(decision="qualifies", reason="all rules pass")
        if drop:  # 9f: read by B before the filter; every read cell stays, only decision and reason change
            row.update(decision="dropped", reason=f"{dreason}; read before N1 ({row['decision']}: {row['reason']})")
        rows.append(row)
    return rows


def raw_wf(r, sha, p):
    s = Y.raw_url(r, sha, p["workflow_path"])
    if p["test_workflow_file"] != p["workflow_path"]:
        s += f" job {p['caller_job']} -> " + Y.raw_url(r, sha, p["test_workflow_file"])
    return s


def pf(c):
    return "pass" if c["pass"] else "fail"


def ev(c):
    return (c["evidence"] + (" — " + c["note"] if c["note"] else "")).strip(" —")


def cmd_build():
    rows = evaluate()
    with open(os.path.join(HERE, "candidates.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow(row)
    json.dump(rows, open(os.path.join(HERE, "rows.json"), "w"), indent=0, default=str)
    st = summary(rows)
    print(json.dumps(st, indent=1))
    return rows, st


def summary(rows):
    st = {}
    for k in ("K1", "K2", "K3"):
        rs = [r for r in rows if r.get("category") == k]
        st[k] = {"charged": sum(1 for r in rs if r.get("charged")),
                 "screened": sum(1 for r in rs if r.get("screened")),
                 "qualifying": sum(1 for r in rs if r.get("decision") == "qualifies"),
                 "qualifying_ge30": sum(1 for r in rs if r.get("decision") == "qualifies" and float(r["DECLARED_min"]) >= 30),
                 "live_required": sum(1 for r in rs if r.get("k3_classification") == "live-required"),
                 "k3_unknown": sum(1 for r in rs if r.get("k3_classification") == "unknown")}
    st["unknown_category"] = sum(1 for r in rows if r.get("category") == "unknown")
    st["no_category"] = sum(1 for r in rows if r.get("category") == "")
    st["pending"] = sum(1 for r in rows if r.get("decision") == "pending")
    return st


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "a0":
        cmd_a0()
    elif c == "next-a":
        cmd_next_a(int(sys.argv[2]))
    elif c == "pick":
        cmd_pick()
    elif c == "repick-n1":
        cmd_repick_n1()
    elif c == "parallel-all":
        cmd_parallel_all()
    elif c == "k3-todo":
        cmd_k3_todo(int(sys.argv[2]))
    elif c == "next-b":
        cmd_next_b(int(sys.argv[2]))
    elif c == "build":
        cmd_build()
    elif c == "status":
        print(counting_state())
