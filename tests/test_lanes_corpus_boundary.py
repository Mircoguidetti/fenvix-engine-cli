"""Corpus: M2's boundary check (block A step-1 trip, section 5; probe P5's must-fail cases and the control).

The fixtures are the trip's `rule11-iso-probes/blockA-trip/reset_point.sh` (new-brain 8a87c58) cases 1, 2, 3 and 4, and
P5's "reset that reads a value and keeps it in a module variable", run on real PostgreSQL 16 through the prototype's
own pieces: the service proxy (`harness/lanes/proto/proxy.py`), the fingerprint (`svcfp.py`, fp2 with relfilenode
canonicalised) and the rule (`boundary.judge`). Each case builds a lane state and a verification state from the
job-start state J, runs file K's prefix (its reset, the first beforeEach) through each side's proxy, and judges at K's
reset hold. Needs root, the user `postgres` and the PostgreSQL 16 server binaries (/usr/lib/postgresql/16/bin).
"""
import json, os, shutil, socket, subprocess, sys, time
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = os.path.join(ROOT, 'harness', 'lanes', 'proto')
sys.path.insert(0, PROTO)
import boundary  # noqa: E402

PGBIN = '/usr/lib/postgresql/16/bin'
needs = pytest.mark.skipif(os.geteuid() != 0 or not os.path.exists(PGBIN + '/postgres'),
                           reason='needs root and the PostgreSQL 16 server binaries (the corpus machine has both)')
RESET = ("DO $r$ BEGIN IF EXISTS (SELECT 1 FROM tenants) OR EXISTS (SELECT 1 FROM users) OR EXISTS (SELECT 1 FROM tokens) "
         "THEN TRUNCATE tenants, users RESTART IDENTITY CASCADE; END IF; END $r$")
SCHEMA = ("create table tenants(id serial primary key, name text); "
          "create table users(id serial primary key, tenant_id int references tenants on delete cascade, email text); "
          "create table tokens(id serial primary key, user_id int references users); "
          "create table audit(x text); create table hist(n int)")
def X(audit): return ("%s; insert into tenants(name) values ('tx'); insert into users(tenant_id,email) select id,'x@t' from tenants; "
                      "insert into tokens(user_id) select id from users%s" % (RESET, "; insert into audit values ('%s')" % audit if audit else ''))


class Cluster:
    def __init__(self, base, name, port):
        self.dir = os.path.join(base, name); self.port = port; self.base = base; self.name = name; self.px = None
    def pg(self, *a, **k):
        return subprocess.run(['runuser', '-u', 'postgres', '--'] + list(a), capture_output=True, text=True, **k)
    def init(self):
        r = self.pg(PGBIN + '/initdb', '-D', self.dir, '-A', 'trust', '-U', 'postgres'); assert r.returncode == 0, r.stderr
    def copy_to(self, name, port):
        c = Cluster(self.base, name, port); subprocess.run(['cp', '-a', self.dir, c.dir], check=True); return c   # keeps the owner
    def start(self):
        r = self.pg(PGBIN + '/pg_ctl', '-D', self.dir, '-w', '-l', self.dir + '.log', '-o',
                    "-p %d -k %s -c listen_addresses=127.0.0.1" % (self.port, self.base), 'start')
        assert r.returncode == 0, r.stderr + open(self.dir + '.log').read()
    def stop(self):
        if self.px: self.px.kill(); self.px.wait(); self.px = None
        self.pg(PGBIN + '/pg_ctl', '-D', self.dir, '-w', 'stop')
    def q(self, sql, port=None, db='app'):
        r = subprocess.run(['psql', '-h', '127.0.0.1', '-p', str(port or self.port), '-U', 'postgres', '-d', db, '-qAtX',
                            '-v', 'ON_ERROR_STOP=1', '-c', sql], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout + r.stderr
    def proxy(self):
        self.ctl = os.path.join(self.base, self.name + '.sock'); self.pport = self.port + 1000
        self.px = subprocess.Popen([sys.executable, os.path.join(PROTO, 'proxy.py'), str(self.pport), str(self.port), self.ctl])
        for _ in range(100):
            if os.path.exists(self.ctl): break
            time.sleep(0.05)
    def mark(self):
        s = socket.socket(socket.AF_UNIX); s.connect(self.ctl); s.sendall(b'mark\n')
        return json.loads(s.makefile().readline())
    def fp(self, js):
        env = dict(os.environ, FP_USER='postgres', FP_PASSWORD='', FP_DB='app')
        r = subprocess.run([sys.executable, os.path.join(PROTO, 'svcfp.py'), str(self.port), js], capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stderr
        return r.stdout


@pytest.fixture
def job():
    import tempfile
    base = tempfile.mkdtemp(prefix='fenvix-corpus-', dir='/var/tmp'); os.chmod(base, 0o777)   # postgres must reach it
    J = Cluster(base, 'j', 56100); J.init(); J.start()
    J.q('create database app', db='postgres'); J.q(SCHEMA)
    js = os.path.join(base, 'jobstart.txt')
    r = subprocess.run([sys.executable, os.path.join(PROTO, 'svcfp.py'), str(J.port), js, '--jobstart'], capture_output=True, text=True,
                       env=dict(os.environ, FP_USER='postgres', FP_PASSWORD='', FP_DB='app'))
    assert r.returncode == 0, r.stderr
    J.stop()
    started = []
    def side(name, port, before, prefix):
        """A state from J: `before` (earlier files, no proxy), then K's prefix through the proxy; returns what the
        engine records at K's reset hold: the fingerprint text and the proxy's interval since K's start."""
        c = J.copy_to(name, port); c.start(); started.append(c)
        for sql in before: c.q(sql)
        c.proxy(); c.mark()                   # the hold before K: a new interval starts
        c.q(prefix, port=c.pport)             # K's reset, through the proxy
        return c.fp(js), c.mark()
    yield side
    for c in started: c.stop()
    shutil.rmtree(base, ignore_errors=True)


@needs
def test_cases_1_and_2_lane_without_overlap_must_fail(job):
    """protects=0 false greens at a slice boundary; fails_when=the boundary holds for a lane that never saw X's audit row
    (the trip's case 1: a lane-only reset rule says PROVEN, K reads audit_rows=0 in the lane and 1 in serial; case 2: the
    verification from the true state differs); no_claim=SQL stand-ins for rekey's files, psql for the job's client."""
    lane = job('lane', 56101, [], RESET)
    verif = job('verif', 56102, [X('X')], RESET)
    held, why = boundary.judge(lane[0], verif[0], lane[1], verif[1], [])
    assert not held, 'must fail: %s' % why
    assert 'bytes' in why          # the reset printed a NOTICE in the verification only (it found rows to truncate)


@needs
def test_case_3_overlap_with_a_different_row_must_fail(job):
    """protects=the overlap alone is no proof; fails_when=the boundary holds although the overlap run left another audit
    row than the true predecessor (trip case 3); no_claim=the overlap's own rule (its writes against slice i's lookups)
    is decide_m's, not tested here."""
    lane = job('lane', 56103, [X('Xprime')], RESET)
    verif = job('verif', 56104, [X('X')], RESET)
    held, why = boundary.judge(lane[0], verif[0], lane[1], verif[1], [])
    assert not held, 'must fail: %s' % why
    assert 'fingerprint' in why


@needs
def test_module_variable_reset_must_fail(job):
    """protects=0 false greens from a value the reset reads and keeps in memory (P5's module-variable case); fails_when=
    the boundary holds when both databases are equal at the hold but the reset read different rows on its way (the
    process keeps what it read); no_claim=the bytes are psql's output stand-in for a driver's."""
    reset_m = 'select n from hist; truncate audit, hist; ' + RESET
    lane = job('lane', 56105, ['insert into hist values (0)'], reset_m)
    verif = job('verif', 56106, ['insert into hist values (1)'], reset_m)
    held, why = boundary.judge(lane[0], verif[0], lane[1], verif[1], [])
    assert not held, 'must fail: %s' % why
    assert why.startswith('service bytes'), why   # the databases are equal at the hold: only the bytes catch it


@needs
def test_case_4_control_must_hold(job):
    """protects=the speed the method promises on a branching reset; fails_when=the boundary fails although the overlap
    lane reaches the true predecessor's state (trip case 4: X writes only reset tables); no_claim=a held boundary here
    proves the rule on SQL stand-ins only; rekey's own boundaries are P5's measured runs."""
    lane = job('lane', 56107, [X(None)], RESET)
    verif = job('verif', 56108, [X(None)], RESET)
    held, why = boundary.judge(lane[0], verif[0], lane[1], verif[1], [])
    assert held, why


@needs
def test_case_4_history_plain_fingerprint_fails_canonical_holds(job):
    """protects=the relfilenode decision of the amendment (decision 1) on a number; fails_when=canonicalising does not
    remove the difference that only TRUNCATE's new relfilenodes make, or the plain fingerprint hides it; no_claim=the
    temp-schema part of the trip's case 5 is not built here (speed only)."""
    lane = job('lane', 56109, [X(None)], RESET)
    verif = job('verif', 56110, [X(None), X(None), X(None)], RESET)
    plain = boundary.judge(lane[0], verif[0], lane[1], verif[1], [], 'plain')
    canon = boundary.judge(lane[0], verif[0], lane[1], verif[1], [], 'canon')
    assert not plain[0] and 'fingerprint' in plain[1]
    assert canon[0], canon[1]
