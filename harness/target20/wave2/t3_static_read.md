# T3 extension: static CI read of 9 company apps (2026-12-03)

Source: raw.githubusercontent.com HEAD files only (no clone, no run). R = https://raw.githubusercontent.com.
Founder decision: new-brain `gstack/projects/Mircoguidetti-new-brain/main-ceo-review-validation-sources-20261203.md`
("Founder answer", D1 = A): a matrix of shards each running one serial process counts as serial today.

| App | Default branch | Workflow (runs) | DB test jobs | Shards | Services | Per-shard concurrency (evidence) | Runner |
|---|---|---|---|---|---|---|---|
| twentyhq/twenty | main | ci-server.yaml (pull_request; skipped in merge_group; not on push main); weekly ci-server-integration-test-timings.yaml | server-integration-test / server-integration-test (n) | 24 | postgres:18, redis, clickhouse 25.8.8 | serial: packages/twenty-server/jest-integration.config.ts L51 `maxWorkers: 1`; nx-affected may run 3 projects at once | jest |
| medusajs/medusa | develop | action.yml (push develop, PR) | Package Integration Tests (slow/fast), HTTP, Module Integration Tests - Shard n | 14 | postgres, redis | parallel: action.yml L260/338/416 `--maxWorkers=<cpu cores>` | jest |
| calcom/cal.com | main | pr.yml (pull_request_target only, label ready-for-e2e) | Tests / Integration; Tests / E2E API v2 (n/4) | 1 + 4 | postgres:18, mailhog / redis | parallel: vitest.config.mts L110 pool forks default; apps/api/v2/jest-e2e.ts L9-12 maxWorkers 4 | vitest + jest |
| payloadcms/payload | main | main.yml (push main, PR) | int-postgres* / int-supabase (n/3) | 3 per DB leg (6 Postgres legs, 18 jobs) | postgis-vector via docker compose, redis 7.4.9, storage emulators | serial: vitest.config.ts L124-126 project int `fileParallelism: false` | vitest |
| triggerdotdev/trigger.dev | main | pr_checks.yml (PR, merge_group); publish.yml (push main) | webapp (6), internal (2 jobs x 12 serial processes = 24 shards), packages (3) | 6 / 24 / 3 | testcontainers postgres 14/17, clickhouse, redis, minio | internal serial (vitest.internal.config.ts L14-16 fileParallelism false, maxWorkers 1) but 12 processes per job in parallel; webapp parallel (maxWorkers 50%); packages likely parallel | vitest |
| n8n-io/n8n | master | ci-pull-requests.yml (PR, merge_group); not in ci-master.yml | DB Tests / Postgres 18 Integration (n/3) | 3 | postgres 18.4 via testcontainers | parallel: .github/scripts/db-test-matrix.mjs L36 `--maxWorkers=100%` | vitest |
| lightdash/lightdash | main | ai-agent-integration-tests.yml (weekly cron) only | ai-agent-tests (model) | 2 | pgvector pg16 | single file, LLM evals, continue-on-error; PR/push backend tests have no DB | vitest |
| formbricks/formbricks | main | integration-tests.yml (PR, merge_group; no push) | Better Auth integration tests | 1 | pgvector, valkey | serial: apps/web/vitest.integration.config.mts L63 `fileParallelism: false` | vitest |
| strapi/strapi | develop | tests.yml (push main/develop/v4, PR) | [CE] API Integration (postgres, node, shard i/4) x12; [EE] (i/5) x15 | 4 / 5 per node version | postgres:18 | serial: tests/scripts/run-api-tests.js L103/166-169 workers default 1 -> `--runInBand` | jest |
