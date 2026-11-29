# option tick against the base (final engine)

## codex-multi-auth

| | flips | mixed | skipped in --det | absent | --det counts (run 1) |
|---|---|---|---|---|---|
| base | 32 | 2 | 0 | 0 | {'passed': 8611, 'failed': 39, 'skipped': 12} |
| tick | 29 | 0 | 0 | 0 | {'passed': 8615, 'failed': 35, 'skipped': 12} |

cleared by tick: 5
- `test/property/rotation.property.test.ts::HealthScoreTracker property tests::score is always in [0, 100] range after any operation` (flips; step B: cause time (L4))
- `test/property/rotation.property.test.ts::TokenBucketTracker property tests::tokens never go negative` (flips; step B: cause time (L4))
- `test/property/rotation.property.test.ts::TokenBucketTracker property tests::tryConsume returns false when bucket is empty` (flips; step B: cause time (L4))
- `test/runtime-policy-cache.test.ts::runtime policy cache::re-reads a same-size rewrite that pins mtime back` (mixed_in_det; step B: not a step-B row)
- `test/runtime-policy-cache.test.ts::runtime policy cache::re-resolves the project key when a worktree .git pointer is retargeted` (mixed_in_det; step B: not a step-B row)

new under tick: 0

## ironcurtain

| | flips | mixed | skipped in --det | absent | --det counts (run 1) |
|---|---|---|---|---|---|
| base | 6 | 0 | 0 | 0 | {'passed': 6894, 'skipped': 113, 'failed': 26} |
| tick | 4 | 0 | 0 | 0 | {'passed': 6896, 'skipped': 113, 'failed': 24} |

cleared by tick: 2
- `test/docker/mitm-llm-metrics.test.ts@@main::MITM LLM metrics integration::keeps large compressed SSE observable and byte-identical with trajectory capture on and off` (flips; step B: cause time (L4))
- `test/llm-metrics-query-safety.test.ts@@main::LLM statistics query output safety::rejects grouped summaries with high-cardinality maximum-length identifiers` (flips; step B: cause time (L4))

new under tick: 0

## six-repo proof / wall (trunk = base, branch = option)

| repository | engine | engine commit | tests run | proven identical | NOT PROVEN | not identical | input differs | failed (par) | exit (par) | wall s (par) | wall s (serial) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nestjs-pino | trunk | 65874de193d5 | 269 | 258 | 11 | 0 | 0 | 0 | 0 | 9.21 | 26.81 |
| nestjs-pino | branch | eda3e1e0e507 | 269 | 258 | 9 | 2 | 0 | 0 | 0 | 9.46 | 22.66 |
| agentsys | trunk | 65874de193d5 | 2224 | 1552 | 202 | 470 | 0 | 1 | 1 | 21.7 | 21.41 |
| agentsys | branch | eda3e1e0e507 | 2224 | 1552 | 202 | 470 | 0 | 1 | 1 | 20.93 | 20.14 |
| claudekit | trunk | 65874de193d5 | 814 | 793 | 7 | 14 | 0 | 0 | 0 | 9.32 | 14.77 |
| claudekit | branch | eda3e1e0e507 | 814 | 792 | 8 | 14 | 0 | 0 | 0 | 8.23 | 8.02 |
| sqlectron | trunk | 65874de193d5 | 14 | 14 | 0 | 0 | 0 | 0 | 1 | 4.18 | 7.52 |
| sqlectron | branch | eda3e1e0e507 | 14 | 14 | 0 | 0 | 0 | 0 | 1 | 5.45 | 11.31 |
| ironcurtain | trunk | 65874de193d5 | 7033 | 0 | 6048 | 985 | 0 | 382 | 1 | 116.31 | 263.82 |
| ironcurtain | branch | eda3e1e0e507 | 7033 | 0 | 6043 | 990 | 0 | 381 | 1 | 118.79 | 258.26 |
| codex-multi-auth | trunk | 65874de193d5 | 8662 | 0 | 7329 | 1333 | 0 | 38 | 1 | 352.77 | 451.1 |
| codex-multi-auth | branch | eda3e1e0e507 | 8662 | 0 | 7322 | 1340 | 0 | 34 | 1 | 449.66 | 519.18 |

## AC3 bounds

| repository | identical trunk / branch | allowed drop (0.5% of tests) | identical | exit trunk -> branch | wall par branch / trunk (<= 1.10) |
|---|---|---|---|---|---|
| nestjs-pino | 258 / 258 | 1.3 | met | 0 -> 0 | 1.027 met |
| agentsys | 1552 / 1552 | 11.1 | met | 1 -> 1 | 0.965 met |
| claudekit | 793 / 792 | 4.1 | met | 0 -> 0 | 0.883 met |
| sqlectron | 14 / 14 | 0.1 | met | 1 -> 1 | 1.304 MISSED |
| ironcurtain | 0 / 0 | 35.2 | met | 1 -> 1 | 1.021 met |
| codex-multi-auth | 0 / 0 | 43.3 | met | 1 -> 1 | 1.275 MISSED |

### nestjs-pino: identical on the trunk, not on the branch (0); the reverse: 0


### agentsys: identical on the trunk, not on the branch (0); the reverse: 0


### claudekit: identical on the trunk, not on the branch (1); the reverse: 0

| test | branch status | reason | description |
|---|---|---|---|
| `tests/commands/list.test.ts::list command::listCommands::should extract description from frontmatter for commands` | diverged | fs | `event #11: fs.stat.mtimeMs @ <deps>/graceful-fs/polyfills.js:309 returned different values: "+0.0009765625" vs "+0"` |

### sqlectron: identical on the trunk, not on the branch (0); the reverse: 0


### ironcurtain: identical on the trunk, not on the branch (0); the reverse: 0


### codex-multi-auth: identical on the trunk, not on the branch (0); the reverse: 0


