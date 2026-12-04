#!/usr/bin/env python3
"""The exam's comparator for lanes runs: the three corners of one app from one set of runs.

Work order new-brain `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261204-lanes-exam-driver.md`, from
`main-eng-review-triangle-coverage-20261204.md` ("E1, patched" and "Patches after round 2"). It is the exam's, under the
exam's manifest; the lanes builder does not write it.

    python3 harness/exam/lanes_exam.py APPDIR --engine-sha <claude/m0-lanes sha> [--out DIR]

APPDIR holds one app's runs of its scan job:
  serial-1..3/       the app's `serial.sh` output: results.json (Vitest/Jest JSON report), wall_ms
  engine-1..3/       a `proto_m.sh OUT LANES` output: merged.json, merged-sources.json, rec/<source>/results.json,
                     next.txt, wall_ms
  reruns/**/results.json   the extra serial runs of each candidate file alone (10 per file); a report counts only if
                     it holds exactly one file

Reading (both arms with `reports.read('jest-json')`, unchanged): the serial arm from results.json; the engine arm per
file, from rec/<source>/results.json of the source merged-sources.json names for that file (`lane L` -> rec/L,
`psr` -> rec/psr, `wj` -> rec/wj), or rec/wj/results.json for every file when the run went WJ (next.txt `wj`; no
next.txt is `wj`, review patch 2). An engine run with no merged.json is a run in which every test is absent, and it
counts.

Compare: `rules.candidates` and `rules.differences`, unchanged. Corners (review patch 1):
  0 false greens  fails on any entry of differences or missing whose serial outcome is `failed`; "not testable on this
                  suite (no serial red)" when no test is `failed` in all 3 serial runs
  0 false reds    fails on every other entry (extra_in_engine and any change to or from `skipped` included)
  speed           median serial wall, median engine wall, engine/serial, each engine run's next.txt (MEASURED); the
                  GitHub time of the same job is a field for the coordinator (DECLARED with its source, or UNKNOWN)
Every corner carries the engine sha and the exam sha. Writes CORNERS.json and CORNERS.md (in --out, default APPDIR).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reports  # noqa: E402
import rules  # noqa: E402

N = 3


def _read(path: str) -> dict | None:
    try:
        return reports.read("jest-json", path)
    except (OSError, ValueError):
        return None


def _wall(d: str) -> int | None:
    try:
        return int(open(os.path.join(d, "wall_ms")).read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def _next(d: str) -> str:
    try:
        w = open(os.path.join(d, "next.txt")).read().split()
        return w[0] if w else "wj"
    except OSError:
        return "wj"


def _same_file(report_file: str, key: str) -> bool:
    # merge.py keys a file by its path after '/apps/api/' (or the whole path); the reports name it absolutely
    return report_file == key or report_file.endswith("/" + key.lstrip("/"))


def read_engine(d: str) -> tuple[dict, str]:
    """Per-test results of one engine run and how they were read."""
    if not os.path.exists(os.path.join(d, "merged.json")):
        return {}, "no merged.json: every test absent"
    nxt = _next(d)
    if nxt == "wj":
        res = _read(os.path.join(d, "rec", "wj", "results.json"))
        return (res or {}), f"next {nxt}: rec/wj/results.json" + ("" if res is not None else " (unreadable: every test absent)")
    try:
        sources = json.load(open(os.path.join(d, "merged-sources.json")))
    except (OSError, ValueError):
        return {}, f"next {nxt}: no merged-sources.json: every test absent"
    cache: dict = {}
    res: dict = {}
    used = set()
    for key, src in sorted(sources.items()):
        sub = src.split(None, 1)[1] if src.startswith("lane ") else src
        used.add(sub)
        if sub not in cache:
            cache[sub] = _read(os.path.join(d, "rec", sub, "results.json")) or {}
        for t, o in cache[sub].items():
            if _same_file(rules.file_of(t), key):
                res[t] = o
    return res, f"next {nxt}: per file from rec/{{{','.join(sorted(used))}}}/results.json (merged-sources.json)"


def read_reruns(app: str) -> tuple[dict, list]:
    by_file: dict = {}
    not_counted = []
    for p in sorted(glob.glob(os.path.join(app, "reruns", "**", "results.json"), recursive=True)):
        res = _read(p)
        files = {rules.file_of(t) for t in (res or {})}
        if res is None or len(files) != 1:
            not_counted.append({"report": os.path.relpath(p, app), "files": len(files) if res is not None else None})
            continue
        by_file.setdefault(files.pop(), []).append(res)
    return by_file, not_counted


def exam_head() -> str:
    try:
        sha = subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", HERE, "status", "--porcelain", "--", "."], capture_output=True,
                               text=True).stdout.strip()
        return (sha or "UNKNOWN") + (" (+ uncommitted changes in harness/exam)" if dirty else "")
    except OSError:
        return "UNKNOWN"


def exam(app: str, engine_sha: str, exam_sha: str | None = None) -> dict:
    exam_sha = exam_sha or exam_head()
    serial_dirs = [os.path.join(app, f"serial-{i}") for i in range(1, N + 1)]
    engine_dirs = [os.path.join(app, f"engine-{i}") for i in range(1, N + 1)]
    serial = [_read(os.path.join(d, "results.json")) or {} for d in serial_dirs]
    engine, how = zip(*[read_engine(d) for d in engine_dirs])
    engine = list(engine)
    reruns, not_counted = read_reruns(app)
    cand = rules.candidates(serial, engine)
    d = rules.differences(cand, reruns)
    stable, _ = rules.serial_reference(serial)
    serial_red = sorted(t for t, o in stable.items() if o == "failed")

    entries = [{"id": t, "kind": "outcome", **v} for t, v in d["differences"].items()]
    entries += [{"id": t, "kind": "missing", **v} for t, v in d["missing"].items()]
    entries.sort(key=lambda e: e["id"])
    fg = [e for e in entries if e.get("serial") == "failed"]
    fr = [e for e in entries if e.get("serial") != "failed"]
    label = {"engine_sha": engine_sha, "exam_sha": exam_sha}
    testable = bool(serial_red)
    walls = {"serial": [_wall(x) for x in serial_dirs], "engine": [_wall(x) for x in engine_dirs]}
    ms, me = rules.median(walls["serial"]), rules.median(walls["engine"])
    corners = {
        "false_greens": {**label, "testable": testable, "ok": testable and not fg if testable else None,
                         "verdict": ("not testable on this suite (no serial red)" if not testable else
                                     ("0 false greens" if not fg else f"{len(fg)} false green(s)")),
                         "serial_red_tests": len(serial_red), "entries": fg},
        "false_reds": {**label, "ok": not fr, "verdict": "0 false reds" if not fr else f"{len(fr)} false red(s)",
                       "entries": fr},
        "speed": {**label, "label": "MEASURED", "serial_wall_ms": walls["serial"], "engine_wall_ms": walls["engine"],
                  "serial_median_ms": ms, "engine_median_ms": me,
                  "engine_over_serial": (me / ms) if ms and me is not None else None,
                  "next": [_next(x) if os.path.isdir(x) else None for x in engine_dirs],
                  "github": {"value_s": None, "label": "UNKNOWN", "source": None,
                             "note": "the same job's time on GitHub, filled by the coordinator (DECLARED with its "
                                     "source, or UNKNOWN); never the scan's computed ceiling"}},
    }
    if not testable:
        corners["false_greens"]["ok"] = None
    return {
        "app_dir": os.path.abspath(app), **label,
        "serial_runs": [{"dir": os.path.relpath(x, app), "tests": len(r)} for x, r in zip(serial_dirs, serial)],
        "engine_runs": [{"dir": os.path.relpath(x, app), "tests": len(r), "read": h}
                        for x, r, h in zip(engine_dirs, engine, how)],
        "compared": cand["compared"], "serial_variable": cand["serial_variable"], "unstable": d["unstable"],
        "reruns": {"files": {f: len(v) for f, v in sorted(reruns.items())}, "not_counted": not_counted},
        "corners": corners,
    }


def _ok(v) -> str:
    return "n/a" if v is None else ("PASS" if v else "FAIL")


def render_md(c: dict) -> str:
    k = c["corners"]
    sp = k["speed"]
    ratio = "-" if sp["engine_over_serial"] is None else "%.3f" % sp["engine_over_serial"]
    lines = [f"# Corners: {c['app_dir']}", "",
             f"Engine `{c['engine_sha']}` (claude/m0-lanes); exam `{c['exam_sha']}` (harness/exam/lanes_exam.py).", "",
             "| Corner | Result | Verdict |", "|---|---|---|",
             f"| 0 false greens | {_ok(k['false_greens']['ok'])} | {k['false_greens']['verdict']} "
             f"(tests red in all 3 serial runs: {k['false_greens']['serial_red_tests']}) |",
             f"| 0 false reds | {_ok(k['false_reds']['ok'])} | {k['false_reds']['verdict']} |",
             f"| Speed | MEASURED | serial median {sp['serial_median_ms']} ms, engine median {sp['engine_median_ms']} ms, "
             f"engine/serial {ratio}; "
             f"next {sp['next']}; GitHub: {sp['github']['label']} |", "",
             f"- Tests compared (same result in the 3 serial runs): {c['compared']}",
             f"- Serial runs: {[r['tests'] for r in c['serial_runs']]} tests; walls {sp['serial_wall_ms']} ms",
             f"- Engine runs: {[r['tests'] for r in c['engine_runs']]} tests; walls {sp['engine_wall_ms']} ms"]
    lines += [f"  - {r['dir']}: {r['read']}" for r in c["engine_runs"]]
    lines += [f"- Reruns (one-file reports): {c['reruns']['files'] or 'none'}; not counted: "
              f"{len(c['reruns']['not_counted'])}",
              f"- Unstable (changed in the reruns, not counted): {len(c['unstable'])}; variable in serial: "
              f"{len(c['serial_variable'])}", ""]
    for name, key in (("False greens", "false_greens"), ("False reds", "false_reds")):
        lines += [f"## {name} ({len(k[key]['entries'])})", ""]
        lines += [f"- `{e['id']}` ({e['kind']}): serial {e.get('serial')}, engine {e.get('engine')}"
                  + (f", reruns {e['reruns']}" if e.get("reruns") else "") for e in k[key]["entries"]] or ["none"]
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("app_dir")
    p.add_argument("--engine-sha", required=True, help="the claude/m0-lanes sha the engine runs used")
    p.add_argument("--out", help="where CORNERS.json/CORNERS.md go (default: app_dir)")
    a = p.parse_args(argv)
    c = exam(a.app_dir, a.engine_sha)
    out = a.out or a.app_dir
    os.makedirs(out, exist_ok=True)
    json.dump(c, open(os.path.join(out, "CORNERS.json"), "w"), indent=1)
    md = render_md(c)
    open(os.path.join(out, "CORNERS.md"), "w").write(md + "\n")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
