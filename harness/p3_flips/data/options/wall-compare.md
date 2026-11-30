# option wall against the base (final engine)

## codex-multi-auth

| | flips | mixed | skipped in --det | absent | --det counts (run 1) |
|---|---|---|---|---|---|
| base | 32 | 2 | 0 | 0 | {'passed': 8611, 'failed': 39, 'skipped': 12} |
| wall | 20 | 0 | 0 | 0 | {'passed': 8624, 'failed': 26, 'skipped': 12} |

cleared by wall: 14
- `test/runtime-policy-cache.test.ts::runtime policy cache::re-reads a same-size rewrite that pins mtime back` (mixed_in_det; step B: not a step-B row)
- `test/runtime-policy-cache.test.ts::runtime policy cache::re-resolves the project key when a worktree .git pointer is retargeted` (mixed_in_det; step B: not a step-B row)
- `test/runtime-rotation-proxy.test.ts::Luna Reserve fallback::reconsiders a Luna capability-rejected workspace after switching to Reserve` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::chooseAccount sequential mode (issue #509)::records real ledger counts for SSE with Content-Type application/json` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::chooseAccount sequential mode (issue #509)::records real ledger counts for SSE with Content-Type null` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::chooseAccount sequential mode (issue #509)::records real ledger counts for SSE with Content-Type text/event-stream` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::chooseAccount sequential mode (issue #509)::records real ledger counts for SSE with Content-Type text/plain` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::chooseAccount sequential mode (issue #509)::requires the terminal event for SSE with Content-Type null` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::chooseAccount sequential mode (issue #509)::requires the terminal event for SSE with Content-Type text/event-stream` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::chooseAccount sequential mode (issue #509)::requires the terminal event for SSE with Content-Type text/plain` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::explicit API model routes::uses sniffed SSE for zdr usage and completion (response.completed)` (flips; step B: cause timers (L2a))
- `test/runtime-rotation-proxy.test.ts::explicit API model routes::uses sniffed SSE for zdr usage and completion (response.created)` (flips; step B: cause timers (L2a))
- `test/runtime-rotation-proxy.test.ts::learns a stale subscription model entitlement and retries another eligible account` (flips; step B: cause time (L4))
- `test/runtime-rotation-proxy.test.ts::runtime rotation proxy::rotates accounts after native quota rejection without using sibling workspaces` (flips; step B: cause time (L4))

new under wall: 0

## ironcurtain

| | flips | mixed | skipped in --det | absent | --det counts (run 1) |
|---|---|---|---|---|---|
| base | 6 | 0 | 0 | 0 | {'passed': 6894, 'skipped': 113, 'failed': 26} |
| wall | 12 | 0 | 0 | 0 | {'passed': 6888, 'skipped': 113, 'failed': 32} |

cleared by wall: 0

new under wall: 6
- `test/docker/mitm-llm-metrics.test.ts@@main::MITM LLM metrics integration::aborts and drains an active exact observation during proxy stop` (flips)
- `test/docker/mitm-llm-metrics.test.ts@@main::MITM LLM metrics integration::captures trajectory and metrics from the same response without semantic coupling` (flips)
- `test/docker/mitm-llm-metrics.test.ts@@main::MITM LLM metrics integration::does not observe when statistics are disabled` (flips)
- `test/docker/mitm-llm-metrics.test.ts@@main::MITM LLM metrics integration::finalizes once on an upstream transport error` (flips)
- `test/docker/mitm-llm-metrics.test.ts@@main::MITM LLM metrics integration::finalizes once when an auth retry cannot refresh its token` (flips)
- `test/docker/mitm-llm-metrics.test.ts@@main::MITM LLM metrics integration::finalizes once when the client aborts a live upstream stream` (flips)

## six-repo proof / wall (trunk = base, branch = option)

| repository | engine | engine commit | tests run | proven identical | NOT PROVEN | not identical | input differs | failed (par) | exit (par) | wall s (par) | wall s (serial) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nestjs-pino | trunk | 65874de193d5 | 269 | 258 | 11 | 0 | 0 | 0 | 0 | 9.21 | 26.81 |
| nestjs-pino | branch | 282a2ab67115 | 269 | 258 | 9 | 2 | 0 | 0 | 0 | 15.14 | 38.33 |
| agentsys | trunk | 65874de193d5 | 2224 | 1552 | 202 | 470 | 0 | 1 | 1 | 21.7 | 21.41 |
| agentsys | branch | 282a2ab67115 | 2224 | 1552 | 202 | 470 | 0 | 1 | 1 | 36.22 | 32.13 |
| claudekit | trunk | 65874de193d5 | 814 | 793 | 7 | 14 | 0 | 0 | 0 | 9.32 | 14.77 |
| claudekit | branch | 282a2ab67115 | 814 | 792 | 8 | 14 | 0 | 0 | 0 | 14.24 | 23.7 |
| sqlectron | trunk | 65874de193d5 | 14 | 14 | 0 | 0 | 0 | 0 | 1 | 4.0 | 27.03 |
| sqlectron | branch | 282a2ab67115 | 14 | 14 | 0 | 0 | 0 | 0 | 1 | 5.63 | 41.98 |
| ironcurtain | trunk | 65874de193d5 | 7033 | 0 | 6039 | 994 | 0 | 382 | 1 | 116.69 | 269.07 |
| ironcurtain | branch | 282a2ab67115 | 7033 | 0 | 6008 | 1025 | 0 | 381 | 1 | 202.33 | 362.11 |
| codex-multi-auth | trunk | 65874de193d5 | 8662 | 0 | 7329 | 1333 | 0 | 38 | 1 | 352.77 | 451.1 |
| codex-multi-auth | branch | 282a2ab67115 | 8662 | 0 | 7269 | 1393 | 0 | 26 | 1 | 348.27 | 455.06 |

## AC3 bounds

| repository | identical trunk / branch | allowed drop (0.5% of tests) | identical | exit trunk -> branch | wall par branch / trunk (<= 1.10) |
|---|---|---|---|---|---|
| nestjs-pino | 258 / 258 | 1.3 | met | 0 -> 0 | 1.644 MISSED |
| agentsys | 1552 / 1552 | 11.1 | met | 1 -> 1 | 1.669 MISSED |
| claudekit | 793 / 792 | 4.1 | met | 0 -> 0 | 1.528 MISSED |
| sqlectron | 14 / 14 | 0.1 | met | 1 -> 1 | 1.407 MISSED |
| ironcurtain | 0 / 0 | 35.2 | met | 1 -> 1 | 1.734 MISSED |
| codex-multi-auth | 0 / 0 | 43.3 | met | 1 -> 1 | 0.987 met |

### nestjs-pino: identical on the trunk, not on the branch (0); the reverse: 0


### agentsys: identical on the trunk, not on the branch (0); the reverse: 0


### claudekit: identical on the trunk, not on the branch (1); the reverse: 0

| test | branch status | reason | description |
|---|---|---|---|
| `tests/commands/list.test.ts::list command::listAgents::should display agent names from frontmatter, not filenames` | diverged | fs | `event #17: fs.stat.mtimeMs @ <deps>/graceful-fs/polyfills.js:309 returned different values: "+0.001953125" vs "+0.0009765625"` |

### sqlectron: identical on the trunk, not on the branch (0); the reverse: 0


### ironcurtain: identical on the trunk, not on the branch (0); the reverse: 0


### codex-multi-auth: identical on the trunk, not on the branch (0); the reverse: 0


