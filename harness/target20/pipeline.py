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
HITS = os.path.join(HERE, "hits")
WAVE2_FROM = 29          # A0 requests >= 29 belong to wave 2 (plan items 4 and 7)
A0_BATCH = 3000          # plan item 8
_RES_CACHE = {}
PHASE1 = {"getsentry/sentry", "twentyhq/twenty", "calcom/cal.com"}
os.makedirs(PICKS, exist_ok=True)


def results(mode):
    """Results of one mode, keyed by the requested repo; a later request (a retry) replaces an earlier one.
    Loaded once per command (cache keyed by the files' names and sizes)."""
    files = glob.glob(os.path.join(RES, "*.jsonl"))
    sig = (mode, tuple(sorted((f, os.path.getsize(f)) for f in files)))
    if sig in _RES_CACHE:
        return _RES_CACHE[sig]
    out = _results(mode)
    _RES_CACHE.clear()
    _RES_CACHE[sig] = out
    return out


def _results(mode):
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
    """Deduped by lowercase name, first spelling kept (plan item 2)."""
    seen, order = set(), []
    for f in sorted(glob.glob(os.path.join(HITS, "q*.jsonl"))):
        for l in open(f):
            if not l.strip():
                continue
            d = json.loads(l)
            k = d["repo"].lower()
            if k not in seen:
                seen.add(k)
                order.append(d["repo"])
    return order


def a0_index(a0=None):
    """A0 results keyed by the requested name and by lowercase full_name (renamed repositories, plan item 2)."""
    a0 = results("A0") if a0 is None else a0
    idx = {}
    for k, d in a0.items():
        idx[k] = d
        if d.get("full_name"):
            idx.setdefault(d["full_name"].lower(), d)
    return idx


def a0_of(r, idx=None):
    idx = a0_index() if idx is None else idx
    return idx.get(r) or idx.get(r.lower())


def is_wave2(d):
    return (d or {}).get("_request", 0) >= WAVE2_FROM


def time_base(d, key="read_at"):
    """Plan item 7: wave-2 rows use the read_at of their own read; wave-1 rows keep 2026-11-30."""
    if is_wave2(d) and d.get(key):
        return RL.iso(d[key])
    return NOW


OFFTARGET = os.path.join(HERE, "offtarget.json")  # W2-9 founder D2 = A: repos removed as off-target (pytest only)


def offtarget():
    return {x.lower() for x in json.load(open(OFFTARGET))["repos"]} if os.path.exists(OFFTARGET) else set()


def prefiltered():
    """One row per lowercase full_name, star order. W2-9: repos in offtarget.json are left out."""
    idx = a0_index()
    out, seen = [], offtarget()
    for r in hits_repos():
        d = a0_of(r, idx)
        if not d or d.get("status") != 200 or d["full_name"].lower() in seen:
            continue
        seen.add(d["full_name"].lower())
        pushed = RL.iso(d["pushed_at"])
        if (d["owner_type"] == "Organization" or d["stars"] >= 50) and (time_base(d) - pushed).days <= 30 \
                and not d["fork"] and not d["archived"]:
            out.append(d)
    out.sort(key=lambda d: (-d["stars"], d["full_name"].lower()))
    return out


def a0_todo():
    """Hits with no A0 result, and A0 reads that failed with 429/5xx not yet retried (plan item 6g)."""
    idx = a0_index()
    out = []
    for r in hits_repos():
        d = a0_of(r, idx)
        if d is None:
            out.append({"repo": r})
        elif (d.get("status") == 429 or (d.get("status") or 0) >= 500 or d.get("status") == 0) and not d.get("retry"):
            out.append({"repo": r, "retry": True})
    return out


def a0_errors():
    idx = a0_index()
    return [(r, d.get("status")) for r in hits_repos() for d in [a0_of(r, idx)] if d and d.get("status") != 200]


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
PAYDIR = os.path.join(HERE, "pays")


def load_pay(repo):
    f = os.path.join(PAYDIR, repo.replace("/", "__") + ".json")
    return json.load(open(f)) if os.path.exists(f) else None


def write_pay(r, p, rp):
    import paysci
    os.makedirs(PAYDIR, exist_ok=True)
    d = paysci.pays_for_ci(rp, p)
    d["repo"] = r
    json.dump(d, open(os.path.join(PAYDIR, r.replace("/", "__") + ".json"), "w"), indent=1, default=str)
    return d


E2EDIR = os.path.join(HERE, "e2e")


def load_e2e(repo):
    f = os.path.join(E2EDIR, repo.replace("/", "__") + ".json")
    return json.load(open(f)) if os.path.exists(f) else None


def write_e2e(r, p, rp):
    import e2e
    os.makedirs(E2EDIR, exist_ok=True)
    d = {"repo": r, "jobs": e2e.e2e_jobs(rp, p), "other_workflows": e2e.e2e_other(rp, p)}
    json.dump(d, open(os.path.join(E2EDIR, r.replace("/", "__") + ".json"), "w"), indent=1, default=str)
    return d


def cmd_extras_all():
    """pays/ and e2e/ for every pick that has none yet (wave-1 picks; raw reads come from T20_CACHE)."""
    A = results("A")
    n = 0
    for f in sorted(glob.glob(os.path.join(PICKS, "*.json"))):
        p = json.load(open(f))
        if p.get("none") or p.get("error"):
            continue
        r = next((x for x in A if x.replace("/", "__") + ".json" == os.path.basename(f)), None)
        if r is None or (load_pay(r) and "other_workflows" in (load_e2e(r) or {})):
            continue
        rp = Y.Repo(r, A[r]["sha"], A[r]["tree"]["kept"])
        pay = write_pay(r, p, rp)
        ej = write_e2e(r, p, rp)
        n += 1
        print(r, pay["value"], pay["kind"], "| e2e:", [(j["tool"], j["parallel"]) for j in ej["jobs"]], flush=True)
    print("extras written:", n)


def cmd_next_h(n):
    """Mode H for rows whose only open rule is company_product (homepage not read yet)."""
    have = results("H")
    a0 = a0_index()
    ent = []
    for row in evaluate():
        r = row["url"].split("github.com/")[1]
        if r in have or not str(row.get("decision", "")).startswith("unknown: company_product"):
            continue
        hp = (a0_of(r, a0) or {}).get("homepage")
        if hp:
            ent.append({"repo": r, "homepage": hp})
        if len(ent) >= n:
            break
    if ent:
        write_req({"mode": "H", "entries": ent})
    print("H entries:", len(ent))


E_EVENTS = ("push", "merge_group", "pull_request")


def e_entry(r, e2e, branch, event, test_measured):
    """Mode E entry: one item per workflow file whose e2e jobs are not measured yet (the test workflow's only when its
    B read has no e2e record), the unit job's chosen event first."""
    by = {}
    src = list(e2e.get("other_workflows") or []) + ([] if test_measured else list(e2e.get("jobs") or []))
    for j in src:
        f = j["file"].split("/")[-1]
        by.setdefault(f, [])
        if j["regex"] not in by[f]:
            by[f].append(j["regex"])
    evs = [event] + [x for x in E_EVENTS if x != event] if event else list(E_EVENTS)
    return {"repo": r, "default_branch": branch, "workflows": [
        {"file": f, "job_names": rx, "events": [{"event": x} for x in evs]} for f, rx in by.items()]}


def cmd_next_e(n):
    """Mode E for qualifying rows and rows open only on company_product, longest DECLARED first."""
    have = results("E")
    a0 = a0_index()
    rows = [x for x in evaluate() if x.get("decision") == "qualifies"
            or str(x.get("decision", "")).startswith("unknown: company_product")]
    rows.sort(key=lambda x: -float(x.get("DECLARED_min") or 0))
    ent = []
    for row in rows:
        r = row["url"].split("github.com/")[1]
        e2 = load_e2e(r)
        if r in have or not e2:
            continue
        e = e_entry(r, e2, (a0_of(r, a0) or {}).get("default_branch") or "main", (row.get("event") or "").split(" ")[0],
                    test_measured=bool(row.get("e2e_min")))
        if e["workflows"]:
            ent.append(e)
        if len(ent) >= n:
            break
    if ent:
        write_req({"mode": "E", "entries": ent})
    print("E entries:", len(ent))


def homepage_of(r):
    return results("H").get(r)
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


def cmd_a0(limit=None):
    todo = a0_todo()
    if limit:
        todo = todo[:limit]
    for i in range(0, len(todo), A0_BATCH):
        write_req({"mode": "A0", "entries": todo[i:i + A0_BATCH]})


def a_read_errors(a):
    """Plan item 6 a-d: the A read paths that failed."""
    errs = []
    if (a.get("tree") or {}).get("status") not in (None, 200):
        errs.append(f"tree {a['tree']['status']}")
    co = a.get("contributors") or {}
    if co.get("status") not in (None, 200):
        errs.append(f"contributors {co['status']}")
    cm = a.get("commits") or {}
    if cm.get("status") not in (None, 200):
        errs.append(f"commits {cm['status']}")
    if not cm.get("last_commit") and cm.get("head_status") not in (None, 200):
        errs.append(f"head commit {cm['head_status']}")
    cl = a.get("closed") or {}
    if cl.get("status") not in (None, 200):
        errs.append(f"closed {cl['status']}")
    if a.get("error"):
        errs.append("A error")
    return errs


def a_retry_todo():
    A = results("A")
    return [d["full_name"] for d in prefiltered() if d["full_name"] in A and a_read_errors(A[d["full_name"]])
            and not A[d["full_name"]].get("retry")]


def cmd_next_a(n):
    have = results("A")
    pending = set()
    for f in glob.glob(os.path.join(REQ, "*.json")):
        q = json.load(open(f))
        if q["mode"] == "A" and not any(os.path.exists(os.path.join(RES, os.path.basename(f)[:-5] + x))
                                        for x in (".jsonl", ".partial.jsonl")):
            pending |= {e["repo"] for e in q["entries"]}
    ent = []
    for r in a_retry_todo():  # plan item 6: re-requested once
        if r not in pending and len(ent) < n:
            ent.append({"repo": r, "sha": have[r]["sha"], "default_branch": a0_of(r)["default_branch"], "retry": True})
    for d in prefiltered():
        if len(ent) >= n:
            break
        if d["full_name"] in have or d["full_name"] in pending:
            continue
        if is_wave2(d) and d.get("owner_type") != "Organization":  # fails company_product: no A read spent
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
    idx = a0_index()
    off = offtarget()
    for r, a in A.items():
        if r.lower() in off or load_pick(r) is not None or "tree" not in a or not (a["tree"] or {}).get("kept"):
            continue
        try:
            rp = Y.Repo(r, a["sha"], a["tree"]["kept"])
            p = rp.pick(a0_of(r, idx)["default_branch"])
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
            write_pay(r, p, rp)
            write_e2e(r, p, rp)
        print(r, "->", p.get("workflow_file"), p.get("test_workflow_file"), p.get("runner"), p.get("error", ""))


def pick_fail_reason(p):
    """Why a `none`/`error` pick fails; Amendment W2-A1: a repo whose only Postgres test jobs test a library, SDK or
    client package fails `runner` with "only a library job"."""
    if p.get("library_only"):
        return p["library_only"]
    return ("Duration rule 1/3: no test job that starts Postgres and runs jest/vitest/node:test (not e2e; pytest is off-target, W2-9)"
            + (f" ({p.get('error')})" if p.get("error") else ""))


def node_test_pick(p):
    """Amendment N1 item 5: a pick is kept on re-pick only if a test job runs node:test or its runner evidence has a
    `node --run` hop."""
    return any(j.get("runner") == "node:test" or any(" node --run " in x for x in j["evidence"].get("runner", []))
               for j in p.get("jobs") or [])


def cmd_repick_n1():
    """Amendment N1 item 5: re-pick only the `Duration rule 1/3` rows (pick `none`/`error`); other pick files stay."""
    A, a0 = results("A"), a0_index()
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
            p = rp.pick(a0_of(r, a0)["default_branch"])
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


ALL = ["K1", "K2", "K3"]


def b_entry(r, A, d, p, counting=None):
    """d: the row's A0 record (found by a0_index, so renamed repositories work). Wave 2: run_for = all categories."""
    br = d.get("default_branch") or a0_of(r)["default_branch"]
    return {"repo": r, "sha": A[r]["sha"], "default_branch": br,
            "workflow_file": p["workflow_file"], "test_workflow_file": p["test_workflow_file"],
            "caller_job": p["caller_job"], "test_job_names": p["test_job_names"],
            "events": [{"event": e["event"], "fork_ok": e.get("fork_ok")} for e in p["events"]],
            "base_category": base_category(p), "run_for": list(ALL),
            "e2e_job_names": [j["regex"] for j in (load_e2e(r) or {}).get("jobs", [])]}


def b_read_errors(runs):
    """Plan item 6 e-f: runs-list pages and run jobs that could not be read."""
    errs = []
    for ev in (runs or {}).get("events") or []:
        if ev.get("list_status") not in (None, 200):
            errs.append(f"runs list {ev['event']} {ev['list_status']}")
        nj = sum(1 for x in ev.get("examined") or [] if x.get("reason") == "jobs not read")
        if nj:
            errs.append(f"jobs not read x{nj}")
    return errs


def b_needs_retry(b):
    runs = (b or {}).get("runs") or {}
    return bool(b_read_errors(runs)) and (runs.get("n") or 0) < 5 and not b.get("retry")


def t3_stop(rows):
    """T3 (founder 2026-12-01): stop when >= 25 qualify (20 + 5 spares) and >= 2 of them have DECLARED >= 30."""
    q = [r for r in rows if r.get("decision") == "qualifies"]
    n30 = sum(1 for r in q if float(r["DECLARED_min"]) >= 30)
    return len(q) >= 25 and n30 >= 2, len(q), n30


def pending_b():
    pending = set()
    for f in glob.glob(os.path.join(REQ, "*.json")):
        q = json.load(open(f))
        stem = os.path.join(RES, os.path.basename(f)[:-5])
        if q["mode"] == "B" and not q.get("phase1") and not os.path.exists(stem + ".jsonl") \
                and not os.path.exists(stem + ".error.log"):
            pending |= {e["repo"] for e in q["entries"]}
    return pending


def plan_b(n, dry=False, runners=None):
    """Entries of the next B request, in star order. Returns (entries, k3_todo, counting, screened, charged).

    Wave 2 (plan items 3-6, founder 2026-12-01): no category caps; run_for = all categories;
    - a wave-2 row dropped by the serial-today filter: no K3 check, no entry (category "not checked");
    - a wave-2 row whose owner is not an Organization: no K3 check, no entry (fails company_product);
    - a B result with a read error and n < 5, not yet retried: one retry entry carrying its k3;
    - a B result whose runs the old stop rule skipped, serial today: a 9f entry carrying its stored k3;
    - wave-1 rows keep the N1 behaviour (dropped with a K3 file: no entry; canary failed: c10_drop entry);
    - a row with no K3 file whose K3 check has not run: the plan stops there (k3_todo) unless dry.
    screened/charged are the N1 counts, kept as information (the caps no longer stop anything).
    """
    B, A = results("B"), results("A")
    pending = pending_b()
    screened, charged, counting = counts_of(evaluate())
    cf = canary_failed()
    ent, todo, would = [], [], 0
    for d in prefiltered():
        if len(ent) + would >= n:
            break
        r = d["full_name"]
        if r in pending or r not in A:
            continue
        p = load_pick(r)
        if p is None:
            if (A[r].get("tree") or {}).get("status") not in (None, 200):
                continue  # W2-2: the A tree read failed (e.g. 404): never pickable, so it must not stop the plan
            break  # keep star order: stop at the first candidate not yet picked
        if p.get("none") or p.get("error"):
            continue
        if runners and p.get("runner") not in runners:
            continue  # W2-4 Node first (coordinator 2026-12-03): only these runners in this plan
        par = load_par(r)
        if par is None:
            break
        drop, dreason = c10(par)
        if r in B:
            b = B[r]
            runs = b.get("runs") or {}
            if drop or b.get("error"):
                continue
            if b_needs_retry(b):
                e = b_entry(r, A, d, p)
                e["k3"], e["retry"] = b["k3"], True
                ent.append(e)
            elif str(runs.get("skipped", "")).startswith("category "):
                e = b_entry(r, A, d, p)
                e["k3"] = b["k3"]
                e["n1_9f"] = "runs skipped by the old stop rule; serial today; caps retired (wave 2)"
                ent.append(e)
                cat = b.get("category")
                if cat in screened:
                    screened[cat] += 1
            continue
        if is_wave2(d) and (drop or d.get("owner_type") != "Organization"):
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
            e = b_entry(r, A, d, p)
            e["c10_drop"] = True
            e["c10_reason"] = dreason
            ent.append(e)
            continue
        e = b_entry(r, A, d, p)
        if k3 is not None:
            e["k3"] = k3
            cat = "K3" if k3.get("k3") == "K3" else base_category(p)
            if cat in screened:
                screened[cat] += 1
                charged[cat] += 1
        ent.append(e)
    return ent, todo, still_counting(screened, charged), screened, charged


def runner_arg(i):
    """Optional comma-separated runner filter at argv[i] (W2-4), e.g. vitest,node:test."""
    return set(sys.argv[i].split(",")) if len(sys.argv) > i else None


def cmd_next_b(n, runners=None):
    ent, todo, counting, _, _ = plan_b(n, runners=runners)
    if ent:
        write_req({"mode": "B", "route": route(), "entries": ent})
    print("counting:", counting, "| K3 check still to run (star order):", len(todo))


def cmd_k3_todo(n, runners=None):
    """Rows the next cmd_next_b reaches that have no K3 file yet, in star order (for k3session.py)."""
    todo = plan_b(n, dry=True, runners=runners)[1]
    print(" ".join(todo))


# ------------------------------------------------------------------ evaluation
COLS = ["url", "sha", "stars", "owner_type", "wave", "language", "category", "base_runner", "test_workflow", "event",
        "DECLARED_min", "n", "n_label", "declared_api_url", "ci_parallel", "ci_parallel_evidence", "affected_only",
        "k3_classification", "k3_evidence", "search_route", "real_app", "real_app_evidence", "humans",
        "humans_evidence", "last_commit", "last_commit_evidence", "closed_90d", "closed_90d_evidence", "org_or_50",
        "org_or_50_evidence", "agents", "agents_evidence", "postgres", "postgres_evidence", "runner", "runner_evidence", "app_test_evidence",
        "long", "long_evidence", "k3_eligible", "company_product", "company_product_evidence", "pays_for_ci",
        "pays_for_ci_evidence", "e2e_jobs", "e2e_min", "e2e_other_min", "decision", "reason"]

NR = "not read (N1 C10 drop)"


def decide(row, checks):
    """fail if any rule fails; else unknown (read error or unread source, never a fail); else qualifies."""
    failed = [c for c in checks if row.get(c) not in ("pass", "unknown")]
    unk = [c for c in checks if row.get(c) == "unknown"]
    if failed:
        row.update(decision="fail", reason="failed: " + ", ".join(failed)
                   + (f" (unknown: {', '.join(unk)})" if unk else ""))
    elif unk:
        notes = [str(row.get(c + "_note") or c) for c in unk]
        if all(n.startswith("read error") for n in notes):
            row.update(decision="unknown: read error " + ", ".join(n[len("read error "):] for n in notes),
                       reason="read error after one retry" if row.get("_retried") else "read error (retry pending)")
        else:
            row.update(decision="unknown: " + "; ".join(f"{c}: {row.get(c + '_note') or ''}" for c in unk),
                       reason="not a fail; excluded until read")
    else:
        row.update(decision="qualifies", reason="all rules pass")


def evaluate():
    A, B = results("A"), results("B")
    rows = []
    for d in prefiltered():
        r = d["full_name"]
        if r not in A:
            continue
        a = A[r]
        w2 = is_wave2(d)
        row = {"url": f"https://github.com/{r}", "sha": a.get("sha"), "stars": d["stars"], "owner_type": d["owner_type"],
               "search_route": None, "wave": 2 if w2 else 1, "language": d.get("language") or ""}
        p = load_pick(r)
        if p is None:
            continue
        sha = a.get("sha")
        if "tree" not in a or (a.get("tree") or {}).get("status") != 200:
            st = (a.get("tree") or {}).get("status")
            if w2 and not a.get("retry"):
                row.update(decision=f"unknown: read error tree {st}", reason="retry pending", category="")
            else:
                row.update(decision="fail" if not w2 else f"unknown: read error tree {st}",
                           reason=f"tree not read: {a.get('error') or a.get('tree')}", category="")
            rows.append(row)
            continue
        if p.get("none") or p.get("error"):
            row.update(category="", postgres="pass" if p.get("library_only") else "fail", runner="fail", decision="fail",
                       reason=pick_fail_reason(p))
            rows.append(row)
            continue
        j0 = p["jobs"][0]
        row["language"] = (row["language"] + " / " if row["language"] else "") + p["runner"]
        row.update(base_runner=p["runner"], test_workflow=raw_wf(r, sha, p),
                   postgres="pass", postgres_evidence=" | ".join(j["postgres"] for j in p["jobs"]),
                   runner="pass", runner_evidence=" -> ".join(j0["evidence"]["runner"]),
                   app_test_evidence=" | ".join(
                       f"{j.get('job_id', '?')}: {j.get('app_test') or 'test target UNKNOWN (pick before W2-A1)'}; backend start: "
                       + (j.get("backend_start") or "no step starts the app backend") for j in p["jobs"])
                   + (f" | library jobs skipped: {'; '.join(p['library_skipped'])}" if p.get("library_skipped") else ""),
                   ci_parallel=p["ci_parallel"][0], ci_parallel_evidence=p["ci_parallel"][1],
                   affected_only="affected-only CI " + next((j["affected"] for j in p["jobs"] if j.get("affected")), "")
                   if any(j.get("affected") for j in p["jobs"]) else "")
        pay = load_pay(r)
        if pay:
            row.update(pays_for_ci=pay["value"], pays_for_ci_evidence=f"{pay['kind']} {pay.get('label', '')} {pay['evidence']}".strip())
        else:
            row.update(pays_for_ci="unknown", pays_for_ci_evidence="not computed")
        ej = (load_e2e(r) or {}).get("jobs")
        row["e2e_jobs"] = "; ".join(f"{j['name']} [{j['tool']}, {j['parallel']}: {j['why']}] {j['evidence']}"
                                    for j in ej) if ej else ("none in the test workflow" if ej is not None else "not computed")
        ra = RL.real_app(r, sha, a["tree"]["kept"], d)
        pro = RL.professional(d, a, now=time_base(a) if w2 else None)
        ag = RL.agents(r, sha, a)
        co = RL.company_product(r, sha, a["tree"]["kept"], d, homepage_of(r))
        for k, c in [("real_app", ra), ("agents", ag), ("company_product", co)] + list(pro.items()):
            row[k], row[k + "_evidence"], row[k + "_note"] = pf(c), ev(c), c["note"]
        row["_retried"] = bool(a.get("retry"))
        par = load_par(r)
        drop, dreason = c10(par)
        if par:
            row.update(ci_parallel=par["value"], ci_parallel_evidence=par["evidence"]
                       + (f" (config {par['config_url']})" if par.get("config_url") and par["config_url"] not in par["evidence"] else "")
                       + (f" - {par['note']}" if par.get("note") else ""))
        b = B.get(r)
        k3f = load_k3(r)
        if b and b.get("error"):
            row.update(category="", decision="fail" if not w2 else "unknown: read error B", reason=f"B error {b['error'][:200]}",
                       charged=False)
            rows.append(row)
            continue
        if w2 and not b and k3f is None and (drop or d.get("owner_type") != "Organization"):
            # plan item 4 / founder rule: no K3 check, no B read for these wave-2 rows
            row.update(long=NR if drop else "not read (not a company)", DECLARED_min=row.get("long"), n="", event="",
                       charged=False, screened=False)
            if drop:
                row.update(category="not checked (wave 2 C10 drop)", decision="dropped", reason=dreason,
                           n1_c10="unknown" if par["value"] == "unknown" else "parallel")
            else:
                row.update(category=base_category(p), decision="fail", reason="failed: company_product (owner "
                           f"{d.get('owner_type')})")
            row["DECLARED_min"] = row["long"]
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
            row["n1_c10"] = "unknown" if par["value"] == "unknown" else "parallel"
            if not b or runs.get("skipped"):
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
        berr = b_read_errors(runs)
        if runs.get("chosen_event"):
            row.update(event=runs["chosen_event"], DECLARED_min=runs["declared_min"], n=runs["n"],
                       declared_api_url=" ".join(x["api_url"] for x in runs["runs"]),
                       long="pass" if runs["declared_min"] >= 10 else "fail",
                       long_evidence=f"DECLARED median of {runs['n']} runs = {runs['declared_min']} min")
            if any(x.get("label") for x in runs["runs"]):
                row["event"] += " (some runs: base unverified (fork PR))"
            e2 = runs.get("e2e") or {}
            if e2.get("n"):
                row["e2e_sum_min"], row["e2e_wall_min"] = e2["sum_min"], e2["wall_min"]
                row["e2e_min"] = (f"DECLARED job sum {e2['sum_min']} min, wall {e2['wall_min']} min "
                                  f"(median of {e2['n']} runs, up to {e2['jobs']} jobs; {','.join(e2['conclusions'])})")
            elif e2:
                row["e2e_min"] = "UNKNOWN: e2e jobs not found in the qualifying runs"
            ee = results("E").get(r)
            if ee and not ee.get("error"):
                cells = []
                for w in ee.get("workflows") or []:
                    x = w.get("runs") or {}
                    if x.get("chosen_event"):
                        cells.append(f"{w['file']}: DECLARED job sum {x['declared_min']} min (n={x['n']}, {x['chosen_event']})")
                        row["e2e_max_min"] = max(float(row.get("e2e_max_min") or 0), x["declared_min"])
                    else:
                        cells.append(f"{w['file']}: UNKNOWN (fewer than 3 qualifying runs)")
                row["e2e_other_min"] = "; ".join(cells)
            elif ee:
                row["e2e_other_min"] = "UNKNOWN: read error " + str(ee.get("error"))[:80]
            if row.get("e2e_sum_min") is not None:
                row["e2e_max_min"] = max(float(row.get("e2e_max_min") or 0), row["e2e_sum_min"])
            if berr and runs["n"] < 5:
                row["n_label"] = f"n < 5 after read error {', '.join(berr)}"
        else:
            tried = "; ".join(f"{e['event']}: {len(e['qualifying'])} qualifying of {len(e['examined'])} examined"
                              for e in runs.get("events", []))
            row.update(DECLARED_min="", n=runs.get("n", 0), long="fail", event="",
                       long_evidence=f"fewer than 3 qualifying runs ({tried}; jobs read for {runs.get('jobs_runs_fetched')} runs)",
                       declared_api_url=" ".join(u for e in runs.get("events", []) for u in e.get("list_urls", [])[:1]))
            if berr:
                row["long"], row["long_note"] = "unknown", "read error " + ", ".join(berr)
                row["_retried"] = row["_retried"] or bool(b.get("retry"))
        row["screened"] = not drop
        checks = ["real_app", "humans", "last_commit", "closed_90d", "org_or_50", "agents", "postgres", "runner", "long",
                  "company_product"]
        if cat == "K3":
            checks.append("k3_eligible")
        if cat == "K3" and row.get("k3_classification") in ("live-required", "unknown"):
            failed = [c for c in checks if row.get(c) != "pass"]
            row.update(decision="excluded", reason=f"K3 {row['k3_classification']}; failed: {', '.join(failed) or 'none'}")
        else:
            decide(row, checks)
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
    return "unknown" if c["pass"] is None else ("pass" if c["pass"] else "fail")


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
        cmd_a0(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    elif c == "next-a":
        cmd_next_a(int(sys.argv[2]))
    elif c == "pick":
        cmd_pick()
    elif c == "repick-n1":
        cmd_repick_n1()
    elif c == "parallel-all":
        cmd_parallel_all()
    elif c == "k3-todo":
        cmd_k3_todo(int(sys.argv[2]), runner_arg(3))
    elif c == "extras-all":
        cmd_extras_all()
    elif c == "next-e":
        cmd_next_e(int(sys.argv[2]))
    elif c == "next-h":
        cmd_next_h(int(sys.argv[2]))
    elif c == "next-b":
        cmd_next_b(int(sys.argv[2]), runner_arg(3))
    elif c == "build":
        cmd_build()
    elif c == "status":
        print(counting_state())
