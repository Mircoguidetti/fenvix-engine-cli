#!/usr/bin/env python3
"""Build the per-app table of REPORT.md from the run files (harness/light_measure/runs/<app>/<kind>-<k>.json).

Refuses (exit 1) an app whose run files come from more than one boot (cpu_model, host, boot_id), or whose pytest
run files disagree on the pytest version. Pure reading: no run is started here.

Inputs per app: apps/<app>/job.json, apps/<app>/target.json (the coordinator's Target 20 row for the app),
runs/<app>/*.json, runs/<app>/STATUS.json (failure reason, written by measure.py when an app fails).
Output: REPORT.md, the text between the table markers is replaced and line 1 is rewritten; every other section
of REPORT.md is kept as written.

Usage: table.py [--check]   (--check: only verify boots and versions, write nothing)
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formulas as F  # noqa: E402

M = F.med
START, END = "<!-- table:start -->", "<!-- table:end -->"


class Refused(Exception):
    pass


def load_runs(app_dir):
    runs = []
    for p in sorted(glob.glob(os.path.join(app_dir, "*.json"))):
        if os.path.basename(p) in ("STATUS.json",):
            continue
        with open(p) as f:
            runs.append(json.load(f))
    return runs


def check_runs(app, runs):
    """Raise Refused on a mixed boot or a pytest-version mismatch within one app."""
    boots = {(r["machine"].get("cpu_model"), r["machine"].get("host"), r["machine"].get("boot_id")) for r in runs}
    if len(boots) > 1:
        raise Refused(f"{app}: run files from {len(boots)} boots: {sorted(map(str, boots))}")
    pv = {r.get("pytest_version") for r in runs if r.get("pytest_version")}
    if len(pv) > 1:
        raise Refused(f"{app}: run files disagree on pytest_version: {sorted(pv)}")


def of(runs, kind):
    return sorted([r for r in runs if r["kind"] == kind], key=lambda r: r["k"])


def p345(r):
    return r.get("test_wall_s")


def fmt(x, nd=2):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def flab(v, nd=3):
    """A labelled value as text."""
    if v is None:
        return "UNKNOWN"
    if v["value"] is None:
        return f"UNKNOWN ({v['why']})"
    return f"{v['value']:.{nd}f} {v['label']}" + (f" [{v['why']}]" if v.get("why") else "")


def summarize(app, runs, job, target, status):
    """Everything the report needs for one app (dict)."""
    s = {"app": app, "job": job, "target": target, "status": status}
    serial = of(runs, "serial")
    s["n_serial"] = len(serial)
    if serial:
        m0 = serial[0]["machine"]
        s["machine"] = m0
        s["runner_version"] = serial[0].get("runner_version")
        s["commit"] = serial[0].get("commit")
        ph = lambda key: M([r["phases"].get(key) for r in serial])  # noqa: E731
        p3 = lambda key: M([(r["phases"].get("p3") or {}).get(key) for r in serial])  # noqa: E731
        s["I"] = ph("install")
        s["P"] = ph("prepare")
        s["p3"] = p3("total")
        s["p3_startup"] = p3("startup_to_first_file")
        s["p3_db"] = p3("in_runner_db_setup")
        s["p3_sess"] = p3("session_fixtures")
        s["p3_rest"] = p3("rest")
        s["p4"] = ph("p4")
        s["p4_lower"] = ph("p4_lower")
        s["p5"] = ph("p5")
        s["isolation"] = ph("isolation")
        s["Rep"] = M([p345(r) for r in serial])
        steps = {}
        for r in serial:
            for st in r["phases"].get("prepare_steps") or []:
                steps.setdefault(st["cmd"], []).append(st["wall_s"])
        s["prepare_steps"] = {k: M(v) for k, v in steps.items()}
        ts = {}
        for r in serial:
            for st in r.get("test_steps") or []:
                ts.setdefault(st["name"], {"walls": [], "exits": []})
                ts[st["name"]]["walls"].append(st["wall_s"])
                ts[st["name"]]["exits"].append(st["exit"])
        s["test_steps"] = ts
        sj = {}
        for r in serial:
            for x in r.get("subjobs") or []:
                d = sj.setdefault(x["name"], {"walls": [], "exits": [], "install": [], "prepare": []})
                d["walls"].append(x["test_wall_s"])
                d["exits"].append(x["exit"])
                d["install"].append(x["phases"].get("install"))
                d["prepare"].append(x["phases"].get("prepare"))
        s["subjobs"] = sj
        mt = F.med_tests([r["tests"] for r in serial])
        s["counts"] = {o: sum(1 for v in mt.values() if v == o) for o in ("passed", "failed", "skipped", "error")}
        s["total"] = len(mt)
        s["files"] = M([len(r.get("files") or []) for r in serial]) or None
        s["ref"] = F.reference_set([r["tests"] for r in serial])
        s["exits"] = [r.get("exit") for r in serial]
    s["G"] = (target or {}).get("G_s")
    return s


def compute(s, fixture_fail):
    """s3, projections and core-minutes of one summarized app (adds keys to s)."""
    job, target = s["job"] or {}, s["target"] or {}
    runner = job.get("runner")
    s["s3"] = s["s3_upper"] = None
    if s.get("status", {}).get("failed"):
        s["s3"] = F.unknown(f"app failed: {s['status']['reason']}")
    if s.get("n_serial", 0) < 3:
        s.setdefault("s3", None)
        s["s3"] = s["s3"] or F.unknown("fewer than 3 serial runs")
        s["R0"] = s["R3"] = F.unknown("serial runs missing")
        s["core_gh"], s["core_ours"] = F.core_minutes(target.get("vcpu"), s.get("G"), None, None, None)
        return s
    runs = s["_runs"]
    serial = of(runs, "serial")
    G, steps, I, P, Rep = s.get("G"), target.get("steps"), s["I"], s["P"], s["Rep"]
    if job.get("g_scope") == "per_shard":
        G = None
    if runner == "vitest":
        noiso = of(runs, "noiso")
        ok, why = F.noiso_ok(s["ref"], [r["tests"] for r in noiso], [p345(r) for r in noiso],
                             [p345(r) for r in serial], killed=any(r.get("timed_out") for r in noiso))
        ff = fixture_fail.get("F1") or fixture_fail.get("F5")
        if s["s3"] is None:
            if not job.get("isolate_control", True):
                s["s3"] = F.unknown(f"no isolate control in vitest {s.get('runner_version')}")
            elif len(noiso) < 3:
                s["s3"] = F.unknown("noiso runs missing")
            elif not ok:
                s["s3"] = F.unknown(why)
            else:
                s["s3"], s["removable"] = F.vitest_s3([p345(r) for r in serial], [p345(r) for r in noiso],
                                                      s.get("files"), fixture_fail=ff and "F1/F5")
        s["noiso_med"] = M([p345(r) for r in noiso])
    elif runner == "jest":
        if s["s3"] is None:
            ff = fixture_fail.get("F2")
            s["s3"], s["s3_upper"] = F.jest_s3([r["files"] for r in serial], [p345(r) for r in serial],
                                               fixture_fail=ff and "F2")
    elif runner == "pytest":
        par, trunc, coll = of(runs, "par"), of(runs, "trunc"), of(runs, "collect")
        par_good, why = F.par_ok(s["ref"], [r["tests"] for r in par], [p345(r) for r in par],
                                 [p345(r) for r in serial], killed=any(r.get("timed_out") for r in par))
        if not par:
            par_good, why = False, job.get("xdist_reason") or "no par runs"
        s["par_ok"], s["par_why"] = par_good, why
        src = par if par_good else trunc
        s["T_last"] = M([r.get("xdist_last_collected_s") for r in src])
        s["T_single"] = M([(r["phases"]["p3"] or {}).get("launch_to_collection_finished") for r in coll])
        s["T_serial_coll"] = s["p3_startup"]
        rem = F.python_removable(s["T_last"], s["T_single"])
        if not par_good and not trunc_ok(trunc):
            rem = F.unknown(f"par failed ({why}) and trunc runs failed")
        if job.get("xdist_incompatible"):
            rem = F.unknown(job["xdist_incompatible"])
        s["removable"] = rem
        s["W"] = F.python_w([p345(r) for r in par], par_good, [p345(r) for r in serial])
        ff = fixture_fail.get("F3") or fixture_fail.get("F4")
        if s["s3"] is None:
            s["s3"] = F.python_s3(rem, s["W"], fixture_fail=ff and "F3/F4")
        s["core_s"] = F.core_seconds(s["T_single"])
        if job.get("xdist_incompatible"):
            s["R0"] = s["R3"] = F.unknown(job["xdist_incompatible"])
        else:
            s["R0"], s["R3"] = F.python_ratios(G, I, P, s["W"], rem, steps)
            if ff:
                s["R3"] = F.unknown(f"fixture {ff} FAIL")
    else:
        s["s3"] = s["s3"] or F.unknown("runner not covered")
    if runner in ("vitest", "jest") or runner not in ("pytest",):
        if job.get("g_scope") == "per_shard":
            s["R0"] = s["R3"] = F.unknown("G is per shard")
        else:
            s["R0"] = F.node_ratio(G, I, P, Rep, 0.0, target.get("S_E"), steps) if runner in ("vitest", "jest") else F.unknown("runner not covered")
            s3v = s["s3"]["value"] if s["s3"] else None
            s["R3"] = F.node_ratio(G, I, P, Rep, s3v, target.get("S_E"), steps) if runner in ("vitest", "jest") else F.unknown("runner not covered")
    s["core_gh"], s["core_ours"] = F.core_minutes(target.get("vcpu"), s.get("G"), I, P, Rep)
    return s


def trunc_ok(trunc):
    return bool(trunc) and all(r.get("xdist_last_collected_s") is not None and
                               not any(v != "skipped" for v in r["tests"].values()) for r in trunc)


def fixture_fails():
    res = {}
    try:
        with open(os.path.join(HERE, "fixtures", "results.json")) as f:
            for k, v in json.load(f).items():
                if not v.get("pass"):
                    res[k] = True
    except (OSError, ValueError):
        pass
    return res


def app_order():
    p = os.path.join(HERE, "apps", "TARGET20.json")
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return json.load(f)["apps"]


def row(s):
    j, t = s["job"] or {}, s["target"] or {}
    st = s.get("status") or {}
    lines = [f"### {s['app']}", ""]
    add = lambda k, v: lines.append(f"- **{k}:** {v}")  # noqa: E731
    add("app", f"`{t.get('repo', s['app'])}@{(j.get('sha') or t.get('sha') or '?')[:12]}`")
    other = j.get("runner") not in ("vitest", "jest", "pytest")
    rv = s.get("runner_version") or (json.dumps(j.get("toolchain")) if other and s.get("n_serial") else "UNKNOWN (no serial run)")
    add("runner and version", f"{t.get('runner') if other else j.get('runner', t.get('runner', '?'))} {rv}")
    if st.get("failed"):
        add("FAILED", f"{st['reason']} — `{st.get('error_line', '')}`")
    if s.get("n_serial"):
        mach = s["machine"]
        meas = f"MEASURED (cpu {mach['cpu_model']}, {mach['nproc']} vCPU, {mach['mem_total_kb']} kB, boot {mach['boot_id']}, commit {str(s.get('commit'))[:12]}, engine not used)"
        c = s["counts"]
        if other:
            add("files and tests (serial median run)", f"UNKNOWN (runner not covered: no per-test reporter); test-command exits per run {[r_ for r_ in s.get('exits', [])]} — {meas}")
        else:
            add("files and tests (serial median run)", f"files {fmt(s['files'])}; tests {s['total']}: passed {c['passed']} / failed {c['failed'] + c['error']} / skipped {c['skipped']} — {meas}")
    else:
        meas = "MEASURED"
    rl = f"runner {t.get('runner_label') or 'UNKNOWN'} ({t.get('vcpu') or 'UNKNOWN'} vCPU)"
    if t.get("G_s") is None:
        add("GitHub duration", f"UNKNOWN ({t.get('source')}); {rl}")
    else:
        add("GitHub duration", f"{fmt(t.get('G_s'))} s DECLARED (n={t.get('n', '?')}, {t.get('source', 'source missing')}); {rl}")
    if j.get("g_scope") == "per_shard":
        gu = "UNKNOWN (G is per shard)"
    elif s.get("G") is None:
        gu = "UNKNOWN (G missing)"
    else:
        gu = f"{fmt(s.get('G'))} s ({j.get('g_scope', 'not_sharded')}); " + ("GitHub setup/install steps subtracted, install not added on our side" if t.get("steps") else "cold install I added on our side")
    add("G used", gu)
    if s.get("n_serial"):
        add("phases (median of 3, s, cold install)",
            (f"1 install {fmt(s['I'])} | 2 prepare {fmt(s['P'])} | test-command total {fmt(s['Rep'])} (phases 3-5 not split: runner not covered)" if other else
             f"1 install {fmt(s['I'])} | 2 prepare {fmt(s['P'])} | 3 runner start-up {fmt(s['p3'])} | 4 per-file setup {fmt(s['p4'])}")
            + (f" (lower {fmt(s['p4_lower'])}, ESTIMATED)" if s.get("p4_lower") is not None else "")
            + f" | 5 test bodies {fmt(s['p5'])}" + (" (ESTIMATED)" if j.get("runner") == "jest" else "") + f" — {meas}")
        add("phase 3 sub-columns (s)", f"start-up {fmt(s['p3_startup'])} | in-runner DB setup {fmt(s['p3_db'])} | session fixtures {fmt(s['p3_sess'])} | rest {fmt(s['p3_rest'])}")
        add("isolation (phase 4 minus first file's, information)", fmt(s["isolation"]))
        add("prepare per step (s, median)", "; ".join(f"`{k[:80].replace(chr(10), ' / ')}`{' ...' if len(k) > 80 else ''} {fmt(v)}" for k, v in s["prepare_steps"].items()) or "none")
        if s.get("test_steps"):
            add("test-command steps (s, median; exits of the 3 runs)", "; ".join(f"{k}: {fmt(M(v['walls']))} (exits {v['exits']})" for k, v in s["test_steps"].items()))
        if s.get("subjobs"):
            add("sub-jobs (median s: test command / install / prepare; exits of the 3 runs)",
                "; ".join(f"{k}: {fmt(M(v['walls']))} / {fmt(M(v['install']))} / {fmt(M(v['prepare']))} (exits {v['exits']})" for k, v in s["subjobs"].items()))
    runner = j.get("runner")
    if runner == "vitest":
        add("s3 (Vitest)", f"{flab(s.get('s3'))}; isolated median {fmt(s.get('Rep'))} s, no-isolate median {fmt(s.get('noiso_med'))} s")
    elif runner == "jest":
        add("s3 (Jest)", f"lower {flab(s.get('s3'))}; upper {flab(s.get('s3_upper'))}")
    elif runner == "pytest":
        add("s3 (Python)", f"{flab(s.get('s3'))}; T_last {fmt(s.get('T_last'))} s, T_single {fmt(s.get('T_single'))} s (serial launch-to-collection {fmt(s.get('T_serial_coll'))} s), removable_wall {flab(s.get('removable'))}, W {flab(s.get('W'))}; par rule: {'ok' if s.get('par_ok') else s.get('par_why')}")
        add("core-seconds (Python, ESTIMATED)", flab(s.get("core_s")))
    else:
        add("s3", flab(s.get("s3")))
    se = t.get("S_E")
    add("R0 / R3 (ESTIMATED)", f"R0 {flab(s.get('R0'))}; R3 {flab(s.get('R3'))}; S_E {se if se else F.S_E_P2} ({'Database D' if se else F.S_E_P2_LABEL})" + ("; no proof yet" if runner == "pytest" else ""))
    add("core-minutes (ESTIMATED)", f"GitHub {flab(s.get('core_gh'))}; ours serial on 4 vCPU {flab(s.get('core_ours'))}")
    add("flags", "; ".join(j.get("flags", []) + (t.get("missing_fields") and [f"missing in table: {', '.join(t['missing_fields'])}"] or [])) or "none")
    lines.append("")
    return "\n".join(lines)


def gate_inputs(sums):
    out = ["### Values the gate will use (listing only, no outcome)", ""]
    by = {}
    for s in sums:
        by.setdefault((s["job"] or {}).get("runner") or (s["target"] or {}).get("runner", "other"), []).append(s)
    for runner, ss in by.items():
        cnt = {"MEASURED": 0, "ESTIMATED": 0, "UNKNOWN": 0, "failed": 0}
        out.append(f"**{runner}**")
        out.append("")
        out.append("| app | s3 | R0 | R3 |")
        out.append("|---|---|---|---|")
        for s in ss:
            if (s.get("status") or {}).get("failed"):
                cnt["failed"] += 1
            else:
                cnt[(s.get("s3") or {"label": "UNKNOWN"})["label"]] += 1
            out.append(f"| {s['app']} | {flab(s.get('s3'))} | {flab(s.get('R0'))} | {flab(s.get('R3'))} |")
        out.append("")
        out.append(f"counts: MEASURED {cnt['MEASURED']}, ESTIMATED {cnt['ESTIMATED']}, UNKNOWN {cnt['UNKNOWN']}, failed {cnt['failed']}")
        out.append("")
    return "\n".join(out)


def build(check_only=False):
    apps = app_order()
    ff = fixture_fails()
    sums, refused = [], []
    for a in apps:
        name = a["app"]
        d = os.path.join(HERE, "runs", name)
        runs = load_runs(d) if os.path.isdir(d) else []
        try:
            check_runs(name, runs)
        except Refused as e:
            refused.append(str(e))
            continue
        job = None
        jp = os.path.join(HERE, "apps", name, "job.json")
        if os.path.exists(jp):
            with open(jp) as f:
                job = json.load(f)
        status = None
        sp = os.path.join(d, "STATUS.json")
        if os.path.exists(sp):
            with open(sp) as f:
                status = json.load(f)
        if not runs and not status:
            continue  # not measured yet
        s = summarize(name, runs, job, a, status)
        s["_runs"] = runs
        compute(s, ff)
        sums.append(s)
    if refused:
        for r in refused:
            print("REFUSED:", r, file=sys.stderr)
        return 1
    if check_only:
        return 0
    rp = os.path.join(HERE, "REPORT.md")
    old = open(rp).read() if os.path.exists(rp) else f"X\n\n{START}\n{END}\n"
    failed = sum(1 for s in sums if (s.get("status") or {}).get("failed"))
    head = f"DONE: {len(sums) - failed} measured, {failed} failed of {len(apps)} apps"
    body = "\n".join(row(s) for s in sums) + "\n" + gate_inputs(sums)
    pre, rest = old.split(START, 1)
    post = rest.split(END, 1)[1]
    pre_lines = pre.split("\n", 1)
    new = head + "\n" + (pre_lines[1] if len(pre_lines) > 1 else "\n") + START + "\n" + body + "\n" + END + post
    with open(rp, "w") as f:
        f.write(new)
    print(head)
    return 0


if __name__ == "__main__":
    sys.exit(build(check_only="--check" in sys.argv))
