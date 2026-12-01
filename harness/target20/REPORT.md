NOT DONE

# Target 20 — report (built at a8a58a16b, branch claude/target-20)

Rules: DECLARED >= 10 min in the repository's own CI, at least 2 of the 20 >= 30 min; serial today; Postgres in the test job; Jest, Vitest, node:test or pytest; a real, active application with human contributors; the app is a company's product (Organization owner + a paid offer, evidence URL). Pays-for-CI is information only. No category race: all categories ranked together by DECLARED, longest first.

**NOT DONE: 2 qualifying (K1 0, K2 0, K3 2); 1 of the 20 with DECLARED >= 30 min; spares: 0 of 5; pool reads in progress (A0 0 of 100150).**

## E2E jobs against the Postgres test job

- E2E jobs measured (test workflow's runs, or the e2e workflow's own runs, same method and n): 0 of 2.
- E2E longer than the Postgres unit-test job (DECLARED job sums): **0 of 2**.
- No e2e job in the test workflow: 1 (e2e jobs in other push/PR workflows are listed per app).

## The 20, one by one

### 1. [backenly/backenly](https://github.com/backenly/backenly)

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

### 2. [langwatch/langwatch](https://github.com/langwatch/langwatch)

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
- Wave 2 pool: `hits/q7.jsonl`, 100150 repositories from dbsc@85b36b24 (postgres x runner-term pairs; `import_pool.py`). A0 read so far: 0.
- Sources: q1-q6 (GitHub code search), dbsc@85b36b24 (wave 2).

Decisions over all rows: dropped 196, excluded 29, fail 351, not screened 16, qualifies 2, unknown 2.

Read errors (unknown, never a fail; one retry each): 0.
Other unknowns (not read yet, e.g. homepage): 2.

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
| 29 | A0 | 3000 | no result |
| 30 | A0 | 3000 | no result |
| 31 | A0 | 3000 | no result |
| 32 | A0 | 3000 | no result |
| 33 | A0 | 3000 | no result |
| 34 | A0 | 3000 | no result |
| 35 | A0 | 3000 | no result |
| 36 | A0 | 3000 | no result |
| 37 | A0 | 3000 | no result |
| 38 | A0 | 3000 | no result |
