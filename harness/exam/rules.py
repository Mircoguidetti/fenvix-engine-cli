"""The exam's rules, pure functions only (unit-tested in tests/test_rules.py).

Work order `specs/20261203-exam-machine.md` (new-brain), points 4-6, and BUILD.md step 4.

Results are dicts ``test id -> outcome`` with outcome one of ``passed``, ``failed``, ``skipped``. A test id is
``<file>::<name>`` (``file_of`` splits it).
"""
from __future__ import annotations

import statistics

OUTCOMES = ("passed", "failed", "skipped")


def file_of(test_id: str) -> str:
    return test_id.split("::", 1)[0]


def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def serial_reference(serial_runs: list[dict]) -> tuple[dict, dict]:
    """(stable, variable) over the serial runs.

    stable: tests present in every serial run with the same outcome in every one -> that outcome.
    variable: every other test seen in any serial run -> the list of its outcomes per run (None = absent). These are
    unstable on their own before the engine is involved; they are listed and never counted as differences.
    """
    ids = set().union(*serial_runs) if serial_runs else set()
    stable, variable = {}, {}
    for t in sorted(ids):
        outs = [r.get(t) for r in serial_runs]
        if None not in outs and len(set(outs)) == 1:
            stable[t] = outs[0]
        else:
            variable[t] = outs
    return stable, variable


def candidates(serial_runs: list[dict], engine_runs: list[dict]) -> dict:
    """The raw comparison, before the 10-run check (BUILD step 4, "What a difference is").

    Returns a dict with:
      outcome: {id: {"serial": o, "engine": [o per engine run]}} for tests stable in serial whose outcome differs in
               at least one engine run where the test is present;
      missing_in_engine: {id: {"serial": o, "engine": [...]}} stable-in-serial tests absent from at least one engine
               run (a missing test is a difference);
      extra_in_engine: {id: [o per engine run]} tests seen in an engine run and in no serial run (present in one arm,
               missing in the other: a difference);
      serial_variable: {id: [o per serial run]} not stable across the 3 serial runs (not counted, listed);
      compared: number of stable serial tests.
    """
    stable, variable = serial_reference(serial_runs)
    seen_serial = set().union(*serial_runs) if serial_runs else set()
    outcome, missing, extra = {}, {}, {}
    for t, o in stable.items():
        eng = [r.get(t) for r in engine_runs]
        if None in eng:
            missing[t] = {"serial": o, "engine": eng}
        elif any(e != o for e in eng):
            outcome[t] = {"serial": o, "engine": eng}
    for t in sorted(set().union(*engine_runs) - seen_serial if engine_runs else set()):
        extra[t] = [r.get(t) for r in engine_runs]
    return {"outcome": outcome, "missing_in_engine": missing, "extra_in_engine": extra,
            "serial_variable": variable, "compared": len(stable)}


def is_unstable(reference: str, reruns: list[dict], test_id: str) -> bool:
    """A candidate is unstable when, in the extra serial runs of its file, its outcome changes: any rerun where the
    test is absent or has an outcome different from the serial reference."""
    return any(r.get(test_id) != reference for r in reruns)


def differences(cand: dict, reruns_by_file: dict[str, list[dict]]) -> dict:
    """Apply the 10-run check to the outcome candidates.

    reruns_by_file: file -> per-test results of each extra serial run of that file. A candidate whose file has no
    reruns is counted (the check could not clear it). Returns {"differences": {...}, "unstable": {...},
    "missing": {...}, "count": n} where count = differences + missing_in_engine + extra_in_engine.
    """
    diff, unstable = {}, {}
    for t, d in cand["outcome"].items():
        runs = reruns_by_file.get(file_of(t)) or []
        if runs and is_unstable(d["serial"], runs, t):
            unstable[t] = {**d, "reruns": [r.get(t) for r in runs]}
        else:
            diff[t] = {**d, "reruns": [r.get(t) for r in runs]}
    missing = {**{t: {"side": "absent from an engine run", **v} for t, v in cand["missing_in_engine"].items()},
               **{t: {"side": "absent from every serial run", "engine": v} for t, v in cand["extra_in_engine"].items()}}
    return {"differences": diff, "unstable": unstable, "missing": missing, "count": len(diff) + len(missing)}


def ratio(github_median_s, our_wall_s):
    """Ratio = GitHub median / our wall. No GitHub data (None) -> None (UNKNOWN), never a fallback."""
    if github_median_s is None or not our_wall_s:
        return None
    return github_median_s / our_wall_s


def fit(github_median_s, phases: dict, target: float = 3.0) -> dict:
    """In fit when the target is reachable if the test step alone went to zero cost:
    GitHub / (our wall - test step) >= target. Phases: {"checkout", "setup", "install", "db_prepare", "test"} (s).

    Returns {"wall", "non_test", "best_ratio", "in_fit" (True/False/None), "holder", "arithmetic"}; holder is the
    largest non-test phase (what keeps an app out of fit; block F's work list)."""
    wall = sum(v for v in phases.values() if v is not None)
    non_test = wall - (phases.get("test") or 0.0)
    holder = max((k for k in phases if k != "test"), key=lambda k: phases[k] or 0.0, default=None)
    if github_median_s is None:
        return {"wall": wall, "non_test": non_test, "best_ratio": None, "in_fit": None, "holder": holder,
                "arithmetic": f"UNKNOWN: no GitHub median; non-test phases {non_test:.1f} s of {wall:.1f} s"}
    best = github_median_s / non_test if non_test > 0 else float("inf")
    ok = best >= target
    return {"wall": wall, "non_test": non_test, "best_ratio": best, "in_fit": ok, "holder": None if ok else holder,
            "arithmetic": f"GitHub {github_median_s:.1f} s / (wall {wall:.1f} s - test {phases.get('test') or 0:.1f} s"
                          f" = {non_test:.1f} s) = {best:.2f}x {'>=' if ok else '<'} {target:g}x"}
