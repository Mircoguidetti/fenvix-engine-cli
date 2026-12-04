"""Writes harness/exam/BACKENLY-REDS.md (work order 20261204-backenly-reds, step 1.7) from step1.json."""
import collections, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "step1.json")))
S2 = json.load(open(os.path.join(HERE, "step2.json")))


def clock_rule():
    """The clock rule section (Amendment 1); exam numbers from exam-clock/result.json, gate item 8 from gate8.json."""
    E = json.load(open(os.path.join(HERE, "exam-clock", "result.json")))
    g8p = os.path.join(HERE, "gate8.json")
    G8 = json.load(open(g8p)) if os.path.exists(g8p) else None
    L = ["## Clock rule (Amendment 1, new-brain e80c663)\n",
         "### What the engine does now\n",
         "1. **Declared service job.** With `FENVIX_JOB_SERVICES=n` (n ≥ 1) the run is `--det-disable=time` (`session.js`): real wall clock "
         "and real timers (`config.js`: `time` off takes `timers` with it), no mixed mode, cache off for the whole job. Header field "
         "`service_job=n`. The exam harness sets the variable (`job.py` `job_env`) from the suite spec's `services:` list; backenly has no "
         "`services.sh`, so its spec's 2 services give `FENVIX_JOB_SERVICES=2`.",
         "2. **Honest header.** With `time` off, `timers` is not listed among the controls, and each test records 5 `uncontrolled.level0` marks "
         "(`controls.js` `timeOffMarks`): wall clock and timers real; SQLite/WASI randomness; inode/device numbers; file times; `timeOrigin`.",
         "3. **Undeclared-service guard** (`svcguard.js`, runs without the variable). It trips on a `net` stream to a peer that is not a server "
         "of this process (TCP or `unix:`, `network.js`), on a native service client (Prisma's library engine, pg-native: `sched.js` "
         "`NATIVE_SERVICE`, hooked through the realm's `process.dlopen`), and on a descendant process holding an outbound TCP or Unix "
         "connection (read from `/proc`: at each test end after a child was started, and by a sampler thread while a child of the test "
         "lives). On a trip the run goes on, then ends `not proven: undeclared service: <what>`: header `undeclared_service`, every test "
         "not proven, the not-proven exit.",
         "4. **Removed:** `--det-service-clock=open` and the H1 pending-exchange rule (`clock.js`, `jest/environment.js` back to release-1; the "
         "socket exchange code in `sched.js`). Kept: H3 for native clients (a Prisma/pg-native call in flight is pending I/O).",
         "5. **`fenvix-run`** (`service_job_exempt`): a run whose header has `service_job ≥ 1` with the cache off is not refused for `time`/`timers` "
         "being off (C2).\n",
         "### Gate (MEASURED, this container, Postgres in Docker; fixtures in `node/test/` and new-brain `fixtures/clock-rule`)\n",
         "| # | Item | Result |", "|---|---|---|",
         "| 1 | F2 with the variable | 2 passed; `BUG=1 -t false-green`: 1 failed (a serial red stays red) |",
         "| 2 | F3b `BUG=1`, no variable, Postgres over a Unix socket | `not_proven=1 passed=0`, exit 1 |",
         "| 3 | F3b over Prisma only (`service-guard.test.js`) | never passed: not proven, `native service client: prisma library engine` |",
         "| 4 | psql child reading the database clock | not proven 10/10 over a Unix socket, 5/5 over TCP; no-trip case (pipes, fork IPC, local http) 0/5 false trips |",
         "| 5 | `service-clock.test.js`, `service-clock-jwt.test.js` with the variable | green: serial outcomes (`failed 3 / passed 4`; the PostgREST token accepted); without it: not proven, exit 1 |",
         "| 6 | the file with no service | reads the virtual day and is reused with proof |",
         "| 7 | F4, `time` off | no `timers` in the header; 5 `uncontrolled.level0` marks per test |",
    ]
    if G8:
        L.append(f"| 8 | engine suite (`cd node && npm test`) against release-1 | {G8['text']} |")
    else:
        L.append("| 8 | engine suite against release-1 | not run yet |")
    if G8:
        L += ["", "### Gate item 8: the engine suite\n", G8["first_run"], "",
              "Fixes in 096af588 (engine causes, each found by the suite):",
              "- **False trips on plain children** (G-0144 `sleep`, P1 C `sh`/`sleep`, `child_process`, `test.concurrent`): a child started "
              "from a Vitest/Jest worker inherits the worker's IPC socket (fd 3, MEASURED in /proc: the same inode as the test process's own); the "
              "guard took it for an outbound Unix connection. A socket this process holds or held is now skipped (`svcguard.js`).",
              "- **Every file not cacheable** (r021b G4, \"not cached: worker thread\" and the runner's pool id read): the sampler thread was "
              "created with a copy of `process.env` (read through the recording environment) and through the cache capture's `Worker` wrapper. "
              "It now gets a fixed environment and is created unseen.",
              "- **`--det-isolate` failed closed on every run** (isolate-signals, provable-threads): no merge rule for `undeclared_service` "
              "(now a union: a trip in any session makes every test of the run not proven, `isolate.js`) and `service_job` (must be equal). "
              "Unit test in `isolate-meta.test.js`.",
              "- **`--det-cache-real-clock`** (G-0121): with time off the timers are off too (D1), so the real-clock check's configuration no "
              "longer matched the virtual day's. The decision keys both controls as the virtual day's, and the Vitest configuration digest "
              "leaves out the engine's deadline preload (present only with timers on). Effect: existing Vitest caches miss once (new digest).",
              "",
              "### Net-flag trips (run 2: the 13 tests left; MEASURED on 096af588; resolved by the amendment below)\n",
              "The question (whether `--det-record` and `--det-allow-host` count as a declared service) is at `/plan-eng-review` (plan input: "
              "new-brain `plan-guard-net-flags-20261204.md`). The tests are unchanged. Each was run alone, per runner, with "
              "`node --test --test-name-pattern=<id> test/<file>`, without and with `FENVIX_JOB_SERVICES=1` in the environment (the test helper "
              "passes it to every engine run of the test); logs in `harness/exam/backenly-reds/netflag-logs/` (`<file>-off.log`, `<file>-on.log`, `replay-*.log`).\n",
              "| Test (file:line, both runners unless named) | Flag | Fails without the variable at | Guard line | With `FENVIX_JOB_SERVICES=1` |",
              "|---|---|---|---|---|",
              "| `cache-p041.test.js:304` G-2222 net-record: a --det-record session records nothing in the cache (in \"refusals kept\") | record | :320 `assert.equal(r1.status, 0)`: 1 (the record run is not proven) | `t/a.test.mjs: stream counter.detjs.test:<port>` (jest `t/a.test.js`) | fails at :321: `summary.not_cached_detail` is `{}`, not \"network recording (--det-record)\" (the service job's cache is off, so nothing is recorded or refused) |",
              "| `network-p041.test.js:152` G-1416 a connection to a host given with --det-allow-host is an event with its bytes | allow-host | :158 `r1.status`: 1 | `t/a.test.mjs: stream allowed.detjs.test:<port>` | passes |",
              "| `network-p041.test.js:171` G-1417 G-1419 recorded and replayed bytes are in the fingerprint (globalSetup) | record | :176 `rec.status`: 1 | `t/a.test.mjs: stream svc.detjs.test:<port>` | fails at :210 \"two replays identical\": 0 of 2 stable (the replays run on the real clock) |",
              "| `network-p041.test.js:227` G-1418 cassette recordings carry their age | record | :231 status of the record run: 1 | `t/a.test.mjs: stream svc.detjs.test:<port>` (reproduced by hand: the assertion prints no output) | fails at :245: the run with `--det-cassette-max-age=1000` reuses nothing (cache off) |",
              "| `network-p041.test.js:286` G-1420 G-2165 HTTP/2 over TLS replays with the recorded ALPN | record | :293 `rec.status`: 1 | `t/a.test.mjs: stream 127.0.0.1:<port>; stream h1.detjs.test:<port>; stream h2.detjs.test:<port>` | passes |",
              "| `network-p041.test.js:421` G-1421 a recorded WebSocket conversation replays alone and shuffled | record | :428 `rec.status`: 1 | `t/a.test.mjs: stream ws.detjs.test:<port>` | passes |",
              "| `node-p041.test.js:337` G-0129 G-0131 keep-alive connections do not cross tests | record | :342 `rec.status`: 1 | `t/a.test.mjs: stream counter.detjs.test:<port>` | passes |",
              "| `node-p041.test.js:356` G-0130 a request that differs from the recording is not answered | record | :360 status of the record run: 1 | `t/a.test.mjs: stream counter.detjs.test:<port>` (reproduced by hand) | passes |",
              "| `parallel-proof-gaps.test.js:885` (a-neg) two lanes connect to two different local ports (vitest only) | neither (a live connection to servers the test's parent process runs) | :99 `r.status`: 1 | `tests/x.test.mjs: stream 127.0.0.1:<port>; tests/y.test.mjs: stream 127.0.0.1:<port>` | passes |",
              "",
              "In every row the trip is in the first engine run of the test (the record, allow-host or live run): no test reaches its replay step.\n",
              "**Replay check.** The cassettes of G-1421 (vitest, jest) and G-0129 (vitest) replayed alone, without the variable, with nothing "
              "listening on the cassette's port (`ss -ltn`): `detjs <runner> --det --det-epoch=fixed --det-net=closed` in the fixture, "
              "`network=replay`. All three runs **trip the guard**: `not proven: undeclared service: t/a.test.mjs: stream ws.detjs.test:<port>` "
              "(and `counter.detjs.test` for G-0129), exit 1, while every test in their traces passed. So the replay path opens a stream the guard "
              "sees: `network.js` `track()` calls `svcguard.noteStream` for a replayed socket as for a live one, and the peer of a replayed socket "
              "is never a server of this process. No engine code changed for this item (coordinator).\n",
              "**Side effect of declaring.** With the variable, two tests that pass without it fail (same runs): G-1415 G-1417 (`network-p041.test.js:128`, "
              "the local server's `Date` header is the real date, not the virtual 2025-01-01) and G-1421 handshake keys and frame masks "
              "(`:416`, 0 of 2 stable): both assume the virtual clock. Declaring a service per test file is therefore not a drop-in fix for these "
              "suites either.\n"]
    G8b = G8.get("third") if G8 else None
    if G8b:
        L += ["", "### Gate item 8, amendment: the replay path and the net-flag tests (review guard-net-flags, new-brain)\n",
              "Decided in `main-eng-review-guard-net-flags-20261204.md`: fix 1 (engine), decision A (`--det-record` and `--det-allow-host` "
              "are not a declaration), finding 3 (each test declares its live step only). Commit bca30e78.\n",
              "**Fix 1.** A replayed socket connects to `startReplayServer`'s pipe, a server of this process, but the guard judged its "
              "recorded label. `network.js` `track()` now passes the endpoint the socket really reached (the net replay pipe; the TLS replay "
              "through `REPLAY_PIPES`), and `svcguard.noteStream` judges it: a pipe of this process's replay servers is not a trip "
              "(`network.js` `isReplayPipe`: the servers are unref'd, so `process._getActiveHandles()` does not list them: MEASURED, the "
              "first version of the fix compared with `ownServers()` and still tripped). Live sockets are judged as before.\n",
              "**Fixtures, run alone before the third suite run (MEASURED at bca30e78; logs `netflag-logs/fx*.log`, `replay-*.log`):**\n",
              "| # | Fixture | Command | Result |", "|---|---|---|---|",
              "| 1 | G-1421 (vitest, jest) and G-0129 (vitest) cassettes replayed, nothing listening on the cassette port, no variable | `detjs <runner> --det --det-epoch=fixed --det-net=closed` in the fixture | proven, exit 0, `passed=2` each (before the fix: `not proven: undeclared service: stream ws.detjs.test:<port>`) |",
              "| 2 | G-1420/G-2165 HTTP/2 over TLS replay (vitest, jest), no variable | same | proven, exit 0, `passed=2` each |",
              "| 3 | G-0129 record run (vitest, jest), no variable, counter live | `… --det --det-record …` | `not proven: undeclared service: t/a.test.mjs: stream counter.detjs.test:<port>`, exit 1 |",
              "| 4 | F3b `BUG=1` (Postgres over a Unix socket), I4 psql child (Unix, TCP), no signal; Prisma-only F3b (`service-guard.test.js`) | new-brain `fixtures/clock-rule` | F3b `not_proven=1 passed=0` (`stream unix:<abs>/.s.PGSQL.5432`); psql `descendant … (psql) unix socket …` and `… tcp 127.0.0.1:55432`, `not_proven=1`; service-guard.test.js passes |",
              "| 5 | F2 `BUG=1 -t false-green` with the signal | `FENVIX_JOB_SERVICES=1 … jest --det --ci t/expiry-env -t false-green` | `failed=1`, exit 1 |",
              "| 6 | the 13 tests alone, per runner, with finding 3's changes | `node --test --test-name-pattern=<id> test/<file>` | all pass (G-1420 after declaring its `-t strict` live run too, below) |",
              "",
              "**Test changes (finding 3), each with its line at bca30e78 and the rule:** every change adds `FENVIX_JOB_SERVICES=1` "
              "(`SERVICE_JOB`) to one live engine run (rule: clock rule D1, a job with a service declares it; decision A, the net flags do not):",
              "- `cache-p041.test.js` G-2222: the two record runs (r1, r2). The reason string changes (rule: D1, the service job's cache is off "
              "for the whole job, `proof.js` `disabled`) from `not_cached_detail` ~ \"network recording (--det-record)\" to `summary.disabled` = "
              "\"Level 0 control(s) off: time (--det-disable); results would depend on unrecorded sources\". Its subject holds: nothing is reused.",
              "- `network-p041.test.js` G-1416: the two allow-host runs. G-1417 G-1419: the two record runs (the replays are not declared). "
              "G-1418: the record run (the max-age and cache runs are not). G-1420 G-2165: the record run and the `-t strict` run (it opens a "
              "live connection to the counter's TLS server, another process; found by fixture 6: `stream 127.0.0.1:<port>`); the replay is not. "
              "G-1421 (ws replay): the record run.",
              "- `node-p041.test.js` G-0129 G-0131 and G-0130: the record runs.",
              "- `parallel-proof-gaps.test.js` (a-neg): the live run.",
              "- Unchanged: G-1415 and the G-1421 handshake test. Nothing skipped or loosened beyond the G-2222 string.",
              "",
              f"**Third suite run** (gate item 8's third and last, `BUILD.md`): {G8b}\n"]
    L += ["",
          "### Code review\n",
          "- **C1** (round 1): after a trip, a test that failed stayed `failed`, so the job read red instead of not proven. Fixed: a trip makes "
          "every test not proven (`session.js` `stampStatus`). Checked: F2 without the variable gives `failed=0 not_proven=2`, exit 1, also with `BUG=1 -t false-green`.",
          "- **C2** (round 2): `fenvix-run` refused a service job because `time` and `timers` were off. Fixed with `service_job_exempt` (needs the "
          "cache off as well). Checked: R1 with the signal exit 0 (exit 1 before the fix); a serial red with the signal: failed 1, exit 1; F2 `BUG=1` "
          "with the signal: failed 1, exit 1; F3b without the signal: not proven 1, exit 1. Test in `tests/test_runner_proof.py`.\n",
          "### backenly's 3-run engine exam with the variable\n",
          f"Exam `/root/exam/q3/backenly-clock` (copy in `harness/exam/backenly-reds/exam-clock/`), engine commit `{E['engine_commit'][:12]}`, "
          "serial runs reused from `/root/exam/q2/backenly-engine` (`exam.py run --serial-from`).\n",
          "| | Value |", "|---|---|",
          f"| Tests per run, serial / engine | {E['tests_per_run']['serial']} / {E['tests_per_run']['engine']} — MEASURED |",
          f"| Tests compared | {E['tests_compared']} — MEASURED |",
          f"| **Engine-only reds (differences)** | **{E['difference_count']}** (outcome {len(E['differences'])}, missing {len(E['missing'])}) — MEASURED; bar 0: **met** |",
          f"| Unstable / variable in serial | {len(E['unstable'])} / {len(E['serial_variable'])} — MEASURED |",
          "| Engine status per run | `failed=0 not_proven=0 passed=4214` ×3 — MEASURED (job logs) |",
          "| Header | `service_job=2`, controls `fs,isolation,net,order,seeds`, `undeclared_service` empty — MEASURED (engine-1 trace) |",
          f"| Engine walls (s) | {', '.join(f'{w:.0f}' for w in E['walls']['engine'])}; serial {', '.join(f'{w:.0f}' for w in E['walls']['serial'])} — MEASURED; serial walls have no machine record (run before machines were recorded), so same machine is UNKNOWN |",
          "",
          "Was 108 engine-only reds in 30 files (`/root/exam/q2/backenly-engine`, every control on); now 0. The engine exits 1 in all 3 runs: "
          "its summary's `not_proven 1` is run-level (`provable_absent`: the accounting table was not audited against node20), as in the q2 exam; "
          "it is not a test result.\n",
          "### Other suites at their next exam run\n",
          "- Declared services, so run with the variable (real clock, cache off): **rekey** (Postgres + Valkey, Prisma), **capir**, **plur**.",
          "- No service declared, so the guard decides: codex-multi-auth, drydock, ironcurtain, lerna-lite. A trip there shows as "
          "`not proven: undeclared service`, never as a red or a green.\n"]
    return L
def left(r):
    """What is left of the test after step 2: green under the order's rule, or the class it is left in."""
    if S2["order"][r["id"]] == "passed": return "green (order H1+H3)"
    if S2["candidate"][r["id"]] == "passed": return "left red: clock read on a connection the file opened, nothing pending (candidate turns it green)"
    return "left red: JWT signed on the virtual clock, checked by a real PostgREST (neither rule)"
groups = {g: f"G{i+1}" for i, (g, _) in enumerate(collections.Counter(r["first_line"] for r in rows).most_common())}
SW = ["seeds", "time", "timers", "fs", "net"]
def cause(r):
    return " or ".join(r["green_with_off"]) if r["probe"]["on"] != "passed" else "time (unstable all on)"
def esc(s): return s.replace("|", "\\|").replace("\n", " ")
L = []
L.append("# backenly engine-only reds: step 1 map, step 2, clock rule (MEASURED)\n")
L.append("Work order `20261204-backenly-reds` (new-brain 4152c6d), step 1. Exam: `/root/exam/q2/backenly-engine` "
         "(engine-1..3 against serial-1..3, 108 engine-only reds in 30 files). Every number here is MEASURED from the probes below "
         "unless labelled otherwise.\n")
L.append("## Result\n")
L.append("- **Clock rule (Amendment 1): backenly's 3-run engine exam with `FENVIX_JOB_SERVICES` gives 0 engine-only reds of 4214 tests** (was 108). "
         "Gate items 1-8 met: item 8 (the engine suite against release-1) on its third run, bca30e78, after the replay fix and the "
         "net-flag test changes of the guard-net-flags review. Details in the last sections.")
L.append("- **108 of 108 reds turn green with the `time` control off**: in the one-file probe with only `time` off (step 1.3) and in the probe with every "
         "green-making switch off together. Verdict for all 108: **ours**. No test is `theirs (101%)`.")
L.append("- **No \"order\" group.** Step 1.4 (`--det-order`) is only for groups the switches leave red; there are none. The step 1.6 101% check "
         "is only for \"order\" groups, so it was not run.")
cc = collections.Counter(cause(r) for r in rows)
L.append("- Cause per test (switches that each alone turned it green, step 1.3):")
for k, v in cc.most_common(): L.append(f"  - `{k}`: {v}")
L.append("- **Race test** `ai-credit-holds.spec.ts:100` (\"lets exactly one of two racing calls take the last credits\") alone, step 1.5: "
         "all on **failed** (307.6 s), seeds off **failed** (307.1 s), timers off **failed** (311.4 s), time off **passed** (8.8 s). Its cause is `time`, "
         "not `seeds` and not `timers`, so there is no H6 (seeds) rule to take from it.")
ev = [r for r in rows if r["probe"]["on"] == "passed"]
L.append(f"- **{len(ev)} tests were green alone with every control on** in step 1.3, all in the 3 evolution files. Two more all-on runs of each of those "
         "files (`again/on-2`, `on-3`) give different results from run to run for the same file under the same engine: those files are "
         "**unstable under the engine with every control on** (the serial reruns found them stable: 0 unstable). With `time` off (step 1.3) and with "
         "every switch off together (combo) every test in them passed. The engine's virtual clock restarts at UTC midnight of the day "
         "(`--det-cache` epoch) while Postgres `now()` is the real clock, so the gap between the two moves with the hour of the run; that is the "
         "likely reason the all-on outcome changes between runs (ESTIMATED, not isolated by a probe). Cause recorded as `time (unstable all on)`.")
L.append("- **Whole suite under the engine in the serial run's order** (`--det-order=` the 4214 serial ids, every control on, one run): 100 failed, "
         "83 of them among the 108; 25 of the 108 passed. 17 failures are new, outside the 108. Whole-suite order does not explain the reds; "
         "kept for the record only.")
L.append("- Every engine probe here exits 1 even when every test passed: the engine's own summary says `not proven 1`. That exit is not a test result; "
         "results are read from `engine-out/outcomes.json`.\n")
L.append("## Step 0\n")
L.append("`--det-disable=time` given as a runner argument (`fenvix-run node … -- --det-disable=time <args>`) reaches the Jest workers: a probe test "
         "printed virtual time `2026-12-04T00:00:00Z` with the control on and the real clock with it off (MEASURED, `/root/exam/reds/step0`).\n")
L.append("## Groups (by first failure line, engine-1..3)\n")
L.append("| Group | Tests | First failure line |\n|---|---|---|")
gc = collections.Counter(r["first_line"] for r in rows)
for g, k in groups.items(): L.append(f"| {k} | {gc[g]} | `{esc(g)}` |")
L.append("\nPer group, the switches that turn its tests green:\n")
L.append("| Group | Causes (tests) |\n|---|---|")
for g, k in groups.items():
    c = collections.Counter(cause(r) for r in rows if r["first_line"] == g)
    L.append(f"| {k} | " + "; ".join(f"`{a}` ({b})" for a, b in c.most_common()) + " |")
L.append("\n## One row per test (108)\n")
L.append("Columns: on/seeds/time/timers/fs/net = the test's outcome in its file's step 1.3 probe with every control on / that one control off "
         "(P = passed, F = failed); combo = every switch that turned a test of the file green, off together; again = all-on reruns 2 and 3 "
         "(evolution files only); order = whole suite in serial order.\n")
L.append("| # | File | Test | Group | on | seeds | time | timers | fs | net | combo | again | order | Cause | Verdict | Step 2: order H1+H3 | Step 2: candidate |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
ab = lambda v: {"passed": "P", "failed": "F"}.get(v, v)
for i, r in enumerate(sorted(rows, key=lambda r: (groups[r["first_line"]], r["id"])), 1):
    name = r["id"].split("::", 1)[1]
    combo = "; ".join(f"{k}: {ab(v)}" for k, v in r["combo"].items()) or "–"
    again = " ".join(ab(v) for v in r["again"].values()) or "–"
    L.append(f"| {i} | `{r['file']}` | {esc(name)} | {groups[r['first_line']]} | " + " | ".join(ab(r["probe"][c]) for c in ["on"] + SW)
             + f" | {combo} | {again} | {ab(r['order_whole'])} | `{cause(r)}` | ours | {ab(S2['order'][r['id']])} | {ab(S2['candidate'][r['id']])} |")
L.append("\n## Commands\n")
L.append("Every probe is `python3 harness/exam/reds_probe.py --suite backenly --exam /root/exam/q2/backenly-engine --out <dir> --engine "
         "--det=<det args> [--runner-extra=<args>] <files>`: serial run 3's kept checkout, fresh Postgres/PostgREST containers, the `db` prepare "
         "steps, an empty engine cache. The command it runs is recorded in `<dir>/probe.json` (`cmd`); stderr is kept in `<dir>/job.log`. Examples:\n")
L.append("```\n# step 1.3, one control off (time) for one file\nfenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest "
         "--out /root/exam/reds/p1/__tests___auth_deployment-claim.test.ts/time/engine-out -- --det-disable=time --runTestsByPath "
         "__tests__/auth/deployment-claim.test.ts --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json "
         "--outputFile=/root/exam/reds/p1/__tests___auth_deployment-claim.test.ts/time/report.json\n"
         "# step 1.3, every control on: the same with nothing before --runTestsByPath\n"
         "# step 1.3, combined: --det-disable=time,timers (etc., per file in batch2.sh)\n"
         "# step 1.5, the race test alone with timers off\nfenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest "
         "--out /root/exam/reds/p2/race/timers/engine-out -- --det-disable=timers --runTestsByPath tests/integration/ai-credit-holds.spec.ts --ci "
         "--maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=/root/exam/reds/p2/race/timers/report.json "
         "-t 'lets exactly one of two racing calls take the last credits'\n"
         "# whole suite in serial order\nfenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest "
         "--out /root/exam/reds/p2/order/whole/engine-out -- --det-order=/root/exam/reds/serial-order.txt --runTestsByPath <the 418 files of serial-3, "
         "in its order> --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=/root/exam/reds/p2/order/whole/report.json\n```\n")
L.append("Scripts and data, in `harness/exam/backenly-reds/`: `rows.py` (the 108 rows and first failure lines from engine-1..3), `batch1.sh` "
         "(step 1.3: 30 files × on/seeds/time/timers/fs/net, 180 probes), `batch2.sh` (combos, the race test, all-on repeats, whole suite in "
         "serial order), `analyze1.py`, `analyze2.py` → `step1.json`, `write_md.py` → this file.\n")
L.append("## Step 2: fixes and what they leave (MEASURED)\n")
n_o = sum(1 for v in S2["order"].values() if v == "passed"); n_c = sum(1 for v in S2["candidate"].values() if v == "passed")
L.append("Each of the 30 files alone under the engine, every control on, fresh database (`reds_probe.py --fenvix-home`), one run per file "
         "(the 3 evolution files are unstable all on, step 1: their counts are one run). Columns `Step 2: …` in the table above.\n")
L.append("| Engine | Rule | Green of the 108 | New reds outside the 108 |\n|---|---|---|---|")
L.append(f"| de3d8437 (default) | the order's H1 (real clock only while an exchange is pending on a connection open at file start) + H3 (a Prisma query in flight, or a request pending on such a connection, is pending I/O) | **{n_o}** | {len(S2['new_reds']['order'])} |")
L.append(f"| 9a13b12 (`--det-service-clock=open` in de3d8437) | CANDIDATE: real clock whenever a service connection is open | **{n_c}** | {len(S2['new_reds']['candidate'])} |")
L.append("\nSerial reds turned green by the candidate: **not measurable on backenly**: every one of its 4214 tests passes in all 3 serial "
         "runs (0 serial reds). The fixtures carry that check instead: a test red serially stays red under the engine with either rule.\n")
cl = collections.Counter(left(r) for r in rows)
L.append("What is left, per test (the last columns), by class:\n")
for k, v in cl.most_common(): L.append(f"- {k}: {v}")
L.append("")
L.append("### Fixes (engine code, `node/src/`)\n")
L.append("- **H3, Prisma** (`sched.js` NATIVE_SERVICE, `hookDlopen`; `controls.js` installRealm): Prisma's library engine is loaded with the Jest "
         "realm's own `process.dlopen` (a copy made before the controls were installed), and keeps its Postgres connection in native code. Each "
         "promise-returning method of its `QueryEngine` now counts as pending I/O until it settles, so virtual timers (and a runner deadline) "
         "no longer jump past a query in flight.")
L.append("- **H3, sockets** (`sched.js` pending): a TCP connection that existed when the file started counts while bytes written on it have no "
         "answer yet. A Jest environment's own connections (opened in its setup, `jest/environment.js` getVmContext) count as existing at file start.")
L.append("- **H1, as the order writes it** and the **candidate** `--det-service-clock=open`: measured here (table above), then **removed** by "
         "Amendment 1 (the clock rule, below). Neither is in the engine at the commit of this report.\n")
L.append("### Fixtures (`node/test/`, real Postgres in Docker)\n")
L.append("- `service-clock.test.js` (pg, Prisma, a Jest environment holding a connection): red on the release-1 engine (the pending read and "
         "the Prisma race fail), green at de3d8437. It also shows: the file with no service reads the virtual day and is reused with proof; "
         "the tests red serially stay red; the two `candidate` tests (a clock read before or after a query on a connection the file opened) stay "
         "red under the order's rule and are green only under the candidate. Class of the 73 tests the candidate alone turns green.")
L.append("- `service-clock-jwt.test.js` (Postgres + PostgREST): a JWT signed with `exp` from the wall clock while no connection is open, "
         "checked by PostgREST's real clock: green serially, red under the engine with either rule. Class of the 6 `pgrst-host.spec.ts` "
         "tests. No fix invented (order: a cause outside the rules goes to `/plan-eng-review` with its fixture).\n")
L.append("### Other suites to check at their next exam run\n")
L.append("- H3 Prisma and H1 (Prisma): **rekey** (Postgres + Valkey, Prisma; its engine exam is still to resume).")
L.append("- H1/H3 sockets (Postgres from the test process): **capir** (postgres:18), **plur** (pgvector pg16), rekey.")
L.append("- JWT class (left for the review): the same Postgres suites, where a token signed in the test is checked by a separate service.")
L.append("- Not concerned (no service declared): codex-multi-auth, drydock, ironcurtain, lerna-lite.\n")
L.append("- Scripts: `batch3.sh` (candidate), `batch4.sh` (order), `analyze3.py` → `step2.json`.\n")
L.extend(clock_rule())

# ---- step 2 groups (after the clock rule; MEASURED from the q3 exam's outcomes, step2-groups.json)
SG = json.load(open(os.path.join(HERE, "step2-groups.json")))
L.append("## Step 2 groups: status after the clock rule (MEASURED)\n")
L.append("Each of the 108 tests, in the 3 engine runs of the clock-rule exam (`/root/exam/q3/backenly-clock`, engine e84c4d5c, "
         "`FENVIX_JOB_SERVICES=2`), by its step 1 group (first failure line). Ids are matched with Jest's ` > ` as `::`. "
         "Table data: `harness/exam/backenly-reds/step2-groups.json`.\n")
L.append("| Group | Tests | Cause (step 1.3) | Fix | engine-1/2/3 |\n|---|---|---|---|---|")
for g, k in groups.items():
    c = collections.Counter(cause(r) for r in rows if r["first_line"] == g)
    res = SG["by_first_line"][g]
    L.append(f"| {k} | {sum(c.values())} | " + "; ".join(f"`{a}` ({b})" for a, b in c.most_common())
             + " | clock rule (Amendment 1): time off in a service job | " + "; ".join(f"{t.replace('/', ' / ')}: {n}" for t, n in res.items()) + " |")
L.append("")
L.append("- **time / timers (H1, H3):** every group above. Closed by the clock rule: all 108 passed in each of the 3 runs (0 engine-only reds "
         "of 4214, gate in the clock-rule section). Other suites to check at their next run: in that section.")
L.append("- **seeds (H6): no group.** The order: \"the fix rule comes from step 1.5's result, through the coordinator. Do not invent it.\" "
         "Step 1.5 (the race test `ai-credit-holds.spec.ts:100` alone): seeds off **failed**, timers off **failed**, time off **passed**. "
         "Every one of the 108 is green with `time` off alone (step 1.3), and none needs `seeds` off. No H6 rule exists to apply; none invented.")
L.append("- **child pacing (H5): no group.** No row of the 108 involves a child process: 0 rows name Redis, Valkey or `docker` (file, test "
         "or first failure line), and no group stays red with `time` off. The H5 rule (pacing does not apply to a child the test waits on "
         "through its exit) has no backenly red to be red before a fix, so no fixture of backenly's can be written for it. Needed to start: "
         "a measured engine-only red caused by child pacing (a suite at its next exam run; the 2 Redis suites named by the review are not "
         "among backenly's reds).")
L.append("- **other / unknown: no group.** Every group's cause is `time` (step 1.3).\n")
L.append("Step 2 is done for backenly: every engine-only red is gone (0 of 4214), none is theirs. The exam queue resumes (order: \"Pause "
         "the queue after backenly's self-test. Resume it when step 2 is reported\").\n")
open(os.path.join(HERE, "..", "BACKENLY-REDS.md"), "w").write("\n".join(L) + "\n")
print(dict(cc))
