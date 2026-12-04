# Provability scan: yourtal

The order is specs/20261204-scan-parallel.md, which amends specs/20261203-provability-scan.md, and the coordinator's amendment A2 (scan yourtal now).

- **Lane:** scan-c.
- **Engine:** claude/m0-lanes **b5130012f**, merged into scan-c as ad1b468. `git diff b5130012f -- harness/lanes/proto ':!harness/lanes/proto/*/*'` prints nothing.
- **App folder:** `harness/lanes/proto/yourtal/`, copied unchanged from claude/scan-b dfb2b60cb (4059884).
- **Coordinator's note:** M0's 26432 guard passed 7/7 on b5130012f, so the scan counts as a run.

**Verdict: does not fit, S = 1, with 0 of 268 cuts provable. The scan lane also failed to reproduce the serial run (659 of 2528 tests failed in the lane, 0 in the serial). The door analysis was OOM-killed again, so the doors are UNKNOWN. Not counted.**

## Subject and machine

- **App:** yourtal 667432c, the "apps/api (live PDP boot check)" step of integration.yml (:331-335). That step is `vitest run` in apps/api, against the fixed database `yourtal_test_scan`. There are 269 test files. The config sets fileParallelism false, so the configured arm is the per-file arm.
- **Services:** the job's services, at the CI digests:
  - Postgres 18.6-alpine on 26432 (JOBPGPORT);
  - RustFS on 26900;
  - Valkey 9.1.2 on 26379;
  - Cerbos 0.55.0 on 26592.
- **Node:** 24.22.3 (`.nvmrc` = 24). **pnpm:** from packageManager.
- **Vitest:** 5.0.5. This version is proven, so no port check was needed.
- **Machine:** the container that made every number below has 4 CPUs (Intel Xeon @ 2.30GHz) and 15.7 GiB RAM (MemTotal 16473424 kB). It is a correctness machine; no speed claim is made. The container had rebooted just before this run, and I reran prereqs.sh and setup.sh.

## The runs

- **Configured serial** (serial.sh): exit 0. Test files 269. Tests 2528 passed of 2528: 0 skipped, 0 todo, 0 failed. Wall **386.047 s**, MEASURED. The app is not voided.
- **Scan run** (`APP=yourtal scan_app.sh 1/1 /srv/scan-c/yourtal-1`, new and empty OUT, detached): it ended with "scan_app 1/1 done" after 200 min 38.5 s, MEASURED. Phase walls in ms, MEASURED: prep 18566, pgcopy 5329, store 91, index 19798, prelude 36792, lanes 7889213, verify 45, fresh 3387830, analysis 211852, total 11597370.
- **Scan lane test results** (rec/1/results.json, MEASURED): 2528 tests, of which 1809 passed, **659 failed** and 60 skipped. The failures are in 102 files. By first failure message:
  - 269: `503 "Rate limiting is unavailable, so this request cannot be served."`;
  - 238: `Test timed out in 20000ms`;
  - 39: `expected false to be true`;
  - 20 + 13 + 6: `expected 503 to be 200 / 401 / < 300`;
  - 20: `ServiceUnavailableException: authorizatio…` (the PDP).
- **Why the lane fails (my reading, not proven by a separate check):**
  - The lane runs in its own network namespace (run_m.sh `unshare -n`), and run_lane_m.sh proxies only the job's Postgres port (proxy.py on JOBPGPORT).
  - Valkey (26379), Cerbos (26592) and RustFS (26900) listen on the host's loopback, which the lane cannot reach.
  - The 503 "Rate limiting is unavailable" (Valkey) and the PDP ServiceUnavailable (Cerbos) are what the app returns when those are down. The 20 s timeouts would follow from that too.
  - The serial run, on the host, reaches all four services.
- **Unflushed holds:** 1 (hold 68).
- **Sum of per-file times** in the scan lane (holds excluded): **5814.305 s**, MEASURED. The longest file is `oidc.e2e.test.ts` at 571.222 s. The next are store-listing.routes.boot 214.021, rate-limit.service 181.581, auth.service 175.153 and god-consent.e2e 151.841.
- **Per-file cost:** 5814.305 / 386.047 = **15.061**, MEASURED. This is a broken-lane number, inflated by the timeouts. It does not measure the engine's per-file cost for a working lane.

## Point 5 fields

- **Provable cuts:** **0 of 268**.
  - 262 fail with "service fingerprint (canon) differs". The differing relations are in identity.\*, oidc.\*, pgboss.\* and platform.sim_outbox, plus the service bytes since the file start and the unflushed hold 68 in the window.
  - 4 fail with "fresh-at-k did not reach the reset hold", at k = 3, 13, 46 and 59.
  - The per-cut reasons are in `harness/lanes/scan/yourtal/scan.json`.
- **Largest S:** **1**, with no cuts. The longest slice is the whole run, 5814.305 s. MEASURED, scan lane, broken as above.
- **Ceiling:** **0.07**, ESTIMATED, from 386.047 / (5814.305 × 15.061). This is not meaningful while the lane cannot reach three of the job's four services.
- **Door files and job-level doors: UNKNOWN, not "none".** analyze_m.py and decide_m.py were both killed by the memory-cgroup OOM killer (`analysis-killed.txt`), so analyze_m.txt and decision.txt are empty. The empty `file_doors` and `job_doors` in scan.json are not a result.
- **Status:** scan.py says `does not fit (S < 4)`. Not counted, and the confirming run (point 6) does not apply. Because the lane did not reproduce the serial, I would not take S = 1 as yourtal's real answer either.

## Analysis memory peak (MEASURED)

The machine has 15.7 GiB RAM and 4 CPUs.

| process | peak | source |
|---|---|---|
| analyze_m.py | 13790016 kB anon-rss when killed | kernel OOM line |
| analyze_m.py | VmHWM 13336916 kB, last sample before the kill | sampler, every 2 s |
| decide_m.py | 13794220 kB anon-rss when killed | kernel OOM line |
| decide_m.py | VmHWM 12919964 kB, last sample | sampler |
| scan.py | VmHWM 77060 kB | sampler |
| machine | lowest MemAvailable 1906896 kB | sampler |

The sampler is `/proc/<pid>/status` VmHWM, polled every 2 s by a script outside the repository, and its output is `mem-peak.txt`. Both analysis processes were still growing when the kernel killed them, so their true need is higher than what is shown. The index phase reports 316860 hard-link names and 30436 symlinks.

## Lost counts (D5-4)

These are `grep -c '^Lost'`, MEASURED, on every trace kept in rec (`lost.txt`):

| file | Lost lines |
|---|---|
| rec/trace.err | 0 |
| rec/trace.out (main lane) | 0 |
| rec/trace-p.out (prelude) | 0 |

## Needs (for the engine, which I did not change)

1. **The lane reaches only Postgres.** yourtal's job also needs Valkey, Cerbos and RustFS. Until the lane can reach those services (or lane copies of them), yourtal's lane run does not reproduce its serial run, and its cuts say nothing about the app. This would hit any app whose tests use a non-Postgres service.
2. **The analysis needs more than about 13.8 GB.** analyze_m.py and decide_m.py were OOM-killed on a 16 GB machine here, as they were for unitae. The door half of the scan cannot be done for these two apps on this machine.

## Files

- `harness/lanes/scan/yourtal/`: scan.json, phases.txt, lost.txt, mem-peak.txt, analysis-killed.txt.
- The run: /srv/scan-c/yourtal-1 (log /srv/scan-c/yourtal-1.log). It is local to this container.

## Probe on 5fc18d821 (scan-b, 2026-12-04)

The text above is scan-c's report, copied unchanged from claude/scan-c e7db760d. This section is scan-b's. The coordinator ordered it: re-scan where the lanes change, with the same probe as formbricks.

**Engine and app folder.**
- **Engine:** `harness/lanes/proto` from claude/m0-lanes 5fc18d821, extracted with `git archive` into the scratch directory `/srv/p5fc`. No engine file was changed.
- **App folder:** claude/scan-b's `yourtal/` (e7b3feb, plus b8ac014 for tri.sh and job.sh), which takes scan-c's job.

**Run.** The run was `/srv/p5fc/probe-yt3.sh` into `/srv/tri/yourtal-probe-5fc-3`. The script is saved as `harness/lanes/scan-out/yourtal-5fc/probe.sh`. Steps:
1. `docker rm -f` of every container.
2. An untimed first checkout, needed because Cerbos mounts the checkout's policies.
3. `yourtal/services.sh`: "Found 29 executable policies", services up.
4. `yourtal/job.sh`: 5 steps, all exit 0.
5. `APP=yourtal proto_m.sh <new OUT> 2`.

**Attempts before this run.** This was the third attempt. Neither earlier attempt reached proto_m.sh.
- `yourtal-probe-5fc`: Docker Hub answered 429 (rate limit) on the postgres:18.6 pull. All four images pulled on one retry after 30 s.
- `yourtal-probe-5fc-2`: "Cerbos unhealthy". The container had no yourtal checkout yet, so Cerbos's policy and config mounts were empty.
  - The fix is in the app folder only: `tri.sh firstco()`, an untimed first checkout when `infra/cerbos/config.yaml` is missing (b8ac014).

**Measurement.** Peak RSS is `VmHWM`, sampled once a second (`rsspeak.sh`). Machine: this container, 4 CPU, 16087 MiB (`machine.json`). Every number below is MEASURED on it.

**Job steps** (ms; `steps.txt`):

| Checkout | Install ffmpeg (F50/F62) | Set up pnpm | Set up Node.js | Install dependencies |
|---|---|---|---|---|
| 3310 | 3889 | 4589 | 25 | 8336 |

- **Gap: the apt cache was not cold.** The ffmpeg step took 3.9 s because its .debs were still in apt's cache from an earlier attempt (`apt-get purge` keeps them).
  - That step is therefore a warm-cache time in this probe, not a fresh runner's.
  - `job.sh` has run `apt-get clean` after the purge since b8ac014, so later runs download.
- **Files: 267 against 269. The 267 was our counting bug.**
  - `files.txt` reads `267 267`. Both counts used `grep -c '\.test\.'`, which misses the two `*.spec.ts` files that vitest runs:
    - `src/shared/ledger-client/ledger-client.contract.spec.ts`;
    - `src/shared/voucher-client/voucher-client.contract.spec.ts`.
  - The lanes ran all 269 files (`assign.txt`, `rec/1/order`), and WJ ran 269.
  - **scan-c's 268 cuts are the 268 gaps between 269 files, so the two agree.**
  - The fix is in the app folder only: the count now takes `\.(test|spec)\.` (fa2249a). This run predates it.

**Phases** (ms; proto wall 6082748 ms):

| prep | pgcopy | store | index | lanes | verify | analysis | wj | total |
|---|---|---|---|---|---|---|---|---|
| 24039 | 4961 | 26 | 14383 | 5267809 | 52356 | 214050 | 488705 | 6079248 |

**The lanes phase is long because of lane 1.** Vitest's own durations, from each console.txt:

| Run | Files | Duration | Tests |
|---|---|---|---|
| lane 1 | 134 (F0..F133) | **5212.36 s** | 554 failed, 974 passed, 54 skipped |
| lane 2 | 136 (OF133 plus F134..F268) | 670.07 s | 105 failed, 840 passed, 6 skipped |
| WJ (all 269 files) | 269 | 443.50 s | 2528 passed |

- In lane 1, each Valkey-backed request waits on ioredis retries and test timeouts (ECONNREFUSED 127.0.0.1:26379, 954 lines in console.txt at file F70).
- So the lane takes more than 11 times WJ's whole-job time.

**Peak RSS:** analyze_m.py 594828 kB, decide_m.py 594980 kB. Neither was OOM-killed. On b5130012f, scan-c's analysis was killed at about 13.8 GB.

**Sensor:**

| Trace | Records | Lost lines | Ends with "Z end" |
|---|---|---|---|
| trace.out (lanes) | 5173687 | 0 | yes |
| trace-v2.out | 52905 | 0 | yes |
| trace-wj.out | (not counted) | 0 (`zgrep -c '^Lost'`) | yes |

- trace.out and trace-v2.out exited with wait-status 0 (`sensor-stop.txt`).
- No E2 trigger.
- **Truncated path: 0** (`grep -c truncated` on analyze_m.txt and decision.txt).

**next.txt: `wj`.** The probe stops here.

**JOB lines.** decision.txt and analyze_m.txt carry the same JOB line:

> JOB -> WJ: a record of no known namespace: P 37659247915516 4026531832 21723 21723 newfstatat -100 0 0 7f6170ba55b0 | between files door: sendmsg netlink 20 769 (M3b: not a GETLINK/GETADDR dump) | between files fail-closed: openat path holds a newline or unit separator | teardown door: sendmsg netlink 20 769 (M3b: not a GETLINK/GETADDR dump) | teardown fail-closed: openat path holds a newline or unit separator | boundary of slice 2 failed: service fingerprint (canon) differs | FP-1 a: F0 (lane 1) wrote /tmp/yt-oidc-meJrYf; a lane-persistent process looked it up as any | M6: 220 files unproven (F0: door: connect job-start port 26379 | door: connect job-start port 26592 | door: connect loopback 127.0.0.1:33387 (R9-1: no own-endpoint exemption))

Trigger counts:

```
{"overlap_unproven": 0, "boundaries_failed": 1, "analyze_m": 5, "prelude_teardown_red": 1, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}
```

The 5 analyze_m triggers, in the order above:
1. one record in the host's namespace (4026531832);
2. a netlink sendmsg between files;
3. the same netlink sendmsg at teardown;
4. an openat path holding a newline, between files;
5. the same at teardown.

**Files.**
- 269 files plus the overlap run OF133 (PROVEN). **PROVEN 49, UNPROVEN 220** of the 269.
- analyze7's own line counts 270 entries, with 221 unproven, because it includes OF133.

Per-file reasons, grouped by kind (from `decision.json`; a file can have several):

| Kind | Files | Record |
|---|---|---|
| Valkey | 96 | `door: connect job-start port 26379` |
| Cerbos | 24 | `door: connect job-start port 26592` |
| RustFS | 0 | (port 26900: none) |
| DNS | 0 | none |
| loopback: the lane's own database (R9-1) | **6** | `door: connect loopback 127.0.0.1:15432`: F47, F57, F72, F97, F129, F133 |
| loopback: another in-lane port (R9-1) | 4 | `127.0.0.1:33387`, `43687`, `33467`, `37749`: F0, F4, F6, F32 |
| the lane's proxy socket (R9-1) | 2 | `connect unix /lanes/1/proxy.sock`: F57, F67 |
| cross-lane writes | **135** | every lane-2 file, F134..F268 (see below) |
| any other reason | 0 | |

**Door files by kind**, per-file lines only, without OF133:

| Door | Files |
|---|---|
| Valkey | 96 |
| Cerbos | 24 |
| the lane's own database (R9-1) | 6 |
| other loopback (R9-1) | 4 |
| proxy.sock | 2 |
| RustFS | 0 |
| DNS | 0 |

114 files have a network or AF_UNIX door (B4). No job-level door: the job-level triggers are the five above, the slice-2 boundary and FP-1 a.

**The cross-lane writes: an engine finding for M0, not fixed here.** All 135 lane-2 files are UNPROVEN by analyze_m.py:575, the rule "an earlier file in another lane wrote a path that this file looked up". The paths named are each lane's own:
- `/dev/shm/PostgreSQL.<n>`: the lane database's shared memory;
- `/home/runner/yourtal/apps/api/{base,global,pg_wal}/...`: the lane database's data-directory files, with relative paths resolved against the test's directory, apps/api;
- `/lanes/1/{ps,stats,bytes,snap,ss}-F<n>.*`: the harness's own hold files;
- `/tmp/yt-oidc-meJrYf`: F0's temp dir.

Lane-1 files are charged with them (F0, F46, F53, F54, F56, F57, F64, F66, F67, F70, F71, F96, F108, F127, F128, F132). Lane 2 "looked them up as any".

The lanes have private mount namespaces, so lane 2 cannot reach a path lane 1 wrote. Without this rule, 106 of those 135 files would have no other reason. This probe does not show whether the cause is the lane database's and the harness's writes being charged to a file window, or the path resolution. It is reported, not changed (no engine changes).

**Lane reds and their serial check.**
- **108 files are red in their lane:** 80 in lane 1, 28 in lane 2.
  - 102 have failed tests; 6 have skipped tests only.
  - In total, 659 tests failed and 60 were skipped. These match scan-c's scan lane on b5130012f exactly (659 failed, 60 skipped, 102 files with failures).
- The full list is in `harness/lanes/scan-out/yourtal-5fc/lane-reds.txt`, from `lanereds.py`. Per file, it gives the lane, the counts, WJ, the door kinds and the first failure message.
- **Every lane-red file is UNPROVEN, and every one has a Valkey or Cerbos door. No lane-red file is PROVEN.**
- First failure message per red file:

  | Message | Files |
  |---|---|
  | 503 "Rate limiting is unavailable" (Valkey) | 74 |
  | other "expected 503" assertions | 16 |
  | Cerbos "authorization could not be evaluated" / "should be allowed" | 10 |
  | timed out after 20000 ms | 4 |
  | other | 4 |

- **Serial check.**
  - This run's WJ (`rec/wj`, the whole job serially, the source of merged.json) passed all 269 files: 2528 tests passed, 0 failed, 0 skipped.
  - scan-c's configured serial on b5130012f (`serial.sh`, same app folder) also passed 2528 of 2528.
  - So **all 719 lane-red or lane-skipped tests, in all 108 files, pass serially. They are false reds of ours, in the lane**: Valkey 26379 and Cerbos 26592 listen on the host's loopback, which the lane's network namespace cannot reach.
  - No host single-file serial runs were needed: no lane-red file is red in WJ or in scan-c's serial run.
- The job stayed fail-closed: WJ is green, and merged.json comes from WJ ("merged: 269 files, 2528 tests, from {'wj': 269}").

**Saved outputs** (`harness/lanes/scan-out/yourtal-5fc/`):
- the analysis and decision: analyze_m.txt.gz, decision.txt, decision.json.gz, boundary.txt, next.txt;
- the run's records: phases.txt, assign.txt, merge.txt, proto.txt, steps.txt, files.txt, job-exit.txt, services.txt, machine.json;
- the measurements and their scripts: rss-peak.txt, sensor-stop.txt, lane-reds.txt, lanereds.py, probe.sh, rsspeak.sh.

The run itself is at `/srv/tri/yourtal-probe-5fc-3`, local to this container. Its traces are kept.
