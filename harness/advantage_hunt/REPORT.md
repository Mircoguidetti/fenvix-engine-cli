ADVANTAGE: 1 parallel with proof for serial Node suites EQUAL vs Blacksmith, margin 0.88-1.83x wall-clock (ESTIMATED; engine 2.2-2.6x MEASURED vs Blacksmith 1.42-2.50x DECLARED)

**FIRST PASS** (2026-11-30, written on the coordinator's request at 16:15 UTC). Not the spec's result: the volume sample,
the full competitor search protocol (>= 8 searches per candidate), Part A's own runs and `check.py` are not done yet.
Every number below is labelled; every gap score is PROVISIONAL (written before the search protocol is complete, so it is
not the PREREG section 9 gap score and is not used for margin selection).

## Changes after PREREG (before any result)
1. 2026-11-30, code bug, no rule change: the first sampler launch listed the tree with `git ls-tree -l`, which makes a
   blobless clone fetch every blob (minutes per repository). Fixed to `--name-only` (size cap applied after checkout).
   The 3 rows read by the aborted launch are discarded (kept outside the repository); the sample restarts from day 1
   with the same seeds.
2. 2026-11-30, scheduling: on the coordinator's request a FIRST PASS report is written before the protocol is complete.
   Its Part A table reuses the trunk P2 baseline (engine commit 6e79a62c, not this branch's 028dfbf6) and is replaced by
   this branch's runs when they exist.

## What is done / not done
| item | state |
|---|---|
| PREREG (sections 1-3 verbatim, 17 candidates, markers, misses, protocol) | done, commit 7489deb |
| markers.py + 14 unit tests | done, `pytest test_markers.py` 14 passed |
| volume sample (PREREG 6) | NOT DONE: sampler fixed, 0 valid rows; restarts next |
| competitor search | FIRST PASS: 12 web searches across candidates (not per candidate); 19 rows in `competitors.csv`, all from search-result summaries, vendor pages not yet read |
| Part A own runs (4 cores) | NOT STARTED: engine built (028dfbf6 addon + wheel), 9 P2 repositories installed; DB suites not installed |
| Part A 8 / 16 cores | BLOCKED: machine requested from the coordinator 2026-11-30 (message after PREREG) |
| check.py | NOT DONE |

## Part A, from the trunk P2 baseline (MEASURED by the P2 session: 4 vCPU Xeon 2.1 GHz, boot ded5bcf2, engine 6e79a62c, median of 3 rounds; `harness/p2/BASELINE.md`, `harness/p2/data/baseline/results.jsonl`)
Wrong results here are a **count-level lower bound** only (the baseline stored per-test outcomes for the plain serial run
but only summary counts for plain parallel): a difference in the passed/failed/skipped counts of a plain-parallel run
against the serial counts of the same round. Per-test wrong-result and engine caught/missed counts: UNKNOWN until this
branch's runs (PREREG 4.3).

| repo | serial s | plain par w4 s | engine w4 s (par+verify) | serial/engine | plain parallel vs serial, counts (3 rounds) | engine par counts vs serial |
|---|---|---|---|---|---|---|
| nestjs-pino | 21.26 | 8.01 | 10.70 | 1.99x | same | same |
| agentsys | 15.13 | 6.88 | 18.59 | 0.81x | same | same |
| alakajam | 36.97 | 9.67 | 54.60 (w2 best) | 0.68x | **differs every round**: passed 78/98/78 vs 217 (139-143 tests not run as passed) | differs: failed 110-114 vs 0 |
| agentlang | 84.35 | 28.67 | 90.37 (w2 best) | 0.93x | **differs every round**: failed 16/27/52 vs 0 | differs: failed 2 vs 0 |
| yalc | 92.28 | 33.62 | 63.75 | 1.45x | **differs every round**: failed 18/6/9 vs 2-3 | failed 3 vs 2-3 (serial-unstable range) |
| ironcurtain | 251.07 | 80.68 | 95.25 | 2.64x | same | differs: failed 384-385 vs 19 |
| codex-multi-auth | 403.44 | 111.53 | 182.92 | 2.21x | same | differs: failed 66-72 vs 6-7 |
| drydock | 564.85 | 162.78 | 235.14 | 2.40x | same | differs: failed 82-87 vs 0 |
| lerna-lite | 616.93 | 283.32 | 606.25 (w2 best) | 1.02x | same | same |

Read of this table (first pass, to be confirmed per test):
- Plain parallel visibly lies on 3 of 9 repositories (alakajam, agentlang, yalc), every round: the "parallel breaks it"
  evidence the sales case lacked, at count level (MEASURED, lower bound).
- On 4 repositories the **engine's own parallel run** has more failures than serial (ironcurtain, codex-multi-auth,
  drydock, alakajam). Whether `fenvix verify` marked those tests not proven (caught) or proven (a miss, which blocks
  margin (c)) is UNKNOWN in this pass; the P2 report (`REPORT-P2.md`) treats them as not proven, to be re-checked here
  per test. This is the first thing Part A's own runs settle.
- Speed: engine 2.0-2.6x on 4 repositories, 0.7-1.0x on 4, plain parallel 2.2-3.8x everywhere.

### Engine proof coverage and misses at the P2 baseline (MEASURED: re-read of the stored `verify<i>w4.json.gz`, engine serial trace vs engine parallel trace, 4 workers, engine 6e79a62c)
| repo | proven identical (stable) per round | not proven + diverged | tests whose outcome differs serial vs parallel | of those marked PROVEN (misses) |
|---|---|---|---|---|
| nestjs-pino | 258 / 258 / 258 of 269 (96%) | 11 | 0 | 0 |
| agentsys | 1542 / 1538 / 1538 of 2224 (69%) | 682-686 | 0 | 0 |
| alakajam | 0 of 221 | 221 | 11 / 5 / 7 | 0 |
| agentlang | 0 of 439 | 439 | 0 | 0 |
| yalc | 0 of 1483 | 1483 | 0 | 0 |
| ironcurtain | 0 of 7033 | 7033 | 601 / 601 / 600 | 0 |
| codex-multi-auth | 0 of 8662 | 8662 | 8 / 9 / 17 | 0 |
| drydock | 0 of 21578 (all `diverged`, reason fs) | 21578 | 5 / 9 / 11 | 0 |
| lerna-lite | 0 of 107 | 107 | 0 | 0 |

- **0 misses** in 27 verify reports (no test marked proven with a different outcome): the engine never lied.
- But the engine **proves nothing on 7 of 9 repositories** at this commit (0 tests proven identical); only nestjs-pino
  (96%) and agentsys (69%) get a proof. On the 3 larger repositories where the speed is (ironcurtain, codex-multi-auth,
  drydock), the "proven equal to serial" claim is not delivered at 6e79a62c. Whether 028dfbf6 (P2 speed merge) changes
  this: Part A's own runs on this branch (next).
- Consequence for margin (c) of candidate 1: "plain parallel wrong, engine caught" needs the engine to flag the
  difference; today it flags everything as not proven, so a catch is not distinguishable from a blanket "not proven".
  A (c) event is counted only for a test the engine proves on runs where it is proven and flags where plain parallel
  is wrong (PREREG 4.3 as written counts "not proven" as caught; this report will print both counts).

$ per run (ESTIMATED from the medians above x DECLARED prices, FIRST PASS prices conflicting, see competitors.csv):
GitHub 2-core Linux is $0.006 (sales-case review) or $0.008 (search summary of docs.github.com) per minute; Blacksmith
$0.004 per 2-vCPU minute; Ubicloud $0.0008 or $0.00125 per 2-vCPU minute. On drydock: serial on GitHub 2-core 9.4 min =
$0.056-0.075; engine on 4 vCPU 3.9 min x fenvix basis UNKNOWN (Hetzner/Ubicloud pages not read yet). Not tabulated
further until `prices.csv` rows are read from the vendor pages.

## Candidates (volume UNKNOWN for all in this pass)
Margin vs best competitor: UNKNOWN unless stated. Gap = PROVISIONAL (0 same exists, 1 partly, 2 near substitute, 3 nobody).

| # | candidate | volume | competitors found so far (competitors.csv) | gap (prov.) | margin / note |
|---|---|---|---|---|---|
| 1 | parallel with proof for serial suites | UNKNOWN | Blacksmith (faster cores, serial stays serial), Knapsack Pro (split across nodes, no proof), plain runner parallel, JS-TOD (research) | 2 | EQUAL vs Blacksmith on wall-clock: 0.88-1.83x (line 1); (c) "plain parallel wrong, engine right" pending per-test count; 3 repos show plain parallel wrong at count level |
| 2 | proof cache | UNKNOWN | Datadog Test Impact Analysis (skips by coverage, admits gaps: dependencies, external services, data files), CloudBees Smart Tests (predictive, no proof) | 1 | DECLARED 0 wrong of 7,277 verified skips (older measure); competitors declare no correctness proof |
| 3 | flaky red reproduction and replay | UNKNOWN | Trunk, BuildPulse, Datadog (detect / quarantine / retry, not reproduce), Undo, Cypress Test Replay, pytest-replay, Retrace | 1 | MEASURED earlier: Python 92.3%, Node 70.1% reproduced (older branches) |
| 4 | deterministic envs for AI coding agents | UNKNOWN | not searched yet (seed: E2B, Daytona, Modal, Runloop) | UNSCORED | |
| 5 | reproducible eval envs for AI labs | UNKNOWN | SWE-bench Pro (gold tests run several times), SWE-rebench V2 (pre-built images); declared flakiness: 34 SWE-bench Lite tasks with flaky suites | 1 | buyer count likely small (organisations, not repos) |
| 6 | test receipts for audit | UNKNOWN | not searched yet | UNSCORED | |
| 7 | judging AI-written PRs by test behaviour | UNKNOWN | not searched yet (seed: Meticulous; CodeRabbit-type reviewers) | UNSCORED | |
| 8 | cheap CI minutes plus proof | UNKNOWN | Ubicloud (10x cheaper declared), Blacksmith, RunsOn, BuildPulse runners | 0 (minutes) | minutes alone are a commodity; proof part = candidate 1 |
| 9 | Go and Java parallel with proof | UNKNOWN | not searched yet | UNSCORED | engine Go/JVM pieces exist in repo (go/, jvm/), not measured here |
| 10 | monorepo test selection | UNKNOWN | CloudBees Smart Tests, Datadog TIA; seed Nx Cloud, Bazel/BuildBuddy/EngFlow not yet read | 0 | |
| 11 | deterministic replay debugging of CI failures | UNKNOWN | Undo, Cypress Test Replay, Retrace; seed rr/Pernosco, Replay.io not yet read | 1 | |
| 12 | e2e browser test flakiness | UNKNOWN | Cypress Cloud, Trunk, BuildPulse; seed Currents, Meticulous not yet read | 1 | |
| 13 | database per test / lane | UNKNOWN | not searched yet (seed Neon branching, testcontainers) | UNSCORED | engine piece not built at 028dfbf6 |
| 14 | fast local test runs | UNKNOWN | not searched yet | UNSCORED | |
| 15 | parallel-induced flakiness repair | UNKNOWN | Trunk/Datadog (retry/quarantine, not repair), JS-TOD | 2 | |
| 16 | clock / time-bomb detection | UNKNOWN | not searched yet | UNSCORED | |
| 17 | network record/replay | UNKNOWN | Keploy (open source), Speedscale, VCR libraries | 0 | |

## What I verified, reused, could not check
- Verified: PREREG commit and push; markers unit tests pass; the P2 baseline counts above were re-read from
  `harness/p2/data/baseline/results.jsonl` (225 rows) by a script in this session.
- Reused without re-running: every Part A number (P2 session's runs, engine 6e79a62c).
- Not checked: every competitor claim and price (search summaries only, vendor pages not opened); RunsOn's 1.42-2.50
  whole-job factor (taken from the sales-case review); whether engine-run differences were caught or missed.

## Next (continuing now, no wait)
1. Volume sample (fixed sampler), then markers on every row, hand check of 30.
2. Part A own runs on this branch at 4 cores (per-test outcomes for plain, shards, engine + verify), then the 3 DB suites.
3. Full competitor protocol per candidate (`search/<n>.md`), vendor pages read, `prices.csv`, `declared.csv`; final gap
   scores committed in `gaps.md` before any margin measurement.
