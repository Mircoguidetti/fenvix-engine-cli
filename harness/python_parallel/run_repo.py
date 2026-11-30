"""Part A runner (PREREG.md sections 3-4): install one pool repository and run its arms.

    python3 run_repo.py install NAME URL           # clone (depth 1), venv, install rule, collect check
    python3 run_repo.py run NAME RUN               # RUN in S1 P1 E1 S2 P2 E2 S3 P3 E3 (timed), or SDET (untimed)
    python3 run_repo.py verify NAME                # fenvix verify SDET vs E1..E3 (untimed)

State lives under $PP (default /root/pp): src/NAME (checkout), venv/NAME, home/NAME, out/NAME/<RUN>.{xml,jsonl,log}.
Every run appends one row to harness/python_parallel/results/NAME.jsonl.
"""
from __future__ import annotations

import json
import os
import shutil
import statistics
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PP = os.environ.get("PP", "/root/pp")
WHEEL = os.environ.get("PP_WHEEL", "/root/pp/dist/fenvix-0.1.0-cp312-abi3-manylinux_2_34_x86_64.whl")
EXTRAS = ("test", "tests", "testing", "dev")
REQ_PATTERNS = ("requirements-test*.txt", "test-requirements*.txt", "requirements_test*.txt", "requirements-dev*.txt",
                "requirements/test*.txt", "requirements/dev*.txt", "dev-requirements*.txt")
SERIAL_TIMEOUT = 90 * 60


def paths(name):
    return (os.path.join(PP, "src", name), os.path.join(PP, "venv", name), os.path.join(PP, "home", name),
            os.path.join(PP, "out", name))


def env_for(name):
    src, venv, home, _ = paths(name)
    e = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV", "FENVIX", "DETPY"))}
    e.update(PATH=os.path.join(venv, "bin") + os.pathsep + e.get("PATH", ""), VIRTUAL_ENV=venv, CI="true", HOME=home)
    return e


def sh(cmd, cwd, env, timeout=3600, log=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    if log:
        with open(log, "a") as fh:
            fh.write(f"$ {' '.join(cmd)}\n{r.stdout[-20000:]}\n{r.stderr[-20000:]}\nexit {r.returncode}\n")
    return r


def _meta(name):
    src = paths(name)[0]
    commit = subprocess.run(["git", "-C", src, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    with open("/proc/sys/kernel/random/boot_id") as fh:
        boot = fh.read().strip()
    with open("/etc/hostname") as fh:
        host = fh.read().strip()
    return {"commit": commit, "boot_id": boot, "host": host, "engine_wheel": os.path.basename(WHEEL)}


def _pyproject(src):
    p = os.path.join(src, "pyproject.toml")
    if not os.path.exists(p):
        return {}
    import tomllib

    try:
        with open(p, "rb") as fh:
            return tomllib.load(fh)
    except Exception:
        return {}


def install(name, url):
    src, venv, home, out = paths(name)
    for d in (home, out):
        os.makedirs(d, exist_ok=True)
    log = os.path.join(out, "install.log")
    if not os.path.isdir(src):
        r = subprocess.run(["git", "clone", "-q", "--depth", "1", url, src], capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            return {"ok": False, "reason": "clone_failed"}
    if os.path.isdir(venv):
        shutil.rmtree(venv)
    e = env_for(name)
    r = sh(["uv", "venv", "-q", "-p", "3.13", venv], src, e, log=log)
    if r.returncode:
        return {"ok": False, "reason": "install_failed:venv"}
    uvpip = ["uv", "pip", "install", "-q", "--python", os.path.join(venv, "bin", "python")]
    py = _pyproject(src)
    steps = []
    if any(os.path.exists(os.path.join(src, f)) for f in ("pyproject.toml", "setup.py", "setup.cfg")):
        extras = set((py.get("project") or {}).get("optional-dependencies") or {})
        if not extras and os.path.exists(os.path.join(src, "setup.cfg")):
            import configparser

            c = configparser.ConfigParser()
            try:
                c.read(os.path.join(src, "setup.cfg"))
                if c.has_section("options.extras_require"):
                    extras = set(c.options("options.extras_require"))
            except Exception:
                pass
        ex = next((x for x in EXTRAS if x in extras), None)
        steps.append(("editable", uvpip + ["-e", f".[{ex}]" if ex else "."]))
    groups = set(py.get("dependency-groups") or {})
    g = next((x for x in EXTRAS if x in groups), None)
    if g:
        steps.append(("group", uvpip + ["--group", g]))
    import glob

    req = None
    for pat in REQ_PATTERNS:
        m = sorted(glob.glob(os.path.join(src, pat)))
        if m:
            req = m[0]
            break
    if req:
        steps.append(("requirements", uvpip + ["-r", req]))
    if os.path.exists(os.path.join(src, "requirements.txt")):
        steps.append(("requirements.txt", uvpip + ["-r", "requirements.txt"]))
    steps.append(("pytest", uvpip + ["pytest", "pytest-xdist"]))
    steps.append(("engine", uvpip + ["--no-deps", WHEEL]))
    for label, cmd in steps:
        try:
            r = sh(cmd, src, e, timeout=1800, log=log)
        except subprocess.TimeoutExpired:
            return {"ok": False, "reason": f"install_failed:{label}:timeout"}
        if r.returncode:
            return {"ok": False, "reason": f"install_failed:{label}", "steps": [s[0] for s in steps]}
    r = sh([os.path.join(venv, "bin", "python"), "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
           src, e, timeout=1800, log=log)
    import re

    m = re.search(r"(\d+) tests? collected", r.stdout)
    n = int(m.group(1)) if m else sum(1 for line in r.stdout.splitlines() if "::" in line)
    if r.returncode != 0 or n == 0:
        return {"ok": False, "reason": f"collect_failed:exit{r.returncode}:n{n}", "steps": [s[0] for s in steps]}
    _reset(src)
    return {"ok": True, "collected": n, "steps": [s[0] for s in steps], **_meta(name)}


def _reset(src):
    subprocess.run(["git", "-C", src, "clean", "-fdxq"], capture_output=True)
    subprocess.run(["git", "-C", src, "checkout", "-q", "--", "."], capture_output=True)


def junit_outcomes(path):
    out = {}
    try:
        root = ET.parse(path).getroot()
    except Exception:
        return None
    for tc in root.iter("testcase"):
        tid = f"{tc.get('classname', '')}::{tc.get('name', '')}"
        tags = {c.tag for c in tc}
        o = "failed" if "failure" in tags else "error" if "error" in tags else "skipped" if "skipped" in tags \
            else "passed"
        if tid in out and out[tid] != "passed":
            continue  # teardown error rows repeat the id: keep the worst
        out[tid] = o
    return out


def results_rows(name):
    p = os.path.join(HERE, "results", f"{name}.jsonl")
    if not os.path.exists(p):
        return []
    with open(p) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def run(name, rid):
    src, venv, home, out = paths(name)
    e = env_for(name)
    arm = {"S": "serial", "P": "plain", "E": "engine"}.get(rid[0], "serial-det")
    xml = os.path.join(out, f"{rid}.xml")
    trace = os.path.join(out, f"{rid}.jsonl")
    for p in (xml, trace):
        if os.path.exists(p):
            os.unlink(p)
    args = [os.path.join(venv, "bin", "python"), "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={xml}"]
    if arm == "serial":
        args += ["-n", "0"]
        timeout = SERIAL_TIMEOUT
    elif arm == "serial-det":
        args += ["-n", "0", "--det", f"--det-trace={trace}"]
        timeout = SERIAL_TIMEOUT
    else:
        serial = [r["wall_s"] for r in results_rows(name) if r["arm"] == "serial"]
        timeout = 3 * statistics.median(serial) if serial else SERIAL_TIMEOUT
        args += ["-n", "4"]
        if arm == "engine":
            args += ["--det", f"--det-trace={trace}"]
    _reset(src)
    shutil.rmtree(os.path.join(src, ".detpy"), ignore_errors=True)
    log = os.path.join(out, f"{rid}.log")
    t0 = time.perf_counter()
    status = "done"
    with open(log, "w") as fh:
        try:
            p = subprocess.run(args, cwd=src, env=e, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code, status = None, "timeout"
    wall = time.perf_counter() - t0
    if status == "timeout":
        wall = timeout
    outc = junit_outcomes(xml)
    counts = {}
    for o in (outc or {}).values():
        counts[o] = counts.get(o, 0) + 1
    row = {"repo": name, "run": rid, "arm": arm, "args": args[1:], "wall_s": round(wall, 3), "exit": code,
           "status": status, "timeout_s": round(timeout, 1), "counts": counts, "n_tests": len(outc or {}),
           "t_end": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **_meta(name)}
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", f"{name}.jsonl"), "a") as fh:
        fh.write(json.dumps(row) + "\n")
    if outc is not None:
        os.makedirs(os.path.join(HERE, "results", "outcomes"), exist_ok=True)
        with open(os.path.join(HERE, "results", "outcomes", f"{name}.{rid}.json"), "w") as fh:
            json.dump(outc, fh, sort_keys=True)
    _reset(src)
    return row


def verify(name):
    src, venv, home, out = paths(name)
    res = {}
    for rid in ("E1", "E2", "E3"):
        t = os.path.join(out, f"{rid}.jsonl")
        if not os.path.exists(t):
            res[rid] = {"error": "no trace"}
            continue
        r = subprocess.run([os.path.join(venv, "bin", "fenvix"), "verify", "--json", os.path.join(out, "SDET.jsonl"), t],
                           capture_output=True, text=True, env=env_for(name), timeout=3600)
        try:
            res[rid] = {"exit": r.returncode, "report": json.loads(r.stdout)}
        except ValueError:
            res[rid] = {"exit": r.returncode, "stdout": r.stdout[-4000:], "stderr": r.stderr[-4000:]}
    os.makedirs(os.path.join(HERE, "results", "verify"), exist_ok=True)
    with open(os.path.join(HERE, "results", "verify", f"{name}.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    return {k: v.get("exit") for k, v in res.items()}


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "install":
        print(json.dumps(install(sys.argv[2], sys.argv[3])))
    elif cmd == "run":
        print(json.dumps(run(sys.argv[2], sys.argv[3])))
    elif cmd == "verify":
        print(json.dumps(verify(sys.argv[2])))
