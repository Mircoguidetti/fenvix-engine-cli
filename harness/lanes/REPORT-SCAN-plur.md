# Provability scan: plur

The order is specs/20261204-scan-parallel.md, which amends specs/20261203-provability-scan.md (points 2-5; point 6 does not apply). Lane: scan-c. Base: claude/m0-lanes 920d27d.

**Verdict: does not fit. S = 3, and there are doors. Not counted.**

## Subject and machine

- **App:** plur 8a64cfd, the core-pglite project, the 11 Postgres-server files `packages/core/test/postgres-*.test.ts`. `PLUR_TEST_POSTGRES_URL` points at the lane's database `plur_test`.
- **CI image:** `pgvector/pgvector:pg16` (ci.yml:80-81), passed through pgcopy.sh. No version was substituted.
- **Node:** 24, which is one entry of the job's matrix [22, 24, 26].
- **pnpm:** 9.
- **Vitest:** 4.1.1, as installed. 4.1.1 had no port check, so I ran the 7-fixture check on it first (`harness/lanes/proto/toy/run_all.sh`): **7/7 PASS**, MEASURED. The result is `harness/lanes/scan/port/check-4.1.1.txt`.
- **Machine:** the container that made every number below has 4 CPUs (Intel Xeon @ 2.30GHz) and 15.7 GiB RAM (MemTotal 16473424 kB). It is a correctness machine; no speed claim is made.

## The runs

- **Configured serial** (serial.sh): exit 0. Test files 11 passed of 11. Tests 122 passed of 122: 0 skipped, 0 todo, 0 failed. Wall **16.372 s**, MEASURED. The app is not voided.
- **Scan run** (`APP=plur scan_app.sh 1/1`: C1 prelude, one lane, ARM=perfile, fresh-at-k for k = 1..10): every phase completed. Phase walls in ms, MEASURED: prep 314, pgcopy 1793, prelude 26219, lanes 85508, fresh 58867, analysis 38113.
- **Unflushed holds:** none.
- **Sum of per-file times** in the scan lane (holds excluded): **19.949 s**, MEASURED.
- **Per-file cost:** 19.949 / 16.372 = 1.218, MEASURED.

### Per-file times (scan lane, per-file arm, MEASURED)

| key | file | s |
|---|---|---|
| F0 | postgres-adapter.test.ts | 4.534 |
| F1 | postgres-recall-parity.test.ts | 3.996 |
| F2 | postgres-cold-start.test.ts | 1.278 |
| F3 | postgres-multi-writer.test.ts | 2.055 |
| F4 | postgres-recall-quality.test.ts | 1.499 |
| F5 | postgres-recall-pushdown.test.ts | 2.133 |
| F6 | postgres-bm25-pushdown.test.ts | 0.801 |
| F7 | postgres-auto-embed.test.ts | 1.000 |
| F8 | postgres-close.test.ts | 0.683 |
| F9 | postgres-primary-store.test.ts | 1.042 |
| F10 | postgres-inject-store-candidates-1913.test.ts | 0.928 |

## Point 5 fields

- **Provable cuts:** 3 of 10, at k = 2, 4 and 8. All the others are unprovable.
  - Some fail because the catalog relations differ (pg_attribute, pg_class, pg_namespace, ...), and the read-set rule takes a catalog relation as doubt.
  - Some fail because the per-schema tables a file creates (`plur_parity_*`, `plur_close_*`, `plur_recall_pushdown`, `plur_inject_store_1913`) differ.
  - The rest fail because the service bytes since the file start differ.
  - The per-cut reasons are in `harness/lanes/scan/plur/scan.json`.
- **Largest S:** **3**, with cuts [2, 8]. The longest slice is 8.765 s against a total of 19.949 s, and the cap is 1.5 × 19.949 / 3 = 9.975 s. MEASURED, scan lane.
- **Ceiling:** **1.87**, ESTIMATED, from 16.372 / (8.765 × 1.218).
- **Door files:** F1, F3, F4, F5 and F9, all with the same door: `connect job-start port 33627`.
  - **Kind:** scan.py's door_kind() puts it in "other". Port 33627 is this container's agent egress proxy (`HTTPS_PROXY=http://127.0.0.1:33627`, owned by the agent process). plur's scripts set `NODE_USE_ENV_PROXY=1` so the BGE embedder can download from huggingface.co, so Node's fetch goes through this proxy.
  - **Effect:** the door is an outbound HTTPS (network) door to huggingface.co. On a GitHub runner it would be a direct connection to huggingface.co.
  - No host was refused, so the order's 30-second retry was not needed.
- **Job-level doors:** none, from scan.py's prelude and teardown door lines. The job's WJ triggers are not doors, but I list them here:
  - `prelude fail-closed: statx truncated path`;
  - `FP-1 a: F0 wrote /tmp/plur-parity-fBDJsY; a lane-persistent process looked it up as any`.
- **Status:** `does not fit (S < 4); doors also present`. The app is not counted, and the confirming run (point 6) does not apply.

## Found by this first run (the order: "your first run is also their test")

1. **Our scripts: missing proxy CA (fixed, 5e85ef4).** plur/setup.sh and capir/setup.sh never installed `/usr/local/share/proxy-ca.crt`, which their Node steps read. Now they do, the same way as rekey/setup.sh. The CA belongs to the container's egress proxy, not to CI, so no CI step was invented.
2. **Our scripts: scan without a serial time (fixed, 3767db6).** Run 1's serial run failed: Docker Hub refused the `pgvector/pgvector:pg16` pull with `429 Too Many Requests`. scan_app.sh still went on to call scan.py without the serial wall, and scan.py crashed (IndexError). scan_app.sh now refuses the scan when the configured serial did not run. Run 1 is discarded.
3. **Our scripts: the door analysis crashed (fixed, 53e82f9).** In run 2, analyze_m.py `resolve()` raised IndexError on an absolute path ending in `/..`. analyze_m and decide_m then wrote no file doors and no decision, so run 2's empty door list was not a real result.
   - The fix makes such a path match any file. That is conservative: it can only add doors or unproven files.
   - Run 2's scan.json is kept as `scan/plur/scan-run2.json`. Its numbers, MEASURED: serial 18.632 s (122/122, 0 skipped); S = 2 with cuts [4]; provable cuts at k = 3, 4 and 8.
   - Run 3, this report, is the run of record.
4. **Not fixed, because it is in the engine (the order forbids engine changes): lane Postgres trusts loopback.**
   - In both scan runs, one test failed inside the scan lane: F9 `postgres-primary-store.test.ts`, "fails loudly rather than skipping when the database is misconfigured". The lane run was 121 passed and 1 failed of 122; the serial run had 122 of 122 green.
   - Cause: the lane's Postgres runs with the image's own `pg_hba.conf`, which has `host all all 127.0.0.1/32 trust`. The lane proxy (proxy.py) connects to it from 127.0.0.1, so a wrong password still gets in.
   - In CI, and in the serial run on this host, the client reaches the service through Docker's NAT and gets `scram-sha-256`.
   - The test only reads, so I see no state effect on the cuts. But the lane does not reproduce the CI service's authentication. This affects every app whose tests expect an auth failure, and the fix belongs in run_lane_m.sh (the engine).
5. **Run-to-run variation.**
   - Vitest's file order changed between run 2 and run 3: multi-writer and cold-start swapped places at F2/F3. So cut indices cannot be compared across runs.
   - In both runs S < 4, and in both runs most cuts fail on catalog relations.
6. **Every file is fail-closed on "truncated path"** (openat/statx), which comes from the sensor's 200-byte string limit. This decides the engine's job outcome (WJ). It is not a door, so it does not enter scan.py's status.

## Files

- `harness/lanes/scan/plur/`: scan.json (run 3), scan-run2.json, analyze_m.txt, decision.txt, phases.txt.
- `harness/lanes/scan/port/check-4.1.1.txt`.
