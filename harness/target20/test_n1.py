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

    def __init__(self, files):
        super().__init__(REPO, SHA, sorted(files))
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


def pick(files):
    r = StubRepo(files)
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
    ("shard_axis_and_concurrency_1", "node --test --test-concurrency=1 --test-shard=${{ matrix.shard }}/4",
     {"shard": "[1, 2, 3, 4]"}, "yes", ["shard"]),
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
