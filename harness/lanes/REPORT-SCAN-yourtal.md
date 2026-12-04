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
