# Changelog

All notable changes of the fenvix engine. One version for every component (`release/version.py`: Cargo.toml,
`detpy/_version.py`, `node/package.json`). The engine ships as one artifact per trunk build,
`fenvix-engine-<version>-r<run>.<sha7>-linux-x86_64.tar.gz`, published by `.github/workflows/release-1.yml`
(docs/INSTALL.md). The format follows Keep a Changelog; versions follow Semantic Versioning.

## [Unreleased]

### Changed
- Node `--det` uses the machine's values by default (spec 2026-11-23), so it stops failing tests that pass without
  it; each old default stays one flag away:
  - clock: the epoch is the machine's time when the run starts (rounded down to the second), picked once and shared
    by every process and session of the run (parallel lanes, the one-lane re-run, `--det-isolate`, the repro
    driver); `--det-cache` keeps the virtual day; `--det-compare`/`--det-plan=TRACE` take that trace's epoch; the
    trace header has `meta.epoch` (ISO) beside `meta.epoch_ns`. Opt-out: `--det-epoch=fixed` (2025-01-01).
    Certificates a test makes now validate (`certificate has expired` before).
  - time zone and locale: kept from the machine and recorded. Opt-out: `--det-tz=UTC --det-locale=C.UTF-8`.
  - network: new `--det-net=open|closed`, default `open`: external hosts are reached live, recorded as `allowed`
    events with their bytes in the fingerprint, never reused by the cache, `*_PROXY` variables are run inputs.
    Opt-out: `--det-net=closed`. `--det-record` and an existing cassette keep recording / replaying.
    A name sent to the live resolver (`dns.lookup`, `resolve*`, `reverse`) is an `allowed` event too and keeps the
    test out of the cache. Bun's and Deno's native `fetch` / `Bun.connect` / `Deno.connect` follow the same default.
  - `--det-isolate` without `--det` (it implies `--det`): one epoch for all its per-test sessions.
  - `fenvix repro` / `explore` bundles record the failing run's `epoch`; the bundle's command and `fenvix replay` use it.
  - timers: unchanged (virtual; the runner timeouts stay virtual, G-0144). `--det-timers=real` as before.
  - `selfcert.generate(commonName, { notBefore, notAfter })` takes an optional validity.

### Fixed
- Node Vitest runner: a finished test file's tasks are no longer kept alive. The runner held Vitest's task objects
  in strong maps (`src/vitest/shell.js` `__det.ids`, `fileOf`, `testsOf`, `collected`), and through Vitest's hook maps
  they kept each finished file's beforeAll / beforeEach closures and what they hold. In one worker the heap grew about
  twice as fast as without detjs: rekey (444 files in a single fork) ran out of its 6144 MB heap after 228 files in
  every engine run of its exam (2026-12-05); over its first 110 files the worker held 2051 MB, 744 MB with the fix
  (911 MB without detjs). `ids` and `fileOf` are WeakMaps, and a file's `testsOf` / `collected` entries go once its
  results are written. Test: `node/test/vitest-retained-files.test.js` (30 files in one worker: the heap after GC grew
  18 MB per file, flat now, as without detjs).
- Node: the one-lane re-run of hazard files keeps a `--det-order` selection. It dropped it with the user's order
  file name, so the re-run ran every test of the hazard files, the excluded ones too, into the merged trace
  (`repro-p041` "--det-order: exactly the listed tests" failed in lanes). Pass 2 now gets an order file of its own:
  the listed tests of the hazard files, in the listed order. The runners' own name filters (Vitest/Jest `-t`, Jest
  `--testNamePattern`, node:test `--test-name-pattern` / `--test-skip-pattern`) were already passed through, and
  stay so. Tests: `node/test/rerun-selection.test.js`, `node/test/repro-p041.test.js`.
- Node: a runner's report file holds the whole main run under detjs. (1) node:test in parallel lanes with
  `--test-reporter-destination=<file>`: every lane's driver opened the same file and the last one won (2 of 5 tests;
  plain `node --test` 5 of 5). Each lane now records its run() events (`src/nodetest/events.js`) and detjs writes the
  file once through the same reporter, files in the plan's order, top-level tests numbered anew, one plan and the run's
  totals: the same tests, results and totals as plain node. (2) The one-lane re-run of hazard files passed the user's
  report file again (Vitest `--outputFile`, Jest `--outputFile`, node:test `--test-reporter-destination`), and the
  file ended with the re-run's tests only (2 of 7). The re-run writes its reports in its work directory; the user's
  file keeps the first run's report of every file, and detjs says so. Vitest's and Jest's report files in lanes
  were already whole (one main process writes them). Test: `node/test/report-files.test.js`.
- fenvix-run node: a single-test re-run ("once more, alone") no longer overwrites the job's own runner report file.
  It passed the job's `--outputFile.json=<path>` again, so the job's `results.json` ended as the last re-run's (scan-b
  PZ1: 1 file and 8 tests of 1036). A re-run keeps its report options but writes to `<out>/rerun-<i>/` (vitest
  `--outputFile[.<reporter>]`, jest `--outputFile`, node:test `--test-reporter-destination`); the job's file keeps the
  main run's report, as `outcomes.json` keeps the main run's outcomes. Not handled: mocha's `--reporter-options`.
  Tests: `tests/test_runner_node.py` (`test_rerun_report_files_go_to_the_rerun_directory`,
  `test_a_rerun_does_not_overwrite_the_jobs_report_file`).
- Node cache capture: a test that opens a FIFO, socket or device for reading no longer hangs. The capture keyed the
  read by hashing the file first (`native.fileDigest`), which opened the FIFO and took the writer's data, so the
  test's own `openSync` waited forever (scan-b PZ1 on rekey's lane harness, 2026-12-05: both lanes hung at the first
  reset hold). `fileDigest` (detpy-core `proof::file_digest`, shared with Python) now refuses any non-regular file
  without opening it, and such a read makes the test not cacheable ("not a regular file"). Test:
  `node/test/cache-fifo.test.js`.
- Node undeclared-service guard: a connected, unnamed Unix socket of a test's descendant is cleared only when its
  exact peer end (the kernel's sock_diag `UNIX_DIAG_PEER`, new native `unixSocketPeers()`) is held, at any
  descriptor, by a process of the test's tree; a peer outside the tree or unknown stays not proven. Before, the guard
  paired a socket with its ±1 inode neighbour and only at the parent or a descriptor above 2, so a grandchild with
  piped stdio (`lerna exec` -> sh -> npm) tripped on every test (lerna-lite, scan-b exam 2026-12-05). A socket of
  this process other than its IPC channel and standard streams is judged by its peer too. The native core must be
  rebuilt (`node scripts/build.js`). Test: `node/test/service-guard-peers.test.js`.
- Node virtual timers: a Vitest RPC call in flight (birpc request over a forked worker's IPC channel or a worker
  thread's message port, e.g. the module runner fetching a module a test imports dynamically) counts as pending I/O
  until its answer arrives; virtual time no longer jumps past it to a long timer and a runner deadline (drydock:
  "Hook timed out in 10000ms" on an `import()` in `beforeEach`). The adaptive clock tick doubles once every
  `--det-tick-adapt` reads of a streak, not on every read past the first ones (drydock: 1200 awaited calls passed a
  60 s window). Fixture `node/test/fixtures/timers-runner-rpc`.
- Node `--det`: a test that waits on real work is no longer timed out by the virtual clock in three shapes
  (P3, 2026-11-27; the regression test (b), `node/test/host-values-timers.test.js`, passes):
  - Vitest's `vi.waitFor` / `expect.poll` (the runner's safe timers a test starts, not its deadlines) count as
    pending work: virtual time runs at real pace while a poll waits (`node/test/p3-timers-safe-poll.test.js`).
  - a timer fired at real pace for such a poll of its own test, or after the test started a child (below), is
    recorded as a choice real time made: `--det-cache` does not reuse the test (also `test.concurrent`;
    `node/test/p3-real-decisions.test.js`).
  - after a test started a child process or a worker, its timers of up to 1000 ms (`DETJS_CHILD_PACE_MS`; `0` turns
    this off) run at real pace: a `Date.now()` poll loop waiting on what the child, or a process it left behind,
    does no longer runs out in virtual time; longer timers and other tests stay virtual
    (`node/test/p3-timers-child.test.js`).
  - node-sqlite3 (npm `sqlite3`) calls in flight count as pending work (they run on the thread pool and leave no
    active resource): no virtual jump to a pool's long guard timer past the runner deadline; a call counts for as
    long as it runs, whatever test ends meanwhile; one that never calls back counts until the next test file opens,
    also past the file's first test (the rest of its file runs its timers at real pace, a waiting test still ends at
    its runner deadline)
    (`node/test/native-work.test.js`). alakajam under `--det`: 114 failed (105-107 "Test timed out in 5000ms",
    7-9 SQLITE_BUSY) before, 217 passed / 4 skipped as in the plain run after (2 runs each).

### Known defects
- Node `--det`: other native addons that run work on the thread pool are not counted yet: `hnswlib-node` and
  `sharp` were probed with the same blind spot (harness/p3_flips/NATIVE.md); a test waiting on them next to a long
  timer can still be timed out by the virtual clock.
- Node `--det`: timer-caused flips remain where none of the shapes above applies (runner hook / test timeouts on
  drydock and agentic-qe among them; harness/p3_flips/REPORT.md).

## [0.1.0]

First versioned engine artifact.

### Added
- The engine artifact for our machines: Linux x86_64 with glibc 2.28+ (manylinux_2_28, built with zig), one
  reproducible tarball with its sha256, a manifest of every file (`VERSION.json`) and an installer (`install.sh`);
  built, install-tested in clean containers (AlmaLinux 8 / glibc 2.28, Debian 12, Debian 13) and published as a
  GitHub pre-release on every merge into the trunk.
- The wheel `fenvix` (`cp312-abi3-manylinux_2_28_x86_64`): pytest plugin, `python -m detpy` runners and the single
  `fenvix` command (`--version`, `version`, `doctor`, `python`, `python-runner`, `node`, `verify`, `detect`).
- `fenvix` / `detjs` Node commands answer `--version` and `--help`, name an unknown runner, and print a user error
  without a JavaScript stack.
- `detpy_core::host`: the loaded images, CPU features and live children of the process, from `/proc` on Linux (and
  from the OS's own interfaces on macOS, which the engine does not ship for).

### Changed
- Supported interpreters: CPython 3.12, 3.13, 3.14 (`Requires-Python >=3.12`, stable ABI 3.12); older ones,
  free-threaded builds and other implementations are refused with one message and exit code 4 by the installer,
  `pytest --det`, `python -m detpy` and the commands, never with a traceback.
- pytest 8.1+ is required (8.0 broke `--det-isolate` on unittest classes); pytest-xdist older than 3.7 under
  `--det -n` is a usage error naming the version.
- Unsupported platforms (macOS, arm64, musl, glibc < 2.28, Windows) get one message naming the supported one.
