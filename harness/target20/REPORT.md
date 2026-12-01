NOT DONE

# Target 20 — report (built at 50816eba2, branch claude/target-20)

Why: 4 repositories qualify in the chosen direction (20 required). No rule was relaxed; the near misses are listed below.

## Phase 1 (passed, commit 554645f8c)

| Repository | Test workflow | Event | DECLARED | n |
|---|---|---|---|---|
| getsentry/sentry | backend.yml (devservices) | push | 11.83 min | 5 |
| outline/outline | replacement 1 | push | 3.73 min | 5 |
| formbricks/formbricks | replacement 2 | merge_group | 17.53 min | 5 |

Replaced: twentyhq/twenty (results/2.jsonl: merge_group, 0 qualifying of 30 runs examined, jobs read for 30 runs) and calcom/cal.com (results/2.jsonl: pull_request_target, 3 qualifying runs, fewer than 5). Replacements in the spec's order: outline/outline passed; n8n-io/n8n and documenso/documenso failed rule 1 (results/3.jsonl, commit 9ef3ceb02); formbricks/formbricks passed. Search route: `search` (route.json): code and issue search both returned 200 with total_count >= 1 for getsentry/sentry (285, 8374), outline/outline (31, 1152) and formbricks/formbricks (609, 1251) from the workflow token (results/1.jsonl). Interpretation, recorded: the route was decided on the final phase-1 set (calcom/cal.com, replaced, returned code total_count 0 and issues 422); a candidate whose canary fails uses the grep fallback.

## Counts

| Category | Charged | Screened (serial today) | Qualifying | Qualifying >= 30 min | live-required (excluded) | K3 unknown (excluded) | C10 dropped: parallel today | C10 dropped: ci_parallel unknown | Stop |
|---|---|---|---|---|---|---|---|---|---|
| K1 Node (Jest, Vitest, node:test) | 121 | 31 | 0 | 0 | 0 | 0 | 90 | 0 | candidates ran out at 31 screened, 121 charged (shortfall 29) |
| K2 Python (pytest) | 50 | 45 | 0 | 0 | 0 | 0 | 5 | 0 | candidates ran out at 45 screened, 50 charged (shortfall 15) |
| K3 AI term in test files | 177 | 60 | 4 | 2 | 2 | 38 | 96 | 5 | stopped at 60 serial-today screened (177 charged) |

K3 `unknown` category (excluded, not charged): 0. No category (Duration rule 1/3, tree not read, B error): 248. Pending: 0.

## N1 node:test (Amendment N1 item 7)

| Category | node:test rows | of which re-picked | screened | dropped | qualifying | live-required | unknown |
|---|---|---|---|---|---|---|---|
| K1 | 37 | 15 | 1 | 36 | 0 | 0 | 0 |
| K2 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| K3 | 36 | 8 | 3 | 32 | 0 | 0 | 3 |

Rule 1/3: N before N1 = 208 (`none`/`error` picks just before the re-pick, at 8331e2f; the spec gives 208 at 517141d4), k re-picked as node:test = 23; N1 re-pick: other runner = 0.

## Direction and the 20

**K3 leads K1 by 4 (>= 3): direction K3.** The 20 and the spares are in TABLE.md: 4 of 20, 2 with DECLARED >= 30 min.

## Shortfalls

- K1: candidates ran out at 31 screened, 121 charged (shortfall 29).
- K2: candidates ran out at 45 screened, 50 charged (shortfall 15).
- K3: stopped at 60 serial-today screened (177 charged).

## Near misses (one failed rule each, chosen direction)

| Repository | Category | DECLARED min (n) | Failed rule |
|---|---|---|---|
| [knacklabs/gantry](https://github.com/knacklabs/gantry) | K3 | 18.45 (5) | real_app |
| [Open-Earth-Foundation/CityCatalyst](https://github.com/Open-Earth-Foundation/CityCatalyst) | K3 | 5.93 (5) | long |
| [Sidiora-Labs/paxeer-monorepo](https://github.com/Sidiora-Labs/paxeer-monorepo) | K3 | 5.08 (5) | long |
| [5E-TECH/Elchi-Backend](https://github.com/5E-TECH/Elchi-Backend) | K3 | 4.75 (5) | long |
| [civictechdc/votecatcher](https://github.com/civictechdc/votecatcher) | K3 | 4.0 (5) | long |
| [Jwuthri/Tracely-ai](https://github.com/Jwuthri/Tracely-ai) | K3 | 3.85 (5) | long |
| [ZIZKA-AI-SL/ZizkaDB](https://github.com/ZIZKA-AI-SL/ZizkaDB) | K3 | 2.77 (5) | long |
| [traceroot-ai/traceroot](https://github.com/traceroot-ai/traceroot) | K3 | 1.93 (5) | long |
| [beenuar/AiSOC](https://github.com/beenuar/AiSOC) | K3 | 1.32 (5) | long |
| [LazyAGI/LazyMind](https://github.com/LazyAGI/LazyMind) | K3 | 1.02 (5) | long |
| [FuzeOne/FuzeFront](https://github.com/FuzeOne/FuzeFront) | K3 | 1.0 (5) | long |
| [superhuman-remote-worker/srw](https://github.com/superhuman-remote-worker/srw) | K3 | 0.72 (5) | long |
| [Osmantic/ODS](https://github.com/Osmantic/ODS) | K3 | 0.42 (5) | long |

Rows read before N1 that would qualify but are dropped by the serial-today filter (C10): [THU-MAIC/OpenMAIC](https://github.com/THU-MAIC/OpenMAIC) (K3, 10.23 min; yes), [OneUptime/oneuptime](https://github.com/OneUptime/oneuptime) (K3, 149.55 min; yes), [Team-Commonly/commonly](https://github.com/Team-Commonly/commonly) (K3, 21.53 min; yes), [kenlasko/monize](https://github.com/kenlasko/monize) (K3, 30.72 min; yes), [LanternOps/breeze](https://github.com/LanternOps/breeze) (K3, 398.02 min; yes).

## What failed and why

Decisions per category:

| Category | Decision | Rows |
|---|---|---|
| - | fail | 248 |
| K1 | dropped | 90 |
| K1 | fail | 31 |
| K2 | dropped | 5 |
| K2 | fail | 45 |
| K3 | dropped | 101 |
| K3 | excluded | 29 |
| K3 | fail | 27 |
| K3 | not screened | 16 |
| K3 | qualifies | 4 |

Failed rules among screened rows that fail (a row can fail several):

| Category | Rule | Rows |
|---|---|---|
| K1 | agents | 9 |
| K1 | closed_90d | 2 |
| K1 | humans | 7 |
| K1 | last_commit | 4 |
| K1 | long | 28 |
| K1 | real_app | 8 |
| K2 | agents | 17 |
| K2 | closed_90d | 11 |
| K2 | humans | 12 |
| K2 | last_commit | 10 |
| K2 | long | 41 |
| K2 | real_app | 12 |
| K3 | agents | 7 |
| K3 | closed_90d | 2 |
| K3 | humans | 4 |
| K3 | last_commit | 3 |
| K3 | long | 25 |
| K3 | real_app | 8 |

## Amendment N1 item 5: node:test jobs not summed

- AgathaTrack/AgathaTrack: N1: node:test job not summed in another workflow (.github/workflows/_reusable-pr-startup-smoke.yml job startup-smoke)
- AgentWorkforce/relayfile-control: N1: node:test job not summed in another workflow (.github/workflows/fast-path.yml job test)
- Arcanea-Labs/arcanea-ai-app: N1: node:test job not summed in another workflow (.github/workflows/reading-scene.yml job verify)
- Art-of-Technology/collab: N1: node:test job not summed in another workflow (.github/workflows/database-diagnostics.yml job test)
- FanMind/FanMind: N1: node:test job not summed in another workflow (.github/workflows/ci-fanmind.yml job pg17_authorization_roundtrip; .github/workflows/ci-fanmind.yml job creator_isolation)
- Jakuraa/Satelink_Network: N1: node:test job not summed in another workflow (.github/workflows/ci.yml job baseline)
- Maneek21/Deft: N1: node:test job not summed in another workflow (.github/workflows/native-mentions.yml job native-mentions)
- Nine-Minds/alga-psa: N1: node:test job not summed (.github/workflows/ci-safety-gates.yml job upgrade-order)
- NousVigil/archstone: N1: node:test job not summed in another workflow (.github/workflows/release.yml job release)
- OpenDigitalProductFactory/opendigitalproductfactory: N1: node:test job not summed in another workflow (.github/workflows/ci-calibration.yml job observe)
- Optidigi/insignia: N1: node:test job not summed in another workflow (.github/workflows/runtime.yml job runtime)
- Second-Origin/PARTHA: N1: node:test job not summed in another workflow (.github/workflows/release.yml job validate)
- ToolJet/ToolJet: N1: node:test job not summed in another workflow (.github/workflows/ci.yml job migration-timing)
- Trace-Scientific/trace-document-control-qms: N1: node:test job not summed in another workflow (.github/workflows/demo-one-time-migrated-schema.yml job migrated-schema)
- Vertex-Systems-Network/vsn-builder: N1: node:test job not summed in another workflow (.github/workflows/workerd-local-compatibility.yml job local-workerd)
- aplyd-org/sheet-happens-officer: N1: node:test job not summed in another workflow (.github/workflows/ci.yml job test)
- genfeedai/genfeed.ai: N1: node:test job not summed (.github/workflows/_ci-validation.yml job cloud-tenant-guard)
- getopencrawl/opencrawl-core: N1: node:test job not summed in another workflow (.github/workflows/publish.yml job publish)
- getsentry/junior: N1: node:test job not summed in another workflow (.github/workflows/prompt-tokens.yml job measure)
- mgstock-app/mgstock-app.github.io: N1: node:test job not summed in another workflow (.github/workflows/caja-diaria-db.yml job postgres; .github/workflows/gestlok-chat-db.yml job postgres; .github/workflows/nfc-qr-db.yml job postgres)
- mnfst/llm-gateway: N1: node:test job not summed in another workflow (.github/workflows/docker-smoke.yml job smoke)
- ordaxsystems/ordax-os: N1: node:test job not summed in another workflow (.github/workflows/network-multitenant-proof.yml job network-multitenant-sql-proof; .github/workflows/product-oauth-authority-v1-proof.yml job product-oauth-authority-proof; .github/workflows/service-quota-contract.yml job service-quota-contract; .github/workflows/space-creation-authority-v1-proof.yml job space-creation-authority-v1; .github/workflows/user-cloud-storage-contract.yml job user-cloud-storage-contract)
- samra-pay/Samra-Pay: N1: node:test job not summed in another workflow (.github/workflows/container-portability.yml job container-portability; .github/workflows/release-candidate.yml job release-assurance)
- siggold/express-file-cluster: N1: node:test job not summed in another workflow (.github/workflows/bench.yml job bench)
- videoq-jp/videoq: N1: node:test job not summed in another workflow (.github/workflows/onprem-paired-builds.yml job pair; .github/workflows/onprem-validation.yml job onprem)

## What could not be checked

- K3 canary failed (route fallback to grep in the reader): 1 — Miro-clone-team-6/collab-board.
- K3 `unknown` (grep cap or no static evidence): category unknown 0, K3 classification unknown 38.
- Rows with no category from errors: 0.
- Pending (A or pick done, B not read when phase 2 ended): 0.
- Never-read dropped rows: `long`, DECLARED, `n` and `event` are "not read (N1 C10 drop)" (acceptance criterion 2 does not apply to those cells, item 9d).

## Known gaps (Amendment N1 item 10)

`borp`; Windows `node.exe` or `.\` paths; plain `node file.js` importing `node:test`; `node ${{ ... }} --test`; `tsx watch --test`; other Node options with a separate value (`--max-old-space-size 4096`); `--test-concurrency` in `NODE_OPTIONS`; script text past the 160 characters of the evidence; `make`/`tox`/`nox` bodies (not in the trail: a `-n` there is unseen); a `cd` inside a resolved script; a pytest config found from a test-path argument; `PYTEST_ADDOPTS` set at workflow level or via `$GITHUB_ENV`; a config only in a parent directory or merged by `mergeConfig`/`extends`; `--splits N --group ${{ matrix.<x> }}`, `x` no shard name.

## Interpretations and incidents, recorded

- K3 code searches run from the session (`k3session.py`, `gh api`, one code search per 6.5 s, waits on 403/429, never parallel) and the B requests carry the result: the workflow token's code-search budget was far below 10/min. Request 18 spent 310 of its 350 minutes in 86 search/code 429 waits and was cancelled at the job timeout; its results were lost (`results/18.error.log`); request 19 replaced it. The reader step now has a 330-minute deadline so partial results are committed.
- A canary that fails in the session writes no K3 file; the row goes to the reader, which applies the grep fallback (`n1/canary_failed.json`).
- Reusable workflows with several callers: one pick entry per caller (fix in commit c10872390).
- Phase-2 pick order, applied as written without hand-tuning: among workflows with a Postgres test job, the one triggered by push first, then merge_group, pull_request, pull_request_target, then file name. So twentyhq/twenty gets `ci-main.yaml` -> `ci-example-app-hello-world.yaml` (not the server integration-test workflow of phase 1), and topoteretes/cognee gets `test_suites.yml` -> `e2e_tests.yml`, because none of its jobs there is flagged as end-to-end by the job/step text.
- Amendment N1 applied from commit 8331e2fe: node:test runner, `ci_parallel` order, query 6, re-pick of the rule 1/3 rows, and the serial-today filter. Rows read by B before N1 keep every read cell; only decision and reason change (9f).

## Commands and observed results

Every reader request is `harness/target20/requests/<n>.json`, run by `.github/workflows/target20-reader.yml`; its result is `results/<n>.jsonl` (or `.error.log`), committed by the workflow with the run id in the commit message. Session commands: `python3 search.py` (6 queries x 10 pages = 6,000 hits, `hits/q1-q6.jsonl`), `python3 pipeline.py a0|next-a|pick|repick-n1|parallel-all|k3-todo|next-b|build`, `python3 k3session.py`, `python3 -m unittest -v test_n1` (53 tests OK, `n1/tests_after_item_9.txt`), `python3 report.py`.

| Request | Mode | Entries | Result |
|---|---|---|---|
| 1 | R | 7 | results/1.jsonl, 7 lines |
| 2 | B | 3 | results/2.jsonl, 3 lines |
| 3 | A | 4 | results/3.jsonl, 4 lines |
| 4 | B | 2 | results/4.jsonl, 2 lines |
| 5 | A0 | 300 | results/5.jsonl, 300 lines |
| 6 | A0 | 300 | results/6.jsonl, 300 lines |
| 7 | A0 | 300 | results/7.jsonl, 300 lines |
| 8 | A0 | 300 | results/8.jsonl, 300 lines |
| 9 | A0 | 300 | results/9.jsonl, 300 lines |
| 10 | A0 | 300 | results/10.jsonl, 300 lines |
| 11 | A0 | 300 | results/11.jsonl, 300 lines |
| 12 | A0 | 300 | results/12.jsonl, 300 lines |
| 13 | A0 | 300 | results/13.jsonl, 300 lines |
| 14 | A0 | 300 | results/14.jsonl, 300 lines |
| 15 | A0 | 300 | results/15.jsonl, 300 lines |
| 16 | A0 | 207 | results/16.jsonl, 207 lines |
| 17 | A | 300 | results/17.jsonl, 300 lines |
| 18 | B | 50 | results/18.error.log: 2026-12-01T05:28:10.9788792Z ##[warning]Node.js 20 is deprecated. The following actions target Node.js 20 but are being forced to run on Node.js 24: actions/che |
| 19 | B | 50 | results/19.jsonl, 50 lines |
| 20 | B | 50 | results/20.jsonl, 50 lines |
| 21 | A | 152 | results/21.jsonl, 152 lines |
| 22 | B | 50 | results/22.jsonl, 50 lines |
| 23 | A0 | 300 | results/23.jsonl, 300 lines |
| 24 | A0 | 300 | results/24.jsonl, 300 lines |
| 25 | A0 | 57 | results/25.jsonl, 57 lines |
| 26 | A | 144 | results/26.jsonl, 144 lines |
| 27 | B | 50 | results/27.jsonl, 50 lines |
| 28 | B | 37 | results/28.jsonl, 37 lines |
