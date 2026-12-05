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
