"""Session side: pick the test workflow and test jobs of a candidate from its workflow YAML read raw at the SHA.

Duration rules 1 and 3 (spec). Every decision carries its evidence: a raw URL at the SHA with a line number.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

import yaml

CACHE = os.environ.get("T20_CACHE", "/tmp/claude-0/-home-user-fenvix-engine-cli/978bb342-f743-54e9-845c-588fecc980dc/scratchpad/rawcache")
os.makedirs(CACHE, exist_ok=True)

RUNNER_RX = {"pytest": re.compile(r"(^|[\s/;&|(\"'`=])(py\.test|pytest)(\s|$|[;&|)\"'`])"),
             "jest": re.compile(r"(^|[\s/;&|(\"'`=@])jest(\s|$|[;&|)\"'`])"),
             "vitest": re.compile(r"(^|[\s/;&|(\"'`=@])vitest(\s|$|[;&|)\"'`])"),
             # Amendment N1 item 1, verbatim
             "node:test": re.compile(
                 r"""(^|[\s/;&|("'`=])(node|tsx)((\s+(--import|--require|-r|--loader|--experimental-loader|--env-file|"""
                 r"""--test-concurrency|--test-reporter-destination|--test-reporter|--test-name-pattern|--test-skip-pattern|"""
                 r"""--test-shard|--test-timeout|--conditions|-C|--tsconfig|--test-coverage-include|--test-coverage-exclude|"""
                 r"""--test-coverage-lines|--test-coverage-branches|--test-coverage-functions|--watch-path|--input-type|"""
                 r"""--stack-size|--title|--test-isolation|--experimental-test-isolation|--disable-warning|"""
                 r"""--env-file-if-exists|--test-global-setup|--localstorage-file)\s+("[^"]*"|'[^']*'|[^\s"'-]\S*))|"""
                 r"""(\s+-\S+))*?\s+--test(?=$|[\s;&|)"'`])""")}
PG_IMAGE = re.compile(r"(postgres|postgis|pgvector|timescaledb)", re.I)
PG_STEP = re.compile(r"devservices\s+up|pg_ctl(cluster)?\b|docker\s+run\b[^\n]*postgres|service\s+postgresql\s+start|"
                     r"systemctl\s+start\s+postgresql|supabase\s+(db\s+)?start", re.I)
COMPOSE_UP = re.compile(r"docker[- ]compose\b[^\n]*\b(up|run)\b", re.I)
E2E_RX = re.compile(r"playwright|cypress|selenium|puppeteer|webdriver|\be2e\b", re.I)
SHARD_AXIS = re.compile(r"^(shard|shards|shard[_-]?index|shardindex|instance|chunk|split|splits|partition|"
                        r"ci_node_index|node_index|group|test[_-]?group|part|slice|bucket|worker|runner_index|index)$", re.I)
KEY_ENV = re.compile(r"^(OPENAI_API_KEY|ANTHROPIC_API_KEY|AZURE_OPENAI_API_KEY|GOOGLE_API_KEY|GEMINI_API_KEY|"
                     r"MISTRAL_API_KEY|COHERE_API_KEY|GROQ_API_KEY|OPENROUTER_API_KEY|LLM_API_KEY|AI_API_KEY)$")
AFFECTED = re.compile(r"nx\s+affected|nx-affected|turbo[^\n]*--filter=?\S*\[|--filter=\.\.\.\[", re.I)


def raw_url(repo, sha, path):
    return f"https://raw.githubusercontent.com/{repo}/{sha}/{urllib.parse.quote(path)}"


def raw(repo, sha, path):
    u = raw_url(repo, sha, path)
    k = os.path.join(CACHE, hashlib.sha1(u.encode()).hexdigest())
    if os.path.exists(k):
        t = open(k, encoding="utf-8", errors="replace").read()
        return None if t == "\x00404" else t
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fenvix-research"}), timeout=60) as r:
                t = r.read().decode("utf-8", errors="replace")
                open(k, "w").write(t)
                return t
        except urllib.error.HTTPError as e:
            if e.code == 404:
                open(k, "w").write("\x00404")
                return None
        except Exception:
            pass
        time.sleep(2 * (i + 1))
    return None


def line_of(text, needle, start=0):
    if text is None:
        return None
    lines = text.splitlines()
    for i, l in enumerate(lines[start:], start + 1):
        if needle in l:
            return i
    return None


def ev(repo, sha, path, text, needle):
    n = line_of(text, needle.strip().splitlines()[0][:80] if needle.strip() else needle)
    return raw_url(repo, sha, path) + (f"#L{n}" if n else "")


def on_of(wf):
    on = wf.get("on", wf.get(True))  # yaml 1.1 reads `on` as True
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {x: None for x in on}
    return on or {}


def runner_in(s):
    # node:test only: each ${{ ... }} is replaced by EXPR first (Amendment N1 item 1)
    found = [n for n, rx in RUNNER_RX.items()
             if rx.search(re.sub(r"\$\{\{.*?\}\}", "EXPR", s) if n == "node:test" else s)]
    return found


class Repo:
    def __init__(self, repo, sha, kept):
        self.repo, self.sha, self.kept = repo, sha, kept
        self.keptset = set(kept)

    def get(self, path):
        return raw(self.repo, self.sha, path)

    def url(self, path):
        return raw_url(self.repo, self.sha, path)

    # ---------------------------------------------------------- wrapper resolution (rule 3)
    def pkg_scripts(self, d):
        p = (d.rstrip("/") + "/package.json").lstrip("/") if d not in ("", ".") else "package.json"
        t = self.get(p) if p in self.keptset or d in ("", ".") else None
        if not t:
            return p, None, None
        try:
            return p, json.loads(t).get("scripts") or {}, t
        except Exception:
            return p, None, t

    def resolve_cmd(self, cmd, cwd, depth, trail):
        """Return (runner, evidence list) if cmd (a shell line) reaches pytest/jest/vitest within depth hops."""
        r = runner_in(cmd)
        if r:
            return r[0], trail
        if depth >= 2:
            return None, trail
        # node --run <script> (Node 22) resolves like npm run <script> (Amendment N1 item 1)
        m = re.search(r"(^|[\s/;&|(\"'`=])node\s+--run[ =](\S+)", cmd)
        if m:
            script = m.group(2).strip("'\"")
            p, scripts, t = self.pkg_scripts(cwd)
            if scripts and script in scripts:
                body = scripts[script]
                r2, tr = self.resolve_cmd(body, cwd, depth + 1, trail + [
                    ev(self.repo, self.sha, p, t, f'"{script}"') + f" node --run {script}: {body[:160]}"])
                if r2:
                    return r2, tr
        # npm/yarn/pnpm scripts
        m = re.search(r"\b(npm|yarn|pnpm|bun)\b(.*)", cmd)
        if m:
            tool, rest = m.group(1), m.group(2)
            d = cwd
            mm = re.search(r"(--prefix|-C|--dir|--cwd)[ =](\S+)", rest)
            if mm:
                d = os.path.normpath(os.path.join(cwd, mm.group(2)))
            toks = [t for t in re.split(r"\s+", rest.strip()) if t]
            toks = [t for t in toks if not t.startswith("-")]
            script = None
            if toks:
                if toks[0] in ("run", "run-script") and len(toks) > 1:
                    script = toks[1]
                elif toks[0] in ("test", "t"):
                    script = "test"
                elif tool in ("yarn", "pnpm", "bun") and toks[0] not in ("install", "add", "exec", "dlx", "x",
                                                                          "workspace", "--filter", "nx", "turbo"):
                    script = toks[0]
            filt = re.search(r"(--filter|-F|workspace)[ =]?(\S+)", rest)
            dirs = [d]
            if filt:  # a workspace filter: every package.json whose name matches
                name = filt.group(2).strip("'\"")
                if tool == "yarn" and "workspace" in rest:
                    ws = re.search(r"workspace\s+(\S+)\s+(?:run\s+)?(\S+)", rest)
                    if ws:
                        name, script = ws.group(1), ws.group(2)
                dirs = self.pkg_dirs_named(name) or dirs
            if script:
                for dd in dirs:
                    p, scripts, t = self.pkg_scripts(dd)
                    if scripts and script in scripts:
                        body = scripts[script]
                        r2, tr = self.resolve_cmd(body, dd, depth + 1,
                                                  trail + [ev(self.repo, self.sha, p, t, f'"{script}"') + f" {script}: {body[:160]}"])
                        if r2:
                            return r2, tr
        # make
        m = re.search(r"\bmake\b((?:\s+-\S+)*)\s+([A-Za-z0-9_.\-/]+)", cmd)
        if m:
            mf_dir = cwd
            mm = re.search(r"-C\s+(\S+)", m.group(1) or "")
            if mm:
                mf_dir = os.path.normpath(os.path.join(cwd, mm.group(1)))
            p = (mf_dir + "/Makefile").lstrip("./") if mf_dir not in ("", ".") else "Makefile"
            t = self.get(p)
            if t:
                body = self.make_target(t, m.group(2))
                if body is not None:
                    r2, tr = self.resolve_cmd(body, mf_dir, depth + 1,
                                              trail + [ev(self.repo, self.sha, p, t, m.group(2) + ":") + f" make {m.group(2)}"])
                    if r2:
                        return r2, tr
        # tox / nox
        if re.search(r"\btox\b", cmd):
            t = self.get("tox.ini")
            if t and RUNNER_RX["pytest"].search(t):
                return "pytest", trail + [ev(self.repo, self.sha, "tox.ini", t, "pytest") + " tox.ini calls pytest"]
        if re.search(r"\bnox\b", cmd):
            t = self.get("noxfile.py")
            if t and RUNNER_RX["pytest"].search(t):
                return "pytest", trail + [ev(self.repo, self.sha, "noxfile.py", t, "pytest") + " noxfile calls pytest"]
        # nx
        m = re.search(r"\bnx\s+(run\s+(\S+?):(\S+)|affected\b.*?(?:-t|--target)[ =]?(\S+)|run-many\b.*?(?:-t|--target)[ =]?(\S+)|(\S+)\s+(\S+))", cmd)
        if m:
            if m.group(2):
                projs, target = [m.group(2)], m.group(3)
            elif m.group(4) or m.group(5):
                projs, target = None, (m.group(4) or m.group(5)).split(",")[0]
            else:
                target, projs = m.group(6), [m.group(7)]
            r2 = self.nx_target(projs, target.strip("'\""), depth, trail)
            if r2[0]:
                return r2
        m = re.search(r"\b(turbo|lerna)\s+run\s+(\S+)", cmd)
        if m:
            task = m.group(2).strip("'\"")
            for p in [x for x in self.kept if x.endswith("package.json")]:
                t = self.get(p)
                try:
                    sc = json.loads(t).get("scripts") or {}
                except Exception:
                    continue
                if task in sc and runner_in(sc[task]):
                    return runner_in(sc[task])[0], trail + [ev(self.repo, self.sha, p, t, f'"{task}"') + f" {task}: {sc[task][:160]}"]
        return None, trail

    def pkg_dirs_named(self, name):
        out = []
        for p in [x for x in self.kept if x.endswith("package.json")]:
            t = self.get(p)
            try:
                n = json.loads(t).get("name")
            except Exception:
                continue
            pat = re.escape(name.replace("...", "")).replace(r"\*", ".*")
            if n and (n == name or re.fullmatch(pat, n) or p.startswith(name.strip("./") + "/")):
                out.append(os.path.dirname(p) or ".")
        return out

    def make_target(self, text, target):
        lines = text.splitlines()
        for i, l in enumerate(lines):
            if re.match(rf"^{re.escape(target)}\s*:", l):
                body = []
                for l2 in lines[i + 1:]:
                    if l2.startswith("\t") or (l2.startswith(" ") and l2.strip()):
                        body.append(l2.strip())
                    elif l2.strip() == "" or l2.strip().startswith("#"):
                        continue
                    else:
                        break
                deps = l.split(":", 1)[1]
                return " ; ".join(body) + " ; " + deps
        return None

    def nx_target(self, projs, target, depth, trail):
        cands = [x for x in self.kept if x.endswith("project.json") or x.endswith("package.json")]
        for p in cands:
            t = self.get(p)
            try:
                j = json.loads(t)
            except Exception:
                continue
            name = j.get("name") or os.path.basename(os.path.dirname(p))
            if projs and name not in projs:
                continue
            tg = (j.get("targets") or (j.get("nx") or {}).get("targets") or {}).get(target)
            blob = json.dumps(tg) if tg else ""
            if p.endswith("package.json") and not tg:
                sc = (j.get("scripts") or {}).get(target)
                blob = sc or ""
            if not blob:
                continue
            if re.search(r"@nx/jest|@nrwl/jest|@nx/vite:test|@nrwl/vite:test|@nx/vitest", blob):
                return ("jest" if "jest" in blob else "vitest"), trail + [ev(self.repo, self.sha, p, t, f'"{target}"') + f" nx {name}:{target} executor"]
            r = runner_in(blob)
            if r:
                return r[0], trail + [ev(self.repo, self.sha, p, t, f'"{target}"') + f" nx {name}:{target}: {blob[:160]}"]
        t = self.get("nx.json")
        if t:
            try:
                td = (json.loads(t).get("targetDefaults") or {}).get(target)
            except Exception:
                td = None
            if td:
                blob = json.dumps(td)
                if re.search(r"@nx/jest|@nrwl/jest", blob) or runner_in(blob):
                    return ("jest" if "jest" in blob else (runner_in(blob) or ["vitest"])[0]), trail + [ev(self.repo, self.sha, "nx.json", t, f'"{target}"') + f" nx.json targetDefaults {target}"]
        return None, trail

    def composite(self, uses):
        d = uses[2:].rstrip("/")
        for name in ("action.yml", "action.yaml"):
            t = self.get(f"{d}/{name}")
            if t:
                try:
                    a = yaml.safe_load(t)
                except Exception:
                    return None, None, None
                return f"{d}/{name}", t, a
        return None, None, None

    # ---------------------------------------------------------- job analysis
    def steps_flat(self, steps, path, text, depth=0):
        """Yield (kind, payload, evidence_path, evidence_text, step) for steps, following local composite actions once."""
        for s in steps or []:
            if not isinstance(s, dict):
                continue
            if "run" in s:
                yield "run", str(s["run"]), path, text, s
            if "uses" in s:
                u = str(s["uses"])
                yield "uses", u, path, text, s
                if u.startswith("./") and depth < 1:
                    p, t, a = self.composite(u)
                    if a and isinstance(a.get("runs"), dict):
                        yield from self.steps_flat(a["runs"].get("steps"), p, t, depth + 1)

    def compose_has_pg(self):
        for p in self.kept:
            if re.search(r"(docker-)?compose[^/]*\.ya?ml$", p.rsplit("/", 1)[-1], re.I):
                t = self.get(p)
                if t and re.search(r"image:\s*['\"]?[^\s'\"]*(postgres|postgis|pgvector|timescaledb)", t, re.I):
                    return p, t
        return None, None

    def analyze_job(self, jid, job, path, text):
        res = {"job_id": jid, "name": job.get("name"), "postgres": None, "runner": None, "e2e": False,
               "evidence": {}, "key_env": []}
        svc = job.get("services") or {}
        if isinstance(svc, dict):
            for sname, sv in svc.items():
                img = sv.get("image") if isinstance(sv, dict) else sv
                if img and PG_IMAGE.search(str(img)):
                    res["postgres"] = ev(self.repo, self.sha, path, text, str(img)) + f" services.{sname}.image {img}"
                    break
        cont = job.get("container")
        envs = {}
        for scope in (job.get("env") or {},):
            if isinstance(scope, dict):
                envs.update(scope)
        for kind, payload, p, t, s in self.steps_flat(job.get("steps"), path, text):
            if isinstance(s.get("env"), dict):
                envs.update(s["env"])
            first = payload.strip().splitlines()[0] if payload.strip() else payload
            if res["postgres"] is None:
                if kind == "run":
                    m = PG_STEP.search(payload)
                    if m:
                        res["postgres"] = ev(self.repo, self.sha, p, t, m.group(0)) + f" step: {m.group(0)}"
                    elif COMPOSE_UP.search(payload):
                        cp, ct = self.compose_has_pg()
                        if cp:
                            mm = COMPOSE_UP.search(payload)
                            res["postgres"] = ev(self.repo, self.sha, p, t, mm.group(0)) + f" compose step: {mm.group(0)} (postgres image in {cp})"
                elif kind == "uses" and re.search(r"postgres", payload, re.I) and not payload.startswith("./"):
                    res["postgres"] = ev(self.repo, self.sha, p, t, payload) + f" action {payload}"
            if kind == "run" or (kind == "uses" and "nx-affected" in payload):
                if E2E_RX.search(payload) and not runner_in(payload.replace("e2e", "")):
                    pass
                body = payload
                if kind == "uses":
                    w = s.get("with") or {}
                    body = f"nx affected -t {w.get('tasks') or w.get('target') or ''}"
                    res.setdefault("affected", ev(self.repo, self.sha, p, t, payload) + f" {payload}")
                if AFFECTED.search(body):
                    res.setdefault("affected", ev(self.repo, self.sha, p, t, AFFECTED.search(body).group(0)))
                cwd = s.get("working-directory") or (job.get("defaults") or {}).get("run", {}).get("working-directory") or "."
                for line in self.cmd_lines(body):
                    rr, trail = self.resolve_cmd(line, str(cwd), 0, [ev(self.repo, self.sha, p, t, line[:70]) + f" step: {line[:160]}"])
                    if rr and res["runner"] is None:
                        res["runner"] = rr
                        res["evidence"]["runner"] = trail
                        res["cmd"] = line
                        res["step_env"] = {k: str(v) for k, v in (s.get("env") or {}).items()}
            if kind == "uses" and E2E_RX.search(payload):
                res["e2e"] = True
        if E2E_RX.search(str(jid) + " " + str(job.get("name") or "")):
            res["e2e"] = True
        if res.get("cmd") and E2E_RX.search(res["cmd"]):
            res["e2e"] = True
        res["key_env"] = [k for k in envs if KEY_ENV.match(str(k))]
        res["env"] = {k: str(v) for k, v in envs.items()}
        return res

    def cmd_lines(self, body):
        out, cur = [], ""
        for l in body.splitlines():
            l = l.rstrip()
            if l.endswith("\\"):
                cur += l[:-1] + " "
                continue
            cur += l
            if cur.strip() and not cur.strip().startswith("#"):
                out.append(cur.strip())
            cur = ""
        return out

    # ---------------------------------------------------------- matrix -> job-name regex
    def job_regex(self, jid, job, caller_prefix=None):
        name = job.get("name") or jid
        strat = job.get("strategy") or {}
        mx = strat.get("matrix") if isinstance(strat, dict) else None
        shard_axes, first = set(), {}
        dynamic = False
        if isinstance(mx, dict):
            inc = mx.get("include")
            axes = {k: v for k, v in mx.items() if k not in ("include", "exclude")}
            for k, v in axes.items():
                if isinstance(v, list) and v:
                    first[k] = v[0]
                    if SHARD_AXIS.match(k):
                        shard_axes.add(k)
                else:
                    dynamic = True
                    first[k] = None
                    if SHARD_AXIS.match(k):
                        shard_axes.add(k)
            if not axes and isinstance(inc, list) and inc:
                first = dict(inc[0]) if isinstance(inc[0], dict) else {}
                for k in first:
                    if SHARD_AXIS.match(k):
                        shard_axes.add(k)
        elif isinstance(mx, str):
            dynamic = True
        cmd_shard = False
        sjob = json.dumps(job)
        for k in list(first):
            if re.search(rf"--(test-shard|shard|splits)[ =]?[^\s\"]*?(\$\{{\{{\s*)?matrix\.{re.escape(k)}\b", sjob):
                shard_axes.add(k)
                cmd_shard = True

        def val(k):
            if k in shard_axes or first.get(k) is None:
                return r".+?"
            v = first[k]
            return re.escape(json.dumps(v) if isinstance(v, (dict, list)) else str(v).lower() if isinstance(v, bool) else str(v))

        has_expr = "${{" in str(name)
        if has_expr:
            def sub(m):
                inner = m.group(1).strip()
                mm = re.fullmatch(r"matrix\.([\w-]+)", inner)
                return "\x00" + (val(mm.group(1)) if mm else ".*?") + "\x01"
            parts = re.split(r"(\$\{\{.*?\}\})", str(name))
            rx = ""
            for part in parts:
                m = re.fullmatch(r"\$\{\{(.*?)\}\}", part)
                rx += sub(m).strip("\x00\x01") if m else re.escape(part)
        else:
            rx = re.escape(str(name))
            if first or dynamic:
                vals = [val(k) for k in first] if first else [r".+?"]
                rx += r" \(" + r", ".join(vals) + r"\)"
        if caller_prefix:
            rx = re.escape(caller_prefix) + " / " + rx
        return rx, {"shard_axes": sorted(shard_axes), "first_entry": {k: v for k, v in first.items() if k not in shard_axes},
                    "dynamic": dynamic, "cmd_shard": cmd_shard}

    # ---------------------------------------------------------- workflow pick (rule 1)
    def pick(self, default_branch):
        wfs = sorted(p for p in self.kept if re.match(r"^\.github/workflows/[^/]+\.ya?ml$", p))
        found = []
        callee_of = {}
        parsed = {}
        for p in wfs:
            t = self.get(p)
            try:
                y = yaml.safe_load(t) if t else None
            except Exception:
                y = None
            if isinstance(y, dict):
                parsed[p] = (t, y)
        for p, (t, y) in parsed.items():
            for jid, job in (y.get("jobs") or {}).items():
                if not isinstance(job, dict):
                    continue
                u = job.get("uses")
                if isinstance(u, str) and u.startswith("./.github/workflows/"):
                    callee = u[2:].split("@")[0]
                    callee_of.setdefault(callee, []).append((p, jid, job))
        for p, (t, y) in parsed.items():
            on = on_of(y)
            jobs = y.get("jobs") or {}
            tj = []
            for jid, job in jobs.items():
                if not isinstance(job, dict) or "steps" not in job:
                    continue
                a = self.analyze_job(jid, job, p, t)
                if a["postgres"] and a["runner"] and not a["e2e"]:
                    a["regex_base"] = (jid, job)
                    tj.append(a)
            if not tj:
                continue
            if "workflow_call" in on and p in callee_of:
                for cp, cjid, cjob in callee_of[p]:
                    ct, cy = parsed[cp]
                    prefix = cjob.get("name") or cjid
                    found.append(self.entry(cp, ct, cy, p, t, tj, prefix, cjid, default_branch))
            elif set(on) & {"push", "pull_request", "pull_request_target", "merge_group"}:
                found.append(self.entry(p, t, y, p, t, tj, None, None, default_branch))
        if not found:
            return None
        order = {"push": 0, "merge_group": 1, "pull_request": 2, "pull_request_target": 3}
        found.sort(key=lambda f: (min([order[e["event"]] for e in f["events"]] or [9]), f["workflow_file"],
                                  f["caller_job"] or ""))
        best = found[0]
        best["alternatives"] = [(f["workflow_file"], f["test_workflow_file"]) for f in found[1:]]
        return best

    def entry(self, cp, ct, cy, p, t, tj, prefix, cjid, default_branch):
        on = on_of(cy)
        events = []
        for evn in ("push", "merge_group", "pull_request", "pull_request_target"):
            if evn not in on:
                continue
            cfg = on[evn] if isinstance(on, dict) else None
            br = (cfg or {}).get("branches") if isinstance(cfg, dict) else None
            if evn == "push" and br is not None and not any(
                    b == default_branch or (("*" in b) and re.fullmatch(b.replace("**", ".*").replace("*", "[^/]*"), default_branch))
                    for b in br):
                continue
            item = {"event": evn}
            if evn in ("pull_request", "pull_request_target"):
                item["fork_ok"] = br is None or list(br) == [default_branch]
                item["branches"] = br
            events.append(item)
        regs, mats, jobs_out = [], [], []
        for a0 in tj:
            a = {k: v for k, v in a0.items() if k != "regex_base"}
            jid, job = a0["regex_base"]
            rx, mi = self.job_regex(jid, job, prefix)
            regs.append(rx)
            a["regex"] = rx
            a["matrix"] = mi
            jobs_out.append(a)
        return {"workflow_file": cp.rsplit("/", 1)[-1], "workflow_path": cp, "test_workflow_file": p,
                "caller_job": cjid, "test_job_names": regs, "events": events, "jobs": jobs_out,
                "runner": jobs_out[0]["runner"]}


def parallel_of(pick, repo):
    """ci_parallel yes/no with evidence."""
    for j in pick["jobs"]:
        cmd = (j.get("cmd") or "") + " " + " ".join(x.split(" ", 1)[-1] for x in j["evidence"].get("runner", []))
        envs = " ".join(f"{k}={v}" for k, v in (j.get("env") or {}).items())
        ev0 = j["evidence"]["runner"][-1].split(" ")[0]
        if j["matrix"]["shard_axes"] or re.search(r"--shard|--splits|--test-shard", cmd):
            return "yes", f"sharding ({', '.join(j['matrix']['shard_axes']) or '--shard'}) {ev0}"
        if re.search(r"(^|\s)(-n|--numprocesses)[ =]?\S+|-n\d|-nauto", cmd + " " + envs):
            return "yes", f"pytest -n {ev0}"
        m = re.search(r"--maxWorkers[ =]?(\S+)|--max-workers[ =]?(\S+)", cmd)
        if m:
            v = (m.group(1) or m.group(2)).strip("'\"")
            return ("no" if v in ("1",) else "yes"), f"--maxWorkers={v} {ev0}"
        if re.search(r"--runInBand|(^|\s)-i(\s|$)|--no-file-parallelism|--fileParallelism[ =]false|--pool[ =]?forks.*singleFork", cmd):
            return "no", f"--runInBand / no file parallelism {ev0}"
        if j["runner"] == "node:test":  # Amendment N1 item 3 (iv)
            m = re.search(r"--test-concurrency[ =][\"']?1\b|--(experimental-)?test-isolation[ =][\"']?none\b", cmd)
            if m:
                return "no", f"node:test {m.group(0)} {ev0}"
        if j["runner"] == "pytest":
            return "no", f"pytest without -n {ev0}"
        if j["runner"] == "node:test":
            return "yes", f"node:test default concurrency {ev0}"
        return "yes", f"{j['runner']} default workers (no --runInBand) {ev0}"
    return "no", "no test job"
