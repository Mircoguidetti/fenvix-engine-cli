NOT DONE

# Target 20 — report (built at f5996878c, branch claude/target-20)

Rules: DECLARED >= 10 min in the repository's own CI, at least 2 of the 20 >= 30 min; serial today; Postgres in the test job; Jest, Vitest, node:test or pytest; a real, active application with human contributors; the app is a company's product (Organization owner + a paid offer, evidence URL). Pays-for-CI is information only. No category race: all categories ranked together by DECLARED, longest first.

**NOT DONE: 3 qualifying (K1 0, K2 1, K3 2); 2 of the 20 with DECLARED >= 30 min; spares: 0 of 5; pool reads in progress (A0 44659 of 100150).**

## E2E jobs against the Postgres test job

- E2E jobs measured (test workflow's runs, or the e2e workflow's own runs, same method and n): 0 of 3.
- E2E longer than the Postgres unit-test job (DECLARED job sums): **0 of 3**.
- No e2e job in the test workflow: 2 (e2e jobs in other push/PR workflows are listed per app).

## The 20, one by one

### 1. [scaleapi/scale-agentex](https://github.com/scaleapi/scale-agentex)

- What it is: Open source codebase for Scale Agentex (no homepage; 507 stars, Organization).
- Category K2; language / runner: Python / pytest.
- DECLARED: 116.82 min, n=5 (push); runs: https://api.github.com/repos/scaleapi/scale-agentex/actions/runs/44580916223/jobs https://api.github.com/repos/scaleapi/scale-agentex/actions/runs/42041676975/jobs https://api.github.com/repos/scaleapi/scale-agentex/actions/runs/42037667783/jobs https://api.github.com/repos/scaleapi/scale-agentex/actions/runs/40774786787/jobs https://api.github.com/repos/scaleapi/scale-agentex/actions/runs/3605....
- Why serial: pytest without -n https://raw.githubusercontent.com/scaleapi/scale-agentex/f3197b03a1f62368233ffc2ce37fedd6c1b5d46c/.github/workflows/integration-tests.yml#L411.
- Postgres: https://raw.githubusercontent.com/scaleapi/scale-agentex/f3197b03a1f62368233ffc2ce37fedd6c1b5d46c/.github/workflows/integration-tests.yml#L183 compose step: docker compose -f docker-compose.yml up (postgres image in agentex/docker-compose.yml).
- Company product: https://raw.githubusercontent.com/scaleapi/scale-agentex/f3197b03a1f62368233ffc2ce37fedd6c1b5d46c/README.md#L397 — Organization; README: 'Enterprise Edition'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/scaleapi/scale-agentex/f3197b03a1f62368233ffc2ce37fedd6c1b5d46c/.github/workflows/integration-tests.yml#L154.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 116.82 min DECLARED (n=5) in the Postgres test job; >= 30 min: the largest headroom.
- Engine may not win (assessment, not measured): none recorded.

### 2. [backenly/backenly](https://github.com/backenly/backenly)

- What it is: Autonomous backend platform. Your coding agent builds it over MCP, Backenly keeps it running: Postgres, REST APIs, auth, storage, realtime, and functions, with every change governed, verified, and reversible. (https://backenly.com; 101 stars, Organization).
- Category K3; language / runner: TypeScript / jest.
- DECLARED: 31.38 min, n=5 (push); runs: https://api.github.com/repos/backenly/backenly/actions/runs/46426140969/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46421596627/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46406728678/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46402785209/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46397918021/jobs.
- Why serial: --maxWorkers=1 https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L645.
- Postgres: https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L513 services.postgres.image postgres:16 | https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L513 services.post....
- Company product: https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/README.md#L26 — Organization; README: 'Pricing'.
- Pays for CI (information only): no — github-hosted ubuntu-24.04 https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L506.
- E2E jobs: self-host one command [playwright, serial: playwright.config.ts workers: process.env.CI ? 1 : undefined] https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/playwright.config.ts; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 31.38 min DECLARED (n=5) in the Postgres test job; >= 30 min: the largest headroom.
- Engine may not win (assessment, not measured): AI term in test files (mocked).

### 3. [langwatch/langwatch](https://github.com/langwatch/langwatch)

- What it is: Open-Source Agent Observability & Evals for AI Platform teams. Trace, test, route and govern every agent & coding assistant in the company. (https://langwatch.ai; 5058 stars, Organization).
- Category K3; language / runner: TypeScript / pytest.
- DECLARED: 11.75 min, n=3 (push); runs: https://api.github.com/repos/langwatch/langwatch/actions/runs/46589398155/jobs https://api.github.com/repos/langwatch/langwatch/actions/runs/46568142036/jobs https://api.github.com/repos/langwatch/langwatch/actions/runs/46468544215/jobs.
- Why serial: pytest without -n https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/sdks/python/Makefile#L3 (config https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/sdks/python/pyproject.toml) - config without -n.
- Postgres: https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/.github/workflows/sdk-python-ci.yml#L148 services.postgres.image postgres:16.
- Company product: https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/README.md#L77 — Organization; README: 'commercial license'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/.github/workflows/sdk-python-ci.yml#L104.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: .github/workflows/clickhouse-serverless-chart.yml job e2e [other, unknown, ubuntu-latest]; .github/workflows/clickhouse-serverless.yml job e2e [other, unknown, ubuntu-latest]; .github/workflows/e2e-ci.yml job e2e [playwright, parallel, ubuntu-latest]; .github/workflows/langwatch-chart.yml job e2e [other, parallel, ubuntu-latest]; .github/workflows/sdk-javascript-ci.yml job e2e [other, unknown, ubuntu-latest].
- Engine should win: serial today, 11.75 min DECLARED (n=3) in the Postgres test job.
- Engine may not win (assessment, not measured): under 15 min: a smaller gain ceiling; n=3 runs only; AI term in test files (recorded).

## Search, pool and reads

- Wave 1 (q1-q6 search, commit 94ed5371f): rows 596; its report is in that commit.
- Wave 2 pool: `hits/q7.jsonl`, 100150 repositories from dbsc@85b36b24 (postgres x runner-term pairs; `import_pool.py`). A0 read so far: 44659.
- Sources: q1-q6 (GitHub code search), dbsc@85b36b24 (wave 2).

Decisions over all rows: dropped 329, excluded 48, fail 939, not screened 16, pending 154, qualifies 3, unknown 7.

Read errors (unknown, never a fail; one retry each): 0.
Other unknowns (not read yet, e.g. homepage): 7.

## Requests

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
| 29 | A0 | 3000 | results/29.error.log: 12:14:34 A0 3000/3000 mijanur531/alz_predictor 0s requests=3000 |
| 30 | A0 | 3000 | results/30.error.log: 13:00:16 A0 3000/3000 Vai-e-Volta/vai-e-volta 1s requests=3001 |
| 31 | A0 | 3000 | results/31.error.log: 13:24:04 A0 3000/3000 Prathamesh-chougale-17/acme-platform-starter 0s requests=3000 |
| 32 | A0 | 3000 | results/32.error.log: 14:08:36 A0 3000/3000 nitishlobo/math_quiz_backend 0s requests=3001 |
| 33 | A0 | 3000 | results/33.error.log: 14:35:39 A0 3000/3000 akosasante/TradeMachineServer 1s requests=3000 |
| 34 | A0 | 3000 | results/34.error.log: 15:19:06 A0 3000/3000 GeorgeIpsum/prisma-arktype 1s requests=3001 |
| 35 | A0 | 3000 | results/35.error.log: 15:58:56 A0 3000/3000 zezczz/EIC_FC 0s requests=3001 |
| 36 | A0 | 3000 | results/36.error.log: 16:29:06 A0 3000/3000 harrini19/Cyber-threat 0s requests=3000 |
| 37 | A0 | 3000 | results/37.error.log: 17:03:16 A0 3000/3000 kraken-tech/django-pg-migration-tools 0s requests=3001 |
| 38 | A0 | 3000 | results/38.error.log: request 38: reader exit 124 (124 = step deadline reached) |
| 39 | H | 2 | results/39.jsonl, 2 lines |
| 40 | A | 300 | results/40.jsonl, 300 lines |
| 41 | A | 300 | results/41.jsonl, 300 lines |
| 42 | A | 300 | results/42.jsonl, 300 lines |
| 43 | A0 | 3000 | results/43.jsonl, 3000 lines |
| 44 | A0 | 3000 | results/44.jsonl, 3000 lines |
| 45 | B | 50 | results/45.jsonl, 50 lines |
| 46 | B | 50 | results/46.jsonl, 50 lines |
| 47 | A | 300 | results/47.jsonl, 300 lines |
| 48 | A | 300 | results/48.jsonl, 300 lines |
| 49 | A0 | 3000 | results/49.jsonl, 3000 lines |
| 50 | A0 | 3000 | results/50.jsonl, 3000 lines |
| 51 | A0 | 3000 | results/51.jsonl, 3000 lines |
