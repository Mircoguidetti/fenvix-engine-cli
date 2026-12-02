DONE

# DB lanes v1: report

Branch `claude/db-lanes-v1`, created from `claude/release-1` at 028dfbf6; nothing merged into `claude/release-1`.
Sources: spec `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261201-db-lanes-v1.md`, review
`gstack/projects/Mircoguidetti-new-brain/main-eng-review-dbl-v1-20261201.md`, probes `.../dbl/probes/` (new-brain `main`,
read only, attached with `add_repo` after the founder authorized it).

**Status.** Everything is built and every test T1-T24 passes on this branch. The two points the first report left open
(38ca83f, NOT DONE) were answered by the founder and written into the review as "Amendment after the build" (A1, A2);
both are now applied (section "Amendment after the build"). The independent `/review` of eaea777 (new-brain
`dbl/code-review-1.md`, NOT PASSED) found 4 BLOCKING and 6 IMPORTANT issues. All are fixed, each test-first, and the
amendment A3 the founder added for B4 is built (section "Code review 1"). Round 2 (`dbl/code-review-2.md`, on
c47364b) confirmed every round-1 fix and found one new BLOCKING (N1) and two IMPORTANT (N2, N3). All three are fixed
test-first, along with the minors N4 and N5 (section "Code review 2"). Round 3 (`dbl/code-review-3.md`, on 012ff69)
PASSED with no BLOCKING issue. Its two IMPORTANT items, I1 and I2, are fixed (section "Code review 3"). The coordinator
then found one more gap against the plan: S4's declared limits were not shown next to the proof. That is fixed too
(section "Declared limits next to the proof"). Finally the founder's amendment A4 makes S6 a switch, off by default;
it is built (item 4 of "Amendment after the build"). A narrow review of d25f17d (round 5 in `dbl/code-review-3.md`)
PASSED, with two small fixes, now made (section "Round 5"). Nothing is open; the merge waits for the coordinator.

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
existing files changed are `node/src/parallel.js`, `node/src/repro.js`, `node/src/parallel-rerun.js` and
`runner/fenvix-run` (code). `parallel-rerun.js` changes only in form: the one-lane re-run's argument builder moved into
an exported `rerunArgv` that the hazard re-run itself calls, with the same output (I4). The others are additions: `node/bin/detjs.js`, `node/src/{jest/cli,jest/worker,nodetest/cli,vitest/cli,session}.js`
and `runner/bootstrap.sh`.

## Final run on this branch

At commit 1de9435 (round 5 fixed; the report commits after it change no code). MEASURED, this branch:

- `python3 -m pytest -q -p no:cacheprovider tests/test_dblanes.py tests/test_dblanes_e2e.py` → `88 passed in
  1007.26s` (62 unit, 26 E2E). Before round 5, at d25f17d, it ran twice in a row: `85 passed in 1038.07s`, then
  `85 passed in 1018.13s`.
- `cd node && node --test test/dblanes-seams.test.js` → tests 5, pass 5, fail 0.
- `python3 harness/dblanes/probe_parity.py .../dbl/probes` → `PARITY OK`, exit 0.
- Python runner tests (the criterion 5 command), at d25f17d → `1 failed, 161 passed, 1 skipped`, the same failing
  test as on trunk. Round 5 changes only R8's log rule and one declared-limit text, which those tests do not load.
- Node suite: last run at 8c683bb, after code review 1. It gave tests 1275, pass 1267, fail 4, cancelled 3, skipped 1
  (trunk 028dfbf6: tests 1270, pass 1257, fail 8, cancelled 4). No test fails on the branch that does not fail on
  trunk; evidence in `harness/dblanes/evidence/node-suite-after-code-review-1.txt`. Round 2 changes on the node side
  only `dblanes-merge.js` (loaded by `detjs db-lanes-*` alone) and one added export in `vitest/cli.js`, so the suite was
  not re-run.

**The first full run after round 2's fixes** (`harness/dblanes/evidence/code-review-2-final-run-1.txt`) had 2 unit
failures:
- **T20's error case (a fault of my N4 fix).** I had first made R7 drop every database named like the run's. That also
  dropped the database T20 creates itself under the third copy's name to make R2 fail. R7 now drops only a name for
  which this run sent `CREATE DATABASE` while the name did not exist. The N4 test simulates exactly that, and T20's
  error case is the control.
- **T5 got lanes once** with its busy session apparently in place. It passed alone twice, in the full unit file, and in
  the full run above. The cause is UNKNOWN, because the cluster and its log are gone with the test session. T5 now puts
  the busy session's exit status and the job database's sessions in its failure message. T5's check itself is
  unchanged.

The first full run after the fixes (`harness/dblanes/evidence/code-review-1-final-run-1.txt`) had 19 unit failures,
all from one cause:
- T5's busy session (`pg_sleep(12)`) ended before R2 reached the copy, because R2's start dumps grow with the cluster's
  databases and this round added some;
- so R2 succeeded, and the test did not clean up;
- the `postgres` database therefore stayed locked for every later unit test.

**Change to an existing test, timeout:** T5 (`test_t5_busy_job_db_gets_no_lanes`, a test of this branch) now holds its
session with `pg_sleep(120)` and terminates it in `finally`, so the session outlives R2 whatever the dumps take. If R2
does succeed, the test cleans up before it fails. What T5 checks is unchanged.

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
| T24 | `tests/test_dblanes.py` (E9, S6, and code review 1 B1: continuation and stray lines, a live multi-line statement) + `tests/test_dblanes_e2e.py` (superuser bypass → unproven) | pass |
| Code review 1 | B2, I1, I2, I5 in `tests/test_dblanes.py`; B4/A3, I4, I6 in `tests/test_dblanes_e2e.py`; B3 in T7, I3 in T17, M2 in T1 (table in section "Code review 1") | pass |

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
3. **A3** (`.resolves`/`.rejects` wrappers are not assertions): built with code review 1's B4.
4. **A4, S6 is a switch, off by default.** GitHub's runner prints a service container's whole log into the job log
   when it stops the containers, so S6's statement log would put every test statement into the customer's CI log.
   - **Off (the default):** no `log_statement` is set on lane or chain databases. R8's statement-line rules do not
     run: watched names, continuations, long messages and stray lines. The S6 line next to the proof says that reads
     hidden on purpose are not watched (a superuser `SET track_counts = off`, `ctid` reads, `dblink` or `postgres_fdw`
     from inside the server, the `log_*` settings), and that `--db-strict` watches them.
   - **On (`fenvix-run node --db-strict`, or `FENVIX_DB_STRICT=1`):** S6 runs exactly as built before. The summary
     shows S6's function-body limit and says that every lane statement is in the database's log, which goes into the
     CI job log. `database_lanes.strict` records the mode.
   - **Both modes:** E9, R8's refused-line rule and R8's SQLSTATE rules run in both modes.
   - **Two changes that follow from it:**
     - the self-test checks its statement line only when strict is on; it checks the failed login and the 57014 line
       in both modes;
     - I5's end-of-run line is now a `RAISE LOG` from a `DO` block, which is logged whether or not `log_statement` is
       set.
   - **Tests, failing first** (`harness/dblanes/evidence/a4-before.txt`):
     - `test_s6_off_by_default_live` (no `log_statement` on a lane and no statement line without the switch; both with
       it);
     - `test_s6_off_r8_keeps_refused_and_class_rules`;
     - `test_s6_off_by_default_e2e` (off: the read-hiding file stays proven and the S6 line is next to the proof; on
       with `FENVIX_DB_STRICT=1`: the file is unproven);
     - T24's end-to-end test now runs with `--db-strict` and checks the CI-job-log line.
   - **Test changes:** T24's unit tests that need statement lines pass `strict=True`, and the log-fixture tests call
     `r8(..., strict=True)`. Their checks are unchanged; they test the switched-on mode the rules belong to.

## Code review 1 (new-brain `dbl/code-review-1.md`, on eaea777)

Each fix has a new test, seen failing on the code before the fix:
- evidence: `harness/dblanes/evidence/code-review-1-before.txt`;
- the end-to-end ones ran on a worktree at eaea777 with the new tests.

All pass now (section "Final run").

| Item | Fix (`runner/dblanes.py` unless named) | Test, failing first |
|---|---|---|
| B1 (S6 bypass: watched name on line 2) | `parse_log` appends TAB-started continuation lines to the previous line's message. Once the first prefixed line is seen, any other non-empty line is a stray line: R8 marks every file of every lane at that time as touching everything | `test_t24_watched_name_on_a_continuation_line` (simple and extended protocol); `test_t24_unparsed_line_in_the_run_touches_all`; `test_t24_lane_multi_line_statement_live` (live server) |
| B2 (exception after R2 crashes the job) | Every engine error after R2 is caught and becomes R6 (`engine error: ...`), then R9 if a cluster check fails, then R7. An R9 that cannot finish is S3 (not proven). `fenvix-run` also falls back to trunk if `run_node` raises | `test_b2_docker_logs_failure_goes_r6`; `test_b2_chain_copy_failure_goes_r6`; `test_b2_undo_failure_is_not_proven` |
| B3 (`- # comment` crashes every job) | `_split_key("")` returns no key; `read_workflow` maps any reader exception to "E2 unreadable"; `run_node` turns an exception from `eligible()` into "not eligible" (trunk) | `test_t7_comment_sequence_item_fails_closed` (fixture `pg_comment_item.yml`) |
| B4 / A3 (`.resolves` wrapper read as an assertion) | `repro.exceptionOf` records a 6th element, a wrapper mark, read on the whole message. It matches Jest's "Received promise rejected instead of resolved" (and the reverse), Jest's "value must be a promise", Vitest's "promise rejected ... instead of resolving" (and the reverse), and node:assert's "Got unwanted rejection" and "Missing expected rejection". `assertion_only` accepts a record only with that mark present and empty; a missing mark counts as not an assertion (fail safe) | `test_t23_resolves_wrapper_is_not_an_assertion` (Vitest, Jest: a driver timeout inside `await expect(q()).resolves`) |
| I1 (signal during R2) | `prepare` installs the R7 handlers as soon as the run's state exists; `cleanup` puts the previous handlers back (M4) | `test_t20_sigterm_during_prepare` (SIGTERM between copy 1 and copy 2) |
| I2 (admin password in the uploaded output) | The lane and chain configurations are written to a 0700 temporary directory outside `out` and removed when the run ends | `test_i2_no_credentials_left_in_out` |
| I3 (verifiers in logs, summary and argv) | A statement carrying `PASSWORD '...'` goes to psql through stdin. Error messages and R9's statements are redacted (`PASSWORD <redacted>`), and `snap_lines` shows a verifier only as `verifier:<sha256 prefix>` | `test_t17_role_verifiers_never_leave` |
| I4 (chain run drops option values) | The chain run's arguments come from trunk's own builder. It is now exported as `rerunArgv` from `node/src/parallel-rerun.js`, reached through a new `detjs db-lanes-args` | `test_t14_chain_args_keep_option_values` (Vitest, Jest with `--testTimeout 30000`) |
| I5 (log read not known complete) | After each run, one end-of-run statement per lane or chain database (`SELECT 1 /* fenvix_end_<run> */`). The log is read again until every one is in it; past 30 s (a limit this build chose) the run goes to R6 | `test_i5_log_read_waits_for_end_markers` |
| I6 (`connect_service` from the footprint only) | R10 Proven's assertion-only rule also applies when the file's widened window shows measured reads or writes on its lane database (a connection its own process did not open). Applied in `judge` and in the chain recheck | `test_t23_child_process_connection_counts` (the query runs in a child process) |
| M2 | R2.4's statements go to psql as one script through stdin, so a comment or setting holding a newline is copied | `test_t1_comment_with_newline` |
| M4 | handlers restored (with I1) | |
| M5 | the duplicated Vitest chain-argument code is gone (with I4) | |
| M6 | after chains on the A1 path the exit code is `max(merged, lane exit, 1)`, so a lane exit 2 stays 2 | |

Also changed: when `judge` sends a job to R6 because every failed record belongs to unproven files (or because
coverage is on), the summary still lists the proven and unproven files.

**Not fixed (not one-line; each fails closed or costs speed only):**
- **M1:** the reader refuses flow mappings with `${{ }}`, which costs lanes on those workflows;
- **M3:** counter keys `schema.relname` could collide, but `measure.sql` is the review's reference and the parity check
  holds it identical;
- **M7:** T19's `max_connections` case is still unit-only;
- **M8, M9:** notes only.

**An observation on I4.** Trunk's builder keeps the user's Vitest `run` when it is not the first argument. `fenvix-run`
puts `--det` first, so the re-run (and now the chain run) reads `run --det ... run ...`, and Vitest takes the second
`run` as a file filter. In a chain run, a file the plan does not name changes the run's lanes. The chain check then
sees lanes that differ from the chains and sends the job to R6. That is slower, never a wrong result. Trunk's hazard
re-run is unchanged, as the coordinator asked.

## Code review 2 (new-brain `dbl/code-review-2.md`, on c47364b)

Each fix has a new test, seen failing on c47364b's code: `harness/dblanes/evidence/code-review-2-before.txt`.

| Item | Fix | Test, failing first |
|---|---|---|
| N1 (BLOCKING: a failure between R2 and the run left the locks) | The output folder and the configuration directory are now made inside the block whose `finally` is R7, so a failure there is R6 with R7. `prepare` catches every exception type, not four, so nothing leaves R2 without R7 | `test_n1_failure_right_after_prepare_runs_r7` (`mkdtemp` fails with ENOSPC right after R2) |
| N3 (a statement over 4 KB may be split in the log) | Any logged lane or chain statement whose whole message is 4000 bytes or longer makes every file of every lane at its time touch everything. The engine's own measurement statements are exempt by exact text (`ENGINE_STMTS`); the longest is 3934 bytes and logs at about 4050 bytes with the prefix, MEASURED on PG16 here. A fragment that is neither prefixed nor a TAB continuation was already a stray line (B1) | `test_t24_long_statement_split_by_another_line`; control `test_t24_engine_measurement_is_not_a_long_statement` |
| N2 (Vitest positional filter: chains always end in R6) | For the chain run only, `detjs db-lanes-args` drops the job's own Vitest subcommand and positional file filters, found with the project's own Vitest CLI parser. If dropping them would change any other parsed option, nothing is dropped (R6, speed only). This also removes the second `run` noted in round 1. Trunk's hazard re-run is unchanged | `test_t14_vitest_positional_filter_keeps_chains` (`tests/` as the filter) |
| N4 (a copy finished during a signal is left) | R7 also drops any database named `fenvix_(lane|chain)_<run>_<k>` of this run, not only those R2 recorded | `test_n4_r7_drops_a_copy_it_did_not_record` |
| N5 (redaction after cutting) | Messages are redacted before they are cut, and the pattern also matches a quote that never closes | `test_n5_redaction_of_a_cut_statement` |

N6 (the `- # comment` workflow gets no lanes) and N7 (the T5 change is sound) need no change.

## Code review 3 (new-brain `dbl/code-review-3.md`, on 012ff69: PASS)

Evidence: `harness/dblanes/evidence/code-review-3-before.txt`.

- **I1: T5 was a fixture artifact.** The fixture gives the app role `statement_timeout = '12s'` in the job database
  (`tests/dblanes_pg.py`), which cancels T5's busy `pg_sleep(120)` after 12 s. MEASURED: `exit 1 after 12.0 s;
  ERROR: canceling statement due to statement timeout`. So whenever R2 took longer than 12 s to reach its first copy, it
  met an idle database.

  **Change to an existing test:** T5 (a test of this branch) now runs `SET statement_timeout = 0` before
  `pg_sleep(120)`. A wrapper on `Prepared._copy` asserts, at R2's first copy, that the busy session is still alive and
  active; if it is not, the test fails as "fixture broken", never as "got lanes". What T5 checks is unchanged. The
  round-2 failure marked UNKNOWN above is this cause.
- **I2: a split tail on a non-statement line.**
  - `r8` now looks for watched names in the continuation text of every log message, from any database or background
    process, not only in statement lines. One found there makes every file of every lane at that time touch
    everything. A line after a window's after-run measurement marks nothing in that window.
  - The 4000-byte rule now applies to every message of a lane or chain database, with the engine's own measurement
    statements still exempt.
  - Tests, failing first: `test_t24_tail_on_a_non_statement_line`, with the tail after an ERROR line of another lane,
    of `template1`, or of a background process; and `test_t24_long_non_statement_message`.

## Declared limits next to the proof (eng review S4, S6, S7; amendment A2)

- **Before:** the plan says the declared limits are "shown next to the proof", but neither `runner/dblanes.py` nor
  `runner/fenvix-run` wrote them anywhere.
- **Now:** when a job ran with database lanes, `summary.json` has a `declared_limits` list right after `proof`, and the
  step summary has a "Declared limits (database lanes)" section. Each limit is one short line
  (`declared_limits(strict)` in `runner/dblanes.py`):
  - **S4:** a lane database's name, oid and activity counters differ from the serial run's, and are outside the proof;
  - **S6, depending on the switch (A4):**
    - off: reads hidden on purpose are not watched, and `--db-strict` watches them;
    - on: SQL inside a function body is not seen, and the statement log goes into the CI job log;
  - **S7:** cluster-wide views (`pg_stat_activity`, `pg_locks`, connection counts, other lanes' `pg_database` rows)
    show the other lanes;
  - **S7:** a superuser connection option that silences the log is not seen: `-c log_min_messages=panic` with S6 off,
    and also `-c log_statement=none` with it on (round 5).
- **A2:** when the job's workflow runs it in a `container:` and lanes were not used, the A2 line alone is written ("one
  lane, as today").
  - In a container job the service is reached by its name on the job's network, so outside that network the run
    stops at E3, before E7.
  - The A2 line is therefore tied to "the job runs in a container", whatever check stopped the lanes.
- **Tests, failing first** (`harness/dblanes/evidence/declared-limits-before.txt`):
  - `test_declared_limits_next_to_the_proof` (E2E: `summary.json` and the step summary);
  - `test_declared_limit_a2_container_job` (E2E, fixture `pg_container.yml`);
  - `test_declared_limit_a2_from_run_node` (unit, with a no-container control).

## Round 5 (new-brain `dbl/code-review-3.md`, "Round 5", on d25f17d: PASS)

Both fixes are test-first; evidence in `harness/dblanes/evidence/round-5-before.txt`.

1. **An unreadable log line is conservative in both modes.**
   - **Before:** with S6 off, a line R8 cannot parse or join (a stray line) was ignored. A rare split of an error
     message over 4 KB could then lose a timeout or cancel error, and a file would stay proven.
   - **Now:** in both modes, such a line makes every file of every lane at its time unproven. In strict mode it also
     still touches everything, as before. A line after a window's after-run measurement marks nothing there.
   - Test: `test_unreadable_line_unproves_every_lane` (off and on).
2. **S7's connection-option line now depends on the mode.**
   - Off: "a superuser connection option that silences error lines in the log (`PGOPTIONS='-c
     log_min_messages=panic'`) is not seen".
   - On: the same, plus `-c log_statement=none`.
   - Test: `test_s7_text_per_mode`.

The declared limits staying in the summary after a fallback to one lane is unchanged, as the coordinator asked.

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
  - the self-test reads the log once;
  - after a run, R8 waits up to 30 s for each database's end-of-run line (I5).

  The first two failing mean no lanes; the third means R6.
- **Restoring `template1`.** R9 uses a work database `fenvix_lane_<run>_r9` (dropped by R7) to restore it.
- **R9 and S3.** A change to `pg_parameter_acl` is treated as S3: R6 runs, and the result is not proven.
- **R3 placement.** For Vitest and node:test, R3 is applied in `parallel.js` `enter()`, which both runners call. The
  spec names `vitest/shell.js` and `nodetest/preload.js` instead. For Jest, R3 is applied in the worker preload
  (`jest/worker.js`, keyed by `JEST_WORKER_ID`). T10 and T22 cover all three.
- **Seams outside the spec's table:**
  - `detjs db-lanes-merge` (`node/src/dblanes-merge.js`), which reuses `parallel-rerun.js`'s splice and trace merge for
    R12;
  - `detjs db-lanes-args` (same file), trunk's re-run argument builder for the chain run (I4);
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
| Code review 1: B1-B4 (A3), I1-I6, M2/M4-M6, each test-first; final re-run | ~2.5 h, about half waiting for suites |
| Code review 2: N1-N5, each test-first; final re-run | ~1 h |
| Code review 3: I1, I2; two full runs in a row | ~1 h, mostly waiting for suites |
| Declared limits next to the proof (S4, S6, S7, A2), test-first; final checks | ~0.75 h |
| Amendment A4 (S6 switch), test-first; final checks | ~1 h |
| Round 5 (unreadable lines, S7 text), test-first; final run | ~0.5 h |

## Rollback

Delete the branch; nothing reached `claude/release-1`.
