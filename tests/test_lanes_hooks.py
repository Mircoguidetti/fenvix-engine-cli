"""Part F: the database hook interface (runner/lanes/hooks.py), the engine's calls and a test hook."""
import importlib.util
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location('lanes_hooks', os.path.join(ROOT, 'runner', 'lanes', 'hooks.py'))
H = importlib.util.module_from_spec(_spec); sys.modules['lanes_hooks'] = H; _spec.loader.exec_module(H)


class FakeHook:
    """The test hook: serves lane-local port 5433, records every call, marks configured files as table writers."""
    name = 'testdb'

    def __init__(self, writers=(), lookers=(), paths=(), one_lane_at=None):
        self.calls = []; self.writers = set(writers); self.lookers = set(lookers); self.paths = set(paths)
        self.one_lane_at = one_lane_at

    def job_start(self, job):
        self.calls.append(('job_start', job.lanes)); return H.HookStart(ports={5433})

    def lane_up(self, job, lane):
        self.calls.append(('lane_up', lane.n)); return H.LaneUp(pids={100 + lane.n}, paths=self.paths)

    def hold(self, lane, hold_id):
        self.calls.append(('hold', lane.n, hold_id))
        return H.HookHold(one_lane='fingerprint failed' if hold_id == self.one_lane_at else None)

    def lane_down(self, lane):
        self.calls.append(('lane_down', lane.n))

    def verdicts(self, phase):
        self.calls.append(('verdicts', phase))
        return H.HookVerdicts(writes={k: {'pg:tables'} for k in self.writers},
                              lookups={k: {'pg:tables'} for k in self.lookers | self.writers})


def job(tmp_path, lanes=2):
    return H.JobInfo(project='/p', workdir=str(tmp_path / 'w'), state_dir=str(tmp_path / 'state'), env={},
                     order=['F0', 'F1'], lanes=lanes)


def lane(n):
    return H.LaneInfo(n=n, root='/lanes/%d/root' % n, store='/lanes/%d' % n, init_pid=1000 + n, uid=1001, gid=1001)


def test_contract_fields_are_the_orders():
    """protects=the contract the database session builds against; fails_when=a field is renamed, dropped or added;
    no_claim=the field types are not checked at run time."""
    f = lambda c: list(c.__dataclass_fields__)
    assert f(H.JobInfo) == ['project', 'workdir', 'state_dir', 'env', 'order', 'lanes']
    assert f(H.LaneInfo) == ['n', 'root', 'store', 'init_pid', 'uid', 'gid']
    assert f(H.HookStart) == ['one_lane', 'ports']
    assert f(H.LaneUp) == ['pids', 'paths']
    assert f(H.HookHold) == ['leak', 'fail_closed', 'one_lane']
    assert f(H.HookVerdicts) == ['writes', 'lookups', 'one_lane']
    assert [m for m in ('job_start', 'lane_up', 'hold', 'lane_down', 'verdicts') if hasattr(H.LaneHook, m)] == \
        ['job_start', 'lane_up', 'hold', 'lane_down', 'verdicts']


def test_no_hook_every_set_empty(tmp_path):
    """protects=a job with no database hook; fails_when=the empty HookSet invents a port, pid, reason or verdict;
    no_claim=nothing about a registered hook."""
    hs = H.HookSet()
    s = hs.job_start(job(tmp_path)); assert s.ports == set() and s.one_lane is None
    up, why = hs.lane_up(job(tmp_path), lane(1), ['/home']); assert up.pids == set() and up.paths == set() and why is None
    h = hs.hold(lane(1), 'pre'); assert (h.leak, h.fail_closed, h.one_lane) == (False, None, None)
    v = hs.verdicts('pass1'); assert v.writes == {} and v.lookups == {} and v.one_lane is None


def test_calls_merge_and_order(tmp_path):
    """protects=the engine's merge of hook results; fails_when=a port, pid, writer or one_lane reason is lost;
    no_claim=the engine's call sequence inside fenvix-run (part E) is not exercised here: the test drives the calls."""
    t = FakeHook(writers={(1, 'F0')}, lookers={(2, 'F1')}, one_lane_at='F1')
    hs = H.HookSet([t]); j = job(tmp_path)
    assert hs.job_start(j).ports == {5433}
    for n in (1, 2):
        up, why = hs.lane_up(j, lane(n), ['/home', '/tmp']); assert up.pids == {100 + n} and why is None
    assert hs.hold(lane(1), 'pre').one_lane is None
    assert hs.hold(lane(2), 'F1').one_lane == 'testdb: fingerprint failed'
    for n in (1, 2): hs.lane_down(lane(n))
    v = hs.verdicts('pass1')
    assert v.writes == {(1, 'F0'): {'pg:tables'}} and v.lookups == {(1, 'F0'): {'pg:tables'}, (2, 'F1'): {'pg:tables'}}
    assert [c[0] for c in t.calls] == ['job_start', 'lane_up', 'lane_up', 'hold', 'hold', 'lane_down', 'lane_down', 'verdicts']
    with pytest.raises(AssertionError): hs.verdicts('wj')


def test_g12_hook_path_under_an_overlaid_directory(tmp_path):
    """protects=plan 8h G12; fails_when=a hook file under a directory the lane overlays goes unnoticed (the job must
    run in one lane); no_claim=the engine's own list of overlaid directories comes from part A."""
    hs = H.HookSet([FakeHook(paths={'/home/runner/pgdata/base'})])
    _, why = hs.lane_up(job(tmp_path), lane(1), ['/tmp', '/home'])
    assert why and 'G12' in why and '/home' in why
    _, why = H.HookSet([FakeHook(paths={'/fenvix/work/pg'})]).lane_up(job(tmp_path), lane(1), ['/tmp', '/home'])
    assert why is None
    _, why = H.HookSet([FakeHook(paths={'/fenvix/work/pg'})]).lane_up(job(tmp_path), lane(1), ['/'])
    assert why and 'G12' in why   # an overlay of / covers every path


def test_pseudo_paths_match_only_equal():
    """protects=plan L5 'L equals P' for pseudo-paths; fails_when=pg:tables matches pg:seq/... or a prefix;
    no_claim=file-path matching (L2) is the analysis's."""
    assert H.pseudo_match('pg:tables', 'pg:tables')
    assert not H.pseudo_match('pg:tables', 'pg:seq/db/public.t')
    assert not H.pseudo_match('pg:seq/db/public', 'pg:seq/db/public.t')
    assert H.is_database_file({'pg:seq/db/public.t'}) and H.is_database_file({'pg:tables'})
    assert not H.is_database_file({'/tmp/pg:tables'}) and not H.is_database_file(set())


def test_dbstats_written_and_fail_closed(tmp_path):
    """protects=plan 8h G11 / F-14 dbstats.json; fails_when=the counts are wrong, or a missing or malformed file reads
    as a number; no_claim=which hook verdicts feed it in a real run (part E)."""
    j = job(tmp_path)
    v = H.HookVerdicts(writes={(1, 'F0'): {'pg:tables'}}, lookups={(1, 'F0'): {'pg:tables'}, (2, 'F1'): {'pg:seq/d/s.x'}, (2, 'F2'): set()})
    p = H.write_dbstats(j, v)
    assert json.load(open(p)) == {'database_files': 2, 'table_writers': 1}
    assert H.read_dbstats(j.state_dir) == {'database_files': 2, 'table_writers': 1}
    assert H.read_dbstats(str(tmp_path / 'none')) is None
    open(p, 'w').write('{"database_files": "2", "table_writers": 1}'); assert H.read_dbstats(j.state_dir) is None
    open(p, 'w').write('{"database_files": true, "table_writers": 1}'); assert H.read_dbstats(j.state_dir) is None
    open(p, 'w').write('not json'); assert H.read_dbstats(j.state_dir) is None
