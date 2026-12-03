"""The services hook (runner/lanes/services.py): a private copy of each job service per lane, behind the engine proxy.

Method change M2 (block A trip section 5; amendment 20261203, database session): Postgres the D1 way (pg_basebackup in
the service, docker cp, the image's server on an overlay of the image root and of the copy), Redis/Valkey the same way
(SAVE in the service, docker cp of dump.rdb), each server listening only on a unix socket in the hook's own directory,
and the per-lane per-service proxy on the job's port in the lane's network namespace. Integration: needs root, dockerd
and the job images postgres:16-alpine and valkey/valkey:8.1-alpine. A "lane" here is a network namespace held by a
sleeping process (the engine's lane init stand-in) with a store directory.
"""
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'runner'))
_spec = importlib.util.spec_from_file_location('lanes_hooks', os.path.join(ROOT, 'runner', 'lanes', 'hooks.py'))
H = importlib.util.module_from_spec(_spec); sys.modules['lanes_hooks'] = H; _spec.loader.exec_module(H)

PG, VK = 'postgres:16-alpine', 'valkey/valkey:8.1-alpine'


def _ok():
    if os.geteuid() != 0 or not shutil.which('docker') or not shutil.which('nsenter') or not shutil.which('psql'):
        return False
    return all(subprocess.run(['docker', 'image', 'inspect', i], capture_output=True).returncode == 0 for i in (PG, VK))


needs = pytest.mark.skipif(not _ok(), reason='needs root, dockerd, nsenter, psql and the job images')


def psql_in(pid, sql, port=5432):
    r = subprocess.run(['nsenter', '--net', '-t', str(pid), 'psql', '-h', '127.0.0.1', '-p', str(port), '-U', 'app', '-d', 'appdb',
                        '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql], capture_output=True, text=True, env=dict(os.environ, PGPASSWORD='pw'))
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def resp_in(pid, *args, port=6379):
    code = ("import sys; sys.path.insert(0, %r); from lanes import valkeyfp; c = valkeyfp.Client('127.0.0.1', %d); "
            "r = c.call(*sys.argv[1:]); print(r.decode() if isinstance(r, bytes) else r)") % (os.path.join(ROOT, 'runner'), port)
    r = subprocess.run(['nsenter', '--net', '-t', str(pid), sys.executable, '-c', code, *args], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class Job:
    def __init__(self):
        self.id = uuid.uuid4().hex[:6]
        self.pg, self.vk = 'fxpg-' + self.id, 'fxvk-' + self.id
        subprocess.run(['docker', 'run', '-d', '--name', self.pg, '-e', 'POSTGRES_USER=app', '-e', 'POSTGRES_PASSWORD=pw',
                        '-e', 'POSTGRES_DB=appdb', '-p', '127.0.0.1::5432', PG], check=True, capture_output=True)
        subprocess.run(['docker', 'run', '-d', '--name', self.vk, '-p', '127.0.0.1::6379', VK], check=True, capture_output=True)
        self.pgport = int(subprocess.run(['docker', 'port', self.pg, '5432/tcp'], capture_output=True, text=True).stdout.split(':')[-1])
        self.vkport = int(subprocess.run(['docker', 'port', self.vk, '6379/tcp'], capture_output=True, text=True).stdout.split(':')[-1])
        env = dict(os.environ, PGPASSWORD='pw')
        for _ in range(300):
            if subprocess.run(['psql', '-h', '127.0.0.1', '-p', str(self.pgport), '-U', 'app', '-d', 'appdb', '-qAtXc', 'select 1'],
                              capture_output=True, env=env).returncode == 0:
                break
            time.sleep(0.1)
        # the setup steps
        subprocess.run(['psql', '-h', '127.0.0.1', '-p', str(self.pgport), '-U', 'app', '-d', 'appdb', '-qc',
                        "create table t (id serial primary key, v text); insert into t (v) values ('setup')"], check=True, env=env)
        from lanes import valkeyfp
        c = valkeyfp.Client('127.0.0.1', self.vkport); c.call('SET', 'setup', 'yes'); c.close()
        self.dir = tempfile.mkdtemp(prefix='fxsvc-', dir='/var/tmp')
        self.info = H.JobInfo(project=self.dir, workdir=os.path.join(self.dir, 'work'), state_dir=os.path.join(self.dir, 'state'),
                              env={}, order=['a', 'b'], lanes=2)
        self.hooks = []; self.lanes = []

    def hook(self):
        from lanes import services
        specs = [services.Service(kind='postgres', container=self.pg, port=5432, user='app', password='pw', database='appdb'),
                 services.Service(kind='valkey', container=self.vk, port=6379)]
        hk = services.ServicesHook(specs, cache_dir=os.path.join(self.dir, 'cache'))
        self.hooks.append(hk)
        return hk

    def service_rows(self):
        return subprocess.run(['psql', '-h', '127.0.0.1', '-p', str(self.pgport), '-U', 'app', '-d', 'appdb', '-qAtXc', 'select v from t order by id'],
                              capture_output=True, text=True, env=dict(os.environ, PGPASSWORD='pw')).stdout.split()

    def rm(self):
        # a failing test still leaves nothing behind: every lane it brought up goes down, then the lane inits
        for hk in self.hooks:
            for l in self.lanes:
                hk.lane_down(l.info)
        for l in self.lanes:
            l.kill()
        subprocess.run(['docker', 'rm', '-f', self.pg, self.vk], capture_output=True)
        shutil.rmtree(self.dir, ignore_errors=True)


class Lane:
    def __init__(self, job, n):
        self.p = subprocess.Popen(['unshare', '-n', 'sh', '-c', 'ip link set lo up; exec sleep 600'])
        time.sleep(0.2)
        self.store = os.path.join(job.dir, 'lane%d' % n); os.makedirs(self.store)
        self.root = os.path.join(self.store, 'root'); os.makedirs(self.root)
        self.info = H.LaneInfo(n=n, root=self.root, store=self.store, init_pid=self.p.pid, uid=1001, gid=1001)
        job.lanes.append(self)

    def kill(self):
        if self.p.poll() is None:
            self.p.kill(); self.p.wait()


@pytest.fixture
def job():
    j = Job()
    yield j
    j.rm()


@needs
def test_job_start_copies_and_serves_the_job_ports(job):
    """card: protects=job_start copies every service after the setup steps and names the job's ports as the hook's;
    fails_when=a service is left without a copy (it would stay a door, WJ) or a copy fails silently; no_claim=services
    of other kinds (they stay doors)."""
    hk = job.hook()
    st = hk.job_start(job.info)
    assert st.one_lane is None, st.one_lane
    assert st.ports == {5432, 6379}


@needs
def test_lane_copy_is_private_and_starts_from_setup_state(job):
    """card: protects=a lane sees the services as the setup steps left them, and what a lane writes is invisible to the
    other lane and to the job's real services (D1, now for Valkey too: P6); fails_when=lanes share a server or a copy,
    or the copy misses setup data; no_claim=IPv6 (::1 is not served: this kernel has no IPv6)."""
    hk = job.hook(); hk.job_start(job.info)
    l1, l2 = Lane(job, 1), Lane(job, 2)
    try:
        u1, u2 = hk.lane_up(job.info, l1.info), hk.lane_up(job.info, l2.info)
        assert u1.pids and u2.pids
        assert psql_in(l1.p.pid, 'select v from t order by id') == 'setup'
        assert resp_in(l1.p.pid, 'GET', 'setup') == 'yes'
        psql_in(l1.p.pid, "insert into t (v) values ('lane1')")
        resp_in(l1.p.pid, 'SET', 'lane1', '1')
        assert psql_in(l2.p.pid, 'select v from t order by id') == 'setup'
        assert resp_in(l2.p.pid, 'EXISTS', 'lane1') == '0'
        assert job.service_rows() == ['setup']
        hk.lane_down(l1.info); hk.lane_down(l2.info)
    finally:
        l1.kill(); l2.kill()


@needs
def test_only_the_proxy_holds_the_job_ports_and_servers_have_no_tcp(job):
    """card: protects=in the lane's socket table every socket on a hook port is owned by LaneUp.pids (the proxies), and
    the servers listen on no TCP port at all (R9-2's first condition; a job cannot bypass the proxy); fails_when=a
    server listens on TCP in the lane, or the proxy's pid is not in LaneUp.pids; no_claim=UDP (the services use none)."""
    hk = job.hook(); hk.job_start(job.info)
    l1 = Lane(job, 1)
    try:
        up = hk.lane_up(job.info, l1.info)
        ss = subprocess.run(['nsenter', '--net', '-t', str(l1.p.pid), 'ss', '-tlnpH'], capture_output=True, text=True).stdout
        listeners = [x for x in ss.splitlines() if x.strip()]
        ports = {int(x.split()[3].rsplit(':', 1)[1]) for x in listeners}
        assert ports == {5432, 6379}, ss
        import re
        owners = {int(p) for x in listeners for p in re.findall(r'pid=(\d+)', x)}
        assert owners and owners <= up.pids, (owners, up.pids)
        for p in up.paths:
            assert not p.startswith(l1.root + '/')
        hk.lane_down(l1.info)
    finally:
        l1.kill()


@needs
def test_hold_records_byte_hashes_equal_for_equal_sessions(job):
    """card: protects=at each hold the hook records, per service and per connection, the hash of the bytes the service
    sent since the previous hold, and two lanes running the same queries record equal hashes although their backends'
    pid and secret differ; fails_when=per-run values (BackendKeyData) or engine traffic (the fingerprint's own
    connections) enter the hashes; no_claim=equality when the job's queries differ in timing-dependent output."""
    hk = job.hook(); hk.job_start(job.info)
    l1, l2 = Lane(job, 1), Lane(job, 2)
    try:
        for l in (l1, l2):
            hk.lane_up(job.info, l.info)
            assert hk.hold(l.info, 'pre').fail_closed is None
            psql_in(l.p.pid, "select v from t order by id")
            resp_in(l.p.pid, 'GET', 'setup')
            hk.fingerprints(l.info)            # engine traffic between holds: must not be hashed
            assert hk.hold(l.info, 'a').fail_closed is None
        r1, r2 = hk.byte_hashes(l1.info, 'a'), hk.byte_hashes(l2.info, 'a')
        assert set(r1) == {'postgres:5432', 'valkey:6379'}
        assert r1 == r2
        assert all(len(v) == 1 for v in r1.values())   # one job connection per service, none from the engine
        hk.lane_down(l1.info); hk.lane_down(l2.info)
    finally:
        l1.kill(); l2.kill()


@needs
def test_fingerprints_equal_after_equal_work_and_differ_otherwise(job):
    """card: protects=the hook's fingerprints (Postgres plain and canon, Valkey) are equal between two lanes after the
    same work and different after different work; fails_when=the boundary check would compare unequal states as equal
    or equal states as unequal; no_claim=the boundary rule itself (M0's engine)."""
    hk = job.hook(); hk.job_start(job.info)
    l1, l2 = Lane(job, 1), Lane(job, 2)
    try:
        for l in (l1, l2):
            hk.lane_up(job.info, l.info)
            psql_in(l.p.pid, "truncate t restart identity; insert into t (v) values ('x')")
            resp_in(l.p.pid, 'SET', 'k', 'v')
        f1, f2 = hk.fingerprints(l1.info), hk.fingerprints(l2.info)
        assert f1['postgres:5432']['canon'] == f2['postgres:5432']['canon']
        assert f1['valkey:6379'] == f2['valkey:6379']
        resp_in(l2.p.pid, 'SET', 'k', 'w')
        psql_in(l2.p.pid, "insert into t (v) values ('y')")
        f2 = hk.fingerprints(l2.info)
        assert f1['postgres:5432']['canon'] != f2['postgres:5432']['canon']
        assert f1['valkey:6379'] != f2['valkey:6379']
        hk.lane_down(l1.info); hk.lane_down(l2.info)
    finally:
        l1.kill(); l2.kill()


@needs
def test_lane_down_leaves_nothing(job):
    """card: protects=lane_down stops the lane's servers and proxies and removes their mounts; fails_when=a server or a
    mount outlives its lane (the next run would see it); no_claim=a server killed from outside."""
    hk = job.hook(); hk.job_start(job.info)
    l1 = Lane(job, 1)
    try:
        up = hk.lane_up(job.info, l1.info)
        hk.lane_down(l1.info)
        time.sleep(0.3)
        for p in up.pids | hk.server_pids(l1.info):
            assert not os.path.exists('/proc/%d' % p) or open('/proc/%d/stat' % p).read().split(') ')[1][0] == 'Z'
        mounts = open('/proc/self/mounts').read()
        assert l1.store not in mounts
    finally:
        l1.kill()


@needs
def test_copy_failure_runs_the_job_in_one_lane(job):
    """card: protects=a service whose copy cannot be taken makes the job run in one lane, with the reason (fail-closed);
    fails_when=lanes start without a copy of a service; no_claim=partial copies (the copy is all or nothing)."""
    from lanes import services
    hk = services.ServicesHook([services.Service(kind='postgres', container='fx-no-such-container', port=5432, user='app',
                                                 password='pw', database='appdb')], cache_dir=os.path.join(job.dir, 'cache'))
    st = hk.job_start(job.info)
    assert st.one_lane and 'copy' in st.one_lane
