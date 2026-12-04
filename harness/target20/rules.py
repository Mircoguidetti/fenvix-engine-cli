"""Session side: the qualifying rules and the K3 classification, each cell with its evidence or `fail`."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import tomllib
import urllib.error
import urllib.parse
import urllib.request

from yamlpick import raw, raw_url, CACHE

TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.[cm]?[jt]sx?$|(^|/)test_[^/]*\.py$|_test\.py$"
                       r"|conftest\.py$|(^|/)tests\.py$")
NOW = dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc)
ENTRY = re.compile(r"(^|/)(manage\.py|wsgi\.py|asgi\.py|main\.py|app\.py|server\.py|main\.[cm]?[jt]s|server\.[cm]?[jt]s|"
                   r"app\.[cm]?[jt]s|next\.config\.[cm]?[jt]s|nuxt\.config\.[cm]?[jt]s|remix\.config\.[cm]?[jt]s|"
                   r"svelte\.config\.[cm]?[jt]s|astro\.config\.[cm]?[jt]s|nest-cli\.json)$", re.I)
DEPLOY = re.compile(r"(^|/)(dockerfile[^/]*|[^/]*\.dockerfile|(docker-)?compose[^/]*\.ya?ml|fly\.toml|vercel\.json|"
                    r"render\.ya?ml)$|(^|/)(k8s|kubernetes|helm|charts)/", re.I)
NOT_APP = re.compile(r"\b(library|libraries|framework|sdk|cli|command[- ]line|plugin|template|starter|boilerplate|"
                     r"examples?|tutorial|course)\b", re.I)
AGENT_FILE = re.compile(r"(^|/)(AGENTS\.md|CLAUDE\.md|\.cursorrules)$|(^|/)\.cursor/rules/|^\.github/copilot-instructions\.md$")


def http_json(u):
    k = os.path.join(CACHE, "j_" + re.sub(r"[^A-Za-z0-9]", "_", u)[-180:])
    if os.path.exists(k):
        return json.load(open(k))
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fenvix-research"}), timeout=60) as r:
            d = {"status": r.status, "data": json.loads(r.read() or b"null")}
    except urllib.error.HTTPError as e:
        d = {"status": e.code, "data": None}
    except Exception as e:
        d = {"status": 0, "data": None, "error": repr(e)[:200]}
    if d["status"] in (200, 404):
        json.dump(d, open(k, "w"))
    return d


def unknown(evidence, note):
    """Wave 2 item 6: a read error is never a rule fail; the cell is unknown with its reason."""
    return {"pass": None, "evidence": evidence or "", "note": note}


def cell(ok, evidence, note=""):
    if ok and not evidence:
        ok = False
        note = (note + "; " if note else "") + "no evidence"
    return {"pass": bool(ok), "evidence": evidence or "", "note": note}


def iso(s):
    return dt.datetime.strptime(s[:19] + "Z", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def published(repo, sha, kept):
    """Return (published?, evidence) for a root package published to npm or PyPI from this repository."""
    low = repo.lower()
    if "package.json" in kept:
        t = raw(repo, sha, "package.json")
        try:
            j = json.loads(t)
        except Exception:
            j = {}
        if j.get("name") and not j.get("private"):
            u = f"https://registry.npmjs.org/{urllib.parse.quote(j['name'], safe='@')}"
            d = http_json(u)
            if d["status"] == 200:
                rep = json.dumps((d["data"] or {}).get("repository") or "").lower()
                if low in rep:
                    return True, u
    if "pyproject.toml" in kept:
        t = raw(repo, sha, "pyproject.toml")
        try:
            name = (tomllib.loads(t or "").get("project") or {}).get("name")
        except Exception:
            name = None
        if name:
            u = f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json"
            d = http_json(u)
            if d["status"] == 200:
                info = (d["data"] or {}).get("info") or {}
                if low in json.dumps([info.get("project_urls"), info.get("home_page")]).lower():
                    return True, u
    return False, None


def readme_url(repo, sha, kept):
    for p in kept:
        if re.fullmatch(r"readme(\.[a-z]+)?", p, re.I):
            t = raw(repo, sha, p) or ""
            for m in re.finditer(r"https?://([A-Za-z0-9.\-]+)[^\s)\"'<>\]]*", t):
                host = m.group(1).lower()
                if re.search(r"github|githubusercontent|shields\.io|badge|npmjs|pypi|codecov|coveralls|"
                             r"youtube|twitter|x\.com|discord|linkedin|slack|reddit|license|opensource\.org|"
                             r"contributor-covenant|semver|keepachangelog|docker\.com|localhost|127\.0\.0\.1|"
                             r"img\.|images\.|cdn\.|vercel\.com/new|deploy|railway\.app|render\.com/deploy|"
                             r"heroku\.com/deploy|gitpod|star-history|trendshift|producthunt|hub\.docker", host + m.group(0)):
                    continue
                return raw_url(repo, sha, p) + f" ({m.group(0)[:100]})"
    return None


def real_app(repo, sha, kept, a0):
    entry = next((p for p in kept if ENTRY.search(p) and not TEST_PATH.search(p) and "node_modules" not in p
                  and not re.search(r"(^|/)(examples?|templates?|docs?|scripts)/", p)), None)
    dep = next((p for p in kept if DEPLOY.search(p)), None)
    dep_ev = raw_url(repo, sha, dep) if dep else readme_url(repo, sha, kept)
    pub, pub_ev = published(repo, sha, kept)
    text = " ".join([a0.get("description") or "", " ".join(a0.get("topics") or [])])
    na = NOT_APP.search(text)
    if not entry:
        return cell(False, "", "no app/server entry point in tree")
    if not dep_ev:
        return cell(False, raw_url(repo, sha, entry), "no Dockerfile/compose/fly/vercel/render/k8s or README product URL")
    if pub:
        return cell(False, pub_ev, "package published from this repository")
    if a0.get("is_template"):
        return cell(False, a0["url"], "GitHub template repository")
    if na:
        return cell(False, a0["url"], f"description/topics say '{na.group(0)}'")
    return cell(True, raw_url(repo, sha, entry) + " ; " + dep_ev, "entry + deploy; not published; description not library/etc")


def professional(a0, A, now=None):
    """now: the row's time base (wave 2 item 7); None = 2026-11-30 (wave 1)."""
    now = now or NOW
    co = A.get("contributors") or {}
    humans, c_url = co.get("n_humans"), co.get("url")
    cm = A.get("commits") or {}
    lc = cm.get("last_commit")
    closed = A.get("closed") or {}
    cn = closed.get("n")
    c_ev = closed.get("url") or ((closed.get("urls") or [None])[0])
    days = (now - iso(lc["date"])).days if lc else None
    org = a0.get("owner_type") == "Organization"
    stars = a0.get("stars") or 0
    parts = {"humans": cell(humans is not None and humans >= 2, c_url, f"{humans} human contributors"),
             "last_commit": cell(days is not None and days <= 30, lc and lc["url"], f"last commit {days} days ago"),
             "closed_90d": cell(cn is not None and cn >= 5, c_ev, f"{cn} closed issues/PRs in 90 days ({closed.get('route')})"),
             "org_or_50": cell(org or stars >= 50, a0.get("url"), f"owner {a0.get('owner_type')}, {stars} stars")}
    if co.get("status") not in (None, 200):
        parts["humans"] = unknown(c_url, f"read error contributors {co['status']}")
    if not lc:
        st = cm.get("head_status") if cm.get("head_status") not in (None, 200) else cm.get("status")
        if st not in (None, 200):
            parts["last_commit"] = unknown((cm.get("urls") or [""])[-1], f"read error head commit {st}")
    if closed.get("status") not in (None, 200):
        parts["closed_90d"] = unknown(c_ev, f"read error closed {closed['status']}")
    return parts


def agents(repo, sha, A):
    kept = (A.get("tree") or {}).get("kept") or []
    f = next((p for p in kept if AGENT_FILE.search(p)), None)
    if f:
        return cell(True, raw_url(repo, sha, f), f"agent file {f}")
    cm = A.get("commits") or {}
    n = len(cm.get("agent") or [])
    if n >= 10:
        return cell(True, " ".join(f"https://github.com/{repo}/commit/{x['sha']}" for x in cm["agent"][:10]),
                    f">= 10 agent commits in 90 days ({n} counted)")
    if cm.get("status") not in (None, 200):
        return unknown((cm.get("urls") or [""])[-1], f"read error commits {cm['status']}; {n} agent commits read")
    return cell(False, (cm.get("urls") or [""])[0], f"no agent file; {n} agent commits in 90 days"
                + ("" if cm.get("complete", True) or cm.get("stopped") else " (commit list incomplete)"))


from paid import PAID  # noqa: E402  (founder 2026-12-01: market rule = company product)


def company_product(repo, sha, kept, a0, homepage):
    """pass: Organization owner AND a paid offer (README line, else the homepage or its /pricing page as read by the
    workflow, `homepage` = that read or None); unknown: homepage present but not read (or read error); fail otherwise."""
    if a0.get("owner_type") != "Organization":
        return cell(False, a0.get("url"), f"owner {a0.get('owner_type')}: not a company")
    rd = next((p for p in kept if re.fullmatch(r"readme(\.[a-z]+)?", p, re.I)), None)
    if rd:
        t = raw(repo, sha, rd) or ""
        for i, line in enumerate(t.splitlines(), 1):
            m = PAID.search(line)
            if m:
                return cell(True, raw_url(repo, sha, rd) + f"#L{i}", f"Organization; README: '{m.group(0)}'")
    if homepage:
        pm = homepage.get("pricing_match") or ""
        if homepage.get("pricing_status") == 200 and pm and re.search(r"[1-9]", pm):  # W2-10: '$ 0' is no paid offer
            return cell(True, homepage["pricing_url"], f"Organization; pricing page: '{homepage['pricing_match']}'")
        if homepage.get("status") == 200 and str(homepage.get("match") or "").startswith("/"):
            return unknown(homepage["url"], f"Organization; homepage only links {homepage['match']} "
                                            f"(page status {homepage.get('pricing_status')}): no visible paid offer")
        if homepage.get("status") == 200 and homepage.get("match"):
            return cell(True, homepage["url"], f"Organization; homepage: '{homepage['match']}'")
        if homepage.get("status") == 200:
            return cell(False, homepage["url"], "Organization; no paid offer in README, homepage or /pricing")
        return unknown(homepage.get("url"), f"read error homepage {homepage.get('status')}")
    if a0.get("homepage"):
        return unknown(a0["homepage"], "Organization; no paid offer in README; homepage not read yet")
    return cell(False, (raw_url(repo, sha, rd) if rd else a0.get("url")), "Organization; no paid offer in README; no homepage")


SDK = r"(openai|anthropic|@anthropic-ai/sdk|langchain|llama_index|llama-index|@ai-sdk/[\w-]+|['\"]ai['\"])"
MOCK = re.compile(rf"(vi\.mock|jest\.mock|mock\.patch|patch\.object|monkeypatch\.setattr|@patch|mocker\.patch)\s*\(?[^\n]*{SDK}", re.I)
SKIP = re.compile(r"(skipif|skipIf|skip_if|describe\.skip|it\.skip|test\.skip|pytest\.mark\.skip)[^\n]*(API_KEY|_KEY\b|api_key)", re.I)
NETMOCK = re.compile(r"(api\.openai\.com|api\.anthropic\.com)")


def k3_class(repo, sha, Bk3, A, pick):
    """Return (classification, evidence)."""
    if Bk3.get("k3") == "unknown":
        return "unknown", Bk3.get("reason", "")
    hits = Bk3.get("hits") or []
    files = sorted({h["path"] for h in hits})
    rec = ((A.get("tree") or {}).get("recorded_like") or [])
    found = {}
    for p in files[:200]:
        t = raw(repo, sha, p) or ""
        for i, l in enumerate(t.splitlines(), 1):
            if "mocked" not in found and MOCK.search(l):
                found["mocked"] = raw_url(repo, sha, p) + f"#L{i}"
            if "mocked" not in found and NETMOCK.search(l) and re.search(r"\b(msw|nock|http\.(post|get)|rest\.(post|get)|setupServer)\b", t):
                found["mocked"] = raw_url(repo, sha, p) + f"#L{i}"
            if "skipped" not in found and SKIP.search(l):
                found["skipped"] = raw_url(repo, sha, p) + f"#L{i}"
    if rec:
        found.setdefault("recorded", raw_url(repo, sha, rec[0].rstrip("/")))
    for k in ("mocked", "recorded", "skipped"):
        if k in found:
            return k, found[k]
    keys = sorted({k for j in pick["jobs"] for k in j.get("key_env") or []})
    if keys:
        j0 = pick["jobs"][0]["postgres"].split(" ")[0].split("#")[0]
        return "live-required", f"{j0} env {', '.join(keys)}"
    return "unknown", "K3 term in test files; no mock, recording, key skip or key env found: " + \
        (hits[0]["url"] if hits else "")
