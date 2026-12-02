"""Database lanes, version 1: per-lane copies of the job's single CI Postgres database, on the job's own server.

Every rule here is stated once in the approved eng review (new-brain
``gstack/projects/Mircoguidetti-new-brain/main-eng-review-dbl-v1-20261201.md``, "The plan (v1)"): R1 (E1-E9), R2, R3,
R4, R8, R10, R11, R12, R5, R9, R6, R7. Section and rule names below are the review's; ``measure.sql`` and ``rule.py``
of its probes are the reference implementations, ported here as ``MEASURE_SQL`` and the rule functions.

Standard library only (the runner's rule); Postgres through ``psql`` (and ``pg_dump``/``pg_dumpall``/``pg_restore``
for R2.6 and R9). ``psql -X -v ON_ERROR_STOP=1 -At``; the password only in the child's ``PGPASSWORD``; every other
``PG*`` variable of the job is left out of the engine's own clients.

Founder rules: never an engine-caused red on a suite that passes serially, never a false green; when in doubt the
proof is more conservative, never faster. Any "no" or error before the lanes: one lane as today.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit

# ---------------------------------------------------------------------------------------------------------------------
# R10's measurement (the review's dbl/probes/measure.sql, byte for byte below the first line of each statement).
ACT_SQL = ("SELECT 'ACT ' || count(*) FROM pg_stat_activity\n"
           " WHERE datname = current_database() AND pid <> pg_backend_pid() AND backend_type = 'client backend';")
MEASURE_SQL = ACT_SQL + r"""
SELECT 'RESET ' || coalesce(stats_reset::text, '-') FROM pg_stat_database WHERE datname = current_database();
SELECT 'C ' || schemaname || '.' || relname || ' ' || (coalesce(seq_scan,0) + coalesce(idx_scan,0)) || ' ' || (n_tup_ins + n_tup_upd + n_tup_del)
  FROM pg_stat_user_tables ORDER BY schemaname, relname;
SELECT 'C ' || schemaname || '.' || relname || ' ' || (blks_hit + blks_read) || ' ' || (blks_hit + blks_read)
  FROM pg_statio_user_sequences ORDER BY schemaname, relname;
SELECT 'F ' || n.nspname || '.' || c.relname || ' ' || c.relfilenode FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind IN ('r','p','m','S') AND c.relpersistence <> 't' AND n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname !~ '^pg_(toast|temp)'
 ORDER BY 1;
SELECT 'CAT ' || md5(string_agg(x, E'\n' ORDER BY x)) FROM (
  SELECT 'ns ' || nspname || ' ' || pg_get_userbyid(nspowner) || ' ' || coalesce(nspacl::text,'') AS x FROM pg_namespace WHERE nspname !~ '^pg_(toast|temp)'
  UNION ALL SELECT 'rel ' || n.nspname || '.' || c.relname || ' ' || c.relkind::text || ' ' || pg_get_userbyid(c.relowner) || ' ' || coalesce(c.relacl::text,'') || ' ' || c.relrowsecurity || c.relforcerowsecurity || ' ' || coalesce(array_to_string(c.reloptions, ','), '')
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.relpersistence <> 't' AND n.nspname !~ '^pg_(toast|temp)'
  UNION ALL SELECT 'att ' || a.attrelid::regclass || '.' || a.attname || ' ' || format_type(a.atttypid, a.atttypmod) || ' ' || a.attnotnull || ' ' || coalesce(pg_get_expr(d.adbin, d.adrelid), '') || ' ' || coalesce(a.attacl::text, '') || ' ' || a.attgenerated::text || a.attidentity::text
    FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
    WHERE a.attnum > 0 AND NOT a.attisdropped AND c.relpersistence <> 't' AND n.nspname !~ '^pg_(toast|temp)'
  UNION ALL SELECT 'con ' || coalesce(conrelid::regclass::text, '') || coalesce(contypid::regtype::text, '') || '.' || conname || ' ' || pg_get_constraintdef(oid) || ' ' || convalidated FROM pg_constraint
  UNION ALL SELECT 'idx ' || pg_get_indexdef(indexrelid) FROM pg_index
  UNION ALL SELECT 'trg ' || pg_get_triggerdef(oid) || ' ' || tgenabled::text FROM pg_trigger WHERE NOT tgisinternal
  UNION ALL SELECT 'fn ' || pronamespace::regnamespace || '.' || proname || '(' || pg_get_function_identity_arguments(oid) || ') ' || md5(coalesce(prosrc,'')) || ' ' || prokind::text || provolatile::text || prosecdef || ' ' || coalesce(proacl::text,'') || ' ' || coalesce(array_to_string(proconfig, ','), '') FROM pg_proc
  UNION ALL SELECT 'type ' || typnamespace::regnamespace || '.' || typname || ' ' || typtype::text || ' ' || coalesce(typacl::text,'') FROM pg_type
  UNION ALL SELECT 'enum ' || enumtypid::regtype || ' ' || enumlabel || ' ' || enumsortorder FROM pg_enum
  UNION ALL SELECT 'pol ' || schemaname || '.' || tablename || '.' || policyname || ' ' || permissive || ' ' || array_to_string(roles, ',') || ' ' || cmd || ' ' || coalesce(qual, '') || ' ' || coalesce(with_check, '') FROM pg_policies
  UNION ALL SELECT 'rule ' || schemaname || '.' || tablename || '.' || rulename || ' ' || definition FROM pg_rules
  UNION ALL SELECT 'view ' || c.oid::regclass || ' ' || pg_get_viewdef(c.oid) FROM pg_class c WHERE c.relkind IN ('v','m') AND c.relnamespace::regnamespace::text !~ '^(pg_catalog|information_schema)$'
  UNION ALL SELECT 'seq ' || seqrelid::regclass || ' ' || seqtypid::regtype || ' ' || seqstart || ' ' || seqincrement || ' ' || seqmax || ' ' || seqmin || ' ' || seqcache || ' ' || seqcycle FROM pg_sequence
  UNION ALL SELECT 'ext ' || extname || ' ' || extversion FROM pg_extension
  UNION ALL SELECT 'defacl ' || defaclrole::regrole || ' ' || defaclnamespace || ' ' || defaclobjtype::text || ' ' || coalesce(defaclacl::text,'') FROM pg_default_acl
  UNION ALL SELECT 'evt ' || evtname || ' ' || evtenabled::text FROM pg_event_trigger UNION ALL SELECT 'desc ' || md5(coalesce(string_agg(objoid || ':' || classoid || ':' || objsubid || ':' || description, ',' ORDER BY objoid, classoid, objsubid), '')) FROM pg_description
  UNION ALL SELECT 'lo ' || oid || ' ' || pg_get_userbyid(lomowner) || ' ' || coalesce(lomacl::text,'') FROM pg_largeobject_metadata
  UNION ALL SELECT 'count ' || c.relname || ' ' || (xpath('/row/n/text()', query_to_xml(format('SELECT count(*) AS n FROM pg_catalog.%I', c.relname), false, true, '')))[1]::text
    FROM pg_class c WHERE c.relnamespace = 'pg_catalog'::regnamespace AND c.relkind = 'r' AND NOT c.relisshared AND c.relname NOT IN ('pg_statistic', 'pg_statistic_ext_data')
) q;
SELECT 'LO ' || md5(coalesce(string_agg(loid || ':' || pageno || ':' || md5(data), ',' ORDER BY loid, pageno), '')) FROM pg_largeobject;
"""

# R8: the engine's log line prefix (set in R2.2 with ALTER SYSTEM + reload)
PREFIX = "%m [%p] fenvix h=%h d=%d u=%u a=%a e=%e "
# R8: watched names (S6), matched case-insensitively as plain substrings of a lane statement line
WATCHED = ("track_counts", "pg_stat_reset", "ctid", "dblink", "postgres_fdw", "log_statement", "log_min_", "set_config")
# E9: accepted running values of log_min_messages (review round 4 Q2: not `log`)
# the review's declared limits (S4, S6, S7), shown next to the proof of a job that ran with database lanes
DECLARED_LIMITS = (
    "S4: each lane database's name, oid and activity counters differ from the serial run's; they are outside the proof",
    "S7: cluster-wide views (pg_stat_activity, pg_locks, connection counts, other lanes' pg_database rows) show the "
    "other lanes",
)
# S7's connection-option case, per S6 mode (code review 3, round 5)
S7_OPTION_OFF = ("S7: a superuser connection option that silences error lines in the log (PGOPTIONS='-c "
                 "log_min_messages=panic') is not seen")
S7_OPTION_ON = ("S7: a superuser connection option that silences the log (PGOPTIONS='-c log_statement=none' or "
                "'-c log_min_messages=panic') is not seen")
# S6 is a switch, off by default (amendment A4)
S6_OFF_LIMIT = ("S6: reads hidden on purpose are not watched (a superuser SET track_counts = off, ctid reads, dblink or "
                "postgres_fdw from inside the server, the log_* settings); fenvix-run node --db-strict watches them")
S6_ON_LIMITS = (
    "S6: SQL run inside a function body (dynamic SQL) is not seen by the server-log check",
    "S6 (--db-strict): every SQL statement of the lanes is in the database's log, which GitHub prints into the CI job "
    "log when it stops the service containers",
)


def declared_limits(strict: bool) -> list[str]:
    return [DECLARED_LIMITS[0], *(S6_ON_LIMITS if strict else (S6_OFF_LIMIT,)), *DECLARED_LIMITS[1:],
            S7_OPTION_ON if strict else S7_OPTION_OFF]
# amendment A2: shown when the job runs in a container and so runs one lane, as today
A2_LIMIT = ("A2: the job runs in a container: database lanes are not used (the server log cannot be found for it yet); "
            "it ran one lane, as today")
END_MARK = "fenvix_end_{run}"  # the end-of-run statement per lane/chain database (code review 1, I5)
END_WAIT = 30.0  # seconds R8 waits for those lines in the log (a limit this build chose; past it: R6)
LOG_MIN_OK = {"error", "warning", "notice", "info", "debug1", "debug2", "debug3", "debug4", "debug5"}
# R2.4: settings whose values are lists stored already quoted: emitted raw (P1d)
LIST_SETTINGS = ("search_path", "temp_tablespaces", "session_preload_libraries", "shared_preload_libraries",
                 "local_preload_libraries")
RUNNERS = ("vitest", "jest", "node-test")
LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1", "[::1]")
URL_RE = re.compile(r"^(postgres|postgresql|postgresql\+[A-Za-z0-9_]+)://", re.I)
PG_IMAGE_RE = re.compile(r"postgres|postgis|pgvector|timescale", re.I)  # the review's dbl/svc.py read
ALL = "*"


class NotPrepared(Exception):
    """R2 failed (after R7): one lane as today."""


class PgError(Exception):
    pass


@dataclass
class Addr:
    host: str
    port: int
    user: str
    password: str | None
    db: str

    def at(self, db: str) -> "Addr":
        return Addr(self.host, self.port, self.user, self.password, db)


# ---------------------------------------------------------------------------------------------------------------------
# psql and friends

def tool(name: str) -> str | None:
    return shutil.which(name)


def client_env(a: Addr) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    if a.password is not None:
        env["PGPASSWORD"] = a.password
    return env


def conn_args(a: Addr, db: str | None = None) -> list[str]:
    return ["-h", a.host, "-p", str(a.port), "-U", a.user, "-d", db or a.db]


def psql(a: Addr, sql: str | None = None, db: str | None = None, *, stdin: str | None = None,
         stop: bool = True) -> subprocess.CompletedProcess:
    cmd = [tool("psql") or "psql", "-X", "-v", f"ON_ERROR_STOP={1 if stop else 0}", "-At", "-F", "|", *conn_args(a, db)]
    if sql is not None:
        cmd += ["-c", sql]
    else:
        cmd += ["-f", "-"]
    return subprocess.run(cmd, input=stdin, capture_output=True, text=True, env=client_env(a))


SECRET_RE = re.compile(r"(\bPASSWORD\s+)'(?:[^']|'')*('|$)", re.I | re.M)


def redact(text: str) -> str:
    """A role verifier never leaves in a message (code review 1, I3): PASSWORD '<...>' -> PASSWORD <redacted>."""
    return SECRET_RE.sub(r"\1<redacted>", text)


def q(a: Addr, sql: str, db: str | None = None) -> str:
    """One statement. A statement carrying a password goes through stdin (never argv), and an error never echoes it."""
    secret = bool(SECRET_RE.search(sql))
    r = psql(a, None, db, stdin=sql) if secret else psql(a, sql, db)
    if r.returncode != 0:
        raise PgError(f"{redact(sql)[:120]}: {redact(r.stderr.strip() or r.stdout.strip())}")
    return r.stdout.rstrip("\n")


def script(a: Addr, sql: str, db: str | None = None) -> str:
    """Several statements through stdin (one psql parse: a quoted value may hold a newline; code review 1, M2)."""
    r = psql(a, None, db, stdin=sql)
    if r.returncode != 0:
        raise PgError(f"{redact(sql)[:120]}: {redact(r.stderr.strip() or r.stdout.strip())}")
    return r.stdout.rstrip("\n")


def qj(a: Addr, sql: str, db: str | None = None):
    """A query returning one JSON value."""
    out = q(a, sql, db)
    return json.loads(out) if out else None


def lit(s: str | None) -> str:
    if s is None:
        return "NULL"
    return "'" + str(s).replace("'", "''") + "'"


def ident(s: str) -> str:
    return '"' + str(s).replace('"', '""') + '"'


# ---------------------------------------------------------------------------------------------------------------------
# E2: the workflow file (a strict reader of the YAML subset GitHub workflows use; anything else is "unreadable")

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


def read_workflow(env: dict) -> tuple[Service | None, str]:
    """E2: the workflow file of GITHUB_WORKFLOW_REF, job GITHUB_JOB, from the checkout, declares exactly one stateful
    service and it is a Postgres image. Unreadable, matrix-expanded, reusable or composite: no."""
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
    if len(svcs) != 1:
        return None, f"E2: job {job} declares {len(svcs)} services ({', '.join(map(str, svcs))}); v1 handles one Postgres only (S1)"
    name, s = next(iter(svcs.items()))
    image = s.get("image") if isinstance(s, dict) else s
    if not isinstance(image, str) or "${{" in image or not PG_IMAGE_RE.search(image):
        return None, f"E2: service {name} is not a Postgres image ({image!r})"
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
    return Service(str(name), image, hp, cp, "container" in j), ""


# ---------------------------------------------------------------------------------------------------------------------
# E3: the job database's address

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


def lane_env(env: dict, job_db: str, lane_db: str) -> dict:
    """R3: the variables E3 found, with the lane database in place of the job database (URL database part,
    PGDATABASE, any *_DB, *_DATABASE, *_DB_NAME, *_DATABASE_NAME equal to the job database's name); user, password,
    host, port unchanged. Returns only the changed variables."""
    out = {}
    for k, v in env.items():
        if not isinstance(v, str):
            continue
        if URL_RE.match(v):
            u = urlsplit(v)
            if u.path.startswith("/") and unquote(u.path[1:]) == job_db:
                out[k] = urlunsplit((u.scheme, u.netloc, "/" + quote(lane_db, safe=""), u.query, u.fragment))
        elif v == job_db and (k == "PGDATABASE" or re.search(r"_(DB|DATABASE|DB_NAME|DATABASE_NAME)$", k.upper())):
            out[k] = lane_db
    return out


# ---------------------------------------------------------------------------------------------------------------------
# R8: the server log

@dataclass
class LogLine:
    t: float | None
    pid: str
    h: str
    d: str
    u: str
    a: str
    e: str
    msg: str
    size: int = 0  # bytes of the whole logged message (prefix line + continuation lines)


LONG = 4000  # a logged message this long may be split by the server's stderr pipe (PIPE_BUF 4096; code review 2, N3)
# the engine's own measurement statements, as psql sends measure.sql (one statement each): exempt from LONG by exact text
ENGINE_STMTS = tuple(x for x in re.split(r"(?<=;)\n", MEASURE_SQL.strip()) if x.strip())


LINE_RE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?) (\S+) \[(\d+)\] fenvix h=(\S*) d=(\S*) u=(\S*) a=(.*?) "
                     r"e=([0-9A-Z]{5}) (.*)$")


STRAY = "<stray>"  # LogLine.d of a line that neither carries the engine's prefix nor continues one (code review 1, B1)


def parse_log(text: str) -> list[LogLine]:
    """The prefixed lines; a TAB-started line continues the previous line's message (PostgreSQL logs a multi-line
    statement as one prefixed line, then one TAB-started line per further line). Once the first prefixed line is seen,
    any other non-empty line is kept as a stray line (d=STRAY, the previous line's time): R8 counts it as touching
    everything (fail safe)."""
    out: list[LogLine] = []
    for ln in text.splitlines():
        m = LINE_RE.match(ln)
        if not m:
            if not out or not ln.strip():
                continue
            if ln.startswith("\t"):
                out[-1].msg += "\n" + ln[1:]
                out[-1].size += len(ln.encode()) + 1
            else:
                out.append(LogLine(out[-1].t, "", "", STRAY, "", "", "", ln, len(ln.encode()) + 1))
            continue
        t = None
        if m.group(2) in ("UTC", "GMT"):
            try:
                t = _dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S.%f" if "." in m.group(1) else "%Y-%m-%d %H:%M:%S") \
                    .replace(tzinfo=_dt.timezone.utc).timestamp()
            except ValueError:
                t = None
        out.append(LogLine(t, m.group(3), m.group(4), m.group(5), m.group(6), m.group(7), m.group(8), m.group(9),
                           len(ln.encode()) + 1))
    return out


def _remote(h: str) -> bool:
    """A client address that is neither the unix socket nor loopback."""
    return bool(h) and h != "[local]" and not h.startswith("127.") and h not in ("::1", "localhost")


def watched(msg: str) -> bool:
    low = msg.lower()
    return any(w in low for w in WATCHED)


def long_message(ln: LogLine) -> bool:
    """N3/I2: a logged message of LONG bytes or more, other than the engine's own measurement statements."""
    if ln.size < LONG:
        return False
    body = ln.msg.split(": ", 2)[-1] if ln.msg.startswith("LOG:  statement:") else None
    return body not in ENGINE_STMTS


def is_statement(msg: str) -> bool:
    # `LOG:  statement:` (simple protocol); the extended protocol logs the same statement as `LOG:  execute <name>:`
    return msg.startswith("LOG:  statement:") or bool(re.match(r"^LOG:  execute [^:]*:", msg))


def shared_server_error(e: str) -> bool:
    return e.startswith("57") or e == "55P03" or e.startswith("53") or e == "40P01"


@dataclass
class R8Marks:
    unproven: set = field(default_factory=set)
    touch_all: set = field(default_factory=set)
    refused: list = field(default_factory=list)
    lines: list = field(default_factory=list)


def _attribute(t: float | None, w: dict) -> list[str]:
    files = w["files"]
    if not files:
        return []
    if t is None:
        return [f for f, _, _ in files]  # no time read: every file of the lane (fail safe)
    if t < w["baseline"]:
        return []
    out = []
    for i, (f, start, end) in enumerate(files):
        nxt = files[i + 1][1] if i + 1 < len(files) else None
        if start <= t <= end:
            out.append(f)
        elif t > end and (nxt is None or t < nxt):  # between two files: both; after the last: the last
            out.append(f)
            if nxt is not None:
                out.append(files[i + 1][0])
        elif i == 0 and t < start:  # after the baseline, before the first file
            out.append(f)
    return sorted(set(out))


def _every_lane_unproven(m: R8Marks, ln: LogLine, windows: dict):
    """A line R8 cannot read or join (code review 3, round 5): it may be part of a split error line, so every file of
    every lane at its time is unproven, in both modes."""
    for w in windows.values():
        if ln.t is not None and ln.t > w.get("after", float("inf")):
            continue
        fs = _attribute(ln.t, w)
        m.unproven.update(fs)
        if fs:
            m.lines.append((ln, "unreadable", fs))


def _every_lane(m: R8Marks, ln: LogLine, windows: dict, kind: str):
    """Every file of every lane (or chain) at the line's time touches everything; a line after a window's after-run
    measurement marks nothing there (its lane had finished)."""
    for w in windows.values():
        if ln.t is not None and ln.t > w.get("after", float("inf")):
            continue
        fs = _attribute(ln.t, w)
        m.touch_all.update(fs)
        if fs:
            m.lines.append((ln, kind, fs))


def r8(lines: list[LogLine], run: str, windows: dict, job_db: str, strict: bool = False) -> R8Marks:
    """R8 over a run's log lines. windows: {database: {"baseline": t, "files": [(label, start, end)], "after": t}} of
    the lane (or chain) databases; a file's start is its boundary measurement, its end its `leave`. strict (S6 on,
    amendment A4): the statement-line rules (watched names, continuations, long messages, stray lines) run; the
    refused-line and SQLSTATE rules run in both modes."""
    m = R8Marks()
    for ln in lines:
        if ln.d == STRAY:
            _every_lane_unproven(m, ln, windows)
        if not strict:
            if ln.d == STRAY:
                continue
            if ln.e == "55000" and "not currently accepting connections" in ln.msg and _remote(ln.h):
                m.refused.append(ln)
                continue
            w = windows.get(ln.d)
            if w is not None and shared_server_error(ln.e):
                fs = _attribute(ln.t, w)
                m.unproven.update(fs)
                if fs:
                    m.lines.append((ln, "class", fs))
            continue
        if ln.d == STRAY:
            _every_lane(m, ln, windows, "stray")
            continue
        if ln.e == "55000" and "not currently accepting connections" in ln.msg and _remote(ln.h):
            m.refused.append(ln)
            continue
        # a continuation line may be the tail of another session's statement that the server's stderr pipe split
        # (code review 3, I2): a watched name in the continuation text of any message, of any database or process,
        # marks every lane at that time
        if "\n" in ln.msg and watched(ln.msg.split("\n", 1)[1]):
            _every_lane(m, ln, windows, "continuation")
        w = windows.get(ln.d)
        if w is None:
            continue
        if long_message(ln):
            # it may have been split and interleaved (N3; any message, I2): every file of every lane at that time
            _every_lane(m, ln, windows, "long")
            continue
        if shared_server_error(ln.e):
            fs = _attribute(ln.t, w)
            m.unproven.update(fs)
            if fs:
                m.lines.append((ln, "class", fs))
        elif is_statement(ln.msg) and watched(ln.msg):
            fs = _attribute(ln.t, w)
            m.touch_all.update(fs)
            if fs:
                m.lines.append((ln, "statement", fs))
    return m


def self_test_missing(lines: list[LogLine], run: str, lane1: str, strict: bool = True) -> list[str]:
    probe = f"fenvix_probe_{run}"
    miss = []
    if not any(ln.e in ("28P01", "28000") and "FATAL" in ln.msg and ln.u == probe and _remote(ln.h) for ln in lines):
        miss.append("failed login")
    if strict and not any(ln.d == lane1 and is_statement(ln.msg) and probe in ln.msg and "track_counts" in ln.msg
                          for ln in lines):
        miss.append("statement line")
    if not any(ln.d == lane1 and ln.e == "57014" for ln in lines):
        miss.append("57014 line")
    return miss


class LogSource:
    """R8's discovery (DECLARED in the review, not measured: O2): `docker ps --filter publish=<port> --filter
    ancestor=<image>`, exactly one match; the log is `docker logs --since <lock time> <id>` (the container's stderr)."""

    def __init__(self, docker: str, cid: str):
        self.docker, self.cid = docker, cid

    @classmethod
    def discover(cls, docker: str, svc: Service, addr: Addr) -> tuple["LogSource | None", str]:
        if svc.container_job:
            return None, ("E7: the job runs in a container: the review's discovery needs the job network's name "
                          "(github_network_<...>), which it does not state")
        exe = shutil.which(docker)
        if not exe:
            return None, f"E7: {docker} not found"
        try:
            r = subprocess.run([exe, "ps", "--filter", f"publish={addr.port}", "--filter", f"ancestor={svc.image}", "-q"],
                               capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            return None, f"E7: docker ps failed: {e}"
        if r.returncode != 0:
            return None, f"E7: docker ps failed: {r.stderr.strip()}"
        ids = r.stdout.split()
        if len(ids) != 1:
            return None, f"E7: docker ps found {len(ids)} containers publishing {addr.port} from {svc.image}"
        return cls(exe, ids[0]), ""

    def read(self, since: float) -> str:
        r = subprocess.run([self.docker, "logs", "--since", f"{since:.3f}", self.cid], capture_output=True, text=True,
                           timeout=600)
        if r.returncode != 0:
            raise PgError(f"docker logs failed: {r.stderr.strip()[-300:]}")
        return r.stderr + r.stdout


# ---------------------------------------------------------------------------------------------------------------------
# R1: eligibility

@dataclass
class Elig:
    ok: bool
    reason: str
    admin: Addr | None = None
    job: Addr | None = None
    service: Service | None = None
    log: LogSource | None = None
    runner: str | None = None
    workers: int = 1

    @property
    def service_key(self) -> str | None:
        """R4: the service's footprint key (node/src/parallel.js:690-695): a loopback host by its port, any other
        host as tcp:<host lower-cased>:<port>."""
        if not self.job:
            return None
        h = self.job.host.lower()
        if h in LOOPBACK_HOSTS or h.startswith("127.") or h in ("0.0.0.0", "::"):
            return str(self.job.port)
        return f"tcp:{h}:{self.job.port}"


def eligible(env: dict, runner: str, workers: int, docker: str = "docker") -> Elig:
    """R1, before any lane exists. Any "no" or error: no database lanes (one lane as today)."""
    if runner not in RUNNERS:
        return Elig(False, f"E1: runner {runner} (Vitest, Jest or node:test only)")
    if workers <= 1:
        return Elig(False, f"E1: {workers} lane")
    if not tool("psql"):
        return Elig(False, "E6: psql not on PATH")
    svc, why = read_workflow(env)
    if not svc:
        return Elig(False, why)
    job, why = find_address(env, svc)
    if not job:
        return Elig(False, why)
    admin = job.at("template1")
    try:
        if q(admin, "SELECT rolsuper FROM pg_roles WHERE rolname = current_user") != "t":
            return Elig(False, f"E4: {job.user} is not a superuser")
        v = int(q(admin, "SHOW server_version_num"))
        if not 160000 <= v < 170000:
            return Elig(False, f"E5: server version {v} (16 only)")
        tc = q(admin, "SELECT current_setting('track_counts') || ' ' || (SELECT count(*) FROM pg_db_role_setting, "
                      "unnest(setconfig) c WHERE c ILIKE 'track_counts=%')")
        if tc != "on 0":
            return Elig(False, f"E8: track_counts {tc.split()[0]}, {tc.split()[1]} settings rows name it")
        n9 = q(admin, "SELECT count(*) FROM pg_db_role_setting s, unnest(s.setconfig) c WHERE s.setdatabase IN "
                      f"(0, (SELECT oid FROM pg_database WHERE datname = {lit(job.db)})) AND lower(split_part(c,'=',1)) "
                      "IN ('log_statement','log_min_messages','log_min_error_statement')")
        if n9 != "0":
            return Elig(False, f"E9: {n9} settings rows of the job database or all databases name log_statement or log_min_*")
        lmm = q(admin, "SHOW log_min_messages")
        if lmm not in LOG_MIN_OK:
            return Elig(False, f"E9: server log_min_messages = {lmm}")
        if q(admin, f"SELECT count(*) FROM pg_database WHERE datname = {lit(job.db)} AND datallowconn AND NOT datistemplate") != "1":
            return Elig(False, f"E3: job database {job.db} not found or not connectable")
    except (PgError, ValueError, OSError) as e:
        return Elig(False, f"E4/E5/E8/E9: {e}")
    log, why = LogSource.discover(docker, svc, job)
    if not log:
        return Elig(False, why)
    return Elig(True, "", admin, job, svc, log, runner, workers)


# ---------------------------------------------------------------------------------------------------------------------
# R2.1/R2.5: the database's catalogue row

def dbrow(admin: Addr, name: str, lane: bool = False) -> str:
    cfg = "CASE WHEN s.setrole = 0 THEN array_remove(s.setconfig, 'log_statement=all') ELSE s.setconfig END" if lane \
        else "s.setconfig"
    sql = ("SELECT d.datname, pg_get_userbyid(d.datdba), pg_encoding_to_char(d.encoding), d.datcollate, d.datctype, "
           "d.datlocprovider, d.datallowconn, d.datconnlimit, d.datistemplate, coalesce((SELECT string_agg(x, ',' ORDER BY x) "
           "FROM (SELECT CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END||':'||a.privilege_type||':'||"
           "a.is_grantable AS x FROM aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) a) q), '<none>'), "
           "coalesce(shobj_description(d.oid,'pg_database'),'<no comment>'), coalesce((SELECT string_agg(coalesce(r.rolname,"
           f"'<all roles>')||'='||array_to_string({cfg},','),';' ORDER BY r.rolname) FROM pg_db_role_setting s LEFT JOIN "
           f"pg_roles r ON r.oid=s.setrole WHERE s.setdatabase=d.oid AND cardinality({cfg}) > 0),'<no settings>') "
           f"FROM pg_database d WHERE d.datname = {lit(name)}")
    r = psql(admin, sql)
    if r.returncode != 0:
        raise PgError(r.stderr.strip())
    row = r.stdout.rstrip("\n")
    return ("<db>" + row[len(name):]) if row.startswith(name + "|") else row


def copy_items_sql(job: str, lane: str) -> str:
    """R2.4 (lib.sh copy_db_items): ACL (grant options, revoked owner privileges), comment, every pg_db_role_setting
    row; list settings raw, every other value as a literal."""
    J, L = lit(job), lit(lane)
    lists = ",".join(lit(x) for x in LIST_SETTINGS)
    return (f"SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC, %I;', {L}, pg_get_userbyid(datdba)) FROM pg_database WHERE datname={J} "
            f"UNION ALL SELECT format('GRANT %s ON DATABASE %I TO %s%s;', privilege_type, {L}, CASE WHEN grantee=0 THEN 'PUBLIC' "
            f"ELSE quote_ident(pg_get_userbyid(grantee)) END, CASE WHEN is_grantable THEN ' WITH GRANT OPTION' ELSE '' END) "
            f"FROM pg_database d, aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) WHERE d.datname={J} "
            f"UNION ALL SELECT format('COMMENT ON DATABASE %I IS %L;', {L}, shobj_description(d.oid,'pg_database')) FROM pg_database d "
            f"WHERE d.datname={J} AND shobj_description(d.oid,'pg_database') IS NOT NULL "
            f"UNION ALL SELECT format('ALTER %s SET %I = %s;', CASE WHEN s.setrole=0 THEN format('DATABASE %I', {L}) ELSE "
            f"format('ROLE %I IN DATABASE %I', pg_get_userbyid(s.setrole), {L}) END, split_part(c,'=',1), CASE WHEN "
            f"lower(split_part(c,'=',1)) IN ({lists}) THEN substr(c, strpos(c,'=')+1) ELSE quote_literal(substr(c, strpos(c,'=')+1)) END) "
            f"FROM pg_db_role_setting s, pg_database d, unnest(s.setconfig) c WHERE d.oid=s.setdatabase AND d.datname={J}")


# ---------------------------------------------------------------------------------------------------------------------
# R10: measurement and the rule (dbl/probes/rule.py)

def measure(admin: Addr, db: str) -> str:
    """measure.sql on `db` as one psql session; statement 1 first repeated until ACT 0 or 2 s. Errors stay in the
    text (any line rule.parse does not know is an error: all)."""
    t0 = time.monotonic()
    while True:
        r = psql(admin, ACT_SQL, db)
        if r.returncode != 0 or r.stdout.strip() == "ACT 0" or time.monotonic() - t0 >= 2.0:
            break
    r = psql(admin, None, db, stdin=MEASURE_SQL)
    text = r.stdout
    if r.returncode != 0 or r.stderr.strip():
        text += "".join(f"ERR {x}\n" for x in (r.stderr.strip().splitlines() or [f"exit {r.returncode}"]))
    return text


def parse(t):
    d = {"C": {}, "F": {}, "ERR": []}
    for ln in t.splitlines():
        p = ln.split(" ")
        if p[0] in ("ACT", "RESET", "CAT", "LO"):
            d[p[0]] = " ".join(p[1:])
        elif p[0] == "C" and len(p) == 4:
            d["C"][p[1]] = (int(p[2]), int(p[3]))
        elif p[0] == "F" and len(p) == 3:
            d["F"][p[1]] = p[2]
        else:
            d["ERR"].append(ln)
    return d


def touched(bt, at):
    if bt is None or at is None:
        return {ALL}, {ALL}
    b, a = parse(bt), parse(at)
    if a["ERR"] or b["ERR"] or a.get("ACT") != "0" or a.get("RESET") != b.get("RESET") or a.get("CAT") != b.get("CAT") \
       or a.get("LO") != b.get("LO") or any(a["C"].get(k, (0, 0))[i] < v[i] for k, v in b["C"].items() for i in (0, 1)) \
       or "CAT" not in a or "LO" not in a:
        return {ALL}, {ALL}
    r = {k for k, v in a["C"].items() if v[0] > b["C"].get(k, (0, 0))[0]}
    w = {k for k, v in a["C"].items() if v[1] > b["C"].get(k, (0, 0))[1]} | {k for k in a["F"] if a["F"][k] != b["F"].get(k)}
    return r, w


def widen(lanes, win, pre=None):
    out = {}
    for k, files in enumerate(lanes):
        prev = (pre or {}).get(k, (set(), set()))
        for f in files:
            out[f] = (win[f][0] | prev[0], win[f][1] | prev[1])
            prev = win[f]
    return out


def lane_rw(lanes, meas):
    """meas[k] = [baseline, m(f1), ..., m(fn), after-run]: window k of a lane runs from its k-th measurement to the
    next; a file's r/w is the union of the window before its measurement and the window after it (R10 Windows)."""
    win, pre = {}, {}
    for k, files in enumerate(lanes):
        ms = meas.get(k) or []
        if len(ms) != len(files) + 2:
            for f in files:
                win[f] = ({ALL}, {ALL})
            pre[k] = ({ALL}, {ALL})
            continue
        pre[k] = touched(ms[0], ms[1]) if files else (set(), set())
        for i, f in enumerate(files):
            win[f] = touched(ms[i + 1], ms[i + 2])
    return widen(lanes, win, pre)


def meet(x, y):
    return bool(x & y) or (ALL in x and bool(y)) or (ALL in y and bool(x))


def prove(order, lane, rw, unproven=()):
    proven, wr = {}, {}
    for i, g in enumerate(order):
        t = rw[g][0] | rw[g][1]
        proven[g] = g not in unproven and all(lane[f] == lane[g] and proven[f] for f in order[:i] if meet(wr[f], t))
        wr[g] = rw[g][1] if proven[g] else {ALL}
    return proven, wr


def chains(order, rw, wr, proven):
    out = []
    for g in order:
        if proven[g]:
            continue
        i = order.index(g)
        need = rw[g][0] | rw[g][1]
        c = [g]
        for f in reversed(order[:i]):
            if meet(wr[f], need):
                c.insert(0, f)
                need |= rw[f][0] | rw[f][1] | wr[f]
        out.append(c)
    merged = []
    for c in out:
        hit = [m for m in merged if set(m) & set(c)]
        u = set(c).union(*map(set, hit)) if hit else set(c)
        merged = [m for m in merged if m not in hit] + [sorted(u, key=order.index)]
    return merged


def recheck(order, chain, rw_re, wr_lane):
    for g in chain:
        t = rw_re[g][0] | rw_re[g][1]
        for f in order[:order.index(g)]:
            w = rw_re[f][1] if f in chain else wr_lane[f]
            if f not in chain and meet(w, t):
                return False, f"{g} touches what {f} wrote outside the chain"
    return True, "ok"


# ---------------------------------------------------------------------------------------------------------------------
# R2.6 / R5 / R9: the cluster snapshot (p9_undo.sh SNAP, compared by name: oids are outside equality, S3)

def _not_ours(run: str, col: str) -> str:
    return f"{col} NOT LIKE 'fenvix\\_lane\\_{run}\\_%' AND {col} NOT LIKE 'fenvix\\_chain\\_{run}\\_%'"


def cluster_state(admin: Addr, run: str) -> dict:
    dbs = f"SELECT oid FROM pg_database WHERE NOT ({_not_ours(run, 'datname')})"
    sql = ("SELECT json_build_object("
           "'roles', (SELECT coalesce(json_agg(json_build_object('name', rolname, 'attrs', ARRAY[rolsuper, rolinherit, "
           "rolcreaterole, rolcreatedb, rolcanlogin, rolreplication, rolbypassrls], 'limit', rolconnlimit, 'password', "
           "rolpassword, 'valid', rolvaliduntil::text)), '[]') FROM pg_authid), "
           "'members', (SELECT coalesce(json_agg(json_build_object('role', roleid::regrole::text, 'member', member::regrole::text, "
           "'grantor', grantor::regrole::text, 'opts', ARRAY[admin_option, inherit_option, set_option])), '[]') FROM pg_auth_members), "
           "'databases', (SELECT coalesce(json_agg(json_build_object('name', datname, 'owner', datdba::regrole::text, 'allowconn', "
           "datallowconn, 'limit', datconnlimit, 'template', datistemplate, 'acl', (SELECT string_agg(x::text, ',' ORDER BY x::text) FROM "
           "unnest(datacl) x), 'grants', (SELECT coalesce(json_agg("
           "json_build_array(CASE WHEN a.grantee = 0 THEN NULL ELSE a.grantee::regrole::text END, a.privilege_type, a.is_grantable, "
           "a.grantor::regrole::text)), '[]') FROM aclexplode(d.datacl) a))), '[]') FROM pg_database d "
           f"WHERE {_not_ours(run, 'datname')}), "
           "'settings', (SELECT coalesce(json_agg(json_build_object('db', (SELECT datname FROM pg_database WHERE oid = setdatabase), "
           "'role', CASE WHEN setrole = 0 THEN NULL ELSE setrole::regrole::text END, 'config', setconfig)), '[]') FROM pg_db_role_setting "
           f"WHERE setdatabase NOT IN ({dbs})), "
           "'comments', (SELECT coalesce(json_agg(json_build_object('class', classoid::regclass::text, 'name', coalesce((SELECT rolname "
           "FROM pg_authid WHERE oid = objoid AND classoid = 'pg_authid'::regclass), (SELECT datname FROM pg_database WHERE oid = objoid "
           "AND classoid = 'pg_database'::regclass), (SELECT spcname FROM pg_tablespace WHERE oid = objoid AND classoid = "
           "'pg_tablespace'::regclass), objoid::text), 'text', description)), '[]') FROM pg_shdescription "
           f"WHERE objoid NOT IN ({dbs})), "
           "'tablespaces', (SELECT coalesce(json_agg(spcname), '[]') FROM pg_tablespace), "
           "'parameter_acl', (SELECT coalesce(json_agg(json_build_array(parname, paracl::text)), '[]') FROM pg_parameter_acl), "
           "'autoconf', (SELECT coalesce(json_agg(json_build_array(name, setting, applied)), '[]') FROM pg_file_settings "
           "WHERE sourcefile LIKE '%postgresql.auto.conf'), "
           "'running', (SELECT coalesce(json_agg(json_build_array(name, setting)), '[]') FROM pg_settings WHERE source NOT IN "
           "('default','override','client','session')), "
           "'slots', (SELECT coalesce(json_agg(slot_name), '[]') FROM pg_replication_slots))")
    return qj(admin, sql)


def snap_lines(s: dict) -> list[str]:
    out = []
    for r in s["roles"]:
        pw = ("verifier:" + hashlib.sha256(r["password"].encode()).hexdigest()[:12]) if r["password"] else "<none>"
        out.append(f"role {r['name']} {r['attrs']} {r['limit']} {pw} {r['valid'] or '<none>'}")
    for m in s["members"]:
        out.append(f"member {m['role']} {m['member']} grantor={m['grantor']} {m['opts']}")
    for d in s["databases"]:
        out.append(f"database {d['name']} {d['owner']} {d['allowconn']} {d['limit']} {d['template']} {d['acl'] or '<null>'}")
    for x in s["settings"]:
        out.append(f"setting db={x['db'] or '<all>'} role={x['role'] or '<all>'} {','.join(x['config'] or [])}")
    for c in s["comments"]:
        out.append(f"shcomment {c['class']} {c['name']} {c['text']}")
    out += [f"tablespace {t}" for t in s["tablespaces"]]
    out += [f"parameter_acl {a} {b}" for a, b in s["parameter_acl"]]
    out += [f"autoconf {n}={v if v is not None else '<reset>'} applied={a}" for n, v, a in s["autoconf"]]
    out += [f"running {n}={v}" for n, v in s["running"]]
    out += [f"slot {x}" for x in s["slots"]]
    return sorted(out)


def _dump_digest(admin: Addr, name: str) -> str:
    """A database's digest: its catalogue row + hash of its plain dump (p11_restore.sh digest)."""
    r = subprocess.run([tool("pg_dump") or "pg_dump", *conn_args(admin, name), "--create"], capture_output=True,
                       env=client_env(admin))
    if r.returncode != 0:
        raise PgError(f"pg_dump {name}: {r.stderr.decode(errors='replace').strip()}")
    keep = [ln for ln in r.stdout.split(b"\n") if not re.match(rb"^(-- Dumped|\\restrict|\\unrestrict)", ln)]
    return dbrow(admin, name) + " " + hashlib.sha256(b"\n".join(keep)).hexdigest()[:16]


# ---------------------------------------------------------------------------------------------------------------------
# R2: prepare, and the run's state until R7

class Prepared:
    def __init__(self, e: Elig, run: str, n: int, strict: bool = False):
        self.e, self.admin, self.run, self.n = e, e.admin, run, n
        self.strict = strict  # S6 on (amendment A4): log_statement = 'all' on the lane and chain databases
        self.job = e.job.db
        self.lane_dbs: list[str] = []
        self.created: list[str] = []  # the databases this run created (R7 drops these only)
        self.attempted: list[str] = []  # a CREATE DATABASE sent for a name that did not exist then (N4)
        self.chain_dbs: list[str] = []
        self.locked: list[str] = []
        self.templated = False
        self.prefix_set = False
        self.prefix_auto: str | None = None   # the customer's postgresql.auto.conf value (None: none)
        self.prefix_before: str | None = None  # the customer's running value
        self.before: str | None = None
        self.s0: dict | None = None
        self.t0: str | None = None
        self.lock_time = 0.0
        self.dumps = Path(tempfile.mkdtemp(prefix=f"fenvix-dblanes-{run}-"))
        os.chmod(self.dumps, 0o700)
        self.digests: dict[str, str] = {}
        self.connectable: list[str] = []
        self.baselines: dict[str, tuple[str, float]] = {}
        self.done = False
        self.old_signals: dict = {}

    # -- names
    def lane_name(self, k: int) -> str:
        return f"fenvix_lane_{self.run}_{k}"

    def chain_name(self, k: int) -> str:
        return f"fenvix_chain_{self.run}_{k}"

    def x(self, sql: str, db: str = "template1") -> str:
        return q(self.admin, sql, db)

    def read_log(self) -> str:
        return self.e.log.read(self.lock_time)

    def read_log_complete(self, dbs: list[str], deadline: float = END_WAIT) -> str:
        """R8's read after a run (code review 1, I5): one end-of-run statement per database, then the log is read
        until each one's line is in it. A read without them is incomplete: PgError (the run goes to R6)."""
        mark = END_MARK.format(run=self.run)
        for db in dbs:  # a LOG line: in the log whether or not log_statement is set (S6 off or on, A4)
            q(self.admin, f"DO $$ BEGIN RAISE LOG '{mark}'; END $$", db)
        t0 = time.monotonic()
        while True:
            text = self.read_log()
            seen = {ln.d for ln in parse_log(text) if ln.msg.startswith(f"LOG:  {mark}")}
            missing = [db for db in dbs if db not in seen]
            if not missing:
                return text
            if time.monotonic() - t0 > deadline:
                raise PgError(f"R8: the server log lacks the end-of-run line of {', '.join(missing)} after {deadline:g} s")
            time.sleep(0.5)

    def _copy(self, name: str):
        """R2.3-5 for one copy: CREATE DATABASE ... TEMPLATE <job> OWNER <owner>, the items, the row check, then S6."""
        owner = self.x(f"SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = {lit(self.job)}")
        if self.x(f"SELECT count(*) FROM pg_database WHERE datname = {lit(name)}") == "0":
            self.attempted.append(name)
        self.x(f"CREATE DATABASE {ident(name)} TEMPLATE {ident(self.job)} OWNER {ident(owner)}")
        self.created.append(name)
        stmts = self.x(copy_items_sql(self.job, name))
        if stmts.strip():
            script(self.admin, stmts, "template1")
        got = dbrow(self.admin, name)
        if got != self.before:
            raise PgError(f"R2.5: {name} differs from the job database: {got} != {self.before}")
        if self.strict:
            self.x(f"ALTER DATABASE {ident(name)} SET log_statement = 'all'")
        if dbrow(self.admin, name, lane=True) != self.before:
            raise PgError(f"R2.5: {name} differs from the job database after S6's setting")

    def make_chains(self, k: int) -> list[str]:
        """R11: fresh copies of the untouched job database (R2.3-5), each with its R2.7 baseline."""
        for i in range(1, k + 1):
            name = self.chain_name(i)
            self.chain_dbs.append(name)
            self._copy(name)
        for name in self.chain_dbs:
            self.baselines[name] = (measure(self.admin, name), time.time())
        return list(self.chain_dbs)

    def _prefix_value(self) -> str:
        return self.x("SHOW log_line_prefix")

    def _wait_prefix(self, want: str) -> bool:
        # the reload is asynchronous: a new session reads the value once the postmaster has reloaded
        t0 = time.monotonic()
        while time.monotonic() - t0 < 5.0:
            if self._prefix_value() == want:
                return True
            time.sleep(0.05)
        return False

    def cleanup(self) -> list[str]:
        """R7. Always (error or catchable signal). Returns engine faults (printed; they never change the result)."""
        faults: list[str] = []

        def do(sql, db="template1"):
            try:
                q(self.admin, sql, db)
            except (PgError, OSError) as e:
                faults.append(str(e))
        try:
            present = set(q(self.admin, "SELECT datname FROM pg_database").split("\n"))
        except (PgError, OSError) as e:
            faults.append(f"R7: cannot list databases: {e}")
            present = set(self.created)
        # also a copy whose CREATE DATABASE was under way when R2 stopped (a signal: the server may finish the copy;
        # code review 2, N4). Only a name that did not exist before that CREATE: never a database this run did not make
        for name in list(dict.fromkeys([x for x in self.created + self.attempted if x in present])):
            do(f"ALTER DATABASE {ident(name)} IS_TEMPLATE false")
            do(f"DROP DATABASE IF EXISTS {ident(name)} WITH (FORCE)")
        if self.templated:
            do(f"ALTER DATABASE {ident(self.job)} IS_TEMPLATE false")
        for name in self.locked:
            do(f"ALTER DATABASE {ident(name)} ALLOW_CONNECTIONS true")
        if self.prefix_set:
            do("ALTER SYSTEM RESET log_line_prefix" if self.prefix_auto is None
               else f"ALTER SYSTEM SET log_line_prefix = {lit(self.prefix_auto)}")
            do("SELECT pg_reload_conf()")
            if self.prefix_before is not None and not self._wait_prefix(self.prefix_before):
                faults.append(f"R7: log_line_prefix is not the customer's {self.prefix_before!r} after the reset")
        if self.before is not None:
            try:
                after = dbrow(self.admin, self.job)
                if after != self.before:
                    faults.append(f"R7: the job database's row differs after clean-up: {after} != {self.before}")
            except (PgError, OSError) as e:
                faults.append(f"R7: {e}")
        shutil.rmtree(self.dumps, ignore_errors=True)
        self.done = True
        for sig, h in self.old_signals.items():
            try:
                signal.signal(sig, h if h is not None else signal.SIG_DFL)
            except ValueError:
                pass
        self.old_signals = {}
        return faults


def prepare(e: Elig, n: int, run: str, strict: bool = False) -> Prepared:
    """R2, in order; any error or difference: R7, one lane (NotPrepared)."""
    if not re.fullmatch(r"[a-z0-9]{1,20}", run):
        raise NotPrepared(f"run id {run!r} is not [a-z0-9]{{1,20}}")
    p = Prepared(e, run, n, strict)
    on_signals(p)
    try:
        a = p.admin
        # R2.1
        p.before = dbrow(a, p.job)
        # R2.6's start dumps, taken before the lock: a locked database refuses every session, pg_dump's too (P3a)
        p.connectable = [x for x in p.x("SELECT datname FROM pg_database WHERE datallowconn ORDER BY 1").split() if x != p.job]
        r = subprocess.run([tool("pg_dumpall") or "pg_dumpall", "-h", a.host, "-p", str(a.port), "-U", a.user, "-l",
                            "template1", "--roles-only", "-f", str(p.dumps / "roles.sql")], capture_output=True, text=True,
                           env=client_env(a))
        if r.returncode != 0:
            raise PgError(f"pg_dumpall --roles-only: {r.stderr.strip()}")
        for db in p.connectable:
            f = p.dumps / f"{hashlib.sha256(db.encode()).hexdigest()[:16]}.dump"
            r = subprocess.run([tool("pg_dump") or "pg_dump", *conn_args(a, db), "-Fc", "--create", "-f", str(f)],
                               capture_output=True, text=True, env=client_env(a))
            if r.returncode != 0:
                raise PgError(f"pg_dump {db}: {r.stderr.strip()}")
            p.digests[db] = _dump_digest(a, db)
        # R2.2: the lock
        p.lock_time = time.time()
        for db in p.x("SELECT datname FROM pg_database WHERE datallowconn AND datname <> 'template1' ORDER BY 1").split():
            p.locked.append(db)
            p.x(f"ALTER DATABASE {ident(db)} ALLOW_CONNECTIONS false")
        p.templated = True
        p.x(f"ALTER DATABASE {ident(p.job)} IS_TEMPLATE true")
        # R8: the prefix (the customer's value kept)
        p.prefix_before = p._prefix_value()
        auto = p.x("SELECT coalesce(json_agg(setting), '[]') FROM pg_file_settings WHERE name = 'log_line_prefix' AND "
                   "sourcefile LIKE '%postgresql.auto.conf'")
        vals = json.loads(auto)
        p.prefix_auto = vals[-1] if vals else None
        p.prefix_set = True
        p.x(f"ALTER SYSTEM SET log_line_prefix = {lit(PREFIX)}")
        p.x("SELECT pg_reload_conf()")
        if not p._wait_prefix(PREFIX):
            raise PgError("R8: the server did not take the engine's log_line_prefix after reload")
        # R2.3-5
        for k in range(1, n + 1):
            name = p.lane_name(k)
            p.lane_dbs.append(name)
            p._copy(name)
        # R8 self-test (E7), after R2.5 and before R2.7
        _self_test(p)
        # R2.6
        p.s0 = cluster_state(a, run)
        p.t0 = p.x("SELECT pg_postmaster_start_time()")
        # R2.7
        for name in p.lane_dbs:
            p.baselines[name] = (measure(a, name), time.time())
        return p
    except Exception as ex:  # noqa: BLE001  no error type leaves R2 without R7 (code review 2, N1)
        faults = p.cleanup()
        raise NotPrepared(redact(str(ex)) + ("; clean-up faults: " + "; ".join(faults) if faults else ""))


def _self_test(p: Prepared):
    a, probe, lane1 = p.admin, f"fenvix_probe_{p.run}", p.lane_dbs[0]
    r = psql(Addr(a.host, a.port, probe, "fenvix-probe", "template1"), "SELECT 1")
    if r.returncode == 0:
        raise PgError(f"E7 self-test: the login as {probe} succeeded")
    if p.strict:
        q(a, f"SELECT 1 /* {probe} track_counts */", lane1)
    r = psql(a, None, lane1, stdin="SET statement_timeout = '10ms';\nSELECT pg_sleep(1);\n")
    if "57014" not in r.stderr and "statement timeout" not in r.stderr:
        raise PgError(f"E7 self-test: no statement timeout on {lane1}: {r.stderr.strip()}")
    missing = self_test_missing(parse_log(p.read_log()), p.run, lane1, p.strict)
    if missing:
        raise PgError(f"E7 self-test: the server log ({p.e.log.cid}) lacks the {', '.join(missing)}")


def on_signals(p: Prepared):
    """R7 on a catchable signal: clean up, then exit as the signal would. Installed by prepare as soon as the run's
    state exists (code review 1, I1); cleanup puts the previous handlers back (M4)."""
    def handler(sig, _frame):
        if not p.done:
            for f in p.cleanup():
                sys.stderr.write(f"fenvix-run: database lanes: ENGINE FAULT {f}\n")
        sys.exit(128 + sig)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        try:
            p.old_signals[s] = signal.signal(s, handler)
        except ValueError:  # not the main thread: no handler can be installed (the caller's own handling stands)
            pass


# ---------------------------------------------------------------------------------------------------------------------
# R5 (the cluster part) and R9

@dataclass
class Check:
    ok: bool
    cluster_changed: bool = False
    template1_changed: bool = False
    restarted: bool = False
    why: str = ""


def run_checks(p: Prepared) -> Check:
    """R5's cluster checks: S1 == S0, template1 equals its start digest, no restart (T0)."""
    c = Check(True)
    try:
        if p.x("SELECT pg_postmaster_start_time()") != p.t0:
            c.restarted = True
        if snap_lines(cluster_state(p.admin, p.run)) != snap_lines(p.s0):
            c.cluster_changed = True
        if _dump_digest(p.admin, "template1") != p.digests.get("template1"):
            c.template1_changed = True
    except (PgError, OSError) as e:
        c.cluster_changed = True
        c.why = f"cluster check failed: {e}"
    c.ok = not (c.restarted or c.cluster_changed or c.template1_changed)
    if not c.ok and not c.why:
        c.why = ", ".join(w for w, on in (("the server restarted (T0)", c.restarted),
                                          ("cluster state changed (S1 != S0)", c.cluster_changed),
                                          ("template1 changed", c.template1_changed)) if on)
    return c


@dataclass
class R9Result:
    equal: bool
    why: str = ""
    statements: list = field(default_factory=list)


def _role_stmts(roles_sql: str, role: str) -> list[str]:
    """Every roles.sql statement naming `role` (p11_restore.sh), CREATE first."""
    qn = role if re.fullmatch(r"[a-z_][a-z0-9_$]*", role) else ident(role)
    pat = re.compile(rf"(ROLE {re.escape(qn)}( |;))|(TO {re.escape(qn)}( |;))|(ON ROLE {re.escape(qn)} )|(GRANT {re.escape(qn)} TO )")
    out = [ln for ln in roles_sql.splitlines() if pat.search(ln)]
    return sorted(out, key=lambda s: 0 if s.startswith("CREATE ROLE") else 1)


def undo_restore(p: Prepared) -> R9Result:
    """R9: exact undo from the S0/S1 difference, restore to equivalent from the start dumps; then S2 == S0 by name and
    digests equal, else S3. A restart: S3."""
    a = p.admin
    done, fails = [], []

    def do(sql, db="template1"):
        try:
            q(a, sql, db)
            done.append(redact(sql))
        except (PgError, OSError) as e:
            fails.append(f"{redact(sql)[:100]}: {redact(str(e))}")

    restarted = False
    try:
        restarted = p.x("SELECT pg_postmaster_start_time()") != p.t0
    except (PgError, OSError) as e:
        fails.append(str(e))
    for name in p.created:
        do(f"DROP DATABASE IF EXISTS {ident(name)} WITH (FORCE)")
    s0, s1 = p.s0, cluster_state(a, p.run)
    roles_sql = (p.dumps / "roles.sql").read_text()
    R0 = {r["name"]: r for r in s0["roles"]}
    R1 = {r["name"]: r for r in s1["roles"]}
    flags = ("SUPERUSER", "INHERIT", "CREATEROLE", "CREATEDB", "LOGIN", "REPLICATION", "BYPASSRLS")
    for n in R1.keys() - R0.keys():
        do(f"DROP ROLE {ident(n)}")
    for n in R0.keys() - R1.keys():
        for s in _role_stmts(roles_sql, n):
            do(s)
    s1 = cluster_state(a, p.run)
    R1 = {r["name"]: r for r in s1["roles"]}
    for n in R0.keys() & R1.keys():
        r0, r1 = R0[n], R1[n]
        if (r0["attrs"], r0["limit"], r0["password"]) != (r1["attrs"], r1["limit"], r1["password"]):
            opts = " ".join(("" if on else "NO") + f for f, on in zip(flags, r0["attrs"]))
            do(f"ALTER ROLE {ident(n)} WITH {opts} CONNECTION LIMIT {r0['limit']} PASSWORD {lit(r0['password'])}")
        if r0["valid"] != r1["valid"]:
            do(f"UPDATE pg_authid SET rolvaliduntil = NULL WHERE rolname = {lit(n)}" if r0["valid"] is None
               else f"ALTER ROLE {ident(n)} VALID UNTIL {lit(r0['valid'])}")
    key = lambda m: (m["role"], m["member"], m["grantor"])  # noqa: E731
    M0 = {key(m): m for m in s0["members"]}
    M1 = {key(m): m for m in s1["members"]}
    for k in M1.keys() - M0.keys() | {k for k in M0.keys() & M1.keys() if M0[k]["opts"] != M1[k]["opts"]}:
        do(f"REVOKE {ident(k[0])} FROM {ident(k[1])} GRANTED BY {ident(k[2])}")
    for k in M0.keys() - M1.keys() | {k for k in M0.keys() & M1.keys() if M0[k]["opts"] != M1[k]["opts"]}:
        o = M0[k]["opts"]
        do(f"GRANT {ident(k[0])} TO {ident(k[1])} WITH ADMIN {str(o[0]).upper()}, INHERIT {str(o[1]).upper()}, "
           f"SET {str(o[2]).upper()} GRANTED BY {ident(k[2])}")
    D0 = {d["name"]: d for d in s0["databases"]}
    D1 = {d["name"]: d for d in s1["databases"]}
    restored = []
    for n in D1.keys() - D0.keys():
        do(f"ALTER DATABASE {ident(n)} IS_TEMPLATE false")
        do(f"DROP DATABASE {ident(n)} WITH (FORCE)")
    for n in D0.keys() - D1.keys():
        f = p.dumps / f"{hashlib.sha256(n.encode()).hexdigest()[:16]}.dump"
        if not f.exists():
            fails.append(f"database {n} was dropped and has no start dump")
            continue
        r = subprocess.run([tool("pg_restore") or "pg_restore", *conn_args(a, "template1"), "--create", str(f)],
                           capture_output=True, text=True, env=client_env(a))
        if r.returncode != 0:
            fails.append(f"pg_restore {n}: {r.stderr.strip()[-300:]}")
        restored.append(n)
    for n in D0.keys() & D1.keys() | set(restored):
        d0 = D0[n]
        try:
            d1 = {d["name"]: d for d in cluster_state(a, p.run)["databases"]}.get(n)
        except PgError:
            d1 = None
        if d1 is None:
            continue
        if d0["owner"] != d1["owner"]:
            do(f"ALTER DATABASE {ident(n)} OWNER TO {ident(d0['owner'])}")
        if d0["acl"] != d1["acl"]:
            if d0["acl"] is None:
                do(f"UPDATE pg_database SET datacl = NULL WHERE datname = {lit(n)}")
            else:
                grantees = {g[0] for g in d1["grants"]} | {g[0] for g in d0["grants"]}
                do(f"REVOKE ALL ON DATABASE {ident(n)} FROM " + ", ".join("PUBLIC" if g is None else ident(g) for g in sorted(grantees, key=str)))
                for g, priv, opt, grantor in d0["grants"]:
                    do(f"GRANT {priv} ON DATABASE {ident(n)} TO {'PUBLIC' if g is None else ident(g)}"
                       f"{' WITH GRANT OPTION' if opt else ''} GRANTED BY {ident(grantor)}")
        if (d0["limit"], d0["template"], d0["allowconn"]) != (d1["limit"], d1["template"], d1["allowconn"]):
            do(f"ALTER DATABASE {ident(n)} WITH CONNECTION LIMIT {d0['limit']} IS_TEMPLATE {str(d0['template']).lower()} "
               f"ALLOW_CONNECTIONS {str(d0['allowconn']).lower()}")
    skey = lambda x: (x["db"], x["role"])  # noqa: E731
    S0 = {skey(x): x["config"] for x in s0["settings"]}
    S1 = {skey(x): x["config"] for x in cluster_state(a, p.run)["settings"]}
    for k in S0.keys() | S1.keys():
        if S0.get(k) == S1.get(k):
            continue
        db, role = k
        target = (f"ROLE {ident(role)}" + (f" IN DATABASE {ident(db)}" if db else "")) if role else f"DATABASE {ident(db)}"
        do(f"ALTER {target} RESET ALL")
        for c in S0.get(k) or []:
            name, _, val = c.partition("=")
            do(f"ALTER {target} SET {ident(name)} = " + (val if name.lower() in LIST_SETTINGS else lit(val)))
    C0 = {(c["class"], c["name"]): c["text"] for c in s0["comments"]}
    C1 = {(c["class"], c["name"]): c["text"] for c in cluster_state(a, p.run)["comments"]}
    kinds = {"pg_authid": "ROLE", "pg_database": "DATABASE", "pg_tablespace": "TABLESPACE"}
    for k in C0.keys() | C1.keys():
        if C0.get(k) != C1.get(k) and k[0] in kinds:
            do(f"COMMENT ON {kinds[k[0]]} {ident(k[1])} IS {lit(C0.get(k))}")
    for t in set(s1["tablespaces"]) - set(s0["tablespaces"]):
        do(f"DROP TABLESPACE {ident(t)}")
    A0 = {n: v for n, v, _ in s0["autoconf"]}
    A1 = {n: v for n, v, _ in s1["autoconf"]}
    for n in A1.keys() - A0.keys():
        do(f"ALTER SYSTEM RESET {ident(n)}")
    for n in A0:
        if A1.get(n) != A0[n]:
            do(f"ALTER SYSTEM SET {ident(n)} = " + (A0[n] if n.lower() in LIST_SETTINGS else lit(A0[n])))
    do("SELECT pg_reload_conf()")
    for sl in set(s1["slots"]) - set(s0["slots"]):
        do(f"SELECT pg_drop_replication_slot({lit(sl)})")
    # template1 to its start digest (restore to equivalent: IS_TEMPLATE false, drop, restore, IS_TEMPLATE true)
    try:
        t1 = _dump_digest(a, "template1")
    except PgError as e:
        t1 = None
        fails.append(str(e))
    if t1 != p.digests.get("template1"):
        work = f"fenvix_lane_{p.run}_r9"
        f = p.dumps / f"{hashlib.sha256(b'template1').hexdigest()[:16]}.dump"
        do(f"CREATE DATABASE {ident(work)} TEMPLATE template0")
        p.created.append(work)
        do("ALTER DATABASE template1 IS_TEMPLATE false", db=work)
        do("DROP DATABASE template1 WITH (FORCE)", db=work)
        r = subprocess.run([tool("pg_restore") or "pg_restore", *conn_args(a, work), "--create", str(f)],
                           capture_output=True, text=True, env=client_env(a))
        if r.returncode != 0:
            fails.append(f"pg_restore template1: {r.stderr.strip()[-300:]}")
        do("ALTER DATABASE template1 IS_TEMPLATE true", db=work)
        do(f"DROP DATABASE {ident(work)} WITH (FORCE)")
    # restored databases: digests, then the lock they had in S0
    for n in restored:
        if D0[n]["allowconn"] is False:
            try:
                q(a, f"ALTER DATABASE {ident(n)} ALLOW_CONNECTIONS true")
                if _dump_digest(a, n) != p.digests.get(n):
                    fails.append(f"database {n} restored but its digest differs")
            except PgError as e:
                fails.append(str(e))
            do(f"ALTER DATABASE {ident(n)} ALLOW_CONNECTIONS false")
        elif _dump_digest(a, n) != p.digests.get(n):
            fails.append(f"database {n} restored but its digest differs")
    s2 = cluster_state(a, p.run)
    diff = sorted(set(snap_lines(s2)) ^ set(snap_lines(s0)))
    try:
        t1 = _dump_digest(a, "template1")
    except PgError:
        t1 = None
    why = []
    if restarted:
        why.append("the server restarted during the run (S3: not proven)")
    if diff:
        why.append("S2 != S0: " + "; ".join(diff[:6]) + (f" (+{len(diff) - 6})" if len(diff) > 6 else ""))
    if t1 != p.digests.get("template1"):
        why.append("template1 differs from its start digest")
    if fails:
        why.append("undo errors: " + "; ".join(fails[:4]))
    if s0["parameter_acl"] != s2["parameter_acl"]:
        why.append("pg_parameter_acl changed (no undo stated)")
    return R9Result(not why, "; ".join(why), done)


# ---------------------------------------------------------------------------------------------------------------------
# The run: R1 -> R2 -> lanes (R3, R4, R10) -> R5/R8/R10/R12 -> R11 chains or R6 -> R7

DET_OWN = re.compile(r"^--det-(trace|compare|order|outcomes|workers|plan|cache|cache-verify|cache-real-clock|cache-receipts|"
                     r"cache-summary|cache-max-age|isolate)(=|$)")


def _cpus() -> int:
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except (AttributeError, OSError):
        return max(1, os.cpu_count() or 1)


def worker_count(v: str) -> int | None:
    """node/src/parallel.js workerCount: N, N% (of the CPUs) or auto."""
    s = str(v).strip()
    if s == "auto":
        return _cpus()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)%", s)
    if m:
        return max(1, int(_cpus() * float(m.group(1)) // 100))
    try:
        n = float(s)
    except ValueError:
        return None
    return int(n) if n >= 1 else None


def lanes_for(runner: str, args: list[str]) -> tuple[int | None, str]:
    """E1: the lane count detjs will use (node/src/parallel.js resolveWorkers, precedence order), read from the
    arguments; None when the arguments do not settle it (the job then keeps one lane as today)."""
    def val(names):
        for i, a in enumerate(args):
            for n in names:
                if a.startswith(n + "="):
                    return a.split("=", 1)[1]
                if a == n and i + 1 < len(args):
                    return args[i + 1]
        return None
    if any(a.startswith("--det-isolate") or a.startswith("--det-plan") for a in args):
        return None, "E1: --det-isolate or --det-plan given"
    w = val(["--det-workers"])
    if w is not None:
        return worker_count(w), "--det-workers"
    if runner == "jest":
        if any(a in ("--runInBand", "-i", "--runInBand=true") for a in args):
            return 1, "--runInBand"
        w = val(["--maxWorkers", "--max-workers", "-w"])
        if w is not None:
            return worker_count(w), "--maxWorkers"
    elif runner == "vitest":
        if any(a in ("--no-file-parallelism", "--fileParallelism=false", "--file-parallelism=false") for a in args):
            return 1, "--no-file-parallelism"
        w = val(["--maxWorkers", "--max-workers"])
        if w is not None:
            return worker_count(w), "--maxWorkers"
        if any(a.startswith("--fileParallelism") or a.startswith("--file-parallelism") for a in args):
            return None, "E1: --fileParallelism without --maxWorkers (Vitest's own default count)"
    elif runner == "node-test":
        w = val(["--test-concurrency"])
        if w is not None:
            return worker_count(w), "--test-concurrency"
    return _cpus(), "this machine's CPUs"


def file_of(nodeid: str) -> str:
    return str(nodeid).split("::", 1)[0].split("@@", 1)[0]


def label_file(label: str) -> str:
    s = str(label)
    return s.split("|", 1)[1] if "|" in s else s


PASSED = ("passed", "skipped", "todo")


def failed_by_label(res: dict, labels: list[str]) -> dict[str, list[str]]:
    """Failed records (any outcome other than passed/skipped/todo) per file label."""
    out: dict[str, list[str]] = {lb: [] for lb in labels}
    by_file: dict[str, list[str]] = {}
    for lb in labels:
        by_file.setdefault(label_file(lb), []).append(lb)
    for nid, o in (res.get("outcomes") or {}).items():
        if o in PASSED:
            continue
        for lb in by_file.get(file_of(nid), []):
            out[lb].append(nid)
    return out


def used_db(d, rwf) -> bool:
    """R10 Proven's "connected to the service": the file's own footprint saw a connection, or its lane database shows
    activity in its window (its measured reads or writes: a connection it did not open itself, such as a child
    process's; code review 1, I6)."""
    return (isinstance(d, dict) and bool(d.get("connect_service"))) or bool(rwf and (rwf[0] or rwf[1]))


def assertion_only(res: dict, label: str, failed: list[str]) -> bool:
    """R10 Proven: every failed record is an assertion failure by error class, from the repro side data (exceptions
    [id][0]; file_error[0]): AssertionError, or a recorded constructor name JestAssertionError (review Q1), that is not a
    promise-rejection wrapper (amendment A3). No recorded exception: not an assertion (fail safe)."""
    exc = res.get("exceptions") or {}
    def ok(e):
        # amendment A3: a promise-rejection wrapper (Jest/Vitest .resolves/.rejects) is not an assertion; e[5] is
        # repro.exceptionOf's wrapper mark ("" when none was recognised; absent: not an assertion, fail safe)
        return isinstance(e, list) and len(e) > 5 and e[5] == "" and \
            (e[0] == "AssertionError" or e[4] == "JestAssertionError")
    fe = (res.get("file_errors") or {}).get(label_file(label))
    if fe is not None and not ok(fe):
        return False
    return all(ok(exc.get(n)) for n in failed)


@dataclass
class Judged:
    kind: str                      # "lanes" (report the lane run), "chains" (R11), "r6"
    cause: str = ""
    r9: bool = False
    s3: bool = False
    proven: dict = field(default_factory=dict)
    rw: dict = field(default_factory=dict)
    wr: dict = field(default_factory=dict)
    chains: list = field(default_factory=list)
    unproven: list = field(default_factory=list)
    order: list = field(default_factory=list)
    marks: R8Marks | None = None


def _db_meta(meta: dict):
    par = meta.get("parallel") if isinstance(meta, dict) else None
    db = par.get("db") if isinstance(par, dict) else None
    plan = par.get("plan") if isinstance(par, dict) else None
    if not isinstance(db, dict) or not isinstance(plan, dict) or not isinstance(plan.get("lanes"), list):
        return None, None, None
    return par, db, plan["lanes"]


def _measurements(p: Prepared, lanes, db, dbs, after):
    meas, windows = {}, {}
    for k, files in enumerate(lanes):
        name = dbs[k] if k < len(dbs) else None
        base = p.baselines.get(name)
        ms = [base[0] if base else None]
        wfiles = []
        for f in files:
            d = (db.get("files") or {}).get(f)
            ok = isinstance(d, dict) and d.get("db") == name and isinstance(d.get("m"), str)
            ms.append(d["m"] if ok else None)
            if ok and isinstance(d.get("at"), (int, float)):
                wfiles.append((f, d["at"] / 1000.0, (d.get("end") or d["at"]) / 1000.0))
            else:
                wfiles.append((f, float("-inf"), float("inf")))  # no window: any line of the lane is its
        ms.append(after.get(name, (None, 0))[0])
        meas[k] = ms
        if name:
            windows[name] = {"baseline": base[1] if base else float("-inf"), "files": wfiles,
                             "after": after.get(name, (None, float("inf")))[1]}
    return meas, windows


def judge(p: Prepared, meta: dict, res: dict, code: int, incomplete: str | None, after: dict, log_text: str) -> Judged:
    """R5 first, then R10 (with R8's marks) and R12 on the lane run."""
    if meta.get("hazard_rerun") is not None:
        return Judged("r6", "a trunk hazard re-run happened (R5)")
    if incomplete:
        return Judged("r6", f"the proof is incomplete ({incomplete}) (R5)")
    chk = run_checks(p)
    if not chk.ok:
        return Judged("r6", f"{chk.why} (R5)", r9=True, s3=chk.restarted)
    lines = parse_log(log_text)
    par, db, lanes = _db_meta(meta)
    if db is None:
        return Judged("r6", "the lane run recorded no database measurements (R10)")
    order = [f for f in (db.get("order") or [])]
    lane = {f: k for k, fs in enumerate(lanes) for f in fs}
    if sorted(order) != sorted(lane) or len(lanes) > len(p.lane_dbs):
        return Judged("r6", "the lane run's files differ from its plan (R10)")
    meas, windows = _measurements(p, lanes, db, p.lane_dbs, after)
    marks = r8(lines, p.run, windows, p.job, p.strict)
    if marks.refused:
        ln = marks.refused[0]
        return Judged("r6", f"a refused connection to the locked database {ln.d} from {ln.h} (R8)", marks=marks)
    rw = lane_rw(lanes, meas)
    for f in marks.touch_all:
        rw[f] = ({ALL}, {ALL})
    failed = failed_by_label(res, order)
    unproven = set(marks.unproven)
    for f in order:
        d = (db.get("files") or {}).get(f)
        if failed[f] and used_db(d, rw.get(f)) and not assertion_only(res, f, failed[f]):
            unproven.add(f)
    proven, wr = prove(order, lane, rw, unproven)
    j = Judged("lanes", proven=proven, rw=rw, wr=wr, order=order, marks=marks,
               unproven=[f for f in order if not proven[f]])
    red_proven = [f for f in order if proven[f] and failed[f]]
    if red_proven:
        # R12 red at once; review amendment A1: the job is red, and the unproven files' chains (R11) still run before
        # the report, so every reported outcome is a proven lane outcome or a chain outcome (C12)
        j.cause = f"a proven file failed ({red_proven[0]}): red at once (R12)"
        if not j.unproven:
            return j
    elif code != 0:
        return Judged("r6", f"lane exit {code} and every failed record belongs to unproven files, or none (R12)",
                      marks=marks, proven=proven, unproven=j.unproven)
    if not j.unproven:
        return j
    if db.get("coverage"):
        return Judged("r6", "coverage on with unproven files (R12)", marks=marks, proven=proven, unproven=j.unproven)
    j.kind = "chains"
    j.chains = chains(order, rw, wr, proven)
    return j


def recheck_chains(p: Prepared, j: Judged, meta: dict, res: dict, code: int, incomplete: str | None, after: dict,
                   log_text: str) -> str | None:
    """R11's re-run held to R5 (S, template1, R8 window, hazards, R12) and R10 (rule.recheck). None: holds."""
    if meta.get("hazard_rerun") is not None:
        return "a trunk hazard re-run happened in the chain run (R5)"
    if incomplete:
        return f"the chain run's proof is incomplete ({incomplete}) (R5)"
    chk = run_checks(p)
    if not chk.ok:
        return f"chain run: {chk.why} (R5)"
    par, db, lanes = _db_meta(meta)
    if db is None:
        return "the chain run recorded no database measurements (R10)"
    lanes = [x for x in lanes if x]
    if [list(x) for x in lanes] != [list(c) for c in j.chains]:
        return f"the chain run's lanes {lanes} differ from the chains {j.chains} (R11)"
    meas, windows = _measurements(p, lanes, db, p.chain_dbs, after)
    marks = r8(parse_log(log_text), p.run, windows, p.job, p.strict)
    if marks.refused:
        return "a refused connection during the chain run (R8)"
    if marks.unproven or marks.touch_all:
        return f"R8 marked chain files ({', '.join(sorted(marks.unproven | marks.touch_all))}) (R8: in a chain re-run, R6)"
    rw_re = lane_rw(lanes, meas)
    for c in j.chains:
        ok, why = recheck(j.order, c, rw_re, j.wr)
        if not ok:
            return f"chain {','.join(c)}: {why} (R11)"
    targets = set(j.unproven)
    failed = failed_by_label(res, [f for c in j.chains for f in c])
    # R10 Proven on the chain run (held to R10 and R12): a failed record of a file that connected to the service and
    # is not an assertion failure is not shown to be the serial outcome (T19: two chains creating one role)
    for f in sorted(targets):
        d = (db.get("files") or {}).get(f)
        if failed[f] and used_db(d, rw_re.get(f)) and not assertion_only(res, f, failed[f]):
            return f"chain target {f} failed without an assertion failure (R10, R12)"
    if code != 0 and not any(failed[f] for f in targets):
        return f"chain run exit {code} without a failed record of a chain target (R12)"
    if code == 2:
        return "chain run exit 2 (R12)"
    return None


def write_config(path: Path, p: Prepared, dbs: list[str], env: dict) -> None:
    cfg = {"version": 1, "run": p.run, "service_key": p.e.service_key, "psql": tool("psql"),
           "admin": {"host": p.admin.host, "port": p.admin.port, "user": p.admin.user, "password": p.admin.password},
           "lanes": [{"db": d, "env": lane_env(env, p.job, d)} for d in dbs],
           "act_sql": ACT_SQL, "measure_sql": MEASURE_SQL}
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(cfg, fh)


def run_node(*, env: dict, runner: str, args: list[str], runner_args: list[str], project: Path, out: Path,
             outputs: tuple[Path, Path], run_detjs, read_lane, proof_of, merge, log, docker: str = "docker",
             rerun_argv=None):
    """The database-lane run of one `fenvix-run node` job. Returns (code, info), or (None, info) when the job keeps
    trunk behaviour (not eligible, or R2 failed and was cleaned up). run_detjs(args, env) -> code; read_lane(outcomes,
    trace) -> (meta, res, footer); proof_of(meta, footer, res) -> incomplete field or None; merge(...) -> error or None;
    rerun_argv(args, files, extra) -> the chain run's detjs arguments (trunk's one-lane re-run builder)."""
    import secrets
    info: dict = {"used": False}
    strict = env.get("FENVIX_DB_STRICT") == "1"  # S6 on (amendment A4): fenvix-run node --db-strict sets it
    n, why_n = lanes_for(runner, runner_args)
    if not n or n <= 1:
        info["reason"] = why_n if not n else f"E1: {n} lane ({why_n})"
        return None, info
    try:
        e = eligible(env, runner, n, docker=docker)
    except Exception as x:  # noqa: BLE001  R1 never crashes a job: trunk behaviour (code review 1, B3)
        e = Elig(False, f"R1: eligibility check failed: {type(x).__name__}: {x}")
    if not e.ok:
        info["reason"] = e.reason
        try:
            svc, _ = read_workflow(env)
            if svc is not None and svc.container_job:
                info["declared_limits"] = [A2_LIMIT]
        except Exception:  # noqa: BLE001
            pass
        if not e.reason.startswith("E2: GITHUB_") and not e.reason.startswith("E1"):
            log(f"database lanes: not used ({e.reason}); the job runs as today")
        return None, info
    run_id = secrets.token_hex(5)
    t0 = time.monotonic()
    try:
        p = prepare(e, n, run_id, strict)
    except NotPrepared as x:
        info["reason"] = f"R2: {x}"
        log(f"database lanes: not prepared ({x}); the job runs as today")
        return None, info
    log(f"database lanes: {n} copies of {e.job.db} (run {run_id}) in {time.monotonic() - t0:.2f} s")
    info["declared_limits"] = declared_limits(strict)
    info["strict"] = strict
    info.update({"used": True, "run": run_id, "lanes": n, "job_database": e.job.db, "service_key": e.service_key,
                 "prepare_seconds": round(time.monotonic() - t0, 3)})
    outcomes_p, trace_p = outputs
    s3 = None
    judged: Judged | None = None
    cfgdir: Path | None = None
    try:
        try:
            # inside the block whose `finally` is R7: a failure here (a full disk) is R6, never a locked job database
            # left to the trunk run (code review 2, N1)
            work = out / "dblanes"
            work.mkdir(parents=True, exist_ok=True)
            # the lane configuration holds the admin password and the lane URLs: a 0700 directory outside `out`
            # (which a job may upload), removed when the run ends (code review 1, I2)
            cfgdir = Path(tempfile.mkdtemp(prefix=f"fenvix-dblanes-cfg-{run_id}-"))
            os.chmod(cfgdir, 0o700)
            cfg = cfgdir / "lanes.json"
            write_config(cfg, p, p.lane_dbs, env)
            a2 = list(args) + ([] if any(x.startswith("--det-workers") for x in args) else [f"--det-workers={n}"])
            code = run_detjs(a2, {**env, "DETJS_DB_LANES": str(cfg)})
            after = {d: (measure(p.admin, d), time.time()) for d in p.lane_dbs}
            meta, res, footer = read_lane(outcomes_p, trace_p)
            judged = judge(p, meta, res, code, proof_of(meta, footer, res), after, p.read_log_complete(p.lane_dbs))
            info["proven"] = sorted(f for f, ok in judged.proven.items() if ok)
            info["unproven"] = judged.unproven
            if judged.marks:
                info["r8"] = [f"{kind} {ln.e} d={ln.d}: {', '.join(fs)}" for ln, kind, fs in judged.marks.lines][:50]
            if judged.kind == "chains":
                info["chains"] = judged.chains
                dbs = p.make_chains(len(judged.chains))
                cfg2 = cfgdir / "chains.json"
                write_config(cfg2, p, dbs, env)
                plan = work / "chain-plan.json"
                # one chain alone would be a one-lane run, which has no lanes to measure in: an empty second lane
                # keeps it a planned lane run (the empty lane runs nothing and gets no database)
                plan.write_text(json.dumps({"lanes": judged.chains + ([[]] if len(judged.chains) == 1 else [])}))
                t_c, o_c = work / "chain-trace.jsonl", work / "chain-outcomes.json"
                for x in (t_c, o_c):
                    x.unlink(missing_ok=True)
                labels = [f for c in judged.chains for f in c]
                if rerun_argv is None:
                    raise PgError("R11: no chain argument builder")
                # the chain run's arguments: built by trunk's one-lane re-run builder (node/src/parallel-rerun.js
                # rerunArgv: the job's own arguments, its options with their values, then the chain files; code review
                # 1, I4)
                ca = rerun_argv(args, [label_file(f) for f in dict.fromkeys(labels)],
                                [f"--det-trace={t_c}", f"--det-outcomes={o_c}", f"--det-plan={plan}"])
                code_c = run_detjs(ca, {**env, "DETJS_DB_LANES": str(cfg2)})
                after_c = {d: (measure(p.admin, d), time.time()) for d in p.chain_dbs}
                meta_c, res_c, footer_c = read_lane(o_c, t_c)
                why = recheck_chains(p, judged, meta_c, res_c, code_c, proof_of(meta_c, footer_c, res_c), after_c,
                                     p.read_log_complete(p.chain_dbs))
                if why is None:
                    err = merge(trace_p, t_c, outcomes_p, o_c, [label_file(f) for f in judged.unproven],
                                {"run": run_id, "chains": judged.chains, "unproven": judged.unproven})
                    if err:
                        why = f"the merge of the chain records failed: {err} (R12)"
                if why:
                    judged = Judged("r6", why, r9=not run_checks(p).ok, marks=judged.marks)
                else:
                    info["result"] = "lanes + chains" + (f" ({judged.cause})" if judged.cause else "")
                    lane_code = code
                    code = merged_code(outcomes_p)
                    if judged.cause:  # A1: the job's colour does not change (nor a run-level exit 2: M6)
                        code = max(code, lane_code, 1)
            elif judged.kind == "lanes":
                info["result"] = "lanes" + (f" ({judged.cause})" if judged.cause else "")
                if judged.cause and code == 0:
                    code = 1
        except Exception as x:  # noqa: BLE001  after R2 any engine error is R6, never a crash (code review 1, B2)
            try:
                r9 = not run_checks(p).ok
            except Exception:  # noqa: BLE001
                r9 = True
            judged = Judged("r6", f"engine error: {redact(f'{type(x).__name__}: {x}')[:400]}", r9=r9,
                            marks=judged.marks if judged is not None else None)
        if judged.kind == "r6" and judged.r9:
            try:
                r = undo_restore(p)
            except Exception as x:  # noqa: BLE001  an R9 that cannot finish is S3 (not proven), never a crash (B2)
                r = R9Result(False, f"R9 did not finish: {redact(f'{type(x).__name__}: {x}')[:400]}")
            info["r9"] = {"equal": r.equal, "why": r.why}
            if not r.equal:
                s3 = r.why
    finally:
        faults = p.cleanup()
        for f in faults:
            log(f"database lanes: ENGINE FAULT {f}")
        info["cleanup_faults"] = faults
        if cfgdir is not None:
            shutil.rmtree(cfgdir, ignore_errors=True)
    if judged is not None and judged.kind == "r6":
        info["result"] = f"one lane ({judged.cause})"
        log(f"database lanes: {judged.cause}; ran one lane")
        for x in outputs:
            x.unlink(missing_ok=True)
        a1 = [x for x in args if not x.startswith("--det-workers")] + ["--det-workers=1"]
        code = run_detjs(a1, env)
        if judged.s3 or s3:
            info["not_proven"] = s3 or judged.cause
            log(f"database lanes: NOT PROVEN (S3): {s3 or judged.cause}")
            code = max(code, 1)
    info["seconds"] = round(time.monotonic() - t0, 3)
    return code, info


def merged_code(outcomes_p: Path) -> int:
    try:
        res = json.loads(Path(outcomes_p).read_text())
    except (OSError, ValueError):
        return 1
    o = res.get("outcomes") or {}
    return 1 if not o or any(v not in PASSED for v in o.values()) else 0
