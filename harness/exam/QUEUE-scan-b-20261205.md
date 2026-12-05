# Exam queue, tail taken off the exam machine (scan-b, 2026-12-05)

The coordinator's order, made under rule 10: scan-b takes the tail of the exam queue, ironcurtain and then lerna-lite, so that two machines run in parallel. The method is the same as the exam session's: `harness/exam/` from claude/exam-machine at 77b299977, read from a worktree at `/srv/exam-sb`.

**Engine.** d551a00ca6fdbe65a7ea654b1e70bf35e022a28a, built with `node node/scripts/build.js` from a worktree at `/srv/eng-d551`. It is installed into `/root/exam/fenvix-home` (`ENGINE_COMMIT`) with the layout of `runner/bootstrap.sh`'s `build_detjs`: `detjs/{bin,src,package.json,detjs.linux-x64.node}`, `bin/detjs`, and `bin/fenvix-run` from `runner/fenvix-run`. `detjs --version` prints `fenvix 0.1.0`. No engine file was changed.

**Queue.** `EXAM_TAKE=1 EXAM_SUITES=<suite> harness/exam/run_queue.sh /root/exam/sb`, one suite per invocation, so that the yourtal re-probe can go between suites. The log is `/root/exam/sb/QUEUE.txt`. Neither suite declares services (`services: []`), so the undeclared-service guard judges both, as is.

**Machine.** This container: boot `2a361110-ae08-4cf0-9be6-63aeef989044` (`/proc/sys/kernel/random/boot_id`), 4 CPU (Intel Xeon @ 2.30GHz), 16087 MiB. It is not the exam machine (boot c0ac574a). Nothing else ran on it during the timed runs.

## ironcurtain (2026-12-05 02:07-02:21 UTC, engine d551a00c)

**Not examined: qualify FAIL at install.** The step `npm ci --foreground-scripts` exits 1 before any test runs. This happened in 2 qualify attempts (MEASURED, boot 2a361110):

| Attempt | Wall | Log |
|---|---|---|
| 1 | 70.9 s | `/root/exam/sb/ironcurtain-engine-q1/runs/serial-1/job.log` (moved aside, kept) |
| 2 | 65.6 s | `/root/exam/sb/ironcurtain-engine/runs/serial-1/job.log` |

A third, untimed reproduction under the same job environment (`job.job_env`) also failed: `/srv/ic-repro/npm.log`.

**Failure.** The postinstall of `onnxruntime-node@1.30.0` (`node ./script/install`) fails with:

> Error: read ECONNRESET at TLSWrap.onStreamRead

On linux/x64, the postinstall downloads the CUDA provider libraries from NuGet (`Microsoft.ML.OnnxRuntime.Gpu.Linux` 1.30.0, 236 MB). A request hook in the reproduction shows that the first request fails: `get https://api.nuget.org/v3/index.json`, then `error ECONNRESET after 3312ms`.

**Cause, MEASURED: this container's proxy variables, not the app or the engine.**
- The install script calls `require('global-agent').bootstrap()`.
- ironcurtain's lockfile pins global-agent **4.1.3**.
- This container's environment sets `GLOBAL_AGENT_HTTPS_PROXY` (and `GLOBAL_AGENT_NO_PROXY`), and `job.job_env` keeps them (it removes only agent variables). So global-agent sends the request to the container's HTTP proxy (`127.0.0.1:33733`).
- **global-agent 4.1.3 opens a TLS socket to that proxy port** (MEASURED: request socket `TLSSocket`, remote port 33733), and the proxy resets it. 4.1.8 fixes exactly this: it drops the check of `configuration.secureEndpoint`, "an agent-base convention that Node.js never sets", from the code that sets up the proxied HTTPS connection.

Small tests, a bootstrap plus one `https.get` of the NuGet index, Node 24.23.0:

| Setting | Result |
|---|---|
| global-agent 4.1.3, container environment | ECONNRESET (also on Node 22) |
| global-agent 4.1.3, `env -i` (no `GLOBAL_AGENT_*`) | direct to 150.171.110.195:443, status 200 |
| no bootstrap | status 200 |
| global-agent 4.1.8, container environment | the full postinstall succeeds |
| registry.npmjs.org with 4.1.3 | status 200 (it is in `GLOBAL_AGENT_NO_PROXY`) |

**The whole step:** `npm ci --foreground-scripts` in the job environment without `GLOBAL_AGENT_HTTPS_PROXY`/`GLOBAL_AGENT_NO_PROXY` exits **0**. The postinstall downloads the nupkg (`/srv/ic-repro/npm4.log`, untimed, not an exam run). GitHub's runner sets no `GLOBAL_AGENT_*`, so there the script connects directly.

**Candidate harness fix, not made:** `job.job_env` also drops `GLOBAL_AGENT_*`. Direct egress to api.nuget.org works from this container. That is a harness change on claude/exam-machine, not mine to make; it is routed to the coordinator. No test ran, so there is nothing to compare, and the GitHub median was not looked up. As the queue does with a suite that fails qualify, the next suite (lerna-lite) was taken.

## lerna-lite (2026-12-05 02:21-03:27 UTC, engine d551a00c)

Spec `harness/exam/suites/lerna-lite.json`:
- **Suite and job:** `lerna-lite/lerna-lite` at fec3cb96, job `e2e`, the Node 24 entry. Node 24.23.0 (spec `toolchain.node`).
- **Test user:** the test step runs as `runner`.
- **Services:** 0, so the undeclared-service guard judges the suite, as is.
- **Harness:** 77b299977. Every run recorded boot 2a361110.
- **Results:** `/root/exam/sb/lerna-lite-engine/RESULT.md` and `/root/exam/sb/lerna-lite-selftest/RESULT.md`.

**Qualify.**
- **First attempt: FAIL at the test step,** a machine set-up issue (0.06 s, `/root/exam/sb/lerna-lite-engine-q1/runs/serial-1/job.log`).
  - `Cannot find module …/node_modules/vitest/vitest.mjs`, under `Node.js v22.23.5`. `/root` was mode 700 on this container, so `runner` could neither traverse `/root/exam` to the checkout nor reach the Node 24 toolchain; it fell back to `/opt/node22`.
  - The exam machine sets `/root` to mode 711 for this reason (REPORT.md: "`/root` set to mode 711 so that it reaches the toolchains"). It was set the same way here, and `runner` then runs Node 24.23.0. This attempt was not an exam run.
- **Second attempt: PASS.** 107 passed, 0 failed, test exit 0, wall 307.2 s (MEASURED).

**Engine exam** (3 serial + 3 engine runs). All numbers MEASURED on boot 2a361110 (4 CPU, Xeon @ 2.30GHz, 16087 MiB).

| | Serial | Engine |
|---|---|---|
| Tests per run | 107, 107, 107 | 107, 107, 107 |
| Test step exits | 0, 0, 0 | 1, 1, 1 |
| Walls (s) | 307.18, 305.55, 307.33 | 635.32, 926.28, 922.56 |

- **107 tests compared.**
- **Differences: 0** (outcome 0, missing 0). Unstable 0; variable in serial 0. So there are **no engine-only reds**, and no file needed the 10 serial reruns (`reruns.json` is empty).
- **Engine/serial wall: 3.003** (median 922.56 / 307.18).
- **GitHub median: UNKNOWN** (`GET https://api.github.com/repos/lerna-lite/lerna-lite` → 403). The ratio and the fit are UNKNOWN too.

**Self-test:** 0 differences (107 compared); exits 0/0/0; walls 307.53, 306.31, 307.75 s (MEASURED).

**No proof result: the guard tripped in every engine run, and the trip is ours.**
- Each engine run printed `detjs: not proven: undeclared service … e2e/exec/exec.spec.ts: descendant <pid> (MainThread) unix socket <inode>; …` (72 to 137 entries per pass). All 107 tests are NOT PROVEN, and the verdict is the serial run's; hence the engine exits of 1.
- **Reproduced alone, untimed,** on serial-3's kept checkout (`fenvix-run node … -- run --config ./e2e/vitest.config.ts e2e/exec/exec.spec.ts` as `runner`, job environment, `/root/exam/sb/lerna-lite-guardprobe/`). It gave `not_proven=11` on the file's 11 tests, with 3 flagged inodes.
- **`ss -xpn` sampled every 0.2 s during that run** (MEASURED, `ss.txt`): `* 3763442 ↔ * 3763441 users:(("npm",pid=2235,fd=1),("sh",pid=2234,fd=1))` and `* 3763444 ↔ * 3763443 … fd=2`.
- **So each flagged socket is the parent's end of a child's stdout/stderr socket pair.** The child is `lerna exec` running `sh -c npm …`. libuv makes a child's stdio "pipe" as a unix socket pair. No outside service is involved.
- **Mechanism, read in `node/src/svcguard.js` (`descendantConnections`, `pairedInTree`, d551a00c):**
  - A connected, unnamed unix socket that a descendant holds above fd 2 is cleared only when its neighbour inode (±1) is held by this process ('own') or at a descendant's descriptor above 2 ('hi').
  - Here the neighbour is held at the child's fd 1 or 2 ('std'), and the comment rules that case out ("a descendant's standard-stream end next to it is the end of another pair").
  - So a test process that spawns a grandchild with piped stdio trips the guard. This is an engine false trip, routed to the coordinator, not fixed here.
- **The first failure line** (the guard has no failing test): `detjs: not proven: undeclared service: the run talked to an outside service it did not declare (FENVIX_JOB_SERVICES): e2e/exec/exec.spec.ts: descendant 29349 (MainThread) unix socket 3440981` (engine-2).

**Wall ×3: a cross-worker hazard made by the virtual clock, ours.**
- lerna-lite's e2e helper names its work root `join(tmpdir(), \`lerna-lite-e2e-${Date.now()}\`)` when `CI === 'true'` (`e2e-utils/src/utils.ts:11`).
- **Under the engine every lane's worker starts at the same virtual epoch:** `epoch_ns` 1796428800000000000, i.e. 2026-12-05 00:00:00 UTC. So all four lanes create and write the same `…/runner_temp/lerna-lite-e2e-1796428800000`. detjs reports 9, 17 and 17 cross-worker hazards (recursive-write, read-write, write-write; for example `e2e/diff/diff.spec.ts (lane 4) / e2e/list/list.spec.ts (lane 2)`).
- **It re-ran the named files in one lane:** 10 of 12 files in engine-1, 12 of 12 in engines 2 and 3.
  - The re-runs passed every test (`failed=0`). As the engine rules, "the first run's exit code 1 stands".
  - The parallel pass took 299.3 s (engine-2), the one-lane re-run 612.8 s of test-file time. Hence 916.7 s against serial 307 s.
- In a serial run `Date.now()` is the wall clock, and the same directory is shared by every file in sequence, which is harmless.
- This hazard is also of our making: lanes that are independent in a real run share one virtual instant. It cost about ×3 wall but changed no outcome, and it is routed to the coordinator.
