"""M2's boundary check through the hook contract (interface amendment points 1-2) on the real services hook.

The engine reads the services only through ``HookSet``: ``reset_hold`` calls ``hold(lane, 'reset')`` and then the
hooks' ``fingerprints`` and ``byte_hashes``; ``judge_boundary`` compares a lane with its verification lane. The
services hook is the database session's (``runner/lanes/services.py``, claude/db-lanes); the fixtures are
``tests/test_lanes_services.py``'s. Needs what that file needs (root, dockerd, nsenter, psql, the job images).
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_lanes_services as T  # noqa: E402  (its module load registers runner/ on sys.path and hooks as lanes_hooks)
from test_lanes_services import Lane, job, needs, psql_in, resp_in  # noqa: E402,F401

H = T.H


def _side(job, hs, n, before, reset):
    """A lane: `before` (the files ahead of K in this lane), then a hold for the last of them, then K's reset through
    the job's port, then the reset hold; returns what the engine reads there."""
    l = Lane(job, n)
    for hk in hs.hooks: hk.lane_up(job.info, l.info)
    assert hs.hold(l.info, 'pre').fail_closed is None
    for sql in before: psql_in(l.p.pid, sql)
    assert hs.hold(l.info, 'Fprev').fail_closed is None     # the hold after the file before K: K's interval starts here
    psql_in(l.p.pid, reset)
    resp_in(l.p.pid, 'GET', 'setup')
    return hs.reset_hold(l.info)


RESET = "truncate t restart identity; insert into t (v) values ('seed')"


@needs
def test_boundary_holds_when_the_reset_covers_the_predecessor(job):
    """protects=the speed M2 promises: a lane that never ran slice 1 and its verification from slice 1's true end
    agree at K's reset hold when K's reset removes everything slice 1 left; fails_when=the hook's fingerprints or byte
    hashes differ for equal states (per-run values such as SCRAM nonces or backend keys leak in); no_claim=Vitest's
    reset hold placement (part D)."""
    hk = job.hook(); hk.job_start(job.info); hs = H.HookSet([hk])
    lane = _side(job, hs, 1, [], RESET)
    verif = _side(job, hs, 2, ["insert into t (v) values ('slice1')"], RESET)
    assert H.judge_boundary(lane, verif) == (True, None)


@needs
def test_boundary_fails_when_the_predecessor_left_state_the_reset_keeps(job):
    """protects=0 false greens at a slice boundary (rekey's measured case: rows in tables the reset does not cover);
    fails_when=the boundary holds although the verification lane carries a row the lane does not;
    no_claim=which tables a real suite's reset covers."""
    hk = job.hook(); hk.job_start(job.info); hs = H.HookSet([hk])
    lane = _side(job, hs, 1, [], "insert into t (v) values ('k')")
    verif = _side(job, hs, 2, ["create table keep (x int); insert into keep values (1)"], "insert into t (v) values ('k')")
    held, why = H.judge_boundary(lane, verif)
    assert not held and 'fingerprint' in why and 'services:postgres-5432' in why


@needs
def test_boundary_fails_on_bytes_when_the_reset_reads_different_rows(job):
    """protects=0 false greens from what the reset reads and keeps in memory; fails_when=two lanes equal at the hold
    but whose reset read different rows on the way hold; no_claim=the driver's own buffering."""
    hk = job.hook(); hk.job_start(job.info); hs = H.HookSet([hk])
    reset = "select v from t order by id; " + RESET
    lane = _side(job, hs, 1, [], reset)
    verif = _side(job, hs, 2, ["insert into t (v) values ('slice1')"], reset)
    held, why = H.judge_boundary(lane, verif)
    assert not held and why.startswith('service bytes'), why
