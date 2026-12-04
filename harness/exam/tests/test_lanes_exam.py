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
    assert sp["serial_median_ms"] == 1100 and sp["engine_median_ms"] == 400 and sp["next"] == ["lanes"] * 3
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
