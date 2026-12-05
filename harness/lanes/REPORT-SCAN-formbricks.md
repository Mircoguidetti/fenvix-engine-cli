# Provability scan: formbricks (scan-b)

Order: new-brain `specs/20261203-provability-scan.md` as amended by `specs/20261204-scan-parallel.md`.
App: formbricks/formbricks 56e4b4a, `apps/web`, `vitest.integration.config.mts` (Vitest 4.1.12, a proven port), 201 files.
Engine: fenvix-engine-cli 920d27d (claude/m0-lanes) plus the app-folder commits on claude/scan-b (dfb2b60).
Machine, for every number below: this cloud container, 4 CPU, 15.7 GiB RAM (MemTotal 16473424 kB), no swap.
Run: `APP=formbricks bash harness/lanes/proto/scan_app.sh 1/1 /srv/scan/formbricks-2`, started detached.
`scan.json` is copied to `harness/lanes/scan-out/formbricks-scan.json`.

## Verdict

**Does not fit (S < 4). Doors: NOT MEASURED, because the door analysis was killed (see "Doors").**
The confirming run (point 6) is not owed, because S = 2.

## Point 5 fields

| Field | Value | Label |
|---|---|---|
| Largest balanced S | **2** | MEASURED (scan.py on this run) |
| Cuts | **[45]**: F0..F44 then F45..F200 | MEASURED |
| Slices | 550.8 s and 1135.8 s (per-file arm, holds excluded); the 1.5 × total/2 cap is 1265.0 s | MEASURED |
| Provable cuts | 7 of 200 | MEASURED |
| Ceiling | **0.99** | ESTIMATED (configured serial 1126.495 s / (longest slice × per-file cost 1.497)) |
| Door files and kinds | **not measured**: `analyze_m.py` was OOM-killed | — |
| Job-level doors | **not measured**: `decide_m.py` was OOM-killed | — |

`scan.json` shows `file_doors: {}` and `job_doors: []`. **These are empty because the analysis produced no output. They do not mean there are no doors.**

The 7 provable cuts are k = 12, 17, 28, 38, 39, 43 and 45. Their files are `attributes`, `embedded-data-reconcile`, `api-back-compat`, `repository`, `embedded-data-library`, `service` and `outbox-trigger`. At each of these cuts the fingerprints matched, so no read-set check was needed.

Why the other 193 cuts are not provable (MEASURED):

| Count | Reason |
|---|---|
| 137 | The fingerprint differs, and a counter sample in the window is unflushed |
| 55 | fresh-at-k did not reach file k's reset hold |
| 1 | k = 200: the read-set rule found catalog relations (pg_class, pg_depend, …) differing: doubt |

## Counter samples: unflushed

**190 of the 201 file holds are unflushed.** At each of them one client backend was still connected after the full 30 s wait (300 × 0.1 s). The pre hold was flushed.

Every slice whose window holds one of these samples is unprovable, and that is what caps S here. The connection that stays open is the app's own pool, which lives across files in the single Vitest worker. This is not a scan defect I can fix without changing the read-set rule or the sampling, and the order forbids both.

## Serial (configured) runs

| Run | Wall | Tests | Label |
|---|---|---|---|
| Serial 1 (killed scan run 1) | 1045222 ms | 1804: 1802 passed, 2 failed, 0 skipped | MEASURED, 4 CPU / 15.7 GiB |
| Serial 2 (this run) | 1126495 ms | 1804: 1802 passed, 2 failed, 0 skipped | MEASURED, 4 CPU / 15.7 GiB |

There are no skipped tests, so the app is not voided.

Both failures are in `integration/management-api.integration.test.ts` and come from the environment:
- one webhook test fails with "Could not resolve webhook URL hostname: example.com", because this container has no DNS;
- the Zapier round-trip test gets a 500.

## The scan lane (per-file arm, inside the namespace)

| Measure | Value | Label |
|---|---|---|
| Tests | 1804: 968 passed, 366 failed, 470 pending; 176 of 617 suites failed | MEASURED |
| Refused connections in the console | 3779 × `ECONNREFUSED 127.0.0.1:6379` (Valkey); 2 × `ECONNREFUSED 127.0.0.1:50051` (SpiceDB gRPC) | MEASURED |
| Reset holds reached in the serial lane | 145 of 201 files | MEASURED |

The lane's results differ from the serial run because Valkey and SpiceDB, which run as in CI on the host, cannot be reached from inside the lane's network namespace. Files that touch them fail or skip there.

These refusals are console evidence of Redis (6379) and SpiceDB (50051) use. They are **not** the sensor's door judgement, which was lost.

## Phases (this run)

All values MEASURED in ms:

| Phase | ms |
|---|---|
| prep | 7741 |
| pgcopy | 2784 |
| store | 38 |
| index | 2780 |
| prelude | 28277 |
| lanes | 10088063 |
| verify | 43 |
| fresh | 1674946 |
| analysis | 170357 |
| total | 12029507 |

The `proto` wall was 12034561 ms, about 3 h 20 min.

## What went wrong, and what is reported rather than fixed

1. **`analyze_m.py` and `decide_m.py` were OOM-killed.**
   - The kernel logged "Memory cgroup out of memory": analyze_m.py reached about 13.8 GB anon-rss on the 201-file, 10088 s trace.
   - As a result `analyze_m.txt` and `decision.txt` are empty, `merge.py` failed (no `next.txt`), and `scan.py` found no door lines.
   - Fixing this means changing the engine (`analyze_m.py` / `decide_m.py`), which this order forbids, so **I report it**.
   - The doors could only be recovered by rerunning the whole scan, about 3.3 h, with an analysis that fits in 15.7 GiB.
   - The verdict does not depend on the doors: S = 2 < 4 either way.
2. **The first run was killed at about 75 of 201 lane files** by this session's 2-hour background-task limit. Its output is kept at `/srv/scan/formbricks-killed-1`. This run (`formbricks-2`) was started detached with `setsid nohup`, as the coordinator approved.
3. **Docker Hub answered 429 for `authzed/zed:v1.1.1`.** It was retried once after 30 s and the pull succeeded.
4. **Script fixes in the app folder** (dfb2b60), no new step:
   - `formbricks/setup.sh` copies the proxy CA to `/usr/local/share/proxy-ca.crt`, as `rekey/setup.sh` does;
   - it runs the job user's `git checkout` with `GIT_SSL_CAINFO` / `SSL_CERT_FILE` set to that readable copy. The agent CA under `/root` cannot be read by uid 1001.

## E3: the analysis memory check, and the formbricks doors (2026-12-04)

Ordered by the coordinator, inside the E3 scope.

- **Engine.** `harness/lanes/proto` from origin/claude/m0-lanes at d43a728, which has no `harness/lanes/proto` diff from d4f9bddbe. It was extracted into a scratch directory (`/srv/e3b`) with `git archive`, not merged, and its engine code was not changed.
- **Machine.** This container: 4 CPU, 15.7 GiB (MemTotal 16473424 kB), and nothing else running.
- **Measurement.** `/usr/bin/time -v python3 -I <scratch>/analyze_m.py <rec>`, then `decide_m.py <rec> <out>`, each on a fresh copy with its traces unzipped. The outputs and time logs are in `harness/lanes/scan-out/formbricks-e3/`.

| Trace (MEASURED size) | Step | Peak RSS | Wall | Exit |
|---|---|---|---|---|
| Probe, 2 lanes (`/srv/tri/formbricks-probe/out`): trace.out 1587330997 B, trace-wj.out 793110363 B, trace-v2.out 10735381 B | analyze_m.py | **542780 kB** | 2:41.48 | 0 |
| (same) | decide_m.py | **554068 kB** | 2:40.58 | 0 |
| Scan (`/srv/scan/formbricks-2/scan/rec`): trace.out 4268371489 B, trace-p.out 6282853 B | analyze_m.py | **659356 kB** | 12:29.34 | 0 |
| (same) | decide_m.py | **673944 kB** | 11:15.19 | 0 |

**All four runs are under the 4 GB bar.**

For comparison, on the same machine:

| Engine | Probe trace | Scan trace |
|---|---|---|
| b5130012f | OOM-killed at about 13.75 GB | OOM-killed at about 13.75 GB |
| c5c03fc67 | 7909768 kB (analyze) and 7910604 kB (decide) | OOM-killed at 13754616 kB after 3:15 |

**Probe trace, compared with c5c03fc67's outputs** (`cmp`):
- `next.txt` is identical (`wj`).
- `analyze_m.txt` and `decision.txt` differ, and only in one thing: the JOB line (and in decision.txt the trigger list and its counts) now also carry the new E2 trigger `the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)`.
- Every per-file line is identical: the sorted diff is that JOB line only.

### Door files on the scan trace

The scan's lane is one lane with a hold at every file, on 201 files. analyze_m gives **198 of 201 files UNPROVEN, every one of them with a door; 3 are PROVEN**.

Files per door kind (a file can have several):

| Kind | Files | Record |
|---|---|---|
| loopback: the lane's own database | 167 | `connect loopback 127.0.0.1:15432` (162) / `:15433` (68), "R9-1: no own-endpoint exemption" |
| SpiceDB | 84 | `connect job-start port 50051` |
| Valkey / Redis | 53 | `connect job-start port 6379` |
| DNS | 52 | `connect 8.8.4.4:53` and `8.8.8.8:53` |
| unix: the lane proxy socket | 24 | `connect unix /lanes/1/proxy.sock` |
| shmget | 11 | `shmget` |
| unix: the lane database socket | 10 | `connect unix /var/run/postgresql/.s.PGSQL.15432` |

Notes on these counts:
- 64 files have no door except the lane's own database or proxy (loopback 1543x, proxy.sock, the PGSQL socket).
- The scan does not exempt those connections (R9-1).
- The grouping is mine, made from analyze_m's door strings. `scan.py`'s `door_kind` would class 50051, shmget and the 1543x loopback as "other"/"loopback": `harness/lanes/scan-out/formbricks-e3/scan-file-doors.json` holds its kinds per file.

Fail-closed reasons that are not doors, on files that also have doors:
- 37 × `openat under /proc/<pid> magic link`;
- 29 × `openat path holds a newline or unit separator`.

### Job-level doors and triggers on the scan trace

From decision.txt, MEASURED:
- **Lost events:** `sensor lost events: Lost 171 events (and 4 more)`. The scan's trace lost events, so its verdicts were read from an incomplete record.
- **Between files:** `door: sendmsg netlink 20 769 (M3b: not a GETLINK/GETADDR dump)`.
- **Between files:** `fail-closed: openat path holds a newline or unit separator`.
- **Teardown door:** `connect job-start port 50051` (SpiceDB); teardown of lane 1 (R10-2) is `connect inet 127.0.0.1:50051`.
- **FP-1 a:** F24 wrote `/dev/shm/PostgreSQL.527293710`, which a lane-persistent process looked up as any.
- **FP-1 b:** 12 lane-persistent network calls after the pre hold (`connect inet 127.0.0.1:15432`).
- **Trigger counts:** `{"overlap_unproven": 0, "boundaries_failed": 0, "analyze_m": 5, "prelude_teardown_red": 0, "FP-1a": 1, "FP-1b": 1, "FP-1c": 0, "FP-2": 0, "B4": 1}`.
- **Result:** JOB -> WJ.

### What this changes

- formbricks' verdict stands: **does not fit (S = 2 < 4)**.
- It now has doors at both levels, file and job, and they are measured.
- The scan's `scan.json` was not regenerated, because the order changes no `scan.py` input. Its empty door lists are superseded by this section.

## Probe on 5fc18d821 (scan-b, 2026-12-04)

The coordinator ordered this: the six apps are re-measured after each engine step, and E1 (truncated paths) and E2 (the trace end) change the lanes.

**Engine and app folder.**
- **Engine:** `harness/lanes/proto` from claude/m0-lanes 5fc18d821, extracted with `git archive` into the scratch directory `/srv/p5fc`. It is not merged, and no engine file was changed.
- **App folder:** the archive's `formbricks/` was replaced by claude/scan-b's (1c9ba07; the same folder at e7b3feb).

**Run.** `/srv/p5fc/probe-fb.sh`, copied into `harness/lanes/scan-out/formbricks-5fc/probe.sh`:
1. `docker rm -f` of every container, then `formbricks/services.sh`.
2. `formbricks/job.sh`: 12 steps, all exit 0, files 201 201.
3. `APP=formbricks proto_m.sh /srv/tri/formbricks-probe-5fc/out 2`, into a new OUT.

**Measurement.** Peak RSS is `VmHWM`, sampled once a second (`rsspeak.sh`). Machine: this container, 4 CPU, 16087 MiB (`machine.json`). Every number is MEASURED on it.

**Phases** (ms; the proto wall was 2624228 ms):

| prep | pgcopy | store | index | lanes | verify | analysis | wj | total |
|---|---|---|---|---|---|---|---|---|
| 7005 | 2103 | 29 | 7244 | 1031054 | 54601 | 319375 | 1172755 | 2619052 |

**Peak RSS:** analyze_m.py 546908 kB, decide_m.py 558032 kB. Neither was OOM-killed; on b5130012f both were killed at about 13.75 GB.

**Sensor** (`rec/sensor-stop.txt`):
- trace.out: 14489416 records, **lost-lines 0**, wait-status 0;
- trace-v2.out: lost-lines 0;
- **trace end:** no "Z end" trigger in decision.txt.

**next.txt: `wj`.** The probe stops here; the six runs wait for the pin.

**JOB lines and trigger counts.**

decision.txt:

> JOB -> WJ: boundary of slice 2 failed: service fingerprint (canon) differs; service bytes since the file start differ (2 connections in the lane, 2 in the verification) | M6: 123 files unproven (F0: door: connect job-start port 6379)

analyze_m.txt:

> JOB -> WJ: lane 1 runner main exit 1 (prelude or teardown red) | lane 2 runner main exit 1 (prelude or teardown red)

Trigger counts:

```
{"overlap_unproven": 1, "boundaries_failed": 1, "analyze_m": 0, "prelude_teardown_red": 1, "FP-1a": 0, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}
```

**Files.**
- analyze7: 202 files (201 plus the overlap run OF99), **PROVEN 79, UNPROVEN 123**.
- Per file in analyze_m.txt: 79 PROVEN, 122 UNPROVEN, plus OF99 UNPROVEN.
- **Truncated path: 0** (`grep -c truncated`, on both files).

Per-file reasons, grouped by kind (from decision.txt; a file can have several):

| Kind | Files | Record |
|---|---|---|
| SpiceDB | 79 | `door: connect job-start port 50051` |
| Valkey / Redis | 54 | `door: connect job-start port 6379` |
| DNS | 52 | `door: connect 8.8.4.4:53` and `8.8.8.8:53` |
| loopback: the lane's own database (R9-1) | **0** | none in this probe run. The scan's held lane had 167; this run is not a scan, so it has no per-file hold copies. |
| any other reason | 0 | |

**Door files by kind**, per-file lines only, without OF99: SpiceDB 79, Redis 53, DNS 52, the lane's own database (R9-1) 0. There is no job-level door. The job-level triggers are the slice-2 boundary and both lanes' main exit 1.

**Lane reds and their serial check.**
- **97 files are red in their lane:** 46 by message on SpiceDB, 36 on Valkey/Redis, and 15 with other assertion errors.
- The full list is in `harness/lanes/scan-out/formbricks-5fc/lane-reds.txt`: per file, the lane, the counts, the first failure message, WJ, serial-1, serial-2, and the false-red test count.
- **Every one of them is UNPROVEN on a door.**

  | Doors | Files |
  |---|---|
  | DNS + SpiceDB | 45 |
  | Redis | 42 |
  | Redis + SpiceDB | 8 |
  | DNS + Redis + SpiceDB | 2 |

  No lane-red file is PROVEN.
- The 15 "other" messages come from files whose doors are Redis or SpiceDB. For example, `better-auth-recovery-signin` fails with "Unable to store the SSO recovery intent" (Redis), and `forgot-password-sso-hint` fails an expected mail call.
- **Serial check.** Each red test was compared with:
  - this run's WJ (rec/wj, the whole job serially);
  - claude/scan-b's host serial runs serial-1 and serial-2 (`/srv/tri/formbricks/serial-{1,2}`, same app and folder, MEASURED earlier today).

  **In all 97 files, every lane-red or lane-skipped test passes in WJ and in both serial runs: 836 tests. They are false reds of ours, in the lane**: Redis 6379, SpiceDB 50051 and DNS cannot be reached from the lane's network namespace.
- The one file red serially, `integration/management-api.integration.test.ts`, has 2 tests red in every serial run (DNS for example.com, the environment). Its other 6 lane-red tests pass serially and are counted in the 836.
- The job stayed fail-closed. WJ is green apart from the serial reds, and merged.json comes from WJ.

## O1 check (scan-b, 2026-12-05)

**No. MEASURED: unlogged=0 in every job database at every saved hold (formbricks probes on 3 pins); no boundary held.**

Method (MEASURED, read from saved files only, nothing re-run): every `rfp-*.items` file saved under the run folders below. fp2.sh writes one line `<db> <hash> unlogged=<n>` per connectable database, where n = `select count(*) from pg_class where relpersistence='u'` (fp2.sh line 25 at 84942cf, line 31 at 5fc18d821). Boundary verdicts from each run's `out/boundary.json`.

Limit: fp2.sh counts only `relpersistence='u'`. Temp relations (`'t'`) are not counted, and no catalog dump (CAPDUMP) was saved for this app, so `'t'` at a hold is NOT MEASURED. A temp table lives only as long as its session.

| Run (pin) | Saved holds read | unlogged ('u') per job database | Boundary held? |
|---|---|---|---|
| formbricks-probe (E3 pin) | F100 (lane 2, v2) | formbricks_ba_test 0, postgres 0, template1 0 | no |
| formbricks-probe-5fc (5fc18d821) | F100 (lane 2, v2) | same, all 0 | no |
| formbricks-probe-849 (84942cf) | F100 (lane 2, v2) | same, all 0 | no |

Files read: /srv/tri/formbricks-probe{,-5fc,-849}/out/rec/{2,v2}/rfp-F100.items, /srv/tri/formbricks-probe{,-5fc,-849}/out/boundary.json. The serial runs /srv/tri/formbricks/serial-{1,2} have no holds and no rfp files.

So at any saved hold, no boundary or provable cut was held while an unlogged relation existed. No result on these runs changes to "not held" under the fix f96d4c4. The probes saved fingerprints only at F0 and at the lane-2 first file (and v2), not at every reset hold; the boundary at those holds was not held in any run anyway (why: "service fingerprint (canon) differs").

Source read (not a measurement): a grep of the checkout /home/runner/formbricks (no node_modules) for CREATE TEMP/TEMPORARY/UNLOGGED TABLE finds none.

## Probe on 84942cf (scan-b, 2026-12-05)

Coordinator's order: re-run the probe on pin 84942cf (E1-E3 closed), after yourtal and never at the same time as it, and record only the change against 5fc18d821.

**Run.**
- **Engine:** `harness/lanes/proto` from 84942cf, by `git archive` into `/srv/p849`, with claude/scan-b's app folders. No engine file was changed.
- **Same steps as the 5fc18d821 probe:** `docker rm -f`, then `services.sh`, `job.sh` and `APP=formbricks proto_m.sh /srv/tri/formbricks-probe-849/out 2` (new OUT). `/srv/p849/probe849.sh`, copied to `scan-out/formbricks-849/probe.sh`. Nothing else ran on the machine.
- **Pins:** 84942cf is an ancestor of 5fc18d821. Between them, the engine diff is the cap-probe harness only: assign_m.py, fp2.sh, run_lane_m.sh, run_m.sh, scan_app.sh and svcfp.py change, and classes.py and prelude_wj.py are added. `analyze_m.py` and `decide_m.py` are byte-identical (`diff -q` of the two extracts).
- **Machine:** this container, 4 CPU, 16087 MiB.
- **Outputs:** `harness/lanes/scan-out/formbricks-849/`.

**Unchanged against 5fc18d821** (MEASURED, both runs):
- job.sh: 12 steps, all exit 0, files 201 201.
- Lost lines 0 on trace.out and trace-v2.out; no "Z end" trigger.
- Truncated paths 0.
- next.txt `wj`.
- **Both JOB lines have the same text**, apart from the M6 count (below).
- **Trigger counts are identical:** overlap_unproven 1, boundaries_failed 1, prelude_teardown_red 1, B4 1, the rest 0.
- **The boundary result is identical:** slice 2 not held, because the canon fingerprint and the service bytes differ.
- **The file-to-lane assignment is identical** (`assign.txt`, cmp).
- **Lane reds are identical:** the same 97 red keys in decision.json. In the lanes there were 366 failed and 470 skipped tests. WJ has 200 files passed and 1 failed (`management-api`, 2 tests, red serially too), with 1802 tests passed.

**Changed** (MEASURED; 5fc18d821 → 84942cf):

| | 5fc18d821 | 84942cf |
|---|---|---|
| proto wall (ms) | 2624228 | 2562756 |
| lanes / verify / analysis / wj phase (ms) | 1031054 / 54601 / 319375 / 1172755 | 1024970 / 53042 / 308075 / 1130606 |
| prep / pgcopy / store / index (ms) | 7005 / 2103 / 29 / 7244 | 7206 / 1964 / 28 / 7538 |
| peak RSS analyze_m.py / decide_m.py (kB, VmHWM) | 546908 / 558032 | 595252 / 566164 |
| trace.out records | 14489416 | 14493598 |
| PROVEN / UNPROVEN (analyze7, 202 files with OF99) | 79 / 123 | 82 / 120 |
| decision.txt JOB line M6 count | 123 files unproven | 120 files unproven |
| UNPROVEN files by door kind: SpiceDB / Valkey-Redis / DNS | 79 / 54 / 52 | 75 / 54 / 52 |

**Per-file differences: 16 files, all on the SpiceDB (50051) or Redis (6379) door.** From `analyze_m.txt`, per-file lines compared with `scan-out/formbricks-849/cmp.py`.
- **7 went UNPROVEN → PROVEN:** F96, F110, F117, F124, F136, F183 and F188 lost their only door, SpiceDB, and became PROVEN.
- **4 went PROVEN → UNPROVEN:** F8, F19, F115 and F174 gained a SpiceDB door.
- **5 stayed UNPROVEN with a different door set:** F40, F66 and F106 lost SpiceDB, and F51 and F61 gained it.

The analysis code and the assignment are the same at both pins, so these differences come from the two runs' traces, not from the engine diff. Which file's window a SpiceDB or Redis connect falls in varies from run to run. No file changed on DNS. The JOB still goes to WJ.
