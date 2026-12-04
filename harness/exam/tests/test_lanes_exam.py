"""lanes_exam.py (work order new-brain specs/20261204-lanes-exam-driver.md), from the reviewer's round-2 fixtures
(tests/fixtures/triangle-r2, copied unchanged from new-brain 1c7e22e)."""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import lanes_exam  # noqa: E402

FX = os.path.join(HERE, "fixtures", "triangle-r2")
SKIP = "/tmp/claude-0/-home-user/8ae3d65a-ea89-594a-b548-7e3144fdfefd/scratchpad/r2/vt/apps/web/test/skip.test.js"
DUP = "/tmp/claude-0/-home-user/8ae3d65a-ea89-594a-b548-7e3144fdfefd/scratchpad/r2/vt/apps/web/test/dup.test.js"


def _report(path, files):
    """A Vitest/Jest JSON report: files = {abs path: [(ancestors, title, status)]}."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tr = [{"name": f, "status": "failed" if any(s == "failed" for *_, s in ts) else "passed",
           "assertionResults": [{"ancestorTitles": a, "title": t, "status": s} for a, t, s in ts]}
          for f, ts in files.items()]
    json.dump({"testResults": tr}, open(path, "w"))


def _serial(app, src, walls=(1000, 1100, 1200)):
    for i, w in enumerate(walls, 1):
        d = os.path.join(app, f"serial-{i}")
        os.makedirs(d)
        shutil.copy(src, os.path.join(d, "results.json")) if isinstance(src, str) else _report(
            os.path.join(d, "results.json"), src)
        open(os.path.join(d, "wall_ms"), "w").write(f"{w}\n")


def _engine_wj(app, i, src, files, wall=500):
    """An engine run that went WJ: merged.json, merged-sources.json naming wj, rec/wj/results.json."""
    d = os.path.join(app, f"engine-{i}")
    os.makedirs(os.path.join(d, "rec", "wj"))
    dst = os.path.join(d, "rec", "wj", "results.json")
    shutil.copy(src, dst) if isinstance(src, str) else _report(dst, src)
    json.dump({f: {} for f in files}, open(os.path.join(d, "merged.json"), "w"))
    json.dump({f: "wj" for f in files}, open(os.path.join(d, "merged-sources.json"), "w"))
    open(os.path.join(d, "next.txt"), "w").write("wj\n")
    open(os.path.join(d, "wall_ms"), "w").write(f"{wall}\n")
    return d


def _corners(app):
    return lanes_exam.exam(app, engine_sha="e" * 40, exam_sha="x" * 40)


def test_skip_fixture_fails_the_false_green_corner(tmp_path):
    app = str(tmp_path)
    _serial(app, os.path.join(FX, "serial.json"))
    for i in (1, 2, 3):
        _engine_wj(app, i, os.path.join(FX, "engine.json"), [SKIP])
    c = _corners(app)
    fg = c["corners"]["false_greens"]
    assert fg["testable"] is True and fg["ok"] is False
    assert [e["id"] for e in fg["entries"]] == [f"{SKIP}::refuses a wrong password"]
    assert fg["entries"][0]["engine"] == ["skipped"] * 3
    assert c["corners"]["false_reds"]["ok"] is True
    assert c["corners"]["false_greens"]["engine_sha"] == "e" * 40 and c["corners"]["speed"]["exam_sha"] == "x" * 40


def test_duplicate_names_are_numbered_not_merged(tmp_path):
    app = str(tmp_path)
    wj = os.path.join(FX, "wjout", "rec", "wj", "results.json")
    _serial(app, wj)
    for i in (1, 2, 3):
        _engine_wj(app, i, wj, [DUP])
    res = lanes_exam.read_engine(os.path.join(app, "engine-1"))[0]
    assert res == {f"{DUP}::store > saves": "failed", f"{DUP}::store > other": "failed",
                   f"{DUP}::store > saves#2": "passed"}
    c = _corners(app)
    assert c["compared"] == 3 and c["corners"]["false_reds"]["ok"] and c["corners"]["false_greens"]["ok"]


def test_a_run_with_no_merged_json_counts_with_every_test_absent(tmp_path):
    app = str(tmp_path)
    _serial(app, os.path.join(FX, "serial.json"))
    for i in (1, 2):
        _engine_wj(app, i, os.path.join(FX, "serial.json"), [SKIP])
    shutil.copytree(os.path.join(FX, "wjout"), os.path.join(app, "engine-3"))  # the reviewer's B2 path: no merged.json
    res, how = lanes_exam.read_engine(os.path.join(app, "engine-3"))
    assert res == {} and "no merged.json" in how
    c = _corners(app)
    assert c["engine_runs"][2]["tests"] == 0
    fg, fr = c["corners"]["false_greens"], c["corners"]["false_reds"]
    assert [e["id"] for e in fg["entries"]] == [f"{SKIP}::refuses a wrong password"] and not fg["ok"]
    assert [e["id"] for e in fr["entries"]] == [f"{SKIP}::reads"] and not fr["ok"]
    assert fr["entries"][0]["engine"] == ["passed", "passed", None]


def test_a_stable_green_that_becomes_skipped_fails_the_false_red_corner(tmp_path):
    app = str(tmp_path)
    f = "/w/apps/api/test/a.test.ts"
    _serial(app, {f: [([], "reads", "passed"), ([], "writes", "passed")]})
    for i in (1, 2, 3):
        _engine_wj(app, i, {f: [([], "reads", "skipped" if i == 2 else "passed"), ([], "writes", "passed")]}, [f])
    c = _corners(app)
    fr = c["corners"]["false_reds"]
    assert not fr["ok"] and [e["id"] for e in fr["entries"]] == [f"{f}::reads"]
    assert c["corners"]["false_greens"]["testable"] is False
    assert c["corners"]["false_greens"]["verdict"] == "not testable on this suite (no serial red)"


def test_extra_in_engine_is_a_false_red(tmp_path):
    app = str(tmp_path)
    f = "/w/a.test.ts"
    _serial(app, {f: [([], "reads", "passed")]})
    for i in (1, 2, 3):
        _engine_wj(app, i, {f: [([], "reads", "passed"), ([], "new", "passed")]}, [f])
    fr = _corners(app)["corners"]["false_reds"]
    assert not fr["ok"] and [e["id"] for e in fr["entries"]] == [f"{f}::new"]


def test_lane_sources_are_read_per_file_and_reruns_need_one_file(tmp_path):
    app = str(tmp_path)
    a, b = "/w/apps/api/test/a.test.ts", "/w/apps/api/test/b.test.ts"
    _serial(app, {a: [([], "x", "passed")], b: [([], "y", "passed")]})
    for i in (1, 2, 3):
        d = os.path.join(app, f"engine-{i}")
        # lane 1 ran a (and b as an overlap run, dropped), lane 2 ran b; merge.py keys files after '/apps/api/'
        _report(os.path.join(d, "rec", "1", "results.json"), {a: [([], "x", "passed")], b: [([], "y", "failed")]})
        _report(os.path.join(d, "rec", "2", "results.json"), {b: [([], "y", "failed" if i == 1 else "passed")]})
        json.dump({"test/a.test.ts": {}, "test/b.test.ts": {}}, open(os.path.join(d, "merged.json"), "w"))
        json.dump({"test/a.test.ts": "lane 1", "test/b.test.ts": "lane 2"}, open(os.path.join(d, "merged-sources.json"), "w"))
        open(os.path.join(d, "next.txt"), "w").write("lanes\n")
        open(os.path.join(d, "wall_ms"), "w").write("400\n")
    assert lanes_exam.read_engine(os.path.join(app, "engine-2"))[0] == {f"{a}::x": "passed", f"{b}::y": "passed"}
    # reruns of b: 10 one-file reports where y passes, and one two-file report that does not count
    for k in range(10):
        _report(os.path.join(app, "reruns", "b", str(k), "results.json"), {b: [([], "y", "passed")]})
    _report(os.path.join(app, "reruns", "both", "results.json"), {a: [([], "x", "failed")], b: [([], "y", "failed")]})
    c = _corners(app)
    assert c["reruns"]["files"] == {b: 10} and len(c["reruns"]["not_counted"]) == 1
    fr = c["corners"]["false_reds"]
    assert not fr["ok"] and fr["entries"][0]["id"] == f"{b}::y" and fr["entries"][0]["engine"] == ["failed", "passed", "passed"]
    sp = c["corners"]["speed"]
    # Amendment 1: wall_ms alone is not our wall (no steps.txt, no phases.txt here): UNKNOWN, no ratio
    assert sp["status"].startswith("UNKNOWN") and sp["engine_over_serial"] is None and sp["next"] == ["lanes"] * 3
    assert sp["github"]["value_s"] is None


def test_cli_writes_corners_files(tmp_path):
    app = str(tmp_path)
    _serial(app, os.path.join(FX, "serial.json"))
    for i in (1, 2, 3):
        _engine_wj(app, i, os.path.join(FX, "serial.json"), [SKIP])
    assert lanes_exam.main([app, "--engine-sha", "e" * 40]) == 0
    j = json.load(open(os.path.join(app, "CORNERS.json")))
    assert j["corners"]["false_greens"]["ok"] and j["corners"]["false_reds"]["ok"]
    assert open(os.path.join(app, "CORNERS.md")).readline().startswith("# Corners")


# --- Amendment 1 (new-brain 53d842a): one machine, the whole job's wall, partial jobs -------------------------------

M1 = {"cpus": 4, "cpu_model": "Xeon", "memory": "16087 MiB", "kernel": "6.18.44-fc-v1252", "boot_id": "aaaa-1"}


def _job(app, machines=None, files=None, left_out=None, serial_parts=(100, 20, 1000), engine_parts=(100, 20, 400)):
    """3 serial and 3 engine runs with the amendment's files: machine.json (flat job.machine()), steps.txt,
    wall_ms / phases.txt, files.txt; serial parts = (steps, prep, test ms), engine parts = (steps, prep, total-prep)."""
    f = "/w/apps/api/test/a.test.ts"
    _serial(app, {f: [([], "x", "passed")]}, walls=[serial_parts[2]] * 3)
    for i in (1, 2, 3):
        _engine_wj(app, i, {f: [([], "x", "passed")]}, [f])
    for k, arm in enumerate(["serial"] * 3 + ["engine"] * 3):
        i = k % 3 + 1
        d = os.path.join(app, f"{arm}-{i}")
        st, prep, test = serial_parts if arm == "serial" else engine_parts
        lines = [f"step Set up job {st // 2}", f"step Install {st - st // 2}"]
        if arm == "serial":
            lines.append(f"step prep {prep}")
        else:
            open(os.path.join(d, "phases.txt"), "w").write(f"prep {prep}\nlanes {test}\ntotal {prep + test}\n")
            open(os.path.join(d, "wall_ms"), "w").write(f"{prep + test + 7}\n")  # proto_m.sh's own wall: not used
        open(os.path.join(d, "steps.txt"), "w").write("\n".join(lines) + "\n")
        m = (machines or [M1] * 6)[k]
        if m is not None:
            open(os.path.join(d, "machine.json"), "w").write(json.dumps(m))
        open(os.path.join(d, "files.txt"), "w").write(f"{(files or (5, 5))[0]} {(files or (5, 5))[1]}\n")
    if left_out:
        open(os.path.join(app, "left_out.txt"), "w").write(left_out)
    return _corners(app)["corners"]["speed"]


def test_amend_comparable_on_one_machine(tmp_path):
    sp = _job(str(tmp_path))
    assert sp["status"] == "comparable" and abs(sp["engine_over_serial"] - 520 / 1120) < 1e-9
    assert sp["cpu_ram"] == ["4 CPU Xeon, 16087 MiB"]


def test_amend_another_boot_is_not_comparable_machines(tmp_path):
    sp = _job(str(tmp_path), machines=[M1] * 5 + [{**M1, "boot_id": "bbbb-2"}])
    assert sp["status"] == "NOT COMPARABLE: machines" and sp["engine_over_serial"] is None


def test_amend_missing_machine_json_is_unknown(tmp_path):
    sp = _job(str(tmp_path), machines=[M1] * 5 + [None])
    assert sp["status"].startswith("UNKNOWN") and sp["engine_over_serial"] is None


def test_amend_record_shaped_machine_json_is_unknown(tmp_path):
    # the reviewer's B1: a {"machine": ...} file wrapped again would read as one machine; it counts as not recorded
    sp = _job(str(tmp_path), machines=[{"machine": M1}] * 3 + [{"machine": {**M1, "boot_id": "bbbb-2"}}] * 3)
    assert sp["status"].startswith("UNKNOWN") and sp["engine_over_serial"] is None


def test_amend_wall_is_steps_plus_prep_plus_test_for_both_arms(tmp_path):
    sp = _job(str(tmp_path), serial_parts=(300, 40, 1000), engine_parts=(300, 60, 500))
    s = [r for r in sp["runs"] if r["arm"] == "serial"][0]
    e = [r for r in sp["runs"] if r["arm"] == "engine"][0]
    assert (s["steps_ms"], s["prep_ms"], s["test_ms"], s["wall_ms"]) == (300, 40, 1000, 1340)
    assert (e["steps_ms"], e["prep_ms"], e["test_ms"], e["wall_ms"]) == (300, 60, 500, 860)
    assert s["steps"] == {"Set up job": 150, "Install": 150}
    assert sp["serial_median_ms"] == 1340 and sp["engine_median_ms"] == 860


def test_amend_fewer_files_than_github_is_not_comparable(tmp_path):
    sp = _job(str(tmp_path), files=(3, 41))
    assert sp["status"] == "not comparable: 3 of 41 test files" and sp["engine_over_serial"] is None


def test_amend_left_out_step_that_runs_tests_is_not_comparable(tmp_path):
    sp = _job(str(tmp_path), left_out="Upload coverage no artifact upload\nE2E tests yes needs a browser\n")
    assert sp["status"] == "not comparable: a left-out step runs tests" and sp["engine_over_serial"] is None
    assert sp["left_out"] == [{"step": "Upload coverage", "runs_tests": False, "reason": "artifact upload"},
                              {"step": "E2E tests", "runs_tests": True, "reason": "needs a browser"}]
