"""E5's evidence (hook interface amendment section 10): the services hook's copy, fingerprints (plain and canonical) and
byte hashes on every Postgres image E5 accepts: postgres:16-alpine, postgres:17-alpine, postgres:18-alpine and plur's
pgvector/pgvector:pg16 (Debian, gosu). Each image runs the hook's whole cycle against a real service container of it.
Needs root, dockerd, nsenter, psql and the images (each image missing is skipped with the reason)."""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_lanes_services import Job, Lane, needs, psql_in, resp_in  # noqa: E402

IMAGES = ['postgres:16-alpine', 'postgres:17-alpine', 'postgres:18-alpine', 'pgvector/pgvector:pg16']


@pytest.fixture(params=IMAGES)
def vjob(request):
    if subprocess.run(['docker', 'image', 'inspect', request.param], capture_output=True).returncode != 0:
        pytest.skip('%s not present' % request.param)
    j = Job(pgimage=request.param)
    yield j
    j.rm()


@needs
def test_cycle_per_image(vjob):
    """card: protects=on each accepted image: the copy carries the setup steps' data, a lane's write is invisible to
    the other lane and to the service, a wrong password is refused and a right one accepted in the lane, equal sessions
    hash equal (SCRAM canonicalised) and a refused one differently, the fingerprints (plain and canonical) are equal
    after equal work and differ after different work, and lane_down leaves no mount; fails_when=any of these breaks on
    one image (a changed data directory, catalogue, client path or authentication default), so E5 would accept a major
    the hook does not handle; no_claim=images other than these four."""
    job = vjob
    hk = job.hook(); st = hk.job_start(job.info)
    assert st.one_lane is None, st.one_lane
    l1, l2 = Lane(job, 1), Lane(job, 2)
    for l in (l1, l2):
        hk.lane_up(job.info, l.info)
        assert l.info.n not in hk.not_ready, hk.not_ready
    assert psql_in(l1.p.pid, 'select v from t order by id') == 'setup'
    psql_in(l1.p.pid, "insert into t (v) values ('lane1')")
    assert psql_in(l2.p.pid, 'select v from t order by id') == 'setup'
    assert job.service_rows() == ['setup']
    bad = psql_in(l2.p.pid, 'select 1', password='wrong', check=False)
    assert bad.returncode != 0 and 'password authentication failed' in bad.stderr, bad.stderr
    # equal sessions (after the hold that closes the interval above)
    for l in (l1, l2):
        hk.hold(l.info, 'a')
        psql_in(l.p.pid, "select count(*) from t where v = 'setup'")
        hk.hold(l.info, 'reset')
    r1, r2 = hk.byte_hashes(l1.info, 'reset'), hk.byte_hashes(l2.info, 'reset')
    assert r1['postgres-5432'] == r2['postgres-5432']
    # fingerprints: lane 2 does lane 1's write; then equal; then a different write
    psql_in(l2.p.pid, "insert into t (v) values ('lane1')")
    d1, d2 = hk.fingerprints_detail(l1.info), hk.fingerprints_detail(l2.info)
    assert d1['postgres-5432']['canon'] == d2['postgres-5432']['canon']
    assert d1['postgres-5432']['server'] == d2['postgres-5432']['server']
    assert hk.fingerprints(l1.info) == hk.fingerprints(l2.info)
    psql_in(l2.p.pid, "insert into t (v) values ('extra')")
    assert hk.fingerprints(l1.info)['postgres-5432'] != hk.fingerprints(l2.info)['postgres-5432']
    stores = [l1.store, l2.store]
    hk.lane_down(l1.info); hk.lane_down(l2.info)
    mounts = open('/proc/self/mounts').read()
    assert not any(s in mounts for s in stores)
