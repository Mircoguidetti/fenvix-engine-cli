"""Database lanes v1 end to end: real Vitest / Jest / node:test suites using node-postgres (`pg`) against a scratch
PostgreSQL 16 cluster shaped like a CI service (tests/dblanes_pg.py), run through `fenvix-run node` as a job would.
Cards from the eng review's section 3 (new-brain main-eng-review-dbl-v1-20261201.md).

Needs what tests/test_runner_node.py needs (Node 22+, detjs, npm with registry access) plus PostgreSQL 16 binaries;
without PostgreSQL the module is skipped with the reason.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from dblanes_pg import FIX, ROOT, pg, seed_job_db, workflow  # noqa: F401  (pg: fixture)
from test_runner_node import _detjs

WRAPPER = ROOT / "runner" / "fenvix-run"
SUITES = FIX

HELPER = {
    "vitest": ("import pg from 'pg';\nexport async function q(sql, params, url = process.env.DATABASE_URL, opts = {}) {\n"
               "  const c = new pg.Client({ connectionString: url, ...opts }); await c.connect();\n"
               "  try { return (await c.query(sql, params)).rows; } finally { await c.end(); }\n}\n"
               "// a real wait (timers are virtual under --det): the server sleeps\n"
               "export const sleep = (ms) => q('SELECT pg_sleep($1)', [ms / 1000]);\n"),
    "cjs": ("const pg = require('pg');\nasync function q(sql, params, url = process.env.DATABASE_URL, opts = {}) {\n"
            "  const c = new pg.Client({ connectionString: url, ...opts }); await c.connect();\n"
            "  try { return (await c.query(sql, params)).rows; } finally { await c.end(); }\n}\n"
            "const sleep = (ms) => q('SELECT pg_sleep($1)', [ms / 1000]); // a real wait (timers are virtual under --det)\nmodule.exports = { q, sleep, pg };\n"),
}
HEAD = {
    "vitest": "import { test, expect } from 'vitest'; import fs from 'node:fs'; import { q, sleep } from '../db.js';\n"
              "const check = (c, m) => expect(c, m).toBe(true);\n",
    "jest": "const fs = require('node:fs'); const { q, sleep } = require('../db.js');\nconst check = (c) => expect(c).toBe(true);\n",
    "node-test": "const { test } = require('node:test'); const assert = require('node:assert'); const fs = require('node:fs');\n"
                 "const { q, sleep } = require('../db.js');\nconst check = (c, m) => assert.ok(c, m);\n",
}


@pytest.fixture(scope="session")
def installed(tmp_path_factory):
    """Each runner's fixture project, `npm ci` once."""
    out = {}
    for r in ("vitest", "jest", "node-test"):
        d = tmp_path_factory.mktemp(f"dbl-{r}") / r
        shutil.copytree(SUITES / f"suite-{r}", d)
        p = subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=d, capture_output=True, text=True, timeout=900)
        assert p.returncode == 0, f"npm ci {r}:\n{p.stdout}\n{p.stderr}"
        out[r] = d
    return out


def project(installed, tmp: Path, runner: str, files: dict[str, str], extra: dict[str, str] | None = None) -> Path:
    """A project: the runner's installed fixture (node_modules linked), db.js, and tests/<name>.test.js per file
    (body = the async test body; `NAME` is the file's name)."""
    d = tmp / f"proj-{runner}"
    d.mkdir()
    base = installed[runner]
    for x in ("package.json", "package-lock.json"):
        shutil.copy(base / x, d / x)
    (d / "node_modules").symlink_to(base / "node_modules")
    (d / "db.js").write_text(HELPER["vitest" if runner == "vitest" else "cjs"])
    (d / "tests").mkdir()
    for name, body in files.items():
        (d / "tests" / f"{name}.test.js").write_text(
            HEAD[runner] + f"test('{name}', async () => {{\n{body.replace('NAME', name)}\n}}, 30000);\n")
    for name, text in (extra or {}).items():
        (d / name).write_text(text)
    return d


def job(pg, proj: Path, runner: str, db: str, tmp: Path, name: str, args=(), env_extra=None, dblanes=True,
        wf="pg_only.yml", wrapper_args=()):
    """One job through fenvix-run node. Returns (exit, summary, log)."""
    det, det_env = _detjs()
    out = tmp / name
    env = {"PATH": f"{pg.shim}:{os.environ.get('PATH', '/usr/bin:/bin')}", "HOME": str(tmp),
           "GITHUB_STEP_SUMMARY": str(tmp / f"{name}.md"), "FENVIX_CACHE_ROOT": str(tmp / f"cache-{name}"),
           "TMPDIR": str(tmp), "FENVIX_DETJS": det, **det_env, "DATABASE_URL": pg.url(db), "SEEN_DIR": str(tmp / "seen"),
           "JOBDBNAME": db, **(env_extra or {})}
    if dblanes:
        env.update(workflow(tmp / f"wf-{name}", wf, pg.published))
    (tmp / "seen").mkdir(exist_ok=True)
    argv = [sys.executable, str(WRAPPER), "node", "--project", str(proj), "--runner", runner, "--out", str(out),
            "--key", f"dbl/{name}", "--no-rerun", *wrapper_args, "--", *args]
    r = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=1200)
    s = json.loads((out / "summary.json").read_text()) if (out / "summary.json").exists() else {}
    return r.returncode, s, r.stdout + r.stderr


def serial(pg, proj, runner, db, tmp, name="serial", reset=None):
    """The reference: the same suite in one lane (--det-workers=1: E1 no, the job runs as today)."""
    if reset:
        reset()
    return job(pg, proj, runner, db, tmp, name, args=["--det-workers=1"])


def dbl(s):
    return s.get("database_lanes") or {}


def show(code, s, log):
    return f"exit {code}\ndatabase_lanes={json.dumps(dbl(s))[:3000]}\noutcomes={s.get('outcomes')}\n{log[-6000:]}"


def fresh(pg, db, *sql):
    pg.psql("template1", f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")
    seed_job_db(pg, db)
    for s in sql:
        pg.psql(db, s, user="app", pw="app_pw")


# ----------------------------------------------------------------------------------------------------------------- T10
@pytest.mark.parametrize("runner", ["vitest", "jest", "node-test"])
def test_t10_lane_address(pg, installed, tmp_path, runner):
    """protects: R3. fails_when: a lane sees the job db name, or the main process a lane name (Jest, Vitest,
    node:test). no_claim: config-file clients (lock, T8)."""
    fresh(pg, "t10db")
    body = ("const r = await q('SELECT current_database() AS d'); fs.writeFileSync(process.env.SEEN_DIR + '/NAME', r[0].d);"
            "check(r[0].d !== 't10db');")
    gs = {"vitest": ("vitest.config.js", "export default { test: { globalSetup: ['./gs.js'] } };\n", "gs.js",
                     "import fs from 'node:fs';\nexport default function () { fs.writeFileSync(process.env.SEEN_DIR + '/main', String(process.env.DATABASE_URL)); }\n"),
          "jest": ("jest.config.js", "module.exports = { globalSetup: './gs.js', testEnvironment: 'node' };\n", "gs.js",
                   "const fs = require('node:fs');\nmodule.exports = async () => { fs.writeFileSync(process.env.SEEN_DIR + '/main', String(process.env.DATABASE_URL)); };\n")}
    extra = {gs[runner][0]: gs[runner][1], gs[runner][2]: gs[runner][3]} if runner in gs else {}
    proj = project(installed, tmp_path, runner, {"a": body, "b": body, "c": body}, extra)
    code, s, log = job(pg, proj, runner, "t10db", tmp_path, "lanes", args=["--det-workers=3"])
    assert code == 0, show(code, s, log)
    assert dbl(s).get("used") and dbl(s).get("result") == "lanes", show(code, s, log)
    seen = {n: (tmp_path / "seen" / n).read_text() for n in ("a", "b", "c")}
    assert all(v.startswith("fenvix_lane_") for v in seen.values()), seen
    assert len(set(seen.values())) > 1, seen  # more than one lane, each on its own database
    if runner in gs:
        assert (tmp_path / "seen" / "main").read_text().endswith("/t10db"), "the main process must keep the job database"


# ----------------------------------------------------------------------------------------------------------------- T21
P7 = ("await q(\"INSERT INTO app_schema.fixed VALUES ('fixed')\"); await sleep(1500);"
      "const r = await q('SELECT count(*)::int AS n FROM app_schema.fixed'); await q('DELETE FROM app_schema.fixed');"
      "check(r[0].n === 1);")


def test_t21_founder_rule_vitest(pg, installed, tmp_path):
    """protects: the founder rule. fails_when: P7's shape as a real Vitest suite: lanes on one shared db go red; with
    v1 every reported outcome equals serial. no_claim: speed."""
    reset = lambda: fresh(pg, "t21db", "CREATE TABLE app_schema.fixed (k text PRIMARY KEY)")  # noqa: E731
    proj = project(installed, tmp_path, "vitest", {f"f{i}": P7 for i in range(4)})
    reset()
    cs, ss, ls = serial(pg, proj, "vitest", "t21db", tmp_path)
    assert cs == 0 and set(ss["outcomes"].values()) == {"passed"}, show(cs, ss, ls)
    reset()
    # lanes on one shared database (no database lanes: the job's workflow is not given, E2 no)
    cs2, ss2, ls2 = job(pg, proj, "vitest", "t21db", tmp_path, "shared", args=["--det-workers=4"], dblanes=False)
    assert cs2 != 0, "four lanes on one shared database must go red (P7): " + show(cs2, ss2, ls2)
    reset()
    code, s, log = job(pg, proj, "vitest", "t21db", tmp_path, "v1", args=["--det-workers=4"])
    assert dbl(s).get("used"), show(code, s, log)
    assert code == 0 and s["outcomes"] == ss["outcomes"], show(code, s, log)


# ----------------------------------------------------------------------------------------------------------------- T14
P19_FILES = {
    "0_z": "const r = await q('SELECT count(*)::int AS n FROM app_schema.users'); check(r[0].n === 1000);",
    "1_a": "await q('ALTER TABLE app_schema.tags ADD CONSTRAINT nsmall CHECK (n < 100)');",
    # B expects its insert to succeed: green in a lane without A's CHECK, red serially (P19: B fails on the CHECK)
    "2_b": "let ok = true; try { await q(\"INSERT INTO app_schema.tags VALUES ('b', 150)\"); } catch (e) { ok = false; } check(ok);",
    "3_e": "await q('INSERT INTO app_schema.src VALUES (7)');",
    "4_f": "await q('INSERT INTO app_schema.dst SELECT x FROM app_schema.src');",
    # H expects an empty dst: green in a lane without F's copy, red serially (P19: H dst=1)
    "5_h": "const r = await q('SELECT count(*)::int AS n FROM app_schema.dst'); check(r[0].n === 0);",
    "6_g": "const r = await q('SELECT count(*)::int AS n FROM app_schema.users'); check(r[0].n === 1000);",
}


def test_t14_chains(pg, installed, tmp_path):
    """protects: R11. fails_when: chains not in parallel, a non-chain file runs in a chain lane, or a reported outcome
    differs from serial (P16, P19 as real suites). no_claim: timing."""
    reset = lambda: fresh(pg, "t14db", "CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)",  # noqa: E731
                          "CREATE TABLE app_schema.src (x int)", "CREATE TABLE app_schema.dst (x int)")
    proj = project(installed, tmp_path, "vitest", P19_FILES)
    cs, ss, ls = serial(pg, proj, "vitest", "t14db", tmp_path, reset=reset)
    assert ss["outcomes"], show(cs, ss, ls)
    assert ss["outcomes"]["tests/2_b.test.js::2_b"] == "failed" and ss["outcomes"]["tests/5_h.test.js::5_h"] == "failed"
    reset()
    # one file per lane: R11 exercised independent of the planner's placement (the red-at-once path, a proven file
    # red: test_t14_chains_red_at_once)
    code, s, log = job(pg, proj, "vitest", "t14db", tmp_path, "v1", args=["--det-workers=7"])
    d = dbl(s)
    assert d.get("used") and d.get("chains"), show(code, s, log)
    assert d["result"] == "lanes + chains", show(code, s, log)
    assert s["outcomes"] == ss["outcomes"], show(code, s, log)
    assert code == cs == 1
    # the chain run: one lane per chain, all chains in one run, only chain files
    ct = tmp_path / "v1" / "dblanes" / "chain-trace.jsonl"
    head = json.loads(ct.read_text().split("\n", 1)[0])["meta"]
    assert [x for x in head["parallel"]["plan"]["lanes"] if x] == d["chains"]
    ran = {json.loads(x)["nodeid"].split("::")[0] for x in ct.read_text().splitlines()[1:] if '"type":"test"' in x}
    assert ran == {f for c in d["chains"] for f in c}


def test_t14_chains_red_at_once(pg, installed, tmp_path):
    """protects: R11 + R12 red at once (review amendment A1). fails_when: with a proven file red, a reported outcome
    of an unproven file is its lane outcome instead of its chain outcome (differs from serial), the chains do not run,
    or the job is not red. no_claim: timing."""
    reset = lambda: fresh(pg, "t14rdb", "CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)",  # noqa: E731
                          "CREATE TABLE app_schema.src (x int)", "CREATE TABLE app_schema.dst (x int)")
    # 7_r touches no table and fails on its own assertion: proven and red, in lanes and serially
    files = {**P19_FILES,
             "7_r": "const r = await q('SELECT 1 AS n'); check(r[0].n === 2);"}
    proj = project(installed, tmp_path, "vitest", files)
    cs, ss, ls = serial(pg, proj, "vitest", "t14rdb", tmp_path, reset=reset)
    assert ss["outcomes"]["tests/7_r.test.js::7_r"] == "failed", show(cs, ss, ls)
    assert ss["outcomes"]["tests/2_b.test.js::2_b"] == "failed" and ss["outcomes"]["tests/5_h.test.js::5_h"] == "failed"
    reset()
    code, s, log = job(pg, proj, "vitest", "t14rdb", tmp_path, "v1", args=["--det-workers=8"])
    d = dbl(s)
    assert d.get("used") and "tests/7_r.test.js" in d.get("proven", []), show(code, s, log)
    assert d.get("chains") and d["result"].startswith("lanes + chains (a proven file failed"), show(code, s, log)
    assert s["outcomes"] == ss["outcomes"], show(code, s, log)
    assert code == cs == 1


# ------------------------------------------------------------------------------------------------------------------ T8
def test_t8_drop_by_name_refused(pg, installed, tmp_path):
    """protects: R2.2. fails_when: a setup that drops the job db by name succeeds."""
    fresh(pg, "t8db")
    body = ("let err = null; try { await q('DROP DATABASE IF EXISTS t8db WITH (FORCE)'); } "
            "catch (e) { err = e; } check(err !== null);")
    proj = project(installed, tmp_path, "vitest", {"drop": body, "other": "await q('SELECT 1');"})
    code, s, log = job(pg, proj, "vitest", "t8db", tmp_path, "v1", args=["--det-workers=2"])
    assert dbl(s).get("used"), show(code, s, log)
    assert pg.psql("t8db", "SELECT count(*) FROM app_schema.users") == "1000"
    assert code == 0, show(code, s, log)


def test_t8_hard_coded_job_name(pg, installed, tmp_path):
    """protects: R12/R8. fails_when: a hard-coded job-name test (red record, R8 refused line) is reported from the lane
    run instead of R6."""
    fresh(pg, "t8db")
    body = ("const u = new URL(process.env.DATABASE_URL); u.pathname = '/t8db';"
            "const r = await q('SELECT 1 AS one', [], u.toString()); check(r[0].one === 1);")
    proj = project(installed, tmp_path, "vitest", {"hard": body, "other": "await q('SELECT 1');"})
    code, s, log = job(pg, proj, "vitest", "t8db", tmp_path, "v1", args=["--det-workers=2"])
    d = dbl(s)
    assert d.get("used") and d.get("result", "").startswith("one lane") and "refused" in d["result"], show(code, s, log)
    assert code == 0 and set(s["outcomes"].values()) == {"passed"}, show(code, s, log)


# ----------------------------------------------------------------------------------------------------------------- T18
def test_t18_teardown_failure_stays_red(pg, installed, tmp_path):
    """protects: R12. fails_when: a lane red of an unproven file plus a coverage threshold or teardown failure ends
    green."""
    fresh(pg, "t18db", "CREATE TABLE app_schema.t (x int)")
    extra = {"vitest.config.js": "export default { test: { globalSetup: ['./gs.js'] } };\n",
             "gs.js": "export default function () { return () => { throw new Error('teardown failed'); }; }\n"}
    files = {"1_w": "await q('INSERT INTO app_schema.t VALUES (1)');",
             "2_r": "const r = await q('SELECT count(*)::int AS n FROM app_schema.t'); check(r[0].n === 1);"}
    proj = project(installed, tmp_path, "vitest", files, extra)
    code, s, log = job(pg, proj, "vitest", "t18db", tmp_path, "v1", args=["--det-workers=2"])
    assert dbl(s).get("used"), show(code, s, log)
    assert code != 0, show(code, s, log)


def test_t18_role_collision_goes_r6(pg, installed, tmp_path):
    """fails_when: a proven file red only from T19's role collision is reported red instead of R6."""
    fresh(pg, "t18db")
    body = "await q('CREATE ROLE t18_role'); await sleep(3000); await q('DROP ROLE t18_role');"
    proj = project(installed, tmp_path, "vitest", {"r1": body, "r2": body})
    code, s, log = job(pg, proj, "vitest", "t18db", tmp_path, "v1", args=["--det-workers=2"])
    d = dbl(s)
    assert d.get("used") and d.get("result", "").startswith("one lane"), show(code, s, log)
    assert code == 0 and set(s["outcomes"].values()) == {"passed"}, show(code, s, log)
    assert pg.psql("template1", "SELECT count(*) FROM pg_roles WHERE rolname = 't18_role'") == "0"


# ----------------------------------------------------------------------------------------------------------------- T19
def test_t19_chains_creating_one_role(pg, installed, tmp_path):
    """protects: R5 for chains. fails_when: two chains creating one role are reported (as a chain result instead of
    R6). no_claim: a chain over max_connections (53300 is an R8 class: T15)."""
    fresh(pg, "t19db", "CREATE TABLE app_schema.ta (x int)")
    files = {
        "1_x1": "await q('INSERT INTO app_schema.ta VALUES (1)');",
        # x2 reads ta; with x1's row (serial order, or its chain) it holds role t19_role for 4 s
        "2_x2": "const r = await q('SELECT count(*)::int AS n FROM app_schema.ta');"
                "if (r[0].n > 0) { await q('CREATE ROLE t19_role'); await sleep(4000); await q('DROP ROLE t19_role'); }",
        # y2 touches no table; in a lane database it is marked by a 57014 line (R8: unproven, its own chain); it holds
        # the same role for 4 s
        "3_y2": "const d = (await q('SELECT current_database() AS d'))[0].d;"
                "if (d.startsWith('fenvix_lane_')) { try { await q(\"SET statement_timeout = '10ms'; SELECT pg_sleep(0.2)\"); } catch (e) { /* expected */ } }"
                "await sleep(300); await q('CREATE ROLE t19_role'); await sleep(4000); await q('DROP ROLE t19_role');",
    }
    proj = project(installed, tmp_path, "vitest", files)
    code, s, log = job(pg, proj, "vitest", "t19db", tmp_path, "v1", args=["--det-workers=3"])
    d = dbl(s)
    assert d.get("used"), show(code, s, log)
    assert d.get("chains") and len(d["chains"]) == 2, show(code, s, log)
    assert d.get("result", "").startswith("one lane"), show(code, s, log)
    assert code == 0 and set(s["outcomes"].values()) == {"passed"}, show(code, s, log)


# ----------------------------------------------------------------------------------------------------------------- T22
def test_t22_jest_env_teardown_window(pg, installed, tmp_path):
    """protects: R10 windows. fails_when: a Jest custom environment whose teardown writes a table that a later file of
    another lane reads leaves that file proven."""
    fresh(pg, "t22db", "CREATE TABLE app_schema.envlog (f text)")
    env_js = ("const { TestEnvironment } = require('jest-environment-node');\nconst pg = require('pg');\n"
              "module.exports = class extends TestEnvironment {\n  async teardown() {\n"
              "    if (this.global.__file === '1_a') { const c = new pg.Client({ connectionString: process.env.DATABASE_URL });"
              " await c.connect(); await c.query(\"INSERT INTO app_schema.envlog VALUES ('a')\"); await c.end(); }\n"
              "    await super.teardown();\n  }\n};\n")
    files = {"1_a": "globalThis.__file = 'NAME'; await q('SELECT 1');",
             # b expects no env row: green in its own lane, red serially (a's teardown wrote one)
             "2_b": "const r = await q('SELECT count(*)::int AS n FROM app_schema.envlog'); check(r[0].n === 0);"}
    extra = {"jest.config.js": "module.exports = { testEnvironment: './env.js' };\n", "env.js": env_js}
    proj = project(installed, tmp_path, "jest", files, extra)
    # the file sets the environment's global marker through the environment's global object
    (proj / "tests" / "1_a.test.js").write_text(HEAD["jest"] + "test('1_a', async () => { globalThis.__file = '1_a'; await q('SELECT 1'); });\n")
    reset = lambda: fresh(pg, "t22db", "CREATE TABLE app_schema.envlog (f text)")  # noqa: E731
    cs, ss, ls = serial(pg, proj, "jest", "t22db", tmp_path, reset=reset)
    reset()
    code, s, log = job(pg, proj, "jest", "t22db", tmp_path, "v1", args=["--det-workers=2"])
    d = dbl(s)
    assert d.get("used"), show(code, s, log)
    assert "tests/2_b.test.js" in d.get("unproven", []), show(code, s, log)
    assert s["outcomes"] == ss["outcomes"], show(code, s, log) + "\nSERIAL " + show(cs, ss, ls)


def test_t22_vitest_environment_before_enter(pg, installed, tmp_path):
    """fails_when: Vitest environment code before `enter` sees a lane database (it must meet the locked job database:
    R8 -> R6)."""
    fresh(pg, "t22db")
    env_js = ("import pg from 'pg'; import fs from 'node:fs';\nexport default { name: 'dbenv', viteEnvironment: 'ssr', transformMode: 'ssr',\n"
              "  async setup() { const c = new pg.Client({ connectionString: process.env.DATABASE_URL });\n"
              "    try { await c.connect(); const r = await c.query('SELECT current_database() AS d');"
              " fs.appendFileSync(process.env.SEEN_DIR + '/env', r.rows[0].d + '\\n'); await c.end(); }\n"
              "    catch (e) { fs.appendFileSync(process.env.SEEN_DIR + '/env', 'refused\\n'); throw e; }\n"
              "    return { teardown() {} }; } };\n")
    extra = {"vitest.config.js": "export default { test: { environment: './env.js' } };\n", "env.js": env_js}
    proj = project(installed, tmp_path, "vitest", {"a": "await q('SELECT 1');", "b": "await q('SELECT 1');"}, extra)
    code, s, log = job(pg, proj, "vitest", "t22db", tmp_path, "v1", args=["--det-workers=2"])
    d = dbl(s)
    seen = (tmp_path / "seen" / "env").read_text().split()
    assert not any(x.startswith("fenvix_lane_") for x in seen), seen
    assert d.get("used") and d.get("result", "").startswith("one lane"), show(code, s, log)
    assert code == 0, show(code, s, log)


# ----------------------------------------------------------------------------------------------------------------- T23
LANE_ONLY = "const inLane = (await q('SELECT current_database() AS d'))[0].d.startsWith('fenvix_lane_');"


def test_t23_timeouts_go_r6(pg, installed, tmp_path):
    """protects: R10 proven. fails_when: a slow query near a 1 s test timeout under 4 lanes, a connect timeout, or a
    driver query timeout is reported red from the lane run instead of R6."""
    fresh(pg, "t23db")
    head = "import { test, expect } from 'vitest'; import { q } from '../db.js';\n"
    files = {
        "slow": head + "test('slow', async () => { " + LANE_ONLY + " await q('SELECT pg_sleep($1)', [inLane ? 1.5 : 0.01]); }, 1000);\n",
        "conn": head + "test('conn', async () => { " + LANE_ONLY + " if (inLane) await q('SELECT 1', [], 'postgres://u:p@192.0.2.250:5432/x', { connectionTimeoutMillis: 300 }); });\n",
        "drv": head + "test('drv', async () => { " + LANE_ONLY + " await q('SELECT pg_sleep($1)', [inLane ? 1 : 0], undefined, { query_timeout: 200 }); });\n",
        "ok": head + "test('ok', async () => { await q('SELECT 1'); });\n",
    }
    proj = project(installed, tmp_path, "vitest", {})
    for n, t in files.items():
        (proj / "tests" / f"{n}.test.js").write_text(t)
    code, s, log = job(pg, proj, "vitest", "t23db", tmp_path, "v1", args=["--det-workers=4"])
    d = dbl(s)
    assert d.get("used") and d.get("result", "").startswith("one lane"), show(code, s, log)
    assert code == 0 and set(s["outcomes"].values()) == {"passed"}, show(code, s, log)


@pytest.mark.parametrize("runner", ["vitest", "jest"])
def test_t23_expect_failure_red_at_once(pg, installed, tmp_path, runner):
    """fails_when: a real `expect` failure in a database file is not reported red at once."""
    fresh(pg, "t23db")
    proj = project(installed, tmp_path, runner, {"a": "const r = await q('SELECT 1 AS one'); expect(r[0].one).toBe(2);",
                                                 "b": "await q('SELECT 1');"})
    code, s, log = job(pg, proj, runner, "t23db", tmp_path, "v1", args=["--det-workers=2"])
    d = dbl(s)
    assert d.get("used") and d.get("result", "").startswith("lanes (a proven file failed"), show(code, s, log)
    assert code == 1 and s["outcomes"]["tests/a.test.js::a"] == "failed", show(code, s, log)


@pytest.mark.parametrize("runner", ["vitest", "jest"])
def test_t23_resolves_wrapper_is_not_an_assertion(pg, installed, tmp_path, runner):
    """protects: R10 proven, amendment A3 (code review 1, B4). fails_when: a driver timeout inside
    `await expect(q(...)).resolves` (Vitest/Jest wrap the rejection in an AssertionError / JestAssertionError) is
    reported red at once from the lane run on a suite that passes serially."""
    fresh(pg, "t23rdb")
    files = {"res": LANE_ONLY + " await expect(q('SELECT pg_sleep($1)', [inLane ? 1 : 0], undefined, { query_timeout: 200 }))"
                    ".resolves.toBeDefined();",
             "ok": "await q('SELECT 1');"}
    proj = project(installed, tmp_path, runner, files)
    code, s, log = job(pg, proj, runner, "t23rdb", tmp_path, "v1", args=["--det-workers=2"])
    d = dbl(s)
    assert d.get("used"), show(code, s, log)
    assert "tests/res.test.js" in d.get("unproven", []), show(code, s, log)
    assert code == 0 and set(s["outcomes"].values()) == {"passed"}, show(code, s, log)


@pytest.mark.parametrize("runner", ["vitest", "jest"])
def test_t14_chain_args_keep_option_values(pg, installed, tmp_path, runner):
    """protects: R11 (code review 1, I4). fails_when: the chain run drops the value of an option the job passes as a
    separate argument (`--testTimeout 30000`), so the chain run breaks and the job goes to R6 instead of chains."""
    reset = lambda: fresh(pg, "t14adb", "CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)",  # noqa: E731
                          "CREATE TABLE app_schema.src (x int)", "CREATE TABLE app_schema.dst (x int)")
    proj = project(installed, tmp_path, runner, P19_FILES)
    cs, ss, ls = serial(pg, proj, runner, "t14adb", tmp_path, reset=reset)
    reset()
    code, s, log = job(pg, proj, runner, "t14adb", tmp_path, "v1", args=["--det-workers=7", "--testTimeout", "30000"])
    d = dbl(s)
    assert d.get("chains") and d.get("result") == "lanes + chains", show(code, s, log)
    assert s["outcomes"] == ss["outcomes"] and code == cs == 1, show(code, s, log)


def test_t14_vitest_positional_filter_keeps_chains(pg, installed, tmp_path):
    """protects: R11 speed (code review 2, N2). fails_when: a Vitest job with a positional file filter (`tests/`) sends
    its chain run every matching file, so the chain check fails and the job pays R6 instead of chains."""
    reset = lambda: fresh(pg, "t14fdb", "CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)",  # noqa: E731
                          "CREATE TABLE app_schema.src (x int)", "CREATE TABLE app_schema.dst (x int)")
    proj = project(installed, tmp_path, "vitest", P19_FILES)
    cs, ss, ls = serial(pg, proj, "vitest", "t14fdb", tmp_path, reset=reset)
    reset()
    code, s, log = job(pg, proj, "vitest", "t14fdb", tmp_path, "v1", args=["--det-workers=7", "tests/"])
    d = dbl(s)
    assert d.get("chains") and d.get("result") == "lanes + chains", show(code, s, log)
    assert s["outcomes"] == ss["outcomes"] and code == cs == 1, show(code, s, log)


def test_t23_child_process_connection_counts(pg, installed, tmp_path):
    """protects: R10 proven (code review 1, I6). fails_when: a file whose database traffic goes through a connection
    its own process did not open (a child process) and that fails without an assertion stays proven."""
    fresh(pg, "t23cdb")
    child = ("const pg = require('pg'); const c = new pg.Client({ connectionString: process.env.DATABASE_URL }); "
             "c.connect().then(() => c.query('SELECT count(*) FROM app_schema.users')).then(() => c.end())")
    files = {"child": "const { execFileSync } = await import('node:child_process'); "
                      f"execFileSync(process.execPath, ['-e', {json.dumps(child)}], {{ cwd: process.cwd() }}); "
                      "throw new Error('boom after the child');",
             "ok": "await q('SELECT 1');"}
    proj = project(installed, tmp_path, "vitest", files)
    code, s, log = job(pg, proj, "vitest", "t23cdb", tmp_path, "v1", args=["--det-workers=2"])
    d = dbl(s)
    assert d.get("used"), show(code, s, log)
    assert "tests/child.test.js" in d.get("unproven", []), show(code, s, log)
    assert code == 1 and s["outcomes"]["tests/child.test.js::child"] == "failed", show(code, s, log)


def test_declared_limits_next_to_the_proof(pg, installed, tmp_path):
    """protects: S4, S6, S7 ("declared limits shown next to the proof"). fails_when: a job that ran with database lanes
    has no S4, S6 and S7 lines next to the proof in summary.json and in the step summary."""
    fresh(pg, "dldb")
    proj = project(installed, tmp_path, "vitest", {"a": "await q('SELECT 1');", "b": "await q('SELECT 2');"})
    code, s, log = job(pg, proj, "vitest", "dldb", tmp_path, "v1", args=["--det-workers=2"])
    assert dbl(s).get("used") and code == 0, show(code, s, log)
    lim = s.get("declared_limits") or []
    for tag in ("S4:", "S6:", "S7:"):
        assert any(x.startswith(tag) for x in lim), (tag, lim)
    assert "proof" in s and list(s).index("declared_limits") == list(s).index("proof") + 1, list(s)
    md = (tmp_path / "v1.md").read_text()
    assert "Declared limits" in md and all(x in md for x in lim), md[-2000:]


def test_declared_limit_a2_container_job(pg, installed, tmp_path):
    """protects: amendment A2. fails_when: a job that runs in a container runs one lane without the A2 line next to its
    proof."""
    fresh(pg, "dladb")
    proj = project(installed, tmp_path, "vitest", {"a": "await q('SELECT 1');", "b": "await q('SELECT 2');"})
    code, s, log = job(pg, proj, "vitest", "dladb", tmp_path, "v1", args=["--det-workers=2"], wf="pg_container.yml")
    assert not dbl(s).get("used") and code == 0, show(code, s, log)
    lim = s.get("declared_limits") or []
    assert len(lim) == 1 and lim[0].startswith("A2:"), lim
    assert lim[0] in (tmp_path / "v1.md").read_text()


# ----------------------------------------------------------------------------------------------------------------- T24
def test_t24_superuser_bypass_unproven(pg, installed, tmp_path):
    """protects: E9, R8 S6. fails_when: a superuser SET log_statement = 'none' (or set_config), then SET track_counts =
    off and a read, leaves the file proven. no_claim: function bodies, S7."""
    fresh(pg, "t24db", "CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)")
    files = {"1_w": "await q(\"INSERT INTO app_schema.tags VALUES ('w', 1)\");",
             "2_s": "await q(\"SET log_statement = 'none'; SET track_counts = off; SELECT count(*) FROM app_schema.tags\");",
             "3_c": "await q(\"SELECT set_config('log_statement', 'none', false); SET track_counts = off; SELECT count(*) FROM app_schema.tags\");"}
    proj = project(installed, tmp_path, "vitest", files)
    # S6 is a switch (amendment A4): T24 runs with it on
    code, s, log = job(pg, proj, "vitest", "t24db", tmp_path, "v1", args=["--det-workers=3"], wrapper_args=["--db-strict"])
    d = dbl(s)
    assert d.get("used") and d.get("strict"), show(code, s, log)
    assert {"tests/2_s.test.js", "tests/3_c.test.js"} <= set(d.get("unproven", [])), show(code, s, log)
    assert code == 0, show(code, s, log)
    assert any("CI job log" in x for x in s.get("declared_limits", [])), s.get("declared_limits")


def test_s6_off_by_default_e2e(pg, installed, tmp_path):
    """protects: amendment A4. fails_when: without --db-strict the statements are logged and watched (S6 on), or the
    read-hiding cases are not a declared limit next to the proof; with FENVIX_DB_STRICT=1 S6 is on."""
    fresh(pg, "s6edb", "CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)")
    files = {"1_w": "await q(\"INSERT INTO app_schema.tags VALUES ('w', 1)\");",
             "2_s": "await q(\"SET log_statement = 'none'; SET track_counts = off; SELECT count(*) FROM app_schema.tags\");"}
    proj = project(installed, tmp_path, "vitest", files)
    code, s, log = job(pg, proj, "vitest", "s6edb", tmp_path, "off", args=["--det-workers=2"])
    d = dbl(s)
    assert d.get("used") and not d.get("strict") and code == 0, show(code, s, log)
    assert "tests/2_s.test.js" not in d.get("unproven", []), show(code, s, log)
    lim = s.get("declared_limits", [])
    assert any(x.startswith("S6:") and "--db-strict" in x and "track_counts" in x for x in lim), lim
    assert not any("CI job log" in x for x in lim), lim
    fresh(pg, "s6edb", "CREATE TABLE app_schema.tags (name text PRIMARY KEY, n int)")
    code, s, log = job(pg, proj, "vitest", "s6edb", tmp_path, "on", args=["--det-workers=2"],
                       env_extra={"FENVIX_DB_STRICT": "1"})
    d = dbl(s)
    assert d.get("used") and d.get("strict") and "tests/2_s.test.js" in d.get("unproven", []), show(code, s, log)
