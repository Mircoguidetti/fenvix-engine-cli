# Triangle exam: capir

The order is new-brain specs/20261204-triangle-exam-scan.md (d21e3f9) with Amendments 1 and 2. Lane: scan-c.

## Pins

- **Engine:** claude/m0-lanes **b5130012f** (ENGINE_PIN), merged into claude/scan-c as ad1b468. `git diff b5130012f -- harness/lanes/proto ':!harness/lanes/proto/*/*'` printed nothing before the runs and again before the driver.
- **Exam:** claude/exam-machine **2392e186d** (2392e186d3d35d0afddb5b6d71878c9a09d3d446). It is run from a git worktree at /tmp/claude-0/s/554967275221/scratchpad/exam-wt and is not copied into the branch.

## Machine

The probe and all six runs ran in one container, MEASURED by machine.json (`job.machine()`):
- 4 CPU Intel(R) Xeon(R) Processor @ 2.30GHz;
- 16087 MiB RAM;
- kernel 6.18.44-fc-v1252;
- boot id 31b8d0a2-8c8f-40ea-ab0e-4e8cfa744aae, the same in all six runs, so no redo was needed.

It is a correctness machine; the speed numbers below are this container's, not a runner's.

## Corners

| Corner | Status |
|---|---|
| 0 false greens | **not testable** on this suite (no serial red): 0 tests are red in all 3 serial runs |
| 0 false reds | **passed**: 0 false reds. 1043 tests were compared; serial and engine have 1043 per run in each of the 3 runs |
| Speed | **not comparable: a left-out step runs tests** (left_out.txt: "Verify feedback and observation deletion across database connections" and "Verify Lab workspace feedback cleanup" both run tests). files.txt is `41 41` in all six runs. Our walls, MEASURED on 4 CPU / 16087 MiB: serial median 918551 ms, engine median 1891104 ms. GitHub time: UNKNOWN (the coordinator's field). Never "passed" |

**The engine went WJ in all 3 engine runs** (next.txt `wj`), so every engine result came from rec/wj, the whole job run serially in WJ's lane. **As with plur, the first reason is the prelude's truncated path:** `analyze7 trigger: prelude fail-closed: statx truncated path`, in the probe and in each engine run. Per the coordinator, the fix for this (E1) is on claude/m0-lanes 25e0a65 (DECLARED by M0) and is not in b5130012f; I have not checked it. capir's re-run on the next pin is to be ordered with the determinism probe.

The other WJ reasons in decision.txt, the same in each engine run (1 lane):
- `FP-1 a: F2 (lane 1) wrote /tmp/lab-consumer-<random>; a lane-persistent process looked it up as any`;
- `unproven files: 41 of 41; with a network or AF_UNIX door (B4): 11` (doors such as `connect loopback 127.0.0.1:<port> (R9-1: no own-endpoint exemption)`);
- no boundary failed in the engine runs.

So the 0 false reds result is measured on WJ's results, not on lane results. The engine's test step (driver table) took 1637935 to 1748252 ms, against a serial test step of 734929 to 761045 ms, MEASURED.

## Step 1: first probe and disk (MEASURED)

- **Probe:** `tri.sh capir probe /srv/tri/capir-probe-1 2`, a 2-lane proto_m.sh. It ended with **merged.json** (decision WJ). Wall 1478001 ms. Phases in ms: prep 15815, pgcopy 6954, store 25, index 1782, lanes 517190, verify 37305, analysis 68670, wj 824762.
- **Probe WJ reasons** (decision.txt): `prelude fail-closed: statx truncated path`; teardown R10-2 of lane 1: OF19 (lane 2) wrote /tmp/tsx-1001, looked up as any; teardown R10-2 of lane 2: F2 (lane 1) wrote /tmp/lab-consumer-4lPPuQ, looked up as any; `boundary 2: FAILED: service fingerprint (canon) differs`; unproven files 42 of 42, 12 with a B4 door.
- **df on the store's filesystem** (/srv/lanes-img on /dev/vda), kB available of 264212084:
  - before the probe: 40267880;
  - before engine-1: 39457568; engine-2: 38795836; engine-3: 38134136.
- **Store real blocks**, sampled every 2 s with `du -k` while the store file existed (run_m.sh removes it at the end), peak:
  - probe: 1747672 kB;
  - engine-1: 1083136 kB;
  - engine-2: 1094444 kB;
  - engine-3: 1074992 kB.
- **du of the checkout** /home/runner/capir: 1553380 kB after the probe, 1553348 kB after each engine run.
- **Fit:** with checkout plus store under 3.4 GB against 38.1 GB or more available, it fits.
- **Stale stores:** none were found before any run.

## Steps 3 and 4: the six runs

Each run used a new OUT, checked with `[ ! -e OUT ]`. Before each run, `docker rm -f` was run on every container, then `capir/services.sh`, then machine.json was written, then `capir/job.sh` ran (with the safe.directory fix made for plur, commit d625f5f). Engine runs used LANES 1, as ordered for capir. APPDIR /srv/tri/capir-r1.

| run | serial exit / engine next | test step ms | files.txt |
|---|---|---|---|
| serial-1 | exit 0, 1043/1043 | 761045 | 41 41 |
| engine-1 | wj | 1718739 | 41 41 |
| serial-2 | exit 0, 1043/1043 | 748495 | 41 41 |
| engine-2 | wj | 1637935 | 41 41 |
| serial-3 | exit 0, 1043/1043 | 734929 | 41 41 |
| engine-3 | wj | 1748252 | 41 41 |

The serial runs have 0 failed and 0 skipped (results.json). Engine phases in ms, MEASURED:
- engine-1: prep 14153, pgcopy 7279, store 29, index 2098, lanes 856638, verify 60, analysis 42818, wj 806731;
- engine-2: prep 13115, pgcopy 8233, store 32, index 2123, lanes 807650, verify 43, analysis 47697, wj 769158;
- engine-3: prep 15405, pgcopy 7814, store 30, index 2264, lanes 895694, verify 64, analysis 48352, wj 791115.

## Step 5: reruns

None. `rules.candidates` found no candidate test: there was no outcome difference, nothing missing in the engine, nothing extra in the engine and no serial-variable test. So there was no candidate file to rerun.

## Step 6: CORNERS.md (driver output, verbatim)

````markdown
# Corners: /srv/tri/capir-r1

Engine `b5130012f` (claude/m0-lanes); exam `2392e186d3d35d0afddb5b6d71878c9a09d3d446` (harness/exam/lanes_exam.py).

| Corner | Result | Verdict |
|---|---|---|
| 0 false greens | n/a | not testable on this suite (no serial red) (tests red in all 3 serial runs: 0) |
| 0 false reds | PASS | 0 false reds |
| Speed | not comparable: a left-out step runs tests | our walls (MEASURED): serial median 918551 ms, engine median 1891104 ms, engine/serial -; GitHub: UNKNOWN (coordinator) |

- Machine (CPU, RAM): 4 CPU Intel(R) Xeon(R) Processor @ 2.30GHz, 16087 MiB; runs: 6.18.44-fc-v1252 boot 31b8d0a2: serial-1, serial-2, serial-3, engine-1, engine-2, engine-3
- Tests compared (same result in the 3 serial runs): 1043
- Tests per run: serial [1043, 1043, 1043], engine [1043, 1043, 1043]; engine next.txt ['wj', 'wj', 'wj']
  - engine-1: next wj: rec/wj/results.json
  - engine-2: next wj: rec/wj/results.json
  - engine-3: next wj: rec/wj/results.json
- Reruns (one-file reports): none; not counted: 0
- Unstable (changed in the reruns, not counted): 0; variable in serial: 0

## Wall per run (ms, MEASURED): job steps + prep + test step

| Run | Steps | Prep | Test step | Wall | Files (n of m) | Missing |
|---|---|---|---|---|---|---|
| serial-1 | 179185 | 14979 | 761045 | 955209 | 41 of 41 | - |
| serial-2 | 156825 | 13231 | 748495 | 918551 | 41 of 41 | - |
| serial-3 | 161462 | 13453 | 734929 | 909844 | 41 of 41 | - |
| engine-1 | 158212 | 14153 | 1718739 | 1891104 | 41 of 41 | - |
| engine-2 | 154838 | 13115 | 1637935 | 1805888 | 41 of 41 | - |
| engine-3 | 161809 | 15405 | 1748252 | 1925466 | 41 of 41 | - |

Steps: serial-1: {'Check out repository': 4563, 'Set up pnpm': 2225, 'Set up Node.js': 12, 'Install dependencies': 12426, 'Typecheck, test, and build': 133725, 'Verify local research configuration and recovery': 22231, 'Verify AI entry and isolated default fixture': 4003} (first run)

Left out: Set up job (runs tests: False; the runner's own job setup (action downloads); no equivalent on this machine); Exercise saved regression lifecycle with a synthetic provider (runs tests: False; after the database test steps (tsx evaluation scripts, not the test runner)); Verify feedback and observation deletion across database connections (runs tests: True; after ci.yml:564 (vitest run of feedback, runtimeObservationLifecycle, productRuns integration files; not in the order's subject)); Verify Lab workspace feedback cleanup (runs tests: True; after ci.yml:564 (pnpm --filter @talent-signal/backend test:lab-workspaces; not in the order's subject)); Preserve Lab regression fixture metadata (runs tests: False; upload-artifact (if: always()); no artifact store here); Consume the selected Lab regression (runs tests: False; if: unresolved (github.event_name == 'workflow_dispatch' and its inputs)); Preserve selected Lab regression consumption metadata (runs tests: False; if: unresolved (github.event_name == 'workflow_dispatch' and its inputs)); Post Set up Node.js (runs tests: False; post step after the test steps (pnpm cache save)); Post Set up pnpm (runs tests: False; post step after the test steps); Post Check out repository (runs tests: False; post step after the test steps); Stop containers (runs tests: False; after the test steps (the service's teardown)); Complete job (runs tests: False; the runner's own job end)

## False greens (0)

none

## False reds (0)

none

````

## Commands

All commands ran from /home/user/fenvix-engine-cli unless noted.

```
git diff b5130012f -- harness/lanes/proto ':!harness/lanes/proto/*/*'          # printed nothing
setsid nohup bash -c 'bash /tmp/claude-0/s/554967275221/scratchpad/tri.sh capir probe /srv/tri/capir-probe-1 2; if [ -s /srv/tri/capir-probe-1/merged.json ]; then bash /tmp/claude-0/s/554967275221/scratchpad/six.sh capir 1 /srv/tri/capir-r1; else echo "PROBE NO MERGED"; fi; echo CHAIN END' > /srv/tri/capir-chain.log 2>&1 < /dev/null &
cp harness/lanes/proto/capir/left_out.txt /srv/tri/capir-r1/
cd /tmp/claude-0/s/554967275221/scratchpad/exam-wt && python3 harness/exam/lanes_exam.py /srv/tri/capir-r1 --engine-sha b5130012f
```

These are the two run scripts, outside the repository, verbatim. six.sh:

```bash
#!/bin/bash
# six.sh APP LANES : the 6 runs of step 4, interleaved serial/engine, into /srv/tri/APP/
A=$1; L=$2; T=/tmp/claude-0/s/554967275221/scratchpad/tri.sh; D=${3:-/srv/tri/$A}; mkdir -p $D
for i in 1 2 3; do
  bash $T $A serial $D/serial-$i || echo "serial-$i FAILED rc=$?"
  bash $T $A engine $D/engine-$i $L || echo "engine-$i FAILED rc=$?"
done
echo SIX DONE
```

tri.sh (one run; called as `tri.sh APP serial|engine|probe RD [LANES]`):

```bash
#!/bin/bash
# tri.sh APP KIND RD [LANES] : one run of the triangle exam (specs/20261204-triangle-exam-scan.md, step 3 and 4).
#   KIND serial : docker rm -f all; services.sh; machine.json; job.sh RD; `step prep <ms>` around app_prep; serial.sh RD; files.sh RD
#   KIND engine : docker rm -f all; services.sh; machine.json; job.sh RD; proto_m.sh RD LANES; files.sh RD
#   KIND probe  : docker rm -f all; services.sh; proto_m.sh RD LANES (step 1, first probe; no job.sh, the checkout as it is)
# For engine and probe runs, df of the store's filesystem is taken before, and the store file's real blocks (du -k) are
# sampled every 2 s while it exists (peak kept), since run_m.sh removes the store at the end. du of the checkout after.
set -u
P=/home/user/fenvix-engine-cli/harness/lanes/proto; EX=/tmp/claude-0/s/554967275221/scratchpad/exam-wt
APP=$1; K=$2; RD=$3; LANES=${4:-}
[ ! -e $RD ] || { echo "OUT $RD exists: refused"; exit 2; }
ls /srv/lanes-img/store-* >/dev/null 2>&1 && { echo "stale store: $(ls /srv/lanes-img/)"; rm -f /srv/lanes-img/store-*; }
mkdir -p $RD; LOG=$RD.log; exec > >(tee -a $LOG) 2>&1
echo "== $(date -u +%FT%TZ) $APP $K $RD $LANES"
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
bash $P/$APP/services.sh || { echo "services.sh failed"; exit 3; }
python3 -c 'import sys,json;sys.path.insert(0,"'$EX'/harness/exam");import job;json.dump(job.machine(),open(sys.argv[1],"w"))' $RD/machine.json
if [ $K != probe ]; then bash $P/$APP/job.sh $RD || { echo "job.sh failed"; exit 4; }; fi
if [ $K = serial ]; then
  ( H=$P; . $P/$APP/testenv.sh; . $P/$APP/app.sh; t=$(date +%s%N); app_prep || exit 3; echo "step prep $(( ($(date +%s%N)-t)/1000000 ))" >> $RD/steps.txt ) || { echo "prep failed"; exit 5; }
  bash $P/$APP/serial.sh $RD; echo "serial exit $(cat $RD/exit) wall_ms $(cat $RD/wall_ms)"
else
  df -k /srv/lanes-img > $RD.df-before.txt; cat $RD.df-before.txt
  ( pk=0; while :; do for f in /srv/lanes-img/store-*; do [ -e $f ] && { b=$(du -k $f | cut -f1); [ $b -gt $pk ] && { pk=$b; echo "store_peak_kB $pk $f" > $RD.store-peak.txt; }; }; done; sleep 2; done ) & SP=$!
  APP=$APP bash $P/proto_m.sh $RD $LANES; kill $SP 2>/dev/null
  cat $RD.store-peak.txt 2>/dev/null; du -sk /home/runner/$APP | tee $RD.du-checkout.txt
  [ -s $RD/merged.json ] && echo "merged.json present" || echo "NO merged.json"
fi
[ $K != probe ] && bash $P/$APP/files.sh $RD
echo "== $(date -u +%FT%TZ) done $RD"
```
