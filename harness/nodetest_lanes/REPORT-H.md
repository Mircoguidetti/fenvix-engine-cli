DONE: block H stops at the H-12 stop line on fenvix-app (card amendment 4, H-17: H-11 not built; the block goes to the founder). H-14: the whole job cannot reach 85 s (1/3 of 255 s DECLARED) even at zero overhead (floor 88.2 s ESTIMATED); and since H-10 c holds no cut of s2 or s4, those steps run on the serial path (77.0 + 36.6 = 113.6 s MEASURED), above 85 s on either span. Delivered and kept: H-8 (pid fix, s4 18/18), H-9 probe, H-10 a-h, H-13, H-14, filesout (H-16). Not done: H-11, H-16 E6. Earlier (H-1..H-7, 3 lane jobs): every laned step WJ, 33 engine-caused differences (now 0 with H-8, H-9/H-13), lane job 1359.9 s against 201.0 s serial.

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

## 1. H-5: fenvix-app's GitHub job time

255 s DECLARED (median of 5; source: the coordinator's session, which read the GitHub Actions API
`repos/Mircoguidetti/fenvix-app/actions/runs/<id>/jobs`, the "Tests" job of test.yml, started_at to completed_at,
GitHub-hosted runners; recorded in the card's "H-5 result"). Runs: 46157738654 249 s, 46156824811 256 s,
46156398500 255 s, 46152176640 234 s, 46149462248 263 s; all pull_request runs of 2026-11-28, newest head
2a8f561f745b (not the pin 1542d564). Their "Databases for the tests" step took 42-44 s (68 s once). My own probe from
this session stays UNKNOWN: HTTP 403 from the session's proxy ("GitHub access to this repository is not enabled for
this session"), and attaching the repository with API access was denied by the session's permission check.

Against it: lane jobs 1-3 take 1359.9 s (median, MEASURED, the database step to the last command; GitHub's 255 s is
the whole job, install included): 0.19x, FAR. Our plain serial (201.0 s, same span) is 1.27x.

## 2. The two numbers (3 lane jobs)

### Number 1: differences against serial, per step

A difference: a test with the same result in all 3 pinned serial runs (`serial.sh`, plain `node --test` as light-measure
pinned it) and another result in the run (`compare_n.py`). 798 tests compared per run: 787 node:test tests, test:rls's
10 checks and its final line. No test is unstable across the 3 serial runs.

| step | tests | lane jobs 1 / 2 / 3: job result | lane jobs 1 / 2 / 3: raw lane results (diagnostic) | serial under the engine, no lanes (serialdet-1 / 2 / 3) |
|---|---|---|---|---|
| s1 github-app unit (engine, H-4) | 237 | 0 / 0 / 0 | - | 0 / 0 / 0 |
| s2 github-app integration (lanes) | 224 | 15 / 15 / 15 | 15 / 15 / 15 | 15 / 15 / 15 |
| rls test:rls (one lane) | 11 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| s3 infra (lanes, isolation none) | 144 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| s4 deploy (lanes) | 91 | 18 / 18 / 18 | 18 / 18 / 18 | 18 / 18 / 18 |
| s5 dashboard unit (engine, H-4) | 91 | 0 / 0 / 0 | - | 0 / 0 / 0 |

All MEASURED (this machine). Every non-zero cell holds the SAME 33 tests (lists compared with `diff`: identical across
the 3 lane jobs, their raw lanes and the 3 serial runs under the engine). The job result is WJ's in every laned step
(section 3), so "raw lane results" is the column that says what the lanes themselves did: the same 33. Classification,
every one ENGINE-CAUSED (detjs `--det` Level 0), none lane-caused, none real:

- s4, 18 tests (`deploy/test/database.test.mjs` 8, `pipeline-2.test.mjs` 8, `review-r024.test.mjs` 1,
  `review-r024b.test.mjs` 1): Level 0 virtualizes `process.pid` in the test process, but the pid in the arguments that
  reach a child process is the real one. The tests name a scratch database `deploy_<tag>_${process.pid}`, create it
  through `pg`, then run `psql` on it: `psql: error: ... FATAL: database "deploy_founder_667" does not exist`.
  Reproduced on a 10-line test outside the app (`detjs node-test --det`, no lanes): `process.pid` printed 738711682,
  `create database dett_738711682` succeeded, then `psql` on that name failed with `database "dett_6586" does not
  exist` (6586 = the real pid); plain `node --test` passes it.
- s2, 15 tests (`github-app/tests/integration/warmup.test.ts` 13, `review-r018.test.ts` 1, `side-by-side.test.ts` 1):
  timing logic against Postgres' clock, e.g. "The input did not match ... /daily cap reached: 6 warm-ups .../. Input:
  "waiting 180 s for the customer's own run of this commit"", "the sweep goes on at once", "it is pending (the
  customer's run of this commit ended without results: warming it up)". Level 0 runs the test process on virtual time
  (`timers=virtual` in detjs' header) while the database's `now()` is real. They fail under the engine with no lanes and
  pass in every plain serial run. That it is the clock is read from the messages; I did not isolate it further.

Step exit codes also differ under the engine (not a test result): s2, s3 and s4 exit 1 in every serialdet run. s3's 144
tests all pass; its exit is detjs' verdict "not proven: undeclared service ... test/cache.test.ts: descendant (python3)
tcp 127.0.0.1:37932" (the test's own local server).

### Number 2: the job time against GitHub

Against GitHub's 255 s (DECLARED, section 1): 0.19x, FAR. On this machine: the lane job is 6.8x SLOWER than serial on this machine, so
it cannot be 1.5x faster than GitHub unless GitHub's job is over 10 times slower than our serial (nothing suggests it).
MEASURED, the database step to the last command (the same span in every run), s:

| run | total | prepare | s1 | pgcopy | s2 | rls | s3 | s4 | build | other |
|---|---|---|---|---|---|---|---|---|---|---|
| serial-1 / 2 / 3 (plain) | 198.7 / 203.0 / 201.0 | 9.2 / 7.9 / 8.3 | 5.3 / 5.0 / 4.9 | - | 76.1 / 77.0 / 78.0 | 2.4 / 3.1 / 2.5 | 49.9 / 54.9 / 51.1 | 36.6 / 35.8 / 37.1 | 9.4 / 8.8 / 9.4 | |
| serialdet-1 / 2 / 3 (engine, no lanes) | 198.9 / 208.9 / 204.1 | | 6.5 / 6.6 / 6.3 | - | 85.6 / 92.2 / 89.8 | 2.6 / 2.3 / 2.2 | 56.3 / 58.6 / 56.9 | 19.0 / 20.3 / 19.3 | | |
| lane job 1 / 2 / 3 | 1359.9 / 1355.7 / 1370.2 | 8.3 / 7.9 / 8.6 | 6.5 / 6.6 / 6.7 | 2.9 / 3.1 / 3.3 | 339.3 / 333.9 / 326.8 | 66.8 / 66.5 / 65.3 | 662.3 / 671.5 / 683.1 | 250.7 / 246.2 / 255.1 | 10.1 / 9.4 / 9.6 | |

Medians: serial 201.0 s, lane job 1359.9 s: 0.148x (MEASURED). serial-1 overlapped the engine's compile; it is kept
because its total is in the middle of the three anyway. s4 under the engine is shorter because its 18 failing tests fail
fast.

Where a laned step's time goes (MEASURED, ms, run_n.sh's phases, lane jobs 1 / 2 / 3):

| step | sensor start | lanes (incl. starting the services and stopping the sensor, ~36 s) | verify (M2) | analysis (M0) | WJ |
|---|---|---|---|---|---|
| s2 | 7119 / 6912 / 7152 | 90475 / 88365 / 88231 | 107717 / 107201 / 105639 | 31317 / 33239 / 31323 | 96375 / 92109 / 88790 |
| rls | 6852 / 7004 / 6988 | 45439 / 45849 / 44883 | 59 / 60 / 46 | 2869 / 2661 / 2579 | 7940 / 7244 / 7336 |
| s3 | 7557 / 6988 / 6865 | 111756 / 112316 / 109217 | 101680 / 103106 / 103044 | 357162 / 364619 / 369192 | 59468 / 60105 / 67655 |
| s4 | 6814 / 7170 / 7406 | 58755 / 59980 / 61037 | 99649 / 99992 / 100930 | 52523 / 47896 / 52172 | 25292 / 24364 / 25968 |

Lane walls, first hold to last hold (MEASURED), against the plain serial step's median: s2 45.5/45.2/44.2,
44.1/43.6/42.7, 43.9/43.6/42.7 s against 77.0 s; s3 30.9/54.0/38.1, 31.5/54.5/40.4, 28.9/51.8/37.5 s against 51.1 s
(lane 2 holds the slowest files and runs under a sensor writing ~10 M records); s4 8.7/6.4/16.0, 9.7/6.6/16.3,
10.5/8.0/17.9 s (shortened by the engine's fast failures); rls 2.8/2.9/2.8 s.

Information only (ESTIMATED, not a gate value, leans optimistic): if lanes were accepted and verification, analysis,
the sensor and the lane services cost nothing, the job would be the median non-laned commands of the lane jobs (39.9 s)
plus the median longest lane of each laned step (s2 44.1 + s3 54.0 + s4 16.3 + rls 2.8) = about 157 s: 1.28x against
our own serial. Below 1.5x even against our own machine.

## 3. Why every laned step went WJ (decide_m.py's triggers; M0's rules unchanged but for the node:test ports in section 5)

The decision was WJ in all 12 laned steps (4 steps x 3 runs). No file failed to take its hold (H-2's whole-job-serial
case did not occur): every lane took one main hold per file plus "pre" and one reset hold per file.

| step | triggers (every run unless said) | cause |
|---|---|---|
| s2 | boundaries 2 and 3 failed: fingerprint (canon) and service bytes differ, and the verification lane bound `127.0.0.1:0` before the hold; FP-1 a and R10-2 on `.detjs/run-*/envout`; M6: all 23 files unproven: `connect database port 127.0.0.1:54329/54322, port ... is inside the ephemeral range` and `connect job-start port 54320` | real state, the app's ports, the engine's own files (below) |
| rls | run 1: "F0 has no result", no window (a harness fault, fixed for runs 2 and 3); runs 2 and 3: only `connect database port 127.0.0.1:54329, port 54329 is inside the ephemeral range` | the app's port |
| s3 | runs 1 and 2: the sensor lost events (25443; 18224); module write under `/tmp/fenvix-warm-*`; `/proc/<pid>/fd` opened between files; R10-2 and FP-1 a on `/root/.npm`; FP-1 b: 3083 / 3208 netlink `sendto` type 20 by lane-persistent processes | sensor capacity, the app (npm cache, tmp dirs), the Node runtime (netlink) |
| s4 | boundaries 2 and 3 failed (fingerprint canon; run 1 also a verification-lane connect to 54322 before the hold); FP-1 a and R10-2 on `.detjs/run-*/envout`; `/proc/<pid>/fd` reads; ports in the ephemeral range | as s2 |

Evidence per cause:
- The job's ports are inside the kernel's ephemeral range: every lane's `portrange.txt` is `32768 60999`; fenvix-app's
  services use 54320, 54321, 54322 and 54329 (the workflow's own; ubuntu-24.04 has the same default range). M0's R10
  (round 7 MINOR 2) makes every connect to a port in that range a door, so no file that touches a database can be
  proven on this app, whatever else holds.
- Boundary fingerprints, s2 slice 2 (svcfp.py items, run 1): in the Supabase database lane 2 (from job start) has
  `audit_log_entries` n=0, `ci_audit_reruns` 0, `ci_defects` 0, `ci_explorations` 0, while its verification lane (from
  lane 1's end) has 44, 15, 10, 5: slice 1's files (api-dashboard, api-warm-cache) leave rows that slice 2's files never
  reset. A real difference in the state slice 2 starts from, correctly refused. In the scratch database the row counts
  are equal but the content differs (`auth.users` n=3 in both, different hashes): ids and times the app generates.
- `.detjs/run-<n>/envout`, `parts`, `vpid`, `prov`, `undeclared`, `lanes`: the engine's own run directory, written by
  every file process and read by the driver; FP-1 a and R10-2 fire on the engine's own files.
- netlink: Node 22 sends `RTM_NEWADDR` (type 20) dump requests (flags 769) beside GETLINK (18) and GETADDR (22); M3b
  accepts only 18 and 22 (smoke run's s4 trace: 18 x28, 20 x19, 22 x41, from the detjs main, the driver and the file
  processes).
- `/proc/<pid>/fd`: listed by `node` processes of the job's tree (P3 fail-closed). I did not find which module does it.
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
  proxies' byte marks at every hold. A file whose hold cannot be taken writes `nohold-<pid>`: none in any run (every lane:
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
   The test:rls unit (a bash script, no node:test hook): the engine takes its holds around it, and its start and end
   markers are stat'ed by the job's own shell (fixed after run 1, whose rls step lacked them).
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
| serialdet-1 / 2 / 3 (`serial.sh ... det`: the 5 node:test steps under `detjs node-test --det`) | 198.9 / 208.9 / 204.1 |

## 7. Files

`results/serial-{1,2,3}/`, `results/serialdet-{1,2,3}/`, `results/lanejob-{1,2,3}/` (times, per-step phases, assignment, boundary,
analysis, decision, merged results, each lane's holds, reporter lines and console). Sensor traces and snapshots stay on
the machine (s3's lane trace alone is 137 MB gzipped).

## 8. Card amendment 1 (relayed by the coordinator; new-brain 486a5fa): deliveries

### H-8, the pid rewrite: whole token only (`node/src/facts.js` `toRealPid`)

A virtual pid in a string is mapped only when it is the whole value, a token standing alone between whitespace or
quotes (`kill <vpid>`, `sh -c "kill <vpid>"`), or the pid segment of a `/proc/<vpid>` path. The `/proc` case is kept
because a must-keep test passes `... && test -d /proc/<pid>` inside a command string (`p1-c-pid-boundaries`, "exec
command string" / "execSync command string"); without it that test fails. A pid inside a longer token
(`deploy_x_<vpid>`, `/tmp/t-<vpid>`) stays as the test wrote it. MEASURED:
- must-pass: the 10-line repro passes under `detjs node-test --det` (`results/h8/repro-before.out`: `database
  "dett_6586" does not exist`; `results/h8/repro-after.out`: passes); s4 under `detjs --det`, whole serial job
  (`results/serialdet-h8`): 0 differences in 91 (the 18 pass). s1, rls, s3, s5: 0; s2: 15 (H-9).
- must-keep: `node --test test/p1-c-virtual-pid.test.js test/p1-c-pid-boundaries.test.js`: 38 tests, 38 pass
  (`results/h8/p1c.txt`; `npm ci` in `node/` first: its dev dependencies were not installed).

### H-9 probe: s2 with the app clock real

`detjs node-test --det --det-disable=time` (time and timers off; detjs' header: `controls=fs,isolation,net,order,seeds`),
s2 only, each run after a fresh database step, 3 runs (`results/h9-{1,2,3}`), MEASURED:
- all 15 pass in every run; s2: 0 differences in 224 in each run;
- s2's time: 86.1 / 85.7 / 82.6 s (under the default `--det`: 85.6 / 92.2 / 89.8 s; plain serial: 76.1 / 77.0 / 78.0 s);
- no test still differs, so none goes to WJ on this account.
Information: detjs' second header line still prints `timers=virtual` with time disabled; the first line (controls) is
the one that says the timers are off.

### H-10, the WJ triggers (delivered: a, b, d, e, f, g, h; c blocked)

Code: `proto/analyze_m.py` (a, b), `run_lane_n.sh` (a, b, f, h), `proto/proxy.py` (h), `proto/gen_sensor2.py` and
`proto/sensor2.bt` (e), `run_n.sh` (e, h). Runs on this machine, from the step-start copies of an earlier database step
(`/srv/nt/start-test`), with `--det-disable=time` on the engine's steps (H-9's decided fix; a stand-in until M0's pin
carries it). Records: `results/h10/`.

- a (MEASURED, fixture `results/h10/fx-1`): each lane writes its service list (`services.txt`: 54320, 54321, 54322,
  54329 with their listener pids) before the job starts; R9-2 does not apply the ephemeral-range rule to those ports, and
  a port-0 bind by the job does not count as a bind to them (an explicit bind to the number still does: the kernel cannot
  hand a port-0 bind a port the lane's listener holds, and the listener is checked at the hold before). Must-fail holds:
  the fixture file connecting to 54399 (declared a hook port for the fixture, bound by nothing in the lane) is UNPROVEN
  with "port 54399 is inside the ephemeral range ... and not a port the lane's services bound (H-10 a)"; the file
  connecting to 54329 is PROVEN. Step 4 under the new rules: 5 of 13 files PROVEN (before: 0).
- b: the engine's run directory is the lane's own directory mounted on `<project>/.detjs` in the lane's mount namespace
  (checked: each lane's `detjs-run` holds its own trace); the cross-lane rules skip `.detjs`, `.detjs/run-<n>` and the six
  named entries. FOUND: the engine writes a seventh name, `run-<n>/filesout` (one file per process), not in the card's
  list, so per the card it stays under the rules, and it still fires FP-1 a and R10-2 in s2 and s4. Adding it to the
  list is the card's decision, not mine.
- d (probe, MEASURED with strace on the machine): the type-20 netlink messages are `SOCK_DIAG_BY_FAMILY` on
  `NETLINK_SOCK_DIAG` (not NETLINK_ROUTE), 40-byte AF_UNIX dump requests sent by the ENGINE's service guard inside the
  test process (`crates/detpy-node/src/unixdiag.rs`, called from `node/src/svcguard.js`). The kernel accepts every
  send (returns 40: not refused); the answers differ between two serial runs of the same file (first reply 1920 bytes
  in both, different content: socket inodes; 35 against 43 sends). By the card's rule: WJ stays.
- e: the sensor drops, at the source, a `/proc` path record identical (pid, syscall, path's first 48 bytes, return) to
  one already printed in the same window (every start/end marker clears the set), and the close/fcntl records of fds
  that a `/proc` open returned; buffers 8192 pages per CPU (M0: 4096). Checked on a toy: a path repeated in one window
  prints once, again after a marker; other paths untouched; `Z end` last. Step 4: 2.1 M records, 0 lost (before:
  4.5-6 M on s4). s3 with 0 lost: not run yet under the new sensor (comes with H-11's jobs).
- f: /tmp and HOME were already lane-private: M0's mklane.sh overlays every data mount, / included, per lane. The rule
  still fires on them by name and correctly so: in s4, F2 leaves `/tmp/fenvix-bootstrap-*` that OF4 in another lane
  lists through `/tmp` (in serial it would see them).
- g (probe): the `/proc/<pid>/fd` reader is the same engine service guard, the test process listing its `psql` child's
  fds (`svcguard.js` `descendants`, strace: reader 14315 = the test file's process, target 14322 = `psql`). Not its own
  fds: per the card it stays a door.
- h: GoTrue (54321) and the auth proxy (54320) are served per lane from the step-start copy behind M0's proxy (a raw mode
  hashes every byte they send); their ports are hook ports. Step 2: F0 and F1 (api-dashboard, api-warm-cache, the files
  that use them) are PROVEN under the new rules (before: unproven on `connect job-start port 54320`).
- c: NOT BUILT. Its definitions (e1, b, b-seq, b-rows, "the same fixed rule per cut", J-5) are in new-brain, which this
  session cannot read; asked the coordinator for the text.

What still sends s2 and s4 to WJ after H-10 (MEASURED, `results/h10/new-s2`, `new-s4`):
- s2: every file but F0, F1 and F5: R9-1 "connect loopback 127.0.0.1:<ephemeral> (no own-endpoint exemption)", the test
  harness's own app server (M0's rule; the card does not touch it); the port-0 bind clause (fixed after this run, see a);
  `filesout` (b); boundaries 2 and 3: fingerprint and bytes differ (c).
- s4: d and g (the engine's service guard) in 6 files; R9-1 loopback; DNS connects to 1.1.1.1:53, 8.8.8.8:53, 8.8.4.4:53
  (an app test); an explicit job bind to 54329 (review-r024's own proxy); `/tmp` (f); `filesout` (b); boundaries (c).
So under the card's rules every DB step still goes WJ for reasons outside H-10's reach (R9-1, the engine's service
guard, app network) or waiting on c. H-11 follows as ordered.

### H-13 (card amendment 2): the lane job declares its services

`FENVIX_JOB_SERVICES` = the number of services the lane serves (4: two Postgres, GoTrue, the auth proxy) is set for the
job's command in every lane (`run_lane_n.sh`) and for steps 1 and 5 (`run_job.sh`): the engine's contract
(`node/src/svcguard.js`), its undeclared-service guard off, the run on the real clock. MEASURED (`results/h13/`), lanes
from the step-start copies of an earlier database step:
- must-fail holds (`fx13`): in a lane with the services declared, a test whose `psql` child connects to 54398 (not
  served) is UNPROVEN, "door: connect loopback 127.0.0.1:54398 (R9-1)", and the step goes WJ; the file whose `psql`
  connects to the served 54329 is PROVEN.
- must-pass holds: s2 and s4 under the lane runner: no sock_diag send and no `/proc/<pid>/fd` read in the job's tree
  (0 such reasons in the analysis of either step), and their tests pass: 0 differences against serial in 224 (s2) and 91
  (s4), both in the job's result and in the raw lane results (every lane: all passed).
- Not a new finding, stated so nobody reads the raw trace wrong: the sensor still records sock_diag sends and
  `/proc/<pid>/fd` reads in the lanes' mount namespaces, by the harness's own tools at the holds (`ss -p` uses
  sock_diag; `fdlist.py` lists every lane process's fds). They are not in the job's tree and the analysis does not read
  them.
- PROVEN files after H-10 and H-13: s2 2 of 23, s4 7 of 13. Both steps still go WJ: s2 on R9-1 (the test harness's own
  app server on an ephemeral loopback port) in 21 files, boundaries 2 and 3 (c), `filesout`; s4 on R9-1 in 6 files,
  boundaries (c), `filesout`.

### H-10 c: the row-level read-set (e1) and b, per cut (delivered as a judge; every cut "not used")

Built from the definitions the coordinator relayed (round 2 with its patches; `rl4.py` on `claude/scan-b` as the
reference). `rlh.py` ports rl4.py's rules to fenvix-app's layout (two servers, several databases, schema-qualified
names); it is a measurement and decides nothing for the job (decide_m.py does). Capture added to the lanes
(`run_lane_n.sh`): jsonlog with every statement and auto_explain's nested statements on both lane servers,
`application_name=fenvix-harness` on every harness connection (I3), a full dump of every user relation and sequence at
each slice's first reset hold in the lane and its verification lane (P2-B4), the servers' counters there and at the
lane's end (backstop), and with `FULLDUMP=1` a dump at every main hold (the writers for b-rows). Parser: EXPLAIN
(GENERIC_PLAN, VERBOSE, FORMAT JSON) on a scratch Postgres 16 started from the step's end copy; equality in Postgres on
scratch copies of the differing rows with the column's own type (P2-B2). A rule not ported answers READS and is named.

MEASURED (capture runs from the step-start copies of an earlier database step; `results/h10c/`; c2 = without per-hold
dumps, c3 = with them):

| step, cut | differing items | decided by |
|---|---|---|
| s2 cut 2 (F8) | scratch gh_test: 7 relations with rows, 2 sequences; Supabase: 22 relations, 3 sequences (slice 1's api files) | NOT USED. Supabase: cleared by e1 (no statement of slices 2-3 touches it; counters unmoved in c2). gh_test: every relation READS: `resetDb`'s TRUNCATE (R2-11), `delete from auth.users where email like` and other statements with no disjoint clearing conjunct (R2-5), an FK child INSERT whose key is among the differing rows (P2-B5), an `INSERT ... SELECT` (I6, also the sequences). b-rows: writers found for part of the rows (F0, F1: replay 9.8 s against a 48.0 s slice, would fit), but the other rows have no earlier writer: see below |
| s2 cut 3 (F15) | gh_test: 9 relations with rows, 2 sequences | NOT USED: the same reads (R2-11, R2-5, R2-1 23505, P2-B5, I6); b-rows: no row has an earlier writer |
| s4 cut 2 (F5) | Supabase: `fenvix_deploy.schema_migrations` | NOT USED: slice 2's statements on the Supabase server cannot be placed (Postgres 15 has no GENERIC_PLAN): READS; its rows have no writer in lane 1's dumps |
| s4 cut 3 (F7) | Supabase: 10 catalog relations (pg_authid, pg_class, pg_attribute, pg_shdepend, ...), `graphql.seq_schema_version`, `fenvix_deploy.schema_migrations` | NOT USED: catalog items differ (the deploy tests create and drop roles, schemas and databases); b cannot target a catalog item |

Why the rows have no earlier writer (s2): the differing rows at a cut were written by the slice's first file itself,
in its `before` hook (`resetDb` and its fixtures), which runs before the reset hold where the cut is taken, in both
versions, with the database's real clock and `gen_random_uuid()` (e.g. gh_installations' row with
`2026-12-05 14:32:33` in the verification lane, another time in the lane). They are the same writes with other values,
not rows an earlier file left: b-rows has nothing to replay, and the cut fails to the serial path.
e1 holds no cut of s2 or s4, b-seq applies to none (no cut's residual is only sequences), b-rows to none.

Capture notes (stated, they change no verdict above): the first capture's sequence dump was broken (`pg_sequences` has
no `is_called`; fixed: one query per sequence); with `FULLDUMP=1` the harness's own dumps at every hold move the
servers' counters, so c3's backstop reads on Supabase are the harness's and are not used (c2 shows those relations
cleared). Fixtures MF1-MF26 / MP1-MP5 belong to M0's build and were not run here.

### H-14 (card amendment 3): the zero-overhead bound per lane count (ESTIMATED; no new run)

`h14.py`, output `results/h14.txt`. Per node:test step (s1-s5, H-4's steps too): each file's duration is its median
over serial-1..3 (MEASURED, plain `node --test`, this machine): for isolation=process the file-level entry of the
reporter (the file's whole process), for s3 (isolation=none) the sum of its top-level tests. The step's wall at L lanes
is the longest contiguous slice of the linear partition into L slices (assign_m.py's), never less than its longest file;
test:rls is one unit (2.5 s). s3's import phase (19.0 s: Node loads every file before the first test) is in no file's
duration: lower = none of it in a lane, upper = all of it in every lane (each lane loads its own files; the CDK library
load is shared by all of them, so upper is the likelier). Core-seconds = L x the job.

Span from the database step to the last command (our measured span; non-laned commands = the database step 8.3 s,
the two typechecks 4.2 + 3.9 s, api:lint 0.6 s, build 9.4 s = 26.4 s, serial medians):

| L | s1 | s2 | rls | s3 lower / upper | s4 | s5 | job lower | job upper | core-s (lower) |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 1.8 | 26.6 | 2.5 | 11.8 / 30.7 | 13.8 | 0.4 | 83.3 | 102.2 | 250 |
| 4 | 1.3 | 21.1 | 2.5 | 9.9 / 28.9 | 11.9 | 0.3 | 73.5 | 92.4 | 294 |
| 8 | 0.7 | 10.9 | 2.5 | 6.4 / 25.4 | 11.9 | 0.2 | 59.0 | 78.0 | 472 |
| 16 | 0.7 | 7.0 | 2.5 | 6.4 / 25.4 | 11.9 | 0.1 | 55.1 | 74.1 | 882 |
| 32 | 0.7 | 6.1 | 2.5 | 6.4 / 25.4 | 11.9 | 0.1 | 54.2 | 73.2 | 1734 |

The whole job, the span GitHub's 255 s covers (+ install and the lint/check steps before the database step: 34.0 s,
light-measure's medians, MEASURED on its machine, cold install):

| L | job lower | job upper | core-s (lower) |
|---|---|---|---|
| 3 | 117.3 | 136.3 | 352 |
| 4 | 107.5 | 126.5 | 430 |
| 8 | 93.1 | 112.0 | 745 |
| 16 | 89.1 | 108.1 | 1426 |
| 32 | 88.2 | 107.2 | 2824 |

Floor (every laned step at its longest file): 54.2 s on our span, 88.2 s on the whole job.

- Smallest L at or below 85 s: on our span, L = 3 by the lower variant (83.3 s) and L = 8 by the upper (78.0 s); on the
  whole job, NONE: even at zero overhead and any L the job is 88.2 s or more, above 85 s. Which span H-15 reads decides
  it: GitHub's 255 s is the whole job, so by the whole-job span this is H-12's stop line and H-11 is not built. I stop
  here and ask the coordinator to confirm the span before building or not building H-11.
- Core-seconds: GitHub 255 s on ubuntu-24.04 (vCPU UNKNOWN: 2 vCPU 510, 4 vCPU 1020 core-s); ours above. Price per
  core-second UNKNOWN: recorded, not judged.
- The bound leans low: plain `node --test` durations (the engine adds ~10 % on s2: 85-92 s against 77 s), no lane
  setup, no sensor, no verification, no analysis; the database step here has its images cached (GitHub's took 42-44 s).
  For comparison, the lane walls MEASURED under the sensor (section 2) were s2 ~44 s at L = 3 against 26.6 s here.

### H-17 (card amendment 4): outcome

The H-12 stop line is reached on fenvix-app and H-11 is not built. H-12 names the whole job. The span does not change
the outcome: H-10 c holds no cut of s2 or s4, so both run on the serial path, 77.0 + 36.6 = 113.6 s (MEASURED, plain
serial medians), above 85 s on either span. The block goes to the founder as a decision. Everything delivered stays:
H-8 (`node/src/facts.js`), the H-9 probe, H-10 a-h (`analyze_m.py`, `run_lane_n.sh`, `run_n.sh`, `proxy.py`,
`gen_sensor2.py`/`sensor2.bt`, `rlh.py`), H-13, H-14 (`h14.py`), `filesout` in H-10 b's names (H-16). Not done: H-11,
H-16's own-endpoint exemption E6 and its fixtures, the 3 lane jobs after H-11.
