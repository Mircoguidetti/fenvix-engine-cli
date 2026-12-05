# Provability scan: unitae

The order is specs/20261204-scan-parallel.md, which amends specs/20261203-provability-scan.md, and the coordinator's amendment A1 (scan unitae now). Lane: scan-c. Engine: claude/m0-lanes 5670015 (merged into scan-c as 74bc88c). App folder: `harness/lanes/proto/unitae/` from claude/scan-b dfb2b60cb, unchanged (e274182).

**Verdict: VOID. The configured serial run skipped 1 test, and the order says a serial run with any skipped test voids the app.** The scan itself also gives S = 1 (0 provable cuts), so the app would not fit even without the void. The door analysis did not run: it was killed for lack of memory. Not counted.

## Subject and machine

- **App:** unitae e2df57d, the "Integration Tests" job (continuous-integration.yml:140-204), `pnpm test:integration` = `vitest run --config app/tests/vitest.config.integration.ts`. That config sets fileParallelism false, so the configured arm is the per-file arm. There are 272 test files.
- **Services:** un-pg (postgres:17-alpine) and un-redis (redis:7-alpine), as in scan-b's app folder.
- **Node:** 22.22.0. **pnpm:** from packageManager (corepack).
- **Vitest:** 5.0.5, as installed. This is a proven version, so no port check was needed.
- **Machine:** the container that made every number below has 4 CPUs (Intel Xeon @ 2.30GHz) and 15.7 GiB RAM (MemTotal 16473424 kB). It is a correctness machine; no speed claim is made.

## The runs

- **Configured serial** (serial.sh): exit 0. Test files: 272. Tests: 1756, of which 1755 passed, 0 failed, 0 todo, and **1 skipped**. Wall **1019.444 s**, MEASURED.
  - The skipped test is `app/features/settings/server/data-transfer.integration.test.ts` › "v1.0 archive backward compatibility accepts a v1.0 manifest and routes legacy congregation-user-roles.ndjson via permission keys".
  - It is skipped in the source: `describe.skip('v1.0 archive backward compatibility', ...)` at line 1313. The comment above it (line 1309) says it was "Skipped upstream of this change, and still skipped", because `importUserAccounts` does not yet do what the test needs.
  - Our scripts cannot fix this: the skip is the app's, at the scanned commit. **The app is voided.**
- **Scan run** (`APP=unitae scan_app.sh 1/1 /srv/scan-c/unitae-1`, detached): it ended with "scan_app 1/1 done" after 100 min 25.7 s, MEASURED. Phase walls in ms, MEASURED: prep 9116, pgcopy 3704, store 33, index 37639, prelude 32626, lanes 2586349, verify 50, fresh 2121716, analysis 170543, total 4986775.
- **Scan lane test results** (rec/1/results.json, MEASURED): 1756 tests, of which 1750 passed, 3 failed and 3 skipped. The 3 failures are all in `app/database/migrations/part-preset-student-slip.integration.test.ts`, all with `PrismaClientKnownRequestError: Transaction API error: Unable to start a transaction in the given time.` That is a Prisma transaction-start timeout, which is lane-only: the serial run passed them.
- **Unflushed holds:** none.
- **Sum of per-file times** in the scan lane (holds excluded): **1271.941 s**, MEASURED. The longest file is `handle-sync-work.server.integration.test.ts` at 17.797 s.
- **Per-file cost:** 1271.941 / 1019.444 = **1.248**, MEASURED.

## Point 5 fields

- **Provable cuts:** **0 of 271**. Every cut fails.
  - The reasons are a differing service fingerprint, and a read-set rule failure on Prisma's `*_id_seq` sequences that the next slice reads or writes. For example, at k = 2, `public.Congregation_id_seq` moved from [1, 2] to [1, 1267]. At k = 1 the cut fails on the tables `public.Congregation` and `public.UserAccount`.
  - The per-cut reasons are in `harness/lanes/scan/unitae/scan.json`.
- **Largest S:** **1**, with no cuts. The longest slice is the whole run, 1271.941 s. MEASURED, scan lane.
- **Ceiling:** **0.80**, ESTIMATED, from 1019.444 / (1271.941 × 1.248).
- **Door files and job-level doors: UNKNOWN, not "none".** analyze_m.py and decide_m.py were both killed by the kernel's memory-cgroup OOM killer (`harness/lanes/scan/unitae/analysis-killed.txt`):
  - analyze_m.py at an anon-rss of 13827764 kB;
  - decide_m.py at 13830836 kB.
  - On this 15.7 GiB machine, that left analyze_m.txt and decision.txt empty (0 bytes). So the empty `file_doors` and `job_doors` in scan.json are not a result.
  - The cuts and S do not depend on the doors, so they stand.
- **Status:** VOID (skipped test in the configured serial). scan.py's own status is `does not fit (S < 4)`. Not counted, and the confirming run (point 6) does not apply.

## Lost counts (D5-4)

These are `grep -c '^Lost'`, MEASURED, on the scan record (`harness/lanes/scan/unitae/lost.txt`):

| file | Lost lines | events |
|---|---|---|
| rec/trace.err | 0 | 0 |
| rec/trace.out (main lane) | **29** | **12922** |
| rec/trace-p.out (prelude) | 0 | 0 |

The main lane's sensor lost 12922 events. The read-sets are therefore incomplete, and the run would be WJ under the current engine (m0-lanes 5670015 makes a Lost line WJ in analyze_m). The lost events cannot raise S: lost events only hide reads, so S = 1 is already the floor.

## Found by this run

1. **The analysis needs more memory than this machine has** (not fixed: it is in the engine, which the order forbids me to change). analyze_m.py and decide_m.py each grew to about 13.8 GB resident and were OOM-killed. That is likely due to 272 files and a trace of this size, and the index phase reports 248066 hard-link names and 26153 symlinks. The door half of the scan cannot be done for unitae on a 16 GB machine.
2. **The serial skip is the app's own** (`describe.skip`, data-transfer.integration.test.ts:1313). It is not caused by our scripts, so no fix is possible on our side.
3. **The sensor lost events** in the main lane (above). That is also an engine matter.
4. **Lane-only Prisma transaction timeouts** in the part-preset-student-slip migration test (3 tests). The serial run had them green.

## Files

- `harness/lanes/scan/unitae/`: scan.json, phases.txt, lost.txt, analysis-killed.txt.
- The run: /srv/scan-c/unitae-1 (log /srv/scan-c/unitae-1.log). It is local to this container.

## Re-analysis of scan-b's unitae triangle probe trace with the E3 engine (scan-b, 2026-12-04)

Written by scan-b on the coordinator's order (the re-measure rule: re-analyse a saved trace when only the analysis has changed). The text above is scan-c's report, copied unchanged from claude/scan-c 115a672.

**Subject.** The unitae triangle probe (first probe, step 1) that scan-b ran:
- engine b5130012f, `APP=unitae proto_m.sh /srv/tri/unitae-probe/out 2` (2 lanes), after `unitae/job.sh` (e7f090b);
- on that engine the run had gone to WJ because analyze_m.py and decide_m.py were OOM-killed at about 13.7 GB RSS (no next.txt).

**What was re-run.** analyze_m.py and decide_m.py, and nothing else (the lanes were not re-run):
- engine: harness/lanes/proto of origin/claude/m0-lanes d43a728, the same proto as d4f9bddbe, extracted with `git archive` into `/srv/e3b`; not merged, and no engine code changed;
- input: a copy of the saved probe OUT, traces unzipped (trace.out 1987769119 B, trace-wj.out 1909543865 B, trace-v2.out 3877032 B);
- commands: `/usr/bin/time -v python3 -I <scratch>/analyze_m.py <rec>`, then `decide_m.py <rec> <out>`.

Machine: this container, 4 CPU, 15.7 GiB (MemTotal 16473424 kB), with nothing else running. The outputs and time logs are in `harness/lanes/scan-out/unitae-e3/`.

| Step | Peak RSS (MEASURED) | Wall | Exit |
|---|---|---|---|
| analyze_m.py | 1819460 kB | 3:08.20 | 0 |
| decide_m.py | 1834548 kB | 3:18.65 | 0 |

**The analysis runs to the end, under 4 GB. But `next.txt` is `wj`**, so unitae's triangle stops here, as the order says (no six runs).

**JOB line** (decision.txt):

> JOB -> WJ: the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2) | prelude fail-closed: statx truncated path | boundary of slice 2 failed: service fingerprint (canon) differs | M6: 273 files unproven (F0: fail-closed: openat truncated path | fail-closed: readlink truncated path | fail-closed: statx truncated path)

Trigger counts:

```
{"overlap_unproven": 1, "boundaries_failed": 1, "analyze_m": 2, "prelude_teardown_red": 1, "FP-1a": 0, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}
```

analyze_m.txt's own JOB line also has `lane 2 runner main exit 1 (prelude or teardown red)`.

**Files (MEASURED).**
- analyze7 reports 273 of 273 files UNPROVEN (analyze_m.txt has 272 per-file lines), PROVEN 0.
- Every file is fail-closed on a truncated path: openat, readlink and statx (x273 each). This is the sensor's 200-byte limit (review Amendment 4); bpftrace 0.20.2 here.
- The boundary of slice 2 failed: the service fingerprint (canon) differs.
- 1 file is red in its lane.

**Door files by kind.**

| Kind | Files | Record |
|---|---|---|
| Redis | 35 | `connect job-start port 6379` |

There are no DNS, SpiceDB or loopback doors on this trace.

**Job-level doors.** None by door. The job-level triggers are:
- the trace end (E2);
- the prelude truncated path;
- the slice-2 boundary;
- lane 2's main exit 1.

## Probe on 5fc18d821 (scan-b, 2026-12-04)

The coordinator ordered a re-scan where the lanes change: engine findings E1 (the sensor's truncated paths) and E2 (the trace end) are on m0-lanes 5fc18d821 and not in b5130012f.

**Engine and app folder.**
- **Engine:** `harness/lanes/proto` from 5fc18d821, extracted with `git archive` into the scratch directory `/srv/p5fc`; not merged, and no engine file changed.
- **App folder:** the archive's `unitae/` was replaced by claude/scan-b's (e7f090b; HEAD e1070e2 has the same folder). This is the triangle's rule that only app folders differ.

**Run.** `/srv/p5fc/probe.sh`, a copy of which is in `harness/lanes/scan-out/unitae-5fc/`:
1. `docker rm -f` of every container, then `unitae/services.sh`.
2. `unitae/job.sh` (6 steps, all exit 0; files 272 272).
3. `APP=unitae proto_m.sh /srv/tri/unitae-probe-5fc/out 2`, into a new OUT.
4. A sampler (`rsspeak.sh`) reads `VmHWM` of `analyze_m.py` and `decide_m.py` once a second, because proto_m runs them itself.

**Machine.** This container: 4 CPU (Intel Xeon @ 2.30GHz), 16087 MiB, `machine.json`. All numbers are MEASURED on it.

**Phases** (ms; the proto wall was 2583650 ms):

| prep | pgcopy | store | index | lanes | verify | analysis | wj | total |
|---|---|---|---|---|---|---|---|---|
| 7628 | 1957 | 28 | 10295 | 807510 | 50046 | 403875 | 1258511 | 2575449 |

**Peak RSS:** analyze_m.py 1671444 kB, decide_m.py 1686852 kB, both under 4 GB. Neither was OOM-killed.

**Sensor.** `rec/sensor-stop.txt`:
- trace.out: wait-status 0, 12348690 records, `lost-lines 0`, SIGINT to exit 35850 ms;
- trace-v2.out: wait-status 0, `lost-lines 0`.

**next.txt: `wj`.** As ordered, the probe stops here; the six runs wait for the pin.

**JOB line and triggers.**

decision.txt:

> JOB -> WJ: boundary of slice 2 failed: service fingerprint (canon) differs | M6: 31 files unproven (F1: door: connect job-start port 6379)

analyze_m.txt:

> JOB -> WJ: lane 2 runner main exit 1 (prelude or teardown red)

Trigger counts:

```
{"overlap_unproven": 0, "boundaries_failed": 1, "analyze_m": 0, "prelude_teardown_red": 1, "FP-1a": 0, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}
```

The slice-2 boundary (at F136, verification v2) failed on the canonical service fingerprint. The service bytes were equal, with 0 connections on both sides.

**Files.**
- analyze7 reports 273 files: **PROVEN 242, UNPROVEN 31**. The lanes held 136 and 137 files, and the overlap run OF135 is PROVEN.
- **Truncated path: 0**, by `grep -c truncated` on analyze_m.txt and decision.txt (against 273 of 273 files on b5130012f).
- No JOB trigger from the trace end, so the E2 trace-end check passes.

Per-file reasons, grouped by kind:

| Kind | Files |
|---|---|
| door: Redis, `connect job-start port 6379` | 31 |
| any other reason | 0 |

**Door files by kind.**
- Redis (6379): 31 files. 18 are in lane 1 and 13 in lane 2; the list is in `door-files.json`.
- No DNS, SpiceDB, loopback or unix doors.
- No job-level door. The job-level triggers are the slice-2 boundary and lane 2's main exit 1.

**The file red in its lane.**
- **Where:** lane 2, `app/features/authentication/server/request-password-reset.server.integration.test.ts` (F235).
- **Failure:** the suite fails with `Reached the max retries per request limit (which is 0). Refer to "maxRetriesPerRequest" option for details.` (ioredis), and its 2 tests are reported `skipped`.
- **Cause:** Redis on the host (job-start port 6379) cannot be reached from the lane's network namespace; the lane console shows `ECONNREFUSED 127.0.0.1:6379`. The file is UNPROVEN on its Redis door.
- **Serially:**
  - in this run's WJ (rec/wj, the whole job serially), the file `passed`, 2 of 2 tests;
  - alone on the host, with `FILES=<that file> unitae/serial.sh /srv/tri/unitae-probe-5fc/serial-check-rpr` after `docker rm -f` and services.sh, it `passed`, 2 of 2, exit 0, 14079 ms.
- **Verdict: this is a false red of ours, in the lane.** The lane makes the file red where serial passes.
- In this run the job went to WJ, so the job's result (merged.json, from WJ) carries the serial outcome: green.

**Skipped tests.**
- Lane 1 and WJ each have 1 pending test, the app's own `describe.skip` in `app/features/settings/server/data-transfer.integration.test.ts` (scan-c's VOID cause).
- Lane 2's 2 skipped tests are the red file's, above.

Outputs (analyze_m.txt, decision.txt, phases, boundary, RSS peaks, sensor-stop, door-files.json, steps, files, machine) are in `harness/lanes/scan-out/unitae-5fc/`.

## O1 check (scan-b, 2026-12-05)

**No. MEASURED: unlogged=0 in every job database at every saved hold (unitae probes on 3 pins); no boundary held.**

Method (MEASURED, read from saved files only, nothing re-run): every `rfp-*.items` file saved under the run folders below. fp2.sh writes one line `<db> <hash> unlogged=<n>` per connectable database, where n = `select count(*) from pg_class where relpersistence='u'` (fp2.sh line 25 at 84942cf, line 31 at 5fc18d821). Boundary verdicts from each run's `out/boundary.json`.

Limit: fp2.sh counts only `relpersistence='u'`. Temp relations (`'t'`) are not counted, and no catalog dump (CAPDUMP) was saved for this app, so `'t'` at a hold is NOT MEASURED. A temp table lives only as long as its session.

| Run (pin) | Saved holds read | unlogged ('u') per job database | Boundary held? |
|---|---|---|---|
| unitae-probe (E3 pin) | F0 (lane 1), F136 (lane 2, v2) | every database 0 | no |
| unitae-probe-5fc (5fc18d821) | F0, F136 (lane 2, v2) | all 0 | no |
| unitae-probe-849 (84942cf, still running when read at 01:56) | F0, F136 (lane 2, v2) | all 0 | no |

Files read: /srv/tri/unitae-probe{,-5fc,-849}/out/rec/1/rfp-F0.items, .../rec/{2,v2}/rfp-F136.items, /srv/tri/unitae-probe{,-5fc,-849}/out/boundary.json.

So at any saved hold, no boundary or provable cut was held while an unlogged relation existed. No result on these runs changes to "not held" under the fix f96d4c4. The probes saved fingerprints only at F0 and at the lane-2 first file (and v2), not at every reset hold; the boundary at those holds was not held in any run anyway (why: "service fingerprint (canon) differs").

Source read (not a measurement): 5 migrations under app/database/migrations create TEMP tables (_direct_grant_role, _succession, _auto_role, merge_part_pairs, template_copies ON COMMIT DROP). They run in the migrate step of prep, in a session that ends before F0, so they should not exist at a hold. 't' at a hold is not measured (see the limit above).

## Probe on 84942cf (scan-b, 2026-12-05)

Coordinator's order: re-run the probe on pin 84942cf (E1-E3 closed), after yourtal and never at the same time as it, and record only the change against 5fc18d821.

**Run.**
- **Engine:** `harness/lanes/proto` from 84942cf, by `git archive` into `/srv/p849`, with claude/scan-b's app folders. No engine file was changed.
- **Same steps as the 5fc18d821 probe:** `docker rm -f`, then `services.sh`, `job.sh` and `APP=unitae proto_m.sh /srv/tri/unitae-probe-849/out 2` (new OUT). It ran after the formbricks probe in `/srv/p849/probe849.sh` (copied to `scan-out/unitae-849/probe.sh`), with nothing else on the machine.
- **Pins:** 84942cf is an ancestor of 5fc18d821; between them the engine diff is the cap-probe harness only. `analyze_m.py` and `decide_m.py` are byte-identical.
- **Machine:** this container, 4 CPU, 16087 MiB.
- **Outputs:** `harness/lanes/scan-out/unitae-849/`.

**Unchanged against 5fc18d821** (MEASURED, both runs):
- job.sh: 6 steps, all exit 0, files 272 272.
- Lost lines 0 on trace.out and trace-v2.out; no "Z end" trigger.
- Truncated paths 0.
- next.txt `wj`.
- **Both JOB lines have the same text**, apart from the M6 count.
- **Trigger counts are identical:** boundaries_failed 1, prelude_teardown_red 1, B4 1, the rest 0.
- **The boundary result is identical:** slice 2 not held, because the canon fingerprint differs.
- **The file-to-lane assignment is identical.**
- **Lane reds are identical:** 1 file, F235 `request-password-reset`, with 2 tests skipped (Redis); WJ passed it.
- **WJ:** 272 files passed, 1755 tests passed.
- **The only door kind is Valkey/Redis 6379.**

**Changed** (MEASURED; 5fc18d821 → 84942cf):

| | 5fc18d821 | 84942cf |
|---|---|---|
| proto wall (ms) | (phases total 2575449) | 2512066 |
| lanes / verify / analysis / wj phase (ms) | 807510 / 50046 / 403875 / 1258511 | 791448 / 49831 / 392425 / 1214590 |
| prep / pgcopy / store / index (ms) | 7628 / 1957 / 28 / 10295 | 7932 / 2048 / 25 / 13320 |
| peak RSS analyze_m.py / decide_m.py (kB, VmHWM) | 1671444 / 1686852 | 1678772 / 1693548 |
| trace.out records | 12348690 | 12349954 |
| PROVEN / UNPROVEN (273 files) | 242 / 31 | 238 / 35 |
| decision.txt JOB line M6 count | 31 files unproven | 35 files unproven |

**Per-file differences: 6 files, all on the Redis (6379) door** (from `analyze_m.txt`, per-file lines).
- **5 went PROVEN → UNPROVEN:** F25, F43, F48, F80 and F209.
- **1 went UNPROVEN → PROVEN:** F239.

The analysis code and the assignment are the same at both pins, so this comes from the two runs' traces: which file's window a Redis connect falls in varies from run to run. The JOB still goes to WJ.
