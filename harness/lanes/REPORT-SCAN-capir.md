# Provability scan: capir

The order is specs/20261204-scan-parallel.md, which amends specs/20261203-provability-scan.md (points 2-5; point 6 does not apply). Lane: scan-c. Base: claude/m0-lanes 920d27d.

**Verdict: does not fit. S = 1 (no provable cut), and there are doors (loopback, DNS). Not counted.**

## Subject and machine

- **App:** capir 41150c3, the 41 database files of ci.yml:458-564, run in apps/backend as one run with `vitest run --no-file-parallelism <files>`.
  - Every `*_TEST_DATABASE_URL` and flag of those steps is set (capir/testenv.sh).
  - Six databases are created by app_prep: lab_regression_ci, account_proof, capri_persistent_test_ci, capir_test_ci, talent_signal_get298_ci and talent_signal_get451_literal_ci.
  - app_prep migrates and seeds lab_regression_ci, then migrates the 4 extra databases, as ci.yml:466-467 and :482-534 do.
  - All six databases are fingerprinted.
- **File order:** Vitest's own sequencer orders the files within the one run. Both the serial reference and the scan lane use that order, so it is not ci.yml's step order (capir/testenv.sh, as written at 944c5c4).
- **CI image:** `postgres:18-alpine` (ci.yml:405-419), passed through pgcopy.sh. No version was substituted.
- **Node:** 22.22.0 (the job's `node-version: 22`).
- **pnpm:** 11.18.0.
- **Vitest:** 5.1.2, as installed. The 7-fixture port check on 5.1.2 is 7/7 PASS, MEASURED by M0 (`harness/lanes/scan/port/check-5.1.2.txt` on claude/m0-lanes cb9043a; I read the file).
- **Machine:** the container that made every number below has 4 CPUs (Intel Xeon @ 2.30GHz) and 15.7 GiB RAM (MemTotal 16473424 kB). It is a correctness machine; no speed claim is made.

## The runs

- **Configured serial** (serial.sh): exit 0. Tests 1043 passed of 1043: 0 skipped, 0 todo, 0 failed. Wall **847.789 s**, MEASURED. The app is not voided.
- **Scan run** (`APP=capir scan_app.sh 1/1`: C1 prelude, one lane, ARM=perfile, fresh-at-k for k = 1..40): every phase completed. Phase walls in ms, MEASURED: prep 18218, pgcopy 10087, prelude 44950, lanes 1382431, fresh 858907, analysis 121248.
- **Unflushed holds:** none.
- **Sum of per-file times** in the scan lane (holds excluded): **877.108 s**, MEASURED.
- **Per-file cost:** 877.108 / 847.789 = 1.035, MEASURED.
- **One test failed inside the scan lane**, and nowhere else:
  - Test: `legacyChatRecovery.integration.test.ts` › "durable legacy same-attempt recovery over actual handlers and PostgreSQL keeps original publisher A live but denies a resolve reader B revoked after its initial read".
  - Error: `TestTimeoutError: Test timed out in 5000ms`.
  - The lane run was 1042 passed and 1 failed of 1043; the serial run had it green.
  - This is a timing failure under the lane (sensor and holds). It is reported here; the scan's judgement does not depend on it.

## Per-file times and doors (scan lane, per-file arm, MEASURED)

| key | file | s | door kinds |
|---|---|---|---|
| F0 | memoryContentLabDeadline.integration.test.ts | 125.356 | - |
| F1 | legacyChatSessionContinuity.integration.test.ts | 97.309 | loopback |
| F2 | legacyChatProcess.integration.test.ts | 86.461 | loopback |
| F3 | capirTests.integration.test.ts | 68.155 | loopback |
| F4 | legacyChatRecovery.integration.test.ts | 47.800 | loopback |
| F5 | memoryContentReadEnvelope.integration.test.ts | 47.751 | - |
| F6 | memoryLiteralWriter.integration.test.ts | 41.374 | - |
| F7 | accountIdentity.integration.test.ts | 37.397 | loopback |
| F8 | legacyChatAuthority.integration.test.ts | 30.156 | - |
| F9 | capirAuth.integration.test.ts | 29.005 | - |
| F10 | persistentSession.postgres.test.ts | 27.928 | - |
| F11 | memoryReview.integration.test.ts | 25.498 | - |
| F12 | agentSessions.integration.test.ts | 29.326 | - |
| F13 | conversationQueue.integration.test.ts | 21.377 | - |
| F14 | personSourceSync.integration.test.ts | 18.151 | DNS |
| F15 | screenshotContactTasks.integration.test.ts | 14.998 | loopback |
| F16 | mcpConversation.integration.test.ts | 13.763 | loopback |
| F17 | memoryContentReadEnvelope.transaction.integration.test.ts | 12.826 | - |
| F18 | memoryFinalClock.integration.test.ts | 9.456 | - |
| F19 | legacyChatLabLifecycle.integration.test.ts | 9.662 | - |
| F20 | memoryContentReviewSnapshot.integration.test.ts | 9.593 | - |
| F21 | meetingDrafts.integration.test.ts | 7.711 | - |
| F22 | legacyChatSessionLifecycle.integration.test.ts | 7.217 | - |
| F23 | capirTestClient.test.ts | 5.938 | loopback |
| F24 | memoryProposalCommitOrder.integration.test.ts | 7.224 | - |
| F25 | chatMediaLifecycle.integration.test.ts | 5.503 | loopback |
| F26 | mcpInteractions.integration.test.ts | 6.276 | - |
| F27 | legacyChatLifecycle.integration.test.ts | 6.149 | - |
| F28 | timeActivities.integration.test.ts | 3.140 | - |
| F29 | desktopPersistentSession.postgres.test.ts | 3.460 | - |
| F30 | captureActivity.integration.test.ts | 3.495 | - |
| F31 | memoryLiteralSql.integration.test.ts | 3.424 | - |
| F32 | accountSettingsHttp.integration.test.ts | 3.490 | - |
| F33 | memoryDraftTarget.integration.test.ts | 3.342 | - |
| F34 | mcpOauthCleanup.integration.test.ts | 2.235 | - |
| F35 | proposalWithdrawal.integration.test.ts | 2.003 | - |
| F36 | people.integration.test.ts | 0.665 | - |
| F37 | conversationQueueStream.test.ts | 0.838 | loopback |
| F38 | accountSettingsIsolation.integration.test.ts | 0.608 | - |
| F39 | labRegressionConsumer.test.ts | 0.582 | - |
| F40 | persistentSession.test.ts | 0.465 | - |

## Point 5 fields

- **Provable cuts:** **0 of 40.** Every cut differs in the service fingerprint, and the read-set rule cannot hold any of them. The reasons, by count:
  - 27 cuts: a user relation differs and a later slice read or wrote it. Most often this is account_proof:public.account_access_events and account_email_reservations.
  - 3 cuts: the same, for capir_test_ci:public.accounts.
  - 2 cuts: the same, for lab_regression_ci:public.account_email_reservations and lab_regression_ci:public.accounts.
  - 2 cuts: a catalog relation of capir_test_ci differs (doubt).
  - 6 cuts: the service bytes since the file start differ.
  - The per-cut reasons are in `harness/lanes/scan/capir/scan.json`.
- **Largest S:** **1**: no cuts, one slice of 877.108 s. MEASURED, scan lane.
- **Ceiling:** **0.97**, ESTIMATED, from 847.789 / (877.108 × 1.035).
- **Door files:** 11 files.
  - **loopback**, 10 files (F1, F2, F3, F4, F7, F15, F16, F23, F25, F37): `connect loopback 127.0.0.1:<ephemeral port>`, between 1 and 16 distinct ports per file. These are connections to listeners the test files start themselves. The engine's R9-1 rule has no exemption for a process's own endpoint, so each one is a door.
  - **DNS**, 1 file (F14, personSourceSync.integration.test.ts): `connect 8.8.8.8:53` and `connect 8.8.4.4:53`. These two addresses are this container's nameservers (/etc/resolv.conf).
- **Job-level doors:** none, from scan.py's prelude and teardown door lines. The job's WJ triggers are not doors, but I list them here:
  - `prelude fail-closed: statx truncated path`;
  - `FP-1 a: F0 wrote /tmp/capir-memory-content-lab-1uE6ic; a lane-persistent process looked it up as any`.
- **Status:** `does not fit (S < 4); doors also present`. The app is not counted, and the confirming run (point 6) does not apply.

## Found by this first run

1. **Our scripts: capir/setup.sh did not build the packages (fixed, 166358c).**
   - Run 1's prep failed at `pnpm --filter @talent-signal/backend seed` with `ERR_MODULE_NOT_FOUND: .../node_modules/@talent-signal/contracts/dist/index.js`. setup.sh stopped after install.
   - The job's own step "Typecheck, test, and build" (`pnpm backend:ci`, which runs apps/backend/scripts/ci.sh) builds contracts, agent, evaluation and backend. setup.sh now runs that step.
   - The step is MEASURED at 2 min 17 s on this container. Its own tests skip DB-dependent files when no database is configured, exactly as in CI (backend: 2166 passed, 1093 skipped). That is the setup step, not the scan's serial run.
   - Run 1 is discarded.
2. **Proxy CA fix (5e85ef4) and the scan_app serial guard (3767db6):** both are described in REPORT-SCAN-plur.md, and both apply to capir as well.
3. **Every file is fail-closed on "truncated path"** (openat/statx, all 41 files), because of the sensor's 200-byte string limit. This decides the engine's job outcome (WJ). It is not a door, so it does not enter scan.py's status.

## Files

- `harness/lanes/scan/capir/`: scan.json, analyze_m.txt, decision.txt, phases.txt.

## Probe on 84942cf

The coordinator's order (22:29) sets the triangle ENGINE_PIN to claude/m0-lanes **84942cf**, which carries E1 (fields in pieces), E2 (trace end) and E3 (analysis memory). The order is one 2-lane probe, then a stop.

**Result: WJ again, but no longer on a truncated path.** 0 files have a truncated-path reason.

- **What sends the job to WJ:**
  - 4 analyze7 job triggers (a netlink send and a /proc/self/fd open between files, and two R10-2 teardown lookups of /tmp paths);
  - boundary 2 failed;
  - FP-1a;
  - 30 of 42 files unproven.
- **Lane reds: 1, a false red of ours.** It is a 5000 ms timeout in lane 1, on a test that passes serially in about 252 ms.

### How it ran

- **Engine:** `git archive 84942cf harness/lanes/proto`, extracted into a new scratch directory, /tmp/claude-0/s/554967275221/scratchpad/eng-84942cf. It was not merged, and nothing in it was changed.
- **App folders:** the `plur/` and `capir/` folders in that directory were replaced with claude/scan-c's app folders, which differ from the pin only inside the app folders.
- **Run:** `probe84.sh capir /srv/tri/capir-p84`, the same script as in REPORT-SCAN-plur.md's "Probe on 84942cf", with a new OUT.
  1. `docker rm -f` on every container.
  2. capir/services.sh.
  3. machine.json.
  4. `capir/job.sh OUT`.
  5. `APP=capir proto_m.sh OUT 2`.

  A sampler ran alongside every 2 s, recording the VmHWM of every process by command name, the machine's MemAvailable, and the store's real blocks.
- **Machine:** MEASURED by machine.json: 4 CPU Intel(R) Xeon(R) Processor @ 2.30GHz, 16087 MiB, kernel 6.18.44-fc-v1252, boot id 31b8d0a2-8c8f-40ea-ab0e-4e8cfa744aae. That is the same boot as the triangle runs.

### Phases and memory (MEASURED, this container)

- **Wall:** 1535549 ms.
- **Phases (ms):** prep 13870, pgcopy 7164, store 29, index 1954, lanes 537637, verify 59509, analysis 63892, wj 845248, total 1533203.
- **Peak RSS** (VmHWM sampled every 2 s, so the true peak may be a little higher):

  | process | peak (kB) |
  |---|---|
  | node | 1555136 |
  | decide_m.py | 410300 |
  | analyze_m.py | 410136 |
  | bpftrace | 175196 |
  | postgres | 122572 |
  | vitest | 48612 |
  | proxy.py | 22212 |
  | svcfp.py | 17488 |

  The lowest MemAvailable was 12007764 kB.
- **Disk:**
  - store peak 3361328 kB;
  - df before the run: 37349556 kB available on /dev/vda;
  - checkout 1553348 kB.

### Lost lines and trace end (MEASURED)

| trace | Lost lines | last line | sensor-stop.txt |
|---|---|---|---|
| rec/trace.out.gz | 0 | `Z end` | wait-status 0, int-to-exit-ms 35319, records 1973501, lost-lines 0 |
| rec/trace-v2.out.gz | 0 | `Z end` | wait-status 0, int-to-exit-ms 34798, records 99577, lost-lines 0 |
| rec/trace-wj.out.gz | 0 | `Z end` | – |

pieces.txt is 6.

### Decision

- **next.txt:** `wj`.
- **JOB line** (decision.txt, cut at the first M6 reason):

  `JOB -> WJ: between files door: sendmsg netlink 20 769 (M3b: not a GETLINK/GETADDR dump) | between files fail-closed: openat under /proc/<pid> magic link: /proc/self/fd | teardown of lane 1 (R10-2): F25 (lane 2) wrote /tmp/capir-memory-content-lab-20AFDA, looked up as any | teardown of lane 2 (R10-2): F2 (lane 1) wrote /tmp/lab-consumer-4JRJ9g, looked up as any | boundary of slice 2 failed: service fingerprint (canon) differs | FP-1 a: F2 (lane 1) wrote /tmp/lab-consumer-4JRJ9g; a lane-persistent process looked it up as any | M6: 30 files unproven (F0: door: connect loopback 127.0.0.1:33627 ...)`
- **Trigger counts:** `{"overlap_unproven": 1, "boundaries_failed": 1, "analyze_m": 4, "prelude_teardown_red": 1, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}`. The `prelude_teardown_red` 1 is the boundary failure, which decide_m.py adds to the same list (decide_m.py:196).
- **Assignment:**
  - lane 1: F0..F19;
  - lane 2: F20..F40, starting with the overlap run OF19.

### PROVEN and UNPROVEN

- **Totals:** analyze7 found 42 files: **PROVEN 12** (F2 F3 F5 F6 F7 F8 F10 F12 F13 F14 F15 F16) and **UNPROVEN 30**.
- **Truncated path: 0 files.** On b5130012f it was every file, 41 of 41 in each engine run.

The per-file reasons, grouped by kind from analyze_m.txt, are in the table below. "Read" means a lookup in the file's window, mostly "looked up as any".

| kind | files |
|---|---|
| reads /tmp paths that lane-1 files wrote: F2 /tmp/lab-consumer-\*, F11 /tmp/capir-local-crash-\*, F14 /tmp/capir-legacy-lab-authority-\*, F15 /tmp/capir-legacy-short-lab-\* | 22: F20..F40, OF19 (all of lane 2) |
| reads Postgres data files (`./base/24280/*`, `global/pg_internal.init`, `pg_wal/*`) and `/dev/shm/PostgreSQL.*` that F14, F17 and F19 "wrote" (see the note below) | 22: F20..F40, OF19 |
| door: connect loopback 127.0.0.1:PORT (R9-1: no own-endpoint exemption) | 12: F0 F1 F4 F9 F11 F17 F18 F19 F21 F39 F40 OF19 |
| door: connect 8.8.8.8:53 and 8.8.4.4:53 | 1: F37 (personSourceSync) |
| door: connect unix /lanes/2/proxy.sock (R9-1) | 1: F39 (screenshotContactTasks) |

In lane 1, the unproven files are F0 F1 F4 F9 F11 F17 F18 F19, and each is unproven on its loopback door only.

**Note on the Postgres data files.** The trace shows a Postgres process writing them, not the test file:
- the opens of `./base/24280/2601` are by pid 15152;
- 15152 is a child of pid 15125;
- 15125 is `/usr/local/bin/postgres`, exec'd through `chroot` and `env` by the lane script's pid 13773.

The paths are relative (`./base/...`), and analyze_m.txt resolves them under the test's directory (`/home/runner/capir/apps/backend/base/...`).

My reading, which I have not proven: an engine Postgres process, either the lane's server or copyfp's copy server (run_lane_m.sh:47-55), is counted in a test file's window, and its relative paths are resolved against the wrong directory. If so, this is an engine matter (attribution and cwd) and not an app fact. I changed nothing.

### Door files by kind

- **Loopback connect, B4** (12 files). These are connections to 127.0.0.1 ports opened inside the lane, such as F0's own `http.createServer().listen(0, "127.0.0.1")` servers in capirTestClient.test.ts. R9-1 gives no own-endpoint exemption.
- **DNS to 8.8.8.8:53 and 8.8.4.4:53** (F37). These are this container's resolvers (`/etc/resolv.conf`). The lookup is the test's, but the addresses are the container's: a GitHub runner has a different resolver. It is a container fact, not a product fact.
- **AF_UNIX connect to /lanes/2/proxy.sock** (F39). This is the engine's own lane proxy socket, so it is an engine fact, not the app's.

### Lane reds and their serial check

| test | lane | lane result | serial (triangle serial-1..3, /srv/tri/capir-r1) |
|---|---|---|---|
| capirTestClient.test.ts › CapirTestProvisioningClient transport discipline › `preserves_401_headers_when_the_response_body_never_settles` | 1 | failed: `TestTimeoutError: Test timed out in 5000ms` (5003.6 ms) | passed, passed, passed (252.3, 252.3, 252.3 ms) |

- **This is a false red of ours**: a lane-only result on a test that passes serially.
- **It repeats:** the same test failed in lane 1 of all 3 engine runs on b5130012f (/srv/tri/capir-r1/engine-1..3/rec/1/results.json). That is 4 of 4 lane runs. WJ then ran it green, so the triangle's 0 false reds came from WJ.
- **What the test does:** it starts a local HTTP server on 127.0.0.1 that sends headers and then never ends the body, and it expects the client to give up after `timeoutMs: 250`.
- **Only the 401 case fails.** The same loop's 200, 400, 403 and 409 cases pass in the lane.
- **Cause: not found.** I did not change anything to find it.

Lane totals: lane 1 had 425 passed and 1 failed; lane 2 had 637 passed. WJ had 1043 of 1043 passed.

## E5 probe

The coordinator's order (23:07): E5's first probe (`main-eng-review-engine-findings-20261204.md` E5), on the lane false red `capirTestClient.test.ts › preserves_401_headers_when_the_response_body_never_settles`.

**Result: the lane red comes from the engine's reset hold, by its length. It is not the sensor's cost, not CPU sharing between lanes, and not the lane's network namespace.**
- The reset hold blocks the Vitest worker's thread for about 6.5 to 10.5 s while copyfp takes the reset fingerprint.
- When the worker is blocked for 7 s or more before the file's tests, one of the file's "never settles" tests times out at 5000 ms. This happens in the lane, and also serially on the host with no sensor and no namespace.
- **E5's decision: the job stays WJ.**
  - The timeout does not go away with one lane fewer: the file alone with LANES=1 fails 3 of 3.
  - It passed alone with LANES=2 in 3 of 3, where the hold happened to be shorter (6.5 to 7.0 s). It failed in the full 2-lane probe, where the hold was 10.5 s.
  - So the lane count is not what decides it, and the rule min(S, 3, CPUs - 1) does not apply. The red was not rerun to green.

### Runs

- **Engine and folders:**
  - the engine is `git archive 84942cf harness/lanes/proto`, the same scratch copy as "Probe on 84942cf";
  - the app folders are claude/scan-c's;
  - the sensor is 84942cf's sensor2.bt (6 pieces).
- **Script:** each run is `e5.sh APP FILE KIND OUT` (verbatim below).
  - Every run first does `docker rm -f` on all containers and makes the app's databases fresh: serial kinds through app_prep, lane kinds through services.sh and the engine's own prep.
  - Every OUT is new.
- **Machine:** this container, 4 CPU Intel(R) Xeon(R) Processor @ 2.30GHz, 16087 MiB.
- **What the run kinds do:**

| kind | what runs |
|---|---|
| serial | the test command with FILES=FILE on the host, as the job user |
| sensor | the same, inside a fresh private mount namespace, with sensor2.bt tracing that namespace (`bpftrace -B line`, MAX_STRLEN 200, RB pages 4096). 0 Lost lines in all 6 sensor runs |
| netns | the same, without the sensor, inside a fresh network namespace with only `lo` up |
| netmirror | netns plus the engine's own `mirror_if.py` (M3b), as run_lane_m.sh:29 does in a lane. The host's links are rebuilt as ifb links and routes are removed |
| lane1, lane2 | `FILES=FILE APP=capir proto_m.sh OUT 1` or `OUT 2`. The file alone. With LANES=2 and one file, lane 2 gets no file |
| pauseall, paNNNN | serial, with `--config /srv/tri/e5-cfg/pa….config.mjs`: the app's own vitest config (environment node, include src/\*\*/\*.test.ts) plus a setup file. The setup file blocks the worker's thread synchronously (`Atomics.wait`) for 10000 ms (pauseall) or NNNN ms, once, in a setup-file `beforeAll` before the test file's own `beforeAll`. No test timer runs then. This imitates the reset hold, which blocks the worker in a synchronous read of /run/fenvix/rack. No engine or app change |
| pause | as pauseall, but the 10 s block is at the first test's `beforeEach`. So it counts against that test's 5 s timeout too, and that test also fails |

### capirTestClient.test.ts (15 tests). The 401 never-settles test (MEASURED, ms)

| kind | run 1 | run 2 | run 3 | the file (ms) | reset hold (ms) |
|---|---|---|---|---|---|
| serial | passed 252.7 | passed 251.1 | passed 251.1 | 1584, 1567, 1560 | – |
| sensor | passed 252.7 | passed 251.1 | passed 251.8 | 1611, 1562, 1561 | – |
| netns | passed 251.8 | passed 251.8 | passed 251.9 | 1572, 1564, 1588 | – |
| netmirror | passed 252.8 | passed 251.6 | passed 251.3 | 1621, 1560, 1561 | – |
| lane1 (lane 1) | **failed 5004.6** | **failed 5003.5** | **failed 5004.2** | 16473, 15781, 15463 | 10124, 9458, 9137 |
| lane1 (its WJ) | passed 252.1 | passed 251.2 | passed 252.5 | 1668, 1661, 1668 | 90, 84, 82 |
| lane2 (lane 1) | passed 252.7 | passed 252.0 | passed 252.0 | 8615, 8081, 8190 | 7029, 6506, 6628 |
| lane2 (its WJ) | passed 252.3 | passed 252.2 | passed 251.2 | 1652, 1685, 1642 | 87, 113, 74 |
| pauseall (10 s) | **failed 5005.7** | **failed 5004.1** | **failed 5003.5** | 6355, 6336, 6347 | – |
| pause (10 s at the first beforeEach) | **failed 5004.3** (and the first test, 10006.2) | – | – | 16356 | – |

The reset hold is `rack - rarr` of F0 in the lane's holdtimes. The first test of the file carries the hold: in lane1, 'rejects_a_200_success_with_a_wrong-version_wrapper…' took 10162.7 ms in the lane against 34.8 ms serially. In every lane run, the other 14 tests passed. The full 2-lane probe on 84942cf (/srv/tri/capir-p84) had a reset hold of 10529 ms for F0 (rsnap-F0.log) and the same failure.

**Block length, serial (one run each, MEASURED):**

| block before the file's beforeAll | result |
|---|---|
| 6000 ms | 15 of 15 passed (401: 251.6 ms) |
| 7000 ms | **403** never-settles failed, 5004.5 ms (401 passed, 251.4 ms) |
| 8000 ms | **401** failed, 5005.3 ms |
| 9000 ms | **401** failed, 5004.4 ms |
| 10000 ms | **401** failed, 5005.7 / 5004.1 / 5003.5 ms |

A block of 7 s or more makes one "never settles" test time out, and which one moves with the block's length. The test sets `timeoutMs: 250` on the client, which passes `AbortSignal.timeout(250)` to `fetch` and then awaits `response.text()` on a body the server never ends. In the failing test, that 250 ms abort does not end the body read.

So some time-based state, set up before the block, goes wrong when the worker's thread is stopped for 7 s or more. I have not found which: Node's or undici's timers, or the http servers the file starts in its `beforeAll`. That would need a change in the app or in Node to look at, and the order allows neither.

### legacyChatRecovery.integration.test.ts (16 tests; no red). The file and its slowest test (MEASURED, ms)

| kind | run 1 | run 2 | run 3 | reset hold (ms) |
|---|---|---|---|---|
| serial | 16/16, file 35589; slowest 'fences completed-publication delivery after its real COMMIT ACK (readerExpired=true)' 6520.9 | 16/16, 36008; 6520.6 | 16/16, 33447; 6219.8 | – |
| sensor | 16/16, 34079; 6451.5 | 16/16, 35035; 6507.0 | 16/16, 33639; 6389.7 | – |
| lane1 (lane 1) | 16/16, 48833 | 16/16, 44676 | 16/16, 45160 | 9795, 10357, 9858 |
| lane1 (WJ) | 16/16, 36478 | 16/16, 35169 | 16/16, 36707 | – |
| lane2 (lane 1) | 16/16, 47576 | 16/16, 47244 | 16/16, 43697 | 9379, 10147, 10002 |
| lane2 (WJ) | 16/16, 35584 | 16/16, 34894 | 16/16, 33873 | – |

- **Lane file time:** in the lanes, the file takes the serial time plus the reset hold, within about 3 s.
- **Which test carries the hold:** the first test, 'preserves disabled local201 without inventing a model descriptor or dispatch', took 11564 to 12395 ms in lane 1, which is what the slowest-test column picks up.
- **Sensor cost:** with the sensor on, the file took 33639 to 35035 ms, against 33447 to 36008 ms without it. That is within run-to-run spread.

### What makes the time

| candidate | measured | verdict |
|---|---|---|
| the sensor's cost | serial with the sensor: 401 at 251.1 to 252.7 ms, file 1561 to 1611 ms, the same as without (1560 to 1584 ms); legacyChatRecovery the same within spread; 0 Lost | **not the cause** |
| CPU sharing between lanes | the file alone with LANES=1 (no other lane, no verification lane) fails 3 of 3 | **not the cause** |
| the lane's network namespace (loopback) | serial in a network namespace with only `lo`, and with the engine's mirror_if.py, passes 3 of 3 each | **not the cause** |
| **the reset hold's length** | lane failures at holds of 9137 to 10529 ms; lane passes at 6506 to 7029 ms; serial with an imitated block fails from 7000 ms and passes at 6000 ms | **the cause** (the trigger; the mechanism inside the app's runtime is not found) |

**For the engine (not changed):**
- The reset hold's length is copyfp: a pg_basebackup, a copy server start and svcfp, run while the worker waits.
- The hold blocks the test's own process, not just a gap between files. So a file with time-sensitive state set up before its first test can fail in a lane only.

### unitae part-preset-student-slip

Not run. To make it possible, I gave unitae/testenv.sh a `FILES` filter (d20b36ac, app folder only). The coordinator then queued the Postgres attribution item and the determinism probe ahead of it. The capir result above already decides E5.

### e5.sh (outside the repository, verbatim)

```bash
#!/bin/bash
# e5.sh APP FILE KIND OUT : one E5 probe run of one test file, alone (engine 84942cf proto, scan-c app folders).
#   serial  : docker rm -f all; app_prep; the test command with FILES=FILE, on the host, as the job user
#   sensor  : as serial, inside a fresh private mount namespace, with the 84942cf sensor2.bt (6 pieces) tracing that namespace
#   netns   : as serial, inside a fresh network namespace with only loopback up (no sensor)
#   netmirror : as netns, plus the engine's own mirror_if.py (M3b: the host's links rebuilt as ifb links, routes removed), as run_lane_m.sh:29 does
#   pause   : as serial, with --config /srv/tri/e5-cfg/pause.config.mjs (the app config plus setupFiles pause-setup.mjs, (blocks the worker 10 s once, at the first test's beforeEach: the reset hold imitated)
#   pauseall: as pause, but the 10 s block is in a setup-file beforeAll (before the test file's own beforeAll; no test timer runs)
#   paNNNN  : as pauseall, with an NNNN ms block
#   lane1 / lane2 : docker rm -f all; services.sh; FILES=FILE APP=APP proto_m.sh OUT 1|2
set -u
P=/tmp/claude-0/s/554967275221/scratchpad/eng-84942cf/harness/lanes/proto; H=$P
APP=$1; F=$2; K=$3; O=$4
[ ! -e $O ] || { echo "OUT $O exists: refused"; exit 2; }
ls /srv/lanes-img/store-* >/dev/null 2>&1 && rm -f /srv/lanes-img/store-*
mkdir -p $O; chmod 777 $O; exec > >(tee -a $O.log) 2>&1; echo "== $(date -u +%FT%TZ) $APP $F $K $O"
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
export FILES=$F
case $K in
lane1|lane2) bash $P/$APP/services.sh >/dev/null || exit 3; APP=$APP bash $P/proto_m.sh $O ${K#lane}; echo "next $(cat $O/next.txt 2>/dev/null)";;
serial|sensor|netns|netmirror|pause|pauseall|pa6000|pa7000|pa8000|pa9000)
  . $P/$APP/testenv.sh; . $P/$APP/app.sh; app_prep >/dev/null 2>&1 || { echo prep failed; exit 3; }
  CMD="cd $APIDIR && $(testcmd $O/results.json)"; RUN="setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c"
  [ $K = pauseall ] && CMD="$CMD --config /srv/tri/e5-cfg/pauseall.config.mjs"
  case $K in pa[0-9]*) CMD="$CMD --config /srv/tri/e5-cfg/$K.config.mjs";; esac
  [ $K = pause ] && CMD="$CMD --config /srv/tri/e5-cfg/pause.config.mjs"
  t=$(date +%s%N)
  if [ $K = serial ] || [ $K = pause ] || [ $K = pauseall ] || [ "${K#pa[0-9]}" != "$K" ]; then $RUN "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
  elif [ $K = netns ]; then unshare -n bash -c "ip link set lo up; $RUN \"\$0\"" "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
  elif [ $K = netmirror ]; then
    python3 -c "import json,subprocess as s; print(json.dumps({'link':json.loads(s.run(['ip','-j','link'],capture_output=True,text=True).stdout),'addr':json.loads(s.run(['ip','-j','addr'],capture_output=True,text=True).stdout)}))" > $O/hostif.json
    unshare -n bash -c "ip link set lo up; python3 $P/mirror_if.py $O/hostif.json > $O/mirror.log 2>&1 || echo MIRROR FAILED; $RUN \"\$0\"" "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
  else
    unshare -m --propagation private sleep 100000 & HP=$!; sleep 0.5; NS=$(stat -Lc %i /proc/$HP/ns/mnt)
    BPFTRACE_MAX_STRLEN=200 BPFTRACE_PERF_RB_PAGES=4096 BPFTRACE_MAX_PROBES=1024 bpftrace -B line -q $P/sensor2.bt $NS 0 0 > $O/trace.out 2> $O/trace.err & BP=$!
    until grep -q . $O/trace.out 2>/dev/null; do sleep 0.2; nsenter -t $HP -m true; kill -0 $BP 2>/dev/null || { echo sensor died; break; }; done
    t=$(date +%s%N); nsenter -t $HP -m $RUN "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
    echo $(( ($(date +%s%N)-t)/1000000 )) > $O/wall_ms; kill -INT $BP; wait $BP; kill $HP
    echo "trace lines $(grep -ac . $O/trace.out) Lost $(grep -c '^Lost' $O/trace.out)"; gzip $O/trace.out
  fi
  [ -s $O/wall_ms ] || echo $(( ($(date +%s%N)-t)/1000000 )) > $O/wall_ms; echo "exit $(cat $O/exit) wall_ms $(cat $O/wall_ms)";;
esac
echo "== $(date -u +%FT%TZ) done $O"
```

The setup files (/srv/tri/e5-cfg/), for example `pauseall-setup.mjs`:

```js
// E5 probe variant: block the worker's thread 10 s once, in a setup-file beforeAll (before the test file's own beforeAll).
import { beforeAll } from "/home/runner/capir/node_modules/.pnpm/vitest@5.1.2_@opentelemetry+api@1.9.1_@types+node@26.6.11_happy-dom@21.0.4_vite@8.4.0_@_10c065c9e683c65441b4831179603293/node_modules/vitest/dist/index.js";
beforeAll(() => { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10000); }, 20000);
```

The runs and their logs are in /srv/tri/e5/ (local to this container). The run commands: `bash e5.sh capir src/modules/capirTestClient.test.ts KIND /srv/tri/e5/cc-KIND-i` and `bash e5.sh capir src/modules/legacyChatRecovery.integration.test.ts KIND /srv/tri/e5/lcr-KIND-i`. Runs 1 were by hand, and the rest came from e5all.sh, which loops over the same calls. The results were read with e5res.py (each results.json: test counts, the file's endTime - startTime, and the 401 test or the slowest test).

## Postgres attribution (pgattr/pgwhy)

The coordinator's item (23:43) runs M0's read-only tools from claude/m0-lanes **35244787e** on this report's 84942cf probe record, /srv/tri/capir-p84/rec. The tools were taken with `git archive 35244787e harness/lanes/proto` into /tmp/claude-0/s/554967275221/scratchpad/eng-35244787 and were not changed. They ran with `TRACE_SPILL=/srv/tri/spill`, the directory where they decompress the trace.

```
$ python3 harness/lanes/proto/pgattr.py /srv/tri/capir-p84/rec
pid_max 32768; job-set pids 889; trace not whole: []
pid number wraps per lane (a fork child number far below the one before): {2: 3, 1: 3}
forks by a process outside the job set whose child number was already in the job set (pid reuse): 37
  lane 2: parent exec /usr/local/bin/postgres -> child exec None: 13
  lane 1: parent exec /usr/local/bin/postgres -> child exec None: 9
  lane 2: parent exec ? -> child exec /usr/bin/date: 4
  lane 2: parent exec /usr/local/bin/python3 -> child exec /usr/bin/psql: 4
  lane 2: parent exec ? -> child exec /usr/local/bin/python3: 2
  lane 1: parent exec /usr/local/bin/python3 -> child exec /usr/bin/psql: 1
  lane 2: parent exec ? -> child exec /usr/bin/ss: 1
  lane 2: parent exec ? -> child exec None: 1
  lane 1: parent exec ? -> child exec /usr/bin/date: 1
  lane 1: parent exec ? -> child exec /usr/bin/seq: 1
  e.g. t=24592512772912 lane 1 parent 15131 (/usr/local/bin/postgres, bound [0, 15432]) forked 19411 (already in the job set), which exec'd None
  e.g. t=24626200398980 lane 1 parent 15131 (/usr/local/bin/postgres, bound [0, 15432]) forked 25000 (already in the job set), which exec'd None
  e.g. t=24722477135887 lane 2 parent 13773 (?, bound -) forked 8418 (already in the job set), which exec'd /usr/bin/date
  e.g. t=24722483031200 lane 2 parent 15125 (/usr/local/bin/postgres, bound [0, 15432]) forked 8419 (already in the job set), which exec'd None
  e.g. t=24732304523515 lane 2 parent 15125 (/usr/local/bin/postgres, bound [0, 15432]) forked 10153 (already in the job set), which exec'd None
  e.g. t=24737985503411 lane 1 parent 15131 (/usr/local/bin/postgres, bound [0, 15432]) forked 11324 (already in the job set), which exec'd None
  e.g. t=24738006493714 lane 1 parent 11260 (/usr/local/bin/python3, bound -) forked 11325 (already in the job set), which exec'd /usr/bin/psql
  e.g. t=24779654435555 lane 1 parent 15131 (/usr/local/bin/postgres, bound [0, 15432]) forked 18058 (already in the job set), which exec'd None
job-set pids that exec postgres: {}
$ python3 harness/lanes/proto/pgwhy.py /srv/tri/capir-p84/rec 15152 15125 13773
== pid 15152: in the job set: False
   t=24382758479403 lane 2 window between files: forked by 15125 (not job)
== pid 15125: in the job set: False
   t=24382724292988 lane 2 window between files: forked by 13773 (not job)
   t=24382726162486 lane 2 window between files: exec /usr/sbin/chroot
   t=24382726870812 lane 2 window between files: chroot /lanes/2/pg/img ret 0
   t=24382726876262 lane 2 window between files: chdir / ret 0
   t=24382727029215 lane 2 window between files: exec /usr/bin/env
   t=24382727234091 lane 2 window between files: exec /usr/local/bin/gosu
   t=24382732385076 lane 2 window between files: exec /usr/local/bin/postgres
   t=24382741069279 lane 2 window between files: chdir /var/lib/postgresql/18/docker ret 0
== pid 13773: in the job set: False
```

**Which record put pid 15152 in the job set: none.** pgwhy says 15152 is not in the job set.
- **Fork:** 15125 forked it in lane 2, between files.
- **Exec, chroot and chdir:** 15125 is lane 2's Postgres server, which ran `chroot /lanes/2/pg/img` and `chdir /` and later `chdir /var/lib/postgresql/18/docker`. Those records belong to 15125. 15152 has no chroot or chdir record of its own.
- **Why I named 15152:** it was the first opener of `./base/24280/2601` in the trace. That pick was wrong: those opens are lane 2's server starting up, not the writes analyze_m attributed to F14, F17 and F19.

**What does put Postgres in the job set in this run: pid reuse.** pgattr counts 37 forks by a process outside the job set onto a pid number already in it, with 3 pid_max wraps per lane (pid_max 32768). 22 of the 37 are Postgres servers forking backends: 9 in lane 1 and 13 in lane 2. I ran pgwhy on four of the numbers pgattr names:

```
$ python3 harness/lanes/proto/pgwhy.py /srv/tri/capir-p84/rec 19411 25000 11324 18058
== pid 19411: in the job set: True
   19411: forked by job pid 19410 (t=24401318640237)
   19410: forked by job pid 19375 (t=24401317002882)
   19375: the exec after setpriv (t=24400752558188)
   the number 19411 was forked 2 times: [(24401318640237, 19410), (24592512772912, 15131)]
   t=24401318640237 lane 2 window between files: forked by 19410 (job)
   t=24401321204158 lane 2 window between files: exec /usr/bin/dirname [in job set]
   t=24592512772912 lane 1 window between files: forked by 15131 (not job)
== pid 25000: in the job set: True
   25000: forked by job pid 19397 (t=24430639639641)
   19397: forked by job pid 19365 (t=24401243971820)
   19365: the exec after setpriv (t=24400709113974)
   the number 25000 was forked 2 times: [(24430639639641, 19397), (24626200398980, 15131)]
   t=24430639639641 lane 1 window F4: forked by 19397 (job)
   t=24430640408987 lane 1 window F4: exec /opt/node22.23.5/bin/node [in job set]
   t=24626200398980 lane 1 window F14: forked by 15131 (not job)
== pid 11324: in the job set: True
   11324: forked by job pid 11314 (t=24542518853444)
   11314: forked by job pid 19410 (t=24542015690669)
   19410: forked by job pid 19375 (t=24401317002882)
   19375: the exec after setpriv (t=24400752558188)
   the number 11324 was forked 2 times: [(24542518853444, 11314), (24737985503411, 15131)]
   t=24542518853444 lane 2 window F25: forked by 11314 (job)
   t=24737985503411 lane 1 window between files: forked by 15131 (not job)
== pid 18058: in the job set: True
   18058: forked by job pid 18036 (t=24584717411014)
   18036: forked by job pid 19397 (t=24584333375989)
   19397: forked by job pid 19365 (t=24401243971820)
   19365: the exec after setpriv (t=24400709113974)
   the number 18058 was forked 3 times: [(24395842223218, 15131), (24584717411014, 18036), (24779654435555, 15131)]
   t=24395842223218 lane 1 window between files: forked by 15131 (not job)
   t=24584717411014 lane 1 window F10: forked by 18036 (job)
   t=24779654435555 lane 1 window F19: forked by 15131 (not job)
```

In this run, the F14 and F19 attributions come from pid reuse:
- **F14:** pid number 25000 entered the job set as a `node` process in F4's window. In F14's window, lane 1's Postgres server (15131, bound 15432) forked a backend with the same number.
- **F19:** pid number 18058 entered the job set in F10's window, and 15131 reused it in F19's window.
- **How the reuse spreads:** analyze_m.py keys the job set by pid number and the sensor records no exit, so each backend is counted as the job's. Its relative writes (`./base/24280/…`, `pg_wal/…`, `global/pg_internal.init`) are then resolved under the job's directory, `/home/runner/capir/apps/backend/…`.
- **Not checked:** I did not trace which reused number wrote in F17's window. That would take another pgwhy call.

**Where this run differs from M0's:**
- **Node:** this run used **22.23.5**. The trace shows exec `/opt/node22.23.5/bin/node`, and scan-c's capir/testenv.sh and setup.sh set 22.23.5. The 84942cf pin's own capir folder has 22.22.0. So the versions are the other way round from the order's note: 22.23.5 here, 22.22.0 in the pin's folder.
- **job.sh:** scan-c's capir/job.sh runs `pnpm backend:ci` as the job's "Typecheck, test, and build" step: 117874 ms in this run, MEASURED (steps.txt). That step is not in the pin's capir folder.
- **Pids:** M0's run forked child pids 15169 to 22607 with no wrap and 0 reuse. This run's pid numbers wrapped 3 times per lane: the container's pid counter was already high, and job.sh's steps forked many processes before the lanes started. A wrap is what lets a Postgres backend take a number the job held earlier.

## Cross-lane estimate

The coordinator's item (00:43) runs M0's scratch variants of analyze_m.py (claude/m0-lanes 5ca565b35, `harness/lanes/scan/crosslane/`) on this report's 84942cf probe record, /srv/tri/capir-p84. That trace has 3 pid wraps per lane.
- **scratch-a.diff:** membership at every fork, against pid reuse.
- **scratch-b.diff:** empty-path dirfd lookups placed on their own open, an upper bound.

**Every number in this section is ESTIMATED:** it is scratch code, not the engine.

| analyze_m.py | lane-2 files | UNPROVEN | with an "as any" reason | only cross-lane reasons |
|---|---|---|---|---|
| 84942cf (the branch) | 22 | **22** | 22 | 17 |
| a | 22 | **22** | 22 | 18 |
| b | 22 | **8** | 0 | 3 |
| a+b | 22 | **4** | 0 | 0 |

- **What each variant clears:**
  - a alone changes no lane-2 verdict: the "looked up as any" lookups (b's target) cover every lane-2 file.
  - b alone leaves 5 files unproven on the Postgres data-file reads that F14, F17 and F19 "wrote": F30, F31, F34, F39 and F40. Those are the pid-reuse attributions, which a removes.
  - With both, 4 files remain, and none on a cross-lane reason.
- **Base check:** the base run's lane-2 lines are identical to the probe's own analyze_m.txt.
- **Lane 1:** 8 files are UNPROVEN under both base and a+b.

**The 4 lane-2 files still UNPROVEN under a+b, by reason kind:**

| kind | files |
|---|---|
| door: connect loopback 127.0.0.1:PORT (R9-1: no own-endpoint exemption) | OF19 (4 ports), F21 (4 ports), F39 (1 port) |
| door: connect 8.8.8.8:53 and 8.8.4.4:53 (this container's resolvers) | F37 |

**JOB lines:**
- **The branch:**

  `JOB -> WJ: between files door: sendmsg netlink 20 769 … | between files fail-closed: openat under /proc/<pid> magic link: /proc/self/fd | lane 1 runner main exit 1 (prelude or teardown red) | teardown of lane 1 (R10-2): F25 (lane 2) wrote /tmp/capir-memory-co…`
- **a+b:**

  `JOB -> WJ: lane 1 runner main exit 1 (prelude or teardown red)`

  The lane-1 exit 1 is the false red of the E5 probe above.

### How it ran

- **Scratch copies:** three copies of `git archive 84942cf harness/lanes/proto` (/tmp/claude-0/s/554967275221/scratchpad/xl/{a,b,ab}/proto), each patched with `patch analyze_m.py < scratch-a.diff`, `< scratch-b.diff`, or both, in the order a then b. Nothing on the branch was changed.
- **Records:** M0's e3prep.sh (5ca565b35:harness/lanes/scan/findings/e3/e3prep.sh) made a /lanes copy of the record at /srv/xl/w/lanes, with the traces gunzipped.
- **Analyses:** each analyze_m.py ran on it with `nice -n 19`, beside the capir determinism run, taking 27 to 31 s each.
- **Counts:** made with est.sh's own counting code, from the lines `(O?F\d+) lane 2`.

xl.sh (outside the repository, verbatim):

```bash
#!/bin/bash
# xl.sh : M0's est.sh, with this container's paths: e3prep.sh's /lanes copy of /srv/tri/capir-p84 at /srv/xl/w/lanes, then
# analyze_m.py of 84942cf (base) and of the scratch variants a, b, ab on it, niced.
X=/tmp/claude-0/s/554967275221/scratchpad/xl; R=/srv/tri/capir-p84; W=/srv/xl/w
[ -e $W ] && { echo "$W exists: refused"; exit 2; }
bash $X/e3prep.sh $R $W >/dev/null 2>&1 || { echo e3prep failed; exit 3; }
for v in base:/tmp/claude-0/s/554967275221/scratchpad/eng-84942cf/harness/lanes/proto a:$X/a/proto b:$X/b/proto ab:$X/ab/proto; do
  n=${v%%:*}; P=${v#*:}; t=$(date +%s); nice -n 19 python3 $P/analyze_m.py $W/lanes > $W/$n.txt 2>&1; echo "$n rc $? $(( $(date +%s)-t )) s"
done; echo XL END
```

## Determinism probe

The order is the coordinator's (23:12): `main-eng-review-cap-work-list-20261204.md`, finding 8, as replaced by Patch P.

**Outcome for capir: leftover or mixed decides, so the outcome is a' plus e1.**
- Under ub_fp_only, S is **1** with noise removed (0 provable cuts) and **2** with leftover or mixed removed (3 provable cuts).
- This run's own S is 1, so only the leftover-or-mixed removal unlocks more S.
- The old scan.json as the S input gives the same ranking: S 1 against S 2 (0 against 2 provable cuts).
- Reported, not acted on.

### How it ran

- **Proto and folders:** `git archive b3439cb harness/lanes/proto` (m0-lanes) with claude/scan-c's app folders. The details and det.sh are in REPORT-SCAN-plur.md "Determinism probe".
- **Run:** `SERIAL2=1 CAPDUMP="F1 F2 F4 F6" APP=capir scan_app.sh 1/1 /srv/det/capir-1`.
  - Before the run, `docker rm -f` on all containers. This was the only app on the machine, apart from the read-only cross-lane analyses above, run with `nice -n 19`.
  - The file set is the scan's: the 41 database files.
  - FP_ITEMS is set at every reset hold by the engine itself.
  - CAPDUMP takes the first 4 fingerprint-only cuts of harness/lanes/scan/capir/scan.json by classes.py's `fp_only`: k = 1, 2, 4, 6.
- **Run figures (MEASURED, 4 CPU / 16087 MiB):**
  - configured serial: exit 0, 708758 ms;
  - phases (ms): prep 14274, pgcopy 7354, store 30, index 3524, prelude 66879, lanes 1502684, verify 58, fresh 705908, analysis 412458, total 2733339;
  - serial2.txt: `1`.
- **This run's scan.json:** S 1, no provable cut, longest 789.142 s. Status: `does not fit (S < 4); doors also present`, with door kinds DNS, loopback, other and unix socket.

### Classes

340 items across the 6 databases:

| class over the cuts | items | by database |
|---|---|---|
| leftover | 194 | talent_signal_get451_literal_ci 187, capir_test_ci 2, capri_persistent_test_ci 2, lab_regression_ci 2, talent_signal_get298_ci 1 |
| mixed | 144 | lab_regression_ci 91, talent_signal_get451_literal_ci 20, account_proof 19, capir_test_ci 14 |
| needs-count | 2 | pg_class of lab_regression_ci and of talent_signal_get451_literal_ci |
| noise (over the cuts) | 0 | – |

- **Noise:** it appears only per cut. Every item is noise at F1 (22 items), and some later items are too, but every one of them later becomes mixed, so no item is noise over the cuts.
- **The 8 sequences:** all leftover.
- **The talent_signal_get451_literal_ci catalogs:** pg_attrdef, pg_attribute, pg_constraint, pg_depend, pg_index, pg_proc, pg_sequence, pg_trigger and pg_type are mixed.
- **Class counts per cut**, from the per-cut columns of the full output:
  - F1: noise 22;
  - F2: mixed 22, noise 10, leftover 1;
  - F4: mixed 32, noise 6, leftover 1;
  - F6: mixed 38, leftover 4;
  - F10: mixed 82, noise 7, leftover 4;
  - F20: mixed 119, leftover 5, needs-count 1;
  - F31 to F34: mixed 140, leftover 192, needs-count 2. Here the 187 get451 leftovers enter.
  - F40: mixed 144, leftover 193, needs-count 2.

**CAPDUMP** (every user relation of the 6 databases, 970 relations per dump). This compares rows in rec/1 (A), rec/2 (B) and rec/f\<k\> (fresh):

| hold | relations equal in A, B and fresh | relations with A ≠ B and fresh ≠ A |
|---|---|---|
| F1 | 948 | 22 (e.g. lab_regression_ci.accounts: 42 rows in A, B and fresh) |
| F2 | 938 | 32 (e.g. lab_regression_ci.accounts: A 62, B 62, fresh 22 rows) |
| F4 | 932 | 38 (e.g. capir_test_ci.accounts: 33, 33, 33) |
| F6 | 932 | 38 (e.g. capir_test_ci.accounts: A 33, B 33, fresh 0) |

- **A against B:** the differing relations have the same row count, with different row values, so serial A and serial B differ in the values the tests write (noise in content).
- **Fresh against serial:** from F2 on, fresh-at-k has fewer rows than serial, so the rows the earlier files left behind are missing (leftover). At F6, the capir_test_ci rows are absent from fresh altogether.
- **Combined:** most items are mixed.

### classes.py probe (full output)

```
$ python3 harness/lanes/proto/classes.py probe /srv/det/capir-1/scan /srv/det/capir-1/scan.json
account_proof account_access_events mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof account_email_reservations mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof account_reconciliation_requests mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof accounts mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof apple_login_challenges mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof auth_identities mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof consumed_auth_assertions mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof credential_change_attempts mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof google_consumed_assertions mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof google_login_challenges mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof harness_source_generations mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof lab_test_workspaces mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof password_credentials mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof pending_password_registrations mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof persistent_session_credentials mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof retired_login_aliases mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof sessions mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof subjects mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
account_proof users mixed cuts: F8:noise F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci account_email_reservations mixed cuts: F9:noise F10:noise F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci accounts mixed cuts: F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci audit_events_sequence_seq leftover cuts: F5:leftover F6:leftover F7:leftover F8:leftover F9:leftover F10:leftover F11:leftover F12:leftover F13:leftover F14:leftover F15:leftover F16:leftover F17:leftover F18:leftover F19:leftover F20:leftover F21:leftover F22:leftover F23:leftover F24:leftover F25:leftover F26:leftover F27:leftover F28:leftover F29:leftover F30:leftover F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
capir_test_ci capir_auth_codes mixed cuts: F10:noise F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci capir_auth_grants mixed cuts: F10:noise F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci capir_auth_refresh_tokens mixed cuts: F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci capir_test_provisioners mixed cuts: F3:noise F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci capir_test_runs mixed cuts: F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci capir_user_test_entitlements mixed cuts: F10:noise F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci harness_source_generations mixed cuts: F9:noise F10:noise F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci lab_test_workspace_entries mixed cuts: F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci lab_test_workspaces mixed cuts: F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci password_credentials mixed cuts: F9:noise F10:noise F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci pg_class leftover cuts: F5:leftover F6:leftover F7:leftover F8:leftover F9:leftover F10:leftover F11:leftover F12:leftover F13:leftover F14:leftover F15:leftover F16:leftover F17:leftover F18:leftover F19:leftover F20:leftover F21:leftover F22:leftover F23:leftover F24:leftover F25:leftover F26:leftover F27:leftover F28:leftover F29:leftover F30:leftover F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
capir_test_ci sessions mixed cuts: F9:noise F10:noise F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capir_test_ci users mixed cuts: F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
capri_persistent_test_ci audit_events_sequence_seq leftover cuts: F12:leftover F13:leftover F14:leftover F15:leftover F16:leftover F17:leftover F18:leftover F19:leftover F20:leftover F21:leftover F22:leftover F23:leftover F24:leftover F25:leftover F26:leftover F27:leftover F28:leftover F29:leftover F30:leftover F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
capri_persistent_test_ci pg_class leftover cuts: F11:leftover
lab_regression_ci account_email_reservations mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci accounts mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_session_chat_sources mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_session_chat_tasks mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_session_list_snapshot_items mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_session_list_snapshots mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_session_operations mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_session_retracted_tasks mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_sessions mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci agent_user_preferences mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci assignments mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci audit_events mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci audit_events_sequence_seq leftover cuts: F2:leftover F3:leftover F4:leftover F5:leftover F6:leftover F7:leftover F8:leftover F9:leftover F10:leftover F11:leftover F12:leftover F13:leftover F14:leftover F15:leftover F16:leftover F17:leftover F18:leftover F19:leftover F20:leftover F21:leftover F22:leftover F23:leftover F24:leftover F25:leftover F26:leftover F27:leftover F28:leftover F29:leftover F30:leftover F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
lab_regression_ci capir_auth_codes mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci capir_auth_grants mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci capir_auth_refresh_tokens mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci capir_test_provisioners mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci capir_test_runs mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci capir_user_test_entitlements mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci captures mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci chat_media_assets mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci contact_archive_operations mixed cuts: F16:noise F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci contact_profile_observations mixed cuts: F16:noise F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci contact_task_images mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci context_manifest_blocks mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci context_manifest_evidence mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci context_manifests mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci conversation_message_images mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci conversation_queue_entries mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci conversation_queue_state mixed cuts: F36:noise F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci deletion_lineage mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci deletion_requests mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci evidence_fragment_reviews mixed cuts: F16:noise F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci evidence_fragments mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci feedback_execution_snapshots mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci harness_session_entries mixed cuts: F12:noise F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci harness_session_entries_ordinal_seq leftover cuts: F13:leftover F14:leftover F15:leftover F16:leftover F17:leftover F18:leftover F19:leftover F20:leftover F21:leftover F22:leftover F23:leftover F24:leftover F25:leftover F26:leftover F27:leftover F28:leftover F29:leftover F30:leftover F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
lab_regression_ci harness_sessions mixed cuts: F12:noise F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci harness_source_generations mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci idempotency_records mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci identity_handle_lifecycle_events mixed cuts: F16:noise F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci identity_handles mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci knowledge_blocks mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci knowledge_dependencies mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci knowledge_snapshots mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci lab_test_workspace_entries mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci lab_test_workspace_media_writes mixed cuts: F27:noise F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci lab_test_workspaces mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci legacy_chat_executions mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci mcp_connections mixed cuts: F36:noise F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci mcp_continuation_outbox mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci mcp_interaction_requests mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci mcp_oauth_cleanup mixed cuts: F36:noise F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci mcp_oauth_connect_requests mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci mcp_tool_calls mixed cuts: F36:noise F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_commit_items mixed cuts: F7:noise F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_commits mixed cuts: F7:noise F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_item_evidence mixed cuts: F7:noise F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_items mixed cuts: F7:noise F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_projection_jobs mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_proposal_dismissals mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_proposal_items mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_proposal_rebases mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_proposals mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_receipts mixed cuts: F7:noise F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_review_credentials mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_review_drafts mixed cuts: F7:noise F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_review_scopes mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci memory_source_revocations mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci password_credentials mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci persistent_session_credentials mixed cuts: F12:noise F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci person_source_sync_grants mixed cuts: F14:noise F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci person_source_sync_operations mixed cuts: F14:noise F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci person_source_sync_runs mixed cuts: F14:noise F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci pg_class needs-count cuts: F6:leftover F7:leftover F8:leftover F9:leftover F10:leftover F11:leftover F12:leftover F13:leftover F14:needs-count F15:needs-count F16:needs-count F17:needs-count F18:needs-count F19:needs-count F20:needs-count F21:needs-count F22:needs-count F23:needs-count F24:needs-count F25:needs-count F26:needs-count F27:needs-count F28:needs-count F29:needs-count F30:needs-count F31:needs-count F32:needs-count F33:needs-count F34:needs-count F35:needs-count F36:needs-count F37:needs-count F38:needs-count F39:needs-count F40:needs-count
lab_regression_ci product_run_spans mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci product_runs mixed cuts: F2:noise F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci pursuit_role_evidence mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci pursuit_roles mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci pursuits mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci research_retrieval_jobs mixed cuts: F14:noise F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci research_snapshots mixed cuts: F14:noise F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci research_tasks mixed cuts: F14:noise F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci screenshot_contact_tasks mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci sessions mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci source_authorization_compilation_jobs mixed cuts: F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci source_authorization_decisions mixed cuts: F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci source_natural_epoch_transitions mixed cuts: F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci source_resources mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci source_retention_derivative_lineage mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci source_retention_events mixed cuts: F13:noise F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci source_retention_receipts mixed cuts: F9:noise F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci subjects mixed cuts: F7:noise F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
lab_regression_ci users mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get298_ci audit_events_sequence_seq leftover cuts: F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci account_access_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci account_email_reservations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci account_reconciliation_requests leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci accounts mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci action_approvals leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci action_proposals leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_artifact_evidence leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_artifacts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_clarification_requests leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_decision_bundles leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_decision_items leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_delivery_outbox leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_delivery_outbox_stream_cursor_seq leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_no_actions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_run_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_run_evidence leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_run_outputs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_runs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_session_chat_sources leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_session_chat_tasks leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_session_list_snapshot_items leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_session_list_snapshots leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_session_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_session_retracted_tasks leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_sessions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_task_checkpoints leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_task_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_task_runs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_tasks leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_tool_calls leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci agent_user_preferences leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci analysis_proposals leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci apple_login_challenges leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci assignments leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci audit_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci audit_events_sequence_seq leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci auth_identities leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capability_grants leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capir_auth_codes leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capir_auth_grants leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capir_auth_refresh_tokens leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capir_test_handoffs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capir_test_provisioners leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capir_test_runs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capir_user_test_entitlements leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci capture_activity_registrations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci captures leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci chat_media_assets leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci confirmed_states leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci consumed_auth_assertions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci contact_archive_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci contact_profile_observations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci contact_task_images leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci context_manifest_blocks leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci context_manifest_evidence leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci context_manifest_media leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci context_manifests leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci conversation_message_images leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci conversation_queue_entries leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci conversation_queue_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci conversation_queue_state leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci credential_change_attempts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci deletion_lineage leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci deletion_requests leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci desktop_browser_login_attempts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci desktop_persistent_session_credentials leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci effect_attempts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci effect_observations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci effect_reversal_approvals leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci effect_reversal_attempts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci effect_reversal_observations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci effect_reversal_outcomes leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci eval_annotations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci evidence_fragment_reviews leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci evidence_fragments leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci evidence_items leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci fact_decisions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci feedback_execution_snapshots leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci get451_literal_upgrade_updates mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci google_consumed_assertions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci google_login_challenges leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci harness_run_artifacts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci harness_session_entries leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci harness_session_entries_ordinal_seq leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci harness_sessions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci harness_source_generations mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci idempotency_records leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci identity_correction_decisions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci identity_handle_freshness_policies mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci identity_handle_lifecycle_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci identity_handles leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci identity_resolution_candidates leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci identity_resolution_cases leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci identity_resolution_decisions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci knowledge_blocks leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci knowledge_dependencies leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci knowledge_snapshots leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_ci_verifications leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_comparisons leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_eval_cases leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_experiment_attempts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_experiment_jobs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_experiments leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_feature_overrides leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_model_call_budgets leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_reality_receipts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_regressions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_runs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_sessions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_task_trials leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_test_workspace_entries leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_test_workspace_media_writes leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_test_workspace_table_manifest leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_test_workspaces leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci lab_trial_observations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci legacy_chat_executions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_client_grants leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_connections leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_continuation_outbox leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_interaction_requests leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_oauth_cleanup leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_oauth_cleanup_effects leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_oauth_connect_requests leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_tool_calls leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci mcp_tool_result_images leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci meeting_draft_list_snapshot_items leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci meeting_draft_list_snapshots leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci meeting_draft_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci meeting_drafts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_commit_items leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_commits leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_item_evidence mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci memory_items mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci memory_projection_jobs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_proposal_dismissals leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_proposal_items mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci memory_proposal_rebases leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_proposals mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci memory_receipts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_review_credentials leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_review_drafts mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci memory_review_scopes leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci memory_source_revocations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci organizations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci outcomes leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci password_credentials leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pending_password_registrations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci persistent_session_credentials leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci person_merge_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci person_profiles leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci person_source_sync_grants leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci person_source_sync_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci person_source_sync_runs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pg_attrdef mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_attribute mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_class needs-count cuts: F29:needs-count F30:needs-count F31:needs-count F32:needs-count F33:needs-count F34:needs-count F35:needs-count F36:needs-count F37:needs-count F38:needs-count F39:needs-count F40:needs-count
talent_signal_get451_literal_ci pg_constraint mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_depend mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_index mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_proc mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_sequence mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_trigger mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci pg_type mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci product_feedback leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci product_feedback_observations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci product_feedback_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci product_run_feedback_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci product_run_spans leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci product_runs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci proposed_assertions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_actions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_criteria leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_gap_evidence leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_gaps leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_proposal_item_evidence leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_proposal_items leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_proposals leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_receipts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_role_evidence leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuit_roles leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci pursuits leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci research_retrieval_jobs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci research_snapshots leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci research_tasks leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci retired_login_aliases leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci reviewed_person_public_profiles leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci schema_migrations mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
talent_signal_get451_literal_ci screenshot_contact_tasks leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci sessions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci simulated_destinations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci source_authorization_compilation_jobs leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci source_authorization_decisions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci source_natural_epoch_transitions leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci source_resources leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci source_retention_derivative_lineage leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci source_retention_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci source_retention_receipts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci subjects leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci telemetry_artifacts leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci telemetry_events leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci telemetry_spans leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci telemetry_traces leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci time_activity_snapshot_items leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci time_activity_snapshots leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci time_schedule_operations leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci time_schedules leftover cuts: F31:leftover F32:leftover F33:leftover F34:leftover F35:leftover F36:leftover F37:leftover F38:leftover F39:leftover F40:leftover
talent_signal_get451_literal_ci users mixed cuts: F29:noise F30:noise F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed
ub_fp_only with noise removed: provable cuts 0, S 1, longest 789.1 s
ub_fp_only with leftover or mixed removed: provable cuts 3, S 2, longest 455.0 s
```

The run is /srv/det/capir-1, local to this container.

## O1 check

The coordinator's check (01:55) follows M0's O1 finding (REPORT-M0.md "O1 unlogged", m0-lanes 3b91e86b7): fp2.sh hashes only permanent relations.

**Unlogged ('u'): no, MEASURED.** At every saved reset hold of capir, no job database holds a relation with relpersistence 'u'.

**Temp ('t'): not measured.** fp2.sh's `unlogged=<n>` counts `relpersistence='u'` only (fp2.sh:31), and CAPDUMP dumps only permanent user relations. So the saved data cannot show a temp relation. A search of the app's own source finds no `CREATE TEMP`/`TEMPORARY`/`UNLOGGED TABLE` or `ON COMMIT`. That search is static, not measured: it covers .ts, .sql, .mjs and .js files outside node_modules and dist, in /home/runner/capir.

Since there is no unlogged relation at any hold, there is no held boundary or provable cut to list for O1 'u'.

**Files read:** every `rfp-*.items` and `prefp.items` under the rec directories of the saved runs: /srv/scan-c/capir (the scan of record), /srv/tri/capir-probe-1, /srv/tri/capir-r1 (triangle engine-1..3), /srv/tri/capir-p84 (probe on 84942cf), /srv/tri/e5/cc-lane\* and lcr-lane\* (the E5 lane runs), /srv/det/capir-1 (determinism probe). That is 255 items files, 2016 `unlogged=` lines, every one `unlogged=0`. The read was with `nice -n 19`, during a gap of the unitae run.

## Determinism counterfactuals

The coordinator's computation (02:52) uses only the saved determinism run, /srv/det/capir-1, and ran under `nice -n 19`.
- **Method:** classes.py's own probe_mode and combine, imported unchanged, with the item names unquoted (as outcome_unquoted.py).
- **Rule:** classes.outcome's own. A cut that fails on the fingerprint only, by classes.py's `fp_only`, becomes provable when every differing item it names is in the removed classes. S comes from scan.largest.
- **Status:** MEASURED from the saved run; the counterfactuals themselves are bounds under ub_fp_only.
- **Script:** counterfactuals.py, verbatim in REPORT-SCAN-unitae.md.

```
$ python3 counterfactuals.py /srv/det/capir-1/scan /srv/det/capir-1/scan.json <b3439cb proto>
as run: provable cuts 0, S 1, longest 789.1 s; fingerprint-only cuts 35, with service bytes 5
1 leftover removed only (a' alone)                   provable cuts 0, S 1, longest 789.1 s
2 leftover and mixed removed (a' + freeze on mixed)  provable cuts 3, S 2, longest 455.0 s
3 noise and mixed removed (a freeze alone)           provable cuts 0, S 1, longest 789.1 s
4 everything removed                                 provable cuts 3, S 2, longest 455.0 s
```

**For capir, a' alone (1) changes nothing: S 1, 0 provable cuts.** The gain to S 2 (3 provable cuts) needs the mixed items too: (2), or (4).
- A freeze alone (3) also changes nothing.
- So the S 2 that the earlier outcome credited to "leftover or mixed" needs a' **and** a noise freeze on the mixed items.
- Even with everything removed, S stays at 2. The other 32 fingerprint-only cuts still name an item that is in none of the four removed sets, and 5 cuts also fail on the service bytes.

## Noise sources

The coordinator's read (02:54) asks where the noise in the mixed items comes from. It uses saved data only, under `nice -n 19`.
- **Rows:** the CAPDUMP rows of /srv/det/capir-1 at F1, F2, F4 and F6, serial A (rec/1) against serial B (rec/2).
- **Column names and defaults:** from the job-start catalog, read on a throwaway server started from a copy of the engine's own pgcopy (/srv/cp/pg; catpg.sh, verbatim in REPORT-SCAN-unitae.md "Noise sources"). That server was stopped afterwards. The engine's copy was not touched.
- **Which column differs:** a column counts as differing when the multiset of its values differs A against B, so row order does not matter.
- **Parser check:** every parsed row had the table's column count (6850 rows checked, 0 mismatches).

**Result, MEASURED: 32 mixed relations, 288 differing columns.**

| source | columns | how told | 3 examples (A / B) |
|---|---|---|---|
| **app**, a random id or a value derived from one | 163 | no default or trigger; the value is UUID-shaped. 62 of the test files call `randomUUID()` | lab_regression_ci.accounts.id (0259a3a7-… / 070acf0b-…); account_email_reservations.user_id; account_email_reservations.normalized_email (`memory-content-<uuid>@example.invalid`) |
| **app**, other values from random input (hashes, names, tokens) | 33 | no default or trigger | agent_session_operations.request_hash; capir_auth_codes.code_hash; capir_auth_codes.state_hash |
| **app**, a JS Date (millisecond precision) | 11 | no default; values in ms | agent_sessions.created_at (…00:30:33.418+00); agent_sessions.expires_at; capir_auth_codes.expires_at |
| **db**, a Postgres clock in the app's own SQL (microsecond precision, no default) | 29 | INFERRED from the µs precision: a JS Date has ms. The query's `now()` itself was not checked | capir_auth_codes.consumed_at (…00:31:04.384888+00); capir_auth_grants.last_verified_at; capir_auth_grants.absolute_expires_at |
| **db**, column default `now()` | 40 | pg_attrdef | account_email_reservations.created_at; accounts.created_at; agent_sessions.updated_at |
| **db**, column default `clock_timestamp()` | 8 | pg_attrdef | (8 columns) |
| **db**, default `now() + '7 days'` | 1 | pg_attrdef | (1 column) |
| **db**, a trigger on the table assigns it | 3 | `NEW.<col>` in the trigger's function | agent_sessions.payload, .input, .output. Whether that trigger uses a clock or a random value was not checked |
| unknown | 0 | | |

**Count per source (capir):**
- app: 207 columns, 163 of them random ids;
- db: 81 columns, 29 of them inferred.

Every mixed relation's noise comes from both sides at once: app-made random ids and JS times, and Postgres clocks (defaults, and `now()` in queries). No noise-class relation differed in the dumped holds.

**So for capir, a noise freeze would need both:**
- Node: seeded random and the virtual clock, for `randomUUID()` and `new Date()`;
- Postgres: `now()`, `clock_timestamp()` and the app's own SQL clocks.

## CR1 column read-set

The coordinator's CR1 order (04:20 UTC), for capir. Since RL2 dropped the column-level read-set as a method, this is for the record.
- **Question:** how many of capir's clock noise columns (determinism review P2: 81 DB, 11 JS Date) does a later file in the same run read?
- **The run:** /srv/cr1/capir-1, from 07:27:39Z to 08:36:24Z UTC.
  - Command: `SERIAL2=1 CAPDUMP="F1 F2 F4 F6" APP=capir bash scan_app.sh 1/1 /srv/cr1/capir-1`.
  - Engine: the same scratch copy of b3439cb as unitae's CR1 run, with the same single change (run_lane_m.sh line 81: every lane-side Postgres logs every statement with `%m_[%p]_`; see REPORT-SCAN-unitae.md, "CR1 column read-set").
  - Scan wall: 3195169 ms, measured on this run.
- **Method, statement mapping and READ test:** as for unitae; the scripts are verbatim in REPORT-SCAN-unitae.md. The column set comes from /srv/det/capir-1.noise.json:
  - the 52 `src=db` columns;
  - plus app timestamp columns, split by precision: 29 with µs values, a Postgres clock in the app's SQL (INFERRED); 11 with ms values, JS Date.
  - So 81 DB and 11 JS, as in P2.
- **Two databases:** the log prefix has no database name, so a table name counts in both capir_test_ci and lab_regression_ci (in doubt, READ).
- **Statements** (serial A, rec/1/pg.log, 108382009 bytes): 126035 statements, 125674 mapped to a file (of 41), 61 before the first file, 300 inside holds (engine).

**Result, MEASURED on /srv/cr1/capir-1: 92 of 92 READ (81 DB, 11 JS Date), 0 NEVER READ.**
- **Readers by kind:** 89 columns are named by a statement, 2 are read through the trigger on account_email_reservations, and 1 through the function `product_run_source_available`.
- **First cut where A and B differ (dumped holds F1, F2, F4, F6):** F1 for 47 columns, F2 for 30, F4 for 12, F6 for 2. lab_regression_ci.mcp_interaction_requests.resolved_at does not differ at any dumped hold, so its cut is P2's (F6).
- files from the cut to the first reader (0 = the cut file after its reset hold): {0: 32, 1: 8, 2: 18, 3: 10, 4: 1, 6: 2, 7: 6, 8: 1, 11: 5, 14: 2, 25: 1, 26: 4, 27: 2}
- readers per column: min 1, median 12, max 37; last reader from F28 to F38
- **Coarser than unitae's:** capir's SQL is hand-written with unqualified columns across joins and CTEs. The READ test counts a statement that names the table and a column of that name anywhere, even when the name belongs to another table of the statement (in doubt, READ).
- **Even so, the reads are direct:**
  - 7484 logged statements use `SELECT *` and 1160 use `RETURNING *`, for example `SELECT * FROM memory_review_scopes WHERE account_id = $1 AND …` and `SELECT * FROM password_credentials WHERE account_id=$1 AND user_id=$2 FOR UPDATE`;
  - the session lookup `SELECT sessions.id AS session_id, … AND sessions.revoked_at IS NULL AND sessions.expires_at > now()` names its clock columns directly.

**ORM default:** capir's backend has no ORM. It uses `pg` (^8.23.1) with hand-written SQL, so nothing selects every column by default. Its own SQL does it often: `SELECT *` in 7484 statements and `RETURNING *` in 1160, on this run's serial A.

<details><summary>Per column (first dumped cut where A and B differ; first reading file from that cut; the scan's first cut naming the relation, and the first reader from there)</summary>

| app | table.column | first cut A≠B (dumped) | first reading file | the statement, shortened | first cut in the scan | first reader from that cut |
|---|---|---|---|---|---|---|
| capir | accounts.created_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current … Z"') AS accepted_deadline FROM sessions JOIN accounts ON accounts.id=sessions.account_id AND accou` | F1 | READ F3 |
| capir | capir_test_provisioners.created_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current … AND r.principal_id=e.owner_principal_id JOIN capir_test_provisioners p ON p.id=r.principal_id WHERE w.target_acco` | F1 | READ F3 |
| capir | capir_test_runs.created_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current … ce_id=w.id AND e.session_id=sessions.id JOIN capir_test_runs r ON r.workspace_id=w.id AND r.principal_id=` | F1 | READ F3 |
| capir | lab_test_workspace_entries.created_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current …  valid_until FROM lab_test_workspaces w JOIN lab_test_workspace_entries e ON e.workspace_id=w.id AND e.session_id=se` | F1 | READ F3 |
| capir | lab_test_workspace_entries.expires_at | F4 | F4 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … AND sessions.revoked_at IS NULL AND sessions.expires_at > now() AND users.status = 'active' AND acco` | F1 | READ F1 (after its reset hold) |
| capir | lab_test_workspace_entries.revoked_at | F4 | F4 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … ious_token_expires_at > now())) AND sessions.revoked_at IS NULL AND sessions.expires_at > now() AND ` | F1 | READ F1 (after its reset hold) |
| capir | lab_test_workspaces.created_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current … infinity'::timestamptz)) AS valid_until FROM lab_test_workspaces w JOIN lab_test_workspace_entries e ON e.wor` | F1 | READ F3 |
| capir | lab_test_workspaces.deleted_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current … e.processing_state <> 'deleted' AND resource.deleted_at IS NULL )) AND (i.evidence_fragment_id IS NU` | F1 | READ F3 |
| capir | lab_test_workspaces.expires_at | F4 | F4 (after its reset hold) | through a trigger on account_email_reservations (reads it): `INSERT INTO account_email_reservations(normalized_email,state,account_id,user_id) VALUES($1,'owned',$2,$3)` | F1 | READ F1 (after its reset hold) |
| capir | lab_test_workspaces.stopped_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current … infinity'::timestamptz)) AS valid_until FROM lab_test_workspaces w JOIN lab_test_workspace_entries e ON e.wor` | F1 | READ F3 |
| capir | users.created_at | F4 | F5 | names it (or *): `WITH transaction_boundary AS MATERIALIZED (SELECT pg_current … ount_id AND accounts.retired_at IS NULL JOIN users ON users.account_id=sessions.account_id AND ` | F1 | READ F3 |
| capir | account_email_reservations.created_at | F1 | F28 | names it (or *): `-- Normalized-email ownership, verified password signup, ste … ger NOT NULL DEFAULT 1 CHECK (revision > 0), created_at timestamptz NOT NULL DEFAULT now(), updated_` | F1 | READ F28 |
| capir | account_email_reservations.updated_at | F1 | F7 | names it (or *): `SELECT revision, updated_at, verification_source, verified_at FROM account_email_reservations WHERE normalized_email = $1` | F1 | READ F7 |
| capir | accounts.created_at | F1 | F3 | names it (or *): `SELECT * FROM accounts WHERE id=$1 FOR SHARE` | F1 | READ F3 |
| capir | agent_session_chat_tasks.created_at | F2 | F9 | names it (or *): `WITH history_deadlines AS MATERIALIZED (SELECT (SELECT min(e … xpires_at) FROM agent_session_chat_tasks WHERE account_id=$2 AND actor_user_id=$3 AND` | F2 | READ F9 |
| capir | agent_session_chat_tasks.expires_at | F2 | F2 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … esAt'>=e.source_snapshot->>'expiresAt' AND s.expires_at>clock_timestamp() AND to_char(s.expires_at A` | F2 | READ F2 (after its reset hold) |
| capir | agent_session_operations.created_at | F1 | F9 | names it (or *): `SELECT * FROM agent_session_operations WHERE session_id=$1` | F1 | READ F9 |
| capir | agent_session_retracted_tasks.retracted_at | F2 | F28 | names it (or *): `-- Sessions retain conversation display and recovery identit … ERENCES accounts(id), task_id text NOT NULL, retracted_at timestamptz NOT NULL DEFAULT now(), PRIMARY ` | F2 | READ F28 |
| capir | agent_sessions.created_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT * FROM agent_sessions WHERE account_id=$1 AND id=$2` | F1 | READ F1 (after its reset hold) |
| capir | agent_sessions.deleted_at | F2 | F2 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … _id::text=e.source_snapshot->>'userId' AND s.deleted_at IS NULL AND e.source_snapshot->>'expiresAt'=` | F1 | READ F1 (after its reset hold) |
| capir | agent_sessions.expires_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … esAt'>=e.source_snapshot->>'expiresAt' AND s.expires_at>clock_timestamp() AND to_char(s.expires_at A` | F1 | READ F1 (after its reset hold) |
| capir | agent_sessions.payload | F1 | F1 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … essionExpiresAt' AND md5(jsonb_build_array(s.payload->'turns',s.payload->'personID',s.payload->'r` | F1 | READ F1 (after its reset hold) |
| capir | agent_sessions.updated_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT * FROM agent_sessions WHERE account_id=$1 AND id=$2` | F1 | READ F1 (after its reset hold) |
| capir | audit_events.occurred_at | F1 | F26 | names it (or *): `SELECT media.account_id,media.id,media.subject_id, media.obj … ta @> '{"submitted":false}'::jsonb AND event.occurred_at=media.deleted_at) AS trusted_intent, (SELECT` | F1 | READ F26 |
| capir | capir_auth_codes.consumed_at | F1 | F8 | names it (or *): `SELECT count(*) AS count FROM capir_auth_codes WHERE browser … _session_id = $1 AND consumed_at IS NULL AND expires_at > now()` | F1 | READ F8 |
| capir | capir_auth_codes.created_at | F1 | F28 | names it (or *): `-- GET-139 browser-owned CLI authorization (`capir-auth.v2`) … f0-9]{64}$'), access_expires_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(), last_ver` | F1 | READ F28 |
| capir | capir_auth_codes.expires_at | F1 | F8 | names it (or *): `SELECT count(*) AS count FROM capir_auth_codes WHERE browser … _session_id = $1 AND consumed_at IS NULL AND expires_at > now()` | F1 | READ F8 |
| capir | capir_auth_grants.absolute_expires_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … ion_id=parent.id AND g.state='active' AND (g.absolute_expires_at IS NULL OR g.absolute_expires_at>clock_times` | F1 | READ F1 (after its reset hold) |
| capir | capir_auth_grants.access_expires_at | F1 | F3 | names it (or *): `SELECT mcp_client_grants.* FROM mcp_client_grants JOIN users … t>clock_timestamp() OR EXISTS (SELECT 1 FROM capir_auth_grants pg WHERE pg.backing_session_id=parent.id AND` | F1 | READ F3 |
| capir | capir_auth_grants.created_at | F1 | F3 | names it (or *): `SELECT mcp_client_grants.* FROM mcp_client_grants JOIN users … t>clock_timestamp() OR EXISTS (SELECT 1 FROM capir_auth_grants pg WHERE pg.backing_session_id=parent.id AND` | F1 | READ F3 |
| capir | capir_auth_grants.last_verified_at | F1 | F3 | names it (or *): `SELECT mcp_client_grants.* FROM mcp_client_grants JOIN users … t>clock_timestamp() OR EXISTS (SELECT 1 FROM capir_auth_grants pg WHERE pg.backing_session_id=parent.id AND` | F1 | READ F3 |
| capir | capir_auth_refresh_tokens.absolute_expires_at | F1 | F8 | names it (or *): `SELECT g.id, g.account_id, a.slug AS account_slug, g.user_id … g.state, g.created_at, g.last_verified_at, g.absolute_expires_at, g.access_expires_at, g.backing_session_id, ` | F1 | READ F8 |
| capir | capir_auth_refresh_tokens.created_at | F1 | F8 | names it (or *): `SELECT g.id, g.account_id, a.slug AS account_slug, g.user_id … igin, g.backend_origin, g.scopes, g.state, g.created_at, g.last_verified_at, g.absolute_expires_at, ` | F1 | READ F8 |
| capir | capir_auth_refresh_tokens.expires_at | F1 | F8 | names it (or *): `SELECT g.id, g.account_id, a.slug AS account_slug, g.user_id … AND (g.protocol_version='capir-auth.v3' OR s.expires_at > clock_timestamp())) AS backing_live, (u.st` | F1 | READ F8 |
| capir | capir_test_provisioners.created_at | F1 | F3 | names it (or *): `SELECT r.id, r.request_id, r.principal_id, r.principal_gener …  r.counts, r.web_origin, r.backend_origin, r.created_at, w.state AS workspace_state, w.expires_at AS` | F1 | READ F3 |
| capir | capir_test_runs.created_at | F1 | F3 | names it (or *): `SELECT r.id, r.request_id, r.principal_id, r.principal_gener …  r.counts, r.web_origin, r.backend_origin, r.created_at, w.state AS workspace_state, w.expires_at AS` | F1 | READ F3 |
| capir | capir_user_test_entitlements.created_at | F1 | F3 | names it (or *): `SELECT mcp_client_grants.* FROM mcp_client_grants JOIN users … STS ( SELECT 1 FROM capir_auth_grants g JOIN capir_user_test_entitlements t ON t.account_id=g.account_id AND t.user_id` | F1 | READ F3 |
| capir | conversation_queue_entries.created_at | F2 | F4 | names it (or *): `SELECT EXISTS (SELECT 1 FROM conversation_queue_entries WHER … T 1 FROM conversation_queue_operations WHERE created_at < now()-interval '30 days' AND ($1::uuid IS ` | F2 | READ F4 |
| capir | conversation_queue_entries.expires_at | F2 | F2 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … esAt'>=e.source_snapshot->>'expiresAt' AND s.expires_at>clock_timestamp() AND to_char(s.expires_at A` | F2 | READ F2 (after its reset hold) |
| capir | conversation_queue_entries.updated_at | F2 | F13 | names it (or *): `SELECT * FROM conversation_queue_entries WHERE account_id=$1 AND session_id=$2 AND message_id=$3` | F2 | READ F13 |
| capir | idempotency_records.completed_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT e.*,to_char(execution_deadline AT TIME ZONE 'UTC','YY … ine_exact FROM legacy_chat_executions e JOIN idempotency_records p ON p.account_id=e.account_id AND p.id=e.id` | F1 | READ F1 (after its reset hold) |
| capir | idempotency_records.created_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT e.*,to_char(execution_deadline AT TIME ZONE 'UTC','YY … ine_exact FROM legacy_chat_executions e JOIN idempotency_records p ON p.account_id=e.account_id AND p.id=e.id` | F1 | READ F1 (after its reset hold) |
| capir | lab_test_workspace_entries.created_at | F1 | F3 | names it (or *): `SELECT mcp_client_grants.* FROM mcp_client_grants JOIN users … S ( SELECT 1 FROM lab_test_workspaces w JOIN lab_test_workspace_entries e ON e.workspace_id=w.id AND e.session_id=se` | F1 | READ F3 |
| capir | lab_test_workspace_entries.expires_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … AND sessions.revoked_at IS NULL AND sessions.expires_at > now() AND users.status = 'active' AND acco` | F1 | READ F1 (after its reset hold) |
| capir | lab_test_workspace_entries.revoked_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … ious_token_expires_at > now())) AND sessions.revoked_at IS NULL AND sessions.expires_at > now() AND ` | F1 | READ F1 (after its reset hold) |
| capir | lab_test_workspaces.created_at | F1 | F3 | names it (or *): `SELECT r.id, r.request_id, r.principal_id, r.principal_gener …  r.counts, r.web_origin, r.backend_origin, r.created_at, w.state AS workspace_state, w.expires_at AS` | F1 | READ F3 |
| capir | lab_test_workspaces.deleted_at | F1 | F3 | names it (or *): `SELECT * FROM lab_test_workspaces WHERE id=$1` | F1 | READ F3 |
| capir | lab_test_workspaces.empty_verified_at | F1 | F3 | names it (or *): `SELECT * FROM lab_test_workspaces WHERE id=$1` | F1 | READ F3 |
| capir | lab_test_workspaces.expires_at | F1 | F1 (after its reset hold) | through a trigger on account_email_reservations (reads it): `INSERT INTO account_email_reservations(normalized_email,state,account_id,user_id) VALUES($1,'owned',$2,$3)` | F1 | READ F1 (after its reset hold) |
| capir | lab_test_workspaces.stopped_at | F1 | F3 | names it (or *): `SELECT * FROM lab_test_workspaces WHERE id=$1` | F1 | READ F3 |
| capir | legacy_chat_executions.completed_at | F2 | F2 (after its reset hold) | names it (or *): `INSERT INTO legacy_chat_executions( account_id,idempotency_id,task_id,attempt_id,state,owner_instance,owner_generation,owner_nonce, original_proof,sou` | F2 | READ F2 (after its reset hold) |
| capir | legacy_chat_executions.content_retired_at | F2 | F2 (after its reset hold) | names it (or *): `INSERT INTO legacy_chat_executions( account_id,idempotency_id,task_id,attempt_id,state,owner_instance,owner_generation,owner_nonce, original_proof,sou` | F2 | READ F2 (after its reset hold) |
| capir | legacy_chat_executions.created_at | F2 | F2 (after its reset hold) | names it (or *): `INSERT INTO legacy_chat_executions( account_id,idempotency_id,task_id,attempt_id,state,owner_instance,owner_generation,owner_nonce, original_proof,sou` | F2 | READ F2 (after its reset hold) |
| capir | legacy_chat_executions.dispatch_started_at | F2 | F2 (after its reset hold) | names it (or *): `INSERT INTO legacy_chat_executions( account_id,idempotency_id,task_id,attempt_id,state,owner_instance,owner_generation,owner_nonce, original_proof,sou` | F2 | READ F2 (after its reset hold) |
| capir | legacy_chat_executions.execution_deadline | F2 | F2 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … ed','dispatch_started','result_ready') AND ( execution_deadline<=clock_timestamp() OR (state<>'result_ready'` | F2 | READ F2 (after its reset hold) |
| capir | legacy_chat_executions.lease_until | F2 | F2 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … ck_timestamp() OR (state<>'result_ready' AND lease_until<=clock_timestamp()) OR (source_snapshot->>'v` | F2 | READ F2 (after its reset hold) |
| capir | legacy_chat_executions.updated_at | F2 | F2 (after its reset hold) | names it (or *): `INSERT INTO legacy_chat_executions( account_id,idempotency_id,task_id,attempt_id,state,owner_instance,owner_generation,owner_nonce, original_proof,sou` | F2 | READ F2 (after its reset hold) |
| capir | mcp_continuation_outbox.created_at | F2 | F16 | names it (or *): `SELECT account_id, created_by_user_id, call_id, session_id,  … tate = 'pending' AND attempts < 100 ORDER BY created_at LIMIT 20` | F2 | READ F16 |
| capir | mcp_continuation_outbox.updated_at | F2 | F28 | names it (or *): `-- Durable continuation outbox for user-owned MCP human inte … clock_timestamp(), delivered_at timestamptz, updated_at timestamptz NOT NULL DEFAULT clock_timestamp` | F2 | READ F28 |
| capir | mcp_interaction_requests.created_at | F2 | F16 | names it (or *): `SELECT account_id, id, created_by_user_id, call_id, kind, st … _user_id, resolved_at, expires_at, revision, created_at, updated_at FROM mcp_interaction_requests r ` | F2 | READ F16 |
| capir | mcp_interaction_requests.expires_at | F2 | F2 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … esAt'>=e.source_snapshot->>'expiresAt' AND s.expires_at>clock_timestamp() AND to_char(s.expires_at A` | F2 | READ F2 (after its reset hold) |
| capir | mcp_interaction_requests.resolved_at | F6 | F6 (after its reset hold) | names it (or *): `UPDATE mcp_interaction_requests SET state = 'expired', resolved_at = coalesce(resolved_at, clock_timestamp()), resolution_display = 'session_ended', r` | F2 | READ F4 |
| capir | mcp_interaction_requests.updated_at | F2 | F4 | names it (or *): `WITH account_fence AS MATERIALIZED ( SELECT id FROM accounts … point_sha256=NULL,checkpoint_expires_at=NULL,updated_at=clock_timestamp() FROM executions x WHERE e.` | F2 | READ F4 |
| capir | mcp_oauth_connect_requests.created_at | F2 | F28 | names it (or *): `-- User-owned MCP human interactions and guarded tool calls. … ger NOT NULL DEFAULT 1 CHECK (revision > 0), created_at timestamptz NOT NULL DEFAULT clock_timestamp` | F2 | READ F28 |
| capir | mcp_oauth_connect_requests.expires_at | F2 | F2 (after its reset hold) | names it (or *): `SELECT account_id,idempotency_id FROM legacy_chat_executions … esAt'>=e.source_snapshot->>'expiresAt' AND s.expires_at>clock_timestamp() AND to_char(s.expires_at A` | F2 | READ F2 (after its reset hold) |
| capir | mcp_oauth_connect_requests.updated_at | F2 | F28 | names it (or *): `-- User-owned MCP human interactions and guarded tool calls. … estamptz NOT NULL DEFAULT clock_timestamp(), updated_at timestamptz NOT NULL DEFAULT clock_timestamp` | F2 | READ F28 |
| capir | memory_proposal_items.created_at | F1 | F4 | names it (or *): `SELECT * FROM memory_proposal_items WHERE account_id=$1 AND proposal_id=$2 ORDER BY id` | F1 | READ F4 |
| capir | memory_proposals.created_at | F1 | F4 | names it (or *): `SELECT * FROM memory_proposals WHERE account_id = $1 AND id = $2 ` | F1 | READ F4 |
| capir | memory_proposals.expires_at | F1 | F4 | names it (or *): `SELECT * FROM memory_proposals WHERE account_id = $1 AND id = $2 ` | F1 | READ F4 |
| capir | memory_proposals.frozen_at | F1 | F4 | names it (or *): `SELECT * FROM memory_proposals WHERE account_id = $1 AND id = $2 ` | F1 | READ F4 |
| capir | memory_proposals.updated_at | F1 | F4 | names it (or *): `SELECT * FROM memory_proposals WHERE account_id = $1 AND id = $2 ` | F1 | READ F4 |
| capir | memory_review_credentials.created_at | F1 | F5 | names it (or *): `WITH unused_authority_slots AS (SELECT $3::uuid,$4::text,$5: … credential AS MATERIALIZED ( SELECT c.* FROM memory_review_credentials c JOIN review_scope r ON r.id=c.review_scope` | F1 | READ F5 |
| capir | memory_review_credentials.expires_at | F1 | F4 | names it (or *): `SELECT id FROM memory_review_credentials WHERE account_id =  … dential_hash = $3 AND revoked_at IS NULL AND expires_at > now()` | F1 | READ F4 |
| capir | memory_review_credentials.revoked_at | F6 | F12 | names it (or *): `SELECT id FROM memory_review_credentials WHERE account_id =  … w_scope_id = $2 AND credential_hash = $3 AND revoked_at IS NULL AND expires_at > now()` | F1 | READ F4 |
| capir | memory_review_scopes.created_at | F1 | F4 | names it (or *): `SELECT * FROM memory_review_scopes WHERE account_id = $1 AND … OM $10::uuid AND expires_at > now() ORDER BY created_at DESC LIMIT 1 FOR UPDATE` | F1 | READ F4 |
| capir | memory_review_scopes.expires_at | F1 | F4 | names it (or *): `SELECT * FROM memory_review_scopes WHERE account_id = $1 AND … agment_id IS NOT DISTINCT FROM $10::uuid AND expires_at > now() ORDER BY created_at DESC LIMIT 1 FOR` | F1 | READ F4 |
| capir | memory_review_scopes.updated_at | F1 | F4 | names it (or *): `SELECT * FROM memory_review_scopes WHERE account_id = $1 AND proposal_id = $2 AND reader_user_id = $3 AND purpose = $4 AND proposal_revision = $5 AND ` | F1 | READ F4 |
| capir | memory_source_revocations.created_at | F2 | F5 | names it (or *): `WITH unused_authority_slots AS (SELECT $3::uuid,$4::text,$5: … d IS NOT NULL) AND NOT EXISTS (SELECT 1 FROM memory_source_revocations revoked WHERE revoked.account_id=capture.acc` | F2 | READ F5 |
| capir | password_credentials.created_at | F1 | F3 | names it (or *): `SELECT * FROM password_credentials WHERE account_id=$1 AND user_id=$2 FOR UPDATE` | F1 | READ F3 |
| capir | password_credentials.password_changed_at | F1 | F3 | names it (or *): `SELECT * FROM password_credentials WHERE account_id=$1 AND user_id=$2 FOR UPDATE` | F1 | READ F3 |
| capir | product_run_spans.created_at | F2 | F13 | names it (or *): `SELECT r.*,product_run_source_available(r.id) AS content_ava … >'metadata'->>'model' IS NOT NULL ORDER BY s.created_at DESC LIMIT 1) AS model FROM product_runs r W` | F2 | READ F13 |
| capir | product_runs.created_at | F2 | F13 | names it (or *): `SELECT id,status FROM product_runs WHERE session_id=$1 ORDER BY created_at` | F2 | READ F13 |
| capir | product_runs.expires_at | F2 | F2 (after its reset hold) | through function product_run_source_available (reads it): `UPDATE product_runs SET task_id=COALESCE(task_id,$3::uuid), output=CASE WHEN $6 NOT IN ('failed','deleted','expired','cancelled') AND product_run_sour` | F2 | READ F2 (after its reset hold) |
| capir | product_runs.finished_at | F2 | F2 (after its reset hold) | names it (or *): `UPDATE product_runs SET task_id=COALESCE(task_id,$3::uuid),  … D,output_hash=$5, status=$6,updated_at=now(),finished_at=CASE WHEN $6='running' THEN NULL WHEN status` | F2 | READ F2 (after its reset hold) |
| capir | product_runs.input | F2 | F13 | names it (or *): `SELECT r.*,product_run_source_available(r.id) AS content_ava …  BY s.created_at DESC LIMIT 1) AS model FROM product_runs r WHERE r.account_id=$1 AND r.user_id=$2 AND` | F2 | READ F13 |
| capir | product_runs.output | F2 | F2 (after its reset hold) | names it (or *): `SELECT id,task_id,task_kind, COALESCE((output->>'revision')::int,0) AS revision FROM product_runs WHERE ($1::uuid IS NOT NULL AND id=$1 OR $1 IS NULL ` | F2 | READ F2 (after its reset hold) |
| capir | product_runs.updated_at | F2 | F13 | names it (or *): `SELECT r.*,product_run_source_available(r.id) AS content_ava …  BY s.created_at DESC LIMIT 1) AS model FROM product_runs r WHERE r.account_id=$1 AND r.user_id=$2 AND` | F2 | READ F13 |
| capir | sessions.created_at | F1 | F3 | names it (or *): `WITH owned_sessions AS ( SELECT id,client_label,created_at,expires_at, (EXISTS (SELECT 1 FROM desktop_persistent_session_credentials d WHERE d.session` | F1 | READ F3 |
| capir | sessions.expires_at | F1 | F1 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … AND sessions.revoked_at IS NULL AND sessions.expires_at > now() AND users.status = 'active' AND acco` | F1 | READ F1 (after its reset hold) |
| capir | sessions.previous_token_expires_at | F6 | F6 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … ssions.previous_token_hash = $1 AND sessions.previous_token_expires_at > now())) AND sessions.revoked_at IS NULL AN` | F1 | READ F1 (after its reset hold) |
| capir | sessions.revoked_at | F4 | F4 (after its reset hold) | names it (or *): `SELECT sessions.id AS session_id, sessions.account_id, accou … ious_token_expires_at > now())) AND sessions.revoked_at IS NULL AND sessions.expires_at > now() AND ` | F1 | READ F1 (after its reset hold) |
| capir | users.created_at | F1 | F3 | names it (or *): `SELECT * FROM users WHERE account_id=$1 AND id=$2` | F1 | READ F3 |

</details>

**Counterfactual S**, MEASURED on /srv/cr1/capir-1 (cr1cf.py, as for unitae):

```
as run: provable cuts 0, S 1, longest 923.4 s; fingerprint-only cuts 35
conservative  provable cuts 0, S 1, longest 923.4 s
estimated     provable cuts 0, S 1, longest 923.4 s
  conservative: 6 cuts stay failing on the first item: a CR1 relation not noise at the cut
  conservative: 29 cuts stay failing on the first item: an item with no CR1 column (sequence or other relation)
  estimated: 6 cuts stay failing on the first item: a CR1 relation not noise at the cut
  estimated: 29 cuts stay failing on the first item: an item with no CR1 column (sequence or other relation)
fingerprint-only cuts: {'cuts with a sequence item': 34, 'cuts with a non-CR1 relation item': 35, 'cuts with a CR1 relation item': 35} | cuts where some CR1 relation is NEVER READ: 10, where every CR1 relation is: 2
counterfactuals.py on the same run:
as run: provable cuts 0, S 1, longest 923.4 s; fingerprint-only cuts 35, with service bytes 5
1 leftover removed only (a' alone)                   provable cuts 0, S 1, longest 923.4 s
2 leftover and mixed removed (a' + freeze on mixed)  provable cuts 3, S 2, longest 533.9 s
3 noise and mixed removed (a freeze alone)           provable cuts 0, S 1, longest 923.4 s
4 everything removed                                 provable cuts 3, S 2, longest 533.9 s
```

- **S stays 1.** All 35 fingerprint-only cuts also name a relation with no CR1 column, and 34 name a sequence.
- Even counterfactuals.py's "everything removed" gives only S 2 (3 cuts), so the bound is not set by the clock columns.

## RL4 the patched rule, measured

The coordinator's RL4 order (08:02), for capir, with the round-2 patches P2-B2, B3, B4, I2, I3, I5-I7 and R2-11 (completed 08:11). R2-13 is applied too (amendment after RL4, 12:46): this run had not started its timed part when the amendment came, so it runs with nested logging.

**The run:** /srv/rl4/capir-nested-1, from 13:39:11Z to 15:00:39Z UTC.
- Command: `SERIAL2=1 FULLDUMP=1 APP=capir bash scan_app.sh 1/1`.
- Engine: unitae's RL4 harness (b3439cb + scan-b's run_lane_m.sh and fulldump.sh; REPORT-SCAN-unitae.md, "RL4 the patched rule, measured") plus one change for R2-13: every lane-side Postgres also loads auto_explain, with `-c shared_preload_libraries=auto_explain -c auto_explain.log_min_duration=0 -c auto_explain.log_nested_statements=on` (scan-out/capir-rl4/run_lane_m.sh). Nothing else changed: no app code, no exam, no engine code in the repository.
- Launcher: rl4n.sh, the same as unitae's rl4.sh (`fstrim` every 60 s, the 30 s dump check on the live lanes).
- **Phases, MEASURED (ms):** prep 22213, pgcopy 8440, index 32713, prelude 78880, lanes 2051651, fresh 990786, analysis 592706; total 3805599.
- **Dumps:** 122 (6 databases each), 1879 to 2768 ms, median 2331. None reached 30 s.
- **Statement logs:** serial A pg.json is 1738436359 bytes, serial B 1738306133 bytes. Nested plans make them about 16 times capir's CR1 text log.
- **Disk:** to fit this run I removed 101 unused anonymous Docker volumes left by earlier app containers (18.5 GB), deleted unitae's scratch EXPLAIN server (catpg.sh rebuilds it), and gzipped the finished runs' logs (kept).
- **Cuts:** 40, all failing; 34 fingerprint-only. Their differing items are in all six of the job's databases.

**Analysis:** rl4c.py, my copy of unitae's rl4.py, with three changes (scan-out/capir-rl4/rl4c.py.diff-from-rl4):
1. **One pass per database.** Statements are filtered by the JSON log's `dbname`, items by their `db:` prefix. rl4comb.py takes the union per cut and computes S as rl4.py does, with the same rule that an unknown replay is not admitted.
2. **R2-13, functions and triggers:** judged by the statements they executed, never by their text.
   - The nested statements of a statement are the auto_explain entries of the same backend between its log line and its own plan entry.
   - Each is judged from the plan auto_explain logged, with its `Query Parameters`. Its Query Text holds plpgsql variable names, which EXPLAIN cannot take.
   - A nested INSERT into a differing relation READS it, because its values cannot be put on the copy.
   - The foreign-key checks' internal queries (`SELECT 1 FROM ONLY … FOR KEY SHARE`) are left to rl4's FK value rule.
   - A statement whose own plan entry was logged is accounted for: its nested list is complete, and a function or trigger that logged nothing executed nothing. One without its own plan entry (an error) READS everything.
   - Policies, rules, defaults, CHECKs and domains are still judged by their text (B3).
3. **A dumped row whose field count differs from the catalog** is keyed by its whole line. rl4.py crashed on such a row in lab_regression_ci.

**Scratch server:** /srv/rl2/cp-explain, a fresh copy of capir's job-start copy holding all six databases. B2's `ds`/`df` copies are built in each database there. Passes on the same database run one at a time. My first rerun of lab_regression_ci ran two passes at once, their copies collided, and that output was discarded and rerun.

**Statements, serial A** (the harness's 56 connections left out by application_name):

| database | statements | nested statements (in N statements) | unnamed outside a file window | cuts judged | S (i) / (ii) / (iii), this database alone | by kind |
|---|---|---|---|---|---|---|
| lab_regression_ci | 102218 | 526870 (26991) | 135 | 34 | 1 / 1 / 2 | EXPLAIN accepted 89542, transaction control 12663, LOCK 1, CREATE/DROP FUNCTION 6, CREATE/DROP TRIGGER 6 |
| talent_signal_get451_literal_ci | 1299 | 856 (290) | 0 | 10 | 1 / 1 / 1 | EXPLAIN accepted 4, transaction control 597, utility other 667, ADD CONSTRAINT 23, ALTER COLUMN 1, FUNCTION 3, TRIGGER 4 |
| account_proof | 11025 | 2285 (836) | 0 | 30 | 1 / 1 / 2 | EXPLAIN accepted 10372, transaction control 615, utility other 38 |
| capir_test_ci | 6175 | 6259 (1651) | 0 | 32 | 1 / 2 / 3 | EXPLAIN accepted 5124, transaction control 1044, LOCK 1, FUNCTION 2, TRIGGER 2, other 2 |
| capri_persistent_test_ci | 3749 | 4034 (893) | 0 | 25 | 1 / 1 / 1 | EXPLAIN accepted 3083, transaction control 666 |
| talent_signal_get298_ci | 1379 | 1857 (381) | 0 | 5 | 1 / 1 / 1 | EXPLAIN accepted 1148, transaction control 231 |

- **The 135 unnamed statements in lab_regression_ci are no I3 case.** All of them fall inside the hold after F0 (between `arr F0` and `ack F0`). They are the app's own statements still running there (`WITH tick AS MATERIALIZED (SELECT clock_timestamp() …) SELECT 1 FROM sessions …` 27, `… FOR SHARE NOWAIT` locks, BEGIN/COMMIT/SET LOCAL). Every judged cut starts later, so they READ nothing at any cut.
- **talent_signal_get451_literal_ci** is migrated by its own test. Its tables are not in the job-start copy, EXPLAIN refuses its statements, and under R2-11 they READ everything.

**Result, MEASURED on /srv/rl4/capir-nested-1, every patch and R2-13 applied, the six databases together:**

| | provable cuts | S | longest slice |
|---|---|---|---|
| (i) e1 alone | 0 | 1 | 1129.8 s |
| (ii) + b-seq (no sequences-only cut) | 0 | 1 | 1129.8 s |
| (iii) + b-rows (replay + slice ≤ 2 × slice) | 2 | 2 | 566.4 s |

- **No cut is e1-clear.** Every differing item is READ at 4 of 34 cuts; each cut names 29 to 339 items, at most 8 of them sequences.
- **No cut is sequences-only.** Taken alone, capir_test_ci has 1, capri_persistent_test_ci 25 and talent_signal_get298_ci 5, but other databases' rows are READ at those cuts too.
- **b-rows is priced at 2 cuts** (5 and 6, replay 609.5 s and 681.1 s). The other 32 have an unknown replay: talent_signal_get451_literal_ci's own tables, and catalog items (pg_class, pg_proc) that have no rows to find a writer by.
- **The most frequent first readers** (relation × cut):
  - I5/I6 1489: `INSERT … SELECT`, data-modifying CTEs, stats reads;
  - no clearing conjunct 271;
  - R2-13 statements without their own plan entry 234;
  - B3 parent side of DELETE on users 193;
  - sequences, as rl4.py has them, are not dumped tables to the code, so they READ (104 for audit_events_sequence_seq);
  - I7 78.
- **A gap on the safe side:** at 25 cuts, lab_regression_ci's scratch copy of one table did not load. A `jsonb` value with `\b` escapes failed with "invalid input syntax for type json", and a Postgres check that failed counts as a match (READ). Such a gap can only clear too much, and no cut came out clear, so S is not overstated by it.

**R2-13's effect, MEASURED** (the same passes without it; scan-out/capir-rl4/capir.rl4comb-nonest.txt):
- S is unchanged.
- The READ items differ at 1 cut of 34. At cut 36, R2-13 adds 85 READ items and removes none. A function there executes `INSERT INTO agent_session_retracted_tasks(account_id,task_id) SELECT …`, which I5/I6 reads as everything; its text had named fewer relations.

**DO blocks and full-table DELETEs (R2-13, R2-14):** capir's serial A log has no DO block and no full-table DELETE (no `DELETE FROM t` without WHERE, nor `WHERE 1=1`). They decide no capir cut.

**Per patch, the cuts it newly closes** (each patch switched off in turn, R2-13 on; scan-out/capir-rl4/capir.rl4comb-off-*.txt):
- B4, B2, I2, I3, I7: 0 cuts, no READ item changes.
- B3: 0 cuts; 141 items at 27 cuts are READ only with it on.
- I5/I6: 0 cuts; 71 items at 1 cut are READ only with it on.
- S stays (i) 1, (ii) 1, (iii) 2 with any one patch off.

**CR1 and RL4 on capir:** the column-level answer ("CR1 column read-set" above: 92 of 92 READ, S 1) comes from the CR1 run, /srv/cr1/capir-1. That run had ended (08:36Z) before RL4's harness changes were ordered, so the row-level answer is this RL4 run's.

Scripts and outputs are in harness/lanes/scan-out/capir-rl4/: rl4c.py (and its diff from unitae's rl4.py), rl4comb.py, runcap.sh, runcap2.sh, offcap.sh, rl4n.sh, the run's run_lane_m.sh, each database's pass output, the combined outputs and capir.rl4comb.json.

## Re-probe on e261299

The coordinator's order (18:45), from new-brain main e5110cf, main-eng-review-determinism-outcome-20261205.md R2-21: capir's re-probe on M0's pin **e261299** (claude/m0-lanes). The pin carries:
- the cross-lane fix: stages 1-2, O1, the fd carry-over;
- the reset-hold fix: RH-A2, and RH-A3 with its 3000 ms bound;
- NF-1 and NF-2.

This run is the exam of both fixes. Everything is MEASURED against the 84942cf probe (/srv/tri/capir-p84, "Probe on 84942cf") and the E5 lane runs (/srv/tri/e5/cc-lane1-\*, "E5 probe").

**How it ran:**
- **Engine:** `git archive e261299 harness/lanes/proto`, unchanged, into a new scratch directory (eng-e261299).
  - The capir app folder is claude/scan-c's, as for the 84942cf probe. It differs from the pin only inside the app folder: job.sh, files.sh and left_out.txt, which the pin lacks, plus Node 22.23.5 and `pnpm backend:ci` in setup.sh and testenv.sh.
  - The container had restarted (boot 47ee5ef9), so the pin's own prereqs.sh ran first: tracefs 722 events, io_uring_disabled 2, bpftrace v0.20.2, docker 29.9.3.
- **Scripts:** the same as before, with only the engine path changed (scan-out/capir-pe26/; the diffs are the path and the header line). re26.sh ran them in a row:
  1. the 2-lane probe: pe26.sh, which is probe84.sh;
  2. F6: e5b.sh, which is e5.sh, kind lane1, capirTestClient alone, 3 runs;
  3. the serial reference: capir/serial.sh, 3 runs, on this boot.
- **Machine, MEASURED (machine.json):** 4 CPU Intel(R) Xeon(R) Processor **@ 2.10GHz**, 16087 MiB, kernel 6.18.44-fc-v1252. The 84942cf probe ran on a 2.30GHz CPU, boot 31b8d0a2. **This is a different host, so walls compare only within each machine.**
- **Traces:** trace, trace-v2 and trace-wj: 0 Lost lines, each ending in `Z end`. sensor-stop: wait-status 0 for both lane traces.

**Verdict:** next `wj`. analyze7 finds 42 files: **PROVEN 0, UNPROVEN 42**. 84942cf had PROVEN 12, UNPROVEN 30.

**Why every file is UNPROVEN: a leaker the engine makes, not the app.**
- 40 files carry `after a leaker (F1 left 1995 1705 pg_isready host=?)`. That is every file after F1, in both lanes.
- Lane 1's process list at F1's end hold (rec/1/ps-F1.txt, copied to scan-out/capir-pe26/ps-F1-lane1.txt) is:

  ```
  1705 1 bash host=30570
  1724 1705 postgres host=30593
  ... (the copy server's postgres children) ...
  1995 1705 pg_isready host=?
  ```

- **Host pid 30593 is the reset hold's copy server.** The trace shows it exec'ing `/usr/sbin/chroot`, `/usr/bin/env`, `/usr/local/bin/gosu` and `/usr/local/bin/postgres`. Bash 1705 (host 30570) is its parent.
- **`pg_isready` is the copy server's readiness loop** in run_lane_m.sh's `snapfp_after` (line 102: `for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15433 && break; ...`).
  - Under RH-A2 the hold releases first, and this part (the copy server, svcfp, CAPDUMP, the teardown) runs while the file's tests run.
- **How it becomes a leak:** at F1's end hold the loop's `pg_isready` was still listed but had already exited, so its host pid is unknown (`host=?`). analyze_m.py's M4 rule (`_perfile_left`) counts a leftover with an unknown host pid as a per-file leak. Only F1's snapshot caught one.
- **My reading, not proven:** this is the engine's own process, and a race between the background after-part of RH-A2 and the end-hold process list. It is an engine matter. I changed nothing.
- **The fd carry-over fix:** `fd carry-over F<k>: 0 lookups carried` for all 42 files.

**Lane-2 UNPROVEN files, with their remaining reasons** (22 of 22: OF19 and F20..F40):

| reasons | files |
|---|---|
| after a leaker (F1) only | 18: F20 F22..F36 F38 F40 |
| after a leaker (F1) + door: connect loopback 127.0.0.1:PORT (R9-1: no own-endpoint exemption) | 3: OF19, F21, F39 |
| after a leaker (F1) + door: connect 8.8.8.8:53 and 8.8.4.4:53 | 1: F37 |

- **The cross-lane reasons are gone.** On 84942cf, all 22 lane-2 files read /tmp paths that lane-1 files wrote, and all 22 read Postgres data files that F14, F17 and F19 "wrote". Here no lane-2 line names a lane-1 write.
- **Apart from the leaker, lane 2's doors are exactly the a+b estimate's 4 files** ("Cross-lane estimate": OF19, F21, F39 loopback; F37 DNS).
- **Lane 1:**
  - 12 files have only the leaker: F2 F3 F5 F6 F7 F8 F10 F12 F13 F14 F15 F16. That is 84942cf's 12 PROVEN files exactly.
  - F0 F1 F4 F9 F11 F17 F18 F19 have loopback doors, as on 84942cf. F0 also has `door: connect job-start port N`.

**Every JOB -> WJ reason** (decision.txt; trigger counts `{"overlap_unproven": 1, "boundaries_failed": 1, "analyze_m": 1, "prelude_teardown_red": 1, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}`):
1. `a record of no known namespace: P 636437740811 4026531832 22793 22793 openat -100 0 3 7f202aaf75b0 836238386315 0 (and 1 more)`.
   - Two records of pid 22793 in mount namespace 4026531832, outside the lanes. The trace has no exec or fork of 22793, so its program is not known.
2. `lane 1 runner main exit 1 (prelude or teardown red)`: lane 1's 3 red tests, below.
3. `boundary of slice 2 failed: service fingerprint (canon) differs`.
4. `FP-1 a: F2 (lane 1) wrote /tmp/lab-consumer-gUUvat; a lane-persistent process looked it up as any`.
5. `M6: 42 files unproven`.
- **Gone since 84942cf:** the netlink `sendmsg`, the `/proc/self/fd` magic-link open, and both R10-2 teardown lookups.
- **New since 84942cf:** reason 1.

**Reset holds, MEASURED** (holdtimes `rack − rarr`, by the pin's holdwait.py; scan-out/capir-pe26/holdwait.txt):

| run | fingerprint-copy holds: n, p50, max (ms) | other holds: n, p50, max (ms) |
|---|---|---|
| e261299 probe | 2, 1365, 1421 | 40, 3, 12 |
| e261299 F6 runs 1 / 2 / 3 | 1, 1534 / 1518 / 1541 | 0 |
| 84942cf probe | 2, 10615, 10656 | 40, 2, 5 |
| E5 cc-lane1 runs 1 / 2 / 3 (84942cf) | 1, 10124 / 9458 / 9137 | 0 |

**No hold goes over the 3000 ms bound.** The longest is 1541 ms, about a seventh of 84942cf's.

**Walls, MEASURED** (ms; the serial reference is 3 runs of capir/serial.sh on this boot):

| | e261299 (2.10GHz) | 84942cf probe (2.30GHz) |
|---|---|---|
| lanes phase (the lane wall) | 697366 | 537637 |
| job wall (proto_m.sh wall_ms, prep to WJ end) | 2142390 | 1535549 |
| phases | prep 18588, pgcopy 11011, index 130253, lanes 697366, verify 76484, analysis 136662, wj 1060672 | prep 13870, pgcopy 7164, index 1954, lanes 537637, verify 59509, analysis 63892, wj 845248 |
| serial walls | 908526, 867485, 923504 (mean 899838) | triangle serial-1..3: 761045, 748495, 734929 (mean 748156) |
| lane wall / serial mean | **77.5%** | 71.9% |
| job wall / serial mean | **238.1%** | 205.2% |

- The job goes to WJ, so its wall includes a full serial WJ run (1060672 ms).
- The pin's index phase took 130253 ms, against 1954 ms on 84942cf.
- **job.sh steps on this run (ms):** Check out repository 5901, Set up pnpm 7833, Set up Node.js 12, Install dependencies 19472, Typecheck, test, and build 147076, Verify local research configuration and recovery 27045, Verify AI entry and isolated default fixture 4110.

**F6: capirTestClient alone in a lane, LANES=1, 3 runs. Each passed:** 15 of 15 tests, 0 failed.

| run | tests passed | 401 never-settles test (ms) | the reset hold's wait (ms) | next | job wall (ms) |
|---|---|---|---|---|---|
| 1 | 15/15 | 253.0 passed | 1534 | wj | 210937 |
| 2 | 15/15 | 252.8 passed | 1518 | wj | 214500 |
| 3 | 15/15 | 255.1 passed | 1541 | wj | 215658 |
| E5 cc-lane1 1..3 (84942cf) | 14/15 each | 5004.6, 5003.5, 5004.2 **failed** (TestTimeoutError) | 10124, 9458, 9137 | | |

- **The 401 red is gone,** and the test takes what it takes serially (about 252 ms).
- Each run goes to WJ on M6 alone: F0 is unproven on its loopback doors (the test's own `127.0.0.1` servers, R9-1).

**Lane reds, and whether any lane-red file is PROVEN:**

| file | lane | lane result | serial on this boot (serial-1..3) |
|---|---|---|---|
| F8 capirAuth.integration.test.ts, "capir-auth.v2 real routes keeps old entries revoked after entitlement regrant; re-login owns prior runs, …" | 1 | failed, TestTimeoutError 5000 ms (7164 ms) | passed 5843.8, 5106.4, 5666.5 |
| F18 legacyChatRecovery.integration.test.ts, "… scrubs an actually committed ready …" | 1 | failed, TestTimeoutError (5006 ms) | passed 3718.5 / 3610.8 / 3435.7 (and the second case 3610.4 / 3542.8 / 3886.2) |
| F18 legacyChatRecovery.integration.test.ts, "… keeps original publisher A live but denies a re…" | 1 | failed, TestTimeoutError (5003 ms) | passed 4605.1, passed 4600.8, **failed 5010.0 (TestTimeoutError) in serial-3** |

- Lane 1: 423 passed, 3 failed. Lane 2: 637 passed, 0 failed. Serial: 1043/1043, 1043/1043, 1042/1043.
- **No lane-red file is PROVEN**, since PROVEN is 0. **But that is only because of the leaker:**
  - F8's only reason is `after a leaker`, so without the leaker F8 would be a lane-red file marked PROVEN;
  - F18 also has a loopback door.
- **The three tests run near their 5 s timeout on this machine serially:** 3.4 to 5.8 s. One went red in serial-3, so this is timing on a slower host, not a lane-only fact for F18.
- **F8's test passes serially at 5.1 to 5.8 s** under the same 5000 ms TestTimeoutError limit. Vitest's duration includes the test's hooks.

**Summary of the exam:**
- **Cross-lane fix:** the 84942cf cross-lane reasons are gone from all 22 lane-2 files. fd carry-over is 0 everywhere.
- **Reset-hold fix:** every hold is under the 3000 ms bound (max 1541 ms, against about 10.6 s before), and the capirTestClient 401 red is gone in 3 of 3 runs.
- **New on this pin:**
  - an engine leaker (the RH-A2 after-part's `pg_isready`, counted by M4 because its host pid is unknown) that makes all 42 files UNPROVEN;
  - a JOB trigger for 2 records of a process outside the lanes;
  - 3 lane-1 timeouts in two files whose tests run within about 1 s of their limit serially.

Scripts and outputs are in harness/lanes/scan-out/capir-pe26/: pe26.sh, e5b.sh and re26.sh; the probe's decision.txt, analyze_m.txt, phases.txt, wall_ms, machine.json and steps.txt; ps-F1-lane1.txt, holdwait.txt and the chain log. The runs are under /srv/tri/pe26/.

## Re-probe on f048d80

The coordinator's order (12:32, 2026-12-06): rerun capir's re-probe on M0's pin **f048d80** (claude/m0-lanes; new-brain main d2f8089, main-eng-review-cross-lane-rule-20261205.md, "Result: CL-A3 and CL-A4 built, checked; pin f048d80"). This is R2-21, the exam of the reset-hold fixes on a real suite. The pin carries:
- RH-A2/A3;
- the hookpids fix for the pg_isready leaker (RH-E2);
- the stale-entry record (RH-E5);
- CL-A2 to CL-A4.

**How it ran:** the same probe as "Re-probe on e261299" (75ce06764). Only the engine changed.
- **Engine:** `git archive f048d80 harness/lanes/proto`, unchanged, with claude/scan-c's capir app folder (the same 5-file difference as before).
- **Scripts:** pf04.sh, e5c.sh and rf04.sh are pe26.sh, e5b.sh and re26.sh with only the engine path, the names and the OUT folder (/srv/tri/pf04) changed (scan-out/capir-pf04/). The run's own log line still reads `capir pe26`, from an unchanged echo.
- **Machine:** the container had restarted (boot faa4fc40), so the pin's prereqs.sh ran first: tracefs 722 events, io_uring_disabled 2, bpftrace v0.20.2, docker 29.9.3. MEASURED: 4 CPU Intel(R) Xeon(R) Processor @ 2.10GHz, 16087 MiB, the same CPU as the e261299 run.
- **The chain:**
  1. the 2-lane probe;
  2. F6, capirTestClient alone with LANES=1, 3 runs;
  3. serial capir/serial.sh, 3 runs.

**PROVEN and UNPROVEN, per lane (MEASURED, analyze7: 42 files):**

| lane | files | PROVEN | UNPROVEN |
|---|---|---|---|
| 1 | F0..F19 (20) | 0 | 20 |
| 2 | OF19, F20..F40 (22) | 0 | 22 |

next: `wj`.

**Every UNPROVEN reason, grouped:**

| reasons | lane 1 | lane 2 |
|---|---|---|
| `door: lane N tainted by a door attempt (CL-A4)` only | 12: F2 F3 F5 F6 F7 F8 F10 F12 F13 F14 F15 F16 | 18: F20 F22..F36 F38 F40 |
| own loopback connects (R9-1, no own-endpoint exemption) + the lane taint | 8: F0 F1 F4 F9 F11 F17 F18 F19 | 3: OF19 F21 F39 |
| own DNS connects (8.8.8.8:53, 8.8.4.4:53) + the lane taint | – | 1: F37 |

- **CL-A4 decides every file.** CL-A4 says "a door connect, successful or not, taints its lane from that attempt to the lane's end". Each lane's first file has a loopback door attempt: lane 1's F0 `connect loopback 127.0.0.1:34831`; lane 2's OF19 `connect loopback 127.0.0.1:34293`, the first that taints F20. So every later file in its lane is UNPROVEN.
- The files with doors of their own are the same 12 as on e261299 and 84942cf, and the 30 taint-only files are the same 30 that had only the leaker on e261299.
- **The pg_isready leak is gone, MEASURED:** analyze_m.txt has no `after a leaker` reason and no `pg_isready` line. On e261299, 40 files had it.
- **No cross-lane reason** (no lane-1 write read by a lane-2 file), and `fd carry-over F<k>: 0 lookups carried` for every file.

**Every JOB -> WJ reason** (decision.txt; trigger counts `{"overlap_unproven": 1, "boundaries_failed": 1, "analyze_m": 0, "prelude_teardown_red": 1, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}`):
1. `boundary of slice 2 failed: service fingerprint (canon) differs`.
2. `FP-1 a: F2 (lane 1) wrote /tmp/lab-consumer-CLuTzj; a lane-persistent process looked it up as any`.
3. `M6: 42 files unproven`.
- **Gone since e261299:** `a record of no known namespace` (analyze7 JOB triggers kept: 0) and the separate `lane 1 runner main exit 1` reason. Its trigger is still counted (`prelude_teardown_red` 1, the boundary failure as decide_m.py counts it), and lane 1 still had reds, below.

**Reset holds, MEASURED** (holdtimes `rack − rarr`, the pin's holdwait.py; scan-out/capir-pf04/holdwait.txt):

| run | fingerprint-copy holds: n, p50, max (ms) | other holds: n, p50, max (ms) |
|---|---|---|
| f048d80 probe | 2, **2310, 2734** | 40, 3, 10 |
| f048d80 F6 runs 1 / 2 / 3 | 1, 1461 / 1599 / 1441 | 0 |
| e261299 probe (same CPU) | 2, 1365, 1421 | 40, 3, 12 |
| 84942cf probe | 2, 10615, 10656 | 40, 2, 5 |

- **No hold goes over the 3000 ms bound.** The longest is 2734 ms, 266 ms under it.
- The probe's two copy holds took 945 ms (p50) and 1313 ms (max) longer than on e261299, on the same CPU type.

**F6, capirTestClient alone in a lane, LANES=1:** 3 of 3 runs passed, 15 of 15 tests each.

| run | 401 never-settles test | hold wait | next | job wall |
|---|---|---|---|---|
| 1 | 253.0 ms, passed | 1461 ms | wj | 216103 ms |
| 2 | 253.8 ms, passed | 1599 ms | wj | 217609 ms |
| 3 | 254.1 ms, passed | 1441 ms | wj | 222565 ms |

Each goes to WJ on M6 alone: F0 is unproven on the test's own loopback servers.

**Lane reds, and whether any lane-red file is PROVEN:**

| file | lane | lane result | serial on this boot (serial-1..3) | WJ |
|---|---|---|---|---|
| F4 accountIdentity.integration.test.ts, "… old preincrement audit value from real completed attempts" | 1 | TestTimeoutError 5000 ms (5285 ms) | passed, **failed 5039**, **failed 5419** | passed |
| F8 capirAuth.integration.test.ts, "… re-login owns prior runs, new handoff belongs to current grant" | 1 | TestTimeoutError 5000 ms (7645 ms) | passed 6228, 5905, 6494 | passed |
| F18 legacyChatRecovery.integration.test.ts, "… but denies a resolve reader B revoked after its initial read" | 1 | TestTimeoutError (5008 ms) | **failed** 5168, 5258, 5339 | **failed** (5208 ms) |
| F20 legacyChatSessionLifecycle.integration.test.ts, "… while its answer-only provider awaits (internalLab=false)" | 2 | TestTimeoutError 5000 ms (6899 ms) | passed 3833, 4341, 4139 | passed |

- **Totals:**
  - Lane 1: 423 passed, 3 failed. Lane 2: 636 passed, 1 failed.
  - Serial: 1042/1043, 1041/1043, 1041/1043 (every serial run exits 1).
  - WJ: 1042/1043, the F18 test.
- **Lane-red files that are PROVEN: 0**, since PROVEN is 0.
  - F8 and F20 are lane-only reds (green in 3 of 3 serial runs). Their only reason is the CL-A4 lane taint.
  - So without CL-A4 they would be lane-red files marked PROVEN, as F8 would have been on e261299 without the leaker.
- **F4 and F18 fail serially too on this machine:** F4 in 2 of 3 runs, F18 in 3 of 3. Their limit is the tests' own 5000 ms.

**Walls, MEASURED (ms):**

| | f048d80 | e261299 (same CPU type, other boot) |
|---|---|---|
| serial (capir/serial.sh, 3 runs) | 950235, 976966, 1005355 (mean 977519) | 908526, 867485, 923504 (mean 899838) |
| lanes phase (lane wall) | 747875 (**76.5%** of serial mean) | 697366 (77.5%) |
| job wall (wall_ms) | 2216208 (**226.7%** of serial mean) | 2142390 (238.1%) |
| phases | prep 20228, pgcopy 10924, store 1253, index 130752, lanes 747875, verify 84433, analysis 144171, wj 1064769 | prep 18588, pgcopy 11011, index 130253, lanes 697366, verify 76484, analysis 136662, wj 1060672 |

This boot is slower than e261299's: its serial mean is 8.6% higher.

**Summary:**
- The pg_isready leak is gone, holds stay under 3000 ms (max 2734), and F6 passes 3 of 3.
- Every file is UNPROVEN now by CL-A4's lane taint, which each lane's first file sets with its own loopback door attempt.
- The JOB goes to WJ on the boundary, FP-1 a and M6.
- Two lane-only reds (F8, F20) are kept from PROVEN only by that taint.

Scripts and outputs are in harness/lanes/scan-out/capir-pf04/. The runs are under /srv/tri/pf04/.
