# P2: gstack /review of claude/p2-speed (D8 = A, once, before the merge authorization)

Head 6203957e against origin/claude/release-1 7cbe7b27 (merge base). Code diff read in full (node/src, node/test/p2-*,
harness/parallel_measure, harness/p2 scripts, docs/LIMITS.md); harness/p2/data (measurement JSON) not reviewed.
Reviewers: the core checklist pass; 6 specialists (testing, maintainability, security, performance, simplification,
state machines), red team, and the Claude adversarial pass. Codex not installed: no outside review.
Smoke probe: `node --test test/p2-*.test.js` at 6203957e, 29 of 29 pass.
No code was changed by this review: every finding is open and goes to the coordinator (design rule: never decided alone).

Pre-Landing Review: 14 issues (4 critical, 10 informational)

## Critical: a wrong recorded site or a wrong `identical` is reachable

| # | where | finding | evidence | proposed fix |
|---|---|---|---|---|
| R1 | `node/src/sites.js` viteSource (`sm.findEntry`) | Node's `SourceMap.findEntry` returns the nearest earlier mapping, even from a previous generated line. Vite's own lookup returns null there. A frame on an unmapped generated line (esbuild helpers, hoisted or injected lines) is recorded at a plausible but wrong source line, and cached per raw position. D7 asked for sites right by construction. | Node v22: map `AAAA;;AAKA`, `findEntry(1,10)` gives generatedLine 0 / originalLine 0 (checked in this review) | Accept the entry only when `e.generatedLine === line-1` and `e.generatedColumn <= col-1`; otherwise undefined (resolveFormatted decides). Add a test with an unmapped line. |
| R2 | `node/src/parallel.js` collect() -> declaredNotShared | The D10 declaration is read from package.json after the tests ran. A test or the code under test can write `detjs.notShared` there and remove its own cross-lane hazards; the declaration is not in the plan or its digest. | security + adversarial, independently | Read it at plan time, store it (with refusals) in the plan and its digest, use the plan's copy in collect(). |
| R3 | `node/src/parallel.js` declaredNotShared | A test file itself is accepted as a declared entry (only `<entry>/` prefixes are checked), and its paths then leave every footprint. | `notShared: ["tests/a.test.mjs"]` with that file in the run: `dirs: ["tests/a.test.mjs"], refused: []` (checked in this review) | Also refuse an entry equal to a test file (or not a directory). Add the case to p2-d10-declared's unit test. |
| R4 | `node/src/parallel.js` withoutDeclared | Keys under a declared dir are removed from all five sets, so a file in another lane that lists a parent recursively (`lr '.'`, a tree walk, a copy of the tree) or writes a parent recursively is no longer paired with a writer inside the declared dir, though it sees what that lane wrote. | security + adversarial, independently (static read) | Design question for D10's scope: keep writes under the dir (and the dir's own key) for pairing against listers of directories above it. |

## Informational

| # | where | finding |
|---|---|---|
| R5 | `node/src/phases.js` on() | With DETJS_PHASES off, `phases.on()` still reads `process.env.DETJS_PHASES` on every held I/O (ioorder complete()). In a worker `process.env` is the recording view: a DETJS_* read calls envview `testReader()`, a 40-frame stack capture. The opt-in timing costs a capture per held op on the hot path. Fix: read DETJS_PHASES once at load. |
| R6 | `node/src/vitest/cli.js` C3 override | Vitest 4 and 5 builds in the pool (4.0.18 to 5.1.1) contain no `singleFork`/`singleThread`: the override only lifts detjs's refusal and changes the header (whose "each file runs in a fresh worker" is what Vitest 4+ does anyway). On Vitest 3, a root-level `poolOptions` flag is not cleared, so Tinypool can stay at one slot while the header says N lanes. Serial pass and one-lane re-run keep the flag: different isolation from the parallel pass. |
| R7 | `node/src/vitest/lanequeue.js` laneShift | O(queue) `existsSync` per shift (only "done" is cached), O(n^2) syscalls on the main loop in a long run; the `Array.prototype.push` hook stays for the whole run when no pool item is ever pushed (Vitest < 4). |
| R8 | `node/src/vitest/lanequeue.js` ready() | A queued file not in the plan is "ready" and jumps ahead of `queue[0]`: the comment says the order is as before. |
| R9 | `node/src/sites.js` viteSite | A project file that is also loaded natively (ts-node `require` inside Vite-evaluated code) has frames with the same file name but other positions; they would now be mapped through Vite's map. Not seen in the D7 identity runs (every changed site was checked against the source); a test would settle it. |
| R10 | `harness/p2/correctness.py` | Reports ok=True with no evidence (empty dirs, wrong `--repo`; rounds 0/0). |
| R11 | `harness/parallel_measure/measure.py` apply_declared_change | Rewrites the whole package.json (json.dump re-indents, escapes non-ASCII) and merges shallowly. No spec uses it since D11. |
| R12 | `node/test/p2-c2-lanequeue.test.js` | Asserts on wall-clock margins (2.5 s); can fail on a loaded machine. |
| R13 | `node/src/vitest/lanequeue.js` | No unit test for the isolate=false, no-plan and fallback branches. |
| R14 | `node/src/phases.js` header, `node/src/jest/cli.js` comment, lanequeue `pred` shadowing | Text: phase list misses wrapper_start and lane_queue; a comment now sits above the wrong line; a parameter shadows a closure variable. |

Pre-existing (release-1): `par.keyOf` in vitest/cli.js is keyed by file path, so one file in two Vitest projects maps to
one label; the main-process poll can write the other project's `.done` early and its lane successor enters early, an
interference hazards() never reports (same lane). The new lane queue uses the same key (no new effect: enter() still
waits).

Appendix (confidence 3-4): VITE_CODE keeps whole module code strings for the worker's life and is keyed by file;
enter()'s death re-check stays silent when the main process wrote `.done` for a crashed worker (the missing lane marker
still shows it); with DETJS_PHASES=1 the phases writes may pass through the cache capture's wrapped fs (early.js loads
first).

Gate edits: 19 listed, 10 read, 0 findings. The 10 tagged hunks are lint pragmas in new files (`# noqa: E402` after a
`sys.path` insert in harness/p2/*.py; `eslint-disable no-extend-native` on the intended push hook in lanequeue.js); no
test, threshold, timeout or tolerance is relaxed.

Scope check: CLEAN of unrelated changes; no plan file is bound (intent from the spec and the commits). Specialist score
0/10 (2 critical, 17 informational returned before merging). Simplification: lean already, nothing to cut.
State machines: NO FINDINGS (matrix check ok).
