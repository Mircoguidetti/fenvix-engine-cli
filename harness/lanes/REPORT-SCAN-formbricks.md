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
