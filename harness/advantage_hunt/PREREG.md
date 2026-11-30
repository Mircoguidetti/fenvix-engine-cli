# PREREG: advantage hunt (where are we stronger than Blacksmith and BuildPulse, in a market with volume)

Committed before any data (spec acceptance 1). Spec: brain repository `Mircoguidetti/new-brain` main @ 68c791d4,
`gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261130-advantage-hunt.md`. Basis: SC1 of
`gstack/projects/Mircoguidetti-new-brain/main-ceo-review-sales-case-20261130.md`. Branch `claude/advantage-hunt` from
`claude/release-1` `028dfbf6`. Any change after this commit is listed in `REPORT.md` "Changes after PREREG", with its
reason, before any result it touches.

Constants: `LAUNCH` = 2026-11-30 (this commit's date, UTC). `WINDOW_START` = LAUNCH - 90 days = 2026-09-01.
Engine commit for every engine run = `028dfbf6` (the trunk of this branch). Machine for 4 cores = this session's container
(4 vCPU), recorded per row (`/proc/cpuinfo` model, `nproc`, boot id).

## Sections 1-3 of the spec (verbatim)

### 1. The rule for "stronger" (pre-registered, same for every direction)
A direction is STRONGER when all three hold:
- **Volume**: at least 5,000 public GitHub repositories (ESTIMATED from the sample, 95% interval lower bound) or, for
  non-repository markets, at least 1,000 organisations evidenced by public data (job posts, package downloads, public
  customer lists), each with source URL and read date.
- **Margin** against the best competitor found for that buyer, at least one of (a margin that rests on a DECLARED
  competitor number, e.g. RunsOn's Blacksmith figures, gets the verdict `STRONGER-DECLARED`, never `STRONGER`):
  (a) at least 2x shorter wall-clock per run at equal or lower $ per run; (b) at most half the $ per run at equal or
  shorter wall-clock; (c) an outcome the competitor cannot give that changes a result the buyer sees, measured on at
  least 3 public repositories, with at least 1 event on each of the 3 and at least 10 events in total (example: a test
  that passes in every serial run and fails under plain parallel or sharding, caught by the engine; a flaky red
  reproduced on demand where the competitor only flags it). The engine's misses (wrong results it marked PROVEN) are
  reported beside every (c) count, and any miss blocks (c).
- **$ basis for fenvix** (pre-registered): DECLARED per-vCPU-minute price of Ubicloud standard and of Hetzner dedicated
  (public pages, URL and date), times vCPU x minutes, plus 30% margin; reported beside the break-even range from the
  sales-case review ($0.0044-0.0074 per 4-vCPU minute, ESTIMATED). Competitor $ = their DECLARED per-runner-minute price
  x runner-minutes.
- **Not already done**: the competitor search record (section 3, `competitors.csv`) shows no product claiming the
  same margin for that buyer; labelled DECLARED (it rests on competitors' public claims).
- **Miss**, defined per candidate in PREREG: for parallel with proof, a test marked PROVEN whose outcome differs from
  serial; for flaky reproduction and replay, a red claimed reproducible that does not reproduce on replay; for skip with
  proof, a skipped test whose fresh run differs; for others, PREREG writes it before scoring.
EQUAL: margin below these lines. WEAKER: a competitor is better on the same measure. Every verdict carries its numbers.
Ranking for line 1: STRONGER > STRONGER-DECLARED > EQUAL > WEAKER; within a tier, by volume lower bound.

### 2. Part A — the current product (parallel with proof) against Blacksmith, BuildPulse, GitHub
1. Repositories: the 9 P2 repositories (`harness/p2/`), plus 3 public database-bound suites from `claude/db-copies-read`
   `harness/db_copies_read/REPORT.md`, taken in the order of its table, the first 3 that install. These are serial by
   default, not necessarily on purpose; say so. Per-lane Postgres does not exist at `028dfbf6`: for them the engine arm
   is reported NOT AVAILABLE (the Database session builds it), and only serial, plain parallel and sharding run.
2. Arms per repository, same commit: serial 3 runs; plain parallel 10 runs; engine `--det` parallel 10 runs; sharding
   (N = 2 and 4 workers, each with its own copy of every service) 10 runs. Cores: 4, 8 and 16 for plain and engine.
   Sharding in one container does not model separate machines: report its wrong-result count as MEASURED and its
   wall-clock only as ESTIMATED, an interval: slowest shard divided by Blacksmith's DECLARED whole-job factor range
   1.42-2.50 (RunsOn, URL and read date in `declared.csv`).
3. Wrong-result count: tests that pass or fail identically in all 3 serial runs (others are reported as
   serial-unstable and excluded) and whose outcome differs in at least one plain-parallel or sharding run; how many the
   engine caught (NOT PROVEN or re-run) and how many it missed (marked PROVEN with a different outcome).
4. $ per run: runner-minutes x DECLARED price per runner-minute (fenvix: section 1 $ basis) for GitHub, Blacksmith, BuildPulse, Ubicloud and Hetzner
   (public price pages, URL and read date, in `prices.csv`). Blacksmith/BuildPulse speed: if the founder has opened an account and the
   coordinator passes it on, run there; otherwise use RunsOn's independent numbers (DECLARED) and say so on every row.
5. Machines: this session's container (4 vCPU) for 4 cores. For 8 and 16 cores: ask the coordinator with send_message
   for a machine; never create accounts, never spend money. Until one is given, report 8 and 16 as BLOCKED, never as
   ESTIMATED from 4. 4 cores in this container satisfies SC1's "machine separate from the verdict machines"; SC1's 8
   cores is met only when a machine is given; until then the report says SC1 is partly met.
6. Repository access: clone public repositories with `git clone` over HTTPS; if the proxy refuses, use a GitHub Actions
   workflow on this branch with `GITHUB_TOKEN` as S1 section 0 describes. GitHub API reads follow S1 section 0.

### 3. Part B — where else (runs in parallel with Part A, does not wait for it)
1. Candidate list, written in PREREG before any scoring; the session adds its own before scoring, never after:
   1 parallel with proof for serial suites (Part A); 2 proof cache (skip unchanged tests with proof); 3 flaky red
   reproduction and replay; 4 deterministic test environments for AI coding agents (agent loops rerun tests);
   5 reproducible evaluation environments for AI labs (SWE-bench-style task flakiness); 6 test receipts for audit and
   compliance; 7 judging AI-written pull requests by test behaviour; 8 cheap CI minutes plus proof; 9 Go and Java
   parallel with proof; 10 monorepo test selection; 11 deterministic replay debugging of CI failures; 12 end-to-end
   browser test flakiness; 13 a database per test or per lane as a product of its own; 14 fast local test runs on the
   developer's machine.
2. For each candidate, in this order:
   a. **Volume** by section 1. PREREG names, for each candidate, the exact query or public proxy used (GitHub code or
      repository search query, package download counts, public job-post counts, public customer lists) and its unit;
      the S1 method (`specs/20261130-market-size-count.md` sections 1-3) where it is GitHub repositories.
   b. **Competitor search** (protocol, all steps recorded in `search/<candidate>.md`): at least 8 web searches with
      different wordings (the problem in the buyer's words, the solution's words, "alternative to <each competitor
      found>"), plus GitHub topic and repository search, YC company directory, Product Hunt, G2 or similar listings,
      and the "compare" and "alternatives" pages of every competitor found. Mandatory seed list, each checked for every
      candidate it could touch: Depot, Namespace, RunsOn, Ubicloud, WarpBuild, BuildJet, Cirrus Runners, Blacksmith,
      BuildPulse, Datadog Test Optimization, Launchable/CloudBees, Trunk Flaky Tests, Buildkite Test Engine, CircleCI,
      Gradle Develocity, Knapsack Pro, Currents, Mergify, Codecov, Nx Cloud, BuildBuddy, EngFlow, Antithesis, Replay.io,
      Undo, rr/Pernosco, Meticulous, E2B, Daytona, Modal, Runloop, Neon (branching). Every competitor: name, URL, what it
      claims, price, read date (in `competitors.csv`). Stop searching a candidate only after the seed list and when two
      consecutive searches add no new competitor.
   c. **Gap score** 0-3, assigned and committed before any margin measurement: 0 a competitor gives the same; 1 partly;
      2 nobody gives it but a near substitute exists; 3 nobody gives it.
   d. **Margin**: for the top 3 by (volume lower bound rank + gap score rank), measure the margin with existing engine pieces on at least 3 public
      repositories (no new product build; harness code only). Others get a reasoned margin labelled UNKNOWN or
      DECLARED.
3. Search and scoring never contact people, never open accounts, never post anything.


## 4. Part A protocol (fixed before any run)

### 4.1 Repositories
- The 9 P2 repositories at the commits of `harness/parallel_measure/specs.json`, installed by `harness/p2/setup_repos.sh`:
  nestjs-pino, agentsys, alakajam, agentlang, yalc, ironcurtain, codex-multi-auth, drydock, lerna-lite.
- 3 database-bound suites: rows of the per-repository table of `harness/db_copies_read/REPORT.md` on
  `origin/claude/db-copies-read`, in table order (RetryRail, TradingOS-2.0, mpmv, sose, Delentia-OS, LaunchStack, ...),
  the first 3 that (a) clone at their default-branch HEAD of the install day, (b) install with the repository's own
  documented commands (README / CI workflow) in this container with the service containers of their CI workflow started
  locally (Postgres / MySQL / Redis via the distribution package or a binary download, no account), and (c) whose serial
  run finishes within 3 hours. A repository that fails (a), (b) or (c) is recorded with the failing command and its
  output, and the next row is tried. These suites are serial by default (runner default), not necessarily on purpose; the
  report says so. Engine arm: NOT AVAILABLE (per-lane Postgres does not exist at `028dfbf6`).

### 4.2 Arms (same commit, same machine, one at a time, working tree reset between runs as `measure.py` `clean()`)
| arm | command (Node: vitest / jest; Python: pytest) | runs per core count |
|---|---|---|
| serial | vitest `--no-file-parallelism`, jest `--runInBand`, pytest without `-n` (`-p no:xdist`), JSON reporter | 3 |
| plain parallel | vitest `--maxWorkers=W --fileParallelism`, jest `--maxWorkers=W`, pytest `-n W` (pytest-xdist), JSON reporter | 10 |
| engine | `node node/bin/detjs.js <runner> --det --det-workers=W --det-trace=P.jsonl` then `fenvix verify S.jsonl P.jsonl --json` against an engine serial trace of the same round (as `measure.py`); Python repositories of Part A have no engine arm (NOT AVAILABLE) | 10 |
| sharding N=2, N=4 | vitest / jest `--shard=i/N` (i = 1..N, each shard serial inside: vitest `--no-file-parallelism`, jest `--runInBand`); pytest: test files sorted by path, file k to shard (k mod N); each shard with its own copy of every service (own database name / own port); shards run one after another | 10 per N |

W = number of cores of the machine (4 in this container; 8 and 16 only on a machine the coordinator gives).
Per-test outcome = the runner's JSON report (vitest/jest `--reporter=json`, pytest `--junitxml`), test id = file path +
full test name; outcome in {passed, failed, skipped}; a test missing from a run's report = `missing` (counts as a
different outcome).

### 4.3 Wrong-result count (per repository, per core count)
- Stable tests: identical outcome in all 3 serial runs. Others: `serial-unstable`, excluded and counted.
- Wrong result: a stable test whose outcome differs from its serial outcome in at least one plain-parallel or
  sharding run. Counted per arm (plain, shard2, shard4) and as the union.
- Engine caught: a wrong-result test that, in every engine run, is either marked not proven by `fenvix verify` (any
  verdict other than equal/proven for that test, or listed in its differences) or re-run by the engine (hazard re-run
  pass), or has its serial outcome in the engine run. Engine miss: a stable test whose engine-run outcome differs from
  its serial outcome while `fenvix verify` reports the run proven / equal for it. Misses are counted over all 10 engine
  runs for every stable test (not only the wrong-result ones) and printed next to every caught count.
- Wall-clock: median of the runs (MEASURED, this machine, commit above). Sharding wall-clock: ESTIMATED interval =
  [slowest shard / 2.50, slowest shard / 1.42] (Blacksmith's DECLARED whole-job factor range, RunsOn, `declared.csv`).

### 4.4 $ per run
`runner-minutes x DECLARED price per runner-minute` for GitHub (Linux 4-core for W=4; 2-core and 4-core rows for serial),
Blacksmith, BuildPulse, Ubicloud, Hetzner (`prices.csv`, URL and read date per row). Fenvix: section 1 $ basis
(Ubicloud standard and Hetzner dedicated per-vCPU-minute x vCPU x minutes x 1.30), reported beside the break-even range
$0.0044-0.0074 per 4-vCPU minute (ESTIMATED, sales-case review). Hetzner per-vCPU-minute = monthly price (EUR, excl. VAT,
converted at the ECB reference rate of the read date, URL in `prices.csv`) / (threads x 43,200 min), for the cheapest
AX dedicated server listed with at least 8 threads. Blacksmith/BuildPulse wall-clock: RunsOn's DECLARED numbers, said on
every row, unless the coordinator passes an account.

### 4.5 Machines
4 cores: this container. 8 and 16 cores: a send_message request to the coordinator right after PREREG; reported BLOCKED
until a machine is given; never estimated from 4.

## 5. Candidate list (14 pre-registered by the spec + 3 added by this session before any scoring)

1 parallel with proof for serial suites (Part A); 2 proof cache (skip unchanged tests with proof); 3 flaky red
reproduction and replay; 4 deterministic test environments for AI coding agents (agent loops rerun tests);
5 reproducible evaluation environments for AI labs (SWE-bench-style task flakiness); 6 test receipts for audit and
compliance; 7 judging AI-written pull requests by test behaviour; 8 cheap CI minutes plus proof; 9 Go and Java
parallel with proof; 10 monorepo test selection; 11 deterministic replay debugging of CI failures; 12 end-to-end
browser test flakiness; 13 a database per test or per lane as a product of its own; 14 fast local test runs on the
developer's machine.
Added by this session (before scoring): **15** repairing parallel-induced flakiness in suites that already run in
parallel (they retry instead of fixing); **16** time-bomb / clock-dependent test detection (run the suite at shifted
clocks and time zones before the date arrives); **17** network record/replay for tests as a product (hermetic tests
without hand-written mocks).

## 6. Volume method (section 1 "Volume"; S1 method adapted, fixed here)

### 6.1 Frame and sample (S1 section 1, with two changes stated here)
Frame per language L in {JavaScript, TypeScript, Python, Go, Java}: `language:L stars:>=10 pushed:>=2026-09-01
archived:false fork:false` (S1 frame; Go and Java added for candidate 9). Sampling unit: one creation day d in
[2010-01-01, 2026-11-30], drawn with `random.Random(7)` without replacement; for each drawn day all 5 languages
(`gh api -X GET search/repositories`, `per_page=100`, all pages, max 1,000; a day above 1,000 split by stars as S1).
Excluded: owner `Mircoguidetti`, names containing `fenvix`.
- Change 1 (budget): inside each (day, language) cell at most k = 4 repositories are read, drawn with
  `random.Random(f"{d}|{L}")` from all the cell's results; the cell weight is total_count / read.
- Change 2 (route): repository files are read with `git clone --depth 1 --filter=blob:none --no-checkout` over HTTPS
  (the proxy refuses REST reads of third-party repositories; git works in this session), then the tree listing
  (`git ls-tree -r --name-only HEAD`) and a checkout of the named files only. No REST content reads, no Actions.
- D = 100 drawn days (stop: 100 days read, or 2026-12-04 12:00 UTC; the reached D is reported).

### 6.2 Estimator and interval
For candidate c with languages L_c: T_c = sum over drawn days and L in L_c of (days in interval / D) x total_count(d, L)
x marked(d, L) / read(d, L). 95% interval: cluster bootstrap over drawn days (resample D days with replacement, 2,000
replicates, `random.Random(11)`), percentiles 2.5 and 97.5. The **volume lower bound** is the 2.5th percentile. Unit:
public GitHub repositories (stars >= 10, pushed in the 90 days before LAUNCH). Bar: lower bound >= 5,000.
Read errors (clone fails, timeout 120 s) are counted per cell; they are excluded from read(d, L) and reported.

### 6.3 Files read per sampled repository
Tree listing; root `package.json`; every `.github/workflows/*.yml|*.yaml`; `pyproject.toml`, `requirements*.txt`,
`setup.py`, `setup.cfg`, `tox.ini`, `pytest.ini`; `jest.config.*`, `vitest.config.*`, `vite.config.*`, `.mocharc.*`,
`playwright.config.*`, `cypress.config.*`; `go.mod`, `Makefile`; `pom.xml`, `build.gradle`, `build.gradle.kts`,
`gradle.properties`, `src/test/resources/junit-platform.properties`; `nx.json`, `turbo.json`, `lerna.json`,
`pnpm-workspace.yaml`, `rush.json`, `pants.toml`, `MODULE.bazel`, `WORKSPACE`, `WORKSPACE.bazel` (root only). Names in
manifests normalised as S1 section 2 (npm lower-case, Python PEP 503, extras and versions removed); dependency = any
dependency section (npm: dependencies, devDependencies, peerDependencies, optionalDependencies; Python: S1 list).

### 6.4 Shared definitions
- **test files**: tree paths outside `node_modules/`, `vendor/`, `dist/`, `build/`, `third_party/` matching
  `\.(test|spec)\.[cm]?[jt]sx?$`, or `(^|/)(__tests__|tests?|spec|e2e)/.*\.[cm]?[jt]sx?$`, or `(^|/)test_[^/]*\.py$`,
  or `_test\.py$`, or `_test\.go$`, or `(^|/)src/test/.*\.(java|kt|groovy)$`.
- **runner**: npm dependency `jest|vitest|mocha|ava|@playwright/test|cypress|jasmine|tap|uvu`, or a `node --test`
  script; Python `pytest` dependency or a pytest config section or `manage.py test` in a workflow; Go: >= 1 `_test.go`;
  Java: >= 1 file under `src/test/`.
- **CI tests**: a workflow `run:` line (or a package script it calls, resolved one level) invoking the runner
  (`jest|vitest|mocha|ava|playwright test|cypress run|pytest|python -m pytest|manage.py test|tox|nox|go test|mvn .*test|mvn verify|gradle.* test|./gradlew .*(test|check|build)|npm (run )?test|yarn test|pnpm test`).
- **serial** (db-serial-count PREREG section 2 table, applied to package.json scripts, workflow run lines and the
  runner config): jest `--runInBand|-i|--maxWorkers[= ]1|-w[= ]?1` or config `maxWorkers: 1`; vitest
  `--no-file-parallelism|--fileParallelism[= ]false|--maxWorkers[= ]1|singleFork|singleThread` or config
  `fileParallelism: false|singleFork: true|singleThread: true|maxWorkers: 1`; mocha without `--parallel`/`-p` and no
  `parallel: true` (default-serial); pytest without any `-n`/`--numprocesses` value other than 0 and without
  `pytest-xdist`'s `--dist` (default-serial); Django `manage.py test` without `--parallel` (default-serial); Go
  `go test` with `-p[= ]1`; Java: Maven surefire/failsafe without `forkCount` > 1 / `parallel` and Gradle without
  `maxParallelForks` > 1, and no `junit.jupiter.execution.parallel.enabled = true` (default-serial).

### 6.5 Marker per candidate (a repository counts when all listed conditions hold)
| # | languages | marker |
|---|---|---|
| 1 | JS, TS, Python | runner + serial + >= 50 test files (sensitivity row: >= 20) |
| 2 | JS, TS, Python | runner + CI tests + >= 50 test files |
| 3 | JS, TS, Python | runner + a retry marker: jest `retryTimes`, vitest/playwright/cypress config `retry:`/`retries:`, mocha `retries`, Python dependency `pytest-rerunfailures|flaky|pytest-retry|pytest-flakefinder`, `--reruns`, or a workflow `uses:` of `nick-fields/retry|Wandalen/wretry.action` around a test command, or a test file path containing `flaky` |
| 4 | JS, TS, Python | runner + an agent instruction file at root: `AGENTS.md|CLAUDE.md|GEMINI.md|.cursorrules|.windsurfrules|.github/copilot-instructions.md` or a `.cursor/rules/` directory |
| 5 | Python, JS, TS | dependency `swebench|inspect-ai|inspect_ai|lm-eval|openai-evals|evals|terminal-bench|harbor|swe-rex|openhands-ai|sweagent|deepeval|promptfoo` (secondary unit, organisations: distinct owners from code search `"swebench" filename:pyproject.toml` and `"inspect-ai" filename:pyproject.toml` / `requirements.txt`, first 1,000 results each; bar 1,000 organisations) |
| 6 | all 5 | CI tests + a workflow `uses:` of `actions/attest-build-provenance|actions/attest|slsa-framework/slsa-github-generator|sigstore/cosign-installer|in-toto` |
| 7 | JS, TS, Python | runner + CI tests + an AI pull-request author or reviewer configured: `.coderabbit.yaml|.coderabbit.yml`, `.github/workflows/copilot-setup-steps.yml`, a workflow `uses:` of `anthropics/claude-code-action|openai/codex-action|coderabbitai/|google-github-actions/run-gemini-cli`, or `.github/copilot-instructions.md` |
| 8 | JS, TS, Python | CI tests on a GitHub-hosted runner (`runs-on:` starting `ubuntu-` / `windows-` / `macos-` / `${{ matrix`) |
| 9 | Go, Java | Go: >= 20 test files and `go test` with `-p[= ]1` in a workflow or Makefile, or a workflow `services:` with a database image (`postgres|mysql|mariadb|mongo`); Java: >= 20 test files and default-serial (6.4) |
| 10 | JS, TS, Python | runner + a monorepo tool file (`nx.json|turbo.json|lerna.json|pnpm-workspace.yaml|rush.json|pants.toml|MODULE.bazel|WORKSPACE|WORKSPACE.bazel`) or `workspaces` in root package.json |
| 11 | all 5 | CI tests + in a workflow: `uses:` `mxschmitt/action-tmate|lhotari/action-upterm|csexton/debugger-action`, or an `actions/upload-artifact` step with `if:` containing `failure()` |
| 12 | JS, TS, Python | dependency `@playwright/test|playwright|cypress|puppeteer|selenium-webdriver|webdriverio|@wdio/cli|pytest-playwright|selenium` + CI tests |
| 13 | all 5 | CI tests + workflow `services:` with an image matching `postgres|mysql|mariadb|mongo` or a dependency `testcontainers|@testcontainers/*|testcontainers-*` (Go `github.com/testcontainers/testcontainers-go` in go.mod, Java `org.testcontainers`) |
| 14 | JS, TS, Python | runner + >= 50 test files + a package script or Makefile target named `test*` (local run) |
| 15 | JS, TS, Python | runner + not serial (6.4) + retry marker (row 3) + >= 20 test files |
| 16 | JS, TS, Python | dependency `freezegun|time-machine|@sinonjs/fake-timers|sinon|timekeeper|mockdate|timekeeper|libfaketime|pytest-freezer|pytest-freezegun` |
| 17 | JS, TS, Python | dependency `vcrpy|pytest-recording|pytest-vcr|betamax|nock|@pollyjs/core|msw|replayjs|yakbak|talkback|responses|respx|pytest-httpserver` (`responses`, `respx`: hand mocks; counted in a separate sensitivity row) |

Each marker gets unit tests (`test_markers.py`) on hand-written fixtures before the sample is read. Hand check: 30
random (seed 8) sampled repositories, every marker, agree with the rule in >= 27; otherwise the rule is fixed (listed in
"Changes after PREREG") and every row is re-scored.

## 7. Miss definitions (section 1 "Miss"; written before scoring)
| # | miss |
|---|---|
| 1, 8, 9, 14 | a test marked PROVEN (engine verify equal) whose outcome differs from serial |
| 2, 10 | a skipped test (proof cache / selection) whose fresh run outcome differs from its cached outcome |
| 3, 11, 12, 15 | a red claimed reproducible (engine replay) that does not reproduce on replay (10 replays, any non-red = miss) |
| 4, 7 | a test result the engine reports as deterministic (same outcome on 10 runs under `--det`) that differs on an 11th run with a different seed of the non-controlled inputs (fresh tmp dir, other port base) |
| 5 | an evaluation task the engine reports stable (10 of 10 same verdict under `--det`) that differs on the next run |
| 6 | a receipt whose recorded per-test outcomes differ from a re-run of the same commit under the receipt's recorded inputs |
| 13 | a test proven isolated (per-lane database) whose outcome differs from serial on one shared database |
| 16 | a test the engine reports clock-independent (same outcome at the 5 shifted clocks: now, +1 day, next 1 Jan, next DST change in America/New_York, +1 year; TZ UTC and Pacific/Kiritimati) whose outcome differs at another shifted clock in the same list on a second run |
| 17 | a test recorded and replayed (network replay) whose replayed outcome differs from its live outcome on the same commit within 1 hour |

## 8. Competitor search protocol (section 3.2.b), recorded in `search/<candidate>.md`
- Tool: this session's WebSearch (and a fetch subagent for pages). Each search row: date, exact query, top results
  read (URL), new competitors found (name). At least 8 searches per candidate with different wordings: (1) the problem
  in the buyer's words, (2) the solution's words, (3) "alternative to <competitor>" for each competitor found, plus
  GitHub repository and topic search (`gh api -X GET search/repositories`), YC company directory search
  (ycombinator.com/companies), Product Hunt, G2 (or similar listing), and the "compare"/"alternatives"/"vs" pages of
  every competitor found.
- Seed list, each checked for every candidate it could touch (and the check recorded, "not relevant because ..." is a
  recorded check): Depot, Namespace, RunsOn, Ubicloud, WarpBuild, BuildJet, Cirrus Runners, Blacksmith, BuildPulse,
  Datadog Test Optimization, Launchable/CloudBees, Trunk Flaky Tests, Buildkite Test Engine, CircleCI, Gradle
  Develocity, Knapsack Pro, Currents, Mergify, Codecov, Nx Cloud, BuildBuddy, EngFlow, Antithesis, Replay.io, Undo,
  rr/Pernosco, Meticulous, E2B, Daytona, Modal, Runloop, Neon (branching).
- Stop: after the seed list and two consecutive searches adding no new competitor.
- `competitors.csv`: name, url, candidate(s), claim (quoted or close paraphrase), price (as listed, or "not listed"),
  read_date. Every competitor named anywhere in the output has a row.

## 9. Gap score and margin selection
- Gap 0-3 (section 3.2.c) per candidate, written to `gaps.md` and committed before any margin measurement, each with
  the competitor rows it rests on.
- Ranking for margin measurement: rank by volume lower bound (descending, rank 1 = largest) + rank by gap (descending);
  ties broken by gap, then by volume lower bound. Candidate 1 is measured in Part A regardless; the top 3 of the
  others (by the rank sum) get a margin measured on >= 3 public repositories with existing engine pieces (harness code
  only). Margin repositories: for each measured candidate, the first 3 sampled repositories (sample order) carrying its
  marker that clone, install and run their suite in this container within 1 hour each; more are added (same order)
  until (c) has >= 1 event on each of 3 repositories or 15 repositories were tried.
- Others: a reasoned margin labelled UNKNOWN or DECLARED.

## 10. Files
`PREREG.md` (this), `REPORT.md`, `rows.jsonl` (Part A runs, one line per run: repo, arm, cores, run, wall_s, per-test
outcomes file, exit, machine, commit), `sample.jsonl` (volume sample, one line per read repository: day, language,
cell total_count, read, markers), `cells.jsonl` (per (day, language): total_count, read, errors), `prices.csv`,
`competitors.csv`, `declared.csv`, `search/<candidate>.md`, `gaps.md`, `check.py` (recomputes every table number from
the raw files and exits 0 only when all match).
