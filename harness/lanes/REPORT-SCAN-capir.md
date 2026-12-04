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
