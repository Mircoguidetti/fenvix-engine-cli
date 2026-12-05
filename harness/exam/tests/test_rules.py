"""Unit tests: the difference rule (with the 10-run unstable check and missing tests), the ratio, the fit
arithmetic, the report parsers and the GitHub median. Run: python3 -m pytest harness/exam"""
import json
import os
import sys

import pytest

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


def test_test_user(tmp_path):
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
    assert job.hand_to_test_user({"test_user": "runner"}, str(run), env, log) == "runner"
    assert env["HOME"] == str(run / "home")
    assert {os.stat(p).st_uid for p in (run, run / "src", run / "home", run.parent)} == {uid}
    code, _ = job.sh(f'test "$(id -un)" = runner && test "$HOME" = {run / "home"}', str(run), {**os.environ, **env},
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
