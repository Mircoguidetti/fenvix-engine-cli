"""The database hook interface of the lanes (work order 20261203-m0-lanes-build, part F; plan revision 10, 8g/8h).

The contract below is the order's text, unchanged: the database session builds its Postgres hook against it. The M0
session ships the interface, the engine's calls (``HookSet``) and a test hook (``tests/test_lanes_hooks.py``).

Call order, for every lane and for PSR's lane, never for WJ (WJ uses the job's real services):
``job_start`` (after setup steps, before any lane exists) -> ``lane_up`` (after the lane's namespaces and mounts,
before the runner execs) -> ``hold`` ('pre' or a file key, while the runner is held) -> ``lane_down`` ->
``verdicts('pass1')`` after the last hold of every pass-1 lane, ``verdicts('psr')`` after PSR's last hold (plan 8g G5).

A pseudo-path (``pg:tables``, ``pg:seq/<db>/<schema>.<name>``) matches only an equal pseudo-path (plan L5, "L equals
P") and enters affects(), the chain and checks (i)-(iii) like a file path (plan L5, I4). A database file is a file that
looks up ``pg:tables`` or a ``pg:seq/...`` path (plan 8h R10-1). With no hook registered the engine behaves as if every
set were empty.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class JobInfo:
    project: str            # checkout path
    workdir: str            # the engine's work directory for this job
    state_dir: str          # kept across runs: $FENVIX_STATE_DIR/<owner>/<repo>/<job> (plan 8g G6)
    env: dict               # the job's environment
    order: list[str]        # file keys in serial order
    lanes: int


@dataclass
class LaneInfo:
    n: int                  # lane number; 0 = PSR's lane
    root: str               # the lane's root mount, as the engine sees it
    store: str              # the lane's store directory
    init_pid: int           # the lane's pid-namespace init, for nsenter --net (never --mount: plan 8g G1)
    uid: int
    gid: int


@dataclass
class HookStart:
    one_lane: str | None = None                       # a reason: every file of the job runs in one lane (row 8; plan 8g G7)
    ports: set[int] = field(default_factory=set)      # lane-local ports this hook serves: never a job-start listener door, since in the lane the hook serves them (plan 8h G10); in a file window, and in the gap charged to the next file (R10-1), a connect to one passes only under R9-2/R10-4, else it is an R9-1 door; teardown: R10-2


@dataclass
class LaneUp:
    pids: set[int] = field(default_factory=set)       # the hook's listening processes (the lane server's postmaster; its backends close the listen socket); outside the job's tree, so never recorded; a hook-port socket owned by any other pid fails R9-2 (plan 8g G1, 8h G13)
    paths: set[str] = field(default_factory=set)      # the hook's own files (server data and image overlays); left out of L2; the engine checks none is under a directory the lane mounts or overlays, else the job runs in one lane (row 8, plan 8h G12); a job lookup of one is a door (D1)


@dataclass
class HookHold:
    leak: bool = False                 # the file (or the prelude, at 'pre') is a leaker
    fail_closed: str | None = None     # the file is unproven, with this reason (at 'pre': the job goes to WJ, plan 8h G14)
    one_lane: str | None = None        # the current job goes to WJ, and its next run starts with HookStart.one_lane (plan 8g G3); a fingerprint that fails at a hold sets it


@dataclass
class HookVerdicts:
    writes: dict[tuple[int, str], set[str]] = field(default_factory=dict)    # (lane, file key) -> pseudo-paths it wrote
    lookups: dict[tuple[int, str], set[str]] = field(default_factory=dict)   # (lane, file key) -> pseudo-paths it looked up
    one_lane: str | None = None                                              # as HookHold.one_lane


class LaneHook(Protocol):
    name: str
    def job_start(self, job: JobInfo) -> HookStart: ...              # after setup steps, before any lane exists
    def lane_up(self, job: JobInfo, lane: LaneInfo) -> LaneUp: ...   # after the lane's namespaces and mounts, before the runner execs
    def hold(self, lane: LaneInfo, hold_id: str) -> HookHold: ...    # 'pre' or a file key, while the runner is held
    def lane_down(self, lane: LaneInfo) -> None: ...
    def verdicts(self, phase: str) -> HookVerdicts: ...              # phase 'pass1' after the last hold of every pass-1 lane; 'psr' after PSR's last hold (plan 8g G5)


# --- the engine's side of the calls (not part of the contract text; the engine's merge of every registered hook)

def pseudo_match(lookup: str, write: str) -> bool:
    """Plan L5 "L equals P" for pseudo-paths: a pseudo-path matches only an equal pseudo-path, never by prefix."""
    return lookup == write


def is_database_file(lookups: set[str]) -> bool:
    """Plan 8h R10-1: a database file looks up pg:tables or a pg:seq/... path."""
    return any(p == 'pg:tables' or p.startswith('pg:seq/') for p in lookups)


class HookSet:
    """Every registered hook, called in the contract's order, with the results merged. With no hook: every set empty,
    every reason None (the order: "With no hook registered the engine behaves as if every set were empty")."""

    def __init__(self, hooks: list[LaneHook] | None = None):
        self.hooks = list(hooks or [])

    def job_start(self, job: JobInfo) -> HookStart:
        out = HookStart()
        for h in self.hooks:
            r = h.job_start(job)
            out.ports |= set(r.ports)
            if r.one_lane and not out.one_lane: out.one_lane = '%s: %s' % (h.name, r.one_lane)
        return out

    def lane_up(self, job: JobInfo, lane: LaneInfo, overlaid: list[str]) -> tuple[LaneUp, str | None]:
        """Returns the merged LaneUp and a row-8 reason when a hook path is under a directory the lane mounts or
        overlays (plan 8h G12); `overlaid` is the lane's list of mounted or overlaid directories."""
        out = LaneUp(); why = None
        for h in self.hooks:
            r = h.lane_up(job, lane)
            out.pids |= set(r.pids); out.paths |= set(r.paths)
        for p in sorted(out.paths):
            for d in overlaid:
                d = d.rstrip('/') or '/'
                if d == '/' or p == d or p.startswith(d + '/'):
                    why = why or 'G12: hook path %s is under %s, which the lane mounts or overlays' % (p, d)
        return out, why

    def hold(self, lane: LaneInfo, hold_id: str) -> HookHold:
        out = HookHold()
        for h in self.hooks:
            r = h.hold(lane, hold_id)
            out.leak = out.leak or r.leak
            if r.fail_closed and not out.fail_closed: out.fail_closed = '%s: %s' % (h.name, r.fail_closed)
            if r.one_lane and not out.one_lane: out.one_lane = '%s: %s' % (h.name, r.one_lane)
        return out

    def lane_down(self, lane: LaneInfo) -> None:
        for h in self.hooks:
            h.lane_down(lane)

    def verdicts(self, phase: str) -> HookVerdicts:
        assert phase in ('pass1', 'psr'), phase
        out = HookVerdicts()
        for h in self.hooks:
            r = h.verdicts(phase)
            for src, dst in ((r.writes, out.writes), (r.lookups, out.lookups)):
                for k, v in src.items(): dst.setdefault(k, set()).update(v)
            if r.one_lane and not out.one_lane: out.one_lane = '%s: %s' % (h.name, r.one_lane)
        return out


def write_dbstats(job: JobInfo, verdicts: HookVerdicts) -> str:
    """Plan 8h G11 / F-14: at the end of each run, {"database_files": N, "table_writers": N} to JobInfo.state_dir.
    A table writer wrote pg:tables or a pg:seq/... path. Missing or unreadable counts as "most" (read_dbstats)."""
    db = {k for k, v in verdicts.lookups.items() if is_database_file(v)}
    tw = {k for k, v in verdicts.writes.items() if is_database_file(v)}
    os.makedirs(job.state_dir, exist_ok=True)
    p = os.path.join(job.state_dir, 'dbstats.json')
    tmp = p + '.tmp'
    with open(tmp, 'w') as f: json.dump({'database_files': len(db), 'table_writers': len(tw)}, f)
    os.replace(tmp, p)
    return p


def read_dbstats(state_dir: str) -> dict | None:
    """None when missing or unreadable: the caller counts that as "most" (fail-closed, F-14)."""
    try:
        with open(os.path.join(state_dir, 'dbstats.json')) as f: d = json.load(f)
        if isinstance(d.get('database_files'), int) and isinstance(d.get('table_writers'), int) \
                and not isinstance(d['database_files'], bool) and not isinstance(d['table_writers'], bool):
            return {'database_files': d['database_files'], 'table_writers': d['table_writers']}
    except (OSError, ValueError, AttributeError):
        pass
    return None
