#!/usr/bin/env python3
"""Markers per candidate (PREREG sections 6.4 and 6.5), computed from a sampled repository's stored tree and files.

markers(tree: list[str], files: dict[str, str]) -> dict[str, bool]   keys "c1".."c17" plus sensitivity rows
"c1_20" (candidate 1 with >= 20 test files) and "c17_nomocks" (candidate 17 without responses/respx).
"""
from __future__ import annotations

import json
import re
import tomllib

EXCL = re.compile(r"(^|/)(node_modules|vendor|dist|build|third_party)/")
TEST_RE = re.compile(
    r"\.(test|spec)\.[cm]?[jt]sx?$|(^|/)(__tests__|tests?|spec|e2e)/.*\.[cm]?[jt]sx?$|(^|/)test_[^/]*\.py$|_test\.py$"
    r"|_test\.go$|(^|/)src/test/.*\.(java|kt|groovy)$")
NPM_RUNNERS = {"jest", "vitest", "mocha", "ava", "@playwright/test", "cypress", "jasmine", "tap", "uvu"}
CI_TEST = re.compile(
    r"\b(jest|vitest|mocha|ava|playwright test|cypress run|pytest|python3? -m pytest|manage\.py test|tox|nox|go test|"
    r"mvn\b.*\btest|mvn\b.*\bverify|gradle\b.*\btest|\./gradlew\b.*\b(test|check|build)|npm (run )?test|"
    r"yarn (run )?test|pnpm (run )?test)\b")
AGENT_FILES = {"AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".windsurfrules",
               ".github/copilot-instructions.md"}
MONO_FILES = {"nx.json", "turbo.json", "lerna.json", "pnpm-workspace.yaml", "rush.json", "pants.toml", "MODULE.bazel",
              "WORKSPACE", "WORKSPACE.bazel"}
EVAL_DEPS = {"swebench", "inspect-ai", "lm-eval", "openai-evals", "evals", "terminal-bench", "harbor", "swe-rex",
             "openhands-ai", "sweagent", "deepeval", "promptfoo"}
E2E_DEPS = {"@playwright/test", "playwright", "cypress", "puppeteer", "selenium-webdriver", "webdriverio", "@wdio/cli",
            "pytest-playwright", "selenium"}
CLOCK_DEPS = {"freezegun", "time-machine", "@sinonjs/fake-timers", "sinon", "timekeeper", "mockdate", "libfaketime",
              "pytest-freezer", "pytest-freezegun"}
REPLAY_DEPS = {"vcrpy", "pytest-recording", "pytest-vcr", "betamax", "nock", "@pollyjs/core", "msw", "replayjs",
               "yakbak", "talkback", "pytest-httpserver"}
MOCK_DEPS = {"responses", "respx"}
RETRY_PY = {"pytest-rerunfailures", "flaky", "pytest-retry", "pytest-flakefinder"}
DB_IMAGE = re.compile(r"\b(postgres|postgis|mysql|mariadb|mongo)", re.I)


def pep503(n: str) -> str:
    return re.sub(r"[-_.]+", "-", n.strip().lower())


def py_name(req: str) -> str | None:
    req = req.split("#", 1)[0].strip()
    if not req or req.startswith(("-", "git+", "http")):
        return None
    m = re.match(r"([A-Za-z0-9][A-Za-z0-9._-]*)", req)
    return pep503(m.group(1)) if m else None


def npm_deps(pkg: dict) -> set[str]:
    out = set()
    for sec in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        v = pkg.get(sec)
        if isinstance(v, dict):
            out |= {k.lower() for k in v}
    return out


def py_deps(files: dict[str, str]) -> set[str]:
    out = set()
    pp = files.get("pyproject.toml")
    if pp:
        try:
            t = tomllib.loads(pp)
        except Exception:
            t = {}
        proj = t.get("project", {}) if isinstance(t.get("project"), dict) else {}
        reqs = list(proj.get("dependencies", []) or [])
        for v in (proj.get("optional-dependencies") or {}).values():
            reqs += list(v or [])
        for v in (t.get("dependency-groups") or {}).values():
            reqs += [x for x in (v or []) if isinstance(x, str)]
        poetry = t.get("tool", {}).get("poetry", {}) if isinstance(t.get("tool"), dict) else {}
        names = list((poetry.get("dependencies") or {}).keys()) + list((poetry.get("dev-dependencies") or {}).keys())
        for g in (poetry.get("group") or {}).values():
            names += list((g.get("dependencies") or {}).keys())
        out |= {pep503(n) for n in names}
        out |= {n for n in (py_name(r) for r in reqs if isinstance(r, str)) if n}
    for path, text in files.items():
        if re.match(r"^requirements[^/]*\.txt$", path):
            out |= {n for n in (py_name(line) for line in text.splitlines()) if n}
    sp = files.get("setup.py")
    if sp:
        m = re.search(r"install_requires\s*=\s*\[(.*?)\]", sp, re.S)
        if m:
            out |= {n for n in (py_name(s) for s in re.findall(r"[\"']([^\"']+)[\"']", m.group(1))) if n}
    sc = files.get("setup.cfg")
    if sc:
        m = re.search(r"install_requires\s*=\s*\n((?:[ \t]+.*\n?)+)", sc)
        if m:
            out |= {n for n in (py_name(line) for line in m.group(1).splitlines()) if n}
    return out - {"python"}


def strip_comments_yaml(t: str) -> str:
    return "\n".join(line for line in t.splitlines() if not line.lstrip().startswith("#"))


def analyse(tree: list[str], files: dict[str, str]) -> dict:
    try:
        pkg = json.loads(files.get("package.json", "") or "{}")
        if not isinstance(pkg, dict):
            pkg = {}
    except Exception:
        pkg = {}
    nd = npm_deps(pkg)
    pd = py_deps(files)
    deps = nd | pd
    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    scripts = {k: v for k, v in scripts.items() if isinstance(v, str)}
    wf = {p: strip_comments_yaml(t) for p, t in files.items() if p.startswith(".github/workflows/")}
    wf_all = "\n".join(wf.values())
    run_lines = re.findall(r"run:\s*[|>]?-?\s*(.*(?:\n\s{2,}[^\n:]*)*)", wf_all)
    run_text = "\n".join(run_lines)
    # one level of script resolution: `npm test` / `npm run x` / `yarn x` / `pnpm x` in a run line
    resolved = []
    for m in re.finditer(r"\b(?:npm|yarn|pnpm)(?:\s+run)?\s+([\w:.-]+)", run_text):
        if m.group(1) in scripts:
            resolved.append(scripts[m.group(1)])
    cfg_text = "\n".join(t for p, t in files.items()
                         if re.match(r"^((jest|vitest|vite)\.config\.|\.mocharc\.)", p))
    pytest_cfg = "\n".join(files.get(p, "") for p in ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini"))
    tests = [p for p in tree if TEST_RE.search(p) and not EXCL.search(p)]
    n_tests = len(tests)
    is_go = any(p.endswith("_test.go") for p in tree)
    is_java = any(re.search(r"(^|/)src/test/", p) for p in tree)
    node_test = any("node --test" in s for s in scripts.values())
    runner_js = bool(nd & NPM_RUNNERS) or node_test
    runner_py = "pytest" in pd or bool(re.search(r"\[(tool:pytest|pytest|tool\.pytest\.ini_options)\]", pytest_cfg)) \
        or "manage.py test" in run_text
    runner = runner_js or runner_py or is_go or is_java
    cmd_text = "\n".join([run_text] + resolved + list(scripts.values()))
    ci_tests = bool(CI_TEST.search(run_text) or any(CI_TEST.search(r) for r in resolved))

    # serial (6.4)
    jest_serial = bool(re.search(r"jest[^\n]*(--runInBand|(\s)-i(\s|$)|--maxWorkers[= ]1\b|\s-w[= ]?1\b)", cmd_text)) \
        or bool(re.search(r"maxWorkers[\"']?\s*:\s*[\"']?1\b", files.get("jest.config.js", "") +
                          files.get("jest.config.ts", "") + json.dumps(pkg.get("jest", {}))))
    vitest_serial = bool(re.search(
        r"vitest[^\n]*(--no-file-parallelism|--fileParallelism[= ]false|--maxWorkers[= ]1\b|single(Thread|Fork))",
        cmd_text)) or bool(re.search(
        r"fileParallelism\s*:\s*false|singleFork\s*:\s*true|singleThread\s*:\s*true|maxWorkers\s*:\s*1\b", cfg_text))
    mocha_serial = "mocha" in nd and not re.search(r"mocha[^\n]*(--parallel|\s-p\b)", cmd_text) \
        and not re.search(r"[\"']?parallel[\"']?\s*:\s*true", cfg_text + json.dumps(pkg.get("mocha", {})))
    xdist_vals = re.findall(r"(?:^|\s)(?:-n\s*=?\s*(\S+)|--numprocesses[= ](\S+))", cmd_text + "\n" +
                            "\n".join(re.findall(r"addopts\s*=\s*(.*)", pytest_cfg)))
    vals = [a or b for a, b in xdist_vals]
    pytest_serial = runner_py and ("-p no:xdist" in cmd_text or all(v.strip("'\",]") == "0" for v in vals)) \
        and "--dist" not in cmd_text
    django_serial = "manage.py test" in run_text and not re.search(r"manage\.py test[^\n]*--parallel(?![= ]1\b)",
                                                                   run_text)
    go_serial = bool(re.search(r"go test[^\n]*\s-p[= ]1\b", cmd_text + files.get("Makefile", "")))
    jtext = files.get("pom.xml", "") + files.get("build.gradle", "") + files.get("build.gradle.kts", "")
    java_parallel = bool(re.search(r"<forkCount>\s*([2-9]|\d{2,}|[\d.]+C)", jtext) or
                         re.search(r"<parallel>", jtext) or
                         re.search(r"maxParallelForks\s*=?\s*(?!1\b)\S", jtext) or
                         re.search(r"junit\.jupiter\.execution\.parallel\.enabled\s*=\s*true",
                                   files.get("src/test/resources/junit-platform.properties", "") + jtext))
    js_has = {"jest": "jest" in nd, "vitest": "vitest" in nd}
    serial_js = (js_has["jest"] and jest_serial) or (js_has["vitest"] and vitest_serial) or mocha_serial
    serial = serial_js or pytest_serial or django_serial or go_serial or (is_java and not java_parallel)

    retry = bool(re.search(r"retryTimes", "\n".join(files.values()))) \
        or bool(re.search(r"\bretr(y|ies)\s*:\s*[1-9]", cfg_text + files.get("playwright.config.ts", "") +
                          files.get("playwright.config.js", "") + files.get("cypress.config.ts", "") +
                          files.get("cypress.config.js", ""))) \
        or bool(re.search(r"\bretries[\"']?\s*:\s*[1-9]", cfg_text + json.dumps(pkg.get("mocha", {})))) \
        or bool(pd & RETRY_PY) or "--reruns" in cmd_text + pytest_cfg \
        or bool(re.search(r"uses:\s*(nick-fields/retry|Wandalen/wretry\.action)", wf_all)) \
        or any("flaky" in p.lower() for p in tests)
    agent = bool(set(tree) & AGENT_FILES) or any(p.startswith(".cursor/rules/") for p in tree)
    ai_pr = bool({".coderabbit.yaml", ".coderabbit.yml", ".github/workflows/copilot-setup-steps.yml",
                  ".github/copilot-instructions.md"} & set(tree)) or bool(re.search(
        r"uses:\s*(anthropics/claude-code-action|openai/codex-action|coderabbitai/|google-github-actions/run-gemini-cli)",
        wf_all))
    hosted = bool(re.search(r"runs-on:\s*[\[\"']?\s*(ubuntu-|windows-|macos-|\$\{\{\s*matrix)", wf_all))
    attest = bool(re.search(r"uses:\s*(actions/attest|slsa-framework/slsa-github-generator|sigstore/cosign-installer|"
                            r"in-toto)", wf_all))
    debug = bool(re.search(r"uses:\s*(mxschmitt/action-tmate|lhotari/action-upterm|csexton/debugger-action)", wf_all))
    for t in wf.values():
        for step in re.split(r"\n\s*-\s+(?=\w)", t):
            if "actions/upload-artifact" in step and re.search(r"if:[^\n]*failure\(\)", step):
                debug = True
    services_db = any(DB_IMAGE.search(m) for m in re.findall(r"image:\s*(\S+)", wf_all)) and "services:" in wf_all
    tc = any(d == "testcontainers" or d.startswith("@testcontainers/") or d.startswith("testcontainers-")
             for d in deps) or "testcontainers-go" in files.get("go.mod", "") or "org.testcontainers" in jtext
    mono = bool(set(tree) & MONO_FILES) or bool(pkg.get("workspaces"))
    local_test = any(k.startswith("test") for k in scripts) or bool(re.search(r"^test[\w-]*:", files.get("Makefile", ""),
                                                                               re.M))
    m = {
        "n_tests": n_tests, "runner": runner, "ci_tests": ci_tests, "serial": serial,
        "c1": (runner_js or runner_py) and serial_or_py(serial_js, pytest_serial, django_serial) and n_tests >= 50,
        "c1_20": (runner_js or runner_py) and serial_or_py(serial_js, pytest_serial, django_serial) and n_tests >= 20,
        "c2": (runner_js or runner_py) and ci_tests and n_tests >= 50,
        "c3": (runner_js or runner_py) and retry,
        "c4": (runner_js or runner_py) and agent,
        "c5": bool(deps & EVAL_DEPS),
        "c6": ci_tests and attest,
        "c7": (runner_js or runner_py) and ci_tests and ai_pr,
        "c8": ci_tests and hosted,
        "c9": (is_go and n_tests >= 20 and (go_serial or services_db)) or (is_java and n_tests >= 20 and not java_parallel),
        "c10": (runner_js or runner_py) and mono,
        "c11": ci_tests and debug,
        "c12": bool(deps & E2E_DEPS) and ci_tests,
        "c13": ci_tests and (services_db or tc),
        "c14": (runner_js or runner_py) and n_tests >= 50 and local_test,
        "c15": (runner_js or runner_py) and not serial_or_py(serial_js, pytest_serial, django_serial) and retry
               and n_tests >= 20,
        "c16": bool(deps & CLOCK_DEPS),
        "c17": bool(deps & (REPLAY_DEPS | MOCK_DEPS)),
        "c17_nomocks": bool(deps & REPLAY_DEPS),
    }
    return m


def serial_or_py(serial_js, pytest_serial, django_serial):
    return bool(serial_js or pytest_serial or django_serial)


LANGS_OF = {f"c{i}": {"JavaScript", "TypeScript", "Python"} for i in range(1, 18)}
for c in ("c6", "c11", "c13"):
    LANGS_OF[c] = {"JavaScript", "TypeScript", "Python", "Go", "Java"}
LANGS_OF["c9"] = {"Go", "Java"}
LANGS_OF["c1_20"] = LANGS_OF["c1"]
LANGS_OF["c17_nomocks"] = LANGS_OF["c17"]
