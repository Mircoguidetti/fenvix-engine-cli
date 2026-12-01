"""light-measure: node:test (amendment A2, points 1-3 and 7). Pure functions plus `node --help` reading.

- parse_cmd(): a workflow's `node ... --test ...` command split into Node options, test flags, the file selection,
  the workflow's isolation mode and the flags we drop (point 2).
- pinned(): the serial / extra pinned command; check_cmd(): the workflow's own command with only the reporter
  flags replaced (point 7).
- parse_events(): the reporter's JSON lines into files, tests, phases (points 1 and 3).
"""
import json
import os
import re
import shlex
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTER = os.path.join(HERE, "node_test_reporter.mjs")
ISO_NAMES = ("--test-isolation", "--experimental-test-isolation")
DROP_NAMES = ("--test-shard", "--test-concurrency", "--test-isolation", "--experimental-test-isolation",
              "--test-reporter", "--test-reporter-destination")
REPORTER_NAMES = ("--test-reporter", "--test-reporter-destination")
NODE22_VALUE_OPTS = {   # `node --help` of v22.23.5: options shown as `--name=...` (they also take a separate value)
    "--allow-fs-read", "--allow-fs-write", "--build-snapshot-config", "-C", "--conditions", "--cpu-prof-dir",
    "--cpu-prof-interval", "--cpu-prof-name", "--diagnostic-dir", "--disable-proto", "--disable-warning",
    "--dns-result-order", "--env-file", "--env-file-if-exists", "-e", "--eval", "--experimental-config-file",
    "--experimental-default-type", "--loader", "--experimental-loader", "--experimental-sea-config",
    "--experimental-test-isolation", "--heap-prof-dir", "--heap-prof-interval", "--heap-prof-name",
    "--heapsnapshot-near-heap-limit", "--heapsnapshot-signal", "--icu-data-dir", "--import", "--input-type",
    "--inspect-publish-uid", "--localstorage-file", "--max-http-header-size", "--max-old-space-size-percentage",
    "--network-family-autoselection-attempt-timeout", "--openssl-config", "--redirect-warnings", "--report-directory",
    "--report-dir", "--report-filename", "--report-signal", "-r", "--require", "--run", "--secure-heap",
    "--secure-heap-min", "--snapshot-blob", "--test-concurrency", "--test-coverage-branches", "--test-coverage-exclude",
    "--test-coverage-functions", "--test-coverage-include", "--test-coverage-lines", "--test-name-pattern",
    "--test-reporter", "--test-reporter-destination", "--test-shard", "--test-skip-pattern", "--test-timeout",
    "--title", "--tls-cipher-list", "--tls-keylog", "--trace-event-categories", "--trace-event-file-pattern",
    "--trace-require-module", "--unhandled-rejections", "--use-largepages", "--v8-pool-size", "--watch-kill-signal",
    "--watch-path"}
DB_NA = "not applicable: no global setup before Node 24"
NONE_P4 = "files share one process: imports are in phase 3"
SKEW_MS = 50


# ------------------------------------------------------------------ node --help

def node_help(node):
    return subprocess.run([node, "--help"], capture_output=True, text=True).stdout


def value_opts(help_text):
    """Options that take a value, from `node --help` (lines `  -r, --require=...`)."""
    out = set()
    for line in help_text.splitlines():
        m = re.match(r"^\s+((?:-{1,2}[\w-]+,\s+)*-{1,2}[\w-]+)=\.\.\.", line)
        if m:
            out.update(x.strip() for x in m.group(1).split(","))
    return out


def iso_flag(help_text):
    """`--test-isolation` if node lists it, else `--experimental-test-isolation`, else None."""
    for name in ISO_NAMES:
        if re.search(r"(^|\s)" + re.escape(name) + r"(=|\s|$)", help_text, re.M):
            return name
    return None


# ------------------------------------------------------------------ the workflow's command

def _name(tok):
    return tok.split("=", 1)[0]


def parse_cmd(cmd, vopts=None):
    """Split `[VAR=v ...] node <args>` (point 2). Returns dict with env_prefix, node, node_opts, test_flags, files,
    mode, has_concurrency, dropped_flags, global_setup."""
    vopts = NODE22_VALUE_OPTS if vopts is None else vopts
    toks = shlex.split(cmd, posix=True)
    env_prefix = []
    while toks and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]):
        env_prefix.append(toks.pop(0))
    if not toks or os.path.basename(toks[0]) != "node":
        raise ValueError(f"not a node command: {cmd}")
    node, args = toks[0], toks[1:]
    # options before the first file argument, as (tokens) groups; a separate value joins its option
    groups, i, first_file = [], 0, None
    while i < len(args):
        t = args[i]
        if not t.startswith("-"):
            first_file = i
            break
        if "=" not in t and t in vopts and i + 1 < len(args):
            groups.append([t, args[i + 1]])
            i += 2
            continue
        groups.append([t])
        i += 1
    rest = args[first_file:] if first_file is not None else []
    files = [t for t in rest if not t.startswith("-")]
    after = [t for t in rest if t.startswith("-")]
    node_opts, test_flags, dropped = [], [], []
    mode, has_conc, gsetup, has_test = "process", False, False, False
    for g in groups:
        n = _name(g[0])
        val = g[0].split("=", 1)[1] if "=" in g[0] else (g[1] if len(g) > 1 else None)
        if n == "--test":
            has_test = True
            continue
        if n in ISO_NAMES:
            mode = "none" if val == "none" else "process"
        if n == "--test-concurrency":
            has_conc = True
        if n == "--test-global-setup":
            gsetup = True
        if n in DROP_NAMES:
            dropped.append(" ".join(g))
            continue
        (test_flags if n.startswith("--test") else node_opts).extend(g)
    for t in after:
        dropped.append(f"{t}: after the file selection, not applied by node (as on GitHub)")
    if not has_test:
        raise ValueError(f"no --test in: {cmd}")
    return {"workflow_cmd": cmd, "env_prefix": env_prefix, "node": node, "node_opts": node_opts,
            "test_flags": test_flags, "files": files, "mode": mode, "has_concurrency": has_conc,
            "dropped_flags": dropped, "global_setup": gsetup, "groups": groups}


def flags(p):
    out = []
    if p["mode"] == "process" and not p["has_concurrency"]:
        out.append("workflow runs parallel: --test-concurrency default")
    if p["mode"] == "none":
        out.append("workflow runs isolation none: removable 0")
    return out


def _q(toks):
    return " ".join(shlex.quote(t) for t in toks)


def _files(p):
    # the file selection stays unquoted when it is a glob, so `sh -c` expands it as the workflow's shell does
    return " ".join(t if re.search(r"[*?\[]", t) else shlex.quote(t) for t in p["files"])


def pinned(p, iso, mode, out, reporter=REPORTER):
    """node <Node options> --test --test-concurrency=1 <ISO>=<MODE> <other test flags> --test-reporter=spec
    --test-reporter-destination=stdout --test-reporter=<abs> --test-reporter-destination=<out> <files>."""
    head = _q(p["env_prefix"] + ["node"] + p["node_opts"] + ["--test", "--test-concurrency=1", f"{iso}={mode}"]
              + p["test_flags"] + ["--test-reporter=spec", "--test-reporter-destination=stdout",
                                   f"--test-reporter={reporter}", f"--test-reporter-destination={out}"])
    return head + " " + _files(p)


def check_cmd(p, out, reporter=REPORTER):
    """Point 7: the workflow's own command (own mode and concurrency), reporter flags replaced."""
    opts = []
    for g in p["groups"]:
        if _name(g[0]) in REPORTER_NAMES:
            continue
        opts.extend(g)
    test_i = opts.index("--test")
    toks = (p["env_prefix"] + ["node"] + opts[:test_i + 1] + opts[test_i + 1:]
            + ["--test-reporter=spec", "--test-reporter-destination=stdout", f"--test-reporter={reporter}",
               f"--test-reporter-destination={out}"])
    return _q(toks) + " " + _files(p)


def other_mode(mode):
    return "process" if mode == "none" else "none"


def node_version_tuple(v):
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", v or "")
    return tuple(int(x) for x in m.groups()) if m else None


def type_stripping_problem(p, version):
    """A2 point 2: `.ts` tests under a node below 22.18 fail the app."""
    vt = node_version_tuple(version)
    if any(f.endswith((".ts", ".mts", ".cts")) for f in p["files"]) and vt and vt < (22, 18, 0) \
            and "--experimental-strip-types" not in p["node_opts"]:
        return f"toolchain: type stripping needs node >= 22.18, used {version}"
    return None


def expand_selection(p, cwd, env=None):
    """The files the shell hands node (absolute paths), expanded by sh in the step's working directory."""
    if not p["files"]:
        return []
    r = subprocess.run(["sh", "-c", 'for f in ' + _files(p) + '; do printf "%s\\n" "$f"; done'], cwd=cwd,
                       capture_output=True, text=True, env=env)
    return [os.path.normpath(os.path.join(cwd, x)) for x in r.stdout.splitlines() if x]


# ------------------------------------------------------------------ the reporter's lines

def read_lines(path):
    out = []
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
    except OSError:
        pass
    return out


def is_file_level(e, cwd, selected):
    if e.get("nesting", 0) != 0 or "name" not in e:
        return False
    res = os.path.normpath(os.path.join(cwd, e["name"]))
    if e.get("file"):
        return res == os.path.normpath(e["file"])
    return res in selected or (not selected and os.path.isfile(res))


def parse_events(events, cwd, selected, mode, wall_s, launch_ms, global_setup=False):
    """Files, tests and phases of one `node --test` run from the reporter's lines (A2 points 1 and 3)."""
    selected = {os.path.normpath(s) for s in selected}
    cwd_events = [e for e in events if e.get("ev") == "reporter:start"]
    if cwd_events:
        cwd = cwd_events[0].get("cwd") or cwd
    rel = lambda f: os.path.relpath(f, cwd) if f and os.path.isabs(f) else (f or "?")  # noqa: E731
    files, order, tests, seen = {}, [], {}, {}
    p5 = {}
    truncated = not any(e.get("ev") == "test:summary" and not e.get("file") for e in events)
    for e in events:
        ev = e.get("ev")
        if ev not in ("test:dequeue", "test:complete", "test:pass", "test:fail"):
            continue
        if is_file_level(e, cwd, selected):
            fname = rel(e.get("file") or os.path.normpath(os.path.join(cwd, e["name"])))
            f = files.setdefault(fname, {"file": fname})
            if fname not in order:
                order.append(fname)
            if ev == "test:dequeue":
                f["dequeue_t"] = e["t"]
            elif ev == "test:complete":
                f["complete_t"] = e["t"]
                f["wall_ms"] = e.get("duration_ms")
            elif ev == "test:fail":
                f["outcome"] = "error"
                f["error"] = e.get("error")
                tests[f"{fname} (file error)"] = "error"
            elif ev == "test:pass":
                f["outcome"] = "passed"
            continue
        if e.get("nesting", 0) == 0 and ev == "test:complete":
            fname = rel(e.get("file"))
            p5[fname] = p5.get(fname, 0.0) + float(e.get("duration_ms") or 0) / 1000.0
        if ev in ("test:pass", "test:fail") and e.get("type") != "suite":
            key = (rel(e.get("file")), e.get("line"), e.get("column"), e.get("name"))
            n = seen.get(key, 0)
            seen[key] = n + 1
            tid = f"{key[0]}:{key[1]}:{key[2]}:{key[3]}#{n}"
            if ev == "test:pass":
                tests[tid] = "skipped" if (e.get("skip") or e.get("todo")) else "passed"
            else:
                tests[tid] = "skipped" if e.get("todo") else "failed"
    flist = []
    for fname in order:
        f = files[fname]
        f["p5_s"] = p5.get(fname, 0.0)
        if mode == "process":
            f["wall_s"] = (f["wall_ms"] / 1000.0) if f.get("wall_ms") is not None else None
            f["p4_s"] = None if f["wall_s"] is None else f["wall_s"] - f["p5_s"]
            if f.get("dequeue_t") is not None and f.get("complete_t") is not None and f.get("wall_ms") is not None:
                f["clock_skew_ms"] = (f["complete_t"] - f["dequeue_t"]) - f["wall_ms"]
                f["skew_flag"] = abs(f["clock_skew_ms"]) > SKEW_MS
        flist.append(f)
    # files with tests but no file-level event (isolation none on Node 22 emits none for files with tests)
    for fname in sorted(set(p5) - set(order)):
        flist.append({"file": fname, "p5_s": p5[fname], "p4_s": 0.0 if mode == "none" else None})
    p5_sum = sum(p5.values())
    ph = {"p5": p5_sum, "p3": {"total": None}, "p4": None, "isolation": None, "notes": []}
    db = "UNKNOWN: not timed (--test-global-setup)" if global_setup else DB_NA
    if mode == "process":
        p4s = [f["p4_s"] for f in flist if f.get("p4_s") is not None]
        p4 = sum(p4s)
        firsts = sorted((f["dequeue_t"], f["file"]) for f in flist if f.get("dequeue_t") is not None)
        first = firsts[0][1] if firsts else None
        p4_first = next((f["p4_s"] for f in flist if f["file"] == first and f.get("p4_s") is not None), 0.0)
        start = (firsts[0][0] - launch_ms) / 1000.0 if (firsts and launch_ms is not None) else None
        ph.update({"p4": p4, "isolation": p4 - p4_first, "first_file": first})
        ph["p3"] = {"total": wall_s - p4 - p5_sum, "startup_to_first_file": start, "in_runner_db_setup": db}
        neg = [f["file"] for f in flist if f.get("p4_s") is not None and f["p4_s"] < 0]
        if neg:
            ph["notes"].append("negative phase 4 in: " + ", ".join(neg))
        skew = [f["file"] for f in flist if f.get("skew_flag")]
        if skew:
            ph["notes"].append(f"file wall and reporter clock differ by more than {SKEW_MS} ms in: " + ", ".join(skew))
    else:
        ph.update({"p4": 0.0, "isolation": 0.0, "p4_note": NONE_P4})
        ph["p3"] = {"total": wall_s - p5_sum, "startup_to_first_file": None,
                    "startup_note": "UNKNOWN: isolation none", "in_runner_db_setup": db}
    return {"files": flist, "tests": tests, "truncated": truncated, "phases": ph,
            "n_files": len({f.get("file") for f in flist}),
            "n_tests": sum(1 for t in tests if not t.endswith("(file error)"))}
