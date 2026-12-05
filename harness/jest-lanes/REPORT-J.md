# REPORT-J: Jest lanes (block J)

## Outcome (J-11, card amendment 7): the J-8 stop line is reached on backenly

**backenly's lanes are bounded at 1.06x of serial at most (4 lanes; 1.04x on 2, 1.05x on 3), below the 1.5x stop
line. Per J-8 nothing else was tried; the decision goes to the founder.** The deciding measurement is C4 (J-9):
inside the engine, only 80 of 439 files with database traffic send the same statement sequence on each pooled
connection in 3 serial runs; those 80 files are 128.1 s of 1795.4 s of file time, so the other 365 files (1667.2 s)
take the serial path whatever else holds. The J-5 re-record (e1 + b on a corrected record, inside the engine) was
stopped on the coordinator's order: it cannot change the verdict, because the judge only removes files from lanes.
J-5's first record was void (a recorder defect, below) and decides nothing.

What stands, delivered and measured (details in the sections below):

| step | result |
|---|---|
| J-1 | Jest 30's default-lane refusal removed; unrs audited at 1.13.0 only; a false green closed (addons loaded before the sensor are judged) |
| J-2 / Amendment 3 | `node20` audited: builtin surface diffed on CI; parallel-p041 green on Node 20 after 4 fixes (lazy global carried state, Node's own env reads, Vitest 3.2.7 on Node 20, Playwright placement once per process); CI 20/22/24/26 green |
| J-3 / C5 | Prisma's library engine is a native network client (not clearable in-process); bcrypt 6.0.0 audited by measurement, pinned to its version |
| C1 | holds: every SSLRequest answered `N` (11934 in the references, 3992 in the lane) |
| J-6 | C0 by class with M0's socket-table rule and a must-fail fixture: 21 files with doors (13 DNS, 8 loopback not bound in their window) |
| J-7 | serial reference alone: 1733.4 / 1814.6 / 1896.9 s (median 1814.6 s = 30.2 min), 4590 passed / 7 failed, 0 differences between runs |
| J-9 | C4 harness (statement sequences per pooled connection) and its must-fail fixture; 80 of 439 pass inside the engine |
| tenancy-migration | timing-sensitive: fails every time under the strace sensor, and in 1 of 6 strace-free serial runs; serial path |
| the runner work | holds (pre in a custom runner; S/R/E in a wrapping environment, R per file at circus `test_fn_start`), per-lane Postgres + proxy + Redis in a namespace, M0-layout recorder |


Branch `claude/block-j`, from `claude/exam-machine` at `0404410`. Every number is MEASURED (command and what it
ran on), DECLARED (source) or UNKNOWN. Machine for every MEASURED number unless stated: this container, 4 CPUs,
15 GiB, Linux 6.18, Node 22.23.5 (`/opt/node22`), jest 30.5.2 and unrs 1.13.0 from `node/node_modules`.

## J-1: the stale Jest 30 refusal, and unrs pinned to its audited version

### What changed

1. `node/src/jest/cli.js`: the default-lane refusal for Jest 30 ("Jest 30 loads its native module resolver in
   each worker outside any test...") is removed. It was stale since the audit of `@unrs/resolver`
   (docs/NATIVE-AUDITS.md, commit 96e434ff2).
2. `crates/detpy-core/src/provable.rs`: `@unrs/resolver-binding-*` moved from the path-only list
   (`NODE_AUDITED_NATIVE`, which accepted any version) to `NODE_AUDITED_NATIVE_VERSIONED`, which accepts it only
   when the `package.json` of the binding's own package says `1.13.0`. Any other version, a missing
   `package.json` or one without a version is NOT audited, so the run is NOT PROVEN. The innermost package of
   the path is the one read (pnpm store layout). The table is in the surface digest.
3. `node/src/provable.js`: **a false green found and closed on the way.** In band (`--det-workers=1`) Jest loads
   the resolver in the main process *before* the sensor is installed, so the dlopen wrapper never saw it, and an
   unaudited unrs came out IDENTICAL. The sensor now judges, at start, the addons already loaded: in the main
   thread every `.node` shared object of the process report (`process.report.getReport().sharedObjects`), in a
   worker thread the `.node` entries of that thread's own module cache (the process report there also lists
   what the MAIN thread loaded -- Vitest's threads pool has rolldown's binding -- which a worker's JavaScript can
   only reach through a dlopen of its own, which the wrapper sees). A report that cannot be taken marks the run.
   Declared residual: a direct `process.dlopen` (not through `require`) made in a worker THREAD before the
   sensor starts is not seen; only the runner's worker bootstrap and the engine run there before it.
4. Docs: `docs/LIMITS.md` P6 closed (and P5's "not the default" sentence corrected: lanes are now the Jest
   default), `docs/NATIVE-AUDITS.md` states that the version is enforced.

### Tests

`node/test/jest30-unrs-audit.test.js` (8 files, 24 tests, two runs per case, `fenvix verify` on the pair):

| case | verdict | label |
|---|---|---|
| jest 30.5.2 + unrs 1.13.0, `--det-workers=4` | `IDENTICAL`, `covered by Level 0: 24`, `not proven: 0` | MEASURED |
| same, default lane count | no `parallel refused` line, runs in lanes | MEASURED |
| jest 30.5.2 + unrs 1.11.1 (npm, `overrides`), `--det-workers=4` | `NOT PROVEN` 24/24, reason `native:.../@unrs/resolver-binding-linux-x64-gnu/resolver.linux-x64-gnu.node` | MEASURED |
| jest 30.5.2 + unrs 1.11.1, `--det-workers=1` (in band) | before fix 3: `IDENTICAL`, `covered by Level 0: 24` (**false green**); after: `NOT PROVEN`, `reasons: native=24` | MEASURED |

Command: `cd node && node --test test/jest30-unrs-audit.test.js` -> `# pass 2 # fail 0` (16 s).
Red before green: with the core change stashed (path match, any version) the unaudited case fails
(`not ok 1 - jest 30.5.2 + an unaudited unrs (1.11.1) is NOT PROVEN`), MEASURED.
`cargo test -p detpy-core --lib` -> 203 passed, 0 failed (new: `the_unrs_resolver_is_audited_only_at_the_measured_version`).

No over-refusal from fix 3 on Vitest 5.1 (4 files, two runs each, `fenvix verify`): `--pool=threads`
IDENTICAL, `--pool=forks` IDENTICAL, MEASURED. (The first version of fix 3 used the process report in every
thread and made `--pool=threads` NOT PROVEN with `native:.../@rolldown/binding-linux-x64-gnu/...`: a false red,
fixed before commit.)

`node/test/parallel-p041.test.js` now expects Jest's default to be lanes (no refusal line).

Regressions, MEASURED (`node --test --test-concurrency=1 test/<file>`, this container, after all J-1 changes):
`parallel-p041` 38/38 pass, `native-work` 5/5, `runners-p041` 23/23, `cache-p041` 36/36 (after updating G-1586: it asserted the per-file refusal of a DEFAULT Jest run, which is now lanes; it now pins `--det-workers=1` for the per-file reason and also checks the project-level refusal in lanes: never reused, and a change fails the cached run like a fresh one; before the update it failed 1 of 36).
The whole `node/test` suite was not run here (UNKNOWN beyond these files); CI runs `parallel-p041` and the J-1 test
on every Node of the matrix.

## J-2: the Node 20 audit -- the surface MEASURED on CI, `node20` added

Running Node 20 in this container was refused by the session's permission classifier (Node 20.20.2 downloaded,
sha256 equal to `SHASUMS256.txt`: `df770b2a...007d`, MEASURED; extracting/running it and `nvm install` refused). I did
not work around it. The coordinator accepted the CI route: `node20` enters `AUDITED_RUNTIMES` only from the CI
measurement.

The measurement (MEASURED, GitHub Actions `ubuntu-latest`, run 47511432320, job "builtin surface node 20 vs 22" of
`.github/workflows/parallel-node.yml`: `harness/jest-lanes/surface.js` under Node 20.20.2 and then 22.23.5 on the same
runner, diffed by `harness/jest-lanes/surfdiff.js`, printed into the job log). Names = public builtin modules, their
own exports with type, the prototype names of function exports, `globalThis`, `process`:

```
SURFACE DIFF v20.20.2 (3362 names) vs v22.23.5 (3621 names)
ONLY IN v20.20.2: 20
  - module:constants.EXTENSIONLESS_FORMAT_JAVASCRIPT (number)
  - module:constants.EXTENSIONLESS_FORMAT_WASM (number)
  - module:crypto.Cipher#_flush / #_transform / #final / #getAuthTag / #setAAD / #setAutoPadding / #update (proto)
  - module:crypto.Decipher#_flush / #_transform / #final / #setAAD / #setAuthTag / #setAutoPadding / #update (proto)
  - module:crypto.createCipher (function)
  - module:crypto.createDecipher (function)
  - module:fs.Stats#isFile (proto)
  - module:stream.Readable#asIndexedPairs (proto)
ONLY IN v22.23.5: 279   (absent in Node 20: an absent name adds no channel)
TYPE DIFFERS: 3
  ~ module:crypto.Cipher: function vs undefined
  ~ module:crypto.Decipher: function vs undefined
  ~ module:sqlite: {"error":"ERR_UNKNOWN_BUILTIN_MODULE"} vs module
```

The closed-world argument (provable.rs:20-33) applied to the 20 Node-20-only names, with the table's own answers
(MEASURED, `provableAccount` of the built addon):

| name | table answer | why it is safe |
|---|---|---|
| `constants.EXTENSIONLESS_FORMAT_*` | pure module | numbers |
| `crypto.Cipher`, `crypto.Decipher` and their prototype methods | `pure` | the same cipher objects `createCipheriv` (`pure`) returns |
| `crypto.createCipher`, `crypto.createDecipher` | **`unaccounted`** | default-deny: the sensor wraps them, a call makes the test NOT PROVEN |
| `fs.Stats#isFile` | `fs.Stats`: `pure` | a method of a stat result already recorded |
| `stream.Readable#asIndexedPairs` | pure module | a stream helper over data in the process |

`sqlite` is missing in Node 20 (no module, no channel). So no Node 20 name reaches outside state while the table
calls it accounted. **`node20` was added at 09a50823 and taken out again** (see "Node 20 in CI" below); the text
that follows describes the state at 09a50823: **`node20` is added to `AUDITED_RUNTIMES`**, with a unit test
(`node20_is_audited_and_its_only_callables_are_default_denied`). `cargo test -p detpy-core --lib`: 204 passed.
Node 20 in CI: the matrix leg runs `parallel-p041` and the J-1 test on Node 20 (the first run, before `node20` was
added, failed there as expected: "the engine's accounting table was not audited against node20"). The whole
`node/test` suite on Node 20: not run (UNKNOWN).

Also found on the way: `prove.sh` (the matrix's proof steps) compared two runs under the host epoch, so every test
came out DIVERGENT on the `clock` input (471/471 on ufo, Nodes 22/24/26; not caused by block J). It now pins
`--det-epoch=fixed`, as the node tests do for run comparisons.

### Node 20 in CI, with node20 listed: 8 failures -- node20 taken out again

CI run 47512033857 (head 960643a0, MEASURED): Nodes 22, 24, 26 all green, the proof steps included (prove.sh fix).
Node 20 failed `node/test/parallel-p041.test.js`, 8 subtests that pass on 22/24/26:
- vitest placement effects: "P1 shared path" (the two files' write to one path was NOT reported as a cross-worker
  hazard, so the lane-caused failure was not re-run: status 2) and "P1 fixed port";
- jest parallel lanes: "parallel fingerprints equal the serial ones" (the `timers N` tests' fingerprints differ
  between serial and 4 lanes; every other test equal), "cache: recorded in parallel, reused serially", "a
  cross-worker write/read is reported", "a read of the worker or pool id", "state a file leaves in its worker
  process", "Jest workerThreads".
A missed write in the capture is a path to a false green (cache reuse, a hazard nobody re-runs), so the surface
argument alone must not admit Node 20. **`node20` is NOT in `AUDITED_RUNTIMES`** (taken out again; unit test
`node20_is_not_audited_yet_and_its_only_callables_are_default_denied`). backenly on Node 20 therefore stays NOT
PROVEN in-process. To admit it: find why the capture and the timers differ on Node 20 (debugging needs a Node 20
runtime: CI only, from this session), fix, and see `parallel-p041` green on 20.

### Node 20: the 8 failures, diagnosed (Amendment 3)

Read from the CI log of run 47512033857 (MEASURED), in the order Amendment 3 sets:

1. **"The missed shared-path hazard" was not missed.** On Node 20 the vitest P1 shared-path run printed
   `CROSS-WORKER read-write shared.log ...`, re-ran both files in one lane, and both passed. The assertion that failed
   is the exit code: 2, where the test expects 1, because **Vitest's own reporter errored** (the stack ends in
   `DefaultReporter.reportSummary`). Vitest 5.1.0 declares `"engines": {"node": "^22.12.0 || ^24.0.0 || >=26.0.0"}`
   (READ, `node/node_modules/vitest/package.json`): Node 20 is outside the runner's support. The Jest P1 shared-path
   and fixed-port tests PASSED on Node 20, so the same write IS reported as a hazard there. The vitest P1 fixed-port
   failure is the same exit-code shape. To be confirmed by the candidate job (below), which prints the engines and
   runs the vitest leg separately.
2. **The Jest failures share one cause: `CARRIED STATE globalThis.TextDecoder`** on every file after the first in a
   worker. Node 20 defines `TextDecoder` lazily (`defineLazyProperties`: an accessor whose first read redefines it as
   a data property holding the value it returned), so the carried-state snapshot saw a new descriptor though no file
   changed the value. Consequences seen in the log: files after the first are "not cached" (cache, cross-worker,
   worker-id, carried-state and workerThreads subtests expected them cached or not flagged). This is a false
   fail-closed, never a false green. **Fixed** (node/src/parallel.js `sameShared`): accessor -> data counts as
   unchanged only when the OLD getter, called now, returns exactly the new value; every other change stays a change.
   Test `node/test/lazy-global-carry.test.js`: a lazy global defined by the test environment module reproduces the
   Node 20 symptom on Node 22 (red before the fix, green after); a unit test checks that "accessor -> another value",
   "getter replaced", "value replaced", "data -> accessor" and "removed" are all still changes. parallel-p041 on
   Node 22: 38/38 after the fix.
3. The Jest `timers` fingerprints (serial vs lanes) are not explained yet: the candidate job's run decides whether
   they follow from (2).

CI for this: job `node20-candidate` in parallel-node.yml builds the engine with `node20` added to the table in that
job only (never committed) and runs, on Node 20, the lazy-global test, the J-1 test, and parallel-p041 per runner.

### Node 20: all of parallel-p041 passes on Node 20 -- node20 audited (Amendment 3 closed)

CI run 47518597992 (head 36e6df1d, MEASURED), job "node 20 candidate" (node20 added to the table inside the job only):
lazy-global test 2/2, runtime-env-read 1/1, J-1 test 2/2, parallel-p041 Jest leg all pass, Vitest leg (3.2.7) all
pass; Nodes 22, 24, 26 green. The fixes, each with a test that is red before and green after:

| Node 20 failure | cause | fix |
|---|---|---|
| Jest: cache, cross-worker, worker id, carried state, workerThreads | `CARRIED STATE globalThis.TextDecoder`: Node 20 defines it lazily (`defineLazyProperties`) | `sameShared`: accessor -> data is unchanged only when the old getter returns exactly the new value (`lazy-global-carry.test.js`) |
| Jest: fingerprints serial vs lanes, `test.concurrent` | `env.get NODE_V8_COVERAGE` / `FORCE_COLOR` recorded in whichever test first compiled a module or formatted an error (Node 20 reads them in its internals) | a read whose reader is Node's own code (`node:`/`internal/` frame) is noted outside the test (header list, counted by the verifier for every test) (`runtime-env-read.test.js`) |
| Vitest P1 shared path / fixed port | not a missed hazard: the hazard WAS reported and re-run; Vitest 5.1's own reporter errors on Node 20 (exit 2). Vitest 5.1 declares `node: ^22.12 \|\| ^24 \|\| >=26` | the Node 20 leg runs Vitest 3.2.7 (supports Node 20) |
| Playwright placement (both legs) | `register.js` runs twice in a Playwright worker on Node 20, the two loads sharing neither `globalThis` nor the env view | one report per process through an atomic per-pid marker file |

**`node20` is in `AUDITED_RUNTIMES`** (unit test `node20_is_audited_and_its_only_callables_are_default_denied`; the CI
job "node 20" now runs on the committed table and checks that it says node20). Local Node 22 regressions after the
fixes: controls 16/16, p1-a-env-outside 8/8, parallel-p041 38/38, cache-p041 36/36.

## J-3: does backenly load `@prisma/client`'s native engine? Yes. Audit: not clearable

backenly at `bb01014dc65d394f0e73de285a431893350142f7` (default-branch HEAD, 2026-12-05): `@prisma/client` 5.22.0
(MEASURED, `node_modules/@prisma/client/package.json` after `npm ci`), `generator client { provider =
"prisma-client-js" }` with no `engineType`, so the default **library** engine:
`node_modules/.prisma/client/libquery_engine-debian-openssl-3.0.x.so.node`, loaded with `process.dlopen`.
`jest.setup.js` constructs a `PrismaClient` in every node-environment file; the engine is loaded when a client
first connects or queries.

Measurement (MEASURED, this container, Node 22.23.5, Postgres 16 on 127.0.0.1:5432;
`harness/jest-lanes/j3/prisma_probe.js` under `strace -f` over `openat, newfstatat, stat, lstat, statx,
getdents64, getrandom, clock_gettime, gettimeofday, socket, connect, readlink, uname, getpid, read, write, sendto,
recvfrom, sendmsg, recvmsg, bind, getsockname, getpeername, poll, epoll_wait, ioctl, futex`; excerpt in
`harness/jest-lanes/j3/strace-excerpt.txt`):

| window | syscalls |
|---|---|
| load + `$connect()` (MARK-LOAD to MARK-START) | futex 102, read 76, getpid 22, openat 17, statx 13, getrandom 11, write 8, epoll_wait 8, sendto 7, recvfrom 7, getdents64 3, newfstatat 2, socket 1, connect 1 |
| 50 `$queryRaw` (MARK-START to MARK-END) | futex 483, epoll_wait 88, write 81, sendto 59, recvfrom 58, read 50, getpid 11, socket 1, connect 1, getrandom 1 |

What it asks for, from its own C/Rust code: a TCP connection to the database (`connect` 127.0.0.1:5432), a TLS
handshake on it (`sendto`/`recvfrom` of TLS records), **a second connection opened during the queries** (its pool),
`getrandom` (TLS), `/etc/os-release`, the system CA bundle and `/usr/lib/ssl/certs/*`, `getdents64` of a
directory, `getpid`.

Verdict: **it cannot be audited into the table.** unrs was cleared because everything it reads is already a run
input the engine records. Prisma's engine is a network client: what it reads is the database's answers, which no
in-process sensor sees (the same class as the `libpq` hint in the verifier). By the rule its tests stay **NOT
PROVEN** in the engine's in-process proof, whatever the Node version. What could cover the database's answers is a
service-level proof outside the process (the lanes' fingerprints, J-4), not the native-addon table.
Also native in backenly's tree and not audited (not measured here): `bcrypt` 6 (`bcrypt` is a dependency).


## J-3b / C5: bcrypt 6.0.0 audited (Amendment 2)

My first C5 verdict (salt from OpenSSL entropy the engine does not control) was wrong about where the salt comes
from: bcrypt 6 draws it in JavaScript (`crypto.randomBytes(16)`, `bcrypt.js:25` and `:71-77`), which the engine seeds.
Amendment 2's two measurements:

| | result | label |
|---|---|---|
| (a) native part alone between markers (fixed salt bytes; gen_salt, hash, compare, sync and async, 20 each) | `read 60 write 60` (threadpool wake-up fd), no `getrandom`, no random-device open | MEASURED, `j3/bcrypt_native_probe.js` under strace |
| (b) under the engine, `bcrypt.hash('pw', 4)`: same seed twice | same hash, verify IDENTICAL | MEASURED, `node/test/bcrypt-audit.test.js` |
| (b) another seed (`--det-seed=1`) | another hash | MEASURED |
| (b) the entropy event | `crypto.randomBytes` at `<deps>/bcrypt/bcrypt.js:71`, `16:<digest>` | MEASURED |
| bcrypt 6.0.0 before the table change | NOT PROVEN, `reasons: native=1` | MEASURED |
| bcrypt 5.1.1 (real install, its own binary) after the change | NOT PROVEN, `reasons: native=1` | MEASURED |

So bcrypt 6.0.0 enters `NODE_AUDITED_NATIVE_VERSIONED` at its exact version (`cargo test`: 205 passed, new test
`bcrypt_is_audited_only_at_6_0_0`; `node --test test/bcrypt-audit.test.js`: 2/2). Evidence in docs/NATIVE-AUDITS.md.
A salt drawn before the streams are seeded is a real, observed draw (seeds.js:10-14, DECLARED from the source): its
digest is in the fingerprint, so it cannot come out identical by itself.

## J-4: the Jest lanes prototype on backenly -- STOPPED at the speed bound (below 1.5x)

### What was built (harness/jest-lanes, Python and Node hooks; a measurement, not the build)

| piece | file | what it does |
|---|---|---|
| lane | `lane.sh` | its own network and mount namespaces (loopback only, private `/tmp`); a copy of the job-start cluster on 127.0.0.1:15432 (`ssl=off`); `proxy.py` on the job's 5432; an empty Redis on 6379; the job as user `runner` under `strace -f` (connect and bind) |
| proxy | `proxy.py` | M0's proxy (per-connection byte hashes per hold interval) plus the SSLRequest answer per connection (Amendment 1, C1) |
| pre hold | `runner.js` | custom Jest runner: hold `P` before any file, then the lane's file list (handed over at the hold) |
| per-file holds | `holdenv.js` | wraps the project's test environment: `S` before setup, `R` at the first circus `test_fn_start` of each file (per file, not per process), `E` after teardown |
| controller | `ctl.py` | at each hold: per-database `pg_stat_user_tables`/`statio` counters, relfilenodes, catalog hash, database and role lists, Redis commands and digest, the proxy interval; waits for the file's backends to exit at `E` |
| rule | `analyze.py` | the cross-lane rule (below) on the records |
| serial | `run_serial.sh` | CI's step as written (`--ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json`), from the job-start cluster |

### The suite and the machine

- backenly `bb01014dc65d394f0e73de285a431893350142f7` (default-branch HEAD, 2026-12-05). It resolves **Jest 29.7.0**
  (`"jest": "^29.7.0"`), not 30.5.2 as the facts said (MEASURED, `node_modules/jest/package.json`). 445
  database-backed suites (`.github/database-backed-suites.txt` at that sha), 4597 tests.
- This container, 4 CPUs, Node 22.23.5 (Node 20 cannot run here, J-2), Postgres 16 + pgvector 0.6.0 (apt), Redis 7,
  no PostgREST binary (no Docker daemon) -- so `pgrst-host.spec.ts` fails in every arm.
- The job-start state: `prisma db push` into an empty `backenly_test`, then a copy of the whole cluster; every run
  starts from that copy. The service answers `N` to SSLRequest (postgres:16's default `ssl=off`; the container's
  Ubuntu default was `ssl=on`, which is where J-3's TLS came from).

### Numbers

| | value | label |
|---|---|---|
| serial reference (CI's command, plain) | 1823.0 s wall; 4597 tests: 4590 passed, 7 failed in 4 files (pgrst-host: no PostgREST; regional-bootstrap; restart-recovery; dependency-failure-redis) | MEASURED, one run, `run_serial.sh`; the wall is inflated by my builds and tests running beside it (contaminated) |
| exam's serial | 1651.5 s | MEASURED by the exam session (other machine) |
| GitHub job | 31.38 min | DECLARED (coordinator, n=5) |
| one lane, every file, with holds | 2387.8 s; 1341 holds, median 283 ms, 413 s in holds | MEASURED, `lane.sh` |
| one lane vs serial, test by test | 2 differences, both in `tenancy-migration.spec.ts` (grants of role `authenticated` on `notes`), 0 missing | MEASURED, `compare.py`; cause: see below |

### The cross-lane rule on backenly (MEASURED records, rule as M0's, at table granularity)

Per file, from the counters at its `S` and `E` holds: R = relations whose read counters moved (plus, for any
database it touched, that database's catalog and the cluster's database and role lists), W = relations whose write
counters or relfilenode moved, catalog, database list, role list, Redis digest; a write is also a read. Lanes are
contiguous slices of the serial order, each from the job-start state; a file of lane i is PROVEN only if nothing it
reads was written by an earlier slice (taint propagates through what an UNPROVEN file writes). Upper bound on speed =
serial / (longest slice + the serial times of the UNPROVEN files).

| lanes | PROVEN | UNPROVEN | speed upper bound |
|---|---|---|---|
| 2 | 164 | 287 | 1.04x |
| 3 | 92 | 359 | 0.97x |
| 4 | 68 | 383 | **1.06x** |

(451 file records: 445 suites, some started twice by `workerIdleMemoryLimit` restarts. MEASURED records, ESTIMATED
bound -- the fallback is costed at one serial run of each UNPROVEN file, which is a lower bound on its real cost.)

**What limits it: shared mutable tables, not the machinery.** 392 of 445 files write `public.users` and 394 read
it; 385 write `public.projects` and 403 read it; 408 read the cluster's role list and 9 files change it. Almost every
file creates its own user and project and reads those tables, so at table granularity every file reads what every
earlier file wrote. That is M0's finding on rekey (1 of 110 cuts provable) again.

And independently of the database, **C0 fails for 107 files**: in their own window they connect to something other
than the proxied database port -- 80 to loopback servers or clusters the test starts itself (many backenly suites
`initdb` their own Postgres), 13 to DNS (`8.8.8.8:53`/`8.8.4.4:53`, unreachable in the lane, reachable in serial), 14
to unix sockets under `/tmp`, 8 under `/var` (`/var/run/docker.sock`). Under C0 and M0's door rule those go to the
serial path whatever the database says.

### Amendment 1's conditions, as far as measured

| | result | label |
|---|---|---|
| C0 one destination | fails for 107 of 445 files (above) | MEASURED, strace in the lane |
| C1 plaintext | holds: 3992 SSLRequests in the one-lane run, every answer `N` | MEASURED, proxy |
| C2 machine reads | not measured (stopped) | UNKNOWN |
| C3 / C4 hashes across pids and runs | not measured (stopped; needs 3 serial runs through the proxy) | UNKNOWN |
| C5 bcrypt | bcrypt 6.0.0 audited (section C5) | MEASURED |

### The two numbers asked for

- **Differences against serial: not measured in lanes** -- the run was stopped before lanes because the bound is
  1.06x. Under the rule the job would report 68 lane results and run 383 files serially; the one-lane run (the lanes'
  machinery with one lane) differs from plain serial in 2 tests (classification below).
- **Job wall vs 31.38 min: not measured** (no lane run). The bound says at most 1.06x of serial on 4 lanes.

### What would lift it (not done: the order says stop)

- A row-level read set instead of a table-level one: backenly's files create rows with fresh ids and read them by
  key, so they may well not read each other's rows; telling that apart needs statement-level evidence (the server's
  statement log or the proxy parsing queries), a much larger instrument than counters.
- Or a per-file database state the suite itself guarantees (a reset), which backenly does not have.
- C0's doors: the loopback servers and `initdb` clusters a test starts need the M0 bind-in-window rule (R9-1/R9-2), and
  DNS needs the job's resolver inside the lane.

### The 2 `tenancy-migration` differences: caused by the lane, deterministic (classification, Amendment 4 J-7)

The first three files of the order (`regional-bootstrap`, `project-region`, `tenancy-migration`), twice in plain
serial (`run_serial.sh`, host) and twice in a lane (`lane.sh`), MEASURED:

| run | regional-bootstrap | project-region | tenancy-migration |
|---|---|---|---|
| serial 1, 2 | failed (1, PostgREST) | passed | **passed** |
| lane 1, 2 | failed (1, PostgREST) | passed | **failed (2)** |

So the 2 differences are not a flake: the lane makes them, every time. That is a **false red of ours** and must be
fixed (Amendment 4). What is known so far: the failing assertions are on the grants the test sees for role
`authenticated` on its table `notes` (`before.carried` already holds INSERT/UPDATE/DELETE in the lane: a schema
registration ran before the test's snapshot); the file starts its own `initdb` cluster. Two variables differ between
the arms and are being separated: the lane's own environment (network namespace, private `/tmp`, the proxy, the
lane's Postgres copy) and the holds (synchronous, they stop the worker's event loop). Also seen: the two arms ran the
files in a different order (serial: regional, tenancy, project-region; lane: regional, project-region, tenancy --
Jest's sequencer orders by the durations it cached in `/tmp`, which the lane's private `/tmp` does not have), but the
full one-lane run had the same order as serial and still failed, so order alone does not explain it.

## Amendment 4: J-6 and J-7

### J-7: the serial reference, alone on the machine (MEASURED)

`SERIALREF=1 lane.sh` (`j7.sh`): CI's command as written, on the host's network and `/tmp`, a cold Jest cache each
time, the job-start cluster copy behind the proxy (so C4 can be read), holds that only close the proxy's interval.
Nothing else ran on the machine.

| run | wall | tests |
|---|---|---|
| ref1 | 1733.4 s | 4590 passed, 7 failed |
| ref2 | 1814.6 s | 4590 passed, 7 failed |
| ref3 | 1896.9 s | 4590 passed, 7 failed |
| **median** | **1814.6 s (30.2 min)** | test by test: 0 differences between the three, and 0 against the earlier plain serial run |

(The walls rise run after run by about 80 s; the cause is not measured -- the host's `/tmp` and the leftovers the
suite leaves there are the candidates.) The exam measured 1651.5 s on its machine; GitHub 31.38 min (DECLARED).

**C4 fails broadly** (per-connection proxy hashes per file, equal in the 3 runs): 6 of 439 files with database traffic
are equal. The rest: 276 differ in bytes and in byte counts, 121 have the same byte counts with other bytes, 35 the
same total split differently across connections, 1 the same hashes in another order. These runs are plain Jest,
without the engine's controls, so ids and timestamps drawn in JavaScript differ between runs as well as the
server's own (`now()`, generated keys); C4 under the engine's controls is NOT measured (UNKNOWN). By Amendment 1, a
file whose hashes differ takes the serial path.

C1 holds on all three: 11934 SSLRequests, every answer `N`.

### The 2 `tenancy-migration` differences: caused by the prototype's strace sensor

Separated on the first three files (one run per arm, MEASURED; earlier strace arms failed 4 of 4):

| lane variant | tenancy-migration |
|---|---|
| namespace, private `/tmp`, light holds, **strace** | failed |
| namespace, private `/tmp`, light holds, no strace | passed |
| namespace, host `/tmp`, light holds, no strace | passed |
| host network (the 3 references: proxy, light holds, no strace) | passed (3 of 3) |

So the lane's environment and the holds are not the cause: the ptrace stops of the connect/bind sensor change the
timing of a background schema registration the file depends on (its `before.carried` already holds the API roles'
grants). It is a false red of ours, made by the measurement instrument. The build's sensor is not strace (M0's is
eBPF, which stops nothing); with strace, this file's lane result must not be trusted, and in the counts below it
takes the serial path.

### J-6: C0 by class (M0's bind-in-window rule, with the socket table)

`c0.py`: a connect in a file's window (or in the gap before it) to the lane's proxied database port is C0's target;
to the lane's Redis, a lane service; to a loopback port or unix path is the file's OWN only when a process of the job
bound it (return 0) inside the same window -- exactly, or with port 0 for an ephemeral port -- and it was NOT
listening in the lane's socket table at the file's `S` hold (M0 R8-1). DNS, any non-loopback address,
`/var/run/docker.sock` and everything else are doors: the file takes the serial path.

Must-fail fixture `fixtures/c0_fixture.sh` (Jest 30, a lane, strace, holds; MEASURED): `a` listens on 45999 and keeps
it; `b` connects to it -> **DOOR "listening before the file started (a leftover)"**; `c` listens on port 0 and connects
to itself -> not a door. 3 passed.

## J-5 (Amendment 4): the judge e1 + b on backenly -- first record VOID (a recorder defect), re-record queued

First record (`j5.sh`, plain Jest, MEASURED): serial A 3413.7 s, 4588 passed / 9 failed (the 2 tenancy-migration of
the strace sensor included), 443 reset-hold fingerprints, 444 fresh-at-k lanes (442 reached their reset hold); statement
log 345 MB, 421440 statements (1674 harness statements left out), 29616 distinct texts (EXPLAIN accepted 4638,
transaction control 329, refused 24649).

- `scan.py` (unchanged): **0 provable cuts of 444**; 442 fail on "service fingerprint (canon) differs; service bytes
  since the file start differ (1 connections in the lane, N in the verification)".
- `rl3.py` RL3b (`RL3_REFUSED=r211`, unchanged rules): judged **0 cuts**, because it takes only the fingerprint-only cuts
  (bytes equal), and there were none: (i), (ii), (iii) all "provable cuts 0, S 1".

**Why that result does not count:** M0's lane marks the proxy at every main hold, so the bytes of a reset hold are
"since the file start"; my recorder (`m0rec.py`) marked it only at reset holds, so serial's interval for file k began
at file k-1's reset hold and carried k-1's tail (hence "1 connection in the lane, N in the verification"). Every cut's
bytes comparison was therefore made over the wrong interval. Fixed (the proxy is marked at the pre hold and after each
file, `bytes-<id>.json`, as M0's). The record is re-made by `j5b.sh` after J-9.

**One deliberate difference from M0's runs:** the re-record runs the job inside the engine (`detjs --det`,
`FENVIX_JOB_SERVICES=2`: seeds on, real clocks), as the build would run it -- serial A and every fresh-at-k then draw
the same per-test seeds, so ids generated in JavaScript stop differing between them; the server's clock and its
generated keys still differ. M0's rekey runs used the runner without the engine.

Plumbing edits to the copied judge (recorded in `m0/SOURCE`, no rule touched): rl3.py's scratch-server user/database
from RL3_USER/RL3_DB; an over-long statement text goes to psql through stdin. Also seen in the first record: 68716
refused executions of kind "other" (DDL on the projects' own schemas: CREATE TABLE/POLICY, ALTER TABLE, DO blocks,
GRANT ...), which RL3b treats as reading every differing relation -- backenly creates and alters schemas in almost
every file, so this is likely what decides the cuts once they reach rl3.

## J-9 (Amendment 5): C4 on the statement sequences, inside the engine -- 80 of 439 files pass

Three serial runs of CI's command inside the engine (`j9.sh`: `detjs jest --det`, `FENVIX_JOB_SERVICES=2`, seeds on,
real clocks; cheap holds; the proxy with `PROXY_C2S=1` recording, per pooled connection and per hold interval, the
ordered statement texts the job sends, parameters left out -- simple Query text, and the prepared statement's text at
every Bind). `c4.py`: a file passes when its list of per-connection sequences (connections in first-use order) is equal
in the three runs. MEASURED:

| | value |
|---|---|
| engine runs | 1939.9 s, 1864.4 s, 2104.5 s (other work shared the machine during run 1; not used for time) |
| tests | runs 1 and 2: 4590 passed / 7 failed, 0 differences against the plain serial references; run 3: 4588 / 9, the 2 extra are tenancy-migration (below) |
| files with database statements | 439 |
| **C4 PASS** | **80** |
| C4 FAIL | 359: 297 "another split or other statements", 60 "another number of connections", 2 "same sequences, other connection order" |
| of the 359, by statement counts | 269 the same total number of statements split differently across the connections (the pool split C4 is for); 55 the same count on every connection with other texts (literals in the text, or another order); 35 another number of statements |

Must-fail fixture `fixtures/c4_fixture.sh` (MEASURED): a file whose two queries go through one pooled connection in one
run and two in the other FAILS ("another number of connections"); a fixed single-query file PASSES.

**What C4 alone does to the bound:** the 80 passing files hold 128.1 s of the 1795.4 s of file time (medians of the 3
plain references); the other 365 files, 1667.2 s, take the serial path. Even if every C4-passing file were proven and
the lanes were perfectly balanced, the bound is **1.04x (2 lanes), 1.05x (3), 1.06x (4)**. J-5's judge can only take
files out of the lanes, never add them, so **J-8 cannot exceed 1.06x whatever the re-record shows. That is below the
1.5x stop line.**

### tenancy-migration, reclassified: a timing-sensitive file, not only the strace sensor's

Engine run 3 (serial, the host's network, no strace) failed the same 2 tests. So strace makes it fail every time, but
it also fails without strace when the run is slower: 1 of 6 strace-free serial runs (3 plain, 3 engine). It is timing
sensitive (a flake by Amendment 4's evidence rule: it fails in a serial run with nothing of the lanes involved), and it
stays on the serial path.


## J-11: stopped

The J-5 re-record was stopped on the coordinator's order (amendment 7) before its serial record finished; its partial
data is not used. Every process of the measurements was ended and the machine freed. J-8's number is the C4 bound
above (1.06x at most, an upper bound: MEASURED file times, ESTIMATED perfect balance and proof of every C4-pass file).
Waiting for the founder's decision.
