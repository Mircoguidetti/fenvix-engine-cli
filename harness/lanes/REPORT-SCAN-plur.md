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

## Probe on 84942cf

The coordinator's order (22:29): the triangle ENGINE_PIN is now claude/m0-lanes **84942cf**, which carries E1 (fields in pieces), E2 (trace end) and E3 (analysis memory). It calls for one 2-lane probe, then a stop: no six runs.

**Result: WJ again, but no longer on a truncated path.** 0 files have a truncated-path reason, and no `analyze7 trigger` is kept. The job goes to WJ on these reasons:
- boundary 2 failed (service fingerprint);
- FP-1a: another lane's process looked up a /tmp path that F1 wrote;
- 9 of 12 files unproven.

The lanes had no red test.

### How it ran

- **Engine:** `git archive 84942cf harness/lanes/proto`, extracted into a new scratch directory, /tmp/claude-0/s/554967275221/scratchpad/eng-84942cf. It was not merged, and nothing in it was changed. The `plur/` and `capir/` folders in it were then replaced with claude/scan-c's app folders (`git archive HEAD harness/lanes/proto/plur harness/lanes/proto/capir`). Those differ from the pin only inside the app folders.
- **Run:** `probe84.sh plur /srv/tri/plur-p84` (script below). OUT was new.
  - It ran `docker rm -f` on every container, then plur/services.sh, then machine.json, then `plur/job.sh OUT`, then `APP=plur proto_m.sh OUT 2`.
  - A sampler ran beside it, every 2 s: VmHWM of every process by command name, the machine's MemAvailable, and the store's real blocks.
- **Machine:** MEASURED by machine.json. 4 CPU Intel(R) Xeon(R) Processor @ 2.30GHz, 16087 MiB, kernel 6.18.44-fc-v1252, boot id 31b8d0a2-8c8f-40ea-ab0e-4e8cfa744aae. This is the same boot as the triangle runs.

### Phases and memory (MEASURED, this container)

- **Wall:** 192906 ms.
- **Phases in ms:** prep 269, pgcopy 1738, store 27, index 1976, lanes 65580, verify 49518, analysis 14185, wj 58333, total 192319.
- **Peak RSS** (VmHWM, sampled every 2 s, so the true peak may be a little higher):

  | process | peak |
  |---|---|
  | node | 761768 kB |
  | decide_m.py | 201968 kB |
  | analyze_m.py | 201772 kB |
  | bpftrace | 175216 kB |
  | postgres | 29316 kB |
  | proxy.py | 21604 kB |

  The lowest MemAvailable was 13759116 kB.
- **Disk:** the store peak was 859292 kB. Before the run, df showed 37285440 kB available on /dev/vda. The checkout is 1189476 kB.

### Lost lines and trace end (MEASURED)

| trace | Lost lines | last line | sensor-stop.txt |
|---|---|---|---|
| rec/trace.out.gz | 0 | `Z end` | wait-status 0, int-to-exit-ms 34404, records 338262, lost-lines 0 |
| rec/trace-v2.out.gz | 0 | `Z end` | wait-status 0, int-to-exit-ms 34468, records 43995, lost-lines 0 |
| rec/trace-wj.out.gz | 0 | `Z end` | – |

pieces.txt is 6, and strlen.txt is 200.

### Decision

- **next.txt:** `wj`.
- **JOB line:** `JOB -> WJ: boundary of slice 2 failed: service fingerprint (canon) differs; service bytes since the file start differ (2 connections in the lane, 2 in the verification); verification lane door before the hold: connect inet 127.0.0.1:36659 | FP-1 a: F1 (lane 1) wrote /tmp/plur-parity-ZQ17wV; a lane-persistent process looked it up as any | M6: 9 files unproven (F3: door: connect job-start port 36659)`.
- **Trigger counts:** `{"overlap_unproven": 1, "boundaries_failed": 1, "analyze_m": 0, "prelude_teardown_red": 1, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}`.
  - The `prelude_teardown_red` 1 is the boundary failure. decide_m.py appends failed boundaries to the same list (`red`, decide_m.py:196); the lanes wrote all their results and had no console error.
- **Assignment:**
  - lane 1: F0..F4;
  - lane 2: F5..F10, starting with the overlap run OF4.

### PROVEN and UNPROVEN

- **analyze7:** 12 files, **PROVEN 3** (F0, F1, F2) and **UNPROVEN 9** (F3..F10 and OF4).
- **Truncated path: 0 files** (it was every file on b5130012f).

Per-file reasons, grouped by kind (from analyze_m.txt):

| kind | files |
|---|---|
| reads a /tmp path that an earlier file in lane 1 wrote. The writers and paths are: F1 /tmp/plur-parity-\*; F2 /tmp/plur-auto-embed\*, /tmp/plur-staleness-812-\*; F3 /tmp/plur-ns-\*, /tmp/plur-parity-\*, /tmp/plur-team-\*; F4 /tmp/plur-rq-\*, /tmp/plur-rq-store-\* | 7: F5 F6 F7 F8 F9 F10 OF4 |
| reads the @huggingface/transformers `.cache` in node_modules (the BGE model), which F3 and F4 wrote | 7: F5 F6 F7 F8 F9 F10 OF4 |
| door: connect job-start port 36659 | 6: F3 F4 F5 F6 F8 OF4 |

So F3 and F4 are unproven only on the door. F5..F10 and OF4 are unproven on all three kinds, or on the first two.

### Door files by kind

- **connect to job-start port 36659** (B4): 6 files, F3 F4 F5 F6 F8 OF4.
  - Port 36659 is this container's egress proxy (`HTTPS_PROXY=http://127.0.0.1:36659`). plur's testenv sends Node fetch through it (`NODE_USE_ENV_PROXY=1`) for the BGE model download from huggingface.co. It is a container fact, not the app's: a GitHub runner has no such proxy.
  - The same port is the verification lane's door before the hold, in the boundary 2 failure.
- No other door kind.

### Lane reds

- **None.** Lane 1 has 89 passed, and lane 2 has 38 passed (OF4 runs again there).
- WJ has 122 of 122 passed, the same as the 3 serial runs of the triangle (/srv/tri/plur-r2/serial-1..3, 122 of 122 each).
- So there is no false red of ours.

### Script

probe84.sh, outside the repository, verbatim:

```bash
#!/bin/bash
# probe84.sh APP OUT : a 2-lane probe on engine 84942cf (proto from `git archive 84942cf harness/lanes/proto`, app folders
# from claude/scan-c). docker rm -f all; services.sh; machine.json; job.sh OUT; proto_m.sh OUT 2. Peak RSS (VmHWM) of every
# process sampled every 2 s by command name, plus the machine's MemAvailable floor; store real blocks peak.
set -u
P=/tmp/claude-0/s/554967275221/scratchpad/eng-84942cf/harness/lanes/proto; EX=/tmp/claude-0/s/554967275221/scratchpad/exam-wt
APP=$1; RD=$2
[ ! -e $RD ] || { echo "OUT $RD exists: refused"; exit 2; }
ls /srv/lanes-img/store-* >/dev/null 2>&1 && { echo "stale store: $(ls /srv/lanes-img/)"; rm -f /srv/lanes-img/store-*; }
mkdir -p $RD; exec > >(tee -a $RD.log) 2>&1
echo "== $(date -u +%FT%TZ) $APP probe84 $RD"
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
bash $P/$APP/services.sh || { echo "services.sh failed"; exit 3; }
python3 -c 'import sys,json;sys.path.insert(0,"'$EX'/harness/exam");import job;json.dump(job.machine(),open(sys.argv[1],"w"))' $RD/machine.json
bash $P/$APP/job.sh $RD || { echo "job.sh failed"; exit 4; }
df -k /srv/lanes-img > $RD.df-before.txt
( declare -A pk; minav=999999999; spk=0
  while :; do
    for d in /proc/[0-9]*; do r=$(awk '/VmHWM/{print $2}' $d/status 2>/dev/null); [ -n "$r" ] || continue
      n=$(tr '\0' ' ' < $d/cmdline 2>/dev/null | grep -oE '[A-Za-z0-9_.-]+\.(py|bt)|bpftrace|vitest|postgres|node' | head -1); [ -n "$n" ] || continue
      [ "$r" -gt "${pk[$n]:-0}" ] && pk[$n]=$r; done
    a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); [ $a -lt $minav ] && minav=$a
    for f in /srv/lanes-img/store-*; do [ -e $f ] && { b=$(du -k $f | cut -f1); [ $b -gt $spk ] && spk=$b; }; done
    { for n in "${!pk[@]}"; do echo "$n VmHWM_kB ${pk[$n]}"; done | sort -k3 -n -r; echo "MemAvailable_min_kB $minav"; echo "store_peak_kB $spk"; } > $RD.mem.tmp; mv $RD.mem.tmp $RD.mem-peak.txt
    sleep 2; done ) & SP=$!
APP=$APP bash $P/proto_m.sh $RD 2; kill $SP 2>/dev/null
cat $RD.mem-peak.txt; du -sk /home/runner/$APP | tee $RD.du-checkout.txt
[ -s $RD/merged.json ] && echo "merged.json present" || echo "NO merged.json"
echo "== $(date -u +%FT%TZ) done $RD"
```

It was launched for both apps as `setsid nohup bash -c "bash probe84.sh plur /srv/tri/plur-p84; bash probe84.sh capir /srv/tri/capir-p84; echo P84 END" > /srv/tri/p84-chain.log`. The groupings above were made from analyze_m.txt, decision.txt, rec/*/results.json and the traces by two scripts in the same scratch directory (sum84.py, kinds84.py).

## The 11 of 1072

The coordinator's item (22:38): plur's command runs 11 of the job's 1072 test files (files.txt `11 1072`). Why, and what would the full test step need?

The source is plur 8a64cfd, in the job's checkout at /home/runner/plur after job.sh. The counts are MEASURED with `pnpm exec vitest list --filesOnly [--project P]`, as the job user with plur/testenv.sh's environment, the same way plur/files.sh counts. The file lists are in /tmp/claude-0/s/554967275221/scratchpad/plur-list/.

### 1. What the job's `pnpm test` runs

- **One command:** ci.yml:201 `pnpm test`, with `PLUR_TEST_POSTGRES_URL=postgres://plur_test:plur_test_only@127.0.0.1:5432/plur_test`. The root package.json defines `"test": "vitest run"`. That is one Vitest run at the root:
  - no `pnpm -r`;
  - no `--filter`;
  - no per-package `test` scripts. The packages' own `vitest run` scripts are not called by this step.
- **Projects:** the root vitest.config.ts declares `test.projects`, so that one run covers 12 Vitest projects (Vitest 4.1.x).
- **Other runners:** none. This step has no node:test and no Jest. No test file under packages/ or scripts/ imports `node:test` or Jest.
- **Not in this step:**
  - the separate dsh job's `pnpm --filter @plur-ai/dsh test`;
  - "Run examples" (`pnpm --filter @plur-ai/examples run all`, example scripts);
  - the Python checks.

| project | from | test files | file parallelism |
|---|---|---|---|
| @plur-ai/core | packages/core/vitest.config.ts (excludes PGLITE_SUITES) | 560 | Vitest default (parallel) |
| @plur-ai/cli | packages/cli/vitest.config.ts (excludes SPAWN_SUITES) | 266 | default (parallel) |
| @plur-ai/mcp | packages/mcp | 117 | default (parallel) |
| @plur-ai/dsh | packages/dsh | 32 | default (parallel) |
| @plur-ai/opencode | packages/opencode | 22 | default (parallel) |
| @plur-ai/claw | packages/claw | 19 | default (parallel) |
| @plur-ai/ui | packages/ui | 6 | default (parallel) |
| @plur-ai/migrate | packages/migrate | 6 | default (parallel) |
| @plur-ai/gateway | packages/gateway | 4 | default (parallel) |
| release-scripts | inline, root `scripts`, `test/*.test.ts` | 5 | default (parallel) |
| cli-spawn | inline, packages/cli, 13 named spawn suites | 13 | **`fileParallelism: false`** |
| core-pglite | inline, packages/core, PGLite and Postgres suites | 22 | **`fileParallelism: false`** |
| **total** | | **1072** | |

The sum of the projects, 1072, equals the root listing (`vitest list --filesOnly` with no project: 1072 lines), so no file is in two projects.

### 2. What our app folder leaves out, and why

- **Our command:** plur/testenv.sh runs `pnpm exec vitest run --project core-pglite packages/core/test/postgres-`, which is **11 files**.
- **Why:** the scan order (specs/20261203-provability-scan.md, point 7) named plur's subject as "the core-pglite project's Postgres-server files (postgres-\*.test.ts), with PLUR_TEST_POSTGRES_URL set to the lane's database". The 11 files are what that order chose.
- **The 1061 files left out:**
  - **11 other core-pglite files:** pglite-adapter, pglite-backend-selection, pglite-duplicate-ids, pglite-embeddings-export, pglite-precision, pglite-recall-wiring, pglite-scope-pushdown, pglite-vector-scope-dilution, sync-index-error, embedding-staleness-812, packs-url.
    - They are in the same serial project, and use the WASM PGLite (and the BGE embedder), not the Postgres service.
    - Only the order's filter leaves them out. They run in the same arm as our 11, so the engine's per-file arm could take them as they are. Not tried.
  - **13 cli-spawn files.** This is the other serial project, which spawns real CLI processes. It is also per-file-arm shaped. It is left out by the order only.
  - **1037 files in the 10 parallel projects** (core 560, cli 266, mcp 117, dsh 32, opencode 22, claw 19, ui 6, migrate 6, gateway 4, release-scripts 5). They are left out by the order, and see 3 below. Five of them also read PLUR_TEST_POSTGRES_URL:
    - formal-r2-persist-shape;
    - formal-r2-apply-persist-dupids;
    - formal-r2-apply-persist-nothing-hidden;
    - structured-body-search;
    - audit-postgres-lock-loss.

    So the order's "Postgres-server files" by name are not all of the step's files that use the Postgres service: these 5 run in the parallel @plur-ai/core project.

### 3. What the harness would need to run the full test step under proto_m.sh

- **Several Vitest runs in one step: not needed for plur.** The step is one `vitest run`, and Vitest is its only runner.
- **The exact gap: a file-parallel arm.**
  - **How the engine runs files:** patch_vitest4.py hooks executeTests. When every task holds one file and is isolated (`tasks.every((t) => t.context.files.length === 1 && t.isolate !== false)`), it hands all the tasks to `__fenvixHold`. That function runs them **one at a time** (`for (const f of files) { ... await run(f); ... hold(k); }`), with a hold after each file.
  - **Why it needs that:** the per-file read-sets are windows in time between `start-<key>` and `end-<key>` of the one runner main ("processes of the job tree born in a file window"). They are only well defined when no two files run at once.
  - **What happens to plur under proto_m.sh** (read from the code, not run):
    - In Vitest 4, every plur project uses the default forks pool and is isolated, so the condition is met. The patched main would run all 1072 files serially in the lane.
    - But the job runs 1037 of them file-parallel (10 projects with Vitest's default fileParallelism). The lane would then run a different arm from the job's configured arm, against which the serial reference is measured.
    - Passing `--no-file-parallelism` to make them serial would change the job's arm, which the order does not allow.
    - Neither way reproduces the job's test step.
  - **So the engine needs one of two things:**
    - an arm in which several files run at once in one lane, with read-sets attributed per file by process (worker) rather than by time window, and holds that keep the parallel shape;
    - or a rule that lets a parallel project be measured against a serial reference.
- **Mixed arms in one run.** The root run mixes 2 serial projects (35 files) with 10 parallel ones (1037 files). The hold function writes `order` and takes the pre hold once (`st.pre`), at its first call. I have not checked whether Vitest 4.1 sends all 12 projects' tasks through one executeTests call or through several. If several, the second batch's files would run after the pre hold, without a new order. That is a second gap to check.
- **Services and doors for the full step.**
  - **Postgres:** the job's Postgres service is the only service. The lane already proxies it on JOBPGPORT. The 5 parallel core files above would need it too.
  - **The BGE embedder** downloads from huggingface.co through this container's egress proxy, 127.0.0.1:36659, which appears as a door in the probe. That port is this container's, not plur's: on a GitHub runner there is no such proxy. To keep it out of the result, the lane would need the model in the checkout's cache before the run (for example, in job.sh's untimed part) or the runner's own network path.

## Determinism probe

The order is the coordinator's (23:12): `main-eng-review-cap-work-list-20261204.md`, finding 8, as replaced by Patch P. The harness is M0's, as reported in REPORT-M0.md "Cap probe harness" (m0-lanes 2851e2f6f).

**Outcome for plur: neither class decides.**
- With noise removed, S under ub_fp_only is **3**.
- With leftover or mixed removed, S is also **3**.
- This run's own S is 3, so neither removal unlocks more S. The fixed outcome table has no row for a tie.
- Leftover or mixed removal does make one more cut provable (4 against 3), but S does not move.
- Reported, not acted on.

### How it ran

- **Proto:** `git archive b3439cb harness/lanes/proto` (m0-lanes, the harness head) into /tmp/claude-0/s/554967275221/scratchpad/eng-b3439cb, with claude/scan-c's app folders. No proof code was changed, and no item was masked.
- **Run:** `SERIAL2=1 CAPDUMP="F1 F6 F9" APP=plur scan_app.sh 1/1 /srv/det/plur-1`, from det.sh (verbatim at the end of this section).
  - Before the run: `docker rm -f` on all containers. This was the only app on the machine.
  - The file set is the scan's: core-pglite `postgres-*`, 11 files.
  - `FP_ITEMS` is set at every reset hold by run_lane_m.sh itself (copyfp and the lane's own reset fingerprint). With it set, svcfp.py turns on fp2.sh's counts (`n=`, `lv=`).
  - **CAPDUMP:** the first 4 cuts whose failure is fingerprint-only in plur's existing scan.json (harness/lanes/scan/plur/scan.json), using classes.py's `fp_only` rule. plur has only 3: k = 1, 6, 9.
- **Machine:** this container, 4 CPU, 16087 MiB.
- **Run (MEASURED):**
  - configured serial: exit 0, 13885 ms;
  - phases (ms): prep 223, pgcopy 1551, store 24, index 3150, prelude 48506, lanes 100677, verify 51, fresh 47879, analysis 18223, total 221787;
  - rec/serial2.txt is `1`;
  - rec/1 is serial A and rec/2 is serial B, both the full order;
  - rec/f1..f10 are fresh-at-k.
- **This run's scan.json:** S 3, cuts [2, 8], longest 7.983 s; provable cuts 3 (k = 2, 4, 8); status `does not fit (S < 4); doors also present`.

### classes.py probe (full output)

```
$ python3 harness/lanes/proto/classes.py probe /srv/det/plur-1/scan /srv/det/plur-1/scan.json
plur_test pg_attrdef leftover cuts: F3:leftover F5:leftover F6:leftover F7:leftover F9:leftover F10:leftover
plur_test pg_attribute mixed cuts: F1:noise F3:noise F5:noise F6:noise F7:noise F9:noise F10:mixed
plur_test pg_class leftover cuts: F3:leftover F5:leftover F6:leftover F7:leftover F9:leftover F10:leftover
plur_test pg_constraint leftover cuts: F3:leftover F5:leftover F6:leftover F7:leftover F9:leftover F10:leftover
plur_test pg_depend leftover cuts: F3:leftover F5:leftover F6:leftover F7:leftover F9:leftover F10:leftover
plur_test pg_index leftover cuts: F3:leftover F5:leftover F6:leftover F7:leftover F9:leftover F10:leftover
plur_test pg_namespace mixed cuts: F1:noise F3:leftover F5:leftover F6:leftover F7:leftover F9:noise F10:mixed
plur_test pg_trigger leftover cuts: F3:leftover F5:leftover F6:leftover F7:leftover F9:leftover F10:leftover
plur_test pg_type leftover cuts: F3:leftover F5:leftover F6:leftover F7:leftover F9:leftover F10:leftover
plur_test plur_close_1963_1.engram_embeddings noise cuts: F9:noise F10:noise
plur_test plur_close_1963_1.engrams noise cuts: F9:noise F10:noise
plur_test plur_close_1963_2.engram_embeddings noise cuts: F9:noise F10:noise
plur_test plur_close_1963_2.engrams noise cuts: F9:noise F10:noise
plur_test plur_close_1963_3.engram_embeddings noise cuts: F9:noise F10:noise
plur_test plur_close_1963_3.engrams noise cuts: F9:noise F10:noise
plur_test plur_close_1978_1.engram_embeddings mixed cuts: F9:mixed F10:mixed
plur_test plur_close_1978_1.engrams mixed cuts: F9:mixed F10:mixed
plur_test plur_close_1978_2.engram_embeddings mixed cuts: F9:mixed F10:mixed
plur_test plur_close_1978_2.engrams mixed cuts: F9:mixed F10:mixed
plur_test plur_close_1978_3.engram_embeddings mixed cuts: F9:mixed F10:mixed
plur_test plur_close_1978_3.engrams mixed cuts: F9:mixed F10:mixed
plur_test plur_close_308_1.engram_embeddings leftover cuts: F9:leftover
plur_test plur_close_308_1.engrams leftover cuts: F9:leftover
plur_test plur_close_308_2.engram_embeddings leftover cuts: F9:leftover
plur_test plur_close_308_2.engrams leftover cuts: F9:leftover
plur_test plur_close_308_3.engram_embeddings leftover cuts: F9:leftover
plur_test plur_close_308_3.engrams leftover cuts: F9:leftover
plur_test plur_inject_store_1913.engrams noise cuts: F10:noise
plur_test plur_parity_c3hitvkg.engram_embeddings leftover cuts: F1:leftover
plur_test plur_parity_c3hitvkg.engrams leftover cuts: F1:leftover
plur_test plur_parity_hl2c7ii8.engram_embeddings noise cuts: F1:noise
plur_test plur_parity_hl2c7ii8.engrams noise cuts: F1:noise
plur_test plur_parity_ypakjkey.engram_embeddings mixed cuts: F1:mixed
plur_test plur_parity_ypakjkey.engrams mixed cuts: F1:mixed
plur_test plur_recall_pushdown.engrams noise cuts: F7:noise
ub_fp_only with noise removed: provable cuts 3, S 3, longest 8.0 s
ub_fp_only with leftover or mixed removed: provable cuts 4, S 3, longest 8.0 s
```

With the old scan.json (harness/lanes/scan/plur/scan.json) as the S input, the last two lines are:
- `ub_fp_only with noise removed: provable cuts 3, S 3, longest 8.8 s`;
- `ub_fp_only with leftover or mixed removed: provable cuts 4, S 3, longest 8.8 s`.

### Classes per item and cut (from the output above)

| item group | class over the cuts | per cut |
|---|---|---|
| catalogs pg_attrdef, pg_class, pg_constraint, pg_depend, pg_index, pg_trigger, pg_type | leftover | leftover at F3 F5 F6 F7 F9 F10 |
| pg_attribute | mixed | noise at F1 F3 F5 F6 F7 F9, mixed at F10 |
| pg_namespace | mixed | noise at F1 F9, leftover at F3 F5 F6 F7, mixed at F10 |
| plur_parity_\<random\>.engrams / .engram_embeddings | one name per side: leftover (fresh's name), noise (B's), mixed (A's) | F1 |
| plur_close_\<pid\>_\<n\>.\* (n = 1..3) | 1963_\*: noise; 1978_\*: mixed; 308_\*: leftover | F9, F10 |
| plur_inject_store_1913.engrams | noise | F10 |
| plur_recall_pushdown.engrams | noise | F7 |

**What the CAPDUMP rows show (MEASURED, rdump-F1/F6/F9 in rec/1, rec/2 and rec/f\<k\>):**
- **The noise and mixed user items are tables in schemas whose names change per run.**
  - postgres-close.test.ts names its schemas `plur_close_${process.pid}_${counter++}`, so serial A has plur_close_1978_\*, serial B plur_close_1963_\*, and fresh-at-9 plur_close_308_\*.
  - The parity test's schema has a random suffix: A ypakjkey, B hl2c7ii8, fresh c3hitvkg.
  - Each side has its own names, so each name differs between A and B, and between fresh and serial. The tables are empty: 0 rows in every dump at F1 and F9.
- **The schemas are not dropped,** so they stay in the database as leftovers, and the catalogs (pg_class, pg_attribute, pg_namespace, …) differ with them.
- **At F6, the one table the tests keep a fixed name for, plur_phase4_pushdown.engrams and .engram_embeddings, is byte-identical** in A, B and fresh-at-6 (64 rows, `diff` empty). So F6's failure is the catalogs (leftover) and pg_attribute (noise).

**My reading (not part of the fixed outcome):** both classes have one source, the per-run schema names (`process.pid`, and a random suffix) of schemas the tests leave behind. Freezing the clock and the random values would not fix names built from `process.pid`, and a' plus e1 would not make the names equal. Neither removal raises S above 3 here.

det.sh (outside the repository, verbatim; it runs plur, then capir, then unitae):

```bash
#!/bin/bash
# det.sh : the determinism probe (main-eng-review-cap-work-list-20261204.md finding 8 / Patch P), one run per app, one app
# at a time, on the proto from `git archive b3439cb harness/lanes/proto` with claude/scan-c's app folders.
P=/tmp/claude-0/s/554967275221/scratchpad/eng-b3439cb/harness/lanes/proto
run(){ local A=$1 CD=$2 O=/srv/det/$1-1
  [ ! -e $O ] || { echo "$O exists: refused"; return; }
  ls /srv/lanes-img/store-* >/dev/null 2>&1 && rm -f /srv/lanes-img/store-*
  c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
  echo "== $(date -u +%FT%TZ) $A SERIAL2=1 CAPDUMP=\"$CD\" scan_app.sh 1/1 $O"
  ( cd $P && SERIAL2=1 CAPDUMP="$CD" APP=$A bash scan_app.sh 1/1 $O )
  echo "== $(date -u +%FT%TZ) $A done"; }
mkdir -p /srv/det
run plur "F1 F6 F9"
run capir "F1 F2 F4 F6"
run unitae "F2 F3 F4 F6"
echo DET END
```

The run is /srv/det/plur-1 (log /srv/det.log), local to this container.

## O1 check

The coordinator's check (01:55) follows M0's O1 finding (REPORT-M0.md "O1 unlogged", m0-lanes 3b91e86b7): fp2.sh hashes only permanent relations.

**Unlogged ('u'): no, MEASURED.** At every saved reset hold of plur, no job database holds a relation with relpersistence 'u'.

**Temp ('t'): not measured.** fp2.sh's `unlogged=<n>` counts `relpersistence='u'` only (fp2.sh:31), and CAPDUMP dumps only permanent user relations. So the saved data cannot show a temp relation. A search of the app's own source finds no `CREATE TEMP`/`TEMPORARY`/`UNLOGGED TABLE` or `ON COMMIT`. That search is static, not measured: it covers .ts, .sql, .mjs and .js files outside node_modules and dist, in /home/runner/plur.

Since there is no unlogged relation at any hold, there is no held boundary or provable cut to list for O1 'u'.

**Files read:** every `rfp-*.items` and `prefp.items` under the rec directories of the saved runs: /srv/scan-c/plur (the scan of record), /srv/scan-c/plur-run1-pullfail, /srv/scan-c/plur-run2-analyzecrash, /srv/tri/plur-probe-1, /srv/tri/plur-r2 (triangle engine-1..3), /srv/tri/plur-p84 (probe on 84942cf), /srv/det/plur-1 (determinism probe). That is 131 items files, 414 `unlogged=` lines, every one `unlogged=0`. The read was with `nice -n 19`, during a gap of the unitae run.

## Determinism counterfactuals

The coordinator's computation (02:52) uses only the saved determinism run, /srv/det/plur-1, and ran under `nice -n 19`.
- **Method:** classes.py's own probe_mode and combine, imported unchanged, with the item names unquoted (as outcome_unquoted.py).
- **Rule:** classes.outcome's own. A cut that fails on the fingerprint only, by classes.py's `fp_only`, becomes provable when every differing item it names is in the removed classes. S comes from scan.largest.
- **Status:** MEASURED from the saved run; the counterfactuals themselves are bounds under ub_fp_only.
- **Script:** counterfactuals.py, verbatim in REPORT-SCAN-unitae.md.

```
$ python3 counterfactuals.py /srv/det/plur-1/scan /srv/det/plur-1/scan.json <b3439cb proto>
as run: provable cuts 3, S 3, longest 8.0 s; fingerprint-only cuts 3, with service bytes 4
1 leftover removed only (a' alone)                   provable cuts 3, S 3, longest 8.0 s
2 leftover and mixed removed (a' + freeze on mixed)  provable cuts 4, S 3, longest 8.0 s
3 noise and mixed removed (a freeze alone)           provable cuts 3, S 3, longest 8.0 s
4 everything removed                                 provable cuts 4, S 3, longest 8.0 s
```

**Every counterfactual leaves plur at S 3,** the run's own S. Removing leftover and mixed, or everything, adds one provable cut (4 against 3), but S does not move.

## Noise sources

The coordinator's read (02:54) asks which code names plur's schemas and with what value. It was read from plur 8a64cfd in the bare mirror /srv/mirrors/plur.git, because the checkout was being rebuilt by the serial arm's job.sh.

| schema | code | value | dropped? |
|---|---|---|---|
| `plur_close_<pid>_<n>` | packages/core/test/postgres-close.test.ts:31 `const freshSchema = () => \`plur_close_${process.pid}_${counter++}\`` | **process.pid** of the Vitest worker, then a counter: serial A 1978, B 1963, fresh-at-9 308 | no. The file's afterEach (:42-45) only `close()`s the adapters. The schemas stay: leftover in the next files, noise between runs |
| `plur_parity_<8 chars>` | packages/core/test/postgres-recall-parity.test.ts:44 `schema = 'plur_parity_' + Math.random().toString(36).slice(2, 10)` | **Math.random()**: A ypakjkey, B hl2c7ii8, fresh c3hitvkg | best effort only, in afterAll (:53 `adapter?.dropSchema().catch(() => {})`). The schema is still in the database at the next hold |
| `plur_inject_store_1913`, `plur_recall_pushdown`, `plur_recall_grants_775` | postgres-inject-store-candidates-1913.test.ts:16; postgres-recall-pushdown.test.ts:31 and :137 | fixed names | dropSchema in afterAll (best effort) |

- **Sources:** plur's noise is app-side: a process id and Math.random(), both in the test files' schema names. CAPDUMP found no row-value noise: plur_phase4_pushdown's 64 rows are identical in A, B and fresh.
- **What a freeze would need:**
  - a seeded `Math.random()`, which Node can freeze;
  - a fixed `process.pid` per worker. That is not a clock or random value, so the existing detjs freeze does not cover it.

## Serial arm, 35 files

Order (coordinator, 23:09): the 35 files of `--project core-pglite --project cli-spawn` as one `vitest run`, under
proto_m.sh on 84942cf (`git archive 84942cf harness/lanes/proto` + claude/scan-c's app folders, scratch copy
eng-84942cf). Machine for every number here: this cloud container, 4 CPUs (Intel Xeon @ 2.30GHz), 16087 MiB, kernel
6.18.44 (machine.json in each run folder). Driver: scratch `sa.sh` = `PLURARGS="--project core-pglite --project
cli-spawn"`, then `tri84.sh plur serial /srv/sa/serial-{1,2,3}`, `tri84.sh plur engine /srv/sa/lanes2 2`,
`tri84.sh plur engine /srv/sa/lanes3 3`. files.sh on every run: `35 1072` (35 files run, of plur's 1072).

### The BGE model, before the run

job.sh (plur app folder, f8d9cc96) fetches, in its untimed part after the 20 steps, the 4 pinned files of
Xenova/bge-small-en-v1.5 rev ea104dacec62c0de699686887e3f920caeb4f3e3 into the checkout's transformers cache, and logs
to `model.txt`. **Done in every run, and incomplete in every run:** config.json, tokenizer.json, tokenizer_config.json
fetched (sha256 in model.txt); **onnx/model.onnx NOT FETCHED**: curl 403, the egress proxy refuses its host
`us.aws.cdn.hf.co` (connect_rejected). Per the standing rules I did not ask for or work around a network change.
Effect, shown below: the proxy door is still in the result (9 files and the overlap OF16 in LANES=2, the same 9 files in LANES=3), and one test is red.

### Serial reference (3 runs, serial.sh wall_ms, this container)

| run | wall_ms | tests | passed | failed | skipped |
|---|---|---|---|---|---|
| serial-1 | 239537 | 353 | 346 | 1 | 6 |
| serial-2 | 237370 | 353 | 346 | 1 | 6 |
| serial-3 | 244793 | 353 | 346 | 1 | 6 |

The red, the same in all 3: `core/test/pglite-scope-pushdown.test.ts` › "Plur recall legs — vector-leg grant
threading (#775) › recallHybrid passes scope + visibilityGrants into searchVector": `expected "searchVector" to be
called at least once`. Cause, from plur's source: the test mocks `embed()` but not `semanticModelState()`
(core/src/embeddings.ts:166), which asks the embedder's `modelPresent()` = `modelPresence(modelId, weightsFile)`
(core/src/embedders/transformers-base.ts:453), i.e. whether the onnx weights are on disk; they are not (above), so
recallHybrid returns `keywordOnly(..., 'embedding_model_missing')` (core/src/plur/recall.ts, recallHybrid) before the
adapter is hit. The sibling recallSemantic test passes. A container red (model.onnx refused), not a plur red and not a
lane red: the engine's lanes and WJ give the same red (below). The 6 skipped: 1 in pglite-recall-wiring, 5 in
pglite-vector-scope-dilution, in all 3 runs.

### LANES=2 (/srv/sa/lanes2)

Decision **WJ**. analyze7: 36 files (35 + overlap OF16), **PROVEN 11, UNPROVEN 25**; JOB triggers kept 2 (module write
/tmp; teardown of lane 2 R10-2: F2 wrote /tmp, looked up as /tmp/<random>); boundary 2 FAILED (service fingerprint
(canon) differs; service bytes since the file start differ); FP-1 a (F0 wrote /tmp/plur-cli-test-home-*, a
lane-persistent process looked it up as any); B4 (16 files with a door). Overlap OF16 UNPROVEN. Lane reds: lane 1 the
serial red above (F14), lane 2 none; WJ 346 passed, 1 failed (the same), 6 skipped. Assignment: lane 1 F0..F16, lane 2
F17..F34 with OF16 first. Wall 3417049 ms; phases (ms): prep 276, pgcopy 1704, store 32, index 16967, lanes 243485,
verify 49942, **analysis 2811657**, wj 287615. Store peak 2631284 kB. The door port 36659 was the container's egress
proxy before the container restart (below); in LANES=3 the same files connect to 39105, the proxy after the restart.

| key | lane | file | verdict | cause (from analyze_m.txt, by kind, with counts) |
|---|---|---|---|---|
| F0 | 1 | cli/test/hook-learn-check.test.ts | PROVEN |  |
| F1 | 1 | cli/test/save-deadline-outbox.test.ts | UNPROVEN | door loopback (R9-1) ×3 |
| F2 | 1 | cli/test/hook-outbox-flush.test.ts | UNPROVEN | door loopback (R9-1) ×2 |
| F3 | 1 | cli/test/outbox-needs-action.test.ts | UNPROVEN | door loopback (R9-1) ×1 |
| F4 | 1 | cli/test/hook-session-guard.test.ts | PROVEN |  |
| F5 | 1 | cli/test/tensions-lifecycle.test.ts | UNPROVEN | door loopback (R9-1) ×1 |
| F6 | 1 | cli/test/import.test.ts | PROVEN |  |
| F7 | 1 | cli/test/readonly-commands.test.ts | UNPROVEN | door loopback (R9-1) ×1 |
| F8 | 1 | cli/test/rescope.test.ts | PROVEN |  |
| F9 | 1 | cli/test/list.test.ts | PROVEN |  |
| F10 | 1 | cli/test/recall.test.ts | PROVEN |  |
| F11 | 1 | cli/test/timeline.test.ts | PROVEN |  |
| F12 | 1 | cli/test/sync.test.ts | PROVEN |  |
| F13 | 1 | core/test/postgres-bm25-pushdown.test.ts | PROVEN |  |
| F14 | 1 | core/test/pglite-scope-pushdown.test.ts | PROVEN |  |
| F15 | 1 | core/test/postgres-adapter.test.ts | PROVEN |  |
| F16 | 1 | core/test/pglite-adapter.test.ts | UNPROVEN | door 36659 (job-start) ×1 |
| OF16 | 2 | core/test/pglite-adapter.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F17 | 2 | core/test/postgres-auto-embed.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F18 | 2 | core/test/embedding-staleness-812.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F19 | 2 | core/test/pglite-precision.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F20 | 2 | core/test/postgres-recall-parity.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F21 | 2 | core/test/postgres-recall-quality.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F22 | 2 | core/test/pglite-backend-selection.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F23 | 2 | core/test/pglite-vector-scope-dilution.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F24 | 2 | core/test/postgres-recall-pushdown.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F25 | 2 | core/test/packs-url.test.ts | UNPROVEN | door loopback (R9-1) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F26 | 2 | core/test/postgres-multi-writer.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F27 | 2 | core/test/pglite-embeddings-export.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F28 | 2 | core/test/postgres-cold-start.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F29 | 2 | core/test/postgres-primary-store.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F30 | 2 | core/test/pglite-recall-wiring.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F31 | 2 | core/test/postgres-close.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F32 | 2 | core/test/sync-index-error.test.ts | UNPROVEN | door 36659 (job-start) ×1; read a path written by lane 1 file ×53801; symlink ×4 |
| F33 | 2 | core/test/postgres-inject-store-candidates-1913.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |
| F34 | 2 | core/test/pglite-duplicate-ids.test.ts | UNPROVEN | read a path written by lane 1 file ×53801; symlink ×4 |

### LANES=3 (/srv/sa/lanes3c)

Run three times: `lanes3` was cut by a container restart (about 04:38 UTC) after its decision, before the merge;
its decision line agrees with lanes3c's (37 files, PROVEN 6, UNPROVEN 31). `lanes3b` died at the sensor start
(`tracepoint not found: syscalls:sys_enter_access`: tracefs not mounted after the restart; I had not run the proto's
prereqs.sh, which says "run as root after every container start"); after prereqs.sh (tracefs 722 events, io_uring off,
bpftrace v0.20.2, docker 29.9.3), `lanes3c` ran to the end. The numbers are lanes3c's.

Decision **WJ**. analyze7: 37 files (35 + OF10 + OF22), **PROVEN 6, UNPROVEN 31**; JOB triggers kept 3 (module write
/tmp; teardown of lane 2 and of lane 3, R10-2: F2 wrote /tmp); boundary 2 HELD; boundary 3 FAILED (service fingerprint
(canon) differs; verification lane door before the hold: connect 127.0.0.1:39105); FP-1 a; B4 (15 files with a door).
analyze7's overlap line says OF10=PROVEN, OF22=PROVEN; analyze_m's per-file lines (the table) give both UNPROVEN, for
the cross-lane reads. Lane reds: lane 2 the serial red (F14); WJ 346/1/6. Assignment: lane 1 F0..F10, lane 2 F11..F22
with OF10, lane 3 F23..F34 with OF22. Wall 3083737 ms; phases (ms): prep 340, pgcopy 1908, store 84, index 3084, lanes
287383, verify 115104, **analysis 2308928**, wj 360991.

| key | lane | file | verdict | cause |
|---|---|---|---|---|
| F0 | 1 | cli/test/hook-learn-check.test.ts | PROVEN |  |
| F1 | 1 | cli/test/save-deadline-outbox.test.ts | UNPROVEN | door loopback (R9-1) ×3 |
| F2 | 1 | cli/test/hook-outbox-flush.test.ts | UNPROVEN | door loopback (R9-1) ×2 |
| F3 | 1 | cli/test/outbox-needs-action.test.ts | UNPROVEN | door loopback (R9-1) ×1 |
| F4 | 1 | cli/test/hook-session-guard.test.ts | PROVEN |  |
| F5 | 1 | cli/test/tensions-lifecycle.test.ts | UNPROVEN | door loopback (R9-1) ×1 |
| F6 | 1 | cli/test/import.test.ts | PROVEN |  |
| F7 | 1 | cli/test/readonly-commands.test.ts | UNPROVEN | door loopback (R9-1) ×1 |
| F8 | 1 | cli/test/rescope.test.ts | PROVEN |  |
| F9 | 1 | cli/test/list.test.ts | PROVEN |  |
| F10 | 1 | cli/test/recall.test.ts | PROVEN |  |
| OF10 | 2 | cli/test/recall.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F11 | 2 | cli/test/timeline.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F12 | 2 | cli/test/sync.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F13 | 2 | core/test/postgres-bm25-pushdown.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F14 | 2 | core/test/pglite-scope-pushdown.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F15 | 2 | core/test/postgres-adapter.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F16 | 2 | core/test/pglite-adapter.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×2699; symlink ×3 |
| F17 | 2 | core/test/postgres-auto-embed.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F18 | 2 | core/test/embedding-staleness-812.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F19 | 2 | core/test/pglite-precision.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| F20 | 2 | core/test/postgres-recall-parity.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×2699; symlink ×3 |
| F21 | 2 | core/test/postgres-recall-quality.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×2699; symlink ×3 |
| F22 | 2 | core/test/pglite-backend-selection.test.ts | UNPROVEN | read a path written by lane 1 file ×2699; symlink ×3 |
| OF22 | 3 | core/test/pglite-backend-selection.test.ts | UNPROVEN | read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F23 | 3 | core/test/pglite-vector-scope-dilution.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F24 | 3 | core/test/postgres-recall-pushdown.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F25 | 3 | core/test/packs-url.test.ts | UNPROVEN | door loopback (R9-1) ×1; read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F26 | 3 | core/test/postgres-multi-writer.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F27 | 3 | core/test/pglite-embeddings-export.test.ts | UNPROVEN | read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F28 | 3 | core/test/postgres-cold-start.test.ts | UNPROVEN | read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F29 | 3 | core/test/postgres-primary-store.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F30 | 3 | core/test/pglite-recall-wiring.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F31 | 3 | core/test/postgres-close.test.ts | UNPROVEN | read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F32 | 3 | core/test/sync-index-error.test.ts | UNPROVEN | door: connect job-start port 39105 ×1; read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F33 | 3 | core/test/postgres-inject-store-candidates-1913.test.ts | UNPROVEN | read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |
| F34 | 3 | core/test/pglite-duplicate-ids.test.ts | UNPROVEN | read a path written by lane 1 file ×53875; read a path written by lane 2 file ×17873; symlink ×4 |

### Causes, read across both

- **cli-spawn, 5 files** (save-deadline-outbox, hook-outbox-flush, outbox-needs-action, tensions-lifecycle,
  readonly-commands) and core packs-url: `door: connect loopback 127.0.0.1:<port> (R9-1: no own-endpoint exemption)`,
  in both runs: they connect to a server on loopback (R9-1 gives no exemption for a file's own endpoint).
- **9 core files connect to the egress proxy** (job-start port 36659, then 39105): pglite-adapter, postgres-recall-parity,
  postgres-recall-quality, pglite-vector-scope-dilution, postgres-recall-pushdown, postgres-multi-writer,
  postgres-primary-store, pglite-recall-wiring, sync-index-error (and OF16). The model was meant to remove this door;
  with model.onnx refused, it stays. Not shown whether these connections are the model download: the sensor records the
  connect, not the URL.
- **Every file of lane 2 and lane 3 is UNPROVEN** for reading paths that earlier lanes' files wrote under /tmp
  ("looked up as any" or "as /tmp": a directory listing or a lookup of /tmp itself) and for symlinks made in /tmp; the
  same three causes give the WJ at job level (module write /tmp; R10-2 teardown; FP-1 a). Even with no door, lanes 2..N
  are not provable while files list /tmp.
- **Analysis cost**: 2811657 ms (LANES=2) and 2308928 ms (LANES=3) against a serial run of 237370..244793 ms.

### Second gap: one executeTests call or several (shown from the engine's logs)

The patch (patch_vitest4.py at 84942cf) has no per-call log; adding one is an engine change, so none was added. What the
existing logs show: `out/order` is written only by the first call (`if (!st.pre)`), from that call's tasks' files;
`holdtimes` records every hold (pre, `R <key>` reset, `<key>` after the file); `results.json` is Vitest's own.
Checker: scratch `gap2.py OUT` (each lane record: order, holds, results).

```
LANES=2
lane 1: order 35 files (cli 13, core 22); pre holds 1; file holds 17 distinct 17; reset holds 17; 'undefined' holds 0; held in the order's sequence True; results files 17, held 17, not held [], outside the order []
lane 2: order 35 files (cli 13, core 22); pre holds 1; file holds 19 distinct 19; reset holds 19; 'undefined' holds 0; held in the order's sequence True; results files 19, held 19, not held [], outside the order []
lane v2: order 35 files (cli 13, core 22); pre holds 1; file holds 0 distinct 0; reset holds 1; 'undefined' holds 0; held in the order's sequence True; no results.json
lane wj: order 35 files (cli 13, core 22); pre holds 1; file holds 35 distinct 35; reset holds 35; 'undefined' holds 0; held in the order's sequence True; results files 35, held 35, not held [], outside the order []
LANES=3
lane 1: order 35 files (cli 13, core 22); pre holds 1; file holds 11 distinct 11; reset holds 11; 'undefined' holds 0; held in the order's sequence True; results files 11, held 11, not held [], outside the order []
lane 2: order 35 files (cli 13, core 22); pre holds 1; file holds 13 distinct 13; reset holds 13; 'undefined' holds 0; held in the order's sequence True; results files 13, held 13, not held [], outside the order []
lane 3: order 35 files (cli 13, core 22); pre holds 1; file holds 13 distinct 13; reset holds 13; 'undefined' holds 0; held in the order's sequence True; results files 13, held 13, not held [], outside the order []
lane v2: order 35 files (cli 13, core 22); pre holds 1; file holds 0 distinct 0; reset holds 1; 'undefined' holds 0; held in the order's sequence True; no results.json
lane v3: order 35 files (cli 13, core 22); pre holds 1; file holds 0 distinct 0; reset holds 1; 'undefined' holds 0; held in the order's sequence True; no results.json
lane wj: order 35 files (cli 13, core 22); pre holds 1; file holds 35 distinct 35; reset holds 35; 'undefined' holds 0; held in the order's sequence True; results files 35, held 35, not held [], outside the order []
```

So, in all 7 lane records with results across the two runs: the first (written) call carried **all 35 files of both
projects** (order: cli 13, core 22, one list, the same in every lane); **one** pre hold per lane; every assigned file
held exactly once, with a reset hold, in the order's sequence; **no hold with key "undefined"**; every file in results
held (start and end) and **none outside the order**. A second call carrying files would show a second set of holds or
results files beyond the order's; there are none. No path where a file ran without a hold or outside the order was
seen. Scope: these two runs, Vitest 4.1.1 (patch.log), the two projects together.

### Files

- /srv/sa/serial-{1,2,3}, /srv/sa/lanes2, /srv/sa/lanes3c (lanes3, lanes3b: the cut runs); /srv/sa.log.
- Scratch: sa.sh, sa3b.sh, tri84.sh, sum84.py, kinds84.py, perfile.py, gap2.py.
