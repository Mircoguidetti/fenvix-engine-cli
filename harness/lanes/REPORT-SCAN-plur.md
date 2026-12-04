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
