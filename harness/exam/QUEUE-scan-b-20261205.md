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
