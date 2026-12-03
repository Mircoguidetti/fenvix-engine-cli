"""Registering the services hook for `fenvix-run node` (order part C, the half that does not need M0's lanes).

`services_hooks(env, runner, workers, project, cache_dir)` runs eligibility E1-E10 (eligible.py) on the test step's
environment and returns the hooks to register and the reason:
  - the workflow declares no service: no hook (the engine behaves as with no hook registered), reason E2;
  - eligible: [ServicesHook] over the services E7 found (Postgres first, Redis/Valkey after, with the job's Redis
    password from its redis:// URL), reason '';
  - not eligible for any other reason (an unreadable workflow included): [ServicesHook] whose job_start gives
    HookStart.one_lane with the E reason (order part A: "Not eligible -> one_lane with the E reason"), so the job runs in
    one lane and the summary says why.
The call site in `fenvix-run node` is M0's lane runner (claude/m0-lanes), which does not call hooks yet (15a45d8).
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lanes import eligible, services  # noqa: E402


def services_hooks(env: dict, runner: str, workers: int, project: str, cache_dir: str) -> tuple[list, str]:
    svcs, why = eligible.read_workflow(env)
    if svcs is None and 'declares no services' in why:
        return [], why
    e = eligible.eligible(env, runner, workers, project)
    if not e.ok:
        return [services.ServicesHook([], cache_dir, one_lane=e.reason)], e.reason
    specs = [services.Service(kind=s.kind, container=s.container, port=s.port, password=s.password) for s in e.services]
    return [services.ServicesHook(specs, cache_dir)], ''
