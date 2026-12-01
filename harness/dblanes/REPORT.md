DONE

# DB lanes v1: report

Branch `claude/db-lanes-v1`, created from `claude/release-1` at 028dfbf6; nothing merged into `claude/release-1`.
Sources: spec `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261201-db-lanes-v1.md`, review
`gstack/projects/Mircoguidetti-new-brain/main-eng-review-dbl-v1-20261201.md`, probes `.../dbl/probes/` (new-brain `main`,
read only, attached with `add_repo` after the founder authorized it).

**Status.** Everything is built and every test T1-T24 passes on this branch. The two points the first report left open
(38ca83f, NOT DONE) were answered by the founder and written into the review as "Amendment after the build" (A1, A2);
both are now applied (section "Amendment after the build"). Nothing is open.

## Acceptance criteria

| # | Criterion | Result |
|---|---|---|
| 1 | T1-T24 written first, failing on 028dfbf6, then passing, with cards | Met, including T14 on the R12 red-at-once path (A1: `test_t14_chains_red_at_once`, failing first in `harness/dblanes/evidence/a1-t14-before.txt`). Failing first: `harness/dblanes/evidence/{unit-before,seams-before,e2e-trunk-028dfbf6}.txt`. Final run on this branch: section "Final run" |
| 2 | T21 founder rule as a real Vitest suite | Met: `test_t21_founder_rule_vitest`. Lanes on one shared db go red (trunk path); with v1, every reported outcome equals the serial run |
| 3 | Probes P1-P20 covered give the same verdicts | Met: `python3 harness/dblanes/probe_parity.py <new-brain>/gstack/projects/Mircoguidetti-new-brain/dbl/probes` → `measure.sql: 7 statements, port: 7; identical: True`, `touched: 2000 random pairs, differences: 0`, `widen/prove/chains/recheck: 2000 random plans, differences: 0`, `PARITY OK` (MEASURED, this branch). P17/P19 shapes against a live server: T12 and T13 |
| 4 | A job outside E1-E9 behaves exactly as trunk | Met. `run_with_db_lanes` calls trunk's `run_detjs` unchanged when `eligible()` says no, and sets no env. Shown by the Python runner tests (same counts on both trees, below), T7 (no services, Redis, matrix → no lanes), and T21's shared-db run (same red as trunk) |
| 5 | No new failure in the existing suites vs trunk | Met; counts below |
| 6 | R7 leaves nothing behind after green, red, error, SIGTERM | Met: `test_t20_cleanup` (green, red, error after copy 2 of 4) and `test_t20_sigterm`. No lane or chain db, no lock, `dbrow(job) == before`, and the customer's `log_line_prefix` is restored |

### Criterion 5: counts (MEASURED, this container)

- Node suite, `cd node && timeout 7000 npm test`:
  - trunk 028dfbf6: tests 1270, pass 1257, fail 8, cancelled 4, skipped 1.
  - branch 259e993: tests 1275, pass 1260, fail 10, cancelled 4, skipped 1. The 5 extra tests are `test/dblanes-seams.test.js`.
  - The failures on both trees come from the same 20 tests; listed in `harness/dblanes/evidence/node-suite-trunk-vs-branch.txt`.
  - On the branch alone, one test failed: `parallel-p041.test.js` "P1 fixed port", in two runner variants, plus their parent suite. It binds the fixed port 45321, and the two suites ran side by side in this container, so both used that port at once. Re-run alone, one tree after the other, `node --test test/parallel-p041.test.js` gives the same result on both: tests 38, pass 33, fail 2, cancelled 3, with the same not-ok list. The vitest P1 test passes on both.
- Python runner tests, `python3 -m pytest -q -p no:cacheprovider tests/test_runner_node.py tests/test_runner_node_p0.py tests/test_runner_proof.py tests/test_runner_wrapper.py`:
  - trunk and branch both: 161 passed, 1 failed, 1 skipped. The same test fails on both: `test_runner_wrapper.py::test_order_dependent_failure_is_reported_flaky_with_replay`. Evidence: `harness/dblanes/evidence/python-runner-trunk-vs-branch.txt`.
- The rest of the Python suite (detpy runners: django, doctest, nose2, unittest, ward, zope) was not run on either tree. It needs the `detpy` wheel, which is not installed in this container (`python3 -c "import detpy"` → `ModuleNotFoundError: No module named 'detpy'`). This branch changes no Python file those suites import. Result: UNKNOWN.

Changes to existing tests, validators, CI steps, timeouts, thresholds, snapshots or suppressions: **none**. The only
existing files changed are `node/src/parallel.js`, `node/src/repro.js` and `runner/fenvix-run` (code, 7 deleted lines in
all). The others are additions: `node/bin/detjs.js`, `node/src/{jest/cli,jest/worker,nodetest/cli,vitest/cli,session}.js`
and `runner/bootstrap.sh`.

## Final run on this branch

At commit 8e7df33 (A1 applied; the report commit after it changes no code). MEASURED, this branch:

- `python3 -m pytest -q -p no:cacheprovider tests/test_dblanes.py tests/test_dblanes_e2e.py` → `51 passed in 552.21s`
  (34 unit, 17 E2E: the 16 before plus `test_t14_chains_red_at_once`).
- `cd node && node --test test/dblanes-seams.test.js` → tests 5, pass 5, fail 0.
- `python3 harness/dblanes/probe_parity.py .../dbl/probes` → `PARITY OK`, exit 0.
- Python runner tests (criterion 5 command) at 8e7df33 → `1 failed, 161 passed, 1 skipped`, the same failing test as on
  trunk. The node suite was not re-run after A1, because A1 changes only `runner/dblanes.py` and that suite does not
  load it.

## Tests (each keeps its card in the docstring or comment: `protects`, `fails_when`, `no_claim`)

| T | Where | Status (branch) |
|---|---|---|
| T1, T2, T3, T4, T5 | `tests/test_dblanes.py` (live PG16 cluster, `tests/dblanes_pg.py`) | pass |
| T6, T7 | `tests/test_dblanes.py` (E4, E8, E2 on workflow fixtures) | pass |
| T8 | `tests/test_dblanes_e2e.py` (drop-by-name, hard-coded job name) | pass |
| T9, T11 | `node/test/dblanes-seams.test.js` (hazards unit; Vitest and Jest integration with a fake `psql`) | pass |
| T10 | `tests/test_dblanes_e2e.py` (Vitest, Jest, node:test) | pass |
| T12, T13 | `tests/test_dblanes.py` (P17 cases against the server; P19 rule) | pass |
| T14 | `tests/test_dblanes_e2e.py`: `test_t14_chains` (`--det-workers=7`, one file per lane) and `test_t14_chains_red_at_once` (A1: P19 plus a proven red file, `--det-workers=8`) | pass |
| T15, T16 | `tests/test_dblanes.py` (log fixtures; live self-test) | pass |
| T17 | `tests/test_dblanes.py` (P9/P11 undo/restore; restart reported) | pass |
| T18, T19 | `tests/test_dblanes_e2e.py` | pass |
| T20 | `tests/test_dblanes.py` (green, red, error after copy 2 of 4, SIGTERM) | pass |
| T21 | `tests/test_dblanes_e2e.py` | pass |
| T22, T23 | `tests/test_dblanes_e2e.py` | pass |
| T24 | `tests/test_dblanes.py` (E9, S6) + `tests/test_dblanes_e2e.py` (superuser bypass → unproven) | pass |

Failing first (MEASURED, trunk 028dfbf6):
- unit: `tests/test_dblanes.py` stops at collection with `ModuleNotFoundError: No module named 'dblanes'`;
- seams: tests 5, pass 2, fail 3 (the T9 unit and the T9/T11 "with database lanes" cases for Vitest and Jest);
- E2E: 16 failed in 108.50s.

The two seam tests that pass on trunk are the "without database lanes" controls.

## Amendment after the build (review section of that name; founder "Si")

1. **A1, R12 red at once.** When R5 holds and a proven file is red, the job is red, and the unproven files' chains (R11)
   still run before the report. Every reported outcome is then a proven lane outcome or a chain outcome (C12). Built in
   `runner/dblanes.py`:
   - `judge()`: a proven red no longer returns before the chains when unproven files exist;
   - `run_node()`: after a merged chain run, the exit code stays at least 1 (the job's colour does not change);
   - the summary's `database_lanes.result` reads `lanes + chains (a proven file failed (...): red at once (R12))`.

   A failed chain check still goes to R6 as before. On this path R12's existing "coverage on with unproven files → R6"
   rule also applies before the chains, as it does without a proven red. That is not a new rule.

   Test first: `test_t14_chains_red_at_once` (card: protects R11 + R12 red at once; fails_when an unproven file's
   reported outcome is its lane outcome, the chains do not run, or the job is not red). On the code before A1, it
   failed with `result: "lanes (a proven file failed (tests/7_r.test.js): red at once (R12))"`, and 2_b and 5_h were
   reported `passed` while the serial run has them `failed`. After A1 it passes (MEASURED, this branch).
2. **A2, container jobs: known limit.** R8's log discovery for a job that runs in a `container:` needs the job network's
   name, which the review does not specify. Such a job fails E7 and runs one lane, as today. No build change. It is to
   be measured with O2 on a fenvix machine.

## Where the implementation reads the review or goes beyond the spec's file table

Each item is a reading of what the review states, kept to the conservative side. None is a new exception that lets a
file be proven.

- **Dumps before the lock.** R9's start dumps are taken just before R2's lock, not after it, because a database with
  `ALLOW_CONNECTIONS false` also refuses `pg_dump`. Nothing connects in between: the run has not started.
- **Statements sent in parts.** Lines that start with `LOG:  execute` count as statement lines for the watched-name
  check, because node-postgres's prepared queries log that way. More lines are flagged, never fewer.
- **Chain runs.** R10's assertion-only Proven rule is also applied to chain targets when they are rechecked. Without it,
  T19 (two chains creating one role) ends as a false red.
- **Services.** E2 treats every service as stateful, so any service besides the one Postgres means no lanes.
- **Workflow file.** The workflow YAML is read by a strict-subset reader. Anchors, tags, flow mappings with nesting and
  similar make E2 "unreadable" → no lanes.
- **Lane count.** E1 reads it from the runner's arguments. Vitest `--fileParallelism` without `--maxWorkers` → no lanes.
- **Waits and log reads.** These are the limits I chose; both are fail-closed:
  - the server must take the engine's `log_line_prefix` within 5 s of the reload;
  - the self-test reads the log once.

  Either failing means no lanes.
- **Restoring `template1`.** R9 uses a work database `fenvix_lane_<run>_r9` (dropped by R7) to restore it.
- **R9 and S3.** A change to `pg_parameter_acl` is treated as S3: R6 runs, and the result is not proven.
- **R3 placement.** For Vitest and node:test, R3 is applied in `parallel.js` `enter()`, which both runners call. The
  spec names `vitest/shell.js` and `nodetest/preload.js` instead. For Jest, R3 is applied in the worker preload
  (`jest/worker.js`, keyed by `JEST_WORKER_ID`). T10 and T22 cover all three.
- **Seams outside the spec's table:**
  - `detjs db-lanes-merge` (`node/src/dblanes-merge.js`), which reuses `parallel-rerun.js`'s splice and trace merge for
    R12;
  - a `coverage` flag passed to `collect` from the three runner CLIs (R12, coverage threshold);
  - `DETJS_DB_LANES` added to `PROOF_ENV`, so a job that sets it itself is not proven;
  - `session.js` copies that file into the detjs dir as 0600 and removes the env var;
  - `bootstrap.sh` installs `dblanes.py` next to `fenvix-run`, as well as `psql`.
- **Docker discovery (O2).** It is DECLARED by the review, not measured here. The tests use a `docker` CLI shim and a
  TCP forwarder standing in for docker-proxy.
- **Cached files.** A file reused from the cache has no boundary measurement, so it counts as touching "all". The effect
  on speed is UNKNOWN.
- **`max_connections` case of T19.** It is covered by T15's log-class unit (53300), not by a fixture suite.

## Numbers

- Lane preparation, `prepare_seconds` in the E2E runs: 3.95 to 7.44 s, for small databases on PG16 in this container,
  including dumps and the self-test. MEASURED, this branch. Not a speed claim: the Target 20 suites (O2) were not run.
- Suite times (MEASURED, this container):
  - DB-lane unit suite: 201-205 s on this branch;
  - E2E: 289 s on this branch, 108.50 s on trunk (where every test fails early);
  - node suite: about 4860 s on each tree, run side by side.

## Time spent per component (ESTIMATED; only commit times were measured)

| Component | Time |
|---|---|
| Blocked start (no access to new-brain) and reading the review and probes | ~0.5 h |
| PG cluster fixture, docker shim, workflow and suite fixtures | ~1 h |
| `runner/dblanes.py` (R1-R10 Postgres side, R7, R9) with T1-T7, T12, T13, T15-T17, T20, T24 | ~2.5 h |
| Engine seams (R3, R4, the R10 channel, `exceptionOf`) with T9, T11 | ~1 h |
| `fenvix-run` orchestration (R11, R12, R5, R6), `db-lanes-merge`, E2E T8, T10, T14, T18, T19, T21-T24 | ~2.5 h |
| Regression runs trunk vs branch, parity check, report | ~2 h, mostly waiting for suites |
| Amendment A1 (test first, fix, final re-run) and A2 (report) | ~0.5 h |

## Rollback

Delete the branch; nothing reached `claude/release-1`.
