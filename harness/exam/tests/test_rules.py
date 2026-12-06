"""Unit tests: the difference rule (with the 10-run unstable check and missing tests), the ratio, the fit
arithmetic, the report parsers and the GitHub median. Run: python3 -m pytest harness/exam"""
import json
import os
import subprocess
import sys

import pytest


@pytest.fixture(autouse=True)
def _runner_home_in_tmp(tmp_path, monkeypatch):
    """job_env recreates the runner home (GitHub's /home/runner) empty: in tests it is a temporary directory."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import job
    monkeypatch.setattr(job, "RUNNER_HOME", str(tmp_path / "_runner_home"))

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import exam  # noqa: E402
import github  # noqa: E402
import reports  # noqa: E402
import rules  # noqa: E402

P, F, S = "passed", "failed", "skipped"


def runs(*dicts):
    return [dict(d) for d in dicts]


# ------------------------------------------------------------------ the difference rule


def test_same_results_no_difference():
    s = runs({"a::1": P, "a::2": F}, {"a::1": P, "a::2": F}, {"a::1": P, "a::2": F})
    c = rules.candidates(s, s)
    d = rules.differences(c, {})
    assert d["count"] == 0 and c["compared"] == 2


def test_outcome_change_in_one_engine_run_is_a_difference_when_reruns_are_steady():
    s = runs(*[{"a::1": P, "b::1": P}] * 3)
    e = runs({"a::1": P, "b::1": P}, {"a::1": F, "b::1": P}, {"a::1": P, "b::1": P})
    c = rules.candidates(s, e)
    assert list(c["outcome"]) == ["a::1"]
    d = rules.differences(c, {"a": [{"a::1": P}] * 10})
    assert list(d["differences"]) == ["a::1"] and d["count"] == 1 and not d["unstable"]


def test_candidate_that_changes_in_the_10_serial_reruns_is_unstable_and_not_counted():
    s = runs(*[{"a::1": P}] * 3)
    e = runs({"a::1": F}, {"a::1": P}, {"a::1": P})
    c = rules.candidates(s, e)
    reruns = [{"a::1": P}] * 9 + [{"a::1": F}]
    d = rules.differences(c, {"a": reruns})
    assert d["count"] == 0 and list(d["unstable"]) == ["a::1"]


def test_absent_in_a_rerun_counts_as_a_change():
    c = rules.candidates(runs(*[{"a::1": P}] * 3), runs({"a::1": F}, {"a::1": F}, {"a::1": F}))
    d = rules.differences(c, {"a": [{"a::1": P}] * 9 + [{}]})
    assert list(d["unstable"]) == ["a::1"]


def test_candidate_without_reruns_is_counted():
    c = rules.candidates(runs(*[{"a::1": P}] * 3), runs({"a::1": F}, {"a::1": P}, {"a::1": P}))
    assert rules.differences(c, {})["count"] == 1


def test_test_variable_in_serial_is_never_a_difference():
    s = runs({"a::1": P}, {"a::1": F}, {"a::1": P})
    c = rules.candidates(s, runs({"a::1": F}, {"a::1": F}, {"a::1": F}))
    assert c["serial_variable"] == {"a::1": [P, F, P]}
    assert rules.differences(c, {})["count"] == 0 and c["compared"] == 0


def test_test_missing_in_one_engine_run_is_a_difference():
    s = runs(*[{"a::1": P, "a::2": P}] * 3)
    e = runs({"a::1": P, "a::2": P}, {"a::1": P}, {"a::1": P, "a::2": P})
    d = rules.differences(rules.candidates(s, e), {})
    assert list(d["missing"]) == ["a::2"] and d["count"] == 1


def test_test_only_in_the_engine_arm_is_a_difference():
    s = runs(*[{"a::1": P}] * 3)
    e = runs({"a::1": P, "a::new": P}, {"a::1": P}, {"a::1": P})
    d = rules.differences(rules.candidates(s, e), {})
    assert d["missing"]["a::new"]["side"] == "absent from every serial run" and d["count"] == 1


def test_missing_is_not_cleared_by_reruns():
    s = runs(*[{"a::1": P}] * 3)
    e = runs({}, {"a::1": P}, {"a::1": P})
    d = rules.differences(rules.candidates(s, e), {"a": [{"a::1": P}] * 10})
    assert d["count"] == 1 and "a::1" in d["missing"]


def test_engine_run_with_no_results_makes_every_test_missing():
    s = runs(*[{"a::1": P, "b::1": P}] * 3)
    d = rules.differences(rules.candidates(s, runs({}, {"a::1": P, "b::1": P}, {"a::1": P, "b::1": P})), {})
    assert d["count"] == 2


def test_file_of():
    assert rules.file_of("test/x.test.ts::d > t::odd") == "test/x.test.ts"


# ------------------------------------------------------------------ ratio and fit


def test_ratio():
    assert rules.ratio(600.0, 200.0) == pytest.approx(3.0)


def test_ratio_unknown_without_github():
    assert rules.ratio(None, 200.0) is None


def test_fit_in():
    f = rules.fit(900.0, {"checkout": 1, "setup": 9, "install": 100, "db_prepare": 90, "test": 400})
    # 900 / (600 - 400) = 4.5 >= 3
    assert f["in_fit"] is True and f["best_ratio"] == pytest.approx(4.5) and f["holder"] is None
    assert "= 4.50x >= 3x" in f["arithmetic"]


def test_fit_out_names_the_heaviest_phase():
    f = rules.fit(900.0, {"checkout": 1, "setup": 9, "install": 200, "db_prepare": 140, "test": 250})
    # 900 / 350 = 2.57 < 3
    assert f["in_fit"] is False and f["holder"] == "install" and f["best_ratio"] == pytest.approx(900 / 350)


def test_fit_boundary_is_in():
    assert rules.fit(300.0, {"install": 100.0, "test": 50.0})["in_fit"] is True


def test_fit_unknown_without_github():
    f = rules.fit(None, {"install": 10.0, "test": 50.0})
    assert f["in_fit"] is None and f["arithmetic"].startswith("UNKNOWN")


def test_median():
    assert rules.median([3, None, 1, 2]) == 2 and rules.median([None]) is None


# ------------------------------------------------------------------ reports


def test_junit(tmp_path):
    p = tmp_path / "r.xml"
    p.write_text("""<?xml version="1.0"?><testsuites><testsuite name="test/a.test.ts" tests="4">
      <testcase classname="test/a.test.ts" name="d &gt; ok"/>
      <testcase classname="test/a.test.ts" name="d &gt; bad"><failure message="x"/></testcase>
      <testcase classname="test/a.test.ts" name="d &gt; skip"><skipped/></testcase>
      <testcase classname="test/a.test.ts" name="d &gt; ok"/>
    </testsuite><testsuite name="test/broken.test.ts" errors="1" tests="0"></testsuite></testsuites>""")
    r = reports.read("junit", str(p))
    assert r == {"test/a.test.ts::d > ok": P, "test/a.test.ts::d > bad": F, "test/a.test.ts::d > skip": S,
                 "test/a.test.ts::d > ok#2": P, "test/broken.test.ts::(file)": F}


def test_jest_json(tmp_path):
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"testResults": [
        {"name": "/w/src/t/a.test.ts", "assertionResults": [
            {"ancestorTitles": ["A"], "title": "x", "status": "passed"},
            {"ancestorTitles": [], "title": "y", "status": "pending"},
            {"ancestorTitles": ["A", "B"], "title": "z", "status": "failed"}]},
        {"name": "/w/src/t/b.test.ts", "assertionResults": [], "status": "failed", "failureMessage": "boom"}]}))
    r = reports.read("jest-json", str(p), "/w/src")
    assert r == {"t/a.test.ts::A > x": P, "t/a.test.ts::y": S, "t/a.test.ts::A > B > z": F, "t/b.test.ts::(file)": F}


def test_fenvix_outcomes(tmp_path):
    p = tmp_path / "o.json"
    p.write_text(json.dumps({"outcomes": {"t/a.test.ts::x": "passed", "t/a.test.ts::y": "todo",
                                          "t/b.test.ts": "error"}}))
    assert reports.read("fenvix", str(p)) == {"t/a.test.ts::x": P, "t/a.test.ts::y": S, "t/b.test.ts::(file)": F}



def test_fenvix_ids_match_junit_ids(tmp_path):
    """fenvix joins describe blocks with '::', JUnit with ' > ': the same test must get the same id."""
    o = tmp_path / "o.json"
    o.write_text(json.dumps({"outcomes": {"t/a.test.ts::A::B::x": "passed"}}))
    j = tmp_path / "r.xml"
    j.write_text('<testsuites><testsuite name="t/a.test.ts"><testcase classname="t/a.test.ts" name="A &gt; B &gt; x"/>'
                 '</testsuite></testsuites>')
    assert reports.read("fenvix", str(o)) == reports.read("junit", str(j)) == {"t/a.test.ts::A > B > x": P}


def test_fenvix_project_qualified_ids_match_junit_ids(tmp_path):
    """Under Vitest projects fenvix ids name the project after the file ('<file>@@<project>::...', plur 2026-12-05:
    every test read as missing on both sides); Vitest's JUnit report does not. The same test must get the same id."""
    o = tmp_path / "o.json"
    o.write_text(json.dumps({"outcomes": {"packages/claw/t/a.test.ts@@@plur-ai/claw::A::x": "passed",
                                          "packages/x/t/b.test.ts@@core-pglite": "error"}}))
    j = tmp_path / "r.xml"
    j.write_text('<testsuites><testsuite name="packages/claw/t/a.test.ts"><testcase classname="packages/claw/t/a.test.ts"'
                 ' name="A &gt; x"/></testsuite></testsuites>')
    got = reports.read("fenvix", str(o))
    assert got == {"packages/claw/t/a.test.ts::A > x": P, "packages/x/t/b.test.ts::(file)": F}
    assert {k: v for k, v in got.items() if "claw" in k} == reports.read("junit", str(j))


def test_engine_outcomes_win_over_an_overwritten_report(tmp_path):
    run = tmp_path / "engine-1"
    (run / "engine-out").mkdir(parents=True)
    (run / "engine-out" / "outcomes.json").write_text(json.dumps({"outcomes": {"t/a.test.ts::x": "passed",
                                                                            "t/a.test.ts::y": "failed"}}))
    rep = tmp_path / "engine-1.report.xml"
    rep.write_text('<testsuites><testsuite name="t/a.test.ts"><testcase classname="t/a.test.ts" name="y"/>'
                   '</testsuite></testsuites>')
    spec = {"report_format": "junit", "workdir": ""}
    res, src = exam.results_of(spec, {"run_dir": str(run), "report": str(rep)})
    assert src.startswith("engine outcomes.json") and res == {"t/a.test.ts::x": P, "t/a.test.ts::y": F}
    os.remove(run / "engine-out" / "outcomes.json")
    res, src = exam.results_of(spec, {"run_dir": str(run), "report": str(rep)})
    assert src.startswith("runner report") and res == {"t/a.test.ts::y": P}

# ------------------------------------------------------------------ commands and GitHub


def test_engine_template_placeholders():
    spec = {"runner": "vitest", "workdir": "apps/api", "serial": {"bin": "node_modules/.bin/vitest",
                                                                   "args": "run --outputFile.junit={report}"}}
    c = exam.engine_cmd("fenvix-run node --project {workdir} --runner {runner} --out {out} -- {serial_args}", spec,
                        "/r/engine-1", "/r/rep.xml")
    assert c == ("fenvix-run node --project /r/engine-1/src/apps/api --runner vitest --out /r/engine-1/engine-out -- "
                 "run --outputFile.junit=/r/rep.xml")
    assert exam.engine_cmd("{serial}", spec, "/r/e", "/r/rep.xml") == "node_modules/.bin/vitest run --outputFile.junit=/r/rep.xml"
    assert exam.one_file_cmd(spec, "/r/x.xml", "test/a b.ts") == \
        "node_modules/.bin/vitest run --outputFile.junit=/r/x.xml 'test/a b.ts'"


class FakeClient:
    def __init__(self, runs, jobs, repo_status=200):
        self.runs, self.jobs, self.repo_status = runs, jobs, repo_status

    def get(self, path, params=None):
        if path.endswith("/jobs"):
            rid = int(path.split("/")[-2])
            return 200, {"jobs": self.jobs[rid]}, {}, path
        if self.repo_status != 200:
            return self.repo_status, {"message": "denied"}, {}, path
        return 200, {"default_branch": "main"}, {}, path

    def pages(self, path, params=None, max_pages=1, key=None, stop=None):
        yield 1, self.runs, 200, path


def _job(name, start, end, ok=True):
    return {"name": name, "conclusion": "success" if ok else "failure", "html_url": f"j/{name}",
            "started_at": f"2026-11-01T00:{start:02d}:00Z", "completed_at": f"2026-11-01T00:{end:02d}:00Z"}


def test_github_median_sum_of_shards_and_failed_runs_skipped():
    runs_ = [{"id": i, "head_branch": "main", "html_url": f"r/{i}", "created_at": "x"} for i in range(1, 14)]
    jobs = {i: [_job("api-test (1)", 0, 2), _job("api-test (2)", 0, i % 3 + 1), _job("lint", 0, 50)] for i in range(1, 14)}
    jobs[1] = [_job("api-test (1)", 0, 2, ok=False), _job("api-test (2)", 0, 1)]
    spec = {"repo": "o/r", "workflow": ".github/workflows/ci.yml", "github": {"name_regex": r"api-test.*",
                                                                             "combine": "sum"}}
    g = github.declared(spec, FakeClient(runs_, jobs))
    assert len(g["runs"]) == 10 and g["runs"][0]["run"] == "r/2"
    secs = sorted(r["seconds"] for r in g["runs"])
    assert g["median_s"] == (secs[4] + secs[5]) / 2 and g["label"].startswith("DECLARED")


def test_github_unknown_when_api_refuses():
    g = github.declared({"repo": "o/r", "workflow": "w.yml", "github": {"name_regex": "x"}}, FakeClient([], {}, 403))
    assert g["median_s"] is None and g["label"] == "UNKNOWN" and "403" in g["reason"]


def test_test_user(tmp_path, monkeypatch):
    import job
    log = open(tmp_path / "log", "w")
    env = {"HOME": "/root"}
    assert job.hand_to_test_user({}, str(tmp_path / "r"), env, log) is None and env == {"HOME": "/root"}
    if os.geteuid() != 0:
        pytest.skip("handing a directory to another user needs root")
    import pwd
    try:
        uid = pwd.getpwnam("runner").pw_uid
    except KeyError:
        pytest.skip("no user runner")
    run = tmp_path / "runs" / "engine-1"
    (run / "src").mkdir(parents=True)
    home = tmp_path / "home" / "runner"  # job_env's HOME (GitHub's /home/runner layout)
    (home / "work" / "_temp").mkdir(parents=True)
    monkeypatch.setattr(job, "RUNNER_HOME", str(home))
    # a HOME that is not the runner home is never handed over (it was /root once: chown -R of root's files)
    other = tmp_path / "other-home"
    other.mkdir()
    r0 = tmp_path / "runs0" / "engine-0"
    r0.mkdir(parents=True)
    job.hand_to_test_user({"test_user": "runner"}, str(r0), {"HOME": str(other)}, log)
    assert os.stat(other).st_uid == 0 and os.stat(r0).st_uid == uid
    env = {"HOME": str(home)}
    assert job.hand_to_test_user({"test_user": "runner"}, str(run), env, log) == "runner"
    assert env["HOME"] == str(home)
    assert {os.stat(p).st_uid for p in (run, run / "src", run.parent, home, home / "work" / "_temp")} == {uid}
    code, _ = job.sh(f'test "$(id -un)" = runner && test "$HOME" = {home}', str(run), {**os.environ, **env},
                     log, user="runner")
    assert code == 0


def test_fenvix_id_with_colons_in_the_name_is_aligned():
    known = {"a.ts::d > accepts an explicit ::uuid cast", "a.ts::d > plain"}
    eng = [{"a.ts::d > accepts an explicit  > uuid cast": "passed", "a.ts::d > plain": "passed", "a.ts::x > y": "failed"}]
    assert reports.align(eng, known) == [{"a.ts::d > accepts an explicit ::uuid cast": "passed",
                                          "a.ts::d > plain": "passed", "a.ts::x > y": "failed"}]


def test_fenvix_repeat_suffix_and_newlines_are_aligned_with_junit():
    # drydock 2026-12-05: JUnit "x#2" (harness numbering) and a newline read back as a space by the XML parser;
    # fenvix "x #2" and the newline kept
    known = {"a.ts::d > rejects", "a.ts::d > rejects#2", "a.ts::d > paths: a: {b} ", "a.ts::d > two #2"}
    eng = [{"a.ts::d > rejects": "passed", "a.ts::d > rejects #2": "passed", "a.ts::d > paths: a: {b}\n": "passed",
            "a.ts::d > two #2": "passed", "a.ts::d > other #2": "failed"}]
    assert reports.align(eng, known) == [{"a.ts::d > rejects": "passed", "a.ts::d > rejects#2": "passed",
                                          "a.ts::d > paths: a: {b} ": "passed", "a.ts::d > two #2": "passed",
                                          "a.ts::d > other #2": "failed"}]


def test_fenvix_crlf_and_cr_in_a_name_are_aligned_with_junit():
    # plur 2026-12-05: XML reads "\r\n" and a lone "\r" of an attribute as ONE space (XML 1.0 2.11, 3.3.3), so the
    # names "x\r\ny" and "x\ry" are "x y" and "x y#2" in the JUnit reading; fenvix keeps the characters
    known = {"a.ts::d > x y", "a.ts::d > x y#2"}
    eng = [{"a.ts::d > x\r\ny": "passed", "a.ts::d > x\ry": "passed"}]
    assert reports.align(eng, known) == [{"a.ts::d > x y": "passed", "a.ts::d > x y#2": "passed"}]


def test_fenvix_names_with_control_characters_are_aligned():
    # drydock label-override: Vitest's JUnit drops U+007F and U+009F, so "a\x7fb" and "a\x9fb" read "ab" and "ab#2";
    # an escaped "\\u0000" (text, not a character) and a bidi character (not a control) are kept as they are
    known = {"v.ts::d > (ab)", "v.ts::d > (ab)#2", "v.ts::d > (a\\u0000b)", "v.ts::d > (a\u202eb)"}
    eng = [{"v.ts::d > (a\x7fb)": "passed", "v.ts::d > (a\x9fb)": "failed", "v.ts::d > (a\\u0000b)": "passed",
            "v.ts::d > (a\u202eb)": "passed"}]
    assert reports.align(eng, known) == [{"v.ts::d > (ab)": "passed", "v.ts::d > (ab)#2": "failed",
                                          "v.ts::d > (a\\u0000b)": "passed", "v.ts::d > (a\u202eb)": "passed"}]
    # a third such name with no third JUnit id stays as it is (missing), it does not overwrite another
    eng3 = [{"v.ts::d > (a\x7fb)": "passed", "v.ts::d > (a\x9fb)": "passed", "v.ts::d > (a\x81b)": "failed"}]
    got = reports.align(eng3, {"v.ts::d > (ab)", "v.ts::d > (ab)#2"})[0]
    assert sorted(got.values()) == ["failed", "passed", "passed"] and "v.ts::d > (a\x81b)" in got


def test_fenvix_alignment_is_not_ambiguous():
    # two known ids with the same key: neither is chosen, the fenvix id stays and counts as missing
    known = {"a.ts::d > x#2", "a.ts::d > x #2"}
    eng = [{"a.ts::d > y #2": "passed"}]
    assert reports.align(eng, known) == eng
    known2 = {"a.ts::d > t\tu", "a.ts::d > t u"}
    assert reports.align([{"a.ts::d > t\nu": "passed"}], known2) == [{"a.ts::d > t\nu": "passed"}]


def test_runs_on_different_machines_are_flagged():
    m1 = {"kernel": "6.18.44-fc-v1157", "boot_id": "aaaa1111"}
    m2 = {"kernel": "6.18.44-fc-v1252", "boot_id": "bbbb2222"}
    one = {"serial": [{"machine": m1}] * 3, "engine": [{"machine": m1}] * 3}
    assert exam.same_machine(one)[0] is True
    two = {"serial": [{"machine": m1}] * 3, "engine": [{"machine": m2}] * 3}
    assert exam.same_machine(two)[0] is False
    old = {"serial": [{}] * 3, "engine": [{"machine": m1}] * 3}
    ok, text = exam.same_machine(old)
    assert ok is None and "not recorded: serial-1, serial-2, serial-3" in text


def test_a_suite_with_services_declares_them_to_the_engine(tmp_path, monkeypatch):
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    spec = {"sha": "x", "repo": "o/r", "services": [{"name": "postgres"}, {"name": "redis"}]}
    env = job.job_env(spec, str(tmp_path / "run"), str(tmp_path / "src"))
    assert env["FENVIX_JOB_SERVICES"] == "2"
    env = job.job_env({"sha": "x", "repo": "o/r"}, str(tmp_path / "run2"), str(tmp_path / "src"))
    assert "FENVIX_JOB_SERVICES" not in env or env["FENVIX_JOB_SERVICES"] == os.environ.get("FENVIX_JOB_SERVICES")


def test_github_checkout_env(tmp_path, monkeypatch):
    # capir (coordinator 2026-12-04): a suite with github_checkout gets a push run's GITHUB_* variables and the git
    # toolchain first on PATH; a suite without it is unchanged
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    (tmp_path / "toolchains" / "git-2.53.0" / "bin").mkdir(parents=True)
    spec = {"sha": "a" * 40, "repo": "getyak/capir", "github_checkout": {"ref": "refs/heads/main"}}
    env = job.job_env(spec, str(tmp_path / "run"), str(tmp_path / "src"))
    assert env["GITHUB_REPOSITORY"] == "getyak/capir" and env["GITHUB_REF"] == "refs/heads/main"
    assert env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_SHA"] == "a" * 40
    assert env["PATH"].split(":")[0] == str(tmp_path / "toolchains" / "git-2.53.0" / "bin")
    plain = job.job_env({"sha": "b" * 40, "repo": "o/r"}, str(tmp_path / "run2"), str(tmp_path / "src"))
    assert "GITHUB_REPOSITORY" not in plain and "git-2.53.0" not in plain["PATH"]


def test_job_env_carries_no_global_agent_variables(tmp_path, monkeypatch):
    # ironcurtain (scan-b, 2026-12-05): global-agent read this container's GLOBAL_AGENT_HTTPS_PROXY and broke npm ci;
    # a GitHub runner sets no GLOBAL_AGENT_* variable, so the job gets none, whatever the session has
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    monkeypatch.setenv("GLOBAL_AGENT_HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("GLOBAL_AGENT_NO_PROXY", "localhost")
    monkeypatch.setenv("GLOBAL_AGENT_ENVIRONMENT_VARIABLE_NAMESPACE", "X_")
    monkeypatch.setenv("NOT_GLOBAL_AGENT_X", "kept")
    env = job.job_env({"sha": "c" * 40, "repo": "o/r"}, str(tmp_path / "run"), str(tmp_path / "src"))
    assert [k for k in env if k.startswith("GLOBAL_AGENT_")] == []
    assert env["NOT_GLOBAL_AGENT_X"] == "kept"


def test_nonfatal_step_is_recorded_and_the_job_goes_on(tmp_path, monkeypatch):
    # codex-multi-auth's audit step (coordinator 2026-12-04): its failure is recorded, the following steps and the test
    # step run; a step without `nonfatal` still stops the job
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    monkeypatch.setattr(job, "mirror", lambda spec: str(tmp_path / "m.git"))
    monkeypatch.setattr(job, "ensure_images", lambda spec, log: False)
    monkeypatch.setattr(job, "start_services", lambda spec, log: False)
    monkeypatch.setattr(job, "stop_services", lambda spec: None)
    import subprocess
    src = tmp_path / "w"
    subprocess.run(["git", "init", "-q", str(src)], check=True)
    (src / "f").write_text("x")
    subprocess.run(["git", "-C", str(src), "add", "f"], check=True)
    subprocess.run(["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c"], check=True)
    subprocess.run(["git", "clone", "-q", "--bare", str(src), str(tmp_path / "m.git")], check=True)
    sha = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    spec = {"sha": sha, "repo": "o/r", "prepare": [{"run": "exit 3", "nonfatal": "app red today"}, "touch after"]}
    rec = job.run_job(spec, str(tmp_path / "run"), "test -f after", keep_checkout=True)
    assert rec["failed_at"] is None and rec["test_exit"] == 0, rec
    assert rec["nonfatal_failed"] == [{"run": "exit 3", "exit": 3, "why": "app red today"}]
    spec["prepare"] = ["exit 3", "touch after"]
    rec = job.run_job(spec, str(tmp_path / "run2"), "test -f after")
    assert rec["failed_at"] == "db_prepare: exit 3", rec


def test_job_env_drops_git_config_and_path_entries_the_test_user_cannot_search(tmp_path, monkeypatch):
    # ironcurtain (scan-b, 2026-12-05): this session's GIT_CONFIG_* url.insteadOf rewrites turned a test's ssh origin
    # into https, and a PATH entry `runner` cannot search (the session's rm-guard directory) made a spawn fail EACCES.
    # A GitHub runner has neither (coordinator 03:50, rule 10)
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    monkeypatch.setattr(job, "RUNNER_HOME", str(tmp_path / "home" / "runner"))
    closed = tmp_path / "guard"
    (closed / "refuse").mkdir(parents=True)
    os.chmod(closed, 0o700)
    monkeypatch.setenv("PATH", f"{closed / 'refuse'}:/usr/bin")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "url.https://github.com/.insteadOf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "git@github.com:")
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'core.x'='y'")
    spec = {"sha": "d" * 40, "repo": "o/r", "test_user": "runner"}
    env = job.job_env(spec, str(tmp_path / "run"), str(tmp_path / "src"))
    assert [k for k in env if k.startswith("GIT_CONFIG") and k != "GIT_CONFIG_GLOBAL"] == []
    assert env["GIT_CONFIG_GLOBAL"] == str(tmp_path / "run" / "gitconfig")
    parts = env["PATH"].split(":")
    if os.geteuid() == 0:
        assert str(closed / "refuse") not in parts
    assert "/usr/bin" in parts
    # root (no test_user) searches every directory: nothing is dropped for searchability
    root = job.job_env({"sha": "d" * 40, "repo": "o/r"}, str(tmp_path / "run2"), str(tmp_path / "src"))
    assert str(closed / "refuse") in root["PATH"].split(":")
    assert job.searchable("/usr/bin", "runner") and job.searchable("/usr/bin", None)


def test_home_and_runner_temp_have_githubs_layout_recreated_empty_per_run(tmp_path, monkeypatch):
    # ironcurtain (scan-b): a 50-byte HOME made a socket path pass macOS's sun_path budget, a long RUNNER_TEMP made a
    # unix socket path pass Linux's 108 bytes, an empty HOME changed a directory picker; GitHub has HOME=/home/runner
    # (with `work`) and RUNNER_TEMP=/home/runner/work/_temp (coordinator 03:50, rule 10)
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    home = tmp_path / "home" / "runner"
    monkeypatch.setattr(job, "RUNNER_HOME", str(home))
    env = job.job_env({"sha": "e" * 40, "repo": "o/r"}, str(tmp_path / "run"), str(tmp_path / "src"))
    assert env["HOME"] == str(home)
    assert env["RUNNER_TEMP"] == env["TMPDIR"] == str(home / "work" / "_temp")
    assert sorted(os.listdir(home)) == [job.RUNNER_HOME_MARKER, "work"] and os.listdir(home / "work") == ["_temp"]
    (home / ".stale").write_text("from the run before")
    (home / "work" / "_temp" / "sock").write_text("x")
    env2 = job.job_env({"sha": "e" * 40, "repo": "o/r"}, str(tmp_path / "run2"), str(tmp_path / "src"))
    assert sorted(os.listdir(home)) == [job.RUNNER_HOME_MARKER, "work"] and os.listdir(home / "work" / "_temp") == []
    assert env2["GITHUB_ENV"].startswith(str(home / "work" / "_temp"))
    # the default is GitHub's path itself (read from the source: a reload would undo every test's patch)
    src = open(job.__file__).read()
    assert 'RUNNER_HOME = os.environ.get("EXAM_RUNNER_HOME", "/home/runner")' in src


def test_test_step_runs_through_the_workflows_package_manager(tmp_path):
    # ironcurtain (scan-b): `npm test` puts node_modules/.bin on PATH and a test spawns `mcp-server-filesystem` by
    # name; the exam ran node_modules/.bin/vitest directly. Every spec names its workflow's launcher, used by both arms
    import job
    import shutil as _sh
    proj = tmp_path / "proj" / "pkg"
    (proj / "node_modules" / ".bin").mkdir(parents=True)
    (proj / "package.json").write_text('{"name": "pkg", "version": "1.0.0"}')
    tool = proj / "node_modules" / ".bin" / "dep-cli"
    tool.write_text("#!/bin/sh\necho dep-cli-ran\n")
    tool.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("npm_")}
    env["npm_config_cache"] = str(tmp_path / "npmcache")
    log = open(tmp_path / "log.txt", "w")
    code, _ = job.sh(job.launch({"serial": {}}, "dep-cli"), str(proj), env, log)
    assert code == 127  # as the exam ran it before: not on PATH
    if _sh.which("npm"):
        code, _ = job.sh(job.launch({"serial": {"launcher": "npm"}}, "dep-cli && echo \"a b\""), str(proj), env, log)
        assert code == 0
    if _sh.which("pnpm"):
        code, _ = job.sh(job.launch({"serial": {"launcher": "pnpm"}}, "dep-cli"), str(proj), env, log)
        assert code == 0
    log.close()
    out = (tmp_path / "log.txt").read_text()
    if _sh.which("npm"):
        assert "dep-cli-ran" in out and "a b" in out
    with pytest.raises(ValueError):
        job.launch({"serial": {"launcher": "yarn2"}}, "x")
    # every suite in the queue names its workflow's launcher
    import glob
    for p in glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "suites", "*.json")):
        s = json.load(open(p))
        assert s["serial"].get("launcher") in job.LAUNCHERS, p


def test_runner_home_without_the_exams_marker_is_left_untouched(tmp_path, monkeypatch):
    # scan-b (2026-12-05): /home/runner held 6.4 GB of another tool's checkouts; the harness removes the runner home
    # only when it carries the marker the harness wrote, otherwise the run stops naming the path
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    home = tmp_path / "home" / "runner"
    monkeypatch.setattr(job, "RUNNER_HOME", str(home))
    (home / "scan-apps").mkdir(parents=True)
    (home / "scan-apps" / "keep.txt").write_text("not the exam's")
    with pytest.raises(job.RunnerHomeNotOurs, match=str(home)):
        job.job_env({"sha": "f" * 40, "repo": "o/r"}, str(tmp_path / "run"), str(tmp_path / "src"))
    assert (home / "scan-apps" / "keep.txt").read_text() == "not the exam's"
    # with the marker (a home the harness made): a fresh, empty home
    (home / job.RUNNER_HOME_MARKER).write_text("x")
    env = job.job_env({"sha": "f" * 40, "repo": "o/r"}, str(tmp_path / "run"), str(tmp_path / "src"))
    assert env["HOME"] == str(home) and sorted(os.listdir(home)) == [job.RUNNER_HOME_MARKER, "work"]
    # an empty directory or none at all is taken as is
    import shutil as _sh
    _sh.rmtree(home)
    home.mkdir()
    job.job_env({"sha": "f" * 40, "repo": "o/r"}, str(tmp_path / "run"), str(tmp_path / "src"))
    assert (home / job.RUNNER_HOME_MARKER).is_file()


def test_npm_launcher_exports_no_call_config_and_a_nested_npm_exec_works(tmp_path):
    # ironcurtain on 2140fe86 (scan-b a461e431b): `npm exec -c <cmd>` exported npm_config_call, and the app's own
    # `npx -y <pkg>` then failed EUSAGE (27 reds). Inside the launcher, a nested `npm exec --offline -- <bin>` of a
    # local file: package must work and npm_config_call must be absent; pnpm's launcher likewise
    import job
    import shutil as _sh
    if not _sh.which("npm"):
        pytest.skip("npm not on PATH")
    proj = tmp_path / "proj"
    tool = tmp_path / "tool"
    (tool / "bin").mkdir(parents=True)
    (tool / "package.json").write_text('{"name": "nested-tool", "version": "1.0.0", "bin": {"nested-tool": "bin/t.js"}}')
    (tool / "bin" / "t.js").write_text("#!/usr/bin/env node\nconsole.log('nested-tool-ran call=' + (process.env.npm_config_call || 'unset'))\n")
    (tool / "bin" / "t.js").chmod(0o755)
    proj.mkdir()
    (proj / "package.json").write_text('{"name": "app", "version": "1.0.0", "dependencies": {"nested-tool": "file:../tool"}}')
    env = {k: v for k, v in os.environ.items() if not k.lower().startswith("npm_")}
    env["npm_config_cache"] = str(tmp_path / "npmcache")
    r = subprocess.run(["npm", "install", "--offline", "--no-audit", "--no-fund"], cwd=proj, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    cmd = 'echo "outer call=${npm_config_call-unset}"; npm exec --offline -- nested-tool'
    for name in ("npm", "pnpm"):
        if not _sh.which(name):
            continue
        log = open(tmp_path / f"log-{name}.txt", "w")
        code, _ = job.sh(job.launch({"serial": {"launcher": name}}, cmd), str(proj), env, log)
        log.close()
        out = (tmp_path / f"log-{name}.txt").read_text()
        assert code == 0, (name, out)
        assert "outer call=unset" in out and "nested-tool-ran call=unset" in out, (name, out)


def _limit_job(tmp_path, monkeypatch, workflow):
    import subprocess
    import job
    monkeypatch.setattr(job, "WORK", str(tmp_path))
    monkeypatch.setattr(job, "mirror", lambda spec: str(tmp_path / "m.git"))
    monkeypatch.setattr(job, "ensure_images", lambda spec, log: False)
    monkeypatch.setattr(job, "start_services", lambda spec, log: False)
    monkeypatch.setattr(job, "stop_services", lambda spec: None)
    src = tmp_path / "w"
    (src / ".github" / "workflows").mkdir(parents=True)
    (src / ".github" / "workflows" / "ci.yml").write_text(workflow)
    subprocess.run(["git", "init", "-q", str(src)], check=True)
    subprocess.run(["git", "-C", str(src), "add", "."], check=True)
    subprocess.run(["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c"], check=True)
    subprocess.run(["git", "clone", "-q", "--bare", str(src), str(tmp_path / "m.git")], check=True)
    sha = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return job, {"sha": sha, "repo": "o/r", "workflow": ".github/workflows/ci.yml", "job": "test (the one job)", "test_step": "pnpm test"}


def test_p_cr2_the_workflow_limit_kills_the_test_step_at_its_minute(tmp_path, monkeypatch):
    # P-CR2 (new-brain main-eng-review-detjs-cold-run-limit-20261206, CR-1): the exam's limit is the job's own
    # timeout-minutes, not a harness constant: 1 minute against a 2-minute sleep ends 124 at about 60 s
    job, spec = _limit_job(tmp_path, monkeypatch, "jobs:\n  test:\n    runs-on: ubuntu-latest\n    timeout-minutes: 1\n    steps:\n      - run: pnpm test\n")
    rec = job.run_job(spec, str(tmp_path / "run"), "sleep 120")
    assert rec["limit_s"] == 60.0, rec
    assert rec["limit_source"].startswith(".github/workflows/ci.yml:4: the test job's timeout-minutes: 1"), rec
    assert rec["test_exit"] == 124, rec
    assert 55 <= rec["phases"]["test"] <= 80, rec


def test_p_cr2_a_step_limit_wins_and_no_limit_is_githubs_360_minutes(tmp_path, monkeypatch):
    job, spec = _limit_job(tmp_path, monkeypatch, "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: pnpm test\n")
    rec = job.run_job(spec, str(tmp_path / "run"), "true")
    assert rec["limit_s"] == 360 * 60.0, rec
    assert "sets no timeout-minutes: GitHub's default 360 min" in rec["limit_source"], rec
    assert "test step at line 5" in rec["limit_source"], rec
    w = "jobs:\n  test:\n    timeout-minutes: 30\n    steps:\n      - run: pnpm test\n        timeout-minutes: 7\n"
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / "c" / ".github" / "workflows" / "ci.yml").write_text(w)
    assert job.job_limit(spec, str(tmp_path / "c"))[0] == 7 * 60.0
    # a limit that cannot be read (no such job, an expression) is the default, and says so
    assert job.job_limit({**spec, "job": "other"}, str(tmp_path / "c"))[1].startswith("limit not read, default 360 min")
    (tmp_path / "c" / ".github" / "workflows" / "ci.yml").write_text(w.replace("7", "${{ inputs.t }}"))
    assert job.job_limit(spec, str(tmp_path / "c")) [0] == 360 * 60.0


def test_cr5_a_timed_out_step_leaves_no_process_of_its_group(tmp_path, monkeypatch):
    # CR-5 (new-brain main-eng-review-detjs-cold-run-limit-20261206): plur run 2's cut engine-1 went on as an orphan
    # after the 124 and wrote its summary into the log. A step's child that ignores SIGTERM and outlives its shell, with a
    # 1-minute limit: after the 124 no process of the step's group is alive, and record.json says the group was killed
    import time
    job, spec = _limit_job(tmp_path, monkeypatch, "jobs:\n  test:\n    runs-on: ubuntu-latest\n    timeout-minutes: 1\n    steps:\n      - run: pnpm test\n")
    pidf = tmp_path / "child.pid"
    cmd = f"( trap '' TERM; echo $BASHPID > {pidf}; exec sleep 300 ) & sleep 300"
    rec = job.run_job(spec, str(tmp_path / "run"), cmd)
    assert rec["test_exit"] == 124, rec
    pid = int(pidf.read_text())
    time.sleep(1)
    alive = True
    try:
        os.kill(pid, 0)
        st = open(f"/proc/{pid}/stat").read().split(") ")[1].split()[0]
        alive = st != "Z"
    except (ProcessLookupError, FileNotFoundError):
        alive = False
    if alive:
        os.kill(pid, 9)
    assert not alive, f"the step's child {pid} outlived the 124"
    assert rec.get("killed_group") is True, rec
