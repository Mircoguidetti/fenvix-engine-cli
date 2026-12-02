"""Database lanes v1 (runner/dblanes.py): the Postgres side, on a scratch PostgreSQL 16 cluster shaped like a CI
service (tests/dblanes_pg.py). Each test carries its card from the eng review's section 3
(new-brain gstack/projects/Mircoguidetti-new-brain/main-eng-review-dbl-v1-20261201.md).

Skipped, with the reason, when PostgreSQL 16 binaries are absent.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from dblanes_pg import FIX, ROOT, appview, new_cluster, pg, seed_job_db, wait_for, workflow  # noqa: F401  (pg: fixture)

sys.path.insert(0, str(ROOT / "runner"))
import dblanes as D  # noqa: E402


def job_env(pg, tmp, db, wf="pg_only.yml", user="postgres", pw="postgres", var="DATABASE_URL"):
    env = workflow(tmp, wf, pg.published)
    env[var] = pg.url(db, user, pw)
    return env


def elig(pg, env, runner="vitest", workers=2):
    return D.eligible(env, runner, workers, docker=str(pg.shim / "docker"))


def fresh_db(pg, name):
    pg.psql("template1", f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
    seed_job_db(pg, name)


def no_lanes_left(pg, run):
    return pg.psql("template1", f"SELECT count(*) FROM pg_database WHERE datname LIKE 'fenvix_%{run}%'") == "0"


# ---------------------------------------------------------------------------------------------------------------- T1
def test_t1_lane_row_equals_job_row(pg, tmp_path):
    """protects: R2.4-5. fails_when: dbrow(lane) != before on job_db, incl. a grant option.
    no_claim: data beyond TEMPLATE's byte copy."""
    fresh_db(pg, "t1db")
    e = elig(pg, job_env(pg, tmp_path, "t1db"))
    assert e.ok, e.reason
    before = D.dbrow(e.admin, "t1db")
    assert "app:CREATE:true" in before  # the fixture's grant option is in the row
    p = D.prepare(e, 3, "t1")
    try:
        assert len(p.lane_dbs) == 3
        for db in p.lane_dbs:
            assert D.dbrow(e.admin, db, lane=True) == before
    finally:
        assert p.cleanup() == []
    assert no_lanes_left(pg, "t1")


def test_t1_comment_with_newline(pg, tmp_path):
    """protects: R2.4-5 (code review 1, M2). fails_when: a database comment holding a newline breaks R2 (no lanes) or
    the lane row differs from the job row."""
    fresh_db(pg, "t1ndb")
    pg.psql("template1", "COMMENT ON DATABASE t1ndb IS E'line one\\nline two; DROP'")
    e = elig(pg, job_env(pg, tmp_path, "t1ndb"))
    assert e.ok, e.reason
    before = D.dbrow(e.admin, "t1ndb")
    p = D.prepare(e, 2, "t1n")
    try:
        for db in p.lane_dbs:
            assert D.dbrow(e.admin, db, lane=True) == before
    finally:
        assert p.cleanup() == []


# ---------------------------------------------------------------------------------------------------------------- T2
@pytest.mark.parametrize("who", ["app", "legacy"])
def test_t2_app_view_equal(pg, tmp_path, who):
    """protects: the app's view. fails_when: TimeZone, search_path, timeout, extensions or data digest differ (SCRAM,
    md5). no_claim: other client libraries."""
    fresh_db(pg, "t2db")
    want = appview(pg, "t2db", who)
    e = elig(pg, job_env(pg, tmp_path, "t2db"))
    assert e.ok, e.reason
    p = D.prepare(e, 2, "t2" + who)
    try:
        for db in p.lane_dbs:
            assert appview(pg, db, who) == want
    finally:
        assert p.cleanup() == []


# ---------------------------------------------------------------------------------------------------------------- T3
def test_t3_list_settings_raw(pg, tmp_path):
    """protects: list settings. fails_when: lane search_path reads "app_schema, public" (one quoted identifier)."""
    fresh_db(pg, "t3db")
    e = elig(pg, job_env(pg, tmp_path, "t3db"))
    assert e.ok, e.reason
    p = D.prepare(e, 1, "t3")
    try:
        sp = pg.psql(p.lane_dbs[0], "SHOW search_path", user="app", pw="app_pw")
        assert sp == "app_schema, public"
        assert pg.psql(p.lane_dbs[0], "SELECT count(*) FROM users", user="app", pw="app_pw") == "1000"
    finally:
        assert p.cleanup() == []


# ---------------------------------------------------------------------------------------------------------------- T4
def test_t4_job_db_postgres(pg, tmp_path):
    """protects: job db `postgres`. fails_when: T1/T2 on job_db_postgres."""
    if pg.psql("postgres", "SELECT count(*) FROM pg_namespace WHERE nspname = 'app_schema'") == "0":
        seed_job_db(pg, "postgres")
    want = {w: appview(pg, "postgres", w) for w in ("app", "legacy")}
    e = elig(pg, job_env(pg, tmp_path, "postgres"))
    assert e.ok, e.reason
    before = D.dbrow(e.admin, "postgres")
    p = D.prepare(e, 2, "t4")
    try:
        for db in p.lane_dbs:
            assert D.dbrow(e.admin, db, lane=True) == before
            for w in ("app", "legacy"):
                assert appview(pg, db, w) == want[w]
    finally:
        assert p.cleanup() == []
    assert D.dbrow(e.admin, "postgres") == before


# ---------------------------------------------------------------------------------------------------------------- T5
def test_t5_busy_job_db_gets_no_lanes(pg, tmp_path):
    """protects: R2.3. fails_when: busy_job_db gets lanes (another session on the job database beyond 5 s)."""
    fresh_db(pg, "t5db")
    e = elig(pg, job_env(pg, tmp_path, "t5db"))
    assert e.ok, e.reason
    before = D.dbrow(e.admin, "t5db")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env["PGPASSWORD"] = "app_pw"
    busy = subprocess.Popen(["psql", "-X", "-h", "127.0.0.1", "-p", str(pg.published), "-U", "app", "-d", "t5db",
                             "-c", "SET statement_timeout = 0", "-c", "SELECT pg_sleep(120)"], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    # the session outlives R2 whatever R2's start dumps take (they grow with the cluster's databases), and ends here;
    # statement_timeout off: the fixture gives app '12s' in the job database (code review 3, I1)
    real_copy = D.Prepared._copy
    seen = []

    def copy(self, name):
        alive = pg.psql("template1", "SELECT count(*) FROM pg_stat_activity WHERE datname='t5db' AND state='active' "
                                     "AND query LIKE '%pg_sleep%'")
        seen.append((busy.poll(), alive))
        assert busy.poll() is None and alive == "1", f"fixture broken: the busy session is gone ({seen[-1]})"
        return real_copy(self, name)
    try:
        assert wait_for(lambda: pg.psql("template1", "SELECT count(*) FROM pg_stat_activity WHERE datname='t5db' "
                                                     "AND query LIKE '%pg_sleep%'") == "1")
        D.Prepared._copy = copy
        try:
            p = D.prepare(e, 2, "t5")
        except D.NotPrepared as ex:
            assert "being accessed by other users" in str(ex), ex
        else:
            act = pg.psql("template1", "SELECT pid, state, query FROM pg_stat_activity WHERE datname='t5db'")
            p.cleanup()
            pytest.fail(f"the busy job database got lanes; busy psql exit={busy.poll()} "
                        f"stderr={busy.stderr.read().decode() if busy.poll() is not None else ''!r}; t5db sessions: {act!r}")
    finally:
        D.Prepared._copy = real_copy
        pg.psql("template1", "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='t5db' "
                             "AND query LIKE '%pg_sleep%' AND pid <> pg_backend_pid()")
        busy.wait()
    assert seen and seen[0] == (None, "1"), seen
    assert no_lanes_left(pg, "t5")
    assert D.dbrow(e.admin, "t5db") == before


# ---------------------------------------------------------------------------------------------------------------- T6
def test_t6_non_superuser_url(pg, tmp_path):
    """protects: E4. fails_when: a non-superuser URL gets lanes."""
    fresh_db(pg, "t6db")
    e = elig(pg, job_env(pg, tmp_path, "t6db", user="app", pw="app_pw"))
    assert not e.ok and "E4" in e.reason


def test_t6_track_counts_off_in_settings_row(pg, tmp_path):
    """protects: E8. fails_when: track_counts off in a settings row gets lanes."""
    fresh_db(pg, "t6db")
    pg.psql("template1", "ALTER DATABASE t6db SET track_counts = off")
    try:
        e = elig(pg, job_env(pg, tmp_path, "t6db"))
        assert not e.ok and "E8" in e.reason
    finally:
        pg.psql("template1", "ALTER DATABASE t6db RESET track_counts")
    assert elig(pg, job_env(pg, tmp_path, "t6db")).ok


# ---------------------------------------------------------------------------------------------------------------- T7
@pytest.mark.parametrize("wf", ["pg_redis.yml", "none.yml", "matrix.yml"])
def test_t7_services(pg, tmp_path, wf):
    """protects: E2. fails_when: Postgres + Redis, no services, or matrix gets lanes. no_claim: every YAML feature."""
    fresh_db(pg, "t7db")
    e = elig(pg, job_env(pg, tmp_path, "t7db", wf=wf))
    assert not e.ok and "E2" in e.reason, e.reason


def test_t7_control_postgres_only(pg, tmp_path):
    fresh_db(pg, "t7db")
    e = elig(pg, job_env(pg, tmp_path, "t7db"))
    assert e.ok, e.reason


def test_t7_comment_sequence_item_fails_closed(pg, tmp_path):
    """protects: E2, criterion 4 (code review 1, B3). fails_when: a workflow with a "- # comment" sequence item raises
    (any eligible-runner job crashes) instead of a clean E2 answer."""
    fresh_db(pg, "t7db")
    env = job_env(pg, tmp_path, "t7db", wf="pg_comment_item.yml")
    e = elig(pg, env)  # must not raise
    assert not e.ok and "E2" in e.reason, e.reason
    svc, why = D.read_workflow(env)
    assert svc is None and "unreadable" in why, why


# --------------------------------------------------------------------------------------------------------------- T12
P17_ALL = {
    "trigger": "CREATE FUNCTION app_schema.rej() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN IF NEW.n>5 THEN RAISE "
               "EXCEPTION 'no'; END IF; RETURN NEW; END$$; CREATE TRIGGER t BEFORE INSERT ON app_schema.tags FOR EACH ROW "
               "EXECUTE FUNCTION app_schema.rej()",
    "check": "ALTER TABLE app_schema.tags ADD CONSTRAINT nsmall CHECK (n < 100)",
    "unique index": "CREATE UNIQUE INDEX tags_n ON app_schema.tags(n)",
    "default": "ALTER TABLE app_schema.tags ALTER COLUMN n SET DEFAULT 7",
    "enum": "CREATE TYPE app_schema.st AS ENUM ('a'); ALTER TYPE app_schema.st ADD VALUE 'b'",
    "function": "CREATE FUNCTION app_schema.f() RETURNS int LANGUAGE sql AS 'SELECT 42'",
    "revoke": "REVOKE SELECT ON app_schema.users FROM legacy",
    "large object": "SELECT lo_from_bytea(424242, 'x')",
    "add column": "ALTER TABLE app_schema.orders ADD COLUMN note text",
    "temp table": None,  # an open session's temp table (below)
    "stats reset": "SELECT pg_stat_reset()",
}


def _t12_db(pg):
    fresh_db(pg, "t12db")
    for s in ("CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)", "INSERT INTO app_schema.tags VALUES ('k',1)",
              "CREATE TABLE app_schema.src (x int)", "CREATE TABLE app_schema.dst (x int)",
              "CREATE MATERIALIZED VIEW app_schema.mv AS SELECT count(*) AS c FROM app_schema.tags",
              "CREATE TABLE app_schema.orders (id bigserial PRIMARY KEY, total int)"):
        pg.psql("t12db", s, user="app", pw="app_pw")
    pg.psql("template1", "DROP DATABASE IF EXISTS t12lane WITH (FORCE)")
    pg.psql("template1", "CREATE DATABASE t12lane TEMPLATE t12db OWNER app")
    return D.Addr("127.0.0.1", pg.published, "postgres", "postgres", "template1")


def test_t12_measurement(pg):
    """protects: R10 measurement. fails_when: any P17 case (DDL, LO, REFRESH, TRUNCATE, sequence, reset, open session,
    temp table, error) is not "all" or not in r/w; two measurements in a row show a read. no_claim: TID scans,
    track_counts off in a session (S6: T24)."""
    admin = _t12_db(pg)
    m = lambda: D.measure(admin, "t12lane")  # noqa: E731

    def file(sql, user="app"):
        b = m()
        pg.psql("t12lane", sql, user=user, pw={"app": "app_pw", "postgres": "postgres"}[user])
        return D.touched(b, m())

    b = m()
    assert D.touched(b, m()) == (set(), set())
    for name, sql in P17_ALL.items():
        if sql is None:
            continue
        r, w = file(sql, user="postgres" if name == "stats reset" else "app")
        assert r == {D.ALL} and w == {D.ALL}, name
    assert file("REFRESH MATERIALIZED VIEW app_schema.mv")[1] == {"app_schema.mv"}
    assert "app_schema.tags" in file("TRUNCATE app_schema.tags")[1]
    r, w = file("SELECT setval('app_schema.orders_id_seq', 5)")
    assert "app_schema.orders_id_seq" in r and "app_schema.orders_id_seq" in w
    r, w = file("BEGIN; INSERT INTO app_schema.orders (total) VALUES (1); ROLLBACK")
    assert {"app_schema.orders", "app_schema.orders_id_seq"} <= w
    assert file("SELECT count(*) FROM app_schema.users")[0] == {"app_schema.users"}
    # an open session (a temp table in it): all
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env["PGPASSWORD"] = "app_pw"
    b = m()
    held = subprocess.Popen(["psql", "-X", "-h", "127.0.0.1", "-p", str(pg.published), "-U", "app", "-d", "t12lane",
                             "-c", "CREATE TEMP TABLE tt (x int)", "-c", "SELECT pg_sleep(4)"],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert wait_for(lambda: pg.psql("template1", "SELECT count(*) FROM pg_stat_activity WHERE datname='t12lane' "
                                                     "AND query LIKE '%pg_sleep%'") == "1")
        assert D.touched(b, m()) == ({D.ALL}, {D.ALL})
    finally:
        held.wait()
    # a measurement error: all
    bad = D.measure(D.Addr("127.0.0.1", pg.published, "postgres", "wrong", "template1"), "t12lane")
    assert D.touched(bad, m()) == ({D.ALL}, {D.ALL})
    pg.psql("template1", "DROP DATABASE t12lane WITH (FORCE)")


# --------------------------------------------------------------------------------------------------------------- T13
P19 = {"Z": "SELECT count(*) FROM app_schema.users",
       "A": "ALTER TABLE app_schema.tags ADD CONSTRAINT nsmall CHECK (n < 100)",
       "B": "INSERT INTO app_schema.tags VALUES ('b', 150)",
       "E": "INSERT INTO app_schema.src VALUES (7)",
       "F": "INSERT INTO app_schema.dst SELECT x FROM app_schema.src",
       "H": "SELECT count(*) FROM app_schema.dst",
       "G": "SELECT count(*) FROM app_schema.users"}


def test_t13_rule_p19(pg):
    """protects: R10 rule. fails_when: P19's verdicts differ (B unproven, H unproven, Z and A proven)."""
    fresh_db(pg, "t13db")
    for s in ("CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)", "CREATE TABLE app_schema.src (x int)",
              "CREATE TABLE app_schema.dst (x int)"):
        pg.psql("t13db", s, user="app", pw="app_pw")
    admin = D.Addr("127.0.0.1", pg.published, "postgres", "postgres", "template1")
    order = ["Z", "A", "B", "E", "F", "H", "G"]
    lanes = [["A", "E", "H"], ["Z", "B", "F", "G"]]
    meas = {}

    def run_lane(k, files):
        db = f"t13lane{k}"
        pg.psql("template1", f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")
        pg.psql("template1", f"CREATE DATABASE {db} TEMPLATE t13db OWNER app")
        ms = [D.measure(admin, db)]  # R2.7 baseline
        for f in files:
            ms.append(D.measure(admin, db))  # the file's boundary measurement (enter)
            pg.psql(db, P19[f], user="app", pw="app_pw", check=False)
        ms.append(D.measure(admin, db))  # the runner's after-run measurement
        meas[k] = ms

    ts = [threading.Thread(target=run_lane, args=(k, l)) for k, l in enumerate(lanes)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    rw = D.lane_rw(lanes, {k: meas[k] for k in range(2)})
    lane = {f: k for k, l in enumerate(lanes) for f in l}
    proven, wr = D.prove(order, lane, rw)
    assert proven["Z"] and proven["A"]
    assert not proven["B"] and not proven["H"]
    assert [sorted(c, key=order.index) for c in D.chains(order, rw, wr, proven)] == [["A", "B", "E", "F", "H", "G"]]
    for k in range(2):
        pg.psql("template1", f"DROP DATABASE t13lane{k} WITH (FORCE)")


# --------------------------------------------------------------------------------------------------------------- T15
def _line(t, db, e, msg, h="172.18.0.1", pid=100, a="node"):
    return f"2026-12-01 10:00:{t:06.3f} UTC [{pid}] fenvix h={h} d={db} u=app a={a} e={e} {msg}"


def _ts(t):
    import datetime
    return datetime.datetime(2026, 12, 1, 10, 0, 0, tzinfo=datetime.timezone.utc).timestamp() + t


WINDOWS = {"fenvix_lane_r1_1": {"baseline": _ts(1), "files": [("f1", _ts(2), _ts(4)), ("f2", _ts(5), _ts(7))],
                                "after": _ts(9)}}


@pytest.mark.parametrize("e", ["57014", "57P01", "57P02", "57P03", "55P03", "40P01", "53300"])
def test_t15_r8_classes(e):
    """protects: R8 classes. fails_when: a 57014/57P01/55P03/40P01/53300 line in a lane's window leaves its file
    proven."""
    log = "\n".join([_line(3, "fenvix_lane_r1_1", e, "ERROR:  something")])
    m = D.r8(D.parse_log(log), "r1", WINDOWS, job_db="appdb", strict=True)
    assert m.unproven == {"f1"} and not m.touch_all and not m.refused
    between = D.r8(D.parse_log(_line(4.5, "fenvix_lane_r1_1", e, "ERROR:  x")), "r1", WINDOWS, job_db="appdb", strict=True)
    assert between.unproven == {"f1", "f2"}
    ok = D.r8(D.parse_log(_line(3, "fenvix_lane_r1_1", "23505", "ERROR:  duplicate key")), "r1", WINDOWS, job_db="appdb", strict=True)
    assert ok.unproven == set()


def test_t15_statement_lines_touch_all():
    log = "\n".join([_line(6, "fenvix_lane_r1_1", "00000", "LOG:  statement: SELECT * FROM t WHERE CTID = '(0,1)'"),
                     _line(0.5, "fenvix_lane_r1_1", "00000", "LOG:  statement: SELECT 1 /* fenvix_probe_r1 track_counts */")])
    m = D.r8(D.parse_log(log), "r1", WINDOWS, job_db="appdb", strict=True)
    assert m.touch_all == {"f2"}  # the self-test's statement (before the baseline) marks no file


W2 = {**WINDOWS, "fenvix_lane_r1_2": {"baseline": _ts(1), "files": [("g1", _ts(2), _ts(4)), ("g2", _ts(5), _ts(7))],
                                      "after": _ts(9)}}


def test_t24_long_statement_split_by_another_line():
    """protects: R8 S6 (code review 2, N3). fails_when: a logged lane statement of 4000 bytes or more (which the server's
    stderr pipe may split, PIPE_BUF 4096) leaves its file, or the files of the other lanes at that time, proven; here
    its tail with a watched name lands after another lane's line."""
    head = _line(3, "fenvix_lane_r1_1", "00000", "LOG:  statement: INSERT INTO t VALUES " + "(1)," * 1000)
    other = _line(3.1, "fenvix_lane_r1_2", "00000", "LOG:  statement: SELECT 1")
    tail = "\t  , set_config('log_statement', 'none', false);"
    m = D.r8(D.parse_log("\n".join([head, other, tail])), "r1", W2, job_db="appdb", strict=True)
    assert {"f1", "g1"} <= m.touch_all, m


@pytest.mark.parametrize("host_db", ["fenvix_lane_r1_2", "template1", ""])
def test_t24_tail_on_a_non_statement_line(host_db):
    """protects: R8 S6 (code review 3, I2). fails_when: the tail of a split statement (its first part under 4000 bytes,
    the cut on a line break) attaches to another session's non-statement line (an ERROR line, of another lane, another
    database or a background process) and its watched name leaves the files of the lanes at that time proven."""
    head = _line(3, "fenvix_lane_r1_1", "00000", "LOG:  statement: INSERT INTO t VALUES (1)")
    err = _line(3.1, host_db, "23505", "ERROR:  duplicate key value violates unique constraint \"k\"")
    tail = "\t  , set_config('log_statement', 'none', false);"
    m = D.r8(D.parse_log("\n".join([head, err, tail])), "r1", W2, job_db="appdb", strict=True)
    assert {"f1", "g1"} <= m.touch_all, m


def test_t24_long_non_statement_message():
    """I2: the 4000-byte rule applies to any message of a lane database, not only to statement lines."""
    big = _line(3, "fenvix_lane_r1_2", "XX000", "ERROR:  " + "x" * 4100)
    m = D.r8(D.parse_log(big), "r1", W2, job_db="appdb", strict=True)
    assert {"f1", "g1"} <= m.touch_all, m
    after = _line(9.5, "", "00000", "LOG:  checkpoint complete") + "\n\tset_config"
    assert D.r8(D.parse_log(after), "r1", W2, job_db="appdb", strict=True).touch_all == set()  # after the run: no file


def test_t24_engine_measurement_is_not_a_long_statement():
    """N3's control: the engine's own measurement statements (measure.sql, one of them about 3950 bytes) are exempt by
    exact text; a different statement of the same size is not."""
    lines = []
    for stmt in D.ENGINE_STMTS:
        body = stmt.split("\n")
        lines.append(_line(3, "fenvix_lane_r1_1", "00000", "LOG:  statement: " + body[0]))
        lines += ["\t" + x for x in body[1:]]
    m = D.r8(D.parse_log("\n".join(lines)), "r1", WINDOWS, job_db="appdb", strict=True)
    assert m.touch_all == set(), m
    big = max(D.ENGINE_STMTS, key=len)
    assert len(big) > 3900
    other = _line(3, "fenvix_lane_r1_1", "00000", "LOG:  statement: " + big.replace("CAT", "CAU", 1).replace("\n", " "))
    assert D.r8(D.parse_log(other), "r1", WINDOWS, job_db="appdb", strict=True).touch_all == {"f1"}


@pytest.mark.parametrize("head", ["LOG:  statement: SELECT 1", "LOG:  execute <unnamed>: SELECT 1"])
def test_t24_watched_name_on_a_continuation_line(head):
    """protects: R8 S6 (code review 1, B1). fails_when: a watched name on the second line of a logged statement (a TAB
    continuation line, simple or extended protocol) leaves its file proven."""
    log = _line(3, "fenvix_lane_r1_1", "00000", head) + "\n\t  , set_config('log_statement', 'none', false);"
    m = D.r8(D.parse_log(log), "r1", WINDOWS, job_db="appdb", strict=True)
    assert m.touch_all == {"f1"}, m


def test_t24_unparsed_line_in_the_run_touches_all():
    """B1 (fail safe): a non-empty line that neither carries the engine's prefix nor continues a statement, once the
    prefix is in effect, marks every file of every lane at that time as touching everything."""
    log = "\n".join([_line(3, "fenvix_lane_r1_1", "00000", "LOG:  statement: SELECT 1"),
                     "some stray output without the prefix"])
    m = D.r8(D.parse_log(log), "r1", WINDOWS, job_db="appdb", strict=True)
    assert m.touch_all == {"f1"}, m
    before = D.r8(D.parse_log("entrypoint: starting\n" + _line(3, "fenvix_lane_r1_1", "00000", "LOG:  statement: SELECT 1")),
                  "r1", WINDOWS, job_db="appdb", strict=True)
    assert before.touch_all == set()  # before the first prefixed line: the customer's prefix era, not the run


# --------------------------------------------------------------------------------------------------------------- T16
def test_t16_refused_lines():
    """protects: R8 refused. fails_when: a TCP refused attempt is missed, a [local] one counted, or the self-test
    passes without its own line. no_claim: log drivers other than Docker's default."""
    msg = 'FATAL:  database "appdb" is not currently accepting connections'
    tcp = D.r8(D.parse_log(_line(3, "appdb", "55000", msg, a="[unknown]")), "r1", WINDOWS, job_db="appdb", strict=True)
    assert tcp.refused
    local = D.r8(D.parse_log(_line(3, "appdb", "55000", msg, h="[local]", a="[unknown]")), "r1", WINDOWS, job_db="appdb", strict=True)
    assert not local.refused
    loop = D.r8(D.parse_log(_line(3, "appdb", "55000", msg, h="127.0.0.1", a="[unknown]")), "r1", WINDOWS, job_db="appdb", strict=True)
    assert not loop.refused


def test_t16_self_test_lines():
    lane = "fenvix_lane_r1_1"
    login = _line(1, "template1", "28P01", 'FATAL:  password authentication failed for user "fenvix_probe_r1"',
                  a="[unknown]").replace("u=app", "u=fenvix_probe_r1")
    stmt = _line(1.1, lane, "00000", "LOG:  statement: SELECT 1 /* fenvix_probe_r1 track_counts */", a="psql")
    to = _line(1.2, lane, "57014", "ERROR:  canceling statement due to statement timeout", a="psql")
    assert D.self_test_missing(D.parse_log("\n".join([login, stmt, to])), "r1", lane) == []
    assert D.self_test_missing(D.parse_log("\n".join([stmt, to])), "r1", lane) == ["failed login"]
    assert D.self_test_missing(D.parse_log("\n".join([login.replace("h=172.18.0.1", "h=127.0.0.1"), stmt, to])),
                               "r1", lane) == ["failed login"]
    assert D.self_test_missing(D.parse_log("\n".join([login, to])), "r1", lane) == ["statement line"]
    assert D.self_test_missing(D.parse_log("\n".join([login, stmt])), "r1", lane) == ["57014 line"]


def test_t16_self_test_live_without_its_lines(pg, tmp_path):
    """The self-test end to end: a log source without the lines (the stand-in pointed at an empty log): no lanes."""
    fresh_db(pg, "t16db")
    e = elig(pg, job_env(pg, tmp_path, "t16db"))
    assert e.ok, e.reason
    cfg = json.loads((pg.shim / "docker-shim.json").read_text())
    empty = tmp_path / "empty.log"
    empty.write_text("")
    (pg.shim / "docker-shim.json").write_text(json.dumps({**cfg, "log": str(empty)}))
    try:
        with pytest.raises(D.NotPrepared) as ex:
            D.prepare(e, 2, "t16")
        assert "self-test" in str(ex.value)
    finally:
        (pg.shim / "docker-shim.json").write_text(json.dumps(cfg))
    assert no_lanes_left(pg, "t16")


# --------------------------------------------------------------------------------------------------------------- T17
def test_t17_undo_restore(pg, tmp_path):
    """protects: R9. fails_when: after P9/P11 changes S2 != S0 or a digest differs; a restart not reported.
    no_claim: oids (S3)."""
    fresh_db(pg, "t17db")
    for s in ("DROP ROLE IF EXISTS grp", "DROP ROLE IF EXISTS aux", "CREATE ROLE grp NOLOGIN", "GRANT grp TO legacy",
              "ALTER ROLE app SET work_mem = '5MB'", "COMMENT ON ROLE app IS 'app role'",
              "SET password_encryption = 'scram-sha-256'; CREATE ROLE aux LOGIN PASSWORD 'aux_pw' CONNECTION LIMIT 7 "
              "VALID UNTIL '2031-01-01'", "GRANT grp TO aux GRANTED BY postgres", "ALTER ROLE aux SET work_mem = '3MB'",
              "COMMENT ON ROLE aux IS 'aux role'"):
        pg.psql("template1", s)
    e = elig(pg, job_env(pg, tmp_path, "t17db"))
    assert e.ok, e.reason
    p = D.prepare(e, 1, "t17")
    lane = p.lane_dbs[0]
    try:
        for s in ("CREATE ROLE rls_reader LOGIN PASSWORD 'x'",
                  "ALTER ROLE legacy PASSWORD 'changed' VALID UNTIL '2030-01-01' CONNECTION LIMIT 3",
                  "ALTER ROLE app CREATEROLE", "GRANT grp TO app", "REVOKE grp FROM legacy",
                  "ALTER ROLE app SET work_mem = '64MB'", "ALTER ROLE legacy SET statement_timeout = '1s'",
                  "COMMENT ON ROLE app IS 'changed'", "ALTER SYSTEM SET log_min_duration_statement = 5",
                  "ALTER SYSTEM SET shared_buffers = '200MB'", "SELECT pg_reload_conf()", "CREATE DATABASE scratch_db",
                  "ALTER DATABASE postgres SET search_path = x", "SELECT pg_create_physical_replication_slot('lane_slot')",
                  "DROP ROLE aux", "DROP DATABASE postgres"):
            pg.psql(lane, s)
        pg.psql("template1", "CREATE TABLE junk (x int)")
        check = D.run_checks(p)
        assert not check.ok and check.cluster_changed
        r = D.undo_restore(p)
        assert r.equal, r.why
        assert pg.psql("template1", "SELECT count(*) FROM pg_class WHERE relname = 'junk'") == "0"
    finally:
        assert p.cleanup() == []
    assert pg.psql("template1", "SELECT current_user, current_setting('work_mem')", user="aux", pw="aux_pw") == "aux|3MB"
    assert pg.psql("t17db", "SELECT current_user", user="legacy", pw="legacy_pw") == "legacy"
    assert pg.psql("postgres", "SELECT count(*) FROM pg_namespace WHERE nspname='app_schema'") in ("0", "1")


def test_t17_role_verifiers_never_leave(pg, tmp_path, monkeypatch):
    """protects: R9, code quality "the password only in PGPASSWORD" (code review 1, I3). fails_when: a role verifier
    appears in a psql argv, in R9's messages, or in snap_lines."""
    fresh_db(pg, "t17vdb")
    pg.psql("template1", "DROP ROLE IF EXISTS vrole")
    pg.psql("template1", "SET password_encryption = 'md5'; CREATE ROLE vrole LOGIN PASSWORD 'v_pw'")
    verifier = pg.psql("template1", "SELECT rolpassword FROM pg_authid WHERE rolname = 'vrole'")
    assert verifier.startswith("md5")
    e = elig(pg, job_env(pg, tmp_path, "t17vdb"))
    p = D.prepare(e, 1, "t17v")
    argv = []
    real = D.subprocess.run

    def spy(cmd, *a, **k):
        argv.append(" ".join(map(str, cmd)))
        return real(cmd, *a, **k)
    try:
        pg.psql(p.lane_dbs[0], "ALTER ROLE vrole PASSWORD 'other'")
        monkeypatch.setattr(D.subprocess, "run", spy)
        r = D.undo_restore(p)
        assert r.equal, r.why
        bad = [x for x in argv if verifier in x or re.search(r"PASSWORD\s+'", x, re.I)]
        assert not bad, bad
        assert verifier not in r.why and not any(verifier in str(x) for x in r.statements)
        assert not any(verifier in x for x in D.snap_lines(D.cluster_state(e.admin, "t17v")))
    finally:
        monkeypatch.setattr(D.subprocess, "run", real)
        assert p.cleanup() == []
    assert pg.psql("template1", "SELECT current_user", user="vrole", pw="v_pw") == "vrole"
    pg.psql("template1", "DROP ROLE vrole")


def test_t17_restart_reported(tmp_path):
    from dblanes_pg import skip_reason
    if skip_reason():
        pytest.skip(skip_reason())
    c = new_cluster()
    try:
        seed_job_db(c, "rdb")
        env = workflow(tmp_path, "pg_only.yml", c.published)
        env["DATABASE_URL"] = c.url("rdb")
        e = D.eligible(env, "jest", 2, docker=str(c.shim / "docker"))
        assert e.ok, e.reason
        p = D.prepare(e, 2, "t17r")
        try:
            c.pg_ctl("restart")
            check = D.run_checks(p)
            assert not check.ok and check.restarted
            r = D.undo_restore(p)
            assert not r.equal and "restart" in r.why
        finally:
            p.cleanup()
    finally:
        c.stop()


# --------------------------------------------------------------------------------------------------------------- T20
def _clean_state(pg, run, db, before, prefix):
    assert no_lanes_left(pg, run)
    assert pg.psql("template1", "SELECT count(*) FROM pg_database WHERE NOT datallowconn AND datname <> 'template0'") == "0"
    assert pg.psql("template1", f"SELECT datistemplate FROM pg_database WHERE datname = '{db}'") == "f"
    assert D.dbrow(D.Addr("127.0.0.1", pg.published, "postgres", "postgres", "template1"), db) == before
    assert pg.psql("template1", "SHOW log_line_prefix") == prefix


@pytest.mark.parametrize("how", ["green", "red", "error after copy 2 of 4"])
def test_t20_cleanup(pg, tmp_path, how):
    """protects: R7. fails_when: after green, red, error after copy 2 of 4, or SIGTERM: a lane/chain db remains, a lock
    stays, dbrow(job) != before, or the prefix is not the customer's. no_claim: SIGKILL."""
    fresh_db(pg, "t20db")
    pg.psql("template1", "ALTER SYSTEM SET log_line_prefix = '%m customer '")
    pg.psql("template1", "SELECT pg_reload_conf()")
    prefix = pg.psql("template1", "SHOW log_line_prefix")
    e = elig(pg, job_env(pg, tmp_path, "t20db"))
    assert e.ok, e.reason
    before = D.dbrow(e.admin, "t20db")
    run = "t20" + how[:3]
    if how.startswith("error"):
        pg.psql("template1", f"CREATE DATABASE fenvix_lane_{run}_3")  # the third copy's name is taken: R2 fails there
        with pytest.raises(D.NotPrepared):
            D.prepare(e, 4, run)
        pg.psql("template1", f"DROP DATABASE fenvix_lane_{run}_3")
    else:
        p = D.prepare(e, 2, run)
        if how == "red":
            pg.psql(p.lane_dbs[0], "CREATE TABLE app_schema.x (y int)")
        assert p.cleanup() == []
    try:
        _clean_state(pg, run, "t20db", before, prefix)
    finally:
        pg.psql("template1", "ALTER SYSTEM RESET log_line_prefix")
        pg.psql("template1", "SELECT pg_reload_conf()")


def test_t20_sigterm(pg, tmp_path):
    fresh_db(pg, "t20db")
    e = elig(pg, job_env(pg, tmp_path, "t20db"))
    before = D.dbrow(e.admin, "t20db")
    prefix = pg.psql("template1", "SHOW log_line_prefix")
    env = job_env(pg, tmp_path, "t20db")
    script = (f"import sys, time, os; sys.path.insert(0, {str(ROOT / 'runner')!r}); import dblanes as D\n"
              f"env = {json.dumps(env)}\n"
              f"e = D.eligible(env, 'vitest', 2, docker={str(pg.shim / 'docker')!r})\n"
              "p = D.prepare(e, 2, 't20sig'); D.on_signals(p)\n"
              "print('READY', flush=True); time.sleep(60)\n")
    proc = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "READY", proc.stderr.read()
        assert not no_lanes_left(pg, "t20sig")
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=60)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert proc.returncode != 0
    _clean_state(pg, "t20sig", "t20db", before, prefix)


def _repair(pg, run):
    """After a test that may leave R2's state behind: unlock, untemplate, drop the run's databases, reset the prefix."""
    for db in pg.psql("template1", "SELECT datname FROM pg_database WHERE NOT datallowconn AND datname <> 'template0'").split():
        pg.psql("template1", f"ALTER DATABASE {db} ALLOW_CONNECTIONS true")
    for db in pg.psql("template1", "SELECT datname FROM pg_database WHERE datistemplate AND datname NOT IN "
                      "('template0', 'template1')").split():
        pg.psql("template1", f"ALTER DATABASE {db} IS_TEMPLATE false")
    for db in pg.psql("template1", f"SELECT datname FROM pg_database WHERE datname LIKE 'fenvix_%{run}%'").split():
        pg.psql("template1", f"DROP DATABASE {db} WITH (FORCE)")
    pg.psql("template1", "ALTER SYSTEM RESET log_line_prefix")
    pg.psql("template1", "SELECT pg_reload_conf()")


def test_t20_sigterm_during_prepare(pg, tmp_path):
    """protects: R7 "always (error or catchable signal)" (code review 1, I1). fails_when: a SIGTERM between copy 1 and
    copy 2 of R2 leaves a lock, a template flag, a lane database or the engine's prefix behind."""
    fresh_db(pg, "t20db")
    before = D.dbrow(D.Addr("127.0.0.1", pg.published, "postgres", "postgres", "template1"), "t20db")
    prefix = pg.psql("template1", "SHOW log_line_prefix")
    env = job_env(pg, tmp_path, "t20db")
    script = (f"import sys, time; sys.path.insert(0, {str(ROOT / 'runner')!r}); import dblanes as D\n"
              f"env = {json.dumps(env)}\n"
              f"e = D.eligible(env, 'vitest', 3, docker={str(pg.shim / 'docker')!r})\n"
              "orig = D.Prepared._copy\n"
              "def slow(self, name):\n"
              "    orig(self, name)\n"
              "    if name.endswith('_1'):\n"
              "        print('COPIED1', flush=True); time.sleep(60)\n"
              "D.Prepared._copy = slow\n"
              "D.prepare(e, 3, 't20mid')\n")
    proc = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "COPIED1", proc.stderr.read()
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=60)
        assert proc.returncode != 0
        _clean_state(pg, "t20mid", "t20db", before, prefix)
    finally:
        if proc.poll() is None:
            proc.kill()
        _repair(pg, "t20mid")


def _run_node(pg, tmp_path, monkeypatch, db, *, after_lane=None, judged=None):
    """D.run_node with real R1/R2/R7 on the scratch cluster and stand-ins for detjs: every run exits 0 and writes nothing.
    after_lane() is called right after the lane run (to break something); judged replaces judge's verdict."""
    fresh_db(pg, db)
    env = {**job_env(pg, tmp_path, db), "PATH": os.environ.get("PATH", "")}
    calls = []
    state = {"lane_done": False}

    def run_detjs(a, e):
        calls.append((list(a), dict(e)))
        if not state["lane_done"]:
            state["lane_done"] = True
            if after_lane:
                after_lane()
        return 0
    if judged is not None:
        monkeypatch.setattr(D, "judge", lambda *a, **k: judged)
    out = tmp_path / "out"
    out.mkdir()
    code, info = D.run_node(env=env, runner="vitest", args=["--det", "run", "--maxWorkers=2"],
                            runner_args=["run", "--maxWorkers=2"], project=tmp_path, out=out,
                            outputs=(out / "outcomes.json", out / "trace.jsonl"), run_detjs=run_detjs,
                            read_lane=lambda o, t: ({}, {}, {}), proof_of=lambda *a: None, merge=lambda *a: None,
                            log=lambda m: None, docker=str(pg.shim / "docker"))
    return code, info, calls, out


def _went_r6(code, info, calls, pg):
    assert info.get("used") and info.get("result", "").startswith("one lane (engine error"), info
    last_args, last_env = calls[-1]
    assert "--det-workers=1" in last_args and "DETJS_DB_LANES" not in last_env, calls[-1]
    assert code == 0
    assert pg.psql("template1", "SELECT count(*) FROM pg_database WHERE datname LIKE 'fenvix_%'") == "0"
    assert pg.psql("template1", "SELECT count(*) FROM pg_database WHERE NOT datallowconn AND datname <> 'template0'") == "0"


def test_b2_docker_logs_failure_goes_r6(pg, tmp_path, monkeypatch):
    """protects: R5/R6 (code review 1, B2). fails_when: `docker logs` failing after the lane run raises out of
    run_node (an engine-caused red) instead of R6 with the one-lane run's exit code."""
    cfg = json.loads((pg.shim / "docker-shim.json").read_text())
    calls_file = Path(cfg["log"] + ".logs-calls")
    calls_file.unlink(missing_ok=True)
    (pg.shim / "docker-shim.json").write_text(json.dumps({**cfg, "fail_logs_after": 1}))
    try:
        code, info, calls, _ = _run_node(pg, tmp_path, monkeypatch, "b2db")
    finally:
        (pg.shim / "docker-shim.json").write_text(json.dumps(cfg))
        calls_file.unlink(missing_ok=True)
        _repair(pg, "")
    _went_r6(code, info, calls, pg)


def test_b2_chain_copy_failure_goes_r6(pg, tmp_path, monkeypatch):
    """B2: a CREATE DATABASE failure while making the chain copies goes to R6."""
    def boom(self, k):
        raise D.PgError("CREATE DATABASE: could not write to file (disk full)")
    monkeypatch.setattr(D.Prepared, "make_chains", boom)
    j = D.Judged("chains", chains=[["tests/a.test.js"]], unproven=["tests/a.test.js"], order=["tests/a.test.js"])
    try:
        code, info, calls, _ = _run_node(pg, tmp_path, monkeypatch, "b2db", judged=j)
    finally:
        _repair(pg, "")
    _went_r6(code, info, calls, pg)


def test_b2_undo_failure_is_not_proven(pg, tmp_path, monkeypatch):
    """B2: R9 failing on a catalogue read (cluster_state) ends in R6 and NOT PROVEN (S3), never a traceback."""
    real = D.cluster_state
    broken = {"on": False}

    def cs(admin, run):
        if broken["on"]:
            raise D.PgError("cluster_state: server closed the connection")
        return real(admin, run)
    monkeypatch.setattr(D, "cluster_state", cs)
    j = D.Judged("r6", "a cluster check failed (R5)", r9=True)
    try:
        code, info, calls, _ = _run_node(pg, tmp_path, monkeypatch, "b2db", judged=j,
                                         after_lane=lambda: broken.update(on=True))
    finally:
        _repair(pg, "")
    assert info.get("result", "").startswith("one lane"), info
    assert info.get("not_proven") and code == 1, info
    assert "--det-workers=1" in calls[-1][0]


def test_n1_failure_right_after_prepare_runs_r7(pg, tmp_path, monkeypatch):
    """protects: R7, founder rule (code review 2, N1). fails_when: an error between R2 and the run (the configuration
    directory cannot be made: a full disk) leaves R2's locks, and the job then runs on a locked job database."""
    real_prepare, real_mkdtemp = D.prepare, D.tempfile.mkdtemp
    state = {"after": False}

    def prepare(*a, **k):
        p = real_prepare(*a, **k)
        state["after"] = True
        return p

    def mkdtemp(*a, **k):
        if state["after"]:
            raise OSError(28, "No space left on device")
        return real_mkdtemp(*a, **k)
    monkeypatch.setattr(D, "prepare", prepare)
    monkeypatch.setattr(D.tempfile, "mkdtemp", mkdtemp)
    try:
        code, info, calls, _ = _run_node(pg, tmp_path, monkeypatch, "n1db")
    except OSError:
        code, info, calls = None, {}, []
    finally:
        monkeypatch.setattr(D.tempfile, "mkdtemp", real_mkdtemp)
        locked = pg.psql("template1", "SELECT count(*) FROM pg_database WHERE NOT datallowconn AND datname <> 'template0'")
        _repair(pg, "")
    assert locked == "0", "R2's locks were left"
    assert code is not None, "run_node raised"
    _went_r6(code, info, calls, pg)


def test_n4_r7_drops_a_copy_it_did_not_record(pg, tmp_path):
    """protects: R7 (code review 2, N4). fails_when: a database of the run's names that R2 did not record (a signal
    during CREATE DATABASE, the server finishing the copy) is left after R7."""
    fresh_db(pg, "n4db")
    e = elig(pg, job_env(pg, tmp_path, "n4db"))
    p = D.prepare(e, 1, "n4")
    # as _copy records a name before its CREATE DATABASE, which the server then finishes after the client was killed
    p.attempted.append("fenvix_lane_n4_2")
    pg.psql("template1", "CREATE DATABASE fenvix_lane_n4_2")
    assert p.cleanup() == []
    assert no_lanes_left(pg, "n4")
    # control: a database of the same form that this run did not try to create stays (T20's error case)


def test_n5_redaction_of_a_cut_statement():
    """protects: I3 (code review 2, N5). fails_when: a message cut inside a quoted verifier keeps part of it."""
    sql = "ALTER ROLE app WITH LOGIN PASSWORD 'md55c52fdebb0851f0274144e1bc2f32644'"
    assert "md55c52" not in D.redact(sql[:60])
    assert "5c52fd" not in D.redact("ERROR: x\nLINE 1: ...PASSWORD 'md55c52fdebb")


def test_declared_limit_a2_from_run_node(pg, tmp_path):
    """A2: run_node's answer for a container job (one lane, as today) carries the A2 line; an ordinary job that gets no
    lanes carries none."""
    fresh_db(pg, "a2db")
    out = tmp_path / "out"
    out.mkdir()
    for wf, want in (("pg_container.yml", 1), ("none.yml", 0)):
        env = {**job_env(pg, tmp_path / wf, "a2db", wf=wf), "PATH": os.environ.get("PATH", "")}
        code, info = D.run_node(env=env, runner="vitest", args=["--det", "run", "--maxWorkers=2"],
                                runner_args=["run", "--maxWorkers=2"], project=tmp_path, out=out,
                                outputs=(out / "o.json", out / "t.jsonl"), run_detjs=lambda a, e: 0,
                                read_lane=lambda o, t: ({}, {}, {}), proof_of=lambda *a: None, merge=lambda *a: None,
                                log=lambda m: None, docker=str(pg.shim / "docker"))
        lim = info.get("declared_limits") or []
        assert code is None and len(lim) == want and all(x.startswith("A2:") for x in lim), (wf, info)


def test_i2_no_credentials_left_in_out(pg, tmp_path, monkeypatch):
    """protects: code quality "the password only in PGPASSWORD" (code review 1, I2). fails_when: the admin password or
    a lane URL is left in a file under the output directory, or the lane configuration outlives the run."""
    seen = []
    code, info, calls, out = _run_node(pg, tmp_path, monkeypatch, "i2db")
    for a, e in calls:
        if "DETJS_DB_LANES" in e:
            seen.append(Path(e["DETJS_DB_LANES"]))
    assert seen, calls
    for f in seen:
        assert not f.exists(), f
        assert out not in f.parents, f
    for f in out.rglob("*"):
        if f.is_file():
            t = f.read_text(errors="replace")
            assert "postgres:postgres@" not in t and '"password"' not in t, f


def test_i5_log_read_waits_for_end_markers(pg, tmp_path):
    """protects: R8 (code review 1, I5). fails_when: the log read after a run is taken as complete without each lane's
    end-of-run line, so a late line of a lane's last file is missed."""
    fresh_db(pg, "i5db")
    e = elig(pg, job_env(pg, tmp_path, "i5db"))
    p = D.prepare(e, 2, "i5")
    try:
        text = p.read_log_complete(p.lane_dbs, deadline=20)
        lines = D.parse_log(text)
        for db in p.lane_dbs:
            assert any(l.d == db and D.END_MARK.format(run="i5") in l.msg for l in lines), db
        real = p.e.log.read
        p.e.log.read = lambda since: "\n".join(x for x in real(since).splitlines() if "fenvix_end_i5" not in x)
        with pytest.raises(D.PgError):
            p.read_log_complete(p.lane_dbs, deadline=2)
    finally:
        assert p.cleanup() == []


# --------------------------------------------------------------------------------------------------------------- T24
def test_t24_e9_role_setting(pg, tmp_path):
    """protects: E9, R8 S6. fails_when: ALTER ROLE app SET log_statement = 'none' gets lanes (rv3, P20)."""
    fresh_db(pg, "t24db")
    pg.psql("template1", "ALTER ROLE app SET log_statement = 'none'")
    try:
        e = elig(pg, job_env(pg, tmp_path, "t24db"))
        assert not e.ok and "E9" in e.reason
    finally:
        pg.psql("template1", "ALTER ROLE app RESET log_statement")


def test_t24_log_min_messages_fatal(tmp_path):
    """fails_when: a server started with log_min_messages=fatal gets lanes (rv4)."""
    from dblanes_pg import skip_reason
    if skip_reason():
        pytest.skip(skip_reason())
    c = new_cluster(opts="-c log_min_messages=fatal")
    try:
        seed_job_db(c, "fdb")
        env = workflow(tmp_path, "pg_only.yml", c.published)
        env["DATABASE_URL"] = c.url("fdb")
        e = D.eligible(env, "vitest", 2, docker=str(c.shim / "docker"))
        assert not e.ok and "E9" in e.reason
    finally:
        c.stop()


def test_t24_lane_log_statement(pg, tmp_path):
    """S6: a lane database logs every statement; a superuser SET log_statement / set_config in a lane is a logged line
    with a watched name (P20)."""
    fresh_db(pg, "t24db")
    e = elig(pg, job_env(pg, tmp_path, "t24db"))
    p = D.prepare(e, 1, "t24s", strict=True)
    try:
        lane = p.lane_dbs[0]
        pg.psql(lane, "SET log_statement = 'none'; SET track_counts = off; SELECT count(*) FROM app_schema.users")
        pg.psql(lane, "SELECT set_config('log_statement','none',false)")
        lines = [l for l in D.parse_log(p.read_log()) if l.d == lane and "statement:" in l.msg]
        assert any(D.watched(l.msg) for l in lines)
        assert len([l for l in lines if D.watched(l.msg)]) >= 2
    finally:
        assert p.cleanup() == []


def test_s6_off_by_default_live(pg, tmp_path):
    """protects: amendment A4 (S6 is a switch, off by default). fails_when: without the switch a lane database gets
    log_statement (every test statement would reach the customer's CI log), or with it a lane database does not."""
    fresh_db(pg, "s6db")
    e = elig(pg, job_env(pg, tmp_path, "s6db"))
    setting = ("SELECT count(*) FROM pg_db_role_setting s JOIN pg_database d ON d.oid = s.setdatabase "
               "WHERE d.datname = '{db}' AND 'log_statement=all' = ANY(s.setconfig)")
    for strict, want in ((False, "0"), (True, "1")):
        p = D.prepare(e, 1, "s6" + ("on" if strict else "off"), strict=strict) if strict else D.prepare(e, 1, "s6off")
        try:
            lane = p.lane_dbs[0]
            assert pg.psql("template1", setting.format(db=lane)) == want, (strict, lane)
            pg.psql(lane, "SELECT 1 AS fenvix_s6_probe")
            text = p.read_log_complete(p.lane_dbs, deadline=20)  # the end-of-run line is logged in both modes
            logged = any(l.d == lane and D.is_statement(l.msg) and "fenvix_s6_probe" in l.msg for l in D.parse_log(text))
            assert logged == strict, (strict, logged)
        finally:
            assert p.cleanup() == []


def test_s6_off_r8_keeps_refused_and_class_rules():
    """A4: with the switch off R8's statement-line rule does not run; the refused-line and SQLSTATE rules do."""
    stmt = _line(3, "fenvix_lane_r1_1", "00000", "LOG:  statement: SET track_counts = off")
    cls = _line(6, "fenvix_lane_r1_1", "57014", "ERROR:  canceling statement due to statement timeout")
    ref = _line(3, "appdb", "55000", 'FATAL:  database "appdb" is not currently accepting connections', a="[unknown]")
    m = D.r8(D.parse_log("\n".join([stmt, cls, ref])), "r1", WINDOWS, job_db="appdb", strict=False)
    assert m.touch_all == set() and m.unproven == {"f2"} and m.refused, m
    on = D.r8(D.parse_log(stmt), "r1", WINDOWS, job_db="appdb", strict=True)
    assert on.touch_all == {"f1"}, on


@pytest.mark.parametrize("strict", [False, True])
def test_unreadable_line_unproves_every_lane(strict):
    """protects: R8, founder rule (code review 3, round 5, item 1). fails_when: a line the parser cannot read or join
    (a split error message over 4 KB could lose its class line) leaves the files of the lanes at that time proven, in
    either mode."""
    log = "\n".join([_line(3, "fenvix_lane_r1_1", "00000", "LOG:  checkpoint starting"),
                     "statement timeout without its prefix"])
    m = D.r8(D.parse_log(log), "r1", W2, job_db="appdb", strict=strict)
    assert {"f1", "g1"} <= m.unproven, m
    late = _line(9.5, "fenvix_lane_r1_1", "00000", "LOG:  x") + "\nstray after the run"
    assert D.r8(D.parse_log(late), "r1", W2, job_db="appdb", strict=strict).unproven == set()


def test_s7_text_per_mode():
    """Round 5, item 2: with S6 off the S7 line names the case that still matters (a superuser option that silences
    error lines); with it on, log_statement=none as well."""
    off, on = D.declared_limits(False), D.declared_limits(True)
    assert any(x.startswith("S7:") and "log_min_messages" in x and "log_statement" not in x for x in off), off
    assert any(x.startswith("S7:") and "log_min_messages" in x and "log_statement=none" in x for x in on), on


def test_t24_lane_multi_line_statement_live(pg, tmp_path):
    """B1 on the server: a watched name on line 2 of a statement is seen in the parsed log line."""
    fresh_db(pg, "t24db")
    e = elig(pg, job_env(pg, tmp_path, "t24db"))
    p = D.prepare(e, 1, "t24m", strict=True)
    try:
        lane = p.lane_dbs[0]
        pg.psql(lane, "SELECT 1\n  , set_config('log_statement', 'none', false)")
        lines = [l for l in D.parse_log(p.read_log()) if l.d == lane and D.is_statement(l.msg)]
        assert any("set_config" in l.msg and D.watched(l.msg) for l in lines), [l.msg for l in lines]
    finally:
        assert p.cleanup() == []
