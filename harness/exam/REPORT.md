NOT DONE

# Block E: the exam machine — report

Branch `claude/exam-machine` (from `claude/release-1` at 028dfbf65). Work order: new-brain
`gstack/projects/Mircoguidetti-new-brain/specs/20261203-exam-machine.md` at 30bfb43. This file is updated as the
suites run; the table section is filled when each exam finishes.

## What exists

| Piece | File |
|---|---|
| Entry point | `harness/exam/exam.py run --suite <name> --engine '<template>' --out <dir>`; also `qualify` (serial run 1 alone) and `render` |
| Difference rule, unstable check, missing tests, ratio, fit | `harness/exam/rules.py` (pure; unit-tested) |
| Per-test results (JUnit for Vitest/node:test, Jest JSON, fenvix `outcomes.json`) | `harness/exam/reports.py` |
| One job from a clean checkout (checkout, services, install, database preparation, test step), phases timed | `harness/exam/job.py` |
| GitHub median (last 10 successful runs of the job on the default branch, Actions API) | `harness/exam/github.py` + `ghclient.py` (copied from `claude/target-20` 2255ca7) |
| Suite specs | `harness/exam/suites/{rekey,capir,plur,backenly,codex-multi-auth,ironcurtain}.json` |
| Unattended queue (order of the work order; first 3 that pass serially; engine exam + self-test) | `harness/exam/run_queue.sh` |
| Corpus (38 cases) and its runner | `harness/exam/corpus/{cases.json,run_corpus.py,probe_run.sh,probe/}` |
| Manifests | `harness/exam/MANIFEST.sha256`, `harness/exam/corpus/MANIFEST.sha256`; `harness/exam/manifest.py write|check` |
| CI guard | `.github/workflows/exam-guard.yml` |
| Unit tests | `harness/exam/tests/test_rules.py` |

## How a run is made (choices, founder rule 3)

- Every one of the 3 serial and 3 engine runs is the whole job from a clean start: a fresh clone of the pinned commit
  (from a local bare mirror), fresh service containers (a fresh database), cold package caches (npm, pnpm store, yarn,
  XDG cache in the run's own directory), an empty engine cache (`FENVIX_CACHE_ROOT` per run), then install, the
  database preparation steps, the test step. The arms differ only in the test command.
- Phases: checkout, setup (starting the services and waiting for them), install, db_prepare (every workflow step
  between install and the test step: build, lint, typecheck, migrations), test. Our wall = their sum.
- Service images are pulled once outside the timed phases. Docker Hub answered `429 Too Many Requests` to anonymous
  pulls from this network; the same image is then pulled from `mirror.gcr.io` and tagged with the job's name.
- Variables of this agent session (`CLAUDE*`, `ANTHROPIC_*`, ...) are removed from the job's environment (light_measure
  REPORT 4: tools react to them). Proxy variables stay.
- Per-test results come from the runner's own report, written to a path outside the checkout (`{report}`). For
  `fenvix-run node` the reporter arguments are passed through to detjs and the report is written (checked on the
  light_measure F1 fixture); if an engine does not write it, its `outcomes.json` is read.
- Differences: a test with the same outcome in the 3 serial runs and a different one in at least one engine run.
  Each such file then runs 10 more times serially on serial run 3's kept checkout (fresh services and the prepare
  steps marked `db` each time); a test whose outcome changes there (or that is absent) is unstable and not counted.
  Missing: a test present in all 3 serial runs and absent from an engine run, or present in an engine run and in no
  serial run; always counted, never cleared by the 10 runs. A test whose outcome already varies across the 3 serial
  runs is listed as "variable in serial" and not counted.
- "Pass serially" (choosing the suites): serial run 1 completes every phase and the test step exits 0.
- The self-test reuses the 3 serial runs of the same suite's engine exam (`--serial-from`): same reference, the
  engine arm is the serial command itself.
- Toolchains: Node of the declared major, latest of that line from nodejs.org (as the light_measure job files).
- Engine: `fenvix-run node` and detjs from this branch's tree (`runner/fenvix-run`, `node node/scripts/build.js`),
  installed into `/root/exam/fenvix-home` as `runner/bootstrap.sh`'s `build_detjs` lays it out. Template:
  `fenvix-run node --project {workdir} --runner {runner} --out {out} -- {serial_args}`.

## Acceptance

### 1-2. Exams and self-tests

The queue: `harness/exam/run_queue.sh /root/exam/q1`, then `/root/exam/q2` (log `QUEUE.txt`).

| Suite | Qualify (serial run 1) | Engine exam | Self-test |
|---|---|---|---|
| rekey-dev/rekey | FAIL: test step exit 1; 4006 passed, 2 failed, 3 skipped; wall 2374.5 s — MEASURED (4 vCPU Xeon @ 2.10GHz, 16 GiB) | extra, see below | not run |
| plur-ai/plur | FAIL: test step exit 1; 12542 passed, 39 failed, 93 skipped; wall 4431.7 s — MEASURED | not run | not run |
| backenly/backenly | PASS (third attempt): test exit 0; 4214 passed, 0 failed; wall 1651.5 s — MEASURED. Postgres suite whose tests call an HTTP API (PostgREST) | 108 differences (88 fail in all 3 engine runs), 0 missing, 0 unstable; engine/serial wall 1.050; ratio UNKNOWN — see below | 0 differences (4214 compared); wall ratio 0.876, not valid: the arms ran on two machines — see below |
| getyak/capir | FAIL: db_prepare, step "Verify staged password recovery in real Next and Chromium (ci.yml:272-293)" exit 1; wall 204.6 s — MEASURED | not run | not run |

#### backenly: the engine exam (`fenvix-run node`), full result `/root/exam/q2/backenly-engine/RESULT.md`

Suite `backenly/backenly` at `6dd8ac86465746fdba3580e3a9270a1401c65657`, CI job `integration` of `ci.yml`; harness
commit f48295971408; machine 4 CPU Xeon @ 2.30GHz, 16087 MiB. Every number below is MEASURED on that machine unless
labelled otherwise.

| | Serial arm (3 runs) | Engine arm (3 runs) |
|---|---|---|
| Tests per run | 4214, 4214, 4214 | 4214, 4214, 4214 |
| Test step exit | 0, 0, 0 | 1, 1, 1 |
| Failed tests | 0, 0, 0 | 102, 96, 97 (engine summary; includes its own reruns) |
| Whole-job wall (s) | 1651.5, 1645.8, 1575.8; median 1645.8 | 1755.3, 1727.7, 1545.8; median 1727.7 |
| Test step only (s) | 1513.0, 1538.5, 1463.4; median 1513.0 | 1652.1, 1622.5, 1446.2; median 1622.5 |
| Engine / serial (whole wall) | | 1.050 |
| Unproven (engine `not_proven`) | | 1, 1, 1 |

| Rule | Count |
|---|---|
| Tests compared (same result in the 3 serial runs) | 4214 |
| Differences (counted) | **108** = 108 outcome + 0 missing |
| ... of which failed in all 3 engine runs | 88 |
| ... in files | 30 (largest: `tests/integration/evolution-engine.spec.ts` 34, `evolution-engine-recovery.spec.ts` 13, `ai-credit-holds.spec.ts` 10, `structural-evolution-regional.spec.ts` 9, `pgrst-host.spec.ts` 6) |
| Unstable (changed in the 10 extra serial runs of their file) | 0: every one of the 108 passed in all 10 extra serial runs |
| Variable in serial | 0 |
| GitHub median | UNKNOWN: the Actions API answers 403 (this session has no GitHub access to `backenly/backenly`) |
| Ratio (GitHub median / our engine wall) | UNKNOWN, no fallback |
| Fit | UNKNOWN (no GitHub median); non-test phases 105.2 s of 1727.7 s, largest `install` 88.4 s |

Verdict for this suite: `fenvix-run node` changes the result of 108 tests that are stable serially (0 of them moved
in 10 extra serial runs each) and makes the job slower (test step median 1622.5 s against 1513.0 s).

What the failures look like (one example, `engine-1/job.log` line 28382, `ai-credit-holds.spec.ts:100`): "lets
exactly one of two racing calls take the last credits" gets 2 fulfilled reservations instead of 1. detjs logs
`serial execution (runInBand ...); network=open; timers=virtual; entropy=controlled` for the run; the same UUIDs
(`90274eca-...`) appear in the first run and in detjs's own rerun of that test. Cause not established: controlled
entropy or virtual timers are the candidates (ESTIMATED, not tested here).

#### backenly: the self-test (engine = the serial command), `/root/exam/q2/backenly-selftest/RESULT.md`

- Differences: **0** (0 outcome, 0 missing, 0 unstable) over 4214 tests compared; the "engine" arm's 3 runs exit 0
  with 4214 tests each — MEASURED. The difference rule passes the self-test.
- Wall: serial median 1645.8 s, "engine" median 1442.2 s, ratio **0.876**, outside the 10% the order asks — MEASURED,
  but not a valid comparison. The self-test reuses the exam's 3 serial runs (`--serial-from`), made on 2026-12-03
  21:13-22:07 UTC; its own 3 runs were made on 2026-12-04 11:55-12:43 UTC, after a container restart (10:27 UTC) that
  moved this session to another kernel (`6.18.44-fc-v1157` before, `6.18.44-fc-v1252` after, as reported by the
  session's environment — DECLARED by the session platform). The same command was faster in every phase, install
  included (77.2 / 70.3 / 78.4 s against 100.0 / 90.3 / 93.7 s), so the gap is the machine, not the arm.
- Harness change from this: every run record now stores its machine (kernel, boot id) at run time, and RESULT.md
  says "NOT COMPARABLE" when the arms ran on more than one machine, "UNKNOWN" when a run recorded none
  (`exam.same_machine`, test `test_runs_on_different_machines_are_flagged`). The runs above predate the change: UNKNOWN.
- Acceptance 2 for backenly is therefore open on its speed half: the self-test is to be run again with its own 3
  serial runs (no `--serial-from`), all 6 on one machine, when the queue resumes (after step 2 of the backenly-reds
  order, which pauses it). The exam's own serial and engine arms (2026-12-03 20:45 to 23:32 UTC) predate the restart.

Harness fix found on this exam (before the table above): fenvix ids join describe blocks and name with `::`, so a
test whose name holds `::` (`accepts the same value with an explicit ::uuid cast`) was read back split in two and
counted as 4 missing tests. `reports.align` renames such an id to the one serial id it matches exactly; tested in
`test_fenvix_id_with_colons_in_the_name_is_aligned`. Before the fix: 112 differences (108 + 4 missing).

Why rekey fails: `node_modules/.bin/vitest run --coverage ... --reporter=junit ...` in `apps/api` (spec
`suites/rekey.json`); the 2 failing tests need public DNS (`plain http webhook URLs > the outbound guard refuses public
http in production, ...` and `assertSafeUrlResolved returns the addresses it approved > returns at least one address
for a public host`). This container resolves no public name: `getent hosts example.com` exits 2, Node's
`dns.lookup('example.com')` gives `ENOTFOUND`. The project is not adapted; the next suite is taken.

Why capir fails: `apps/backend/src/evaluation/get350NextProtocol.ts` answers
`{"fixture":"GET350_NEXT_PROTOCOL","passed":false,"failureCode":"UNCLASSIFIED_ERROR",...,"phase":"actual Git source
binding",...}`. Its `gitRead` (line 49-53) runs `git --no-optional-locks --no-lazy-fetch ...`; `--no-lazy-fetch`
exists from git 2.44. This container has git 2.43.0 (`git --no-lazy-fetch version` -> `unknown option:
--no-lazy-fetch`); GitHub's ubuntu-24.04 runner has a newer git. A newer git could not be put on this machine: the
Ubuntu PPA, kernel.org and github.com archives answer 403 through this session's proxy, and building one from a git
clone (installing the curl headers, or without curl) was refused by this session's permission policy. Stopped item:
capir qualifies on a machine with git >= 2.44; nothing in the project is changed.

Why plur fails (second attempt, `/root/exam/q2/plur-engine/runs/serial-1`): 39 tests in 12 files, first assertion of
each file (JUnit report): `folder-ask-unsafe-paths.test.ts` 18 (`win32 untrusted claude: expected '' to match /\[PLUR
Memory — /`), `mcp/test/tools.test.ts` 4, `hook-force-exit-lock.test.ts` 4 (`expected [ 'engrams.yaml.lock', …(1) ] to
deeply equal []`), `hook-inject-warm.test.ts` 4 (`expected 0 to be greater than or equal to 400`),
`hybrid-search.test.ts` 2, and one each in `hook-session-guard`, `pglite-scope-pushdown`, `formal-apply-surface-argv`,
`hook-session-end`, `learn-signal`, `formal-writepath-rescope` (`expected 'rescoped' to be 'error'`),
`instruction-section` (`expected [Function] to throw an error`). Not diagnosed further (the order takes the next
suite); the last two are what a permission check gives when run as root (this container's jobs run as root; GitHub's
runner user is not root): UNKNOWN for the rest.

plur first failed at checkout through an exam bug (`git fetch --tags <mirror path>` asks for the bare mirror's HEAD,
which it has none of: `fatal: couldn't find remote ref HEAD`); fixed (`job.py`, fetch from `origin`), plur re-queued
in its place. backenly first failed in db_prepare: its step pulls `postgrest/postgrest:v14.15@sha256:2f8e7b65...` from
Docker Hub itself, which answers this network `failed to resolve reference ... unexpected status from HEAD request`;
the step now falls back to the same digest from `mirror.gcr.io` (the repository's `services/pgrst-host/Dockerfile:25`:
"POSTGREST_IMAGE may name a mirror of the same image, by digest"), as the service images do. The queue was restarted
in the work order's order: plur, backenly, then the M0 set (drydock, lerna-lite, codex-multi-auth, ironcurtain).

backenly's attempts: (1) db_prepare, Docker Hub refused the PostgREST pull (fixed above); (2) test exit 1, 4112
passed, 99 failed: 92 `initdb ... cannot be run as root` (this container ran every step as root; GitHub runs the job as
user `runner`) and 7 `selfhost-upgrade.spec.ts` (the old release 645679e2 is on no ancestor of the pinned commit, and
the CI clones the whole history, ci.yml:575 `fetch-depth: 0`, which the spec had missed); (3) after the test step was
run as user `runner` (`test_user` in the spec, `job.py hand_to_test_user`; the run directory handed to it outside the
timed phases; `/root` set to mode 711 so that it reaches the toolchains): 4200 passed, 9 failed, the 7 above (git:
`detected dubious ownership` on the root-owned mirror, and the commit absent from it) and 2 suites that restart Redis
through Docker (`no docker container publishes port 6379`: `runner` was not in the `docker` group, as it is on GitHub);
(4) with the mirror carrying every upstream branch and serving commits by id (`uploadpack.allowAnySHA1InWant`, as
GitHub does), the run's git config naming the mirror a safe directory, and `runner` in the `docker` group: PASS.
Every suite after it runs its test step as `runner` too; rekey's runs (made before) ran as root. plur was put back in
the queue after the M0 set (its second attempt, as `runner`): out of the order's sequence, recorded here.

Rekey's engine exam was nevertheless started, by a bug in the queue: `qualify ... | tee` returned tee's exit status,
so a failing qualify was taken. Fixed (`set -o pipefail`, commit 9fdb9ab2); the queue was restarted at capir
(`/root/exam/q2`). Rekey's engine exam is finished last, as an extra (not one of the 3), with `--resume` reusing the
runs made. What its first engine run showed (`runs/engine-1`, `fenvix-run node`, MEASURED):

- `fenvix-run` summary: `tests 2256, reused with proof 0, ran 2256, ... failed 140, flaky 1, not proven 1; exit 1`;
  its `outcomes.json` lists 2256 tests in 229 files. The serial runs list 4011 tests in 444 files (2 failed, the DNS
  pair). 215 test files are absent from the engine run: they are counted as missing. Why: under detjs the one vitest
  fork (`singleFork`) ran out of memory, `FATAL ERROR: Ineffective mark-compacts near heap limit Allocation failed -
  JavaScript heap out of memory` (`engine-1/job.log:5370`), then `Error: Worker exited unexpectedly` and
  `Test Files 28 failed | 200 passed (229)`. Detjs runs the files sorted; every file after
  `test/money-source-scan.test.ts` in that order is absent. The serial runs (no detjs, same fork setting) ran all 444.
- The runner report the engine arm left (`engine-1.report.xml`) holds 35 test cases: detjs reruns single tests (its
  flaky check) with the same `--outputFile.junit` argument, and the last rerun overwrites the report. The exam now reads
  the engine's own `outcomes.json` first and the runner report only when there is none (`exam.py results_of`,
  unit-tested).
- fenvix names a test `file::describe::name`, JUnit `describe > name`: 1 id in common out of 2256 before the parser
  joined fenvix's segments with ` > ` (`reports.py parse_fenvix`, unit-tested).
- Test step: engine-1 2077.0 s; serial-1/2/3 2327.7 / 2328.0 / 2318.6 s (MEASURED, same machine, `[exam] exit ... in`
  lines of each `job.log`). Not a speed result: the engine ran 2256 of the 4011 tests.

### 3. Manifest and CI guard

- `python3 harness/exam/manifest.py write` -> 10 files in `harness/exam/MANIFEST.sha256`, 423 in
  `harness/exam/corpus/MANIFEST.sha256` (first commit c3578439).
- Test branch `claude/exam-guard-test` (commit 45cb9415): `echo "# guard test edit" >> harness/exam/exam.py`, committed
  and pushed. Locally `python3 harness/exam/manifest.py check --ref origin/claude/exam-machine`:
  ```
  changed: harness/exam/exam.py (sha256 da5021f11032, manifest bd875d3fd71c)
  exam guard: FAIL (1 difference(s) against the manifests of origin/claude/exam-machine)
  ```
  exit 1. On GitHub: run https://github.com/Mircoguidetti/fenvix-engine-cli/actions/runs/47101472564, job `guard`
  failure (log: `branch claude/exam-guard-test, manifests of origin/claude/exam-machine`, the same two lines,
  `##[error]Process completed with exit code 1.`). The same workflow on `claude/exam-machine` passes (run 47101435248).
- **Deleting the test branch: BLOCKED.** `git push origin --delete claude/exam-guard-test` -> `error: RPC failed; HTTP
  403` and `gh api -X DELETE repos/mircoguidetti/fenvix-engine-cli/git/refs/heads/claude/exam-guard-test` -> `Write access
  to this GitHub API path is not permitted through this proxy. (HTTP 403)`. This session's network policy refuses ref
  deletion. The branch is still on the remote (local copy deleted); it has to be deleted from outside this session.

### 4. Corpus

`python3 harness/exam/corpus/run_corpus.py --case e2e-j4-r10`:
```
== e2e-j4-r10: PASS
   $ /usr/bin/python3 -I .../harness/exam/corpus/probe/analyze7.py .../harness/exam/corpus/probe/snaps (exit 0)
   diff empty
```
The 37 isolated cases (`r7..r11-iso-*.txt`) are re-made by the probe itself (bpftrace 0.20.2 installed in this
container, tracefs mounted, user `runner` 1001, `kernel.io_uring_disabled=2` during the corpus run only).

## Stopped items (the order does not settle them; not invented)

- **GitHub median: UNKNOWN for every suite.** The Actions API of a repository outside this session's scope answers
  403 ("GitHub access to this repository is not enabled for this session"); `add_repo` with read access attaches nothing
  for public repositories (git reads only), API access needs push access to a third-party repository, which this
  session should not request. So ratio and fit are UNKNOWN (no fallback, as the order says). `github.py` is
  unit-tested against a fake client and runs as is wherever the API answers.
- **The CI guard runs only on branches that carry `.github/workflows/exam-guard.yml`.** Builders branch from the trunk,
  which does not have it, and this branch never merges into the trunk. Where the workflow lives on the trunk is the
  coordinator's decision.
- **Matrix and multi-call jobs** (rekey's 4 shards, plur's Node matrix): the GitHub job regex and `sum`/`max` per run
  are written in each suite spec; checked against no API answer (none available).
