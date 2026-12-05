PARTIAL: lane job 1 of 3 done. FAR: the lane job is SLOWER than serial on this machine (1359.9 s against 201.0 s), so it cannot reach 1.5x against GitHub; GitHub's job time is UNKNOWN (H-5: the API is refused to this session). Every laned step went whole-job serial (WJ) under M0's rules. Differences against serial: s2 15, s4 18, every other step 0; all 33 engine-caused (the same 33 appear under the engine with no lanes), none lane-caused, none real.

# Block H: node:test lanes on fenvix-app (prototype, H-7)

Branch `claude/block-h`, directory `harness/nodetest_lanes/`. Machine for every MEASURED number: this container,
Intel(R) Xeon(R) Processor @ 2.30GHz, 4 vCPU, 16473424 kB, boot 19e20765-0cfa-46ec-9071-556a7eca9730, Node v22.23.5,
Docker 29.9.3, bpftrace 0.20.2; engine built from `claude/exam-machine` 04044102 (`node node/scripts/build.js`, release).
App: `Mircoguidetti/fenvix-app@1542d564ddc6` (light-measure's commit). Harness commit: see the push line at the end.

## 0. Inputs I could not read

- The card (new-brain `gstack/projects/Mircoguidetti-new-brain/main-eng-review-block-h-card-20261205.md`): UNREADABLE.
  `git clone https://github.com/Mircoguidetti/new-brain` -> `fatal: could not read Username for 'https://github.com':
  terminal prompts disabled`; attaching the repository to this session (`add_repo`) was denied by the session's
  permission check ("[Unauthorized Access]"). I worked from the decisions as the work order restates them (H-1, H-2,
  H-3, H-4, H-5, H-7). H-6 is not restated there: not applied.

## 1. H-5 first probe: fenvix-app's GitHub job time

UNKNOWN. `GET https://api.github.com/repos/Mircoguidetti/fenvix-app/actions/workflows/test.yml/runs?status=success&per_page=10`
-> HTTP 403 from the session's proxy: "GitHub access to this repository is not enabled for this session ...";
`gh api` the same; attaching the repository with API access (`add_repo`, access push) was denied by the session's
permission check ("[Unauthorized Access]"). light-measure has it as UNKNOWN too (G missing).

## 2. The two numbers (run 1 of 3; runs 2 and 3 follow)

### Number 1: differences against serial, per step

A difference: a test with the same result in all 3 pinned serial runs (`serial.sh`, plain `node --test` as light-measure
pinned it) and another result in the run (`compare_n.py`). 798 tests compared: 787 node:test tests + test:rls's 10 checks
and its final line. No test is unstable across the 3 serial runs.

| step | tests | lane job 1: job result | lane job 1: raw lane results (diagnostic) | serial under the engine, no lanes (serialdet-1) |
|---|---|---|---|---|
| s1 github-app unit (engine, H-4) | 237 | 0 | - | 0 |
| s2 github-app integration (lanes) | 224 | 15 | 15 | 15 |
| rls test:rls (lane) | 11 | 0 | 0 | 0 |
| s3 infra (lanes, isolation none) | 144 | 0 | 0 | 0 |
| s4 deploy (lanes) | 91 | 18 | 18 | 18 |
| s5 dashboard unit (engine, H-4) | 91 | 0 | - | 0 |

All MEASURED (this machine, harness as committed). The three non-zero columns hold the SAME 33 tests (`diff` of the
lists: identical). Classification, every one ENGINE-CAUSED (detjs `--det` Level 0), with evidence:

- s4, 18 tests (`deploy/test/database.test.mjs` 8, `pipeline-2.test.mjs` 8, `review-r024.test.mjs` 1,
  `review-r024b.test.mjs` 1): Level 0 virtualizes `process.pid` in the test process, but the pid in the arguments that
  reach a child process is the real one. The tests name a scratch database `deploy_<tag>_${process.pid}`, create it
  through `pg`, then run `psql` on it: `psql: error: ... FATAL: database "deploy_founder_667" does not exist`.
  Reproduced on a 10-line test outside the app (`detjs node-test --det`, no lanes): `process.pid` printed 738711682,
  `create database dett_738711682` succeeded, then `psql .../dett_${name}` failed with `database "dett_6586" does not
  exist` (6586 = the real pid); plain `node --test` passes. The same failure appears on the machine with no lanes.
- s2, 15 tests (`github-app/tests/integration/warmup.test.ts` 13, `review-r018.test.ts` 1, `side-by-side.test.ts` 1):
  timing logic against Postgres' clock, e.g. "The input did not match ... /daily cap reached: 6 warm-ups .../. Input:
  "waiting 180 s for the customer's own run of this commit"", "the sweep goes on at once", "it is pending (the
  customer's run of this commit ended without results: warming it up)". Level 0 runs the test process on virtual time
  (`timers=virtual` in detjs' header) while the database's `now()` is real. Same 15 tests fail under the engine with no
  lanes (serialdet-1), and they pass in every plain serial run. Evidence that it is the clock: the messages; I did not
  isolate it further.
- Lane-caused: 0. Real (app) differences: 0.

Step exit codes also differ under the engine (not a test result): s2, s3 and s4 exit 1 in serialdet-1. s3's 144 tests
all pass; its exit is detjs' verdict "not proven: undeclared service ... test/cache.test.ts: descendant (python3) tcp
127.0.0.1:37932" (the test's own local server).

### Number 2: the job time against GitHub

UNKNOWN against GitHub (H-5). On this machine (MEASURED, the database step to the last command, the same span for both):

| run | s | per step (s) |
|---|---|---|
| serial (median of serial-2, serial-3; serial-1 overlapped the engine build) | 201.0 | s2 77.5, rls 2.8, s3 53.0, s4 36.8 |
| lane job 1 | 1359.9 | s2 339.3 (WJ), rls 66.8 (WJ), s3 662.3 (WJ), s4 250.7 (WJ) |

The lane job is 6.8x SLOWER than serial: FAR. Per laned step (run 1, MEASURED, ms from run_n.sh's phases):

| step | sensor start | lanes (incl. services and the sensor's stop, ~36 s) | verify (M2) | analysis (M0) | WJ | total |
|---|---|---|---|---|---|---|
| s2 | 7119 | 90475 | 107717 | 31317 | 96375 | 337358 |
| rls | 6852 | 45439 | 59 | 2869 | 7940 | 66269 |
| s3 | 7557 | 111756 | 101680 | 357162 | 59468 | 656003 |
| s4 | 6814 | 58755 | 99649 | 52523 | 25292 | 248487 |

Lane walls, first hold to last hold (MEASURED, run 1): s2 45.5 / 45.2 / 44.2 s against 77.5 s serial; s3 30.9 / 54.0 /
38.1 s against 53.0 s; s4 8.7 / 6.4 / 16.0 s (most of s4's database tests fail fast under the engine, see above).
Information only (ESTIMATED, not a gate value): if lanes were accepted and verification, analysis, the sensor and the
services cost nothing, the job would be the non-laned commands of lane job 1 (40.7 s) plus the longest lane of each
laned step (45.5 + 54.0 + 16.0 + rls about 3) = about 159 s, 1.26x against our serial: still below 1.5x against our
own serial machine.

## 3. Why every laned step went WJ (run 1, decide_m.py's triggers, M0's rules unchanged but for the node:test port)

| step | triggers (decision.txt) | cause |
|---|---|---|
| s2 | boundary 2 and 3 failed: fingerprint (canon) and service bytes differ; verification-lane door `bind inet 127.0.0.1:0`; FP-1 a and R10-2 on `.detjs/run-*/envout`; M6: 23 files unproven, every one with `connect database port 127.0.0.1:54329/54322, port ... is inside the ephemeral range` and `connect job-start port 54320` | real state + app ports + engine files, below |
| rls | lane 1: F0 has no result; FP-1 c no hash at pre; no complete window | HARNESS (run 1): the unit's markers came from the engine, not the job's tree, and its result name did not match the key; fixed for runs 2 and 3 |
| s3 | sensor lost 25443 events (9.9 M records in the lane trace); module write under /tmp (`/tmp/fenvix-warm-*`); `/proc/<pid>/fd` reads; R10-2 and FP-1 a on `/root/.npm`; FP-1 b: 3083 netlink sendto type 20 by lane-persistent processes | sensor capacity; app (npm cache, tmp); Node runtime netlink |
| s4 | boundary 2 and 3 failed (fingerprint canon); FP-1 a and R10-2 on `.detjs/run-*/envout`; `/proc/<pid>/fd` reads; ports in the ephemeral range | as s2 |

Evidence per cause:
- Job ports inside the kernel's ephemeral range: the lanes' `portrange.txt` is `32768 60999`; fenvix-app's services sit
  on 54320, 54321, 54322 and 54329 (the workflow's own ports; ubuntu-24.04 uses the same default range). M0's R10 (round
  7 MINOR 2) makes every connect to a port in that range a door: no file that touches a database can be proven.
- Boundary fingerprints, s2 slice 2 (items from svcfp.py): in the Supabase database lane 2 (from job start) has
  `audit_log_entries` n=0, `ci_audit_reruns` 0, `ci_defects` 0, `ci_explorations` 0, while its verification lane (from
  lane 1's end) has 44, 15, 10, 5: slice 1's files (api-dashboard, api-warm-cache) leave rows that slice 2's files
  never reset. A real cross-lane state difference, correctly refused. In the scratch database the row counts are equal
  but the content differs (`auth.users` n=3 both, other hashes): ids and times the app generates.
- `.detjs/run-<n>/envout`, `parts`, `vpid`, `prov`, `undeclared`, `lanes`: the engine's own run directory, written by
  every file process and read by the driver: FP-1 a and R10-2 (cross-lane) fire on the engine's own files.
- netlink: Node 22 sends `RTM_NEWADDR` (type 20) dump requests (flags 769) next to the GETLINK (18) and GETADDR (22)
  ones; M3b accepts only 18 and 22 (counted in s4's smoke trace: 18 x28, 20 x19, 22 x41, from the detjs main, the
  driver and file processes).
- io_uring: `kernel.io_uring_disabled` was 0 on this machine; M0's I9 makes anything but 2 a WJ trigger. I set it to 2
  (`sysctl -w kernel.io_uring_disabled=2`) before lane job 1, as M0's runs had it; the smoke run before that shows the
  trigger.

## 4. What was built (H-1, H-2, H-4)

- `run_job.sh`: the database step (`prepare.sh`, the workflow's own), then the job's commands in order: typecheck and
  s1 under the engine (`detjs node-test --det`, serial, one driver: H-4), the step-start copies, s2 in lanes, test:rls
  in a lane, infra typecheck, s3 in lanes, s4 in lanes, api:lint, build, s5 under the engine. Runs from a frozen copy of
  the harness (`OUT/harness`).
- `run_n.sh` (M0's run_m.sh): per laned step: the serial order (node's file list, sorted), M0's `assign_m.py` (contiguous
  slices, linear partition on the serial runs' file durations, M2 overlap), the job-start index, L = 3 lanes under M0's
  sensor (`sensor2.bt`), M2's verification lanes and `boundary.py`, M0's `analyze_m.py` and `decide_m.py`, WJ when the
  decision is not "none" (M6), `merge.py`.
- `run_lane_n.sh` (M0's run_lane_m.sh), H-1: one `detjs node-test --det` driver per lane with its own file list; every
  service of the job served in the lane at the job's own port from the step-start copy: scratch Postgres 16 (54329) and
  the local Supabase's Postgres (54322) each behind M0's proxy (`proxy.py`, byte hashes), Supabase's GoTrue (54321) and
  the repository's auth proxy (54320).
- `hold.cjs`, H-2 (a Node hook, `--require` after detjs' preload): isolation=process: pre/per-file hold at file open in
  the file's own process (the previous file's end hold), start/end markers in that process; the driver holds the last
  file at exit. isolation=none (s3): the hold at the driver's next file, when the first test of a file begins (Node 22
  imports every file, and runs their top-level `before` hooks, before the first test: checked on a 3-file toy). Reset
  hold in a root `beforeEach` of the file's first test. Fingerprints at the reset hold of each slice's first file;
  proxies' byte marks at every hold. A file whose hold cannot be taken writes `nohold-<pid>`: none in run 1 (every lane:
  one main hold per file plus "pre", one reset hold per file).
- Step-start copies (`pgcopy_n.sh`, M0's pgcopy.sh): scratch by `pg_basebackup`; Supabase's pg_hba has no replication
  line, so the low-level backup API inside its container. Gateways measured as M0 does (both equal).

## 5. Changes from M0's method, each one

1. M4, node:test port (`analyze_m.py`): a process that stats the markers of exactly one file is that file's process
   (per-file, not a runner main): node:test forks the file's process before the file opens. The isolation=none driver
   stays lane-persistent.
2. FP-1 c, node:test port (`hold.cjs`): the handed hash is the file process's environment and execArgv.
3. Lane services as Docker containers in the lane's network namespace (`--network container:<lane>`), not chroots of
   exported image roots: this sandbox's `tar` refuses to unpack the images' absolute symlinks ("some links in this
   archive could lead outside the folder ... ask the person you are working for"), so I did not unpack them. The
   containers' processes are outside the job's tree; the job reaches the databases through M0's proxy inside the lane.
4. GoTrue and the auth proxy are served per lane (H-1 names Postgres only); their ports are not database-hook ports, so
   M0's analysis treats a connect to them as a door (kept).
5. Reset-hold fingerprint read from the lane server while the job is held (no low-level copy: that copy served Probe
   Q's read-set counters). End copies taken after the driver exits (servers stopped cleanly), not at the last hold.
6. Each laned step starts from the previous laned step's end copies (the last lane's, or WJ's); WJ runs in a lane from
   the step-start copies, not on the job's own services (which stay at job start). Files a laned step writes in the
   tree are not carried to later steps.
7. hold.cjs reports real pids (`/proc/self`): Level 0's virtual `process.pid` made the lane's process list call the
   driver a leaker in the smoke run.

H-3 (the P4 fix in verify.rs) not built, as ordered.

## 6. Serial reference (this machine)

`serial.sh`: light-measure's clean-up and the workflow's "Databases for the tests" step, then the job's commands in the
workflow's order, each `node --test` call with light-measure's pinned serial command. 3 runs, every command exit 0; 787
tests, all passed (s1 237, s2 224, s3 144, s4 91, s5 91; light-measure's counts) and test:rls's 10 checks passed.

| run | database step to last command, s (MEASURED) |
|---|---|
| serial-1 | 198.7 (overlapped the engine build: not used for time) |
| serial-2 | 203.0 |
| serial-3 | 201.0 |
| serialdet-1 (`serial.sh ... det`: the 5 node:test steps under `detjs node-test --det`) | 198.9 |

## 7. Files

`results/serial-{1,2,3}/`, `results/serialdet-1/`, `results/lanejob-1/` (times, per-step phases, assignment, boundary,
analysis, decision, merged results, each lane's holds, reporter lines and console). Sensor traces and snapshots stay on
the machine (s3's lane trace alone is 137 MB gzipped).
