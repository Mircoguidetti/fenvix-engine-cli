"""Eligibility E1-E10 for the lanes' services (plan D3), ported from DB lanes v1 (`ce63ef998` runner/dblanes.py:
`eligible` :825, `read_workflow` :420, `find_address` :502; rules in new-brain main-eng-review-dbl-v1-20261201.md R1).

Changes from v1, each from a later text that wins:
  - E2 reads services as the method change M2 does (block A trip section 5): every job service gets a private copy per
    lane, Postgres and Redis/Valkey; so the job is eligible with exactly one Postgres service (v1's S1) and any number of
    Redis/Valkey services. Any other service kind: no (a service with no copy would stay a door).
  - E4, E5, E8, E9 and E6 are read through the service image's own psql (`docker exec <service> psql`), not the host's
    (hook interface amendment 20261203 point 3): E6 is "the service image has psql".
  - E7 finds every service's container the v1 way (`docker ps --filter publish=<port> --filter ancestor=<image>`,
    exactly one), for the hook's copies; v1's log reading (R8) is not ported.
Everything else is v1's text. Any "no": the job runs in one lane (HookStart.one_lane with the E reason).
Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlsplit

RUNNERS = ("vitest", "jest", "node-test")
LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1", "[::1]")
URL_RE = re.compile(r"^(postgres|postgresql|postgresql\+[A-Za-z0-9_]+)://", re.I)
REDIS_URL_RE = re.compile(r"^rediss?://", re.I)
PG_IMAGE_RE = re.compile(r"postgres|postgis|pgvector|timescale", re.I)  # the review's dbl/svc.py read
REDIS_IMAGE_RE = re.compile(r"(^|/)(redis|valkey)(:|@|$)|(^|/)(redis|valkey)-", re.I)
LOG_MIN_OK = {"error", "warning", "notice", "info", "debug1", "debug2", "debug3", "debug4", "debug5"}


# ---------------------------------------------------------------------------------------------------------------------
# E2: the workflow file (v1 verbatim: a strict reader of the YAML subset GitHub workflows use; anything else is "unreadable")

class Unreadable(Exception):
    pass


def _strip_comment(s: str) -> str:
    q_ = None
    for i, ch in enumerate(s):
        if q_:
            if ch == q_:
                q_ = None
            continue
        if ch in "'\"" and (i == 0 or s[i - 1] in " \t[{,:-"):
            q_ = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s.rstrip()


def _scalar(s: str):
    s = s.strip()
    if not s:
        return None
    if s[0] == "'":
        if not s.endswith("'") or len(s) < 2:
            raise Unreadable(f"unterminated quote: {s!r}")
        return s[1:-1].replace("''", "'")
    if s[0] == '"':
        try:
            return json.loads(s)
        except ValueError:
            raise Unreadable(f"double-quoted scalar not read: {s!r}")
    if s[0] in "[{":
        return _flow(s)
    if s[0] in "&*!%@`|>?":
        raise Unreadable(f"YAML feature not read: {s!r}")
    return s


def _flow(s: str):
    close = {"[": "]", "{": "}"}[s[0]]
    if not s.endswith(close):
        raise Unreadable(f"flow collection not read: {s!r}")
    body = s[1:-1].strip()
    if any(c in body for c in "[]{}"):
        raise Unreadable(f"nested flow collection not read: {s!r}")
    parts, cur, q_ = [], "", None
    for ch in body:
        if q_:
            cur += ch
            if ch == q_:
                q_ = None
            continue
        if ch in "'\"":
            q_ = ch
        if ch == "," and not q_:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    if close == "]":
        return [_scalar(p) for p in parts]
    out = {}
    for p in parts:
        k, sep, v = p.partition(":")
        if not sep:
            raise Unreadable(f"flow mapping entry not read: {p!r}")
        out[_scalar(k)] = _scalar(v)
    return out


def _split_key(c: str):
    if not c:
        return None, None
    if c[0] in "'\"":
        end = c.find(c[0], 1)
        if end < 0 or not c[end + 1:].startswith(":"):
            return None, None
        return _scalar(c[:end + 1]), c[end + 2:]
    m = re.match(r"^([^:#{}\[\],&*!|>'\"%@`][^:]*?)\s*:(\s|$)(.*)$", c)
    if not m:
        return None, None
    return m.group(1), m.group(3)


def yaml_load(text: str):
    raw = text.replace("\r\n", "\n").split("\n")
    lines = []  # [indent, content] (None content for blank/comment)
    for ln in raw:
        if "\t" in ln[: len(ln) - len(ln.lstrip(" \t"))]:
            raise Unreadable("tab in indentation")
        st = ln.strip()
        lines.append([len(ln) - len(ln.lstrip(" ")), ln.rstrip(), None if (not st or st.startswith("#")) else st])
    # documents: an optional leading "---"
    i = 0
    while i < len(lines) and lines[i][2] is None:
        i += 1
    if i < len(lines) and lines[i][2].startswith("%"):
        raise Unreadable("YAML directive")
    if i < len(lines) and lines[i][2] == "---":
        i += 1
    for j in range(i, len(lines)):
        if lines[j][2] in ("---", "...") and lines[j][0] == 0:
            raise Unreadable("more than one YAML document")

    def nxt(i):
        while i < len(lines) and lines[i][2] is None:
            i += 1
        return i

    def block_scalar(i, ind, head):
        out, i = [], i + 1
        while i < len(lines) and (lines[i][2] is None or lines[i][0] > ind):
            out.append(lines[i][1])
            i += 1
        return "\n".join(out), i

    def value_after(i, ind, rest):
        """The value of `key: rest` on line i (indent ind); returns (value, next index)."""
        rest = _strip_comment(rest).strip() if rest else ""
        if rest and rest[0] in "|>":
            if not re.match(r"^[|>][+-]?[0-9]?$", rest):
                raise Unreadable(f"block scalar header not read: {rest!r}")
            return block_scalar(i, ind, rest)
        if rest:
            return _scalar(rest), i + 1
        j = nxt(i + 1)
        if j < len(lines) and lines[j][0] > ind:
            return block(j, lines[j][0])
        if j < len(lines) and lines[j][0] == ind and (lines[j][2] == "-" or lines[j][2].startswith("- ")):
            return seq(j, ind)
        return None, i + 1

    def block(i, ind):
        c = lines[i][2]
        if c == "-" or c.startswith("- "):
            return seq(i, ind)
        return mapping(i, ind)

    def mapping(i, ind):
        d = {}
        while True:
            i = nxt(i)
            if i >= len(lines) or lines[i][0] < ind:
                return d, i
            if lines[i][0] > ind:
                raise Unreadable(f"line {i + 1}: unexpected indentation")
            c = _strip_comment(lines[i][2])
            if c == "-" or c.startswith("- "):
                return d, i
            k, rest = _split_key(c)
            if k is None:
                raise Unreadable(f"line {i + 1}: not a mapping entry: {c!r}")
            if k in d:
                raise Unreadable(f"line {i + 1}: duplicate key {k!r}")
            d[k], i = value_after(i, ind, rest)

    def seq(i, ind):
        out = []
        while True:
            i = nxt(i)
            if i >= len(lines) or lines[i][0] < ind:
                return out, i
            c = lines[i][2]
            if lines[i][0] > ind or not (c == "-" or c.startswith("- ")):
                if lines[i][0] == ind:
                    return out, i
                raise Unreadable(f"line {i + 1}: unexpected indentation in a sequence")
            rest = c[1:]
            col = ind + 1 + (len(rest) - len(rest.lstrip(" ")))
            rest = rest.strip()
            if not rest:
                j = nxt(i + 1)
                if j < len(lines) and lines[j][0] > ind:
                    v, i = block(j, lines[j][0])
                else:
                    v, i = None, i + 1
                out.append(v)
                continue
            k, _ = _split_key(_strip_comment(rest))
            if k is not None:
                lines[i] = [col, lines[i][1], rest]
                v, i = mapping(i, col)
            else:
                rest = _strip_comment(rest)
                if rest and rest[0] in "|>":
                    v, i = block_scalar(i, ind, rest)
                else:
                    v, i = _scalar(rest), i + 1
            out.append(v)

    i = nxt(i)
    if i >= len(lines):
        return None
    v, i = block(i, lines[i][0])
    i = nxt(i)
    if i < len(lines):
        raise Unreadable(f"line {i + 1}: not read")
    return v


@dataclass
class Service:
    name: str
    image: str
    host_ports: list          # published host ports given in the workflow (empty: none given)
    container_ports: list
    container_job: bool
    kind: str = "postgres"    # 'postgres' or 'valkey' (Redis images too): M2's two kinds with a copy


def read_workflow(env: dict) -> tuple[list | None, str]:
    """E2: the workflow file of GITHUB_WORKFLOW_REF, job GITHUB_JOB, from the checkout, declares exactly one Postgres
    service and any number of Redis/Valkey services, nothing else (M2). Unreadable, matrix-expanded, reusable or
    composite: no. Returns the services, Postgres first."""
    ref, repo, ws, job = (env.get(k) for k in ("GITHUB_WORKFLOW_REF", "GITHUB_REPOSITORY", "GITHUB_WORKSPACE", "GITHUB_JOB"))
    if not (ref and repo and ws and job):
        return None, "E2: GITHUB_WORKFLOW_REF, GITHUB_REPOSITORY, GITHUB_WORKSPACE or GITHUB_JOB not set"
    if env.get("GITHUB_ACTION_PATH"):
        return None, "E2: the step runs inside a composite action"
    if not ref.startswith(repo + "/") or "@" not in ref:
        return None, f"E2: workflow {ref} is not a file of {repo} (a reusable workflow of another repository)"
    rel = ref[len(repo) + 1:].split("@", 1)[0]
    path = Path(ws) / rel
    try:
        doc = yaml_load(path.read_text())
    except (OSError, UnicodeDecodeError) as e:
        return None, f"E2: workflow {rel} unreadable: {e}"
    except Unreadable as e:
        return None, f"E2: workflow {rel} unreadable: {e}"
    except Exception as e:  # noqa: BLE001  any reader failure is "unreadable", never a crash (code review 1, B3)
        return None, f"E2: workflow {rel} unreadable: {type(e).__name__}: {e}"
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
        return None, f"E2: workflow {rel} has no jobs mapping"
    on = doc.get("on", doc.get(True))
    if (isinstance(on, dict) and "workflow_call" in on) or on == "workflow_call" or \
            (isinstance(on, list) and "workflow_call" in on):
        return None, f"E2: workflow {rel} is a reusable workflow (workflow_call)"
    if any(isinstance(j, dict) and "uses" in j for j in doc["jobs"].values()):
        return None, f"E2: workflow {rel} calls a reusable workflow (a job with `uses`)"
    j = doc["jobs"].get(job)
    if not isinstance(j, dict):
        return None, f"E2: job {job} not found in {rel}"
    strat = j.get("strategy")
    if isinstance(strat, dict) and "matrix" in strat or (strat is not None and not isinstance(strat, dict)):
        return None, f"E2: job {job} is matrix-expanded"
    svcs = j.get("services")
    if not isinstance(svcs, dict) or not svcs:
        return None, f"E2: job {job} declares no services"
    out = []
    for name, s in svcs.items():
        image = s.get("image") if isinstance(s, dict) else s
        if not isinstance(image, str) or "${{" in image:
            return None, f"E2: service {name} image is not read ({image!r})"
        if PG_IMAGE_RE.search(image):
            kind = "postgres"
        elif REDIS_IMAGE_RE.search(image):
            kind = "valkey"
        else:
            return None, f"E2: service {name} ({image}) is neither Postgres nor Redis/Valkey: it would have no copy (a door)"
        hp, cp = [], []
        for p in (s.get("ports") or []) if isinstance(s, dict) else []:
            p = str(p)
            if "${{" in p:
                return None, f"E2: service {name} port {p!r} is an expression"
            parts = p.split("/", 1)[0].split(":")
            if not all(x.isdigit() for x in parts[-2:]) or len(parts) > 3:
                return None, f"E2: service {name} port {p!r} not read"
            cp.append(int(parts[-1]))
            if len(parts) >= 2:
                hp.append(int(parts[-2]))
        out.append(Service(str(name), image, hp, cp, "container" in j, kind))
    pgs = [s for s in out if s.kind == "postgres"]
    if len(pgs) != 1:
        return None, f"E2: job {job} declares {len(pgs)} Postgres services; one Postgres service only (v1's S1)"
    return sorted(out, key=lambda s: s.kind != "postgres"), ""


# ---------------------------------------------------------------------------------------------------------------------
# E3: the job database's address (v1 verbatim)

@dataclass
class Addr:
    host: str
    port: int
    user: str
    password: str | None
    db: str


def _url_parts(v: str):
    u = urlsplit(v)
    if not u.hostname or "," in (u.netloc.rsplit("@", 1)[-1]):
        return None
    qs = u.query.lower()
    if re.search(r"(^|&)(host|hostaddr|port|dbname|service)=", qs):
        return None
    db = unquote(u.path[1:]) if u.path.startswith("/") else ""
    try:
        port = u.port or 5432
    except ValueError:
        return None
    return {"host": u.hostname, "port": port, "db": db, "user": unquote(u.username) if u.username else None,
            "password": unquote(u.password) if u.password is not None else None}


def _points(svc: Service, host: str, port: int) -> bool:
    if svc.container_job:
        return host == svc.name and (port in svc.container_ports or (not svc.container_ports and port == 5432))
    return host.lower() in LOOPBACK_HOSTS and (port in svc.host_ports if svc.host_ports else True)


def find_address(env: dict, svc: Service) -> tuple[Addr | None, str]:
    """E3: a Postgres URL (postgres://, postgresql://, postgresql+<driver>://) or a PGHOST/PGPORT pair pointing at that
    service and naming one database (the job database); no Postgres URL points elsewhere."""
    found = []
    for k in sorted(env):
        v = env[k]
        if isinstance(v, str) and URL_RE.match(v):
            p = _url_parts(v)
            if p is None:
                return None, f"E3: {k} is a Postgres URL the engine does not read (several hosts, or host/port/dbname in its options)"
            if not _points(svc, p["host"], p["port"]):
                return None, f"E3: {k} points at {p['host']}:{p['port']}, not at the service {svc.name}"
            if not p["db"]:
                return None, f"E3: {k} names no database"
            found.append((k, p))
    if env.get("PGHOST") or env.get("PGPORT"):
        host = env.get("PGHOST", "")
        try:
            port = int(env.get("PGPORT") or 5432)
        except ValueError:
            return None, "E3: PGPORT is not a port"
        if not _points(svc, host, port):
            return None, f"E3: PGHOST/PGPORT point at {host}:{port}, not at the service {svc.name}"
        if not env.get("PGDATABASE"):
            return None, "E3: PGHOST/PGPORT name no database (PGDATABASE)"
        found.append(("PGHOST", {"host": host, "port": port, "db": env["PGDATABASE"], "user": env.get("PGUSER"),
                                 "password": env.get("PGPASSWORD")}))
    if not found:
        return None, "E3: no variable of the step's environment is a Postgres address of the service"
    dbs = {p["db"] for _, p in found}
    if len(dbs) != 1:
        return None, f"E3: the addresses name {len(dbs)} databases ({', '.join(sorted(dbs))})"
    creds = {(p["user"], p["password"]) for _, p in found}
    if len(creds) != 1:
        return None, "E3: the addresses carry different credentials"
    p = found[0][1]
    if not p["user"]:
        return None, "E3: the address names no user"
    return Addr(p["host"], p["port"], p["user"], p["password"], dbs.pop()), ""


def redis_password(env: dict, svc: Service) -> str | None:
    """The password the job uses for a Redis/Valkey service: from a redis:// or rediss:// URL of the step's environment
    pointing at it (for the hook's copy, hook interface amendment point 4). None when no such URL carries one."""
    for k in sorted(env):
        v = env[k]
        if isinstance(v, str) and REDIS_URL_RE.match(v):
            u = urlsplit(v)
            try:
                port = u.port or 6379
            except ValueError:
                continue
            if u.hostname and _points(svc, u.hostname, port) and u.password is not None:
                return unquote(u.password)
    return None


# ---------------------------------------------------------------------------------------------------------------------
# R1: eligibility

@dataclass
class HookService:
    """What the services hook needs for one service (runner/lanes/services.py Service)."""
    kind: str
    container: str
    port: int                 # the job's port for it (the published host port the job connects to)
    password: str | None = None


@dataclass
class Elig:
    ok: bool
    reason: str
    job: Addr | None = None
    services: list = field(default_factory=list)   # [HookService], Postgres first


def check_e10(project: str) -> str:
    """E10 (main-eng-review-dbl-v1-20261201.md :542-547): Vitest whose version, read from vitest/package.json resolved
    from the project directory with Node's require.resolve (as detjs finds it), is below 4, or cannot be read: no."""
    node = shutil.which("node")
    v = None
    if node:
        try:
            r = subprocess.run([node, "-e", "process.stdout.write(require(require.resolve('vitest/package.json', "
                                "{paths: [process.argv[1]]})).version)", project], capture_output=True, text=True, timeout=60)
            v = r.stdout.strip() if r.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            v = None
    try:
        major = int(v.split(".")[0]) if v else None
    except ValueError:
        major = None
    if major is None or major < 4:
        return f"E10: Vitest {v or '(version not read)'} has no worker-stop signal for database lanes; the job runs as today"
    return ""


def check_e5(version_num: int) -> str:
    return "" if 160000 <= version_num < 170000 else f"E5: server version {version_num} (16 only)"


def _container(docker: str, port: int, image: str) -> tuple[str | None, str]:
    """E7 (v1's discovery): `docker ps --filter publish=<port> --filter ancestor=<image>`, exactly one match."""
    try:
        r = subprocess.run([docker, "ps", "--filter", f"publish={port}", "--filter", f"ancestor={image}", "-q"],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, f"E7: docker ps failed: {e}"
    if r.returncode != 0:
        return None, f"E7: docker ps failed: {r.stderr.strip()}"
    ids = r.stdout.split()
    if len(ids) != 1:
        return None, f"E7: docker ps found {len(ids)} containers publishing {port} from {image}"
    return ids[0], ""


class _Q:
    """The service image's own psql, inside the service container, with the job's credentials (E4, E5, E8, E9)."""

    def __init__(self, docker, cid, job: Addr):
        self.docker, self.cid, self.job = docker, cid, job

    def __call__(self, sql: str) -> str:
        from urllib.parse import quote
        uri = "postgresql://%s:%s@127.0.0.1:5432/template1" % (quote(self.job.user, safe=""), quote(self.job.password or "", safe=""))
        r = subprocess.run([self.docker, "exec", self.cid, "psql", "-X", "-v", "ON_ERROR_STOP=1", "-At", "-d", uri, "-c", sql],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip()[:300])
        return r.stdout.strip()


def eligible(env: dict, runner: str, workers: int, project: str, docker: str = "docker") -> Elig:
    """R1, before any lane exists. Any "no" or error: no lanes for the services (one lane as today)."""
    if runner not in RUNNERS:
        return Elig(False, f"E1: runner {runner} (Vitest, Jest or node:test only)")
    if workers <= 1:
        return Elig(False, f"E1: {workers} lane")
    if runner == "vitest":
        why = check_e10(project)
        if why:
            return Elig(False, why)
    svcs, why = read_workflow(env)
    if not svcs:
        return Elig(False, why)
    pg = svcs[0]
    job, why = find_address(env, pg)
    if not job:
        return Elig(False, why)
    if pg.container_job:
        return Elig(False, "E7: the job runs in a container: the review's discovery needs the job network's name "
                           "(github_network_<...>), which it does not state")
    dk = shutil.which(docker) or docker
    out = []
    for s in svcs:
        port = job.port if s.kind == "postgres" else (s.host_ports[0] if s.host_ports else None)
        if port is None:
            return Elig(False, f"E7: service {s.name} publishes no port")
        cid, why = _container(dk, port, s.image)
        if not cid:
            return Elig(False, why)
        out.append(HookService(s.kind, cid, port, None if s.kind == "postgres" else redis_password(env, s)))
    q = _Q(dk, out[0].container, job)
    try:
        if subprocess.run([dk, "exec", out[0].container, "sh", "-c", "command -v psql"], capture_output=True, timeout=60).returncode != 0:
            return Elig(False, "E6: the service image has no psql")
        if q("SELECT rolsuper FROM pg_roles WHERE rolname = current_user") != "t":
            return Elig(False, f"E4: {job.user} is not a superuser")
        why = check_e5(int(q("SHOW server_version_num")))
        if why:
            return Elig(False, why)
        tc = q("SELECT current_setting('track_counts') || ' ' || (SELECT count(*) FROM pg_db_role_setting, "
               "unnest(setconfig) c WHERE c ILIKE 'track_counts=%')")
        if tc != "on 0":
            return Elig(False, f"E8: track_counts {tc.split()[0]}, {tc.split()[1]} settings rows name it")
        n9 = q("SELECT count(*) FROM pg_db_role_setting s, unnest(s.setconfig) c WHERE s.setdatabase IN "
               f"(0, (SELECT oid FROM pg_database WHERE datname = {_lit(job.db)})) AND lower(split_part(c,'=',1)) "
               "IN ('log_statement','log_min_messages','log_min_error_statement')")
        if n9 != "0":
            return Elig(False, f"E9: {n9} settings rows of the job database or all databases name log_statement or log_min_*")
        lmm = q("SHOW log_min_messages")
        if lmm not in LOG_MIN_OK:
            return Elig(False, f"E9: server log_min_messages = {lmm}")
        if q(f"SELECT count(*) FROM pg_database WHERE datname = {_lit(job.db)} AND datallowconn AND NOT datistemplate") != "1":
            return Elig(False, f"E3: job database {job.db} not found or not connectable")
    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as e:
        return Elig(False, f"E4/E5/E8/E9: {e}")
    return Elig(True, "", job, out)


def _lit(s: str | None) -> str:
    return "NULL" if s is None else "'" + s.replace("'", "''") + "'"
