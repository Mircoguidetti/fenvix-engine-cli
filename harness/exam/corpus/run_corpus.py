#!/usr/bin/env python3
"""The corpus runner: every reviewer fixture, run, compared with its expected verdict.

    python3 harness/exam/corpus/run_corpus.py                       (against the probe analysis, the default)
    python3 harness/exam/corpus/run_corpus.py --case e2e-j4-r10     (one case)
    python3 harness/exam/corpus/run_corpus.py --engine '<command>'  (against an engine, see below)

Cases are in ``cases.json``; the fixtures, the probe scripts and the recorded outputs are ``probe/`` (a copy of
new-brain ``gstack/projects/Mircoguidetti-new-brain/rule11-iso-probes/r2/`` at 30bfb43).

Probe mode (until the new engine exists, work order point 9):
  records      the recorded trace is committed: the analysis (``analyze7.py``) runs again on it, after the job-start
               tree ``/home/runner/r2e2e`` is restored as ``e2e.sh`` builds it (the analysis reads it: PREREQS.md).
  probe-rerun  the probe run is made again (``probe_run.sh``: e2e.sh under bpftrace, then the case's analyzer).
               Needs root, bpftrace, tracefs, iproute2, user runner 1001 (PREREQS.md); without them the case is
               NOT RUN (listed, never counted as a pass).
  Compared: the verdict lines (``JOB -> ...``, ``<file> lane N ... -> PROVEN|UNPROVEN ...``, the per-file table
  reduced to ``<file> <verdict> same|DIFFERENT`` (its quoted outputs carry machine values),
  ``verdicts:`` lines, ``PROVEN files whose ...``) with lookup counts removed (PREREQS.md: the committed link index is
  filtered, so lookup counts differ) and per-run numbers (pids in socket names, leftover pids) masked.

Engine mode: ``--engine`` is a command template run once per case with {probe} (the probe directory), {case} (the
case id) and the case's variables in the environment; its stdout must carry ``JOB -> WJ`` or ``JOB -> lanes`` and
is compared with ``engine_expect_job`` where the case has one (FP-1 / FP-2 of the M0 work order).

Exit: 0 every case that ran matched; 1 a case differs; 2 usage. NOT RUN cases are printed with the reason.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "probe")
VERDICT = re.compile(r"^(JOB -> |\S+ lane \d+ .* -> (PROVEN|UNPROVEN)|\S+\s+(PROVEN|UNPROVEN)\s+lane |verdicts|"
                     r"PROVEN files whose)")


def verdict_lines(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        if VERDICT.match(line):
            # the per-file table quotes each file's own output, which carries machine values (an environment hash,
            # cgroup and limits): only the verdict and the same/DIFFERENT outcome are compared
            m = re.match(r"^(\S+)\s+(PROVEN|UNPROVEN)\s+lane .*\| (same|DIFFERENT)$", line)
            if m:
                out.append(" ".join(m.groups()))
                continue
            line = re.sub(r"lookups \d+ ", "", line)
            line = re.sub(r"u-\d+\.sock", "u-N.sock", line)
            line = re.sub(r"left \d+ ", "left N ", line)
            out.append(line)
    return out


def restore_jobstart_tree() -> None:
    """/home/runner/r2e2e as e2e.sh builds it (fx copied to proj, the hard link, the symlink, the empty dirs)."""
    b = "/home/runner/r2e2e"
    p = f"{b}/proj"
    for d in (p, f"{b}/real", f"{b}/setup-out"):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
    subprocess.run(["cp", "-a", f"{PROBE}/fx/.", f"{p}/"], check=True)
    for d in ("side/st", "side/other", "b"):
        os.makedirs(f"{p}/{d}", exist_ok=True)
    os.link(f"{p}/a/hlA", f"{p}/b/hlB")
    os.symlink("../real", f"{p}/link")
    subprocess.run(["chown", "-R", "1001:1001", b], check=True)


def probe_ready() -> str | None:
    if os.geteuid() != 0:
        return "not root"
    if not shutil.which("bpftrace"):
        return "bpftrace not installed"
    if not os.path.isdir("/sys/kernel/tracing/events/syscalls"):
        return "tracefs not mounted (/sys/kernel/tracing/events/syscalls missing)"
    if subprocess.run(["id", "runner"], capture_output=True).returncode:
        return "user runner (uid 1001) missing"
    if open("/proc/sys/kernel/io_uring_disabled").read().strip() != "2":
        return "kernel.io_uring_disabled is not 2"
    return None


def run_case(c: dict, engine: str | None) -> tuple[str, str]:
    """(status, detail): status PASS | DIFF | NOT RUN."""
    if engine:
        env = {**os.environ, **c.get("vars", {})}
        p = subprocess.run(engine.format(probe=PROBE, case=c["id"]), shell=True, env=env, capture_output=True,
                           text=True)
        job = next((l for l in p.stdout.splitlines() if l.startswith("JOB -> ")), None)
        if "engine_expect_job" not in c:
            return "NOT RUN", "no engine expectation recorded for this case"
        got = "WJ" if job and job.startswith("JOB -> WJ") else ("lanes" if job else None)
        return ("PASS" if got == c["engine_expect_job"] else "DIFF"), f"engine: {job!r}; expected JOB -> {c['engine_expect_job']}"
    expected = verdict_lines(open(os.path.join(HERE, c["expected"])).read())
    if c["kind"] == "records":
        try:
            restore_jobstart_tree()
        except (OSError, subprocess.CalledProcessError) as e:
            return "NOT RUN", f"job-start tree /home/runner/r2e2e not restored: {e}"
        cmd = [sys.executable, "-I", os.path.join(PROBE, c["analyzer"]), os.path.join(HERE, c["records"])]
        p = subprocess.run(cmd, capture_output=True, text=True)
        got = verdict_lines(p.stdout)
        detail = "$ " + " ".join(cmd) + f" (exit {p.returncode})"
        if p.returncode:
            detail += "\n" + p.stderr[-2000:]
    else:
        why = probe_ready()
        if why:
            return "NOT RUN", f"probe re-run needs PREREQS.md: {why}"
        env = {**os.environ, **c.get("vars", {}), "ANALYZER": c["analyzer"]}
        cmd = ["unshare", "-m", "-n", "--propagation", "private", "sh", os.path.join(HERE, "probe_run.sh")]
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=900)
        got = verdict_lines(p.stdout)
        detail = "$ " + " ".join(f"{k}={v!r}" for k, v in c.get("vars", {}).items()) + " " + " ".join(cmd)
    diff = list(difflib.unified_diff(expected, got, "expected", "got", lineterm=""))
    if not expected:
        return "DIFF", detail + "\nno verdict line in the expected file"
    return ("PASS" if not diff else "DIFF"), detail + ("\n" + "\n".join(diff) if diff else "\ndiff empty")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", action="append")
    ap.add_argument("--engine")
    a = ap.parse_args(argv)
    cases = json.load(open(os.path.join(HERE, "cases.json")))["cases"]
    if a.case:
        cases = [c for c in cases if c["id"] in a.case]
        if not cases:
            print("no such case", file=sys.stderr)
            return 2
    counts = {"PASS": 0, "DIFF": 0, "NOT RUN": 0}
    for c in cases:
        st, detail = run_case(c, a.engine)
        counts[st] += 1
        print(f"== {c['id']}: {st}")
        print("   " + detail.replace("\n", "\n   "))
    print(f"corpus: {counts['PASS']} PASS, {counts['DIFF']} DIFF, {counts['NOT RUN']} NOT RUN of {len(cases)}")
    return 1 if counts["DIFF"] else 0


if __name__ == "__main__":
    sys.exit(main())
