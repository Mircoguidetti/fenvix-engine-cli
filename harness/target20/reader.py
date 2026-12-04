"""target-20 reader: GET-only reads of public repositories with the workflow token.

Usage: python3 reader.py <request.json> <results.jsonl>

Request: {"mode": "R"|"A0"|"A"|"B", "route": "search"|"fallback" (A, B), "entries": [...]}
  R   (phase 1 search-route probe): entries {repo}
  A0  (<= 3000): entries {repo}                      -> GET /repos/{o}/{r}
  A   (<= 300): entries {repo, sha, default_branch}  -> tree, commits 90d, contributors, closed issues/PRs 90d
  H   (<= 300): entries {repo, homepage}            -> the homepage and <origin>/pricing (company_product evidence)
  B   (<= 50):  entries {repo, sha, default_branch, workflow_file, test_workflow_file, caller_job, test_job_names,
                 events: [{event, fork_ok}], base_category, run_for: [categories still counting]}
One JSON line per entry is appended to the results file as soon as the entry is done.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ghclient import Client, log  # noqa: E402
from paid import PAID, PRICE  # noqa: E402

NOW = dt.datetime.now(dt.timezone.utc)
D90 = (NOW - dt.timedelta(days=90))
D90S = D90.strftime("%Y-%m-%dT%H:%M:%SZ")
D90D = D90.strftime("%Y-%m-%d")

AGENT_BOTS = {"copilot-swe-agent[bot]", "claude[bot]", "devin-ai-integration[bot]", "cursor[bot]",
              "chatgpt-codex-connector[bot]"}
COAUTHOR = re.compile(r"^\s*co-authored-by:.*(claude|noreply@anthropic\.com|copilot|codex|cursor)", re.I | re.M)
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.[cm]?[jt]sx?$|(^|/)test_[^/]*\.py$|_test\.py$"
                       r"|conftest\.py$|(^|/)tests\.py$")
K3_TERMS = ["openai", "anthropic", "langchain", "ai-sdk", "llama_index", '"from \\"ai\\""']
K3_GREP = {"openai": "openai", "anthropic": "anthropic", "langchain": "langchain", "ai-sdk": "ai-sdk",
           "llama_index": "llama_index", '"from \\"ai\\""': 'from "ai"'}
RECORDED = re.compile(r"cassette|vcr|recording|polly|\.har$", re.I)
GREP_CAP = 500
JOB_RUN_CAP = 30

KEEP_BASENAMES = re.compile(
    r"^(agents\.md|claude\.md|\.cursorrules|copilot-instructions\.md|dockerfile.*|.*\.dockerfile|"
    r"(docker-)?compose[^/]*\.ya?ml|fly\.toml|vercel\.json|render\.ya?ml|netlify\.toml|app\.ya?ml|procfile|"
    r"package\.json|pyproject\.toml|setup\.py|setup\.cfg|manage\.py|makefile|tox\.ini|noxfile\.py|project\.json|"
    r"nx\.json|turbo\.json|lerna\.json|pnpm-workspace\.yaml|pytest\.ini|readme(\.[a-z]+)?|"
    r"(jest|vitest)\.config\.[cm]?[jt]s|vitest\.workspace\.[cm]?[jt]s|"
    r"main\.py|app\.py|server\.py|wsgi\.py|asgi\.py|main\.[cm]?[jt]s|server\.[cm]?[jt]s|app\.[cm]?[jt]s|"
    r"index\.[cm]?[jt]s|next\.config\.[cm]?[jt]s|nuxt\.config\.[cm]?[jt]s|remix\.config\.[cm]?[jt]s|"
    r"svelte\.config\.[cm]?[jt]s|vite\.config\.[cm]?[jt]s|astro\.config\.[cm]?[jt]s|nest-cli\.json|"
    r"kustomization\.ya?ml|chart\.yaml|action\.ya?ml)$", re.I)
KEEP_DIRS = re.compile(r"(^|/)(\.cursor/rules/|\.github/workflows/|k8s/|kubernetes/|helm/|charts/|deploy/k8s)", re.I)


def iso(s):
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc) if s else None


def raw_get(repo, sha, path, tries=3):
    u = f"https://raw.githubusercontent.com/{repo}/{sha}/{urllib.request.quote(path)}"
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fenvix-research"}),
                                        timeout=60) as r:
                return r.status, r.read().decode("utf-8", errors="replace"), u
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return e.code, None, u
        except Exception:
            pass
        time.sleep(3 * (i + 1))
    return 0, None, u


# ---------------------------------------------------------------- R
def code_count(c, q):
    st, data, hd, u = c.get("search/code", {"q": q, "per_page": 1})
    return {"status": st, "total_count": (data or {}).get("total_count") if st == 200 else None, "url": u,
            "message": None if st == 200 else json.dumps(data)[:300]}


def issue_count(c, q):
    st, data, hd, u = c.get("search/issues", {"q": q, "per_page": 1})
    return {"status": st, "total_count": (data or {}).get("total_count") if st == 200 else None, "url": u,
            "message": None if st == 200 else json.dumps(data)[:300]}


def mode_r(c, e):
    r = e["repo"]
    code = code_count(c, f"repo:{r} postgres")
    iss = issue_count(c, f"repo:{r} is:closed closed:>={D90D}")
    works = (code["status"] == 200 and (code["total_count"] or 0) >= 1 and iss["status"] == 200
             and (iss["total_count"] or 0) >= 1)
    return {"repo": r, "code": code, "issues": iss, "works": works}


# ---------------------------------------------------------------- A0
def mode_a0(c, e):
    r = e["repo"]
    st, d, hd, u = c.get(f"repos/{r}")
    if st != 200:
        return {"repo": r, "status": st, "url": u, "message": json.dumps(d)[:300]}
    return {"repo": r, "status": st, "url": u, "full_name": d["full_name"], "owner_type": d["owner"]["type"],
            "stars": d["stargazers_count"], "pushed_at": d["pushed_at"], "fork": d["fork"],
            "archived": d["archived"], "default_branch": d["default_branch"], "private": d["private"],
            "description": d.get("description"), "topics": d.get("topics"), "homepage": d.get("homepage"),
            "language": d.get("language"), "is_template": d.get("is_template")}


# ---------------------------------------------------------------- H (homepage, company_product evidence)
def http_text(u):
    """(status, text) of a public web page, at most 1 MB; 0 on a network error."""
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (fenvix-research)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read(1_000_000).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as ex:
        return ex.code, ""
    except Exception as ex:
        log(f"H {u}: {ex!r}"[:300])
        return 0, ""


def _text(html):
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))


def mode_h(e):
    hp = e["homepage"].strip()
    if not re.match(r"https?://", hp):
        hp = "https://" + hp
    hp = hp.rstrip("/")
    out = {"repo": e["repo"], "url": hp}
    st, html = http_text(hp)
    out["status"] = st
    m = (PAID.search(_text(html)) or PAID.search(html)) if st == 200 else None
    out["match"] = m.group(0) if m else None
    origin = re.match(r"https?://[^/]+", hp).group(0)
    pu = origin + "/pricing"
    pst, ph = http_text(pu)
    out["pricing_url"], out["pricing_status"] = pu, pst
    pm = PRICE.search(_text(ph)) if pst == 200 else None
    out["pricing_match"] = pm.group(0).strip() if pm else None
    return out


# ---------------------------------------------------------------- A
def fetch_tree(c, r, sha):
    st, d, hd, u = c.get(f"repos/{r}/git/trees/{sha}", {"recursive": 1})
    if st != 200:
        return None, {"status": st, "url": u, "message": json.dumps(d)[:300]}
    paths = [t["path"] for t in d.get("tree", []) if t.get("type") == "blob"]
    return paths, {"status": st, "url": u, "truncated": d.get("truncated", False), "n_paths": len(paths)}


def mode_a(c, e, route):
    r, sha, br = e["repo"], e["sha"], e["default_branch"]
    out = {"repo": r, "sha": sha}
    paths, meta = fetch_tree(c, r, sha)
    out["tree"] = meta
    if paths is not None:
        keep = [p for p in paths if KEEP_BASENAMES.match(p.rsplit("/", 1)[-1]) or KEEP_DIRS.search(p)]
        tests = [p for p in paths if TEST_PATH.search(p)]
        out["tree"]["kept"] = keep[:4000]
        out["tree"]["n_kept"] = len(keep)
        out["tree"]["n_test_files"] = len(tests)
        out["tree"]["recorded_like"] = [p for p in tests if RECORDED.search(p.rsplit("/", 1)[-1])][:200] + \
            sorted({p.rsplit("/", 1)[0] + "/" for p in tests if RECORDED.search(p.rsplit("/", 1)[0].rsplit("/", 1)[-1])})[:50]
    agent_file = paths is not None and any(
        re.search(r"(^|/)(AGENTS\.md|CLAUDE\.md|\.cursorrules)$|(^|/)\.cursor/rules/|^\.github/copilot-instructions\.md$",
                  p) for p in paths)
    # commits since 90 days, newest first
    cm = {"urls": [], "n": 0, "agent": [], "last_commit": None, "complete": True}
    for page, items, st, u in c.pages(f"repos/{r}/commits", {"sha": br, "since": D90S}):
        cm["urls"].append(u)
        if items is None:
            cm["status"] = st
            cm["complete"] = False
            break
        for it in items:
            if cm["last_commit"] is None:
                cm["last_commit"] = {"sha": it["sha"], "date": it["commit"]["committer"]["date"],
                                     "url": f"https://api.github.com/repos/{r}/commits/{it['sha']}"}
            cm["n"] += 1
            login = (it.get("author") or {}).get("login") or ""
            msg = it["commit"].get("message") or ""
            m = COAUTHOR.search(msg)
            if login in AGENT_BOTS or m:
                cm["agent"].append({"sha": it["sha"], "login": login, "trailer": m.group(0).strip()[:160] if m else None})
        if agent_file:  # rule already met by a tree file: page 1 only (last commit date)
            cm["complete"] = False
            cm["stopped"] = "agent file in tree: page 1 only"
            break
        if len(cm["agent"]) >= 10:
            cm["complete"] = False
            cm["stopped"] = ">=10 agent commits reached"
            break
    if cm["last_commit"] is None:  # nothing in 90 days: read the head commit date
        st, d, hd, u = c.get(f"repos/{r}/commits/{sha}")
        cm["urls"].append(u)
        cm["head_status"] = st  # wave 2 item 6c: recorded, a non-200 makes last_commit unknown
        if st == 200:
            cm["last_commit"] = {"sha": sha, "date": d["commit"]["committer"]["date"], "url": u}
    out["commits"] = cm
    st, d, hd, u = c.get(f"repos/{r}/contributors", {"per_page": 100})
    if st == 200 and isinstance(d, list):
        humans = [x["login"] for x in d if not x.get("login", "").endswith("[bot]")]
        out["contributors"] = {"status": st, "url": u, "n_humans": len(humans), "humans": humans[:10]}
    else:
        out["contributors"] = {"status": st, "url": u, "n_humans": None}
    if route == "search":
        out["closed"] = issue_count(c, f"repo:{r} is:closed closed:>={D90D}")
        out["closed"]["route"] = "search"
        out["closed"]["n"] = out["closed"]["total_count"]
    else:
        n, urls = 0, []
        for page, items, st, u in c.pages(f"repos/{r}/issues", {"state": "closed", "since": D90S}):
            urls.append(u)
            if items is None:
                break
            n += sum(1 for it in items if it.get("closed_at") and iso(it["closed_at"]) >= D90)
            if n >= 5:
                break
        out["closed"] = {"route": "fallback", "n": n, "urls": urls, "note": "stops at >= 5"}
    return out


# ---------------------------------------------------------------- B
def k3_check(c, e, route):
    r, sha = e["repo"], e["sha"]
    res = {"route": route}
    use_grep = route != "search"
    if not use_grep:
        can = code_count(c, f"repo:{r} filename:{e['test_workflow_file'].rsplit('/', 1)[-1]}")
        res["canary"] = can
        if can["status"] != 200 or not can["total_count"]:
            use_grep = True
            res["route"] = "fallback (canary 0)"
    hits = []
    if not use_grep:
        res["terms"] = {}
        for term in K3_TERMS:
            paths, urls, total = [], [], None
            for page in range(1, 11):
                st, d, hd, u = c.get("search/code", {"q": f"repo:{r} {term}", "per_page": 100, "page": page})
                urls.append(u)
                if st != 200:
                    res["terms"][term] = {"status": st, "message": json.dumps(d)[:300], "urls": urls}
                    break
                total = d.get("total_count")
                items = d.get("items", [])
                paths += [it["path"] for it in items]
                if len(items) < 100:
                    break
            tp = [p for p in paths if TEST_PATH.search(p)]
            res["terms"].setdefault(term, {"status": 200, "total_count": total, "n_paths": len(paths),
                                           "test_paths": tp[:100], "urls": urls})
            hits += [{"term": term, "path": p, "url": f"https://raw.githubusercontent.com/{r}/{sha}/{p}"} for p in tp]
    else:
        paths, meta = fetch_tree(c, r, sha)
        res["tree"] = meta
        if paths is None:
            res["k3"] = "unknown"
            res["reason"] = "tree not read"
            return res
        tests = [p for p in paths if TEST_PATH.search(p)]
        res["n_test_files"] = len(tests)
        if len(tests) > GREP_CAP:
            res["k3"] = "unknown"
            res["reason"] = f"grep cap: {len(tests)} test files > {GREP_CAP}"
            return res
        for p in tests:
            st, txt, u = raw_get(r, sha, p)
            if txt is None:
                continue
            low = txt.lower()
            for term, needle in K3_GREP.items():
                if (needle in txt) if term.startswith('"') else (needle in low):
                    hits.append({"term": term, "path": p, "url": u})
    res["hits"] = hits[:300]
    res["k3"] = "K3" if hits else "no"
    errs = [f"{t} {v['status']}" for t, v in (res.get("terms") or {}).items() if v.get("status") != 200]
    if errs and not hits:  # wave 2 item 6h: a search error is never a "no"
        res["k3"], res["reason"], res["errors"] = "unknown", "search error", errs
    return res


def jobs_of(c, r, run_id):
    jobs, urls = [], []
    for page, items, st, u in c.pages(f"repos/{r}/actions/runs/{run_id}/jobs", {"filter": "latest"}, key="jobs"):
        urls.append(u)
        if items is None:
            return None, urls
        jobs += items
    return jobs, urls


def dur(j):
    a, b = iso(j.get("started_at")), iso(j.get("completed_at"))
    return (b - a).total_seconds() if a and b else None


def runs_b(c, e):
    r, br = e["repo"], e["default_branch"]
    rx = [re.compile(x) for x in e["test_job_names"]]
    erx = [re.compile(x) for x in e.get("e2e_job_names") or []]
    budget = {"jobs_runs": 0}
    events = []
    for ev in e["events"]:
        name = ev["event"]
        info = {"event": name, "list_urls": [], "examined": [], "qualifying": [], "excluded_listing": 0}
        params = {"event": name, "created": f">={D90D}"}
        if name == "push":
            params["branch"] = br
        stop_all = False
        for page, items, st, u in c.pages(f"repos/{r}/actions/workflows/{e['workflow_file']}/runs", params,
                                          max_pages=10, key="workflow_runs"):
            info["list_urls"].append(u)
            if items is None:
                info["list_status"] = st
                break
            for run in items:
                if iso(run["created_at"]) < D90:
                    stop_all = True
                    break
                if run.get("status") != "completed":
                    continue
                label = None
                if name in ("pull_request", "pull_request_target"):
                    prs = run.get("pull_requests") or []
                    if prs:
                        if not any(p.get("base", {}).get("ref") == br for p in prs):
                            info["excluded_listing"] += 1
                            continue
                    elif ev.get("fork_ok"):
                        label = "base unverified (fork PR)"
                    else:
                        info["excluded_listing"] += 1
                        continue
                if budget["jobs_runs"] >= JOB_RUN_CAP:
                    stop_all = True
                    info["cap"] = f"jobs fetched for {JOB_RUN_CAP} runs"
                    break
                budget["jobs_runs"] += 1
                jobs, jurls = jobs_of(c, r, run["id"])
                ex = {"run_id": run["id"], "created_at": run["created_at"], "head_sha": run["head_sha"],
                      "conclusion": run.get("conclusion"), "label": label, "jobs_urls": jurls,
                      "html_url": run.get("html_url")}
                if jobs is None:
                    ex["qualifying"] = False
                    ex["reason"] = "jobs not read"
                    info["examined"].append(ex)
                    continue
                matched, missing = [], []
                for x in rx:
                    m = [j for j in jobs if x.fullmatch(j["name"])]
                    if not m:
                        missing.append(x.pattern)
                    matched += [j for j in m if j not in matched]
                ex["jobs"] = [{"name": j["name"], "conclusion": j.get("conclusion"), "dur_s": dur(j)} for j in matched]
                if e.get("record_all_jobs"):
                    ex["all_jobs"] = [[j["name"], j.get("conclusion"), dur(j)] for j in jobs]
                bad = [j["name"] + ":" + str(j.get("conclusion")) for j in matched if j.get("conclusion") != "success"]
                if missing:
                    ex["qualifying"], ex["reason"] = False, "missing test job " + ", ".join(missing)
                elif bad:
                    ex["qualifying"], ex["reason"] = False, "test job not success: " + ", ".join(bad[:5])
                elif any(dur(j) is None for j in matched):
                    ex["qualifying"], ex["reason"] = False, "job time missing"
                else:
                    ex["qualifying"] = True
                    ex["sum_s"] = sum(dur(j) for j in matched)
                    q = {"run_id": run["id"], "sum_s": ex["sum_s"], "label": label, "created_at": run["created_at"],
                         "api_url": f"https://api.github.com/repos/{r}/actions/runs/{run['id']}/jobs"}
                    if erx:  # founder item 4: e2e jobs of the same run (information)
                        ej = [j for j in jobs if any(x.fullmatch(j["name"]) for x in erx) and j not in matched]
                        if ej and all(dur(j) is not None for j in ej):
                            q["e2e"] = {"jobs": len(ej), "sum_s": sum(dur(j) for j in ej),
                                        "wall_s": (max(iso(j["completed_at"]) for j in ej)
                                                   - min(iso(j["started_at"]) for j in ej)).total_seconds(),
                                        "conclusions": sorted({str(j.get("conclusion")) for j in ej})}
                    info["qualifying"].append(q)
                info["examined"].append(ex)
                if len(info["qualifying"]) >= 5:
                    stop_all = True
                    break
            if stop_all:
                break
        events.append(info)
        if len(info["qualifying"]) >= 5:
            break
        if budget["jobs_runs"] >= JOB_RUN_CAP:
            break
    chosen = next((x for x in events if len(x["qualifying"]) >= 5), None) or \
        next((x for x in events if len(x["qualifying"]) >= 3), None)
    out = {"events": events, "jobs_runs_fetched": budget["jobs_runs"]}
    if chosen:
        q = chosen["qualifying"][:5]
        out["chosen_event"] = chosen["event"]
        out["n"] = len(q)
        out["declared_s"] = statistics.median([x["sum_s"] for x in q])
        out["declared_min"] = round(out["declared_s"] / 60, 2)
        out["runs"] = q
        es = [x["e2e"] for x in q if x.get("e2e")]
        if erx:
            out["e2e"] = {"n": len(es), "patterns": e.get("e2e_job_names")}
            if es:
                out["e2e"].update(sum_min=round(statistics.median(x["sum_s"] for x in es) / 60, 2),
                                  wall_min=round(statistics.median(x["wall_s"] for x in es) / 60, 2),
                                  jobs=max(x["jobs"] for x in es),
                                  conclusions=sorted({c for x in es for c in x["conclusions"]}))
    else:
        out["chosen_event"] = None
        out["n"] = max((len(x["qualifying"]) for x in events), default=0)
    return out


def mode_b(c, e, route):
    out = {"repo": e["repo"], "sha": e["sha"]}
    out["k3"] = e["k3"] if e.get("k3") else k3_check(c, e, route)  # e["k3"]: same check run by k3session.py
    cat = "K3" if out["k3"].get("k3") == "K3" else (e["base_category"] if out["k3"].get("k3") == "no" else "unknown")
    out["category"] = cat
    if e.get("c10_drop"):  # Amendment N1 item 9d: dropped by the serial-today filter, only the K3 check is read
        out["runs"] = {"skipped": e.get("c10_reason") or "N1: runs parallel today (C10)"}
        return out
    run_for = e.get("run_for")
    if run_for is not None and cat not in run_for and cat != "unknown":
        out["runs"] = {"skipped": f"category {cat} has stopped counting"}
        return out
    out["runs"] = runs_b(c, e)
    return out


def mode_e(c, e):
    """E2E jobs of other push/PR workflows (or of the test workflow when its B read predates e2e support), measured
    from that workflow's own runs with the B method: all e2e jobs success, median of per-run job sums over 5 (or 3)."""
    out = {"repo": e["repo"], "workflows": []}
    for w in e["workflows"]:
        runs = runs_b(c, {"repo": e["repo"], "default_branch": e["default_branch"], "workflow_file": w["file"],
                          "test_job_names": w["job_names"], "events": w["events"]})
        out["workflows"].append({"file": w["file"], "job_names": w["job_names"], "runs": runs})
    return out


def mode_w(c, e):
    """One workflow's last n successful runs (coordinator one-off reads, W2-5, W2-6), DECLARED from job timestamps.

    Entry: repo, workflow_file, and either job_name (one exact job) or job_regex (every shard of a suite); optional
    branch and event filters on the run list. A run counts only if at least one matching job succeeded (a run that
    skipped the suite is passed over). Per run: matching jobs (name, seconds), shards, sum, longest, and the
    workflow wall (first job start to last job end). Medians over the counted runs."""
    r, n = e["repo"], e.get("n", 10)
    rx = re.compile(e["job_regex"]) if e.get("job_regex") else None

    def match(j):
        return rx.search(j.get("name") or "") if rx else j.get("name") == e["job_name"]
    out = {"repo": r, "workflow_file": e["workflow_file"], "branch": e.get("branch"), "event": e.get("event"),
           "job_name": e.get("job_name"), "job_regex": e.get("job_regex"), "label": "DECLARED", "list_urls": [],
           "runs": [], "passed_over": []}
    params = {"status": "success"}
    for k in ("branch", "event"):
        if e.get(k):
            params[k] = e[k]
    params["per_page"] = n if not rx else 100
    for page, items, st, u in c.pages(f"repos/{r}/actions/workflows/{e['workflow_file']}/runs", params,
                                      max_pages=e.get("max_pages", 1 if not rx else 3), key="workflow_runs"):
        out["list_urls"].append(u)
        if items is None:
            out["list_status"] = st
            break
        for run in items:
            if len(out["runs"]) >= n:
                break
            jobs, urls = jobs_of(c, r, run["id"])
            x = {"id": run["id"], "html_url": run.get("html_url"), "created_at": run.get("created_at"),
                 "jobs_urls": urls}
            if jobs is None:
                x["error"] = "jobs read failed"
                out["passed_over"].append(x)
                continue
            m = [(j["name"], dur(j)) for j in jobs if match(j) and j.get("conclusion") == "success"
                 and dur(j) is not None]
            if not m:
                out["passed_over"].append({"id": run["id"], "why": "no successful matching job"})
                continue
            x["jobs"] = m
            x["shards"] = len(m)
            x["job_s"] = m[0][1]
            x["sum_s"] = sum(d for _, d in m)
            x["max_s"] = max(d for _, d in m)
            st_ = [iso(j["started_at"]) for j in jobs if j.get("started_at")]
            en_ = [iso(j["completed_at"]) for j in jobs if j.get("completed_at")]
            x["wall_s"] = (max(en_) - min(st_)).total_seconds() if st_ and en_ else None
            out["runs"].append(x)
        if len(out["runs"]) >= n:
            break

    def med(key, xs=None):
        v = xs if xs is not None else [x[key] for x in out["runs"] if x.get(key) is not None]
        return round(statistics.median(v) / 60, 2) if v else None
    out["n_runs"] = len(out["runs"])
    out["n_job"] = out["n_wall"] = out["n_runs"]
    out["job_median_min"], out["wall_median_min"] = med("job_s"), med("wall_s")
    out["sum_median_min"], out["max_median_min"] = med("sum_s"), med("max_s")
    out["shard_median_min"] = med(None, [d for x in out["runs"] for _, d in x["jobs"]])
    out["shards"] = sorted({x["shards"] for x in out["runs"]})
    return out


def mode_s(c, e):
    """Per-step times (coordinator order 20261204-target20-steps, A3): for given runs, every job matching job_regex
    with its matrix entry, duration and steps[] (name, started_at, completed_at, duration). DECLARED (GitHub's data)."""
    r, rx = e["repo"], re.compile(e["job_regex"])
    out = {"repo": r, "job_regex": e["job_regex"], "label": "DECLARED", "runs": []}
    for rid in e["run_ids"]:
        jobs, urls = jobs_of(c, r, rid)
        x = {"run_id": rid, "run_url": f"https://github.com/{r}/actions/runs/{rid}", "jobs_urls": urls, "jobs": []}
        if jobs is None:
            x["error"] = "jobs read failed"
        for j in jobs or []:
            if not rx.search(j.get("name") or ""):
                continue
            m = re.search(r"\(([^()]*)\)\s*$", j.get("name") or "")
            steps = [{"number": s.get("number"), "name": s.get("name"), "conclusion": s.get("conclusion"),
                      "started_at": s.get("started_at"), "completed_at": s.get("completed_at"), "dur_s": dur(s)}
                     for s in j.get("steps") or []]
            ssum = sum(s["dur_s"] for s in steps if s["dur_s"] is not None)
            jd = dur(j)
            x["jobs"].append({"name": j.get("name"), "matrix": m.group(1) if m else None, "html_url": j.get("html_url"),
                              "conclusion": j.get("conclusion"), "started_at": j.get("started_at"),
                              "completed_at": j.get("completed_at"), "job_s": jd, "steps": steps,
                              "steps_all_timestamps": bool(steps) and all(s["dur_s"] is not None for s in steps),
                              "steps_sum_s": ssum,
                              "steps_within_5pct": bool(jd) and abs(ssum - jd) <= 0.05 * jd})
        out["runs"].append(x)
    js = [j["job_s"] for x in out["runs"] for j in x["jobs"] if j["job_s"] is not None]
    out["job_median_s"] = statistics.median(js) if js else None
    out["n_jobs"] = len(js)
    return out


CAPS = {"R": 10, "A0": 3000, "A": 300, "B": 50, "H": 300, "E": 50, "W": 5, "S": 10}  # wave 2 item 8: A0 300 -> 3,000


def check_batch(mode, n):
    assert n <= CAPS[mode], f"batch too large for mode {mode}"


def main():
    req = json.load(open(sys.argv[1]))
    outp = sys.argv[2]
    c = Client(os.environ.get("GITHUB_TOKEN", ""))
    mode, route = req["mode"], req.get("route", "search")
    check_batch(mode, len(req["entries"]))
    done = set()
    if os.path.exists(outp):
        done = {json.loads(l)["repo"] for l in open(outp) if l.strip()}
    for i, e in enumerate(req["entries"]):
        if e["repo"] in done:
            continue
        t0 = time.time()
        try:
            res = {"R": lambda: mode_r(c, e), "A0": lambda: mode_a0(c, e), "A": lambda: mode_a(c, e, route),
                   "B": lambda: mode_b(c, e, route), "H": lambda: mode_h(e),
                   "E": lambda: mode_e(c, e), "W": lambda: mode_w(c, e), "S": lambda: mode_s(c, e)}[mode]()
        except Exception as ex:  # one entry's crash is recorded, the batch goes on
            res = {"repo": e["repo"], "error": repr(ex)[:500]}
        res["mode"] = mode
        if e.get("retry"):
            res["retry"] = True
        res["read_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(outp, "a") as f:
            f.write(json.dumps(res) + "\n")
        log(f"{mode} {i + 1}/{len(req['entries'])} {e['repo']} {time.time() - t0:.0f}s requests={c.n}")


if __name__ == "__main__":
    main()
