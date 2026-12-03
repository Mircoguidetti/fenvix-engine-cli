# Step 0 (database session): the two numbers on rekey-dev/rekey

Work order `new-brain/gstack/projects/Mircoguidetti-new-brain/specs/20261203-db-lanes-build.md`, section "Step 0".
Branch `claude/db-lanes` (from `claude/release-1` at `028dfbf65`). Prototype code: `harness/lanes/proto/`.
Machine for every MEASURED number: this container, 4 CPUs, 15 GB RAM, Linux 6.18.44 (Firecracker VM),
`ipv6.disable=1`, root, dockerd 29.9.3 (rootful), Node v24.22.3 (`/opt/node24`, the job's `node-version: 24`).

## The two numbers

| Number | Value | Label |
|---|---|---|
| **Differences against serial** | **0** (1036 tests compared, 0 serial-unstable; 3 serial runs, 3 prototype runs) | MEASURED |
| **Time against GitHub** | **UNKNOWN**: the GitHub Actions jobs API is not reachable from this session for rekey-dev/rekey (blocker below) | UNKNOWN |
| Our whole-job wall through the prototype (for when the GitHub side exists) | run 1 2378 s, run 2 1529 s, run 3 1581 s (median 1581 s), against the serial job's 503 / 487 / 460 s | MEASURED |

The prototype is **far** in BUILD step 1's sense on our own clock alone: the job through the prototype takes
about 3x the serial job on the same machine (1529 s and more against 460-503 s), because the job always goes to WJ
(below), so every run pays the lanes, the analysis and then the whole serial step. Against GitHub the number is
UNKNOWN, so the "below 1.5x" test cannot be applied; on this machine's own serial it is about 0.3x.

**The job went to WJ in all 3 runs, so the 0 differences are WJ's (the serial run), not the lanes'.** Files
unproven: 111 of 111 in every run. No file was PROVEN, so "0 PROVEN files that differ from serial" holds trivially.

## 1. The suite (step 0 item 1)

First candidate of the order's list for this session: **rekey-dev/rekey**, commit `7e6f856148c568a9de8cbf56adc3532c179f7afc`
(main on 2026-12-03). It qualifies on the three tests:
- runs Vitest: `apps/api/package.json` `"vitest": "^2.1.5"`, lockfile `vitest@2.1.9` (`grep -n vitest@ pnpm-lock.yaml`);
- Postgres 16 as a service: `.github/workflows/ci.yml` job `api-test`, `services.postgres.image: postgres:16-alpine`
  (16.16 in the image, `docker exec pgsvc postgres --version`);
- test files that call its HTTP API: 344 of 453 `apps/api` test files call Fastify's `inject(`
  (`grep -l "inject(" test/*.test.ts | wc -l`), against Postgres through Prisma.

The job measured: **"API tests (1/4)"** (`api-test`, matrix shard 1): its steps are replayed by
`harness/lanes/proto/rekey_setup.sh` (services `postgres:16-alpine` and `valkey/valkey:8.1-alpine` with the job's
health checks, checkout of the commit, pnpm 9.12.0, `pnpm install --frozen-lockfile`, `prisma generate`,
`turbo run build --filter="./packages/*"`, `CREATE DATABASE rekey_test`, durability off), as the job user `runner`
(uid 1001). The test step is the job's own: `pnpm run test:prepare && pnpm exec vitest run --shard=1/4
--reporter=default --reporter=blob`, with the step's environment (`TEST_DATABASE_URL`, `REDIS_URL`, `SUPER_ADMIN_KEY`,
`JWT_SECRET`, `NODE_OPTIONS=--max-old-space-size=6144`) plus `CI=true GITHUB_ACTIONS=true` (`rekey_env.sh`).
Changes from the job, each the same in every arm:
- `--reporter=json --outputFile.json=...` added, to compare test by test;
- no coverage: the step adds `--coverage ...` only on pushes to main and full runs (`COVERAGE_ARGS`); pull requests
  run without it. Coverage would add a per-file write the runner main reads back (an FP-1 trigger), so the main-branch
  form would go to WJ for one more reason;
- the turbo cache action (`./.github/actions/turbo-cache`) is not replayed (cold turbo build every run).

Shard 1/4 is 111 files and 1036 tests. Vitest config: `pool: 'forks'`, `poolOptions.forks.singleFork: true`
(Vitest 2, not 3: the engine's `--det-workers` override applies, `node/src/vitest/cli.js:258-273`), `globalSetup`
runs `prisma migrate deploy`, `setupFiles` truncates every domain table before each test.

## 2. The prototype (step 0 item 2)

| Piece | File | From |
|---|---|---|
| Lane builder | `proto/r2/mklane.sh` (copied unchanged), `proto/run_lane_pg.sh` | `r2/mklane.sh`, `r2/run_lane.sh` |
| Sensor | `proto/r2/sensor2.bt` (copied; `gen_sensor2.py` on this kernel gives a byte-identical file) | `r2/` |
| Hold in the real Vitest runner | `proto/vrun.mjs` | M0 order part D's observable order |
| Store snapshot, process list | `proto/r2/snap.py`, `proto/r2/lanelist.py` (copied unchanged) | `r2/` |
| Private Postgres per lane | in `run_lane_pg.sh`: `pg_basebackup` in the service, `docker cp`, overlays of the exported image root and of the copy outside the lane root, the image's `postgres` via `chroot` + `su-exec` in the lane netns on 127.0.0.1:5432 | `d1docker/` J7 |
| Fingerprint at each hold | `proto/r2/fp2.sh` (copied unchanged), after a 2 s wait for no other client backend; any change between holds = `pg:tables` write (sequence counters not used: conservative) | `d1docker/` J8 |
| Analysis | `proto/analyze7fp.py` = `r2/analyze7.py` + FP-1 (three triggers) + FP-2 + one fix (pid reuse, below) | `r2/analyze7.py` |
| Orchestration, PSR, WJ | `proto/proto_run.sh`, `proto/chain.py` | L5 |
| Comparison | `proto/compare.py` | BUILD step 4 |
| Measurement | `proto/step0.sh`, `proto/machine_prep.sh` | |

How the hold sits in Vitest 2.1.9 (`vrun.mjs`): Vitest's Node API (`createVitest`), the project's own config and the
step's CLI arguments; the pool Vitest creates is wrapped (`ctx.pool` setter). The wrapper takes the step's shard
selection once with Vitest's own `BaseSequencer.shard`, sorts by path (the engine's serial order), then dispatches one
file at a time to the real forks pool: start marker stat, the file, wait for its fork to exit, end marker stat, write
the id to `/run/fenvix/hold`, block on `/run/fenvix/ack` (open, read, close by path). Pre hold after `globalSetup`,
before the first start marker; after its ack, files not in `/run/fenvix/lane` are skipped. `singleFork` is overridden
(each file in a fresh fork), `maxWorkers=1`. At each hold the driver reports its pool workers and its own process chain
(`sh` -> `pnpm` -> `sh` -> `node`), which `lanelist.py` leaves out. FP-1's third trigger: the driver writes a hash of
the worker environment plus `getProvidedContext()` (minus `VITEST_POOL_ID`, `VITEST_WORKER_ID`) at the pre hold and
each file start.

Lanes: **2**, because the probe sensor filters at most 3 mount namespaces, this machine has 4 CPUs, and each lane
also runs a Postgres server. Files dealt round robin in serial order (lane 1 = f001, f003, ...; 56 and 55 files).

PSR in the prototype is simplified (not reached in any run): the chain is every file from the first unproven one
on, in one fresh lane, unrecorded (no checks (i)-(iii)). WJ is the step's own command on the host network with the
job's real services as the setup steps left them.

## 3. Differences against serial (step 0 item 3)

Command: `python3 harness/lanes/proto/compare.py --serial ser1 ser2 ser3 --proto pro1 pro2 pro3` (dirs under
`/srv/s0/step0/`, results committed under `harness/lanes/proto/step0-results/`).

```
serial runs 3, prototype runs 3 (WJ, WJ, WJ)
tests compared (same result in every serial run): 1036 of 1036; serial-unstable: 0
differences: 0
```

| | |
|---|---|
| Tests compared | 1036 (same result in the 3 serial runs: 1035 passed, 1 failed `test/ssrf-guard.test.ts`, a DNS check that fails in this container) |
| Differences | **0** |
| Unstable tests (10 more serial runs) | none to check (no difference) |
| Files unproven | 111 of 111, in each of the 3 runs |
| Job to WJ | yes, all 3 runs; causes below |

**What the lanes themselves gave, before WJ (information, not the reported result):** comparing the lanes' own
results with serial gives 18 differing tests in each of runs 1, 2 and 3 (the same 18), all in 3 files that use Redis
(`analytics-cache` 6, `redis-stalled` 5, `webhook-endpoint-isolation` 7). A lane has no Redis (the job's valkey service
is on the host network), and the analysis caught each of these files: `door: connect job-start port 6379`, UNPROVEN.
No difference sits in a file the analysis would have proven.

### Why every file is unproven and the job goes to WJ (run 2, after the pid-reuse fix; run 3 the same)

From `analysis.json` of each run (`harness/lanes/proto/step0-results/pro*/analysis.json`):

| Cause | Where | Kind | Effect |
|---|---|---|---|
| `connect` to `/var/run/nscd/socket` | 111 of 111 files (per-file fork) | real: glibc's name lookup, before DNS, by the test process (rekey's database URL is `localhost`) | R9-1 door: the file is UNPROVEN |
| Vitest 2.1's transformed-module cache: the runner main writes `/tmp/<random>/ssr/<hash>` while serving each file, and reads it back | every file window, both lanes | real (Vitest 2.1 internals) | L6 module rule ("module write") and FP-1 first trigger: JOB -> WJ; also an any-lookup match for ~50 files per lane |
| Prisma CLI name lookups (`connect 8.8.8.8:53`, `8.8.4.4:53`, netlink `bind`/`sendto`) in `prisma generate` (`test:prepare`) and `prisma migrate deploy` (`globalSetup`) | prelude | real: the lookups fail at `connect` in the lane, so the record cannot show the host name (`strace` in a network namespace shows the same calls) | prelude door: JOB -> WJ |
| Paths of 200 bytes or more (`/home/runner/work/rekey/rekey/node_modules/.pnpm/@prisma+client@6.10.1_prisma@6.10.1_typescript@5.9.3__typescript@5.9.3/...`) | prelude and gaps | **prototype limit**: bpftrace 0.20's string limit is 200 (the BPF stack); production reads PATH_MAX (plan L3) | prelude fail-closed: JOB -> WJ |
| Table writers | 108 of 110 database files | real: every test begins with `TRUNCATE ... RESTART IDENTITY CASCADE` | would make every database file after the first one in the other lane UNPROVEN (D2) |
| Redis | 3 files | real: no Redis in a lane | door (job-start port 6379) |
| FP-2 | none | rekey's reporters are all built in (`default`, `blob`, `json`) | |

Counted per the order's "Speed" line: FP-1 triggers per run: 2 (lane 1: lookup of the Vitest cache written by f001;
lane 2: an any-lookup matched by f001's writes); FP-2 triggers: 0. **Each one of the four "JOB -> WJ" causes above is
enough on its own**; removing the prototype limit (long paths) leaves three real ones. The table-writer rate (108 of
110) also means D2's fallback would put the next run in one lane ("more than half of its database files were table
writers").

### Prototype defects found and fixed during step 0 (each only made results more conservative)

1. `analyze7.py` keeps a pid in the job set forever. With `pid_max` 32768 and 16,394 forks per run, lane-server
   backends, `ss` and `psql` reused job pids and were read as job activity (run 1: Postgres data files such as
   `base/16385/1259` "written" by test files, teardown "connects"). Fix (`analyze7fp.py`): a fork by a process outside
   the job removes the child pid from the job set. Run 1's verdicts were made before the fix; runs 2 and 3 after.
   Run 1's WJ causes include the same four real ones plus the pid-reuse artefacts.
2. `lanelist.py` listed the lane server's child processes as leftovers (only the postmaster's pid was reported).
   Fix: the hook pids are the postmaster's whole process tree, read in the lane's `/proc` at each hold.
3. A file red made the runner main exit 1, which `analyze7` reads as a prelude or teardown red. Fix: the driver
   writes its outcome (failed files, unhandled errors); exit 1 with only file reds is not a prelude red.
4. The sensor's namespace arguments were concatenated (the `ns` files have no newline).

## 4. Time against GitHub (step 0 item 4)

**UNKNOWN.** Blocker, with the commands:
- `curl -sS https://api.github.com/repos/rekey-dev/rekey/actions/runs?per_page=1` -> HTTP 403 from this session's
  proxy: "GitHub access to this repository is not enabled for this session".
- `add_repo rekey-dev/rekey` (read) -> "Read access ... is already available: it is a public repository ... GitHub API
  tools ... do not cover unattached repositories"; API access would need attaching it with push credentials, which
  this session cannot get for a repository the founder does not own.
- The public API URL through a web fetch -> HTTP 403. `https://github.com/rekey-dev/rekey/actions/...` -> 403.

There is no fallback number. Someone with API access can produce the GitHub side with:
`gh api 'repos/rekey-dev/rekey/actions/workflows/ci.yml/runs?branch=main&status=success&per_page=10'`, then
`gh api repos/rekey-dev/rekey/actions/runs/<id>/jobs` and the job "API tests (1/4)"'s `started_at` / `completed_at`.

Our side, MEASURED (`step0.sh`; each arm a whole job from a clean checkout, services started fresh):

| Arm | Setup steps | Test step | Whole job |
|---|---|---|---|
| serial 1 | 38.8 s | 463.9 s | 502.7 s |
| serial 2 | 28.0 s | 459.2 s | 487.2 s |
| serial 3 | 28.0 s | 432.4 s | 460.4 s |
| prototype 1 | 26.4 s | 2351.3 s (lanes 821.9, analysis 1124.4 [before the pid-reuse fix], WJ 395.1) | 2377.8 s |
| prototype 2 | 25.0 s | 1503.8 s (lanes 793.4, analysis 318.0, WJ 388.4) | 1528.8 s |
| prototype 3 | 25.2 s | 1556.0 s (lanes 804.3, analysis 345.1, WJ 402.7) | 1581.2 s |

Where the prototype's time goes (MEASURED, run 2): copy 1.7 s; job-start index 2.2 s (106,350 hard-link names, 15,637
symlinks); lane servers ready in 0.22-0.30 s; two lanes of 56 and 55 files: 793 s, against 432-464 s for the whole
serial step. The two lanes are slower than one serial run because each file runs in a fresh fork (the project's own
config runs all 111 files in one shared fork, `singleFork`), under the sensor (646 MB of record per run), with a
fingerprint and a store snapshot at each of the 113 holds. Splitting these costs needs one more measurement (the
driver serially without lanes or sensor), not run before this report.

## 5. Steps that need root on the host or a rootful Docker daemon (coordinator's question, 2026-12-03)

Everything below ran as root against a rootful dockerd:
- `unshare -m -p -f -n`, the overlay mounts of `mklane.sh` and of the lane server, `mount --bind`, `mount -t proc`,
  `chroot`: root (or a user namespace with mount rights) on the host;
- bpftrace (the sensor) and mounting tracefs: root (CAP_BPF, CAP_PERFMON);
- `setpriv --reuid=1001 ...`: root;
- `docker exec -u postgres <service> pg_basebackup ...`: works against any daemon that runs the service;
- `docker cp` and then `chown -R 70:70` + `chmod 700` on the copy: the `chown` to the image's uid needs root on the
  host; under a rootless daemon the container's uid 70 is a subordinate uid on the host, so the numbers change (not
  probed here);
- `docker create` + `docker export` of the image: works against a rootless daemon; untarring with `--numeric-owner`
  keeps container uids, which under rootless are not the host uids the lane server would run as (not probed);
- `su-exec postgres` inside the chroot: needs to start as root.

## 6. What the order did not settle (written, not decided)

- Vitest 2.1's runner main writes its transformed-module cache under `/tmp/<random>` during file windows and reads it
  back. The trunk engine leaves Vitest's temporary directories out (`parallel.skipDirs`, `node/src/vitest/cli.js`),
  but plan L2 and the fixed patch name no such exclusion, so the prototype counts them. As it stands, every Vitest 2.1
  job goes to WJ through the module rule and FP-1. This is for the coordinator (M0's area).
- The `nscd` socket connect: every process that resolves a name through glibc tries `/var/run/nscd/socket` first,
  so under R9-1 every file that resolves `localhost` is UNPROVEN.
- A prelude whose tools look up an internet name (here the Prisma CLI) always opens a door in a lane, so the job goes
  to WJ.

## 7. Reproduce

```
bash harness/lanes/proto/machine_prep.sh      # lane store, tracefs, io_uring off, user runner, dockerd
bash harness/lanes/proto/step0.sh /srv/s0/step0   # 3 serial + 3 prototype whole jobs
python3 harness/lanes/proto/compare.py --serial /srv/s0/step0/ser{1,2,3} --proto /srv/s0/step0/pro{1,2,3}
```
