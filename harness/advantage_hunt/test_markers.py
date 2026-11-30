import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from markers import analyse, pep503, py_deps  # noqa: E402

TESTS50 = [f"src/a{i}.test.ts" for i in range(50)]
PYT50 = [f"tests/test_{i}.py" for i in range(50)]


def pkg(**kw):
    return json.dumps(kw)


def test_pep503():
    assert pep503("Pytest_Xdist") == "pytest-xdist"
    assert py_deps({"requirements-dev.txt": "pytest==8\nfreezegun>=1 # c\n-e .\n"}) == {"pytest", "freezegun"}


def test_c1_vitest_serial_flag():
    f = {"package.json": pkg(devDependencies={"vitest": "1"}, scripts={"test": "vitest run --no-file-parallelism"})}
    m = analyse(TESTS50 + ["package.json"], f)
    assert m["c1"] and m["serial"]


def test_c1_vitest_default_parallel_not_serial():
    f = {"package.json": pkg(devDependencies={"vitest": "1"}, scripts={"test": "vitest run"})}
    assert not analyse(TESTS50, f)["c1"]


def test_c1_jest_runinband_config():
    f = {"package.json": pkg(devDependencies={"jest": "1"}, scripts={"test": "jest -i"})}
    assert analyse(TESTS50, f)["c1"]
    f2 = {"package.json": pkg(devDependencies={"jest": "1"}, scripts={"test": "jest"})}
    assert not analyse(TESTS50, f2)["c1"]


def test_c1_pytest_default_serial_and_xdist():
    f = {"pyproject.toml": "[project]\ndependencies=[]\n[project.optional-dependencies]\ndev=['pytest']\n"}
    assert analyse(PYT50, f)["c1"]
    f2 = dict(f, **{"pytest.ini": "[pytest]\naddopts = -n auto\n"})
    assert not analyse(PYT50, f2)["c1"]
    assert not analyse(PYT50[:30], f)["c1"] and analyse(PYT50[:30], f)["c1_20"]


def test_c1_mocha_default_serial():
    f = {"package.json": pkg(devDependencies={"mocha": "1"}, scripts={"test": "mocha"})}
    assert analyse(TESTS50, f)["c1"]
    f2 = {"package.json": pkg(devDependencies={"mocha": "1"}, scripts={"test": "mocha --parallel"})}
    assert not analyse(TESTS50, f2)["c1"]


def test_ci_tests_and_c2_c8():
    wf = "jobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n"
    f = {"package.json": pkg(devDependencies={"jest": "1"}, scripts={"test": "jest"}), ".github/workflows/ci.yml": wf}
    m = analyse(TESTS50, f)
    assert m["ci_tests"] and m["c2"] and m["c8"]
    f[".github/workflows/ci.yml"] = wf.replace("ubuntu-latest", "self-hosted")
    assert not analyse(TESTS50, f)["c8"]


def test_c3_retry_and_c15():
    f = {"package.json": pkg(devDependencies={"vitest": "1"}), "vitest.config.ts": "export default {test:{retry: 2}}"}
    m = analyse(TESTS50, f)
    assert m["c3"] and m["c15"]
    f2 = {"requirements.txt": "pytest\npytest-rerunfailures\n"}
    assert analyse(PYT50, f2)["c3"] and not analyse(PYT50, f2)["c15"]  # pytest default serial


def test_c4_c7_c10():
    f = {"package.json": pkg(devDependencies={"jest": "1"}, scripts={"test": "jest"}, workspaces=["a"]),
         ".github/workflows/c.yml": "steps:\n  - uses: anthropics/claude-code-action@v1\n  - run: npm test\n"}
    m = analyse(TESTS50 + ["AGENTS.md"], f)
    assert m["c4"] and m["c7"] and m["c10"]
    assert not analyse(TESTS50, {"package.json": f["package.json"]})["c4"]


def test_c5_c16_c17():
    f = {"requirements.txt": "swebench\nfreezegun\nresponses\n"}
    m = analyse([], f)
    assert m["c5"] and m["c16"] and m["c17"] and not m["c17_nomocks"]
    assert analyse([], {"package.json": pkg(devDependencies={"nock": "1"})})["c17_nomocks"]


def test_c6_c11_c13_c12():
    wf = ("jobs:\n  t:\n    runs-on: ubuntu-latest\n    services:\n      db:\n        image: postgres:16\n    steps:\n"
          "      - run: pytest\n      - uses: actions/upload-artifact@v4\n        if: failure()\n"
          "      - uses: actions/attest-build-provenance@v1\n")
    f = {"requirements.txt": "pytest\nplaywright\n", ".github/workflows/ci.yml": wf}
    m = analyse(PYT50, f)
    assert m["c6"] and m["c11"] and m["c13"] and m["c12"]


def test_c9_go_java():
    go = [f"pkg/a{i}_test.go" for i in range(20)]
    f = {".github/workflows/ci.yml": "steps:\n  - run: go test -p 1 ./...\n"}
    assert analyse(go, f)["c9"]
    assert not analyse(go, {".github/workflows/ci.yml": "steps:\n  - run: go test ./...\n"})["c9"]
    jv = [f"src/test/java/A{i}Test.java" for i in range(20)]
    assert analyse(jv, {"pom.xml": "<project></project>"})["c9"]
    assert not analyse(jv, {"pom.xml": "<forkCount>4</forkCount>"})["c9"]


def test_c14_local_script():
    f = {"package.json": pkg(devDependencies={"jest": "1"}, scripts={"test:unit": "jest"})}
    assert analyse(TESTS50, f)["c14"]
    assert not analyse(TESTS50, {"package.json": pkg(devDependencies={"jest": "1"})})["c14"]


def test_excluded_dirs_not_tests():
    assert analyse([f"node_modules/x/a{i}.test.js" for i in range(60)], {})["n_tests"] == 0
