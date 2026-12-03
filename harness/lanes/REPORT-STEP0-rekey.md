# Step 0: the two numbers on rekey (M0 session, 2026-12-03)

Work order `specs/20261203-m0-lanes-build.md` (new-brain `main`), section "Step 0". Branch `claude/m0-lanes` from
`028dfbf65`. Prototype code: `harness/lanes/proto/` (a prototype, not the build). Outputs: `harness/lanes/step0-rekey/`.
Machine: this container, 4 CPUs (`nproc`), 15 GiB RAM, Linux 6.18.44, Ubuntu 24.04, dockerd 29.9.3. Every number is
labelled MEASURED (on this machine), DECLARED, ESTIMATED or UNKNOWN.

## The two numbers

| Number | Value | Label |
|---|---|---|
| **Differences against serial** | **0** (1036 tests compared, 0 unstable in serial) | MEASURED, 3 serial runs and 3 prototype runs |
| **Time against GitHub** | **UNKNOWN** | blocker below; there is no fallback number |

What the 0 means: in all 3 prototype runs **the job went to WJ** (the whole job serially), so every reported result is
WJ's serial result. 111 of 111 files were unproven in every run. The 0 says the WJ path reports serial's results; it
says nothing yet about a proven file, because there was none.

**Speed: "far" (BUILD step 1).** The GitHub side is UNKNOWN, but on this machine the prototype's test step took
**793.0 s (median of 3) against 340.7 s serially (median of 3): 0.43x serial**, MEASURED. Whatever GitHub's time is,
the prototype is slower than running the same step serially here. That is below 1.5x of anything, so it goes to the
engineer now (BUILD step 1). I am going on with the rest of the order, as it says.

## 1. The suite

Criteria (order, Step 0 point 1): Vitest; Postgres 16 or older as a service; test files that call its HTTP API.

| Candidate | Result | Evidence (command) |
|---|---|---|
| plur-ai/plur | **fails criterion 3** | Vitest 4.1.1 and `pgvector/pgvector:pg16` qualify (`.github/workflows/ci.yml:79-81`). But the Postgres tests drive the `PostgresAdapter` library directly (`grep -rl PLUR_TEST_POSTGRES_URL packages`: 10 `packages/core/test/postgres-*.test.ts`), and the test files that make HTTP calls talk to stub servers (`packages/core/test/helpers/stub-server.ts`). No test file calls an HTTP API backed by Postgres. |
| getyak/capir | **fails criterion 2** | `grep -rn "image: postgres" .github/workflows`: `postgres:18-alpine` (`ci.yml:234`, `:408`) |
| **rekey-dev/rekey** | **qualifies** | Vitest 2.1.9 (`apps/api/package.json`), `postgres:16-alpine` (`ci.yml:401`), Fastify API, 353 test files that call it with `inject(`/supertest (`grep -rlE "inject\(\|supertest" apps/api/test \| wc -l`) |

Taken: **rekey at `7e6f856148c568a9de8cbf56adc3532c179f7afc`**, job **"API tests (1/4)"** (`ci.yml:385`, matrix shard 1
of 4: 111 test files, 1036 tests). The database session also takes rekey first; the order fixes that split.

Unsettled, stated, not decided: the GitHub job is sharded 4 ways, so "the same job" is one shard. I measured shard 1/4.
The customer's API test time is the slowest of the 4 parallel shard jobs plus the coverage merge job; which one Step 0
compares is not settled by the order.

## 2. The prototype (what ran)

All under `harness/lanes/proto/`; files copied from the probes are marked in their headers (probes from new-brain
`08ef22d`, `rule11-iso-probes/r2`).

- **Setup steps** (`rekey/setup.sh`): the job's own steps, run as the job user (uid 1001) with Node 24 and pnpm 9.12.0:
  services `postgres:16-alpine` (5432) and `valkey/valkey:8.1-alpine` (6379) in Docker as GitHub starts them,
  checkout depth 1, install, `prisma generate`, the package build, `CREATE DATABASE rekey_test`, durability off.
- **The test step** (`rekey/testenv.sh`), as the workflow runs it, with two changes:
  - `COVERAGE_ARGS` empty (the workflow's pull-request form; on the default branch it adds `--coverage`);
  - `--reporter=blob` replaced by `--reporter=json --outputFile.json=...` (the comparison needs per-test results).
  - `pnpm run test:prepare` (the step's first half) runs once on the host before the lanes, as a setup step.
- **Lanes** (`mklane.sh` from the probe, `run_lane.sh`): private mount, pid and net namespaces; one overlay per data
  mount; `/dev/shm` overlaid; fresh proc; the store on a disk-backed ext4 loop file at `/lanes`.
- **Database per lane** (`pgcopy.sh`, D1/J7): `pg_basebackup` of the service after the setup steps (about 2 s,
  MEASURED), the image's rootfs exported once, and in each lane the image's postgres on `127.0.0.1:5432` in the lane's
  network namespace, started outside the job's tree.
- **Sensor**: `gen_sensor2.py` regenerated `sensor2.bt` on this kernel: **72 path syscalls** (73 `sys_exit` probes
  with `bind`), the plan's count. Run under bpftrace 0.20.2.
- **The hold in real Vitest** (`patch_vitest.py`, applied to the lane's view of Vitest 2.1.9's pool chunk, never on the
  host): one file per task to the same worker, markers, pre hold, the lane file skip, worker pids at each hold, and
  FP-1's hash of what the main hands each file. Part D's observable order, the smallest version that works.
- **Assignment** (`assign.py`) at the pre hold: both lanes computed the same serial order (111 files; checked
  every run); LPT on Vitest's own results cache: 55 and 56 files, 138.8 s and 138.9 s by the cache.
- **Analysis and decision** (`decide.py`): `analyze7.py` unchanged, plus the fixed patch FP-1 (all three bullets) and
  FP-2, B4, and the L5 decision (WJ, else PSR on the unproven and red files).
- **Lanes: 2.** This machine has 4 CPUs; each lane holds a Vitest main, a worker and a Postgres server; and the probe
  sensor filters at most 3 mount namespaces.

## 3. Differences against serial (BUILD step 4's definition)

Command: `bash harness/lanes/proto/step0.sh /srv/s0/m1` (3 serial runs, then 3 prototype runs, then `compare.py`).

| | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Serial (reference): wall | 340.7 s | 350.3 s | 322.4 s |
| Serial: result | 1035 passed, 1 failed | same | same |
| Prototype: wall | 793.0 s | 784.3 s | 819.0 s |
| Prototype: job went to | WJ | WJ | WJ |

The one serial red is `test/ssrf-guard.test.ts > ... returns at least one address for a public host`: this container
resolves no public names. It is red in all 3 serial runs and in WJ, so it is a stable result, not a difference.

`step0-rekey/compare.txt`:
```
tests compared (same result in every serial run): 1036; unstable in serial: 0; in a prototype run only: 0
differences: 0
```
- Tests compared: 1036. Differences: **0**. Unstable tests: 0 (no 10-run check was needed).
- Files unproven: **111 of 111**, in every run.
- The job went to **WJ** in every run, for these causes (run 1; runs 2 and 3 the same, run 3 also with a teardown door):

| Cause | Count per run (runs 1/2/3) | What the record shows |
|---|---|---|
| analyze7, module rule (L6) | 1/1/1 | Vite writes its transform cache under `/tmp/<random>/ssr/` during file windows, and the runner main opens those files: a write to a served module |
| analyze7, prelude door | 1/1/1 | `connect 8.8.4.4:53` (DNS) and a netlink (`fam16`) bind before the first file |
| analyze7, between-files door | 1/1/1 | netlink bind in a gap |
| analyze7, teardown door | 0/0/1 | `bind fam16`; a connect to a job-start port |
| **FP-1 a** | 1/1/1 | file F0 writes `/tmp/<random>/ssr/...`; the lane-persistent pool worker looks it up |
| **FP-1 b** | 1/1/1 | about 1,700 network calls by lane-persistent processes after the pre hold, while all 111 files are table writers (every file truncates the domain tables) |
| FP-1 c | 0/0/0 | what the main hands each file equals the pre hold's |
| FP-2 | 0/0/0 | no reporter outside the built-ins |
| **B4** | 1/1/1 | 57, 59 and 57 unproven files have a network or AF_UNIX door |

Why every file is unproven (from `decision.txt`, reasons counted over files):
- **After a leaker:** every file. Vite's `esbuild --service` process, a child of the runner main, is alive at the pre
  hold (`ps-pre-*.txt`: `170 141 esbuild`). It is not a pool worker, so under L2-leak the prelude is a leaker.
- **`F* wrote pg:tables`:** every database file after the first in the other lane. The fingerprint stand-in is the lane
  server's WAL position (`pg_current_wal_lsn()`), which over-reports writers (fail-safe; the real fingerprint is the
  database session's); here every file really writes, since `test/setup.ts` truncates the tables before each test.
- **AF_UNIX door `/var/run/nscd/socket`:** glibc's name lookup (resolving `localhost`) tries nscd's socket in every
  process that resolves a name. Under R9-1 that is a door in every such file.
- Redis: `127.0.0.1:6379` is a job-start port, a door (plan section 5: "Other services (Redis ...). Touching one is
  a door, and the job goes to WJ").

**Diagnostic only, not the job's result:** the raw lane results, every file as its lane ran it, PROVEN or not
(`step0-rekey/compare-lanes.txt`): 18 tests in 3 files differ from serial in all 3 runs: `analytics-cache`,
`redis-stalled` and `webhook-endpoint-isolation`. All three need Redis, which no lane reaches. Every one of them was
unproven with a door, so none would have been reported. The other 1018 tests gave serial's result in the lanes.

## 4. Time against GitHub (plan 8g G8)

- **GitHub: UNKNOWN.** Blocker: this session cannot read GitHub Actions for `rekey-dev/rekey`. The proxy answers
  403 "GitHub access to this repository is not enabled for this session"
  (`curl https://api.github.com/repos/rekey-dev/rekey/actions/runs?per_page=1`, and the same for `gh api`).
  Attaching the repository (`add_repo rekey-dev/rekey`, push access, the only way the message offers) was denied by
  the session's permission policy, and I did not retry it. A session with read access to the Actions API (or the
  coordinator) can fill it in with
  `gh api "repos/rekey-dev/rekey/actions/runs?branch=main&status=success&per_page=100"`, then the jobs of each run,
  the job named `API tests (1/4)`, `completed_at - started_at`, median of the last 10, with the run URLs.
- **Ours: the same job from a clean checkout: 830.3 s on 4 CPUs** (MEASURED, one run; section 5).
- The test step alone (prototype, from the job-start state after setup): 793.0 s median (MEASURED). Phases, median of
  3: lanes 316.6 s, analysis 94.0 s, WJ 377.0 s, prep 7.3 s, database copy 2.5 s, store 0.2 s, index 0.8 s.

## 5. Our clean-checkout wall

Command: `bash harness/lanes/proto/clean.sh /srv/s0/clean` (`step0-rekey/clean/`). It removes the checkout, the job
user's pnpm store and cache and the lane database copy, then runs the job: services, checkout, pnpm, install,
generate, build, test database, durability off, and the test step through the prototype with 2 lanes.

| Part | Wall | Label |
|---|---|---|
| Setup steps (services 1.7 s, checkout 2.7 s, pnpm 1.4 s, install 10.1 s, generate 2.3 s, build 9.5 s, database 0.1 s) | 27.8 s | MEASURED |
| Test step through the prototype (job went to WJ again) | 802.5 s | MEASURED |
| **The job, clean checkout** | **830.3 s** on 4 CPUs | MEASURED, one run |

Caveats: install took 10.1 s with the store removed, through this container's proxy. GitHub's job restores the pnpm
store from the Actions cache (`setup-node` with `cache: pnpm`), so that step is not like for like. The test step alone
dominates. **Time against GitHub = GitHub median / 830.3 s: UNKNOWN until the GitHub median is read** (section 4).
For scale only, not a substitute: the serial test step on this machine is 340.7 s, so the job with a serial test step
would be about 369 s here (ESTIMATED: 27.8 + 340.7).

## 6. What breaks on the real suite (BUILD step 1: the first work list)

In the order of what most blocks speed. Each is a speed finding: under BUILD the patches stay as they are, and
narrowing one is a speed step for the coordinator.

1. **The pool worker is lane-persistent, so FP-1 b fires on every database suite.** Vitest's forks worker does all
   of a file's work, and its Postgres connections are network calls by a lane-persistent process after the pre hold.
   With every file a table writer, every API + Postgres suite goes to WJ under FP-1 as written.
2. **Vite's esbuild service is a prelude leaker** (L2-leak: only "the workers the runner plugin reports" are left
   out). Every file of every Vitest suite that transforms TypeScript is then unproven.
3. **Name resolution is an AF_UNIX door** (`/var/run/nscd/socket`, R9-1): any file whose code resolves `localhost`
   gets a door. This is the container's glibc and nsswitch configuration. A GitHub runner may differ: UNKNOWN.
4. **Vite's transform cache in `/tmp`** is a module write (L6) and an FP-1 a match.
5. **DNS and netlink in the prelude** (`connect 8.8.4.4:53`, `bind fam16`) are prelude doors, so WJ.
6. **Redis** (6 of 111 files of this shard): a door by plan section 5, so WJ through B4.
7. **`pg:tables` is the whole database:** a suite that truncates every table before each test makes every database
   file a writer of what every other one looks up. Even without 1 to 6, nothing after the first database file in the
   other lane would be proven.
8. **Cost:** the analysis takes 94 s (Python, about 10,500 distinct lane-persistent lookups, `analyze7.py` unchanged).
   The lanes alone took 317 s against 341 s serial: lane 2 ran 295 s of tests against lane 1's 184 s, because the
   Redis files wait on their timeouts in a lane.

## 7. Things the order does not settle (stopped, written, not decided)

- **Which GitHub job is "the job" for a sharded suite** (section 1).
- **PSR's file list:** the plan says "PSR and WJ get no lane file (every file of their list runs)"; how PSR's runner
  gets its list is not said. The prototype gives PSR the chain as its lane file. PSR never ran in Step 0: every run
  went to WJ.
- **The PSR chain:** the prototype's chain is the unproven and red files in serial order, with no closure and no wide
  members (the M0 plan's chain is part E of the build).
- **Prelude and teardown red:** the real Vitest main exits 1 whenever a test file is red, which the probe's mini
  runner never did. `decide.py` drops analyze7's "runner main exit != 0" trigger and takes a prelude or teardown red
  from the lane's own report instead (no results file, a file of its list missing, or "Unhandled Error" on the
  console). Part D's "report it apart from file reds" is the build's.
- **What lanelist leaves out:** the probe left out the runner main, its reported workers and the hook's pids. Real
  Vitest runs under `pnpm exec` (an ancestor that waits), and the lane server forks backends. The prototype also
  leaves out the main's ancestors and the hook processes' descendants. It does **not** leave out esbuild (item 2).
- **Vitest 2 singleFork:** the plan's row 8 names "Vitest 3 singleFork/singleThread". rekey is Vitest 2.1.9 with
  `singleFork`. The prototype runs it in lanes; that row may be meant to cover it.
- **The hold for a singleFork config** dispatches one file per task to the same worker process. In serial, Vitest
  sends all files to that worker in one task. The 1018 tests that gave serial's result in the lanes are the only
  evidence so far.

## 8. Commands

```
bash harness/lanes/proto/prereqs.sh                       # after each container start
bash harness/lanes/proto/rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc
bash harness/lanes/proto/step0.sh /srv/s0/m1              # 3 serial + 3 prototype + compare
bash harness/lanes/proto/clean.sh /srv/s0/clean           # our clean-checkout wall
```
The bpftrace sensor prints `couldn't set RLIMIT_MEMLOCK` on stderr in every run (`trace.err`). It loads and
records anyway: the records have the markers of every file (111 complete windows in each lane's analysis).
