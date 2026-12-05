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

## ironcurtain, re-qualify after the GLOBAL_AGENT_* fix (2026-12-05 03:39-03:46 UTC)

**Harness:** claude/exam-machine 8ddda8927 in `/srv/exam-sb` (`git log -1`: "exam: the job environment drops GLOBAL_AGENT_* …"; 8ddda892 is included). **Engine:** d551a00c, as above. **Machine:** boot 2a361110.

**Not examined: qualify FAIL at the test step.**
- The install step now passes: `npm ci --foreground-scripts`, and every `prepare` step, exit 0.
- **Serial run 1:** test exit 1; 7689 passed, **7 failed**, 154 skipped; wall 360.8 s (MEASURED; `/root/exam/sb/ironcurtain-engine/runs/serial-1/job.log`, report `serial-1.report.xml`).
- The two install failures are kept in `ironcurtain-engine-q1` and `ironcurtain-engine-q2`. None of the three attempts is an exam run.

**The 7 reds and their causes.** All 7 come from the environment the exam gives the test step, not from the app or the engine. The causes are MEASURED: each one was reproduced on an untimed checkout (`/srv/ic-repro`: same sha, same install and prepare in `job.job_env`, the test files run as `runner` with `node_modules/.bin/vitest run --no-file-parallelism`). The failure lines below are from serial run 1.

| Test (file) | First failure line | Cause | Shown by |
|---|---|---|---|
| `argument-validation.integration.test.ts` "argument name validation -- real filesystem server"; `mcp-roots-race.integration.test.ts` "MCP roots-expansion race -- handleCallTool retry"; `roots-expansion-bridging.integration.test.ts` "Roots expansion bridges across the relay subprocess" (3) | `spawn mcp-server-filesystem EACCES` (the third: `MCP error -32000: Connection closed`, after `WARNING: Skipping MCP server "filesystem": … spawn mcp-server-filesystem EACCES`) | The tests spawn the command `mcp-server-filesystem` by name. On GitHub the test step is `npm test` (`bash scripts/test.sh` → `npx vitest run`), and npm puts `node_modules/.bin` on PATH, where `mcp-server-filesystem` is (→ `@modelcontextprotocol/server-filesystem/dist/index.js`). The spec runs `node_modules/.bin/vitest` directly, so that directory is not on PATH: ENOENT. Here the error becomes **EACCES** because the job's PATH also carries this session's `/root/.claude/rm-guard/…/refuse`, a directory `runner` cannot search. | Without the rm-guard entry: `spawn … ENOENT`. With `node_modules/.bin` first on PATH as well: all 3 pass |
| `domain-utils.test.ts` "resolveDefaultGitRemote > returns the origin SSH URL via fallback when no tracking branch" (1) | `expected 'https://github.com/test-org/test-repo…' to be 'git@github.com:test-org/test-repo.git'` | This session's environment sets `GIT_CONFIG_COUNT=3` with `url.https://github.com/.insteadOf` = `git@github.com:` and `ssh://git@github.com/`. `job.job_env` keeps them, so git rewrites the test's ssh origin. A GitHub runner sets none. | Passes with `GIT_CONFIG_*` removed |
| `socket-path-budget.test.ts` "per-bundle socket path budget > every host-side UDS path stays under macOS sun_path cap …" (1) | `path exceeds macOS sun_path cap: /root/exam/sb/ironcurtain-engine/runs/serial-1/home/.ironcurtain/run/eaa0f084feed/sockets/mitm-proxy.sock: expected 105 to be less than or equal to 104` | The test bounds `$HOME/.ironcurtain/run/<id>/sockets/…` at 104 bytes. The harness's HOME (`<run>/home`, 50 bytes here) is far longer than GitHub's `/home/runner` (12). | Passes with a shorter HOME (`/srv/ic-repro/run-asis/home`, `/tmp/rh`) |
| `docker-workload/apple-vm-egress-relay.test.ts` "… composes the real package proxy and relay for an exa…" (1) | `listen EINVAL: invalid argument /root/exam/sb/ironcurtain-engine/runs/serial-1/runner_temp/ironcurtain-package-relay-composed-pt40H4/package.sock` | A unix socket under `$TMPDIR` (= `RUNNER_TEMP` = `<run>/runner_temp`) goes past Linux's 108-byte `sun_path`. | Passes with a shorter `RUNNER_TEMP`/`TMPDIR` |
| `mux-input-handler.test.ts` "MuxInputHandler > handlePaste > returns none in picker browse mode with list focused" (1) | `expected { kind: 'redraw-picker' } to deeply equal { kind: 'none' }` | The picker's browse phase lists the directories of `homedir()` (`src/mux/mux-input-handler.ts:232-254`), and `DOWN` moves focus into the list only if it has entries. The harness's HOME is a new empty directory; GitHub's `/home/runner` holds directories. | `HOME=/tmp/rh` empty: 1 failed of 101. The same with one subdirectory `work`: 101 passed |

**With every fix together** (rm-guard entry and `GIT_CONFIG_*` dropped, `node_modules/.bin` on PATH, short HOME with a subdirectory, short TMPDIR), the 7 files run 137 tests with 0 failed (MEASURED, `/srv/ic-repro/run-fixed2`, `run-fixed` and the mux check above).

**Candidate harness fixes (routed to the coordinator, not made; they are harness changes on claude/exam-machine):**
1. `job.job_env` also drops `GIT_CONFIG_*`, and PATH entries the test user cannot search.
2. The ironcurtain spec puts `node_modules/.bin` on PATH, as `npm test` does (or runs the test step through npm).
3. HOME and RUNNER_TEMP/TMPDIR get GitHub-like short paths, and HOME is not empty.

Fixes 1 and 3 concern every suite run as `test_user`, not only ironcurtain. The queue stops here for ironcurtain until the coordinator decides; no engine run was made.

## ironcurtain, re-qualify on 2140fe86 (2026-12-05 04:12-04:19 UTC)

**Harness:** claude/exam-machine 2140fe862 in `/srv/exam-sb` ("exam: the job sees what a GitHub runner gives it …"; 2140fe86 is included). **Engine:** d551a00c, as above. **Machine:** boot 2a361110.
- **HOME:** `/home/runner`, recreated empty per run by `job.fresh_runner_home()`. This machine's own `/home/runner` holds the scan apps' checkouts and caches (rekey, yourtal, unitae, formbricks; 6.4 GB). It was moved aside to `/home/runner.scan-b` for the run, so that the harness's `rmtree` would not delete it, and was put back afterwards.
- **The test step** went through the spec's launcher: `serial.launcher: npm`, i.e. `npm exec -c 'node_modules/.bin/vitest run --no-file-parallelism …'` (job.log line 254).

**Not examined: qualify FAIL at the test step.**
- **Serial run 1:** test exit 1; 7676 passed, **27 failed**, 144 skipped; wall 356.1 s (MEASURED, `/root/exam/sb/ironcurtain-engine/runs/serial-1/job.log`).
- The 7 earlier reds are gone: the mux, git-remote and socket-path tests pass, and so do the 3 tests that spawn `mcp-server-filesystem` by name. 27 new reds came instead.
- **No engine run and no serial runs 2-3 were made** (the queue examines a suite only if serial run 1 passes). So there are no 3 serial walls to give; only serial run 1's 356.1 s.
- The previous attempt is kept in `ironcurtain-engine-q3`.

| File | Reds | First failure line |
|---|---|---|
| `test/integration.test.ts` | 9 | `MCP server "filesystem" not connected` |
| `test/help-integration.test.ts` | 6 | `expected 'Available tool servers:\n\nCall help.…' to contain 'filesystem'` |
| `test/sandbox-tool-errors.integration.test.ts` | 6 | `expected 'filesystem is not defined' to contain 'tool_does_not_exist'` |
| `test/docker-code-mode.integration.test.ts` | 4 | `expected 'Available tool servers:\n\nCall help.…' to contain 'filesystem'` |
| `test/workflow-policy-cycling.integration.test.ts` | 2 | `expected undefined to be 'allow' // Object.is equality` |

**Cause, MEASURED: the launcher form `npm exec -c` leaks into the app's own `npx`.**
- These tests start the filesystem MCP server as the app configures it: `npx -y @modelcontextprotocol/server-filesystem <dir>` (`src/config/mcp-servers.json`).
- Each such start fails: `WARNING: Skipping MCP server "filesystem": failed to connect (npx -y @modelcontextprotocol/server-filesystem /tmp/ironcurtain-wf-policy-test-27375/ws): MCP error -32000: Connection closed Server stderr: … npm error code EUSAGE … npm exec -c '<cmd> [args...]'` (6 times in job.log).
- **npm 11.21.3's own code** (`lib/node_modules/npm`, Node 24.23.0's):
  - `-c` sets the config `call` (definitions.js: `short: 'c'`, no `envExport: false`).
  - `@npmcli/config/lib/set-envs.js` exports every non-default CLI config to child processes as `npm_config_<key>`, so `npm_config_call` reaches the test processes.
  - A nested `npx -y <pkg>` then has a `call` and positional args, and `lib/commands/exec.js:77` (`if (call && args.length) throw this.usageError()`) refuses with EUSAGE.
- **On GitHub** the step is `npm test` → `scripts/test.sh` → `exec npx vitest run "$@"`: a positional `npm exec` with no `-c`, so the app's nested `npx` works there.
- **Candidate fix (routed, not made):** the npm launcher runs the command positionally (`npm exec -- <bin> <args>`, as `npx` does) instead of `npm exec -c '<cmd>'`.
- **Not reproduced live:** this session's permission check refused the direct reproduction. The exact refusal: "Permission for this action was denied by the Claude Code auto mode classifier. Reason: [Undermining Oversight]", for a command that ran `npm exec -c` with a nested `npx -y cowsay@1.6.0`, downloading an outside package. Not worked around. The cause above rests on the job log and npm's source.
