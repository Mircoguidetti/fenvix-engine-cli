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
