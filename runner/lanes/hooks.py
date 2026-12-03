"""The database hook interface of the lanes (work order 20261203-m0-lanes-build, part F; plan revision 10, 8g/8h).

The contract below is the order's text, unchanged: the database session builds its Postgres hook against it. The M0
session ships the interface, the engine's calls (``HookSet``) and a test hook (``tests/test_lanes_hooks.py``).

Call order, for every lane and for PSR's lane, never for WJ (WJ uses the job's real services):
``job_start`` (after setup steps, before any lane exists) -> ``lane_up`` (after the lane's namespaces and mounts,
before the runner execs) -> ``hold`` ('pre', a file key, or ``reset``, while the runner is held) -> ``lane_down`` ->
``verdicts('pass1')`` after the last hold of every pass-1 lane, ``verdicts('psr')`` after PSR's last hold (plan 8g G5).

A pseudo-path (``pg:tables``, ``pg:seq/<db>/<schema>.<name>``) matches only an equal pseudo-path (plan L5, "L equals
P") and enters affects(), the chain and checks (i)-(iii) like a file path (plan L5, I4). A database file is a file that
looks up ``pg:tables`` or a ``pg:seq/...`` path (plan 8h R10-1). With no hook registered the engine behaves as if every
set were empty.

Interface amendment (specs/20261203-hook-interface-amendment.md, points 1-2): the boundary check (M2) reads the
services only through the contract: ``fingerprints(lane)`` and ``byte_hashes(lane, hold_id)``, merged by hook name in
``HookSet``; a hook without them (the test hook) gives ``{}``. At F's reset hold (after the first test's ``beforeEach``)
the engine calls ``hold(lane, 'reset')`` first, then reads both (``HookSet.reset_hold``). ``reset`` is never a file key.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Protocol

RESET_HOLD = 'reset'    # the reset hold's id (interface amendment point 2); file keys are paths, never this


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
    def fingerprints(self, lane: LaneInfo) -> dict[str, str]: ...    # service key (<kind>-<port>) -> canonical fingerprint digest, through the server's private socket (never the hashing proxy)
    def byte_hashes(self, lane: LaneInfo, hold_id: str) -> dict[str, list[dict]]: ...   # service key -> [{conn, sha256, bytes}] for the interval that ended at that hold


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


    def _boundary_call(self, call: str, *a) -> tuple[dict, str | None]:
        """Merged by hook name ('<hook>:<service key>'); a hook without the call gives {}. A hook that raises makes the
        read unreadable (the reason), which fails the boundary closed."""
        out, why = {}, None
        for h in self.hooks:
            f = getattr(h, call, None)
            if f is None: continue
            try:
                r = f(*a)
            except Exception as e:   # any failure to read a service is a failed boundary, never an empty fingerprint
                why = why or '%s: %s unreadable: %s' % (h.name, call, e); continue
            for k, v in (r or {}).items(): out['%s:%s' % (h.name, k)] = v
        return out, why

    def fingerprints(self, lane: LaneInfo) -> tuple[dict[str, str], str | None]:
        return self._boundary_call('fingerprints', lane)

    def byte_hashes(self, lane: LaneInfo, hold_id: str) -> tuple[dict[str, list[dict]], str | None]:
        return self._boundary_call('byte_hashes', lane, hold_id)

    def reset_hold(self, lane: LaneInfo) -> 'ResetRead':
        """Interface amendment point 2: hold(lane, 'reset') first (the hooks close their byte interval there), then the
        fingerprints and the byte hashes of that interval."""
        h = self.hold(lane, RESET_HOLD)
        fp, w1 = self.fingerprints(lane)
        bh, w2 = self.byte_hashes(lane, RESET_HOLD)
        why = w1 or w2 or (h.one_lane and 'reset hold: %s' % h.one_lane) or (h.fail_closed and 'reset hold: %s' % h.fail_closed) or None
        return ResetRead(h, fp, bh, why)


@dataclass
class ResetRead:
    hold: HookHold
    fingerprints: dict
    byte_hashes: dict
    why: str | None          # set: this side could not be read, the boundary fails


def judge_boundary(lane_side: ResetRead, verif_side: ResetRead) -> tuple[bool, str | None]:
    """M2: the boundary holds only when both sides were read, every service's fingerprint is equal, and every service's
    byte hashes since the file start are equal connection for connection (the proxy's connection ids are not compared)."""
    for name, side in (('lane', lane_side), ('verification', verif_side)):
        if side.why: return False, '%s side unreadable: %s' % (name, side.why)
    if lane_side.fingerprints != verif_side.fingerprints:
        diff = sorted(k for k in set(lane_side.fingerprints) | set(verif_side.fingerprints)
                      if lane_side.fingerprints.get(k) != verif_side.fingerprints.get(k))
        return False, 'service fingerprint differs: %s' % ', '.join(diff)
    seq = lambda bh: {k: [(c.get('sha256'), c.get('bytes')) for c in v] for k, v in bh.items()}
    a, b = seq(lane_side.byte_hashes), seq(verif_side.byte_hashes)
    if a != b:
        diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        return False, 'service bytes since the file start differ: %s' % ', '.join(
            '%s (%d connections in the lane, %d in the verification)' % (k, len(a.get(k, [])), len(b.get(k, []))) for k in diff)
    return True, None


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
