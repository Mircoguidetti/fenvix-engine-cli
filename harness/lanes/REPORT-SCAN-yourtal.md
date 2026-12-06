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

## Cross-lane writes (pgattr/pgwhy)

The coordinator ordered this check on the trace of the probe above. The tools are M0's read-only `pgattr.py` and `pgwhy.py`, from claude/m0-lanes 35244787e. They were extracted with `git archive` into `/srv/m0t` and are unchanged. No code was changed.

**Run conditions.**
- The record directory is `/srv/tri/yourtal-probe-5fc-3/out/rec`. The order's path has no `/out`, so the tools were run on this one.
- The tools ran under `nice -n 19` while the rekey determinism run used the machine. Their output does not depend on time.
- Wall and peak RSS (`/usr/bin/time -v`, MEASURED): pgattr.py 28 s, 537540 kB; pgwhy.py 29 s, 537064 kB.

**How the pids were chosen.** `writers.py` (in scan-out, read-only) lists the lane-1 writers by path class. For each class it gives the first writes and the parent of each writer, from the trace's `F` records. A write here means an `open`/`openat` with a write or create flag. The pids passed to pgwhy are:
- the writers of the paths named in decision.json:
  - `/lanes/1/stats-F128.json`: 23431;
  - `/lanes/1/ps-F127.txt`: 23392;
  - `/lanes/1/bytes-F66.json`: 1010;
  - `/dev/shm/PostgreSQL.297640404`: 1000 and 1013;
  - `base/21637/22669`: 1335 and 18736;
- their parents: 21073 (lane 1's `run_lane_m.sh` bash) and 21848 (lane 1's postgres).

### Findings

1. **What put each charged writer in the job set: pid-number reuse.** analyze_m's job set is keyed by pid number, and the sensor records no exit. `pid_max` is 32768, and pid numbers wrapped 2 times in lane 1 and once in lane 2.
   - 23431, 23392, 1010 and 18736 each entered the job set as real job processes, by a fork from a job pid down from the setpriv exec:
     - 23431 and 1010: in lane 2, windows F135 and F246;
     - 23392 and 18736: in lane 1, windows F0 and F36.
   - Later the same number was forked by a process outside the job:
     - 23431, 23392 and 1010: by 21073, the harness bash, which then exec'd python3;
     - 18736: by 21848, the lane's postgres.
   - pgwhy reports each of these as "in job set". pgattr counts 107 such forks:
     - 71 by `/usr/local/bin/postgres` (bound 15432, the lane's server);
     - the rest by the harness (date, python3, ss, psql, cat), gosu and pg_basebackup.
   - pids 1000, 1013 and 1335 were never job pids. pgwhy shows them "in the job set: False", forked by 21848.
2. **chroot and chdir.** 21848 runs `chroot /lanes/1/pg/img` (ret 0), `chdir /` (ret 0), exec postgres, then `chdir /var/lib/postgresql/18/docker` (ret 0). So for postgres itself, both were applied in the kernel.
   - A backend forked from 21848 inherits that root and cwd, but 21848 is not in the job set, so analyze_m has no cwd for it.
   - A backend whose pid number is a reused job number keeps the cwd of the number's earlier job process, `/home/runner/yourtal/apps/api`. That is how `base/21637/...`, `global/...` and `pg_wal/...` became `/home/runner/yourtal/apps/api/{base,global,pg_wal}/...`.
   - `/dev/shm/PostgreSQL.*` is absolute. Inside the chroot it is `/lanes/1/pg/img/dev/shm`, but the record shows the path as the process saw it.
3. **Who writes the `/lanes/1/*-F<n>` hold files:** short-lived children of 21073, the lane's `run_lane_m.sh` bash, outside the job. Each is forked at the hold, between files, then:
   - exec's python3. pgwhy shows `/usr/local/bin/python3` for the writers of stats-F128 (23431), ps-F127 (23392) and bytes-F66 (1010).

   writers.txt's first ones are 32237 (ps-F0), 32238 (snap-F0), 32239 (ss-F0), 32240 (bytes-F0) and 32241 (stats-F0), all forked by 21073. They are charged only when their number is a reused job number (finding 1).
4. **The lane-2 lookup that analyze_m.py:575 matched.** Example: F134's reason "F128 wrote /lanes/1/stats-F128.json (looked up as any)".
   - `conflict()` (analyze_m.py:487) matches every lookup of kind `any` against every write. A lookup is `any` when `resolve()` (:311) cannot place it: a relative path that is empty, `.` or `..` with no known cwd, or with a dirfd other than AT_FDCWD.
   - So the match is to no path. It is the lookup class `any`, and the printed path is the writer's path.
   - The record analyze_m used is not printed. The candidates are read from the trace in F134's window (lane 2, the `start-F134` statx at t=37672427145561 to `end-F134` at t=37678166776927). The first is pid 23131 (vitest's worker for F134), `statx dirfd 19 path ''` (AT_EMPTY_PATH) at t=37672462424654. Its kind repeats 429 times in the window.
   - Other `any` candidates in the same window:

     | Lookup | pid | Count |
     |---|---|---|
     | `statx dirfd 18 ''` | 22752 | 89 |
     | `newfstatat '.'` with no known cwd | 23163 | 9 |
     | `open '.'` | 23171 | 6 |
     | `openat '.'` | 23271 | 4 |
     | `statx` of an absolute path ending `/node_modules/..` | 23131 | 20 |

   - **So any lane-2 file has an `any` lookup, and every write charged to an earlier lane-1 file makes it UNPROVEN.** Together with finding 1, that explains all 135 lane-2 files.

**For M0 (not changed here):**
- the job set keyed by pid number, without exits or a namespace-aware pid, admits non-job processes whose numbers were job numbers;
- an `any` lookup matches writes made in another lane's private mount namespace.

### pgattr.py output, in full

```
$ python3 pgattr.py /srv/tri/yourtal-probe-5fc-3/out/rec
pid_max 32768; job-set pids 2717; trace not whole: ['a record of no known namespace: P 37659247915516 4026531832 21723 21723 newfstatat -100 0 0 7f6170ba55b0\x1f']
pid number wraps per lane (a fork child number far below the one before): {1: 2, 2: 1}
forks by a process outside the job set whose child number was already in the job set (pid reuse): 107
  lane 1: parent exec /usr/local/bin/postgres -> child exec None: 71
  lane 1: parent exec ? -> child exec /usr/bin/date: 14
  lane 1: parent exec ? -> child exec /usr/local/bin/python3: 11
  lane 1: parent exec ? -> child exec /usr/bin/ss: 3
  lane 1: parent exec /usr/local/bin/python3 -> child exec /usr/bin/psql: 3
  lane 1: parent exec ? -> child exec None: 2
  lane 1: parent exec ? -> child exec /usr/bin/cat: 1
  lane 1: parent exec /usr/local/bin/gosu -> child exec None: 1
  lane 1: parent exec /usr/local/bin/pg_basebackup -> child exec None: 1
  e.g. t=40158768596623 lane 1 parent 21848 (/usr/local/bin/postgres, bound [0, 15432]) forked 22741 (already in the job set), which exec'd None
  e.g. t=40308815241122 lane 1 parent 21848 (/usr/local/bin/postgres, bound [0, 15432]) forked 24424 (already in the job set), which exec'd None
  e.g. t=40351062434087 lane 1 parent 21848 (/usr/local/bin/postgres, bound [0, 15432]) forked 24897 (already in the job set), which exec'd None
  e.g. t=40379666991698 lane 1 parent 21073 (?, bound -) forked 25196 (already in the job set), which exec'd /usr/local/bin/python3
  e.g. t=40379722462796 lane 1 parent 21848 (/usr/local/bin/postgres, bound [0, 15432]) forked 25198 (already in the job set), which exec'd None
  e.g. t=40379745658767 lane 1 parent 21073 (?, bound -) forked 25199 (already in the job set), which exec'd /usr/bin/date
  e.g. t=40512227319604 lane 1 parent 21848 (/usr/local/bin/postgres, bound [0, 15432]) forked 26841 (already in the job set), which exec'd None
  e.g. t=40512252956174 lane 1 parent 21848 (/usr/local/bin/postgres, bound [0, 15432]) forked 26843 (already in the job set), which exec'd None
job-set pids that exec postgres: {}
```

### pgwhy.py output, in full

```
$ python3 pgwhy.py /srv/tri/yourtal-probe-5fc-3/out/rec 23431 23392 1010 1000 1013 1335 18736 21073 21848
== pid 23431: in the job set: True
   23431: forked by job pid 22752 (t=37678429408624)
   22752: forked by job pid 22731 (t=37668646530880)
   22731: the exec after setpriv (t=37668621558028)
   the number 23431 was forked 2 times: [(37678429408624, 22752), (42872795227290, 21073)]
   t=37678429408624 lane 2 window F135: forked by 22752 (job)
   t=37678434560395 lane 2 window F135: exec /opt/node24/bin/node [in job set]
   t=42872795227290 lane 1 window between files: forked by 21073 (not job)
   t=42872795753193 lane 1 window between files: exec /usr/local/bin/python3 [in job set]
== pid 23392: in the job set: True
   23392: forked by job pid 23086 (t=37677960722713)
   23086: forked by job pid 22723 (t=37671086968051)
   22723: forked by job pid 22706 (t=37668608640378)
   22706: the exec after setpriv (t=37668588126096)
   the number 23392 was forked 2 times: [(37677960722713, 23086), (42871611675033, 21073)]
   t=37677960722713 lane 1 window F0: forked by 23086 (job)
   t=42871611675033 lane 1 window between files: forked by 21073 (not job)
   t=42871612036976 lane 1 window between files: exec /usr/local/bin/python3 [in job set]
== pid 1010: in the job set: True
   1010: forked by job pid 1004 (t=38317650669311)
   1004: forked by job pid 22752 (t=38317619144192)
   22752: forked by job pid 22731 (t=37668646530880)
   22731: the exec after setpriv (t=37668621558028)
   the number 1010 was forked 2 times: [(38317650669311, 1004), (41089225780717, 21073)]
   t=38317650669311 lane 2 window F246: forked by 1004 (job)
   t=41089225780717 lane 1 window between files: forked by 21073 (not job)
   t=41089226514629 lane 1 window between files: exec /usr/local/bin/python3 [in job set]
== pid 1000: in the job set: False
   the number 1000 was forked 2 times: [(38317518319998, 21074), (41089051420566, 21848)]
   t=38317518319998 lane 2 window between files: forked by 21074 (not job)
   t=38317519123297 lane 2 window between files: exec /usr/local/bin/python3
   t=41089051420566 lane 1 window F66: forked by 21848 (not job)
== pid 1013: in the job set: False
   t=41089307621363 lane 1 window between files: forked by 21848 (not job)
== pid 1335: in the job set: False
   t=38325862974105 lane 1 window F2: forked by 21848 (not job)
== pid 18736: in the job set: True
   18736: forked by job pid 18732 (t=39830949454370)
   18732: forked by job pid 22723 (t=39830941843950)
   22723: forked by job pid 22706 (t=37668608640378)
   22706: the exec after setpriv (t=37668588126096)
   the number 18736 was forked 2 times: [(39830949454370, 18732), (42510144774467, 21848)]
   t=39830949454370 lane 1 window F36: forked by 18732 (job)
   t=42510144774467 lane 1 window F108: forked by 21848 (not job)
== pid 21073: in the job set: False
== pid 21848: in the job set: False
   t=37660245152746 lane 1 window between files: forked by 21073 (not job)
   t=37660248704279 lane 1 window between files: exec /usr/sbin/chroot
   t=37660249397928 lane 1 window between files: chroot /lanes/1/pg/img ret 0
   t=37660249402806 lane 1 window between files: chdir / ret 0
   t=37660249660686 lane 1 window between files: exec /usr/bin/env
   t=37660249964640 lane 1 window between files: exec /usr/local/bin/gosu
   t=37660252412320 lane 1 window between files: exec /usr/local/bin/postgres
   t=37660265858195 lane 1 window between files: chdir /var/lib/postgresql/18/docker ret 0
```

### writers.py output (lane-1 writers by path class)

```
$ python3 -I writers.py <trace.out of the probe>
pgdir writer pids 1914
  t=37660268248165 pid 21848 open global/pg_control  forked by [('21073', '37660245152746')]
  t=37668138155976 pid 21876 open pg_wal/000000010000000000000005  forked by [('21848', '37660287767281')]
  t=37668179896641 pid 21874 open pg_wal/000000010000000000000005  forked by [('21848', '37660287538949')]
  t=37668185319629 pid 22651 open global/1262  forked by [('21848', '37668184713711')]
  t=37668185607433 pid 22652 open global/6100  forked by [('21848', '37668184828841')]
  t=37668185617795 pid 21871 open global/1262  forked by [('21848', '37660287149430')]
  t=42881654849952 pid 23692 open base/21637/2601  forked by [('21848', '42881648827137')]
  t=42881729211204 pid 23695 open base/21637/2601  forked by [('21848', '42881723007410')]
shm writer pids 1912
  t=37660277100641 pid 21848 open /dev/shm/PostgreSQL.178980724  forked by [('21073', '37660245152746')]
  t=37668185332392 pid 22651 open /dev/shm/PostgreSQL.3110317940  forked by [('21848', '37668184713711')]
  t=37668185635582 pid 22652 open /dev/shm/PostgreSQL.3110317940  forked by [('21848', '37668184828841')]
  t=37668201696827 pid 22657 open /dev/shm/PostgreSQL.3110317940  forked by [('21848', '37668201019113')]
  t=37668224663048 pid 22660 open /dev/shm/PostgreSQL.3110317940  forked by [('21848', '37668223968172')]
  t=37668381968369 pid 22676 open /dev/shm/PostgreSQL.3110317940  forked by [('21848', '37668381188536')]
  t=42881771781378 pid 21871 open /dev/shm/PostgreSQL.3110317940  forked by [('21848', '37660287149430')]
  t=42881774540336 pid 21874 open /dev/shm/PostgreSQL.3110317940  forked by [('21848', '37660287538949')]
hold writer pids 666
  t=38249892394895 pid 32237 openat /lanes/1/ps-F0.txt  forked by [('21073', '38249892278295')]
  t=38249912020777 pid 32238 openat /lanes/1/snap-F0.json  forked by [('21073', '38249911852728')]
  t=38249974852599 pid 32239 openat /lanes/1/ss-F0.txt  forked by [('21073', '38249974683801')]
  t=38250005725360 pid 32240 openat /lanes/1/bytes-F0.json  forked by [('21073', '38250005386469')]
  t=38250027797204 pid 32241 openat /lanes/1/stats-F0.json  forked by [('21073', '38250027601345')]
  t=38251462602506 pid 32298 openat /lanes/1/ps-F1.txt  forked by [('21073', '38251462490191')]
  t=42878902065603 pid 23657 openat /lanes/1/bytes-F133.json  forked by [('21073', '42878901928702')]
  t=42878922939578 pid 23658 openat /lanes/1/stats-F133.json  forked by [('21073', '42878922786934')]
```

## Cross-lane estimate

The coordinator ordered this as a read-only check. **Every number in this section is ESTIMATED:** it comes from scratch code on a saved trace.

**Variants.** M0's scratch diffs from claude/m0-lanes 5ca565b35 (`harness/lanes/scan/crosslane/`), applied to scratch copies under `/srv/xl`. The branch was not touched.
- **scratch-a.diff:** job-set membership is set at every fork, so a child takes its parent's membership. This handles pid reuse.
- **scratch-b.diff:** an fd-relative empty-path lookup is placed on its fd's own open instead of `any`. This is an upper bound.
- **a+b:** both diffs.
- **The base:** 5fc18d821's analyze_m.py, the one this run used.
  - The diffs are against b3439cb's analyze_m.py, which is cmp-identical to 5fc18d821's. Both applied cleanly, b with a 3-line offset after a.

**How it ran.**
- **Records:** the probe's own, `/srv/tri/yourtal-probe-5fc-3/out/rec`, copied by M0's `e3prep.sh` (5ca565b35) to `/srv/xl/w/lanes`.
- **Command:** each variant's `analyze_m.py` on those records, as `est.sh` does. est.sh itself has M0's paths hard-coded, so the same steps were run here with `/srv/xl` paths. The counting script is est.sh's, saved as `count.py`.
- **The boundary is not involved.** analyze_m.py does not read it (its only argument is the lanes directory), so the run's own boundary.json enters only at decide_m.py, which est.sh does not run. The file verdicts below are analyze_m's.
- **Checks:**
  - The base output is cmp-identical to the run's own analyze_m.txt.
  - Each variant used about 595 MB peak RSS and ran in 77-113 s, at `nice -n 19` beside the formbricks re-probe.

**Lane-2 files UNPROVEN** (F134..F268, 135 files; OF133 is the overlap run, shown apart):

| Variant | Lane-2 F files UNPROVEN | OF133 | With a "looked up as any" reason | Lane-1 UNPROVEN |
|---|---|---|---|---|
| branch (5fc18d821) | **135** | UNPROVEN | 135 | 85 |
| a | **135** | UNPROVEN | 135 | 82 |
| b | **29** | PROVEN | 0 | 85 |
| a+b | **29** | PROVEN | 0 | 82 |

**Remaining reasons per lane-2 file, by kind** (a file can have several):

| Kind | branch | a | b | a+b |
|---|---|---|---|---|
| cross-lane write, lane database files (`/dev/shm/PostgreSQL.*`, `apps/api/{base,global,pg_wal}`) as `any` | 136 | 0 | 0 | 0 |
| cross-lane write, harness hold files `/lanes/1/*-F<n>` as `any` | 136 | 0 | 0 | 0 |
| cross-lane write, F0's `/tmp/yt-oidc-meJrYf` as `any` | 136 | 136 | 0 | 0 |
| door Valkey 26379 | 24 | 24 | 24 | 24 |
| door Cerbos 26592 | 8 | 8 | 8 | 8 |

(The counts of 136 include OF133.)

**What the variants show.**
- **a alone removes the lane-database and hold-file writes,** because pid-reused processes are no longer in the job.
  - It leaves F0's real temp-dir write. That is a genuine job write in lane 1's private /tmp, and every lane-2 `any` lookup still matches it, so no lane-2 file moves.
  - a also drops 4 job-level triggers, which came from the same reused pids:
    - the netlink sendmsg, between files and at teardown;
    - the openat path holding a newline, between files and at teardown.
- **b alone removes every `any` lookup in lane 2,** so no cross-lane write matches.
- **Under a+b, 29 lane-2 files stay UNPROVEN, and only on doors:** 21 Valkey only, 5 Cerbos only, 3 both.
  - The files: F134 F135 F136 F140 F143 F144 F145 F147 F148 F150 F151 F152 F153 F154 F159 F160 F167 F170 F173 F176 F191 F209 F217 F218 F220 F226 F228 F230 F258.
  - These are the lane's real reachability doors (Valkey and Cerbos on the host's loopback), not cross-lane writes.
- **JOB line under a+b:**

  > JOB -> WJ: a record of no known namespace: P 37659247915516 4026531832 21723 21723 newfstatat -100 0 0 7f6170ba55b0 | lane 1 runner main exit 1 (prelude or teardown red) | lane 2 runner main exit 1 (prelude or teardown red)

  So the job would still go to WJ.

**Saved:** `harness/lanes/scan-out/yourtal-5fc/crosslane-est/` holds {a,b,ab}-analyze_m.txt.gz and count.py. The base is the run's own analyze_m.txt.gz.

## O1 check (scan-b, 2026-12-05)

**No. MEASURED: unlogged=0 in every job database at every saved hold (yourtal probe on 5fc18d821); no boundary held.**

Method (MEASURED, read from saved files only, nothing re-run): every `rfp-*.items` file saved under the run folders below. fp2.sh writes one line `<db> <hash> unlogged=<n>` per connectable database, where n = `select count(*) from pg_class where relpersistence='u'` (fp2.sh line 25 at 84942cf, line 31 at 5fc18d821). Boundary verdicts from each run's `out/boundary.json`.

Limit: fp2.sh counts only `relpersistence='u'`. Temp relations (`'t'`) are not counted, and no catalog dump (CAPDUMP) was saved for this app, so `'t'` at a hold is NOT MEASURED. A temp table lives only as long as its session.

| Run (pin) | Saved holds read | unlogged ('u') per job database | Boundary held? |
|---|---|---|---|
| yourtal-probe-5fc-3 (5fc18d821) | F0 (lane 1), F134 (lane 2, v2) | postgres 0, template1 0, yourtal 0, yourtal_test_scan 0 | no |

Files read: /srv/tri/yourtal-probe-5fc-3/out/rec/1/rfp-F0.items, .../rec/{2,v2}/rfp-F134.items, /srv/tri/yourtal-probe-5fc-3/out/boundary.json. The runs /srv/tri/yourtal-probe-5fc and -5fc-2 stopped before the engine run and saved no holds.

So at any saved hold, no boundary or provable cut was held while an unlogged relation existed. No result on these runs changes to "not held" under the fix f96d4c4. The probes saved fingerprints only at F0 and at the lane-2 first file (and v2), not at every reset hold; the boundary at those holds was not held in any run anyway (why: "service fingerprint (canon) differs").

Source read (not a measurement): one CREATE UNLOGGED TABLE (watch.<probe>) in packages/db/src/checkpoint-nonce-constraints.test.ts; that is a packages/db test step, not the scanned apps/api step (left_out.txt line 4).

## Re-probe on M0's pin 1e76c8721 (scan-b, 2026-12-05)

The coordinator's order (16:15): re-probe yourtal on M0's current pin, 1e76c87 (claude/m0-lanes). The pin carries 3bf0318's stages, the newline-path fix and NF-1. This is the same probe as the run on 5fc18d821 above. Every number below is MEASURED on this container (4 CPU, 16087 MiB, `machine.json`), unless it says ESTIMATED.

**Engine and app folder.**
- **Engine:** `harness/lanes/proto` from 1e76c8721, extracted with `git archive` into the scratch directory `/srv/p1e7`. No engine file was changed.
- **App folder:** claude/scan-b's `yourtal/` (e7b3feb, b8ac014, fa2249a). 1e76c87 carries no app folder.
  - Against the 5fc run, the one difference is fa2249a, so `files.txt` now counts the two `*.spec.ts` files.

**Run.** `/srv/p1e7/probe.sh` into `/srv/tri/yourtal-probe-1e7-1` (saved as `scan-out/yourtal-1e7/probe.sh`). It is the 5fc script with the engine path and OUT changed. Nothing else ran on the machine. Steps:
1. `docker rm -f` of every container.
2. `yourtal/services.sh`: "Found 29 executable policies", services up.
3. `yourtal/job.sh`: 5 steps, all exit 0.
4. `APP=yourtal proto_m.sh <new OUT> 2`.

**Job steps** (ms; `steps.txt`). `files.txt` reads `269 269`.

| Checkout | Install ffmpeg (F50/F62) | Set up pnpm | Set up Node.js | Install dependencies |
|---|---|---|---|---|
| 3014 | 4354 | 3383 | 27 | 8258 |

**Phases** (ms):

| prep | pgcopy | store | index | lanes | verify | analysis | wj | total |
|---|---|---|---|---|---|---|---|---|
| 25524 | 4299 | 269 | 38405 | 5310226 | 56915 | 246300 | 557589 | 6261300 |

Vitest's own durations:
- lane 1: 134 files, 5240.36 s, 80 files failed;
- lane 2: 136 files, 736.43 s, 28 files failed;
- WJ: 269 files, 507.32 s, all 269 passed.

Lane 1 is long for the same reason as at 5fc: Valkey 26379 cannot be reached from the lane.

**Peak RSS** (`VmHWM`, sampled once a second): analyze_m.py 833264 kB, decide_m.py 846852 kB (5fc: 594828 and 594980).

**Sensor:**

| Trace | Records | Lost lines | Ends with "Z end" |
|---|---|---|---|
| trace.out (lanes) | 5020536 | 0 | yes |
| trace-v2.out | 54050 | 0 | yes |
| trace-wj.out | 4339566 | 0 | yes |

- trace.out and trace-v2.out exited with wait-status 0.
- Truncated paths: 0.

**next.txt: `wj`.** merged.json comes from WJ: "merged: 269 files, 2528 tests, from {'wj': 269}".

**JOB -> WJ reasons** (decision.txt), against 5fc:

| Reason | 1e76c87 | 5fc18d821 |
|---|---|---|
| a record of no known namespace (host ns 4026531832) | yes (`openat`, pid 12265) | yes (`newfstatat`, pid 21723) |
| netlink sendmsg, between files and at teardown (M3b) | **gone** | yes |
| openat path holds a newline, between files and at teardown | **gone** (the newline-path fix) | yes |
| boundary of slice 2 failed: service fingerprint (canon) differs | yes | yes |
| reset hold over bound: lane 1 F0 1082 ms, lane 2 F134 1076 ms | **new** | no |
| FP-1 a: F0 (lane 1) wrote `/tmp/yt-oidc-…`; a lane-persistent process looked it up as any | yes | yes |
| M6: files unproven | 165 | 220 |

- Trigger counts:

  ```
  {"overlap_unproven": 0, "boundaries_failed": 1, "analyze_m": 1, "prelude_teardown_red": 3, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}
  ```

- analyze_m's own JOB line also carries "lane 1 runner main exit 1 (prelude or teardown red)" and the same for lane 2. Each lane's vitest exited 1 (`rec/<n>/main-exit`), because each lane has red files.

**Verdict per file** (the full list is in `scan-out/yourtal-1e7/verdicts.txt`, one line per file with lane, verdict and reasons):

| | PROVEN | UNPROVEN | At 5fc18d821 (PROVEN / UNPROVEN) |
|---|---|---|---|
| lane 1 (F0..F133) | 52 | 82 | 49 / 85 |
| lane 2 (F134..F268) | 52 | **83** | 0 / 135 |
| all 269 | **104** | **165** | 49 / 220 |
| overlap OF133 | PROVEN | | PROVEN |

**Lane 2 UNPROVEN: 83 MEASURED,** against the branch estimate (ESTIMATED): 135 at 5fc18d821, 29 with both fixes.

- The lane database's and the harness's own paths no longer charge lane 2: no lane-2 file names `/dev/shm/PostgreSQL.*`, `apps/api/{base,global,pg_wal}` or `/lanes/1/*`.
- **80 lane-2 files still carry a cross-lane write reason**, from one writer, F0 (lane 1):
  - 77 files: "F0 wrote `ftr-web.secret` / `snapapp-staging-server.jwks.json` / `snapapp-staging-web.jwks.json` (looked up as `node_modules/.pnpm/node_modules`)".
  - 3 files (F135, F136, F176): the same three names "(looked up as )", plus "F0 wrote `/tmp/yt-oidc-Gn9LpG` and its three files (looked up as any)".
  - **54 of the 83 have no other reason.** The other 29 have a door. **So without the relative-name rows, lane 2 would hold 29 UNPROVEN, which is the branch estimate.**

**Why the three relative names: an engine finding for M0, not changed here.**
- F0 creates the files with absolute paths: `openat -100 … /tmp/yt-oidc-Gn9LpG/ftr-web.secret`.
- It removes them with a directory fd: `unlinkat 19 … ftr-web.secret`, where fd 19 is `/tmp/yt-oidc-Gn9LpG` (trace.out, pid 14240).
- The write is kept as the bare name `ftr-web.secret`, not resolved against fd 19. A bare name then matches lane 2's relative lookups.
- The lanes have private mount namespaces, so lane 2 cannot reach F0's `/tmp/yt-oidc-Gn9LpG` either. The "looked up as any" rows are the same FP-1 a pattern as at 5fc.

**Door files by kind** (per-file reasons, without OF133):

| Door | Files (lane 1 / lane 2) | At 5fc |
|---|---|---|
| Valkey 26379 | 96 (72 / 24) | 96 |
| Cerbos 26592 | 24 (16 / 8) | 24 |
| loopback: the lane's own database 15432 (R9-1) | **0** | 6 |
| loopback: another in-lane port (R9-1) | 4 (F0, F4, F6, F32) | 4 |
| the lane's proxy socket (R9-1) | **0** | 2 |
| RustFS 26900, DNS | 0 | 0 |
| files with a network or AF_UNIX door (B4) | 111 | 114 |

**Lane reds and their serial check** (`scan-out/yourtal-1e7/lane-reds.txt`, from `lanereds.py`):
- `lanereds.py` was copied from yourtal-5fc. In 1e76c87, `rec/1/order` is one JSON list, and the copy reads it.
- **108 files are red in their lane:** 80 in lane 1, 28 in lane 2. In total, 659 tests failed and 60 were skipped, the same as at 5fc and as scan-c's scan lane.
- **WJ passed all 108**, and 2528 of 2528 tests overall. So all 719 lane-red or lane-skipped tests are false reds of ours in the lane: Valkey 26379 and Cerbos 26592 are on the host's loopback.
- **No lane-red file is PROVEN.**
- First failure message per red file:

  | Message | Files |
  |---|---|
  | 503 "Rate limiting is unavailable" | 74 |
  | other 503 | 16 |
  | Cerbos | 5 |
  | timeout | 4 |
  | other | 9 |

**Disk:** 19.4 GB free before the run, 18.9 GB after (`df -k`). Before the run I removed my own `/srv/rl5` scratch harness (RL5 is reported, and its changes are in the repo).

**Saved outputs** (`harness/lanes/scan-out/yourtal-1e7/`):
- the analysis and decision: analyze_m.txt.gz, decision.txt, decision.json.gz, verdicts.txt, boundary.txt, next.txt;
- the run's records: phases.txt, assign.txt, merge.txt, proto.txt, steps.txt, files.txt, job-exit.txt, services.txt, machine.json;
- the measurements and their scripts: rss-peak.txt, sensor-stop.txt, lane-reds.txt, lanereds.py, probe.sh, rsspeak.sh.

The run is at `/srv/tri/yourtal-probe-1e7-1`, and its traces are kept.

## Re-probe on M0's pin f048d802f (scan-b, 2026-12-06)

The coordinator's order (2026-12-06 12:32): rerun yourtal's re-probe on M0's pin f048d80, which carries CL-A2, CL-A3, CL-A4 and RH-E5. It is the same probe as on 1e76c8721; only the engine changes. Every number is MEASURED on this container (4 CPU, 16087 MiB), unless it says ESTIMATED.

**Engine and app folder.**
- **Engine:** `harness/lanes/proto` from f048d802f, extracted with `git archive` into `/srv/pf04`, and not changed.
- **App folder:** claude/scan-b's `yourtal/`, the same as the 1e7 run.
- **Probe:** `/srv/pf04/probe.sh`, the 1e7 script with the engine path and OUT changed (saved in `scan-out/yourtal-f04/`). Nothing else ran on the machine.

**Attempts.**
- **`yourtal-probe-f04-1` (12:35): void.** The container had restarted at about 12:32, so tracefs was not mounted. run.log: "sensor died before its first record: … couldn't set RLIMIT_MEMLOCK … tracepoint not found: syscalls:sys_enter_access". The run stopped after its index phase. Its records are in `scan-out/yourtal-f04/failed-f04-1/`.
- **Fix:** I ran the engine's own `prereqs.sh` ("run as root after every container start"): "tracefs 722 events; io_uring_disabled 2; bpftrace v0.20.2; docker 29.9.3". I had started dockerd by hand before that.
- **`yourtal-probe-f04-2` (12:5x): the measured run.**

**Job steps** (ms). `files.txt` reads `269 269`.

| Checkout | Install ffmpeg (F50/F62) | Set up pnpm | Set up Node.js | Install dependencies |
|---|---|---|---|---|
| 3034 | 4379 | 2151 | 32 | 12684 |

**Walls** (ms):

| | f048d802f | 1e76c8721 | 5fc18d821 |
|---|---|---|---|
| serial wall (WJ phase; WJ is the whole job serially) | **675981** | 557589 | 488705 |
| serial, Vitest's own duration (WJ, 269 files) | 617.14 s | 507.32 s | 443.50 s |
| lane wall (lanes phase) | **5327904** | 5310226 | 5267809 |
| lane wall, Vitest lane 1 / lane 2 | 5253.03 s / 709.53 s | 5240.36 s / 736.43 s | 5212.36 s / 670.07 s |
| job wall (proto wall, WJ included) | **6645713** | 6261300 | 6079248 |

Phases (f048d802f):

| prep | pgcopy | store | index | lanes | verify | analysis | wj | total |
|---|---|---|---|---|---|---|---|---|
| 22833 | 4594 | 452 | 3918 | 5327904 | 67132 | **518298** | 675981 | 6645713 |

- The analysis phase grew from 246300 ms (1e7) to 518298 ms.
- **Peak RSS:** analyze_m.py 835732 kB, decide_m.py 862620 kB.
- **Sensor:**

  | Trace | Records | Lost lines | Ends with "Z end" |
  |---|---|---|---|
  | trace.out | 5254535 | 0 | yes |
  | trace-v2.out | 56430 | 0 | yes |
  | trace-wj.out | 4417698 | 0 | yes |

  Both exited with wait-status 0. Truncated paths: 0.

**next.txt: `wj`.** merged.json comes from WJ: "merged: 269 files, 2528 tests, from {'wj': 269}".

**Every JOB -> WJ reason** (decision.txt):
1. boundary of slice 2 failed: service fingerprint (canon) differs
2. FP-1 a: F0 (lane 1) wrote `/home/runner/yourtal/node_modules/.vitest-cache/003c881de44f41fbf85f22c45fca8889fc7aae77`; a lane-persistent process looked it up as `/home/runner/yourtal/node_modules/.vitest-cache`
3. M6: 269 files unproven (F0: door: connect job-start port 26379 | door: connect job-start port 26592 | door: connect loopback 127.0.0.1:43623 (R9-1) | door: lane 1 tainted by a door attempt (CL-A4): connect job-start port 26379)

analyze_m's own JOB line: "lane 1 runner main exit 1 (prelude or teardown red) | lane 2 runner main exit 1 (prelude or teardown red)".

Trigger counts:

```
{"overlap_unproven": 0, "boundaries_failed": 1, "analyze_m": 0, "prelude_teardown_red": 1, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}
```

Against 1e7:
- **Gone:** the record in the host's namespace; the two "reset hold over bound" reasons (RH-E5); the FP-1 a on `/tmp/yt-oidc-…`, now named on `.vitest-cache` instead.
- **Kept:** the slice-2 fingerprint.

**PROVEN and UNPROVEN per lane** (the full list is in `scan-out/yourtal-f04/verdicts.txt`):

| | PROVEN | UNPROVEN | 1e76c8721 | 5fc18d821 |
|---|---|---|---|---|
| lane 1 (F0..F133) | **0** | **134** | 52 / 82 | 49 / 85 |
| lane 2 (F134..F268) | **0** | **135** | 52 / 83 | 0 / 135 |
| all 269 | 0 | 269 | 104 / 165 | 49 / 220 |
| overlap OF133 | PROVEN | | PROVEN | PROVEN |

**Lane 2: 135 UNPROVEN,** against 83 at 1e76c8721 and CL-A2's estimate of about 29 (ESTIMATED).

**Every UNPROVEN reason, grouped** (files per reason, lane 1 / lane 2; a file can have several):

| Reason | Files | Lane 1 | Lane 2 |
|---|---|---|---|
| **CL-A4: "lane N tainted by a door attempt": connect job-start port 26379** | 269 | 134 | 135 |
| **F0 (lane 1) wrote `node_modules/.vitest-cache/<hash>`, looked up as the same path** | 135 | 0 | 135 |
| **overlap OF133 wrote `node_modules/.vitest-cache/<hash>`** | 135 | 0 | 135 |
| door: Valkey 26379 | 96 | 72 | 24 |
| door: Cerbos 26592 | 24 | 16 | 8 |
| door: loopback (R9-1), F0, F4, F6, F32 | 4 | 4 | 0 |
| F0 wrote `/tmp/yt-oidc-tVgh0b` and its 3 files (looked up as any), F135 only | 1 | 0 | 1 |
| CL-A2's bare names (`ftr-web.secret`, the two `.jwks.json`) | **0** | 0 | 0 |

**Files whose reasons are only the new ones:**
- **lane 1: 52 files have CL-A4 and nothing else.** At 1e7 those were the 52 PROVEN.
- **lane 2: 106 files have CL-A4 and the `.vitest-cache` writes and nothing else.**

  The other 29 lane-2 files have a Valkey or Cerbos door. That is the 29 of CL-A2's estimate.

**CL-A2 worked:** the three dirfd-relative bare names are gone from every lane-2 file. Two new causes replace them. Both are reported here and not changed (no engine changes).

1. **CL-A4 taints every file after a lane's first door attempt.**
   - In each lane, the first file makes a Valkey 26379 attempt: F0 in lane 1, and in lane 2 the first lane-2 file.
   - Valkey and Cerbos listen on the host's loopback, which the lane cannot reach. So every attempt is refused, and every file of the lane is tainted "from that attempt to the lane's end".
   - On yourtal, that is all 269 files.
2. **`node_modules/.vitest-cache/<hash>` is charged across lanes.**
   - F0 (lane 1) and the overlap run OF133 write Vitest's transform cache, and every lane-2 file looks up the same paths.
   - The trace shows both lanes' mount namespaces opening them: for `…/01c4ee8b…`, 325 records in 4026532600 and 362 in 4026532641.
   - The lanes have private mount namespaces, the same situation as CL-A2's case.
   - **The traffic is the same at 1e76c8721:** 698935 trace lines name `.vitest-cache` in each run. But 1e7's analysis charged none of it (0 lines in analyze_m.txt, against 136 at f048d80). So the change is in the engine's rule between the two pins (CL-A3 or CL-A4), not in the app.

**Lane reds** (`scan-out/yourtal-f04/lane-reds.txt`):
- 108 files are red in their lane (80 / 28), with 659 tests failed and 60 skipped, the same as 1e7 and 5fc.
- WJ passed all 108, and 2528 of 2528 tests overall.
- **Lane-red files that are PROVEN: 0.**

**Disk:** 17.2 GB free before the run, 16.6 GB after.

**Saved outputs** (`harness/lanes/scan-out/yourtal-f04/`):
- the analysis and decision: analyze_m.txt.gz, decision.txt, decision.json.gz, verdicts.txt, boundary.txt, next.txt;
- the run's records: phases.txt, assign.txt, merge.txt, proto.txt, steps.txt, files.txt, job-exit.txt, services.txt, machine.json;
- the measurements and their scripts: rss-peak.txt, sensor-stop.txt, lane-reds.txt, lanereds.py, probe.sh, rsspeak.sh;
- the void attempt's records: `failed-f04-1/`.

The runs are `/srv/tri/yourtal-probe-f04-2` (measured) and `/srv/tri/yourtal-probe-f04-1` (void). Their traces are kept.
