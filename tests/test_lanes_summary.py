"""The services' summary and declared limits (order part B, plan D5; amendment decision 1) and the hook's registration
for `fenvix-run node` (order part C's half that does not need M0's lanes: runner/lanes/register.py)."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runner'))
sys.path.insert(0, str(ROOT / 'tests'))


def test_declared_limits_d5_and_relfilenode():
    """card: protects=the summary shows, next to the proof, the declared limits D5 names (row order without ORDER BY,
    relation sizes after rows were removed, planner statistics after ANALYZE or autovacuum, with S4's sizes text) and
    the amendment's relfilenode limit; fails_when=a limit is dropped from what the customer is told, or relfilenode is
    canonicalised without being declared; no_claim=that the list is complete (it is what the plan and the amendment
    declare)."""
    from lanes import services
    lim = services.declared_limits()
    text = '\n'.join(lim)
    assert any(l.startswith('Q1:') and 'ORDER BY' in l for l in lim)
    assert 'relation sizes' in text and 'pg_relation_size' in text
    assert 'ANALYZE' in text and 'autovacuum' in text
    assert any('relfilenode' in l for l in lim)
    # hook interface amendment point 7: the authentication's protocol-random fields, declared next to D5
    assert any('SCRAM' in l and 'md5' in l for l in lim)


def test_summary_shows_one_lane_reason_and_services(tmp_path):
    """card: protects=the summary names the one-lane reason when there is one, each service with its kind and port,
    and the declared limits; fails_when=a job that ran in one lane does not say why, or the limits are missing;
    no_claim=timings (MEASURED elsewhere)."""
    from lanes import services
    hk = services.ServicesHook([services.Service('postgres', 'nope-container', 5432)], cache_dir=str(tmp_path / 'c'))
    H = services.H
    st = hk.job_start(H.JobInfo(project=str(tmp_path), workdir=str(tmp_path / 'w'), state_dir=str(tmp_path / 's'), env={},
                                order=[], lanes=2))
    s = hk.summary()
    assert s['hook'] == 'services' and s['one_lane'] == st.one_lane and 'copy' in s['one_lane']
    assert s['services'] == [{'key': 'postgres-5432', 'kind': 'postgres', 'container': 'nope-container'}]
    assert s['declared_limits'] == services.declared_limits()


def test_register_no_services_no_hook(tmp_path):
    """card: protects=a job with no service gets no hook (the engine then behaves as with no hook registered);
    fails_when=a hook is registered for a job without services; no_claim=none."""
    from lanes import register
    from test_lanes_eligible import workflow, project
    hooks, why = register.services_hooks(workflow(tmp_path, 'none.yml'), 'vitest', 2, project(tmp_path, '4.1.12'), str(tmp_path / 'c'))
    assert hooks == [] and why.startswith('E2')


def test_register_ineligible_job_runs_in_one_lane(tmp_path):
    """card: protects=a job that declares services but fails E1-E10 gets a hook whose job_start gives one_lane with the
    E reason (the order: "Not eligible -> one_lane with the E reason"), never lanes against the real services;
    fails_when=an ineligible job is left without a hook (its services would be job-start doors: WJ, without saying
    why) or gets lanes; no_claim=the eligible path (needs the services: test_lanes_eligible, test_lanes_services)."""
    from lanes import register
    from test_lanes_eligible import workflow, project
    env = workflow(tmp_path, 'pg_only.yml')
    hooks, why = register.services_hooks(env, 'vitest', 1, project(tmp_path, '4.1.12'), str(tmp_path / 'c'))   # E1: one lane
    assert len(hooks) == 1 and why.startswith('E1')
    from lanes import services
    st = hooks[0].job_start(services.H.JobInfo(project=str(tmp_path), workdir=str(tmp_path / 'w'), state_dir=str(tmp_path / 's'),
                                               env=env, order=[], lanes=2))
    assert st.one_lane == why and st.ports == set()
