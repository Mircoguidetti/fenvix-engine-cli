# Triangle exam: plur

The order is new-brain specs/20261204-triangle-exam-scan.md (d21e3f9) with Amendments 1 and 2. Lane: scan-c.

## Pins

- **Engine:** claude/m0-lanes **b5130012f** (ENGINE_PIN), merged into claude/scan-c as ad1b468. `git diff b5130012f -- harness/lanes/proto ':!harness/lanes/proto/*/*'` printed nothing before the runs and after the job.sh fix below.
- **Exam:** claude/exam-machine **2392e186d** (2392e186d3d35d0afddb5b6d71878c9a09d3d446). It is run from a git worktree at /tmp/claude-0/s/554967275221/scratchpad/exam-wt and is not copied into the branch.

## Machine

All six runs and the probe ran in one container, MEASURED by machine.json (`job.machine()`):
- 4 CPU Intel(R) Xeon(R) Processor @ 2.30GHz;
- 16087 MiB RAM;
- kernel 6.18.44-fc-v1252;
- boot id 31b8d0a2-8c8f-40ea-ab0e-4e8cfa744aae, the same in all six runs, so no redo was needed.

It is a correctness machine; the speed numbers below are this container's, not a runner's.

## Corners

| Corner | Status |
|---|---|
| 0 false greens | **not testable** on this suite (no serial red): 0 tests are red in all 3 serial runs |
| 0 false reds | **passed**: 0 false reds. 122 tests were compared; the engine has 122 per run in each of the 3 runs |
| Speed | **not comparable: 11 of 1072 test files** (files.txt `11 1072`, kept as measured per Amendment 1). Our walls, MEASURED on 4 CPU / 16087 MiB: serial median 85399 ms, engine median 228893 ms. GitHub time: UNKNOWN (the coordinator's field). Never "passed" |

**The engine went WJ in all 3 engine runs** (next.txt `wj`), so every engine result came from rec/wj, the whole job run serially in WJ's lane. The reasons in decision.txt, the same in each run:
- `analyze7 trigger: prelude fail-closed: statx truncated path`;
- `boundary 2: FAILED: service fingerprint (canon) differs; service bytes since the file start differ`;
- `boundary 3: HELD`;
- `unproven files: 13 of 13; with a network or AF_UNIX door (B4): 6`.

So the 0 false reds result is measured on WJ's results, not on lane results. The engine's test step (phases.txt total - prep) took 156243 to 158950 ms, against a serial test step of 13694 to 16820 ms, MEASURED.

The lane F9 test ("fails loudly ... when the database is misconfigured") that failed in my plur scan now passes on b5130012f, which carries the lane auth fix.

## Step 1: first probe and disk (MEASURED)

- **Probe:** `tri.sh plur probe /srv/tri/plur-probe-1 2`, a 2-lane proto_m.sh. It ended with **merged.json** (decision WJ). Wall 219127 ms. Phases in ms: prep 276, pgcopy 2646, store 119, index 64206, lanes 63649, verify 27208, analysis 17542, wj 41544.
- **df on the store's filesystem** (/srv/lanes-img on /dev/vda):
  - before the probe: 40864288 kB available of 264212084;
  - before engine-1: 40714208 kB available.
- **Store real blocks**, sampled every 2 s with `du -k` while the store file existed (run_m.sh removes it at the end), peak:
  - probe: 747460 kB;
  - engine-1: 939100 kB;
  - engine-2: 941268 kB;
  - engine-3: 942504 kB.
- **du of the checkout** /home/runner/plur after each engine run: 1189476 to 1189516 kB.
- **Fit:** with checkout plus store under 2.2 GB against 40.7 GB available, it fits.
- **Stale stores:** none were found before any run.

## Steps 3 and 4: the six runs

Each run used a new OUT, checked with `[ ! -e OUT ]`. Before each run, `docker rm -f` was run on every container, then `plur/services.sh`, then machine.json was written, then `plur/job.sh` ran.

**One voided attempt:** in the first launch (/srv/tri/plur, kept as /srv/tri/plur-void-mirror), job.sh stopped before its first timed step in all six runs. Root's git refused the job user's bare mirror (`fatal: detected dubious ownership in repository at '/srv/mirrors/plur.git'`). I fixed this in the app folders (plur/job.sh and capir/job.sh read the mirror with `-c safe.directory=$M`; this is the untimed part), committed and pushed it, and reran all six in a new APPDIR, /srv/tri/plur-r2.

| run | serial exit / engine next | test step ms | files.txt |
|---|---|---|---|
| serial-1 | exit 0, 122/122 | 16820 | 11 1072 |
| engine-1 | wj | phases total 158302 | 11 1072 |
| serial-2 | exit 0, 122/122 | 13694 | 11 1072 |
| engine-2 | wj | phases total 156495 | 11 1072 |
| serial-3 | exit 0, 122/122 | 13959 | 11 1072 |
| engine-3 | wj | phases total 159232 | 11 1072 |

Engine phases in ms, MEASURED:
- engine-1: prep 324, pgcopy 2010, store 27, index 1927, lanes 44737, verify 51245, analysis 20789, wj 36372;
- engine-2: prep 252, pgcopy 1589, store 30, index 1600, lanes 43318, verify 50400, analysis 21688, wj 36714;
- engine-3: prep 282, pgcopy 1684, store 28, index 1466, lanes 43712, verify 52732, analysis 22626, wj 35810.

## Step 5: reruns

None. `rules.candidates` found no candidate test: there was no outcome difference, nothing missing in the engine, nothing extra in the engine and no serial-variable test. So there was no candidate file to rerun.

## Step 6: CORNERS.md (driver output, verbatim)

````markdown
# Corners: /srv/tri/plur-r2

Engine `b5130012f` (claude/m0-lanes); exam `2392e186d3d35d0afddb5b6d71878c9a09d3d446` (harness/exam/lanes_exam.py).

| Corner | Result | Verdict |
|---|---|---|
| 0 false greens | n/a | not testable on this suite (no serial red) (tests red in all 3 serial runs: 0) |
| 0 false reds | PASS | 0 false reds |
| Speed | not comparable: 11 of 1072 test files | our walls (MEASURED): serial median 85399 ms, engine median 228893 ms, engine/serial -; GitHub: UNKNOWN (coordinator) |

- Machine (CPU, RAM): 4 CPU Intel(R) Xeon(R) Processor @ 2.30GHz, 16087 MiB; runs: 6.18.44-fc-v1252 boot 31b8d0a2: serial-1, serial-2, serial-3, engine-1, engine-2, engine-3
- Tests compared (same result in the 3 serial runs): 122
- Tests per run: serial [122, 122, 122], engine [122, 122, 122]; engine next.txt ['wj', 'wj', 'wj']
  - engine-1: next wj: rec/wj/results.json
  - engine-2: next wj: rec/wj/results.json
  - engine-3: next wj: rec/wj/results.json
- Reruns (one-file reports): none; not counted: 0
- Unstable (changed in the reruns, not counted): 0; variable in serial: 0

## Wall per run (ms, MEASURED): job steps + prep + test step

| Run | Steps | Prep | Test step | Wall | Files (n of m) | Missing |
|---|---|---|---|---|---|---|
| serial-1 | 92304 | 348 | 16820 | 109472 | 11 of 1072 | - |
| serial-2 | 67798 | 303 | 13694 | 81795 | 11 of 1072 | - |
| serial-3 | 71193 | 247 | 13959 | 85399 | 11 of 1072 | - |
| engine-1 | 78112 | 324 | 157978 | 236414 | 11 of 1072 | - |
| engine-2 | 72398 | 252 | 156243 | 228893 | 11 of 1072 | - |
| engine-3 | 69446 | 282 | 158950 | 228678 | 11 of 1072 | - |

Steps: serial-1: {'Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262': 2376, 'Run pnpm/action-setup@b906affcce14559ad1aafd4ab0e942779e9f58b1': 1814, 'Run actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020': 11, 'Run pnpm install --frozen-lockfile': 11117, 'Install Codex for real registration tests': 7843, 'Run git config --global user.email "ci@plur.ai"': 9, 'Run git config --global user.name "PLUR CI"': 9, 'Run pnpm build': 25668, 'Type-check core (module-cycle gate)': 8650, 'Conformance vectors — no pack vector or index entry was edited by hand': 72, 'Conformance vectors — no capsule fixture or capsules.json entry was edited by hand': 66, 'Conformance vectors — verify from outside the reference, declarations included': 56, 'Type-check test suites': 25539, 'Guarantee inventory — checker self-test': 5312, 'Guarantee inventory — every stated rule is accounted for': 1552, 'KNOWN_ISSUES Stage 3b v2 tracking sentinel': 32, 'Check spec schemas are in sync with Zod': 1054, 'Assert better-sqlite3 built — the gated suites must run, not skip': 48, 'Install the outside provenance implementations': 823, 'Assert the outside implementations are importable — the conformance suite must run, not skip': 253} (first run)

Left out: Set up job (runs tests: False; the runner's own job setup (action downloads); no equivalent on this machine); Run examples (runs tests: False; after the test step (pnpm --filter @plur-ai/examples run all: example scripts, not the test runner)); Post Run actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 (runs tests: False; post step after the test step (pnpm cache save)); Post Run pnpm/action-setup@b906affcce14559ad1aafd4ab0e942779e9f58b1 (runs tests: False; post step after the test step); Post Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262 (runs tests: False; post step after the test step); Stop containers (runs tests: False; after the test step (the service's teardown)); Complete job (runs tests: False; the runner's own job end)

## False greens (0)

none

## False reds (0)

none

````

## Commands

All commands ran from /home/user/fenvix-engine-cli unless noted.

```
git diff b5130012f -- harness/lanes/proto ':!harness/lanes/proto/*/*'          # printed nothing
bash /tmp/claude-0/s/554967275221/scratchpad/tri.sh plur probe /srv/tri/plur-probe-1 2
setsid nohup bash /tmp/claude-0/s/554967275221/scratchpad/six.sh plur 3 /srv/tri/plur-r2 > /srv/tri/plur-r2-six.log 2>&1 &
cp harness/lanes/proto/plur/left_out.txt /srv/tri/plur-r2/
cd /tmp/claude-0/s/554967275221/scratchpad/exam-wt && python3 harness/exam/lanes_exam.py /srv/tri/plur-r2 --engine-sha b5130012f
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

tri.sh (one run; it is called by six.sh as `tri.sh APP serial|engine RD [LANES]`):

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
