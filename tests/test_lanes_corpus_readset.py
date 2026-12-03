"""Corpus: Probe Q's read-set rule (specs/20261203-probe-q.md, point 1), on real PostgreSQL 16 through the prototype's
proxy, fingerprint (svcfp.py) and judge (boundary.judge, readset.judge).

Each case builds slice 1's end state in the verification (the true predecessor) and none in the lane, then K's reset
through each side's proxy, then slice 2's files in the lane, with the lane server's per-relation counters taken at the
boundary (before K) and at the end of slice 2. A relation or sequence that differs at the boundary is proven only when
slice 2 never reads it (counters), no foreign key or trigger reaches it from what slice 2 touches, and no differing
sequence is advanced or read. Needs root, the user `postgres` and the PostgreSQL 16 server binaries.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_lanes_corpus_boundary as C  # noqa: E402  (Cluster, the job fixture's helpers, PROTO on sys.path)
import boundary  # noqa: E402
import readset  # noqa: E402

needs = C.needs
SCHEMA = ("create table t(id serial primary key, v text); create table keep(id int primary key, v text); "
          "create table child(id serial primary key, keep_id int references keep(id)); "
          "create table other(id serial primary key, v text); create table trig(id serial primary key, v text); "
          "create sequence s; "
          "create function peek() returns trigger language plpgsql as $f$ BEGIN PERFORM count(*) FROM keep; RETURN NEW; END $f$; "
          "create trigger peek before insert on trig for each row execute function peek()")
RESET = "truncate t restart identity; insert into t(v) values ('seed')"
SLICE1 = ["insert into keep values (1, 'left by slice 1')", "select nextval('s')", "insert into t(v) values ('x')"]


@pytest.fixture
def q(tmp_path):
    import tempfile, shutil, subprocess
    base = tempfile.mkdtemp(prefix='fenvix-readset-', dir='/var/tmp'); os.chmod(base, 0o777)
    J = C.Cluster(base, 'j', 56200); J.init(); J.start()
    J.q('create database app', db='postgres'); J.q(SCHEMA)
    js = os.path.join(base, 'jobstart.txt')
    env = dict(os.environ, FP_USER='postgres', FP_PASSWORD='', FP_DB='app')
    r = subprocess.run([sys.executable, os.path.join(C.PROTO, 'svcfp.py'), str(J.port), js, '--jobstart'], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    J.stop(); started = []

    def run(slice2, port=56201):
        """Returns (held, why) of the boundary with the read-set rule, for slice 2 = `slice2` (SQL run in the lane)."""
        sides = {}
        for name, before, p in (('lane', [], port), ('verif', SLICE1, port + 1)):
            c = J.copy_to(name + str(port), p); c.start(); started.append(c)
            for sql in before: c.q(sql)
            c.proxy(); c.mark()
            c.q(RESET, port=c.pport)
            items = os.path.join(base, name + str(port) + '.items')
            os.environ['FP_ITEMS'] = items
            try:
                fp = c.fp(js)
            finally:
                del os.environ['FP_ITEMS']
            sides[name] = (c, fp, c.mark(), open(items).read().splitlines())
        lane = sides['lane'][0]
        conn = dict(host='127.0.0.1', port=lane.port, user='postgres', password='', db='app')
        before = readset.stats(**conn)                       # the boundary: before slice 2's work in the lane
        for sql in slice2: lane.q(sql, port=lane.pport)      # slice 2, through the job's port
        after = readset.stats(**conn)                        # the end of slice 2
        cat = readset.catalog(**conn)
        held, why = boundary.judge(sides['lane'][1], sides['verif'][1], sides['lane'][2], sides['verif'][2], [])
        return readset.judge_boundary(held, why, sides['lane'][3], sides['verif'][3], before, after, cat)

    yield run
    for c in started: c.stop()
    shutil.rmtree(base, ignore_errors=True)


@needs
def test_slice2_reads_a_row_slice1_left_must_fail(q):
    """protects=0 false greens: slice 2 reads `keep`, which differs at the boundary; fails_when=the boundary holds;
    no_claim=reads through a client cache."""
    held, why = q(["select v from keep where id = 1"])
    assert not held, why
    assert 'keep' in why and 'read' in why


@needs
def test_slice2_never_touches_the_differing_relation_must_hold(q):
    """protects=the speed Probe Q promises: `keep` and `s` differ, slice 2 only works on `t` and `other`;
    fails_when=the boundary fails although nothing slice 2 touches reaches `keep` or `s`; no_claim=nothing about
    rekey's own tables (the measured runs)."""
    held, why = q(["insert into t(v) values ('k')", "select count(*) from t", "insert into other(v) values ('o')"])
    assert held, why


@needs
def test_slice2_reaches_it_through_a_foreign_key_must_fail(q):
    """protects=0 false greens through a foreign key: slice 2 inserts into `child`, which references `keep`;
    fails_when=the boundary holds; no_claim=which side of the key slice 2 is on (both are refused)."""
    held, why = q(["insert into child(keep_id) values (null)"])
    assert not held, why
    assert 'keep' in why and 'foreign key' in why


@needs
def test_slice2_reaches_it_through_a_trigger_must_fail(q):
    """protects=0 false greens through a trigger: slice 2 inserts into `trig`, whose trigger reads `keep`;
    fails_when=the boundary holds; no_claim=triggers whose body builds the relation name at run time (refused as doubt
    by readset.judge, not built here)."""
    held, why = q(["insert into trig(v) values ('t')"])
    assert not held, why
    assert 'keep' in why


@needs
def test_differing_sequence_advanced_by_slice2_must_fail(q):
    """protects=0 false greens from a sequence: `s` was advanced by slice 1 (1 in serial, unused in the lane), and
    slice 2 calls nextval on it; fails_when=the boundary holds; no_claim=sequences read through a column default
    (the catalog rule, covered by readset.judge's owned-sequence check)."""
    held, why = q(["select nextval('s')"])
    assert not held, why
    assert 's' in why and 'sequence' in why
