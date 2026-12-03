"""Amendment N1 tests (item 8): `python3 -m unittest -v` in harness/target20/. No network.

T20_CACHE points at a temporary folder before yamlpick is imported; every raw read goes through a stub Repo.get (a
dict of files). Each test carries a card:
  protects   - the result it checks, with its evidence URL
  fails_when - any other result
  no_claim   - Postgres detection, durations, and the amendment's item 10 known gaps
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["T20_CACHE"] = tempfile.mkdtemp(prefix="t20-cache-")
sys.path.insert(0, HERE)
import yamlpick as Y  # noqa: E402

REPO, SHA, WF = "o/r", "0" * 40, ".github/workflows/ci.yml"
NO_CLAIM = "Postgres detection, durations, the item 10 known gaps"


def card(protects, fails_when="any other result"):
    return f"protects: {protects}; fails_when: {fails_when}; no_claim: {NO_CLAIM}"


class StubRepo(Y.Repo):
    """Repo whose raw reads come from a dict; `asked` records every path read."""

    def __init__(self, files, kept=None):
        super().__init__(REPO, SHA, sorted(files) if kept is None else kept)
        self.files = files
        self.asked = []

    def get(self, path):
        self.asked.append(path)
        return self.files.get(path)


def workflow(run, matrix=None, wd=None, env=None, job_wd=None):
    """A push workflow with one job: a postgres service and one run step (block scalar, so quotes stay literal)."""
    l = ["name: ci", "on:", "  push:", "    branches: [main]", "jobs:", "  test:", "    runs-on: ubuntu-latest"]
    if job_wd:
        l += ["    defaults:", "      run:", f"        working-directory: {job_wd}"]
    if matrix:
        l += ["    strategy:", "      matrix:"] + [f"        {k}: {v}" for k, v in matrix.items()]
    l += ["    services:", "      postgres:", "        image: postgres:16", "    steps:",
          "      - uses: actions/checkout@v4", "      - name: test"]
    if wd:
        l.append(f"        working-directory: {wd}")
    if env:
        l += ["        env:"] + [f"          {k}: {v}" for k, v in env.items()]
    l += ["        run: |", f"          {run}"]
    return "\n".join(l) + "\n"


def step_url(text, run):
    n = next(i for i, x in enumerate(text.splitlines(), 1) if x.strip() == run)
    return f"{Y.raw_url(REPO, SHA, WF)}#L{n}"


def pick(files, kept=None):
    r = StubRepo(files, kept)
    return r, r.pick("main")


def pkg(scripts):
    import json
    return json.dumps({"name": "app", "private": True, "scripts": scripts}, indent=2) + "\n"


# --------------------------------------------------------------------------- item 1: node:test detection
NODE_TEST = {
    "P1": "node --test --test-reporter=spec test/db/",
    "P2": "node --experimental-test-coverage --test 'src/**/*.test.js'",
    "P3": "tsx --test src/**/*.test.ts",
    "P4": "node --import tsx --test test/*.test.ts",
    "P5a": "find test -name '*.test.mjs' | xargs node --test",
    "P5b": 'glob -c "node --test" "test/**/*.test.js"',
    "P8a": "node --test-concurrency 1 --test",
    "P8b": "node --test-reporter spec --test",
    "P8c": "tsx --tsconfig x.json --test",
    "P8d": "node --watch-path src --test",
}


class NodeTestRunner(unittest.TestCase):
    pass


def _make_direct(name, run):
    def t(self):
        text = workflow(run)
        _, p = pick({WF: text})
        self.assertIsNotNone(p, "no pick")
        self.assertEqual(p["runner"], "node:test")
        self.assertTrue(p["jobs"][0]["evidence"]["runner"][0].startswith(step_url(text, run) + " "),
                        p["jobs"][0]["evidence"]["runner"])
    t.__doc__ = card(f"{name} `{run}` = runner node:test, evidence {WF}#L<step line>")
    return t


for _n, _r in NODE_TEST.items():
    setattr(NodeTestRunner, f"test_{_n}", _make_direct(_n, _r))


class NodeTestWrappers(unittest.TestCase):
    def test_P6_pnpm_script(self):
        text = workflow("pnpm test")
        _, p = pick({WF: text, "package.json": pkg({"test": "node --test"})})
        self.assertIsNotNone(p)
        self.assertEqual(p["runner"], "node:test")
        tr = p["jobs"][0]["evidence"]["runner"]
        self.assertEqual(len(tr), 2, tr)
        self.assertTrue(tr[0].startswith(step_url(text, "pnpm test")))
        self.assertTrue(tr[1].startswith(Y.raw_url(REPO, SHA, "package.json") + "#L5 test: node --test"), tr)
    test_P6_pnpm_script.__doc__ = card("P6 step `pnpm test`, script test = `node --test` = node:test; trail = step + "
                                       "package.json#L5 (hop 1)")

    def test_P7_node_run(self):
        text = workflow("node --run test")
        _, p = pick({WF: text, "package.json": pkg({"test": "node --test"})})
        self.assertIsNotNone(p)
        self.assertEqual(p["runner"], "node:test")
        tr = p["jobs"][0]["evidence"]["runner"]
        self.assertEqual(len(tr), 2, tr)
        self.assertTrue(tr[1].startswith(Y.raw_url(REPO, SHA, "package.json") + "#L5 node --run test: node --test"), tr)
    test_P7_node_run.__doc__ = card("P7 step `node --run test`, script test = `node --test` = node:test; trail hop "
                                    "`node --run test` at package.json#L5")

    def test_N1_cargo_test(self):
        _, p = pick({WF: workflow("npm test"), "package.json": pkg({"test": "cargo test --test db_integration"})})
        self.assertTrue(p is None or p["runner"] != "node:test", p and p["runner"])
    test_N1_cargo_test.__doc__ = card("N1 script `cargo test --test db_integration` is not node:test (regression "
                                      "guard, passes before N1 by design)")

    def test_N2_node_script_arg(self):
        _, p = pick({WF: workflow("node scripts/seed.js --test")})
        self.assertTrue(p is None or p["runner"] != "node:test", p and p["runner"])
    test_N2_node_script_arg.__doc__ = card("N2 `node scripts/seed.js --test` is not node:test (regression guard, "
                                           "passes before N1 by design)")


# --------------------------------------------------------------------------- item 3: ci_parallel for node:test
PARALLEL = [
    ("concurrency_eq_1", "node --test-concurrency=1 --test test/", None, "no", None),
    ("concurrency_space_1", "node --test-concurrency 1 --test", None, "no", None),
    ("isolation_eq_none", "node --test-isolation=none --test test/", None, "no", None),
    ("shard_axis", "node --test --test-shard=${{ matrix.shard }}/4", {"shard": "[1, 2, 3, 4]"}, "yes", ["shard"]),
    # W2-8 founder 2026-12-03 (T3): a matrix of shards that each run one serial process counts as serial today
    ("shard_axis_and_concurrency_1", "node --test --test-concurrency=1 --test-shard=${{ matrix.shard }}/4",
     {"shard": "[1, 2, 3, 4]"}, "no", ["shard"]),
    ("shard_cmd_axis_idx", "node --test --test-shard=${{ matrix.idx }}/4", {"idx": "[1, 2, 3, 4]"}, "yes", ["idx"]),
    ("concurrency_quoted_1", 'node --test-concurrency="1" --test test/', None, "no", None),
    ("isolation_space_none", "node --test-isolation none --test test/", None, "no", None),
    ("plain", "node --test", None, "yes", None),
]


class NodeTestParallel(unittest.TestCase):
    pass


def _make_par(name, run, matrix, want, axes):
    def t(self):
        text = workflow(run, matrix=matrix)
        r, p = pick({WF: text})
        self.assertIsNotNone(p, "no pick")
        self.assertEqual(p["runner"], "node:test")
        val, evid = Y.parallel_of(p, r)[:2]
        self.assertEqual(val, want, evid)
        self.assertIn(step_url(text, run), evid)
        if axes is not None:
            self.assertEqual(p["jobs"][0]["matrix"]["shard_axes"], axes)
        if name == "plain":
            self.assertIn("node:test default concurrency", evid)
    t.__doc__ = card(f"`{run}`{' with matrix ' + str(matrix) if matrix else ''} = ci_parallel {want}"
                     f"{' (shard axes ' + str(axes) + ')' if axes else ''}, evidence {WF}#L<step line>")
    return t


for _n, _r, _m, _w, _a in PARALLEL:
    setattr(NodeTestParallel, f"test_{_n}", _make_par(_n, _r, _m, _w, _a))


# --------------------------------------------------------------------------- item 9: serial-today filter
import json  # noqa: E402
import shutil  # noqa: E402
from unittest import mock  # noqa: E402

import pipeline as P  # noqa: E402
import reader as R  # noqa: E402
import rules as RL  # noqa: E402


def line_url(path, text, needle):
    n = next(i for i, x in enumerate(text.splitlines(), 1) if needle in x)
    return f"{Y.raw_url(REPO, SHA, path)}#L{n}"


VITEST, JEST, PYTEST = "npx vitest run", "npx jest", "pytest tests/"


def vcfg(body):
    return "import { defineConfig } from 'vitest/config'\nexport default defineConfig({\n  test: {\n" + body + "  },\n})\n"


# (name, run, extra files, workflow kwargs, value, dropped, evidence (path, needle) or None = the step line, guard)
VALUES = [
    ("vitest_fileParallelism_false", VITEST, {"vitest.config.ts": vcfg("    fileParallelism: false,\n")}, {},
     "no", False, ("vitest.config.ts", "fileParallelism"), False),
    ("vitest_environment_node", VITEST, {"vitest.config.ts": vcfg("    environment: 'node',\n")}, {},
     "yes", True, None, False),
    ("jest_config_maxWorkers_1", JEST, {"jest.config.js": "module.exports = {\n  maxWorkers: 1,\n};\n"}, {},
     "no", False, ("jest.config.js", "maxWorkers"), False),
    ("jest_package_json_testEnvironment", JEST,
     {"package.json": '{\n  "name": "app",\n  "private": true,\n  "jest": {"testEnvironment": "node"}\n}\n'}, {},
     "yes", True, None, False),
    ("pytest_ini_addopts_n_auto", PYTEST, {"pytest.ini": "[pytest]\naddopts = -n auto\n"}, {},
     "yes", True, ("pytest.ini", "addopts"), False),
    ("pyproject_addopts_list_n_4", PYTEST, {"pyproject.toml": '[tool.pytest.ini_options]\naddopts = ["-n", "4"]\n'}, {},
     "yes", True, ("pyproject.toml", "addopts"), False),
    ("env_PYTEST_ADDOPTS_n_auto", PYTEST, {}, {"env": {"PYTEST_ADDOPTS": "-n auto"}}, "yes", True, None, False),
    ("pytest_n_0", "pytest -n 0 tests/", {}, {}, "no", False, None, False),
    ("pytest_n_1", "pytest -n 1 tests/", {}, {}, "no", False, None, False),
    ("pytest_ini_addopts_n_0", PYTEST, {"pytest.ini": "[pytest]\naddopts = -n 0\n"}, {},
     "no", False, ("pytest.ini", "addopts"), False),
    ("xargs_n_1_pytest", "find tests -name 'test_*.py' | xargs -n 1 pytest", {}, {}, "no", False, None, False),
    ("pytest_pipe_head_n_50", "pytest tests/ | head -n 50", {}, {}, "no", False, None, False),
    ("vitest_maxWorkers_ci_ternary", VITEST, {"vitest.config.ts": vcfg("    maxWorkers: process.env.CI ? 1 : 4,\n")}, {},
     "no", False, ("vitest.config.ts", "maxWorkers"), False),
    ("vitest_fileParallelism_not_ci", VITEST, {"vitest.config.ts": vcfg("    fileParallelism: !process.env.CI,\n")}, {},
     "no", False, ("vitest.config.ts", "fileParallelism"), False),
    ("vitest_maxWorkers_math_min", VITEST,
     {"vitest.config.ts": vcfg("    maxWorkers: Math.min(4, os.cpus().length),\n")}, {},
     "unknown", True, ("vitest.config.ts", "maxWorkers"), False),
    ("vitest_maxWorkers_50_percent", VITEST, {"vitest.config.ts": vcfg("    maxWorkers: '50%',\n")}, {},
     "yes", True, None, False),
    ("pytest_n_shell_var", "pytest -n $WORKERS tests/", {}, {}, "unknown", True, None, False),
    ("pytest_n_matrix_expr", "pytest -n ${{ matrix.w }} tests/", {}, {"matrix": {"w": "[2, 4]"}},
     "unknown", True, None, False),
    ("jest_maxWorkers_var", "npx jest --maxWorkers=${VAR}", {}, {}, "unknown", True, None, False),
    ("vitest_nested_singleThread", VITEST,
     {"vitest.config.ts": vcfg("    poolOptions: {\n      threads: { singleThread: true },\n    },\n")}, {},
     "no", False, ("vitest.config.ts", "singleThread"), False),
    ("vitest_indented_comment", VITEST, {"vitest.config.ts": vcfg("    // fileParallelism: false\n")}, {},
     "yes", True, None, True),
]


class SerialTodayValues(unittest.TestCase):
    pass


def _make_val(name, run, extra, wkw, want, dropped, evp, guard):
    def t(self):
        text = workflow(run, **wkw)
        files = {WF: text, **extra}
        r, p = pick(files)
        self.assertIsNotNone(p, "no pick")
        value, evidence = Y.parallel_of(p, r)[:2]
        self.assertEqual(value, want, evidence)
        url = line_url(evp[0], files[evp[0]], evp[1]) if evp else step_url(text, run)
        self.assertIn(url, evidence)
        if guard:
            return
        drop, reason = P.c10({"value": value})
        self.assertEqual(drop, dropped, reason)
        if want == "yes":
            self.assertEqual(reason, "N1: runs parallel today (C10)")
        if want == "unknown":
            self.assertEqual(reason, "N1: ci_parallel unknown, config not literal (C10)")
    where = f"{evp[0]}#L<{evp[1]} line>" if evp else f"{WF}#L<step line>"
    t.__doc__ = card(f"`{run}`{' + ' + ', '.join(extra) if extra else ''}{' ' + str(wkw) if wkw else ''} = "
                     f"ci_parallel {want}, {'dropped' if dropped else 'kept'}, evidence {where}"
                     + ("; regression guard, passes before item 9 by design" if guard else ""))
    return t


for _v in VALUES:
    setattr(SerialTodayValues, f"test_{_v[0]}", _make_val(*_v))


class SerialTodayPaths(unittest.TestCase):
    def test_working_directory_api(self):
        cfg = vcfg("    fileParallelism: false,\n")
        r, p = pick({WF: workflow(VITEST, wd="api"), "api/vitest.config.ts": cfg})
        d = Y.parallel_n1(p, r)
        self.assertEqual(d["value"], "no", d)
        self.assertIn(line_url("api/vitest.config.ts", cfg, "fileParallelism"), d["evidence"])
    test_working_directory_api.__doc__ = card("step working-directory api + api/vitest.config.ts fileParallelism: "
                                              "false = no, evidence api/vitest.config.ts#L4")

    def test_cd_api(self):
        cfg = vcfg("    fileParallelism: false,\n")
        r, p = pick({WF: workflow("cd api && npx vitest run"), "api/vitest.config.ts": cfg})
        d = Y.parallel_n1(p, r)
        self.assertEqual(d["value"], "no", d)
        self.assertIn(line_url("api/vitest.config.ts", cfg, "fileParallelism"), d["evidence"])
    test_cd_api.__doc__ = card("step `cd api && npx vitest run` + api/vitest.config.ts fileParallelism: false = no, "
                               "evidence api/vitest.config.ts#L4")

    def test_cd_a_cd_b_pytest(self):
        ini = "[pytest]\naddopts = -n 4\n"
        r, p = pick({WF: workflow("cd a && cd b && pytest"), "a/b/pytest.ini": ini, "pytest.ini": "[pytest]\n"})
        d = Y.parallel_n1(p, r)
        self.assertEqual(d["value"], "yes", d)
        self.assertIn(line_url("a/b/pytest.ini", ini, "addopts"), d["evidence"])
    test_cd_a_cd_b_pytest.__doc__ = card("`cd a && cd b && pytest` reads a/b/pytest.ini (addopts -n 4 = yes), "
                                         "evidence a/b/pytest.ini#L2")

    def test_pnpm_script_package_jest_config_json(self):
        cfg = '{\n  "maxWorkers": 1\n}\n'
        files = {WF: workflow("pnpm --filter=db test"),
                 "package.json": '{"name": "root", "private": true}\n',
                 "packages/db/package.json": '{\n  "name": "db",\n  "scripts": {\n    "test": "jest"\n  }\n}\n',
                 "packages/db/jest.config.json": cfg}
        r, p = pick(files, kept=[WF, "package.json", "packages/db/package.json"])
        d = Y.parallel_n1(p, r)
        self.assertEqual(d["value"], "no", d)
        self.assertIn(line_url("packages/db/jest.config.json", cfg, "maxWorkers"), d["evidence"])
        self.assertIn("packages/db/jest.config.json", r.asked)
    test_pnpm_script_package_jest_config_json.__doc__ = card(
        "pnpm script evidenced in packages/db/package.json + packages/db/jest.config.json (not in tree.kept, read raw) "
        "\"maxWorkers\": 1 = no, evidence packages/db/jest.config.json#L2")

    def test_vitest_config_flag_present(self):
        cfg = vcfg("    fileParallelism: false,\n")
        r, p = pick({WF: workflow("npx vitest run --config vitest.int.ts"), "vitest.int.ts": cfg}, kept=[WF])
        d = Y.parallel_n1(p, r)
        self.assertEqual(d["value"], "no", d)
        self.assertIn(line_url("vitest.int.ts", cfg, "fileParallelism"), d["evidence"])
    test_vitest_config_flag_present.__doc__ = card("`vitest --config vitest.int.ts`, file present (read raw) with "
                                                   "fileParallelism: false = no, evidence vitest.int.ts#L4")

    def test_vitest_config_flag_404(self):
        text = workflow("npx vitest run --config vitest.int.ts")
        r, p = pick({WF: text}, kept=[WF])
        d = Y.parallel_n1(p, r)
        self.assertEqual(d["value"], "yes", d)
        self.assertIn(step_url(text, "npx vitest run --config vitest.int.ts"), d["evidence"])
        self.assertIn("vitest.int.ts", r.asked)
    test_vitest_config_flag_404.__doc__ = card("`vitest --config vitest.int.ts`, file 404 = the default stands (yes), "
                                               "and raw() was asked for vitest.int.ts")


class StubClient:
    def __init__(self):
        self.urls = []
        self.n = 0

    def get(self, path, params=None):
        u = Y.urllib.parse.urljoin("https://api.github.com/", path) + ("?" + Y.urllib.parse.urlencode(params) if params else "")
        self.urls.append(u)
        if path.startswith("search/code"):
            return 200, {"total_count": 0, "items": []}, {}, u
        if "/git/trees/" in path:
            return 200, {"tree": [{"path": "tests/test_ai.py", "type": "blob"}]}, {}, u
        return 404, {"message": "Not Found"}, {}, u


class C10DropReader(unittest.TestCase):
    def test_mode_b_c10_drop(self):
        c = StubClient()
        asked = []

        def raw_get(repo, sha, path, tries=3):
            asked.append(path)
            return 200, "import openai\n", f"https://raw.githubusercontent.com/{repo}/{sha}/{path}"
        e = {"repo": REPO, "sha": SHA, "test_workflow_file": WF, "base_category": "K1", "run_for": ["K1", "K3"],
             "events": [{"event": "push"}], "test_job_names": ["test"], "c10_drop": True,
             "c10_reason": "N1: runs parallel today (C10)"}
        with mock.patch.object(R, "raw_get", raw_get):
            out = R.mode_b(c, e, "search")
        self.assertEqual(out["runs"], {"skipped": "N1: runs parallel today (C10)"})
        self.assertEqual(out["category"], "K3")
        self.assertEqual(asked, ["tests/test_ai.py"])
        self.assertFalse([u for u in c.urls if "/actions/" in u], c.urls)
        self.assertTrue(all("/search/code" in u or "/git/trees/" in u for u in c.urls), c.urls)
    test_mode_b_c10_drop.__doc__ = card("mode_b with c10_drop and a stub client = only search/tree/raw K3 calls, "
                                        "runs.skipped set, no actions/ URL")


class World:
    """A temporary pipeline world: results, prefiltered, picks, parallel/, k3/ and the canary list (note c)."""

    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="t20-world-")
        self.A, self.A0, self.B, self.picks, self.pre = {}, {}, {}, {}, []
        self.k3dir, self.pardir = os.path.join(self.tmp, "k3"), os.path.join(self.tmp, "parallel")
        os.makedirs(self.k3dir)
        os.makedirs(self.pardir)
        self.cf = os.path.join(self.tmp, "canary_failed.json")

    def add(self, i, par="no", k3=None, b=None, canary_failed=False, runner="jest"):
        r = f"o/r{i:03d}"
        self.pre.append({"full_name": r, "stars": 10000 - i, "owner_type": "Organization", "description": "",
                         "topics": [], "is_template": False, "url": f"https://github.com/{r}"})
        self.A[r] = {"repo": r, "sha": SHA, "tree": {"status": 200, "kept": [], "n_kept": 0}}
        self.A0[r] = {"default_branch": "main"}
        self.picks[r] = {"workflow_file": "ci.yml", "workflow_path": WF, "test_workflow_file": WF, "caller_job": None,
                         "test_job_names": ["test"], "events": [{"event": "push"}], "runner": runner,
                         "jobs": [{"postgres": "u services.postgres", "runner": runner,
                                   "evidence": {"runner": ["u step: npx jest"]}}], "ci_parallel": ["yes", "x"]}
        json.dump({"value": par, "evidence": f"e{i}", "config_url": "", "note": ""},
                  open(os.path.join(self.pardir, r.replace("/", "__") + ".json"), "w"))
        if k3 is not None:
            json.dump(k3, open(os.path.join(self.k3dir, r.replace("/", "__") + ".json"), "w"))
        if b is not None:
            self.B[r] = dict(b, repo=r, sha=SHA)
        if canary_failed:
            cf = json.load(open(self.cf)) if os.path.exists(self.cf) else []
            json.dump(cf + [r], open(self.cf, "w"))
        return r

    def __enter__(self):
        res = {"A": self.A, "A0": self.A0, "B": self.B, "H": {}, "E": {}}
        self.patches = [mock.patch.object(P, "results", lambda mode: res[mode]),
                        mock.patch.object(P, "prefiltered", lambda: list(self.pre)),
                        mock.patch.object(P, "load_pick", lambda r: self.picks.get(r)),
                        mock.patch.object(P, "pending_b", lambda: set()),
                        mock.patch.object(P, "K3DIR", self.k3dir),
                        mock.patch.object(P, "PARDIR", self.pardir),
                        mock.patch.object(P, "CANARY_FAILED", self.cf),
                        mock.patch.object(RL, "raw", lambda *a, **k: None),
                        mock.patch.object(RL, "http_json", lambda u: {"status": 404, "data": None})]
        for x in self.patches:
            x.start()
        return self

    def __exit__(self, *a):
        for x in self.patches:
            x.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)


K3_NO = {"k3": "no", "route": "search", "canary": {"url": "https://api.github.com/search/code?q=c"}, "hits": []}
READ = {"k3": K3_NO, "category": "K1",
        "runs": {"chosen_event": "push", "declared_min": 12.0, "n": 5, "runs": [{"api_url": "u", "label": None}]}}
OLD_STOP = {"k3": K3_NO, "category": "K1", "runs": {"skipped": "category K1 has stopped counting"}}


class C10Pipeline(unittest.TestCase):
    def test_cmd_next_b_entries_and_slots(self):
        with World() as w:
            r1 = w.add(1, par="yes", k3=K3_NO)
            r2 = w.add(2, par="yes", canary_failed=True)
            r3 = w.add(3, par="no", k3=K3_NO)
            r4 = w.add(4, par="no", b=OLD_STOP)
            s0, c0, _ = P.counting_state()
            ent, todo, counting, s1, c1 = P.plan_b(50)
        self.assertEqual([e["repo"] for e in ent], [r2, r3, r4])
        self.assertNotIn(r1, [e["repo"] for e in ent])
        e2, e3, e4 = ent
        self.assertTrue(e2.get("c10_drop"))
        self.assertEqual(e2["c10_reason"], "N1: runs parallel today (C10)")
        self.assertNotIn("k3", e2)
        self.assertFalse(e3.get("c10_drop"))
        self.assertEqual(e3["k3"], K3_NO)
        self.assertEqual(e4["k3"], OLD_STOP["k3"])
        self.assertIn("n1_9f", e4)
        self.assertEqual((s0["K1"], c0["K1"]), (0, 2))    # r1 dropped + K3 file and r4 old-stop: charged by evaluate()
        self.assertEqual((s1["K1"], c1["K1"]), (2, 3))    # r3: screened and charged; r4 (9f): screened only (note a)
        self.assertEqual(todo, [])
    test_cmd_next_b_entries_and_slots.__doc__ = card(
        "cmd_next_b: a dropped row with a K3 file = no entry, charged only; a parallel row with no K3 file (canary "
        "failed) = entry with c10_drop; a serial row = a normal entry with its K3 file (regression guard for that case); "
        "an old-stop B result, serial today, K1 counting = an entry with its stored k3; slots K1 screened 0->2, "
        "charged 2->3 (a re-entered 9f row adds to screened only)")

    def test_evaluate_counting_dropped_rows(self):
        with World() as w:
            for i in range(59):
                w.add(i, par="no", b=READ)
            dropped = [w.add(100 + i, par="yes", k3=K3_NO) for i in range(30)]
            rows = {x["url"].split("github.com/")[1]: x for x in P.evaluate()}
            s, c, counting = P.counting_state()
            self.assertEqual((s["K1"], c["K1"]), (59, 89))
            self.assertIn("K1", counting)
            for r in dropped:
                x = rows[r]
                self.assertEqual((x["decision"], x["charged"], x["screened"]), ("dropped", True, False))
                self.assertEqual(x["reason"], "N1: runs parallel today (C10)")
                self.assertEqual(x["DECLARED_min"], "not read (N1 C10 drop)")
            w.add(200, par="no", b=READ)
            s, c, counting = P.counting_state()
            self.assertEqual((s["K1"], c["K1"]), (60, 90))
            self.assertNotIn("K1", counting)
    test_evaluate_counting_dropped_rows.__doc__ = card(
        "evaluate()/counting_state(): dropped rows = charged and not screened, cells 'not read (N1 C10 drop)'; 59 "
        "serial-today screened + 30 dropped = K1 still counting (59, 89); the 60th serial-today screened row stops K1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
