#!/usr/bin/env python3
"""One probe of work order 20261204-backenly-reds (step 1): some test files of a suite, on serial run 3's kept,
installed checkout, with fresh service containers and the ``db`` prepare steps again (as the exam's extra serial
runs), then either the engine or the suite's own runner.

    python3 harness/exam/reds_probe.py --suite backenly --exam <exam out dir> --out <probe dir> \
        [--engine] [--det '<--det* args>'] [--sequencer <file of test paths>] FILE [FILE ...]

--engine        run ``fenvix-run node`` (template of the exam), with ``--det`` args before the runner args; the engine's
                cache starts empty in the probe dir
(no --engine)   the suite's serial command restricted to FILE..., optionally with ``--testSequencer`` keeping the files
                in the given order (101% check, B5)

Writes <out>/probe.json: the command, exit, test-step seconds (MEASURED) and the per-test results."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import exam  # noqa: E402
import job  # noqa: E402
import reports  # noqa: E402

SEQUENCER = r"""// keeps the files in the order of SEQ_ORDER (one path per line, relative to rootDir); Jest's default sorts them
const Sequencer = require(require.resolve('@jest/test-sequencer', { paths: [process.cwd()] })).default;
const fs = require('fs');
const path = require('path');
class Keep extends Sequencer {
  sort(tests) {
    const order = fs.readFileSync(process.env.SEQ_ORDER, 'utf8').split('\n').filter(Boolean);
    const at = (t) => { const i = order.indexOf(path.relative(t.context.config.rootDir, t.path)); return i < 0 ? 1e9 : i; };
    return [...tests].sort((a, b) => at(a) - at(b));
  }
}
module.exports = Keep;
"""


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--suite", required=True)
    p.add_argument("--exam", required=True, help="the exam's --out (its serial-3 checkout is reused)")
    p.add_argument("--out", required=True)
    p.add_argument("--engine", action="store_true")
    p.add_argument("--det", default="", help="--det* arguments for detjs (runner arguments)")
    p.add_argument("--sequencer", help="file listing the test paths in the order to keep")
    p.add_argument("--runner-extra", default="", help="more runner arguments (e.g. -t '<name>' for one test)")
    p.add_argument("--fenvix-home", help="another engine install (bin/detjs, bin/fenvix-run) than the exam's")
    p.add_argument("files", nargs="+")
    a = p.parse_args(argv)
    spec = exam.load_suite(a.suite)
    keep = os.path.join(os.path.abspath(a.exam), "runs", "serial-3")
    checkout = os.path.join(keep, "src")
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    rep = os.path.join(out, "report.json")
    for f in (rep,):
        if os.path.exists(f):
            os.remove(f)
    files = " ".join(shlex.quote(f) for f in a.files)
    full, args = exam.serial_cmd(spec, rep)
    # the serial args without the suite's own file list: --runTestsByPath <files> <flags>
    flags = args.split(" --ci ", 1)[1]
    runner_args = f"--runTestsByPath {files} --ci {flags}" + (f" {a.runner_extra}" if a.runner_extra else "")
    env = job.job_env(spec, keep, checkout)  # RUNNER_TEMP etc. of the kept run (PostgREST binary, PG_BINDIR)
    env["FENVIX_CACHE_ROOT"] = os.path.join(out, "cache", "fenvix")  # empty engine cache per probe
    if a.fenvix_home:
        home = os.path.abspath(a.fenvix_home)
        env["PATH"] = env["PATH"].replace(env["FENVIX_HOME"] + "/bin", home + "/bin")
        env["FENVIX_HOME"] = home
    os.makedirs(env["FENVIX_CACHE_ROOT"], exist_ok=True)
    if a.sequencer:
        seq = os.path.join(out, "keep-order-sequencer.js")
        open(seq, "w").write(SEQUENCER)
        env["SEQ_ORDER"] = os.path.abspath(a.sequencer)
        runner_args += f" --testSequencer={shlex.quote(seq)}"
    wd = os.path.join(checkout, spec.get("workdir", ""))
    if a.engine:
        cmd = (f"fenvix-run node --project {shlex.quote(wd)} --runner {spec['runner']} --out {shlex.quote(os.path.join(out, 'engine-out'))}"
               f" -- {a.det} {runner_args}")
    else:
        cmd = f"{spec['serial']['bin']} {runner_args}"
    log = open(os.path.join(out, "job.log"), "w")
    rec = {"cmd": cmd, "fenvix_home": env["FENVIX_HOME"], "files": a.files, "engine": a.engine, "det": a.det, "sequencer": a.sequencer, "runner_extra": a.runner_extra,
           "test_exit": None, "failed_at": None}
    if job.start_services(spec, log):
        rec["failed_at"] = "setup"
    else:
        for s in map(job._step, spec.get("prepare", [])):
            if s.get("db"):
                c, _ = job.sh(s["run"], os.path.join(checkout, s.get("cwd", "")), env, log)
                if c:
                    rec["failed_at"] = "db_prepare"
                    break
        if not rec["failed_at"]:
            user = job.hand_to_test_user(spec, out, env, log)
            rec["test_exit"], rec["test_s"] = job.sh(cmd, wd, env, log, user=user, timeout=3600)
    log.close()
    job.stop_services(spec)
    oc = os.path.join(out, "engine-out", "outcomes.json")
    res = reports.read("fenvix", oc, wd) if a.engine and os.path.exists(oc) else (
        reports.read("jest-json", rep, wd) if os.path.exists(rep) else {})
    rec["results"] = res
    rec["counts"] = {o: sum(1 for v in res.values() if v == o) for o in sorted(set(res.values()))}
    json.dump(rec, open(os.path.join(out, "probe.json"), "w"), indent=1)
    print(f"[probe] {out}: exit {rec['test_exit']} failed_at {rec['failed_at']} {rec['counts']} "
          f"test {rec.get('test_s', 0):.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
