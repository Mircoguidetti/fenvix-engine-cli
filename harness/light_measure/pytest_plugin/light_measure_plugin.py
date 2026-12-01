"""light-measure pytest plugin (harness code, not engine code).

Loaded with `-p light_measure_plugin` (this folder on PYTHONPATH). Writes one
JSON line per event to the file named by LM_OUT, at once (flushed), so a run
killed at its timeout still has every timestamp it reached (spec addendum 3):

  {"ev": "collection_finished", "t_ns", "n"}            pytest_collection_finish
  {"ev": "session_fixture", "name", "dur_s"}             pytest_fixture_setup, scope == "session"
  {"ev": "report", "id", "when", "dur_s", "outcome"}     pytest_runtest_logreport (controller under xdist)
  {"ev": "xdist_collected", "node", "t_ns", "n"}         pytest_xdist_node_collection_finished (controller)
  {"ev": "session_finish", "t_ns", "exitstatus"}

Times are time.time_ns(); the driver sets LM_LAUNCH_NS just before it starts
the command. Under xdist the workers also load this plugin; only the
controller writes (workers have `workerinput`).
"""
import json
import os
import time

import pytest

_OUT = os.environ.get("LM_OUT")


def _is_worker(config):
    return hasattr(config, "workerinput")


def _write(obj):
    if not _OUT:
        return
    with open(_OUT, "a") as f:
        f.write(json.dumps(obj) + "\n")
        f.flush()


_CONFIG = {}


def pytest_configure(config):
    _CONFIG["c"] = config
    if not _is_worker(config):
        _write({"ev": "configure", "t_ns": time.time_ns(), "pytest_version": pytest.__version__,
                "launch_ns": int(os.environ.get("LM_LAUNCH_NS", "0") or 0)})


def _controller():
    c = _CONFIG.get("c")
    return c is not None and not _is_worker(c)


def pytest_collection_finish(session):
    if _controller():
        _write({"ev": "collection_finished", "t_ns": time.time_ns(), "n": len(session.items)})


@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    t0 = time.perf_counter()
    yield
    if fixturedef.scope == "session":
        rec = {"ev": "session_fixture", "name": fixturedef.argname, "dur_s": time.perf_counter() - t0}
        if _controller():
            _write(rec)
        else:
            # under xdist the session fixtures run in the workers; forward through the report's user_properties
            _WORKER_FIX.append(rec)


_WORKER_FIX = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    if _WORKER_FIX and call.when == "setup":
        rep = outcome.get_result()
        rep.user_properties.append(("light_measure_session_fixtures", list(_WORKER_FIX)))
        _WORKER_FIX.clear()


def pytest_runtest_logreport(report):
    if not _controller():
        return
    for k, v in getattr(report, "user_properties", []) or []:
        if k == "light_measure_session_fixtures":
            for rec in v:
                _write(dict(rec, node=getattr(report, "node", None) and getattr(report.node, "gateway", None) and report.node.gateway.id))
    _write({"ev": "report", "id": report.nodeid, "when": report.when, "dur_s": report.duration,
            "outcome": report.outcome})


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_node_collection_finished(node, ids):
    _write({"ev": "xdist_collected", "node": getattr(getattr(node, "gateway", None), "id", None),
            "t_ns": time.time_ns(), "n": len(ids)})


def pytest_sessionfinish(session, exitstatus):
    if _controller():
        _write({"ev": "session_finish", "t_ns": time.time_ns(), "exitstatus": int(exitstatus)})
