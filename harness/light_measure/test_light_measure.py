"""Unit tests of formulas.py and table.py refusals, plus the fixture acceptance read-back.

Card of every unit test (unless its docstring says otherwise):
  protects=formula output for hand-computed inputs; fails_when=a formula, bound, label or failure rule deviates from
  this spec; no_claim=that real reporters deliver those inputs.
Card of test_fixture_acceptance:
  protects=phases attributed to the right column and the s3 methods' sign and size; fails_when=a delay lands in the
  wrong phase or the wall method counts 4 workers' imports as 8 s; seam=none; no_claim=real apps' behaviour.

Run: python3 -m pytest harness/light_measure/test_light_measure.py -q
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formulas as F  # noqa: E402
import node_test as NT  # noqa: E402
import table as T  # noqa: E402

approx = pytest.approx


# ---------------------------------------------------------------- Vitest s3

def test_vitest_s3_positive_and_negative():
    """Vitest s3 = (median iso - median no-iso) / median iso, MEASURED; a negative removable is kept as measured."""
    s3, rem = F.vitest_s3([10.0, 12.0, 11.0], [6.0, 7.0, 5.0], n_files=40)
    assert s3["value"] == approx((11.0 - 6.0) / 11.0) and s3["label"] == "MEASURED" and "files=40" in s3["why"]
    assert rem["value"] == approx(5.0)
    s3n, remn = F.vitest_s3([10.0, 10.0, 10.0], [11.0, 12.0, 10.5])
    assert s3n["value"] == approx(-0.1) and s3n["label"] == "MEASURED" and remn["value"] == approx(-1.0)


def test_vitest_s3_unknowns():
    assert F.vitest_s3([1, 1, 1], [1, 1, 1], fixture_fail="F1")[0] == {"value": None, "label": "UNKNOWN", "why": "fixture F1 FAIL"}
    assert F.vitest_s3([1, 1, 1], [1, 1, 1], isolate_control=False)[0]["label"] == "UNKNOWN"


# ---------------------------------------------------------------- Jest bounds

def _jf(start, env, sf, sae, runtime, asserts):
    """A Jest file record in ms, with perfStats laid out from `start`."""
    return {"start": start, "loadTestEnvironmentStart": start - env, "loadTestEnvironmentEnd": start,
            "setupFilesStart": start, "setupFilesEnd": start + sf, "setupAfterEnvStart": start + sf + 5,
            "setupAfterEnvEnd": start + sf + 5 + sae, "runtime": runtime, "assertion_ms": asserts, "hooks_ms": None}


def test_jest_bounds_first_file_and_runtime_overlap():
    """lower drops the first file (earliest start); upper adds runtime - assertions - (setupFiles + setupAfterEnv),
    the part of lower that runtime already covers, for every file but the first."""
    a = _jf(5000, 100, 200, 300, 1000, 400)   # second file by start
    b = _jf(1000, 50, 100, 150, 800, 200)     # first file (earliest start)
    c = _jf(9000, 100, 200, 300, 900, 100)
    lo, up = F.jest_bounds([a, b, c])
    # lower: (0.1+0.2+0.3) + (0.1+0.2+0.3) = 1.2 (file b excluded)
    assert lo == approx(1.2)
    # upper extra: a: 1.0 - 0.4 - 0.5 = 0.1 ; c: 0.9 - 0.1 - 0.5 = 0.3
    assert up == approx(1.2 + 0.4)


def test_jest_hooks_subtracted_only_when_timed():
    f = _jf(0, 0, 0, 0, 1000, 200)
    assert F.jest_file_parts(f)["upper_extra"] == approx(0.8)
    f["hooks_ms"] = 300
    assert F.jest_file_parts(f)["upper_extra"] == approx(0.5)


def test_jest_s3_labels_and_medians():
    runs = [[_jf(0, 0, 1000, 0, 1000, 0), _jf(10, 0, 1000, 0, 1000, 0)]] * 3
    lo, up = F.jest_s3(runs, [4.0, 5.0, 6.0])
    assert lo["value"] == approx(1.0 / 5.0) and lo["label"] == "ESTIMATED"
    assert up["value"] == approx(1.0 / 5.0) and up["label"] == "ESTIMATED"
    assert F.jest_s3(runs, [1, 1, 1], fixture_fail="F2")[0]["why"] == "fixture F2 FAIL"


# ---------------------------------------------------------------- Python

def test_python_removable_and_w():
    rem = F.python_removable(5.5, 2.0)
    assert rem["value"] == approx(3.5) and rem["label"] == "MEASURED"
    w = F.python_w([30.0, 31.0, 29.0], True, [100.0, 100.0, 100.0])
    assert w == {"value": 30.0, "label": "MEASURED", "why": "median par test-command wall"}
    we = F.python_w([90.0], False, [100.0, 120.0, 80.0])
    assert we["value"] == approx(25.0) and we["label"] == "ESTIMATED"
    assert F.python_s3(rem, w)["label"] == "MEASURED" and F.python_s3(rem, w)["value"] == approx(3.5 / 30.0)
    assert F.python_s3(rem, we)["label"] == "ESTIMATED"
    assert F.core_seconds(2.0)["value"] == approx(6.0)


# ---------------------------------------------------------------- projections

def test_node_ratio_with_and_without_steps():
    # no per-step times: R = G / (I + P + Rep (1 - 0.9 s) / S_E), S_E default 1.89
    r0 = F.node_ratio(600.0, 60.0, 30.0, 300.0, 0.0)
    assert r0["value"] == approx(600.0 / (60 + 30 + 300 / 1.89)) and r0["label"] == "ESTIMATED"
    assert "ratio leans low" in r0["why"] and F.S_E_P2_LABEL in r0["why"]
    r3 = F.node_ratio(600.0, 60.0, 30.0, 300.0, 0.5, S_E=2.5)
    assert r3["value"] == approx(600.0 / (60 + 30 + 300 * (1 - 0.45) / 2.5))
    # per-step times: setup/install steps subtracted from G, install not added
    steps = {"checkout": 10.0, "toolchain": 20.0, "cache": 5.0, "install": 65.0, "test": 500.0}
    rs = F.node_ratio(600.0, 60.0, 30.0, 300.0, 0.0, steps=steps)
    assert rs["value"] == approx(500.0 / (30 + 300 / 1.89))
    assert F.node_ratio(600.0, 60.0, 30.0, 300.0, None)["label"] == "UNKNOWN"


def test_python_ratios_with_and_without_steps():
    W = F.lab(100.0, "MEASURED")
    rem = F.lab(20.0, "MEASURED")
    r0, r3 = F.python_ratios(600.0, 50.0, 10.0, W, rem)
    assert r0["value"] == approx(600 / 160) and r3["value"] == approx(600 / (160 - 18))
    assert "no proof yet" in r0["why"] and "no proof yet" in r3["why"]
    r0s, r3s = F.python_ratios(600.0, 50.0, 10.0, W, rem, steps={"install": 100.0})
    assert r0s["value"] == approx(500 / 110) and r3s["value"] == approx(500 / 92)
    _, r3u = F.python_ratios(600.0, 50.0, 10.0, W, F.unknown("trunc failed"))
    assert r3u["label"] == "UNKNOWN"


def test_core_minutes():
    gh, ours = F.core_minutes(4, 600.0, 60.0, 30.0, 300.0)
    assert gh["value"] == approx(40.0) and ours["value"] == approx(4 * 390 / 60)
    assert F.core_minutes(None, 600.0, 1, 1, 1)[0]["label"] == "UNKNOWN"


# ---------------------------------------------------------------- failure rules

def test_failure_rules_10pct_and_2x():
    assert not F.too_many_failed(10, 100) and F.too_many_failed(11, 100)
    ref = {f"t{i}" for i in range(10)}
    ok_run = {f"t{i}": "passed" for i in range(10)}
    one_bad = dict(ok_run, t0="failed")
    two_bad = dict(one_bad, t1="error")
    assert not F.fails_reference(ref, one_bad) and F.fails_reference(ref, two_bad)
    assert F.reference_set([ok_run, one_bad, ok_run]) == ref - {"t0"}
    assert not F.too_slow(20.0, 10.0) and F.too_slow(20.1, 10.0)
    assert F.noiso_ok(ref, [ok_run] * 3, [5, 5, 5], [10, 10, 10]) == (True, "")
    assert F.noiso_ok(ref, [ok_run] * 3, [21, 21, 21], [10, 10, 10])[0] is False
    assert F.par_ok(ref, [two_bad] * 3, [5, 5, 5], [10, 10, 10])[0] is False
    assert F.par_ok(ref, [ok_run] * 3, [5, 5, 5], [10, 10, 10], killed=True)[0] is False


# ---------------------------------------------------------------- table.py refusals

def _run(boot, kind="serial", k=1, pv=None):
    r = {"kind": kind, "k": k, "machine": {"cpu_model": "X", "host": "h", "boot_id": boot}}
    if pv:
        r["pytest_version"] = pv
    return r


def test_table_refuses_mixed_boot_and_pytest_version():
    T.check_runs("a", [_run("b1"), _run("b1", k=2)])
    with pytest.raises(T.Refused):
        T.check_runs("a", [_run("b1"), _run("b2", k=2)])
    T.check_runs("a", [_run("b1", pv="8.4.2"), _run("b1", k=2, pv="8.4.2")])
    with pytest.raises(T.Refused):
        T.check_runs("a", [_run("b1", pv="8.4.2"), _run("b1", k=2, pv="8.3.0")])


def test_table_build_exits_nonzero_on_mixed_boot(tmp_path, monkeypatch):
    app = "o__r"
    (tmp_path / "apps").mkdir()
    (tmp_path / "apps" / "TARGET20.json").write_text(json.dumps({"apps": [{"app": app}]}))
    d = tmp_path / "runs" / app
    d.mkdir(parents=True)
    (d / "serial-1.json").write_text(json.dumps(_run("b1")))
    (d / "serial-2.json").write_text(json.dumps(_run("b2", k=2)))
    monkeypatch.setattr(T, "HERE", str(tmp_path))
    assert T.build(check_only=True) == 1


# ---------------------------------------------------------------- fixture acceptance (read-back)

def test_fixture_acceptance():
    """Reads fixtures/results.json written by `measure.py fixtures` and requires the last attempt of F1-F8 to pass (A2).
    (Card: see the module docstring.)"""
    p = os.path.join(HERE, "fixtures", "results.json")
    if not os.path.exists(p):
        pytest.fail("fixtures/results.json missing: run `python3 measure.py fixtures` first")
    res = json.load(open(p))
    assert sorted(res) == ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"]
    for name, v in res.items():
        assert v["attempts"][-1]["pass"] is True, (name, v["attempts"][-1]["detail"])


# ---------------------------------------------------------------- amendment A2: node:test

CWD = "/w"


def _ev(ev, t, name, file=None, nesting=0, dur=None, **kw):
    e = {"ev": ev, "t": t, "name": name, "nesting": nesting}
    if file:
        e["file"] = file
    if dur is not None:
        e["duration_ms"] = dur
        e["type"] = kw.pop("type", "test")
    e.update(kw)
    return e


def _process_run():
    """Two files under isolation process: file-level events carry data.file and name = the normalized path."""
    a, b = "/w/t/a.test.mjs", "/w/t/b.test.mjs"
    return [
        {"ev": "reporter:start", "t": 1000, "cwd": CWD},
        _ev("test:dequeue", 1100, "t/a.test.mjs", a),
        _ev("test:complete", 1400, "x", a, dur=50), _ev("test:pass", 1400, "x", a, dur=50),
        _ev("test:complete", 1401, "y", a, dur=100, type="suite"), _ev("test:pass", 1401, "y", a, dur=100, type="suite"),
        _ev("test:pass", 1401, "inner", a, nesting=1, dur=90),
        _ev("test:complete", 1500, "t/a.test.mjs", a, dur=400), _ev("test:pass", 1500, "t/a.test.mjs", a, dur=400),
        _ev("test:dequeue", 1500, "t/b.test.mjs", b),
        _ev("test:complete", 1700, "z", b, dur=20), _ev("test:pass", 1700, "z", b, dur=20, skip=True),
        _ev("test:complete", 1800, "t/b.test.mjs", b, dur=300), _ev("test:pass", 1800, "t/b.test.mjs", b, dur=300),
        {"ev": "test:summary", "t": 1801, "counts": {}},
    ]


def test_node_test_file_level_vs_top_level_and_phases():
    """File-level tests are never tests; phase 5 = sum of top-level test:complete (suites included); phase 4 per file =
    file wall - its phase 5; phase 3 = wall - sums; start-up = launch to the first file-level dequeue."""
    r = NT.parse_events(_process_run(), CWD, ["/w/t/a.test.mjs", "/w/t/b.test.mjs"], "process", 2.0, 1000)
    assert set(r["tests"]) == {"t/a.test.mjs:None:None:x#0", "t/a.test.mjs:None:None:inner#0", "t/b.test.mjs:None:None:z#0"}
    assert r["tests"]["t/b.test.mjs:None:None:z#0"] == "skipped" and r["n_files"] == 2 and not r["truncated"]
    ph = r["phases"]
    assert ph["p5"] == approx(0.17) and ph["p4"] == approx((0.4 - 0.15) + (0.3 - 0.02))
    assert ph["p3"]["total"] == approx(2.0 - ph["p4"] - ph["p5"]) and ph["p3"]["startup_to_first_file"] == approx(0.1)
    assert ph["isolation"] == approx(0.3 - 0.02) and ph["p3"]["in_runner_db_setup"] == NT.DB_NA


def test_node_test_none_mode_file_events_and_repeat_ids():
    """Under none a file-level event has no data.file (zero-test file: pass; load failure: fail -> '(file error)');
    repeat count separates identical (file, line, column, name)."""
    a = "/w/a.test.mjs"
    ev = [_ev("test:complete", 1, "bad.test.mjs", dur=1), _ev("test:fail", 1, "bad.test.mjs", dur=1, error="boom"),
          _ev("test:pass", 2, "empty.test.mjs", dur=0),
          _ev("test:complete", 3, "t", a, dur=100, line=2, column=1), _ev("test:pass", 3, "t", a, dur=100, line=2, column=1),
          _ev("test:complete", 4, "t", a, dur=100, line=2, column=1), _ev("test:fail", 4, "t", a, dur=100, line=2, column=1),
          {"ev": "test:summary", "t": 5}]
    r = NT.parse_events(ev, CWD, ["/w/bad.test.mjs", "/w/empty.test.mjs", a], "none", 1.0, 0)
    assert r["tests"] == {"bad.test.mjs (file error)": "error", "a.test.mjs:2:1:t#0": "passed", "a.test.mjs:2:1:t#1": "failed"}
    assert r["phases"]["p4"] == 0.0 and r["phases"]["p5"] == approx(0.2) and r["phases"]["p3"]["total"] == approx(0.8)
    assert r["phases"]["p3"]["startup_to_first_file"] is None


def test_node_test_truncated_and_empty_reporter_file():
    """No test:summary without data.file = truncated (a process.exit under none leaves the file short or empty);
    the run then counts every reference test as failed."""
    a = "/w/a.test.mjs"
    short = [_ev("test:pass", 1, "t", a, dur=1), {"ev": "test:summary", "t": 2, "file": a}]
    assert NT.parse_events(short, CWD, [a], "none", 1.0, 0)["truncated"] is True
    assert NT.parse_events([], CWD, [a], "none", 1.0, 0)["truncated"] is True
    ref = {"x", "y"}
    assert F.truncated_tests(ref) == {"x": "failed", "y": "failed"}
    assert F.fails_reference(ref, F.truncated_tests(ref))


def test_reference_test_absent_from_a_run_counts_as_not_passed():
    ref = {f"t{i}" for i in range(10)}
    run = {f"t{i}": "passed" for i in range(8)}       # t8, t9 absent
    assert F.fails_reference(ref, run)


def test_node_step_s3_process_none_and_hook_rule():
    """Process step: removable = median serial - median none (MEASURED, negative kept); none step: removable 0
    'already shared by the workflow'; hook rule fires above max(10%, 0.2 s) and stays quiet on a 0.3 s decrease."""
    ref = {"a", "b"}
    ok = {"a": "passed", "b": "passed"}
    r = F.node_step_s3("process", [10, 11, 12], [7, 8, 9], ref, [ok] * 3, [2.0] * 3, [2.1] * 3)
    assert r["removable"] == {"value": 3.0, "label": "MEASURED", "why": "median serial 11.000 - median none 8.000"}
    r2 = F.node_step_s3("process", [10] * 3, [10.5] * 3, ref, [ok] * 3, [2.0] * 3, [1.7] * 3)
    assert r2["removable"]["value"] == approx(-0.5)
    r3 = F.node_step_s3("process", [10] * 3, [8] * 3, ref, [ok] * 3, [2.0] * 3, [2.3] * 3, isolation_est=1.5)
    assert r3["removable"]["label"] == "UNKNOWN" and F.HOOK_WHY in r3["removable"]["why"]
    assert r3["isolation_estimated"]["label"] == "ESTIMATED"
    assert F.hook_rule([5.0] * 3, [5.49] * 3) == (False, approx(0.49)) and F.hook_rule([5.0] * 3, [5.51] * 3)[0]
    n = F.node_step_s3("none", [10] * 3, [12] * 3, ref, [ok] * 3, [2.0] * 3, [2.0] * 3)
    assert n["removable"] == {"value": 0.0, "label": "MEASURED", "why": F.SHARED_WHY}
    k = F.node_step_s3("process", [10] * 3, [20] * 3, ref, [ok] * 3, [2.0] * 3, [2.0] * 3, extra_killed=True)
    assert k["removable"]["label"] == "UNKNOWN"


def test_lanes_projection_none_step():
    """G 200, P 10, one none step Rep_n 100, S_E 1.89: R0 = R3 = 1.82 (L4: no go), R3_lanes = 2.96 (flag set).
    A projection that gave R3 = 3.18 (the none step treated as a step with lanes) fails here."""
    steps = [{"rep": 100.0, "lanes": False, "removable": F.lab(0.0, "MEASURED", F.SHARED_WHY),
              "no_lanes_why": "node:test isolation none"}]
    p = F.lanes_projection(200.0, 0.0, 10.0, steps)
    assert round(p["R0"]["value"], 2) == 1.82 and round(p["R3"]["value"], 2) == 1.82
    assert round(p["R3"]["value"], 2) != 3.18
    assert round(p["R3_lanes"]["value"], 2) == 2.96 and "information only" in p["R3_lanes"]["why"]
    assert "step without lanes: possible gain is lanes, not removed setup (R3_lanes)" in p["notes"]
    assert p["s3_app"]["value"] == 0.0 and "engine refuses lanes under node:test isolation none" in p["R0"]["why"]


def test_lanes_projection_step_sums_and_unknown():
    """Multi-step: Rep = sum of median serial walls; s3_app = sum of removable over the steps with lanes / Rep; one
    step UNKNOWN makes s3_app UNKNOWN with the partial sum shown."""
    s = [{"rep": 60.0, "lanes": True, "removable": F.lab(6.0, "MEASURED")},
         {"rep": 30.0, "lanes": True, "removable": F.lab(3.0, "MEASURED")},
         {"rep": 10.0, "lanes": False, "removable": F.lab(0.0, "MEASURED"), "no_lanes_why": "none"}]
    p = F.lanes_projection(None, None, None, s)
    assert p["Rep"] == 100.0 and p["Rep_p"] == 90.0 and p["s3_app"]["value"] == approx(0.09)
    s[1]["removable"] = F.unknown(F.HOOK_WHY)
    p = F.lanes_projection(300.0, 20.0, 10.0, s)
    assert p["s3_app"]["label"] == "UNKNOWN" and p["partial"]["value"] == approx(0.06)
    assert p["R3"]["label"] == "UNKNOWN" and p["R0"]["value"] == approx(300 / (30 + 90 / 1.89 + 10))


# ---------------------------------------------------------------- A2 detectors on fenvix-app's commands at 1542d564

ISO = "--experimental-test-isolation"
OUT = "/o/s.jsonl"
TAIL = f"--test-reporter=spec --test-reporter-destination=stdout --test-reporter={NT.REPORTER} --test-reporter-destination={OUT}"


def test_detector_a_infra_none():
    p = NT.parse_cmd("node --test --experimental-test-isolation=none --test-reporter=spec --test-concurrency=1 test/*.test.ts")
    assert p["mode"] == "none"
    assert p["dropped_flags"] == ["--experimental-test-isolation=none", "--test-reporter=spec", "--test-concurrency=1"]
    assert NT.pinned(p, ISO, p["mode"], OUT) == f"node --test --test-concurrency=1 {ISO}=none {TAIL} test/*.test.ts"
    assert NT.pinned(p, ISO, NT.other_mode(p["mode"]), OUT) == f"node --test --test-concurrency=1 {ISO}=process {TAIL} test/*.test.ts"
    assert NT.flags(p) == ["workflow runs isolation none: removable 0"]


def test_detector_b_infra_none_space_form():
    p = NT.parse_cmd("node --test --experimental-test-isolation none --test-reporter=spec --test-concurrency=1 test/*.test.ts")
    assert p["mode"] == "none" and p["files"] == ["test/*.test.ts"]
    assert NT.pinned(p, ISO, p["mode"], OUT) == f"node --test --test-concurrency=1 {ISO}=none {TAIL} test/*.test.ts"


def test_detector_c_github_app_unit():
    p = NT.parse_cmd("node --test --test-reporter=spec tests/unit/*.test.ts")
    assert p["mode"] == "process" and NT.flags(p) == ["workflow runs parallel: --test-concurrency default"]


def test_detector_d_dashboard_node_options():
    p = NT.parse_cmd("node --experimental-strip-types --disable-warning=ExperimentalWarning --test tests/unit/*.test.ts")
    assert p["mode"] == "process" and "workflow runs parallel: --test-concurrency default" in NT.flags(p)
    assert NT.pinned(p, ISO, "process", OUT) == (f"node --experimental-strip-types --disable-warning=ExperimentalWarning --test "
                                                 f"--test-concurrency=1 {ISO}=process {TAIL} tests/unit/*.test.ts")


def test_detector_e_deploy():
    p = NT.parse_cmd("node --test --test-reporter=spec --test-concurrency=1 test/*.test.mjs")
    assert p["mode"] == "process" and NT.flags(p) == []


def test_detector_f_flag_after_files():
    p = NT.parse_cmd("node --test tests/a.test.ts --test-name-pattern=db")
    assert "--test-name-pattern=db" not in NT.pinned(p, ISO, "process", OUT)
    assert "--test-name-pattern=db: after the file selection, not applied by node (as on GitHub)" in p["dropped_flags"]


def test_detector_g_vitest_isolation():
    assert F.vitest_isolation({})["isolate"] is True
    assert F.vitest_isolation({"test": {"poolOptions": {"forks": {"isolate": False}}}}, major=3)["isolate"] is False
    assert F.vitest_isolation({"test": {"isolate": False}})["isolate"] is False
    mixed = F.vitest_isolation({"test": {}}, projects=[{"test": {"isolate": False}}, {"test": {}}])
    assert mixed["isolate"] is None and mixed["why"] == "mixed isolation across projects"
    vm = F.vitest_isolation({"test": {"pool": "vmThreads"}})
    assert vm["isolate"] is True and vm["lanes"] is False
    sf = F.vitest_isolation({"test": {"poolOptions": {"forks": {"singleFork": True}}}})
    assert sf["isolate"] is True and sf["lanes"] is True


def test_detector_h_space_form_value():
    p = NT.parse_cmd("node --test --test-reporter spec tests/a.test.ts")
    assert p["files"] == ["tests/a.test.ts"] and p["mode"] == "process"
    assert any(d.startswith("--test-reporter") for d in p["dropped_flags"])
    assert NT.pinned(p, ISO, "process", OUT) == f"node --test --test-concurrency=1 {ISO}=process {TAIL} tests/a.test.ts"
    assert NT.flags(p) == ["workflow runs parallel: --test-concurrency default"]


def test_isolation_mode_after_first_file_is_process():
    p = NT.parse_cmd("node --test tests/a.test.ts --experimental-test-isolation=none")
    assert p["mode"] == "process"


def test_value_opts_from_help():
    help_text = "\n".join(["  -r, --require=...           CommonJS module", "  --test-reporter=...  x", "  --test   launch"])
    vo = NT.value_opts(help_text)
    assert {"-r", "--require", "--test-reporter"} <= vo and "--test" not in vo
    assert NT.value_opts(NT.node_help("/root/lm/toolchains/node-v22.23.5-linux-x64/bin/node")) == NT.NODE22_VALUE_OPTS \
        if os.path.exists("/root/lm/toolchains/node-v22.23.5-linux-x64/bin/node") else True
