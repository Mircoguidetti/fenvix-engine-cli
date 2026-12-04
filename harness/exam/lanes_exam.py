#!/usr/bin/env python3
"""The exam's comparator for lanes runs: the three corners of one app from one set of runs.

Work order new-brain `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261204-lanes-exam-driver.md`, from
`main-eng-review-triangle-coverage-20261204.md` ("E1, patched" and "Patches after round 2"). It is the exam's, under the
exam's manifest; the lanes builder does not write it.

    python3 harness/exam/lanes_exam.py APPDIR --engine-sha <claude/m0-lanes sha> [--out DIR]

APPDIR holds one app's runs of its scan job:
  serial-1..3/       the app's `serial.sh` output: results.json (Vitest/Jest JSON report), wall_ms; and the job's
                     machine.json, steps.txt, files.txt
  engine-1..3/       a `proto_m.sh OUT LANES` output: merged.json, merged-sources.json, rec/<source>/results.json,
                     next.txt, phases.txt; and machine.json, steps.txt, files.txt
  left_out.txt       (in APPDIR or a run dir) the GitHub job's steps not run here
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
  speed           (Amendment 1, new-brain 53d842a) per run our wall = steps.txt (`step <name> <ms>`) + prep (serial:
                  `step prep`; engine: phases.txt prep) + the test step (serial: wall_ms; engine: phases.txt total -
                  prep), MEASURED, each part shown; status comparable (with engine/serial of the medians), "not
                  comparable: n of m test files" (files.txt `n m`, n < m), "not comparable: a left-out step runs
                  tests" (left_out.txt `<step> <yes|no> <reason>`), "NOT COMPARABLE: machines" (machine.json, flat
                  job.machine(), through exam.same_machine unchanged) or UNKNOWN (no machine record, an incomplete
                  wall, no files.txt); never "passed"; CPU and RAM always shown; each engine run's next.txt; the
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
import exam as exam_py  # noqa: E402  (same_machine, unchanged; `exam` is this module's function)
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


def _machine(d: str) -> dict | None:
    """machine.json is exactly job.machine(), flat (Amendment 1). A file without kernel and boot_id (a record-shaped
    {"machine": ...} file included) counts as not recorded."""
    try:
        m = json.load(open(os.path.join(d, "machine.json")))
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) and m.get("kernel") and m.get("boot_id") else None


def _pairs(path: str, prefix: str | None = None) -> list | None:
    """Lines `[prefix] <name> <ms>`: [(name, ms)], or None when the file is missing."""
    try:
        lines = open(path).read().splitlines()
    except OSError:
        return None
    out = []
    for line in lines:
        w = line.split()
        if prefix:
            if not w or w[0] != prefix:
                continue
            w = w[1:]
        if len(w) >= 2:
            try:
                out.append((" ".join(w[:-1]), int(w[-1])))
            except ValueError:
                pass
    return out


def run_wall(d: str, arm: str) -> dict:
    """Our wall of one run (Amendment 1, review Amendment 2 patch 3): steps.txt (`step <name> <ms>`, the job steps
    before the test step) + prep + the test step. Serial: prep is `step prep` in steps.txt, the test step is wall_ms.
    Engine: prep and total from phases.txt, the test step is total - prep (a `step prep` in an engine run's steps.txt
    is not counted: its prep is phases.txt's)."""
    steps = _pairs(os.path.join(d, "steps.txt"), "step")
    missing = [] if steps is not None else ["steps.txt"]
    named = dict(steps or [])
    prep = named.pop("prep", None)
    if arm == "serial":
        test = _wall(d)
        if test is None:
            missing.append("wall_ms")
    else:
        ph = dict(_pairs(os.path.join(d, "phases.txt")) or [])
        prep = ph.get("prep")
        test = ph["total"] - prep if "total" in ph and prep is not None else None
        if test is None:
            missing.append("phases.txt prep/total")
    if prep is None and arm == "serial":
        missing.append("step prep")
    steps_ms = sum(named.values()) if steps is not None else None
    parts = (steps_ms, prep, test)
    try:
        n, m = (int(x) for x in open(os.path.join(d, "files.txt")).read().split()[:2])
        files = [n, m]
    except (OSError, ValueError):
        files = None
    return {"dir": os.path.basename(d.rstrip("/")), "arm": arm, "steps": named, "steps_ms": steps_ms, "prep_ms": prep,
            "test_ms": test, "wall_ms": sum(parts) if None not in parts else None, "missing": missing,
            "files": files, "machine": _machine(d)}


def left_out(app: str, dirs: list) -> list:
    """left_out.txt lines `<step> <runs tests: yes|no> <reason>` (the app dir's and each run's), in order, once."""
    out, seen = [], set()
    for p in [os.path.join(app, "left_out.txt")] + [os.path.join(x, "left_out.txt") for x in dirs]:
        try:
            lines = open(p).read().splitlines()
        except OSError:
            continue
        for line in lines:
            w = line.split()
            i = next((k for k, x in enumerate(w) if x in ("yes", "no")), None)
            if i is None or i == 0:
                item = {"step": line.strip(), "runs_tests": None, "reason": "unreadable line (no yes|no)"}
            else:
                item = {"step": " ".join(w[:i]), "runs_tests": w[i] == "yes", "reason": " ".join(w[i + 1:])}
            key = (item["step"], item["runs_tests"])
            if line.strip() and key not in seen:
                seen.add(key)
                out.append(item)
    return out


def speed_corner(app: str, serial_dirs: list, engine_dirs: list, label: dict) -> dict:
    runs = [run_wall(x, "serial") for x in serial_dirs] + [run_wall(x, "engine") for x in engine_dirs]
    wrapped = {"serial": [{"machine": r["machine"]} for r in runs[:N]], "engine": [{"machine": r["machine"]} for r in runs[N:]]}
    same, machines = exam_py.same_machine(wrapped)
    lo = left_out(app, serial_dirs + engine_dirs)
    ms = rules.median([r["wall_ms"] for r in runs[:N]])
    me = rules.median([r["wall_ms"] for r in runs[N:]])
    short = [r for r in runs if r["files"] and r["files"][0] < r["files"][1]]
    if same is False:
        status = "NOT COMPARABLE: machines"
    elif same is None:
        status = f"UNKNOWN: machine not recorded ({machines})"
    elif any(r["wall_ms"] is None for r in runs):
        status = "UNKNOWN: wall incomplete (" + "; ".join(f"{r['dir']}: no {', '.join(r['missing'])}" for r in runs
                                                         if r["wall_ms"] is None) + ")"
    elif any(r["files"] is None for r in runs):
        status = "UNKNOWN: no files.txt in " + ", ".join(r["dir"] for r in runs if r["files"] is None)
    elif short:
        status = f"not comparable: {short[0]['files'][0]} of {short[0]['files'][1]} test files"
    elif any(x["runs_tests"] for x in lo):
        status = "not comparable: a left-out step runs tests"
    elif any(x["runs_tests"] is None for x in lo):
        status = "UNKNOWN: a left_out.txt line does not say whether the step runs tests"
    else:
        status = "comparable"
    cpu_ram = sorted({f"{m['cpus']} CPU {m['cpu_model']}, {m['memory']}" for m in (r["machine"] for r in runs) if m})
    return {**label, "label": "MEASURED", "status": status,
            "engine_over_serial": (me / ms) if status == "comparable" and ms else None,
            "serial_median_ms": ms, "engine_median_ms": me, "runs": runs, "machines": machines,
            "cpu_ram": cpu_ram or ["UNKNOWN (no machine.json)"], "left_out": lo,
            "next": [_next(x) if os.path.isdir(x) else None for x in engine_dirs],
            "github": {"value_s": None, "label": "UNKNOWN", "source": None,
                       "note": "the same job's time on GitHub (with GitHub-only steps such as Initialize containers), "
                               "filled by the coordinator (DECLARED with its source, or UNKNOWN); never the scan's "
                               "computed ceiling"}}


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
    corners = {
        "false_greens": {**label, "testable": testable, "ok": testable and not fg if testable else None,
                         "verdict": ("not testable on this suite (no serial red)" if not testable else
                                     ("0 false greens" if not fg else f"{len(fg)} false green(s)")),
                         "serial_red_tests": len(serial_red), "entries": fg},
        "false_reds": {**label, "ok": not fr, "verdict": "0 false reds" if not fr else f"{len(fr)} false red(s)",
                       "entries": fr},
        "speed": speed_corner(app, serial_dirs, engine_dirs, label),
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
             f"| Speed | {sp['status']} | our walls (MEASURED): serial median {sp['serial_median_ms']} ms, engine median "
             f"{sp['engine_median_ms']} ms, engine/serial {ratio}; GitHub: {sp['github']['label']} (coordinator) |", "",
             f"- Machine (CPU, RAM): {'; '.join(sp['cpu_ram'])}; runs: {sp['machines']}",
             f"- Tests compared (same result in the 3 serial runs): {c['compared']}",
             f"- Tests per run: serial {[r['tests'] for r in c['serial_runs']]}, engine "
             f"{[r['tests'] for r in c['engine_runs']]}; engine next.txt {sp['next']}"]
    lines += [f"  - {r['dir']}: {r['read']}" for r in c["engine_runs"]]
    lines += [f"- Reruns (one-file reports): {c['reruns']['files'] or 'none'}; not counted: "
              f"{len(c['reruns']['not_counted'])}",
              f"- Unstable (changed in the reruns, not counted): {len(c['unstable'])}; variable in serial: "
              f"{len(c['serial_variable'])}", "",
              "## Wall per run (ms, MEASURED): job steps + prep + test step", "",
              "| Run | Steps | Prep | Test step | Wall | Files (n of m) | Missing |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {r['dir']} | {r['steps_ms']} | {r['prep_ms']} | {r['test_ms']} | {r['wall_ms']} | "
              f"{'-' if not r['files'] else '%d of %d' % tuple(r['files'])} | {', '.join(r['missing']) or '-'} |"
              for r in sp["runs"]]
    lines += ["", "Steps: " + "; ".join(f"{r['dir']}: {r['steps']}" for r in sp["runs"][:1]) + " (first run)",
              "", "Left out: " + ("none" if not sp["left_out"] else "; ".join(
                  f"{x['step']} (runs tests: {x['runs_tests']}; {x['reason']})" for x in sp["left_out"])), ""]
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
