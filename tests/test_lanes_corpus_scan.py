"""Corpus: the provability scan's must-fail fixtures (new-brain specs/20261203-provability-scan.md, point 1), on real
PostgreSQL 16 through the prototype's proxy, fingerprint (svcfp.py), boundary.judge and readset.judge_boundary
(unchanged), plus the scan's own computation (harness/lanes/proto/scan.py) and the engine's I1 rule (boundary.i1).

A "file" here is SQL: its reset (the first beforeEach) and its body. The serial scan runs every file in one server with
a hold after each file (counters) and a reset hold in each (fingerprint and bytes since the previous hold); fresh-at-k
starts from the job-start copy, runs file k-1 in full, then file k to its reset hold. Cut k is judged with
items_lane = fresh-at-k, items_verif = serial at k's reset hold, before = the counters at k-1's hold, after = the
counters at the slice end (with I1: the end of the job). Needs root, the user `postgres` and PostgreSQL 16.
"""
import os
import shutil
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_lanes_corpus_boundary as C  # noqa: E402
import boundary  # noqa: E402
import readset  # noqa: E402
import scan  # noqa: E402

needs = C.needs
SCHEMA = ("create table t(id serial primary key, v text); create table x(id int primary key, v text); "
          "create table u(id int primary key); create table w(id serial primary key, v text)")
RESET = "truncate t restart identity"          # the suite's reset: empties t only
CONN = dict(host='127.0.0.1', user='postgres', password='', db='app')


class App:
    """One app's job-start server and the scan's records for a list of files [(name, body_sqls)]."""

    def __init__(self, base, port):
        self.base = base; self.port = port; self.n = 0; self.started = []
        self.J = C.Cluster(base, 'j', port); self.J.init(); self.J.start()
        self.J.q('create database app', db='postgres'); self.J.q(SCHEMA)
        self.js = os.path.join(base, 'jobstart.txt')
        r = subprocess.run([sys.executable, os.path.join(C.PROTO, 'svcfp.py'), str(port), self.js, '--jobstart'], capture_output=True,
                           text=True, env=dict(os.environ, FP_USER='postgres', FP_PASSWORD='', FP_DB='app'))
        assert r.returncode == 0, r.stderr
        self.J.stop()

    def server(self):
        self.n += 1; c = self.J.copy_to('c%d' % self.n, self.port + self.n); c.start(); c.proxy(); self.started.append(c)
        return c

    def reset_hold(self, c):
        items = os.path.join(self.base, 'items-%d' % self.n)
        os.environ['FP_ITEMS'] = items
        try:
            fp = c.fp(self.js)
        finally:
            del os.environ['FP_ITEMS']
        return {'fp': fp, 'bytes': c.mark(), 'items': open(items).read().splitlines()}

    def run_file(self, c, body):
        c.q(RESET, port=c.pport)
        r = self.reset_hold(c)
        for sql in body: c.q(sql, port=c.pport)
        return r

    def scan(self, files):
        """The serial scan and fresh-at-k for every k >= 1, as scan.py's inputs."""
        c = self.server(); c.mark()
        stats = {'pre': readset.stats(port=c.port, **CONN)}; serial = {}
        for k, (_, body) in enumerate(files):
            serial[k] = self.run_file(c, body); c.mark()
            stats[k] = readset.stats(port=c.port, **CONN)
        cat = readset.catalog(port=c.port, **CONN)
        fresh = {}
        for k in range(1, len(files)):
            f = self.server()
            f.mark()                                   # the proxy is up (its control socket answers)
            for sql in [RESET] + files[k - 1][1]: f.q(sql, port=f.pport)
            f.mark()
            f.q(RESET, port=f.pport); fresh[k] = self.reset_hold(f)
            f.stop()
        return serial, fresh, stats, cat

    def stop(self):
        for c in self.started: c.stop()


PORTS = iter(range(21300, 22000, 20))   # each test its own ports (a stopping postmaster can hold one briefly)


@pytest.fixture
def app():
    base = tempfile.mkdtemp(prefix='fenvix-scan-', dir='/var/tmp'); os.chmod(base, 0o777)
    a = App(base, next(PORTS))
    yield a
    a.stop(); shutil.rmtree(base, ignore_errors=True)


def cuts(app, files):
    serial, fresh, stats, cat = app.scan(files)
    return {k: scan.cut(k, len(files), serial, fresh, stats, cat, 'app', unflushed=set()) for k in range(1, len(files))}


PRE = ("p0", ["insert into x values (1, 'from file 0')"])   # file 0 writes x, which the reset never empties


@needs
def test_1_first_file_only_reader_is_unprovable(app):
    """protects=0 false greens at the slice's first file; fails_when=cut 2 is provable although file 2 (the slice's
    first file, its only reader) reads x, which differs (the lane from file 1 lacks file 0's row); no_claim=reads by
    later files (fixture 2)."""
    r = cuts(app, [PRE, ("f1", ["insert into t(v) values ('a')"]), ("f2", ["select v from x"]), ("f3", ["select 1"])])
    assert not r[2]['provable'], r[2]
    assert 'x' in r[2]['why']


@needs
def test_2_last_file_last_statement_reader_is_unprovable(app):
    """protects=the window reaches the slice end; fails_when=cut 2 is provable although the job's last file reads x in
    its last statement; no_claim=driver-side caching."""
    r = cuts(app, [PRE, ("f1", ["select 1"]), ("f2", ["select 1"]), ("f3", ["insert into w(v) values ('w')", "select v from x"])])
    assert not r[2]['provable'], r[2]


@needs
def test_3_fixed_row_by_the_previous_file_is_provable(app):
    """protects=the speed fresh-at-k buys: file k-1 writes a fixed row into x (outside the reset), the slice reads it,
    and the lane running k-1 first has the same row; fails_when=cut 1 is unprovable; no_claim=rows that depend on
    earlier state (fixture 4)."""
    r = cuts(app, [("f0", ["select 1"]), ("f1", ["insert into x values (7, 'fixed') on conflict do nothing"]),
                   ("f2", ["select v from x"]), ("f3", ["select count(*) from x"])])
    assert r[2]['provable'], r[2]
    assert r[2]['differing'] == []


@needs
def test_4_conditional_insert_on_earlier_state_is_unprovable(app):
    """protects=0 false greens when file k-1's write depends on state before it: it inserts into w only when u is
    empty; serial (u filled by file 0) inserts nothing, the lane from file k-1 inserts; the slice reads w;
    fails_when=cut 2 is provable; no_claim=a slice that never reads w or u (the rule then proves it, by design)."""
    r = cuts(app, [("f0", ["insert into u values (1)"]), ("f1", ["select 1"]),
                   ("f2", ["insert into w(v) select 'only-if-u-empty' where not exists (select 1 from u)"]),
                   ("f3", ["select count(*) from w"])])
    assert not r[3]['provable'], r[3]
    assert 'w' in r[3]['why'] or 'u' in r[3]['why']


def test_5_four_balanced_cuts_with_a_dns_door_not_counted():
    """protects=the founder's count: an app with 4 balanced provable cuts and one DNS door is "fits pending doors";
    fails_when=it is counted as fitting; no_claim=the door's design (not in the order)."""
    times = [10.0] * 8
    prov = {k: {'provable': True} for k in range(1, 8)}
    r = scan.largest(times, prov, file_doors={5: ['DNS']}, job_doors=[])
    assert r['S'] >= 4
    assert r['status'] == 'fits pending doors' and r['counted'] is False
    r = scan.largest(times, prov, file_doors={}, job_doors=[])
    assert r['S'] == 8 and r['status'] == 'candidate (confirming run)' and r['counted'] is False   # counted only after the run
    r = scan.largest(times, prov, file_doors={}, job_doors=['DNS'])
    assert r['status'] == 'fits pending doors'


@needs
def test_6_engine_i1_item_held_at_boundary_2_read_by_slice_3_fails(app):
    """protects=0 false greens at the third slice: slice 1 writes x, slice 2 never touches x (boundary 2 holds by the
    read-set rule), slice 3 reads x; boundary 3's verification starts from lane 2's end, which lacks x as lane 3 does,
    so only I1 catches it; fails_when=the engine's boundary 3 holds; no_claim=the scan's own I1 (cut judged to the job
    end, fixture 2)."""
    c = app.server(); c.mark()
    before3 = readset.stats(port=c.port, **CONN)
    c.q("select v from x", port=c.pport)                      # slice 3 reads the carried item
    after3 = readset.stats(port=c.port, **CONN); cat = readset.catalog(port=c.port, **CONN)
    entries = lambda: [{'slice': 2, 'held': True, 'why': 'held by the read-set rule: x differ, none read by slice 2', 'carried': ['x']},
                       {'slice': 3, 'held': True, 'why': None}]
    out = boundary.apply_i1(entries(), {3: (before3, after3, cat)})
    assert out[1]['held'] is False and 'I1' in out[1]['why'] and 'x' in out[1]['why']
    quiet = boundary.apply_i1(entries(), {3: (before3, before3, cat)})
    assert quiet[1]['held'] is True


@needs
def test_7_relation_the_reset_empties_is_not_differing(app):
    """protects=the reset's own tables never count as differing; fails_when=t (emptied by the reset) is reported as
    differing at cut 2 although file 0 and file 1 fill it; no_claim=tables the reset leaves (fixtures 1-4)."""
    r = cuts(app, [("f0", ["insert into t(v) values ('a'), ('b')"]), ("f1", ["insert into t(v) values ('c')"]),
                   ("f2", ["select count(*) from t"]), ("f3", ["select 1"])])
    assert r[2]['provable'], r[2]
    assert 'public.t' not in r[2]['differing'] and r[2]['differing'] == []
