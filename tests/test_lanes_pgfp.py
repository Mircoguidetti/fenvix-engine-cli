"""The Postgres fingerprint of a lane's private server (method change M2; amendment 20261203, database session).

Two forms, both callable (probe P5 measures with and without): 'plain', fp2's coverage (new-brain
rule11-iso-probes/d1docker/fp2.sh: live rows of user tables in ctid order, every sequence's value, every pg_catalog
table minus the fixed volatile set, settings, postgresql.auto.conf, prepared transactions, replication slots,
subscriptions), and 'canon', the same with pg_class.relfilenode written as 'jobstart' (equal to the value at job start
for that oid) or 'new'. Runs against real PostgreSQL 16 (the job image postgres:16-alpine) through dockerd, with the
image's own psql (hook interface amendment 20261203 point 3: never the host's client), reached here with `docker exec`.
"""
import os
import shutil
import subprocess
import sys
import time
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'runner'))

IMAGE = 'postgres:16-alpine'


def _docker_ok():
    if not shutil.which('docker'):
        return False
    r = subprocess.run(['docker', 'image', 'inspect', IMAGE], capture_output=True)
    return r.returncode == 0


needs = pytest.mark.skipif(not _docker_ok(), reason='needs dockerd and the image postgres:16-alpine')

SCHEMA = ("create table t (id serial primary key, v text); insert into t (v) values ('a'), ('b'); "
          "create table u (id serial primary key, w text)")


class Server:
    """A server on a random host port. image=None: a fresh one from the job image (data outside the image's volume, in
    /pgdata), with SCHEMA; image=<tag>: a copy started from a committed base (the lanes' situation: copies of one)."""
    def __init__(self, image=None, fresh=IMAGE):
        self.name = 'fxfp-' + uuid.uuid4().hex[:8]
        subprocess.run(['docker', 'run', '-d', '--name', self.name, '-e', 'POSTGRES_USER=app', '-e', 'POSTGRES_PASSWORD=pw',
                        '-e', 'POSTGRES_DB=appdb', '-e', 'PGDATA=/pgdata', '-p', '127.0.0.1::5432', image or fresh,
                        '-c', 'max_prepared_transactions=5'], check=True, capture_output=True)
        out = subprocess.run(['docker', 'port', self.name, '5432/tcp'], capture_output=True, text=True, check=True).stdout
        self.port = int(out.split(':')[-1])
        for _ in range(300):
            if self.q_ok('select 1'):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError('server not ready')
        if image is None:
            self.q(SCHEMA)

    def q_ok(self, sql):
        return subprocess.run(['psql', '-h', '127.0.0.1', '-p', str(self.port), '-U', 'app', '-d', 'appdb', '-qAtXc', sql],
                              capture_output=True, env=dict(os.environ, PGPASSWORD='pw')).returncode == 0

    def q(self, sql):
        r = subprocess.run(['psql', '-h', '127.0.0.1', '-p', str(self.port), '-U', 'app', '-d', 'appdb', '-qAtX',
                            '-v', 'ON_ERROR_STOP=1', '-c', sql], capture_output=True, text=True, env=dict(os.environ, PGPASSWORD='pw'))
        assert r.returncode == 0, r.stderr
        return r.stdout

    def conn(self):
        from lanes import pgfp
        # the image's own psql, inside the server's own root (here: the container)
        return pgfp.Conn('127.0.0.1', 5432, 'app', 'pw', 'appdb', psql=['docker', 'exec', '-i', self.name, 'psql'])

    def rm(self):
        subprocess.run(['docker', 'rm', '-f', self.name], capture_output=True)


IMAGES = ['postgres:16-alpine', 'postgres:17-alpine', 'postgres:18-alpine', 'pgvector/pgvector:pg16']


@pytest.fixture(scope='module', params=IMAGES)
def base_image(request):
    """Every test that uses two servers runs on each image E5 accepts (hook interface amendment section 10)."""
    if subprocess.run(['docker', 'image', 'inspect', request.param], capture_output=True).returncode != 0:
        pytest.skip('%s not present' % request.param)
    s = Server(fresh=request.param)
    tag = 'fxfp-base:' + uuid.uuid4().hex[:8]
    subprocess.run(['docker', 'stop', s.name], check=True, capture_output=True)
    subprocess.run(['docker', 'commit', s.name, tag], check=True, capture_output=True)
    s.rm()
    yield tag
    subprocess.run(['docker', 'rmi', '-f', tag], capture_output=True)


@pytest.fixture
def two(base_image):
    a, b = Server(base_image), Server(base_image)
    yield a, b
    a.rm(); b.rm()


@needs
def test_same_state_same_fingerprints(two):
    """card: protects=two servers in the same logical and physical state give equal plain and canon fingerprints;
    fails_when=the fingerprint reads something that differs between identical servers (start time, pids, stats), so
    every boundary fails; no_claim=equality across Postgres versions or images."""
    from lanes import pgfp
    a, b = two
    ja, jb = pgfp.jobstart(a.conn()), pgfp.jobstart(b.conn())
    fa, fb = pgfp.fingerprint(a.conn(), ja), pgfp.fingerprint(b.conn(), jb)
    assert fa['plain'] == fb['plain']
    assert fa['canon'] == fb['canon']


@needs
def test_relfilenode_canonicalised_only_in_canon(two):
    """card: protects=a TRUNCATE that gives the same rows on a different storage number (relfilenode) is equal under
    'canon' and different under 'plain' (decision 1 of the amendment: relfilenode is a declared limit); fails_when=
    canon still sees the storage number (no TRUNCATE suite could ever pass a boundary), or plain stops seeing it (P5
    could not measure the difference); no_claim=that a test reading relfilenode is caught by canon (it is not: the
    declared limit)."""
    from lanes import pgfp
    a, b = two
    ja, jb = pgfp.jobstart(a.conn()), pgfp.jobstart(b.conn())
    a.q("truncate t restart identity; insert into t (v) values ('x')")
    b.q("create table scratch (i int); drop table scratch; truncate t restart identity; insert into t (v) values ('x')")
    assert a.q("select relfilenode from pg_class where relname='t'") != b.q("select relfilenode from pg_class where relname='t'")
    fa, fb = pgfp.fingerprint(a.conn(), ja), pgfp.fingerprint(b.conn(), jb)
    assert fa['canon'] == fb['canon']
    assert fa['plain'] != fb['plain']


@needs
def test_rows_differ_in_both_forms(two):
    """card: protects=a different live row, or a different sequence value, changes both forms; fails_when=a content
    difference is hidden by the canonicalisation; no_claim=row order without ORDER BY (D5, declared)."""
    from lanes import pgfp
    a, b = two
    ja, jb = pgfp.jobstart(a.conn()), pgfp.jobstart(b.conn())
    a.q("insert into u (w) values ('p')")
    b.q("insert into u (w) values ('q')")
    fa, fb = pgfp.fingerprint(a.conn(), ja), pgfp.fingerprint(b.conn(), jb)
    assert fa['canon'] != fb['canon'] and fa['plain'] != fb['plain']
    b.q("update u set w = 'p'")
    fb = pgfp.fingerprint(b.conn(), jb)
    assert fa['canon'] == fb['canon']
    b.q("select nextval('u_id_seq')")      # only the sequence moves
    fb = pgfp.fingerprint(b.conn(), jb)
    assert fa['canon'] != fb['canon']


@needs
def test_rewrite_versus_no_rewrite_differs_in_canon(two):
    """card: protects=canon tells 'rewritten since job start' from 'not rewritten' (jobstart against new), so a
    TRUNCATE on one side and a DELETE on the other is a difference; fails_when=canon drops relfilenode altogether
    (that would be a wider exemption than the one decided); no_claim=nothing beyond pg_class."""
    from lanes import pgfp
    a, b = two
    ja, jb = pgfp.jobstart(a.conn()), pgfp.jobstart(b.conn())
    a.q("truncate u")
    b.q("delete from u")
    fa, fb = pgfp.fingerprint(a.conn(), ja), pgfp.fingerprint(b.conn(), jb)
    assert fa['canon'] != fb['canon']


@needs
def test_server_state_prepared_xact_and_slot(two):
    """card: protects=a prepared transaction and a replication slot change the server part, and both come back after
    commit or drop (J8 a, b); fails_when=server-wide state a test can leave is outside the fingerprint; no_claim=
    subscriptions (covered by the same query, not exercised here)."""
    from lanes import pgfp
    a, _ = two
    ja = pgfp.jobstart(a.conn())
    f0 = pgfp.fingerprint(a.conn(), ja)
    a.q("begin; insert into u (w) values ('z'); prepare transaction 'fx1'")
    f1 = pgfp.fingerprint(a.conn(), ja)
    assert f1['server'] != f0['server']
    a.q("rollback prepared 'fx1'")
    f2 = pgfp.fingerprint(a.conn(), ja)
    assert f2['server'] == f0['server']
    a.q("select pg_create_physical_replication_slot('fxs')")
    f3 = pgfp.fingerprint(a.conn(), ja)
    a.q("select pg_drop_replication_slot('fxs')")
    f4 = pgfp.fingerprint(a.conn(), ja)
    assert f3['server'] != f2['server'] and f4['server'] == f2['server']


@needs
def test_unlogged_tables_counted(two):
    """card: protects=an unlogged table is reported (its rows are not in a copy taken from WAL-replayed data, so the
    caller can fall back); fails_when=an unlogged table goes unreported; no_claim=what the caller does with it."""
    from lanes import pgfp
    a, _ = two
    ja = pgfp.jobstart(a.conn())
    assert pgfp.fingerprint(a.conn(), ja)['unlogged'] == {'appdb': 0, 'postgres': 0, 'template1': 0}
    a.q("create unlogged table ul (i int)")
    assert pgfp.fingerprint(a.conn(), ja)['unlogged']['appdb'] == 1


def test_unreachable_server_raises():
    """card: protects=a fingerprint that cannot be taken raises (fail-closed: the caller treats it as a failed
    boundary); fails_when=an unreachable server yields an empty or partial fingerprint that could compare equal;
    no_claim=timeouts on a hung server."""
    from lanes import pgfp
    with pytest.raises(pgfp.FingerprintError):
        pgfp.fingerprint(pgfp.Conn('127.0.0.1', 1, 'app', 'pw', 'appdb', psql=['psql']), {})


@needs
def test_digest_is_one_string_for_the_contract(two):
    """card: protects=digest() gives the one string per service the hook contract carries (canonical form: every
    database's canon hash and the server hash), equal for equal states and different otherwise; fails_when=the digest
    drops the server part or a database, or follows 'plain'; no_claim=nothing beyond fingerprint()."""
    from lanes import pgfp
    a, b = two
    ja, jb = pgfp.jobstart(a.conn()), pgfp.jobstart(b.conn())
    a.q("truncate t restart identity"); b.q("create table s (i int); drop table s; truncate t restart identity")
    da, db_ = pgfp.digest(pgfp.fingerprint(a.conn(), ja)), pgfp.digest(pgfp.fingerprint(b.conn(), jb))
    assert isinstance(da, str) and da == db_
    b.q("begin; insert into u (w) values ('z'); prepare transaction 'fx2'")
    assert pgfp.digest(pgfp.fingerprint(b.conn(), jb)) != da
    b.q("rollback prepared 'fx2'")
