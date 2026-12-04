#!/usr/bin/env python3
"""The exam machine (block E): serial against an engine, test by test, plus time against GitHub.

    python3 harness/exam/exam.py run --suite <name> --engine '<command template>' --out <dir> [--resume]
    python3 harness/exam/exam.py qualify --suite <name> --out <dir>   (serial run 1 only: sets up and passes?)
    python3 harness/exam/exam.py render --out <dir>          (RESULT.md/result.json again from the saved runs)

Work order: new-brain `gstack/projects/Mircoguidetti-new-brain/specs/20261203-exam-machine.md`; BUILD.md step 4.

The suite spec is ``harness/exam/suites/<name>.json``. Each of the 3 serial and 3 engine runs is the whole job from
a clean checkout (fresh clone, fresh service containers = fresh database, cold package caches, empty engine cache):
checkout, setup (services), install, database preparation, test step. Only the test step differs between the arms.

Engine template placeholders (Python str.format), filled per run:
  {serial}       the suite's serial command, complete (its runner report goes to {report})
  {serial_args}  the serial command's arguments after the runner binary
  {runner}       vitest | jest | node-test (suite spec ``runner``)
  {checkout}     the clean checkout (absolute)        {workdir}  the suite's test directory (absolute)
  {report}       where the runner's own report must be written (absolute)
  {out}          an empty directory for the engine's own files (fenvix-run: outcomes.json, summary.json)
Examples:  --engine '{serial}'   (the self-test)
           --engine 'fenvix-run node --project {workdir} --runner {runner} --out {out} -- {serial_args}'
Per-test results of a run: the engine's own ``{out}/outcomes.json`` (fenvix-run format) when it wrote one (its reruns
of single tests overwrite the runner report), otherwise the runner's report at {report}. Neither: every test of that
run is missing.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import github  # noqa: E402
import job  # noqa: E402
import reports  # noqa: E402
import rules  # noqa: E402

N_SERIAL, N_ENGINE, N_RERUN = 3, 3, 10
PHASES = ("checkout", "setup", "install", "db_prepare", "test")


def load_suite(name: str) -> dict:
    p = name if name.endswith(".json") else os.path.join(HERE, "suites", f"{name}.json")
    spec = json.load(open(p))
    spec["_path"] = os.path.relpath(p, os.path.dirname(os.path.dirname(HERE)))
    return spec


def serial_cmd(spec: dict, report: str) -> tuple[str, str]:
    args = spec["serial"]["args"].replace("{report}", shlex.quote(report))
    return f"{spec['serial']['bin']} {args}", args


def one_file_cmd(spec: dict, report: str, file: str) -> str:
    t = spec["serial"].get("one_file", "{serial} {file}")
    full, args = serial_cmd(spec, report)
    return t.replace("{serial}", full).replace("{serial_args}", args).replace("{file}", shlex.quote(file)) \
        .replace("{report}", shlex.quote(report))


def engine_cmd(template: str, spec: dict, run_dir: str, report: str) -> str:
    full, args = serial_cmd(spec, report)
    checkout = os.path.join(run_dir, "src")
    return template.format(serial=full, serial_args=args, runner=spec.get("runner", ""), checkout=checkout,
                           workdir=os.path.join(checkout, spec.get("workdir", "")), report=report,
                           out=os.path.join(run_dir, "engine-out"))


def results_of(spec: dict, rec: dict) -> tuple[dict | None, str]:
    """Per-test results of a run and where they came from."""
    base = os.path.join(rec["run_dir"], "src", spec.get("workdir", ""))
    # an engine's own final record comes first: fenvix-run's reruns of single tests (flaky check) pass the same
    # reporter arguments and overwrite the runner report with the last rerun's few tests (rekey engine-1: 35 of 2256)
    oc = os.path.join(rec["run_dir"], "engine-out", "outcomes.json")
    if os.path.exists(oc):
        return reports.read("fenvix", oc, base), "engine outcomes.json (fenvix)"
    rep = rec["report"]
    if os.path.exists(rep) and os.path.getsize(rep):
        try:
            return reports.read(spec["report_format"], rep, base), f"runner report ({spec['report_format']})"
        except Exception as e:  # noqa: BLE001 - a broken report is recorded, not fatal
            rec.setdefault("notes", []).append(f"unreadable report {rep}: {e!r}")
    return None, "none"


def engine_summary(run_dir: str) -> dict | None:
    p = os.path.join(run_dir, "engine-out", "summary.json")
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return None


def do_run(spec, run_dir, cmd, report, resume, keep=False):
    rp = os.path.join(run_dir, "record.json")
    if resume and os.path.exists(rp):
        rec = json.load(open(rp))
        if rec.get("failed_at") is None and (not keep or os.path.isdir(rec["checkout"])):
            print(f"[exam] reuse {run_dir}", file=sys.stderr)
            return rec
    print(f"[exam] {run_dir}: {cmd[:160]}", file=sys.stderr)
    if os.path.exists(report):
        os.unlink(report)
    # the report lives next to the run dir, not in the checkout, so it survives the checkout's removal
    rec = job.run_job(spec, run_dir, cmd, keep_checkout=keep)
    rec["report"] = report
    json.dump(rec, open(rp, "w"), indent=1)
    return rec


def run(a) -> int:
    spec = load_suite(a.suite)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    sdir = os.path.abspath(a.serial_from) if a.serial_from else out
    json.dump({"suite": spec["_path"], "engine": a.engine, "engine_commit": engine_commit(), "serial_dir": sdir,
               "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "argv": sys.argv},
              open(os.path.join(out, "invocation.json"), "w"), indent=1)
    ext = "json" if spec["report_format"] == "jest-json" else "xml"
    serial, engine = [], []
    for i in range(1, N_SERIAL + 1):
        d = os.path.join(sdir, "runs", f"serial-{i}")
        rep = os.path.join(sdir, "runs", f"serial-{i}.report.{ext}")
        cmd, _ = serial_cmd(spec, rep)
        # --serial-from: the serial reference of another exam of the same suite is reused as it is
        serial.append(do_run(spec, d, cmd, rep, a.resume or bool(a.serial_from), keep=(i == N_SERIAL)))
    for i in range(1, N_ENGINE + 1):
        d = os.path.join(out, "runs", f"engine-{i}")
        rep = os.path.join(out, "runs", f"engine-{i}.report.{ext}")
        engine.append(do_run(spec, d, engine_cmd(a.engine, spec, d, rep), rep, a.resume))
    # the 10-run check, on the kept checkout of the last serial run
    sres = [results_of(spec, r)[0] or {} for r in serial]
    eres = [results_of(spec, r)[0] or {} for r in engine]
    eres = reports.align(eres, set().union(*sres))
    cand = rules.candidates(sres, eres)
    files = sorted({rules.file_of(t) for t in cand["outcome"]})
    keep = serial[-1]
    reruns = {}
    for f in files:
        reruns[f] = []
        for k in range(1, N_RERUN + 1):
            d = os.path.join(sdir, "reruns", f.replace("/", "__"), str(k))
            rep = os.path.join(d + f".report.{ext}")
            rp = os.path.join(d, "record.json")
            if a.resume and os.path.exists(rp) and os.path.exists(rep):
                rec = json.load(open(rp))
            else:
                if not os.path.isdir(keep["checkout"]):
                    print("[exam] the kept serial checkout is gone: rerun serial-3 (drop --resume)", file=sys.stderr)
                    return 2
                rec = job.rerun_file(spec, keep["checkout"], d, one_file_cmd(spec, rep, f), keep["run_dir"])
                rec["report"] = rep
                json.dump(rec, open(rp, "w"), indent=1)
            base = os.path.join(keep["checkout"], spec.get("workdir", ""))
            reruns[f].append(reports.read(spec["report_format"], rep, base) if os.path.exists(rep) else {})
    json.dump({"files": files, "reruns": reruns}, open(os.path.join(out, "reruns.json"), "w"), indent=1)
    if not a.keep_checkout and not a.serial_from and os.path.isdir(keep["checkout"]):
        shutil.rmtree(keep["checkout"], ignore_errors=True)
    gh = github.declared(spec)
    json.dump(gh, open(os.path.join(out, "github.json"), "w"), indent=1)
    return render(out, spec)


def qualify(a) -> int:
    """Serial run 1 alone, in the layout `run --resume` reuses: does the suite set up and pass serially? (work order,
    "The suites": take the first 3 that set up and pass serially). Pass = every phase ran and the test step exited 0."""
    spec = load_suite(a.suite)
    out = os.path.abspath(a.out)
    ext = "json" if spec["report_format"] == "jest-json" else "xml"
    d = os.path.join(out, "runs", "serial-1")
    rep = os.path.join(out, "runs", f"serial-1.report.{ext}")
    rec = do_run(spec, d, serial_cmd(spec, rep)[0], rep, True)
    res, src = results_of(spec, rec)
    ok = rec.get("failed_at") is None and rec.get("test_exit") == 0
    counts = {o: sum(1 for v in (res or {}).values() if v == o) for o in rules.OUTCOMES}
    line = (f"qualify {spec['name']}: {'PASS' if ok else 'FAIL'}; failed_at {rec.get('failed_at')}; test exit "
            f"{rec.get('test_exit')}; tests {counts} ({src}); wall {rec['wall']:.1f} s; log {d}/job.log")
    open(os.path.join(out, "QUALIFY.txt"), "w").write(line + "\n")
    print(line)
    return 0 if ok else 1


def engine_commit() -> str:
    try:
        return subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def fmt(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def same_machine(runs: dict) -> tuple[bool | None, str]:
    """Did every serial and engine run record the same machine (kernel and boot id)? None when a run recorded none
    (records written before 2026-12-04: the self-test of backenly reused serial runs from before a container restart
    that moved the session to another kernel, and the walls were compared across machines)."""
    seen, unknown = {}, []
    for k, v in runs.items():
        for i, r in enumerate(v, 1):
            m = r.get("machine")
            if not m:
                unknown.append(f"{k}-{i}")
                continue
            seen.setdefault(f"{m.get('kernel')} boot {str(m.get('boot_id'))[:8]}", []).append(f"{k}-{i}")
    text = "; ".join(f"{key}: {', '.join(v)}" for key, v in seen.items())
    if unknown:
        text = (text + "; " if text else "") + "not recorded: " + ", ".join(unknown)
    if len(seen) > 1:
        return False, text
    return (None if unknown else True), text


def render(out: str, spec: dict | None = None) -> int:
    inv = json.load(open(os.path.join(out, "invocation.json")))
    spec = spec or load_suite(os.path.join(os.path.dirname(os.path.dirname(HERE)), inv["suite"]))
    sdir = inv.get("serial_dir", out)
    runs = {k: [json.load(open(os.path.join(d, "runs", f"{k}-{i}", "record.json"))) for i in range(1, 4)]
            for k, d in (("serial", sdir), ("engine", out))}
    res = {k: [results_of(spec, r) for r in v] for k, v in runs.items()}
    rr = json.load(open(os.path.join(out, "reruns.json")))
    gh = json.load(open(os.path.join(out, "github.json")))
    sres = [r[0] or {} for r in res["serial"]]
    cand = rules.candidates(sres, reports.align([r[0] or {} for r in res["engine"]], set().union(*sres)))
    d = rules.differences(cand, rr["reruns"])
    m = job.machine()
    walls = {k: [r["wall"] if r.get("failed_at") is None else None for r in v] for k, v in runs.items()}
    med = {k: rules.median(v) for k, v in walls.items()}
    # the run whose wall is the engine median gives the phase split
    eng_ok = [r for r in runs["engine"] if r.get("failed_at") is None]
    mid = sorted(eng_ok, key=lambda r: r["wall"])[len(eng_ok) // 2] if eng_ok else None
    phases = {p: (mid["phases"].get(p) if mid else None) for p in PHASES}
    ratio = rules.ratio(gh.get("median_s"), med["engine"])
    ratio_serial = rules.ratio(gh.get("median_s"), med["serial"])
    fit = rules.fit(gh.get("median_s"), {p: v or 0.0 for p, v in phases.items()}) if mid else None
    summaries = [engine_summary(r["run_dir"]) for r in runs["engine"]]
    unproven = [s.get("not_proven") if s else None for s in summaries]
    machine_s = f"{m['cpus']} CPU, {m['cpu_model']}, {m['memory']}, boot {m['boot_id'][:8]}"
    meas = f"MEASURED (this container: {machine_s})"
    same, run_machines = same_machine(runs)
    speed_note = ("" if same else " — NOT COMPARABLE: the arms did not all run on one machine (" + run_machines + ")"
                  if same is False else " — UNKNOWN whether the arms ran on one machine (" + run_machines + ")")
    result = {
        "suite": spec["name"], "suite_spec": spec["_path"], "app": f"{spec['repo']}@{spec['sha']}",
        "engine": inv["engine"], "engine_commit": inv["engine_commit"], "machine": m,
        "ci_job": {"workflow": spec["workflow"], "job": spec["job"]},
        "serial_command": serial_cmd(spec, "REPORT")[0].replace("REPORT", "{report}"),
        "results_source": {k: [r[1] for r in v] for k, v in res.items()},
        "tests_compared": cand["compared"],
        "tests_per_run": {k: [len(r[0]) if r[0] is not None else None for r in v] for k, v in res.items()},
        "differences": d["differences"], "unstable": d["unstable"], "missing": d["missing"],
        "serial_variable": cand["serial_variable"], "difference_count": d["count"],
        "files_unproven": unproven, "wj": "not reported by this engine",
        "walls": walls, "wall_median": med, "test_exit": {k: [r.get("test_exit") for r in v] for k, v in runs.items()},
        "failed_at": {k: [r.get("failed_at") for r in v] for k, v in runs.items()},
        "github": gh, "ratio": ratio, "ratio_serial_arm": ratio_serial,
        "engine_over_serial_wall": (med["engine"] / med["serial"]) if med["engine"] and med["serial"] else None,
        "same_machine": same, "run_machines": run_machines,
        "phases_engine_median_run": phases, "fit": fit,
    }
    json.dump(result, open(os.path.join(out, "result.json"), "w"), indent=1)
    L = [f"# Exam result: {spec['name']}", "",
         f"- **Suite:** `{spec['repo']}` at `{spec['sha']}`; CI job `{spec['job']}` of `{spec['workflow']}`; "
         f"spec `{spec['_path']}`",
         f"- **Engine:** `{inv['engine']}`; harness/engine commit `{inv['engine_commit'][:12]}`",
         f"- **Machine:** {machine_s} (MEASURED: /proc/cpuinfo, /proc/meminfo, os.cpu_count)",
         f"- **Serial command:** `{result['serial_command']}` (runner `{spec['runner']}`, report `{spec['report_format']}`)",
         f"- **Per-test source:** serial {result['results_source']['serial']}; engine {result['results_source']['engine']}",
         f"- **Tests per run:** serial {result['tests_per_run']['serial']}, engine {result['tests_per_run']['engine']} "
         f"— {meas}",
         f"- **Tests compared (same result in the 3 serial runs):** {cand['compared']} — {meas}",
         f"- **Differences:** {d['count']} = outcome {len(d['differences'])} + missing {len(d['missing'])} — {meas}",
         f"- **Unstable (changed in {N_RERUN} extra serial runs of the file, not counted):** {len(d['unstable'])} — {meas}",
         f"- **Variable in serial already (not counted):** {len(cand['serial_variable'])} — {meas}",
         f"- **Unproven (the engine summary's `not_proven`, a count of tests, per engine run; files unproven are not "
         f"reported by this engine):** {unproven}; **WJ:** not reported by this engine",
         f"- **Test step exits:** serial {result['test_exit']['serial']}, engine {result['test_exit']['engine']}; "
         f"failed phase: serial {result['failed_at']['serial']}, engine {result['failed_at']['engine']}",
         "", "## Time", "",
         f"- **Serial walls (whole job, s):** {[fmt(x) for x in walls['serial']]}, median {fmt(med['serial'])} — {meas}",
         f"- **Engine walls (whole job, s):** {[fmt(x) for x in walls['engine']]}, median {fmt(med['engine'])} — {meas}",
         f"- **Run machines (recorded at run time):** {run_machines}",
         f"- **Engine / serial wall:** {fmt(result['engine_over_serial_wall'], 3)} — {meas}{speed_note}",
         f"- **GitHub median:** {fmt(gh.get('median_s'))} s — {gh['label']}"
         + (f"; {gh['reason']}" if gh.get("reason") else ""),
         f"- **Ratio (GitHub median / our engine wall):** {fmt(ratio, 3) if ratio is not None else 'UNKNOWN'}"
         f"{'' if ratio is not None else ' (no GitHub data, no fallback)'}; serial arm "
         f"{fmt(ratio_serial, 3) if ratio_serial is not None else 'UNKNOWN'}",
         "- **Phase split (engine median run, s):** " + " | ".join(f"{p} {fmt(phases[p])}" for p in PHASES) + f" — {meas}",
         f"- **Fit (3x reachable if the test step cost 0):** "
         + ("UNKNOWN (no engine run completed)" if not fit else
            f"{'IN FIT' if fit['in_fit'] else 'OUT OF FIT' if fit['in_fit'] is False else 'UNKNOWN'}; {fit['arithmetic']}"
            + (f"; held by `{fit['holder']}`" if fit["in_fit"] is False else
               f"; largest non-test phase `{fit['holder']}`" if fit.get("holder") and fit["in_fit"] is None else "")),
         ]
    if gh.get("runs"):
        L += ["", "GitHub runs used: " + ", ".join(f"[{r['seconds']:.0f}s]({r['run']})" for r in gh["runs"])]
    for title, items in (("Differences", d["differences"]), ("Missing", d["missing"]), ("Unstable", d["unstable"]),
                         ("Variable in serial", cand["serial_variable"])):
        L += ["", f"## {title} ({len(items)})", ""]
        L += [f"- `{t}`: {json.dumps(v)}" for t, v in list(items.items())[:200]] or ["none"]
        if len(items) > 200:
            L.append(f"- ... {len(items) - 200} more in result.json")
    open(os.path.join(out, "RESULT.md"), "w").write("\n".join(L) + "\n")
    print(os.path.join(out, "RESULT.md"))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="exam.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--suite", required=True)
    r.add_argument("--engine", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--resume", action="store_true", help="reuse completed runs found in --out")
    r.add_argument("--keep-checkout", action="store_true", help="keep serial-3's checkout after the exam")
    r.add_argument("--serial-from", help="reuse the serial runs (and their kept checkout) of an exam in this dir")
    q = sub.add_parser("qualify")
    q.add_argument("--suite", required=True)
    q.add_argument("--out", required=True)
    g = sub.add_parser("render")
    g.add_argument("--out", required=True)
    a = p.parse_args(argv)
    if a.cmd == "run":
        return run(a)
    if a.cmd == "qualify":
        return qualify(a)
    return render(os.path.abspath(a.out))


if __name__ == "__main__":
    sys.exit(main())
