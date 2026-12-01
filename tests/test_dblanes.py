"""Database lanes v1 (runner/dblanes.py): the Postgres side, on a scratch PostgreSQL 16 cluster shaped like a CI
service (tests/dblanes_pg.py). Each test carries its card from the eng review's section 3
(new-brain gstack/projects/Mircoguidetti-new-brain/main-eng-review-dbl-v1-20261201.md).

Skipped, with the reason, when PostgreSQL 16 binaries are absent.
"""
from __future__ import annotations

import json
import os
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
                             "-c", "SELECT pg_sleep(12)"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert wait_for(lambda: pg.psql("template1", "SELECT count(*) FROM pg_stat_activity WHERE datname='t5db' "
                                                     "AND query LIKE '%pg_sleep%'") == "1")
        with pytest.raises(D.NotPrepared) as ex:
            D.prepare(e, 2, "t5")
        assert "being accessed by other users" in str(ex.value)
    finally:
        busy.wait()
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
    m = D.r8(D.parse_log(log), "r1", WINDOWS, job_db="appdb")
    assert m.unproven == {"f1"} and not m.touch_all and not m.refused
    between = D.r8(D.parse_log(_line(4.5, "fenvix_lane_r1_1", e, "ERROR:  x")), "r1", WINDOWS, job_db="appdb")
    assert between.unproven == {"f1", "f2"}
    ok = D.r8(D.parse_log(_line(3, "fenvix_lane_r1_1", "23505", "ERROR:  duplicate key")), "r1", WINDOWS, job_db="appdb")
    assert ok.unproven == set()


def test_t15_statement_lines_touch_all():
    log = "\n".join([_line(6, "fenvix_lane_r1_1", "00000", "LOG:  statement: SELECT * FROM t WHERE CTID = '(0,1)'"),
                     _line(0.5, "fenvix_lane_r1_1", "00000", "LOG:  statement: SELECT 1 /* fenvix_probe_r1 track_counts */")])
    m = D.r8(D.parse_log(log), "r1", WINDOWS, job_db="appdb")
    assert m.touch_all == {"f2"}  # the self-test's statement (before the baseline) marks no file


# --------------------------------------------------------------------------------------------------------------- T16
def test_t16_refused_lines():
    """protects: R8 refused. fails_when: a TCP refused attempt is missed, a [local] one counted, or the self-test
    passes without its own line. no_claim: log drivers other than Docker's default."""
    msg = 'FATAL:  database "appdb" is not currently accepting connections'
    tcp = D.r8(D.parse_log(_line(3, "appdb", "55000", msg, a="[unknown]")), "r1", WINDOWS, job_db="appdb")
    assert tcp.refused
    local = D.r8(D.parse_log(_line(3, "appdb", "55000", msg, h="[local]", a="[unknown]")), "r1", WINDOWS, job_db="appdb")
    assert not local.refused
    loop = D.r8(D.parse_log(_line(3, "appdb", "55000", msg, h="127.0.0.1", a="[unknown]")), "r1", WINDOWS, job_db="appdb")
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
    p = D.prepare(e, 1, "t24s")
    try:
        lane = p.lane_dbs[0]
        pg.psql(lane, "SET log_statement = 'none'; SET track_counts = off; SELECT count(*) FROM app_schema.users")
        pg.psql(lane, "SELECT set_config('log_statement','none',false)")
        lines = [l for l in D.parse_log(p.read_log()) if l.d == lane and "statement:" in l.msg]
        assert any(D.watched(l.msg) for l in lines)
        assert len([l for l in lines if D.watched(l.msg)]) >= 2
    finally:
        assert p.cleanup() == []
