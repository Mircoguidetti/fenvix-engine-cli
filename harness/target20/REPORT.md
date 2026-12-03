NOT DONE

# Target 20 — report (built at f649b44d9, branch claude/target-20)

Rules: DECLARED >= 10 min in the repository's own CI, at least 2 of the 20 >= 30 min; serial today; Postgres in the test job; Jest, Vitest, node:test or pytest; a real, active application with human contributors; the app is a company's product (Organization owner + a paid offer, evidence URL). Pays-for-CI is information only. No category race: all categories ranked together by DECLARED, longest first.

**NOT DONE: 16 qualifying (K1 3, K2 5, K3 8); 4 of the 20 with DECLARED >= 30 min; spares: 0 of 5; the dbsc frame ran out.**

## E2E jobs against the Postgres test job

- E2E jobs measured (test workflow's runs, or the e2e workflow's own runs, same method and n): 5 of 16.
- E2E longer than the Postgres unit-test job (DECLARED job sums): **1 of 16** — [langwatch/langwatch](https://github.com/langwatch/langwatch).
- No e2e job in the test workflow: 14 (e2e jobs in other push/PR workflows are listed per app).

## The 20, one by one

### 1. [OneUptime/oneuptime](https://github.com/OneUptime/oneuptime)

- What it is: Complete open-source monitoring and observability platform. (https://oneuptime.com; 7865 stars, Organization).
- Category K3; language / runner: TypeScript / jest.
- DECLARED: 149.55 min, n=5 (pull_request); runs: https://api.github.com/repos/OneUptime/oneuptime/actions/runs/46580183776/jobs https://api.github.com/repos/OneUptime/oneuptime/actions/runs/46560245670/jobs https://api.github.com/repos/OneUptime/oneuptime/actions/runs/46540615527/jobs https://api.github.com/repos/OneUptime/oneuptime/actions/runs/46520288085/jobs https://api.github.com/repos/OneUptime/oneuptime/actions/runs/46495882198/jobs.
- Why serial: sharding (shard), serial per shard: --runInBand / no file parallelism https://raw.githubusercontent.com/OneUptime/oneuptime/c960478dade62530b906f47951392ad347c239f0/.github/workflows/postgres-schema-drift.yaml#L252 - W2-8: shards each run one serial process.
- Postgres: https://raw.githubusercontent.com/OneUptime/oneuptime/c960478dade62530b906f47951392ad347c239f0/.github/workflows/postgres-schema-drift.yaml#L94 services.postgres.image mirror.gcr.io/library/postgres:15.
- Company product: https://raw.githubusercontent.com/OneUptime/oneuptime/c960478dade62530b906f47951392ad347c239f0/README.md#L103 — Organization; README: 'Enterprise Edition'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/OneUptime/oneuptime/c960478dade62530b906f47951392ad347c239f0/.github/workflows/postgres-schema-drift.yaml#L72.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: .github/workflows/build.yml job docker-build-e2e [other, unknown, ubuntu-latest]; .github/workflows/compile.yml job compile-services [other, unknown, ubuntu-latest]; .github/workflows/crossplane-provider.yml job crossplane-e2e [other, unknown, ${{ matrix.runner }}]; .github/workflows/release.yml job e2e-docker-image-build [other, parallel, ${{ matrix.runner }}]; .github/workflows/release.yml job test-e2e-release-saas [other, parallel, ubuntu-latest]; .github/workflows/release.yml job test-e2e-release-self-hosted [other, parallel, ubuntu-latest]; .github/workflows/release.yml job test-e2e-release-enterprise [other, unknown, ubuntu-latest]; .github/workflows/terraform-provider-e2e.yml job terraform-e2e-tests [other, unknown, ubuntu-latest]; .github/workflows/test-release.yaml job e2e-docker-image-build [other, parallel, ${{ matrix.runner }}]; .github/workflows/test-release.yaml job e2e-docker-image-merge [other, unknown, ubuntu-latest]; .github/workflows/test-release.yaml job test-e2e-test-saas [other, parallel, ubuntu-latest]; .github/workflows/test-release.yaml job test-e2e-test-self-hosted [other, parallel, ubuntu-latest]; .github/workflows/test-release.yaml job test-e2e-test-enterprise [other, unknown, ubuntu-latest]; .github/workflows/test.kubernetes-agent-ebpf-e2e.yaml job e2e [other, parallel, ${{ matrix.runner }}].
- Engine should win: serial today, 149.55 min DECLARED (n=5) in the Postgres test job; >= 30 min: the largest headroom.
- Engine may not win (assessment, not measured): AI term in test files (recorded).

### 2. [scaleapi/scale-agentex](https://github.com/scaleapi/scale-agentex)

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

### 3. [OpenSpeleo/SpeleoDB](https://github.com/OpenSpeleo/SpeleoDB)

- What it is: SpeleoDB.org (https://www.speleodb.org/; 12 stars, Organization).
- Category K2; language / runner: Python / pytest.
- DECLARED: 38.32 min, n=5 (push); runs: https://api.github.com/repos/OpenSpeleo/SpeleoDB/actions/runs/46832957688/jobs https://api.github.com/repos/OpenSpeleo/SpeleoDB/actions/runs/46829037590/jobs https://api.github.com/repos/OpenSpeleo/SpeleoDB/actions/runs/46780848180/jobs https://api.github.com/repos/OpenSpeleo/SpeleoDB/actions/runs/46568559064/jobs https://api.github.com/repos/OpenSpeleo/SpeleoDB/actions/runs/46497869416/jobs.
- Why serial: pytest without -n https://raw.githubusercontent.com/OpenSpeleo/SpeleoDB/19004823571c44b21e9867aa48f1d13ce55d5b34/Makefile#L34 (config https://raw.githubusercontent.com/OpenSpeleo/SpeleoDB/19004823571c44b21e9867aa48f1d13ce55d5b34/pyproject.toml) - config without -n.
- Postgres: https://raw.githubusercontent.com/OpenSpeleo/SpeleoDB/19004823571c44b21e9867aa48f1d13ce55d5b34/.github/workflows/ci.yml#L170 services.postgres.image postgres:16-alpine | https://raw.githubusercontent.com/OpenSpeleo/SpeleoDB/19004823571c44b21e9867aa48f1d13ce55d5b34/.github/workflows/ci.yml#L170 se....
- Company product: https://www.speleodb.org — Organization; homepage: 'hosted service'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/OpenSpeleo/SpeleoDB/19004823571c44b21e9867aa48f1d13ce55d5b34/.github/workflows/ci.yml#L154.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 38.32 min DECLARED (n=5) in the Postgres test job; >= 30 min: the largest headroom.
- Engine may not win (assessment, not measured): none recorded.

### 4. [backenly/backenly](https://github.com/backenly/backenly)

- What it is: Autonomous backend platform. Your coding agent builds it over MCP, Backenly keeps it running: Postgres, REST APIs, auth, storage, realtime, and functions, with every change governed, verified, and reversible. (https://backenly.com; 101 stars, Organization).
- Category K3; language / runner: TypeScript / jest.
- DECLARED: 31.38 min, n=5 (push); runs: https://api.github.com/repos/backenly/backenly/actions/runs/46426140969/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46421596627/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46406728678/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46402785209/jobs https://api.github.com/repos/backenly/backenly/actions/runs/46397918021/jobs.
- Why serial: --maxWorkers=1 https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L645.
- Postgres: https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L513 services.postgres.image postgres:16 | https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L513 services.post....
- Company product: https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/README.md#L26 — Organization; README: 'Pricing'.
- Pays for CI (information only): no — github-hosted ubuntu-24.04 https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/.github/workflows/ci.yml#L506.
- E2E jobs: self-host one command [playwright, serial: playwright.config.ts workers: process.env.CI ? 1 : undefined] https://raw.githubusercontent.com/backenly/backenly/6dd8ac86465746fdba3580e3a9270a1401c65657/playwright.config.ts; minutes: not measured.
- E2E in other push/PR workflows: none; minutes from their own runs: ci.yml: DECLARED job sum 8.55 min (n=5, push).
- Engine should win: serial today, 31.38 min DECLARED (n=5) in the Postgres test job; >= 30 min: the largest headroom.
- Engine may not win (assessment, not measured): AI term in test files (mocked).

### 5. [rekey-dev/rekey](https://github.com/rekey-dev/rekey)

- What it is: Self-hostable auth and billing behind one API. A user's login and their plan live in the same place. MIT licensed. (https://rekey.dev; 11 stars, Organization).
- Category K1; language / runner: TypeScript / vitest.
- DECLARED: 27.75 min, n=5 (push); runs: https://api.github.com/repos/rekey-dev/rekey/actions/runs/42878086749/jobs https://api.github.com/repos/rekey-dev/rekey/actions/runs/40577462964/jobs https://api.github.com/repos/rekey-dev/rekey/actions/runs/40107986363/jobs https://api.github.com/repos/rekey-dev/rekey/actions/runs/40026671856/jobs https://api.github.com/repos/rekey-dev/rekey/actions/runs/39670797227/jobs.
- Why serial: vitest config https://raw.githubusercontent.com/rekey-dev/rekey/7e6f856148c568a9de8cbf56adc3532c179f7afc/apps/api/vitest.config.ts#L11.
- Postgres: https://raw.githubusercontent.com/rekey-dev/rekey/7e6f856148c568a9de8cbf56adc3532c179f7afc/.github/workflows/ci.yml#L255 services.postgres.image postgres:16-alpine | https://raw.githubusercontent.com/rekey-dev/rekey/7e6f856148c568a9de8cbf56adc3532c179f7afc/.github/workflows/ci.yml#L255 services.p....
- Company product: https://rekey.dev/pricing — Organization; pricing page: '$99'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/rekey-dev/rekey/7e6f856148c568a9de8cbf56adc3532c179f7afc/.github/workflows/ci.yml#L234.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 27.75 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): none recorded.

### 6. [getyak/capir](https://github.com/getyak/capir)

- What it is: capri — a personal Agent for important people and unfinished work. Screenshot-first, source-linked, and human-reviewed. (gettalentsignal.com; 2 stars, Organization).
- Category K3; language / runner: TypeScript / vitest.
- DECLARED: 26.55 min, n=5 (push); runs: https://api.github.com/repos/getyak/capir/actions/runs/46931213753/jobs https://api.github.com/repos/getyak/capir/actions/runs/46921489678/jobs https://api.github.com/repos/getyak/capir/actions/runs/46916308459/jobs https://api.github.com/repos/getyak/capir/actions/runs/46911742423/jobs https://api.github.com/repos/getyak/capir/actions/runs/42552010422/jobs.
- Why serial: --maxWorkers=1 https://raw.githubusercontent.com/getyak/capir/204497596661b3caaf92a731b10339f229535b40/.github/workflows/ci.yml#L310.
- Postgres: https://raw.githubusercontent.com/getyak/capir/204497596661b3caaf92a731b10339f229535b40/.github/workflows/ci.yml#L234 services.get350-postgres.image postgres:18-alpine | https://raw.githubusercontent.com/getyak/capir/204497596661b3caaf92a731b10339f229535b40/.github/workflows/ci.yml#L234 services.....
- Company product: https://gettalentsignal.com — Organization; homepage: 'Pricing'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/getyak/capir/204497596661b3caaf92a731b10339f229535b40/.github/workflows/ci.yml#L230.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 26.55 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): AI term in test files (mocked).

### 7. [Viindoo/odoo-semantic-server](https://github.com/Viindoo/odoo-semantic-server)

- What it is: Semantic Graph and MCP Server for Odoo Code Intelligence (no homepage; 3 stars, Organization).
- Category K3; language / runner: Python / pytest.
- DECLARED: 25.8 min, n=5 (push); runs: https://api.github.com/repos/Viindoo/odoo-semantic-server/actions/runs/45299926197/jobs https://api.github.com/repos/Viindoo/odoo-semantic-server/actions/runs/45169942248/jobs https://api.github.com/repos/Viindoo/odoo-semantic-server/actions/runs/45154065480/jobs https://api.github.com/repos/Viindoo/odoo-semantic-server/actions/runs/41192416145/jobs https://api.github.com/repos/Viindoo/odoo-sem....
- Why serial: pytest without -n https://raw.githubusercontent.com/Viindoo/odoo-semantic-server/ec1ec2e9b4131a315eb0a46b930cae5095795a7c/.github/workflows/ci.yml#L113 (config https://raw.githubusercontent.com/Viindoo/odoo-semantic-server/ec1ec2e9b4131a315eb0a46b930cae5095795a7c/pyproject.toml) - config without -n.
- Postgres: https://raw.githubusercontent.com/Viindoo/odoo-semantic-server/ec1ec2e9b4131a315eb0a46b930cae5095795a7c/.github/workflows/ci.yml#L16 compose step: docker compose up (postgres image in docker-compose.yml) | https://raw.githubusercontent.com/Viindoo/odoo-semantic-server/ec1ec2e9b4131a315eb0a46b930c....
- Company product: https://raw.githubusercontent.com/Viindoo/odoo-semantic-server/ec1ec2e9b4131a315eb0a46b930cae5095795a7c/README.md#L67 — Organization; README: 'Pricing'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/Viindoo/odoo-semantic-server/ec1ec2e9b4131a315eb0a46b930cae5095795a7c/.github/workflows/ci.yml#L66.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 25.8 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): AI term in test files (mocked).

### 8. [itambox-community/itambox-webapp](https://github.com/itambox-community/itambox-webapp)

- What it is: ITAMbox - Self-hosted IT asset management for hardware, software, custody, procurement, and compliance. (https://itambox.dev; 6 stars, Organization).
- Category K2; language / runner: Python / pytest.
- DECLARED: 25.43 min, n=5 (push); runs: https://api.github.com/repos/itambox-community/itambox-webapp/actions/runs/44419025744/jobs https://api.github.com/repos/itambox-community/itambox-webapp/actions/runs/44221270187/jobs https://api.github.com/repos/itambox-community/itambox-webapp/actions/runs/44219891071/jobs https://api.github.com/repos/itambox-community/itambox-webapp/actions/runs/44215180903/jobs https://api.github.com/repos/....
- Why serial: pytest without -n https://raw.githubusercontent.com/itambox-community/itambox-webapp/8cf7af738f1aaea78f086a701a0375305128578a/.github/workflows/ci.yml.
- Postgres: https://raw.githubusercontent.com/itambox-community/itambox-webapp/8cf7af738f1aaea78f086a701a0375305128578a/.github/workflows/ci.yml#L32 services.postgres.image postgres:18@sha256:74935e72241653ca55e0414067e6d8763aceb8a810eb51b452253ec3dcfc4336 | https://raw.githubusercontent.com/itambox-communit....
- Company product: https://raw.githubusercontent.com/itambox-community/itambox-webapp/8cf7af738f1aaea78f086a701a0375305128578a/README.md#L9 — Organization; README: 'managed service'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/itambox-community/itambox-webapp/8cf7af738f1aaea78f086a701a0375305128578a/.github/workflows/ci.yml#L22.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: .github/workflows/e2e.yml job detect-e2e-scope [other, unknown, ubuntu-latest]; .github/workflows/e2e.yml job e2e-selected [playwright, parallel, ubuntu-latest]; .github/workflows/e2e.yml job e2e-gate [playwright, parallel, ubuntu-latest]; minutes from their own runs: e2e.yml: DECLARED job sum 11.33 min (n=5, push).
- Engine should win: serial today, 25.43 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): none recorded.

### 9. [linagora/openrag](https://github.com/linagora/openrag)

- What it is: An open source, modular, lightweight, and extensible RAG application stack, designed for anyone and everyone. (https://open-rag.ai; 271 stars, Organization).
- Category K3; language / runner: Python / pytest.
- DECLARED: 24.95 min, n=5 (push); runs: https://api.github.com/repos/linagora/openrag/actions/runs/46688885619/jobs https://api.github.com/repos/linagora/openrag/actions/runs/46653111732/jobs https://api.github.com/repos/linagora/openrag/actions/runs/46630994228/jobs https://api.github.com/repos/linagora/openrag/actions/runs/46611870677/jobs https://api.github.com/repos/linagora/openrag/actions/runs/46454105374/jobs.
- Why serial: pytest without -n https://raw.githubusercontent.com/linagora/openrag/0ba4c6b924e58eec9c88fa869f3ad059ce7dddab/.github/workflows/ci.yml#L311 (config https://raw.githubusercontent.com/linagora/openrag/0ba4c6b924e58eec9c88fa869f3ad059ce7dddab/pyproject.toml) - config without -n.
- Postgres: https://raw.githubusercontent.com/linagora/openrag/0ba4c6b924e58eec9c88fa869f3ad059ce7dddab/.github/workflows/ci.yml#L317 compose step: docker compose up (postgres image in docs/assets/compose_linux_gpu.yaml) | https://raw.githubusercontent.com/linagora/openrag/0ba4c6b924e58eec9c88fa869f3ad059ce7....
- Company product: https://open-rag.ai — Organization; homepage: 'per user'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/linagora/openrag/0ba4c6b924e58eec9c88fa869f3ad059ce7dddab/.github/workflows/ci.yml#L290.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 24.95 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): AI term in test files (mocked).

### 10. [plur-ai/plur](https://github.com/plur-ai/plur)

- What it is: Shared memory for AI agents (https://plur.ai; 323 stars, Organization).
- Category K3; language / runner: TypeScript / vitest.
- DECLARED: 19.83 min, n=5 (push); runs: https://api.github.com/repos/plur-ai/plur/actions/runs/46721459172/jobs https://api.github.com/repos/plur-ai/plur/actions/runs/46691057170/jobs https://api.github.com/repos/plur-ai/plur/actions/runs/46678715571/jobs https://api.github.com/repos/plur-ai/plur/actions/runs/46474715700/jobs https://api.github.com/repos/plur-ai/plur/actions/runs/46459728006/jobs.
- Why serial: vitest config https://raw.githubusercontent.com/plur-ai/plur/b3d8337eae33d714c6b415548afb80be6d03e3a8/vitest.config.ts#L82.
- Postgres: https://raw.githubusercontent.com/plur-ai/plur/b3d8337eae33d714c6b415548afb80be6d03e3a8/.github/workflows/ci.yml#L81 services.postgres.image pgvector/pgvector:pg16.
- Company product: https://plur.ai — Organization; homepage: 'hosted service'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/plur-ai/plur/b3d8337eae33d714c6b415548afb80be6d03e3a8/.github/workflows/ci.yml#L56.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 19.83 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): AI term in test files (recorded).

### 11. [gaiadabali/yourtal](https://github.com/gaiadabali/yourtal)

- What it is: ads platfom (no homepage; 0 stars, Organization).
- Category K1; language / runner: TypeScript / vitest.
- DECLARED: 17.45 min, n=5 (push); runs: https://api.github.com/repos/gaiadabali/yourtal/actions/runs/47068521534/jobs https://api.github.com/repos/gaiadabali/yourtal/actions/runs/45994810595/jobs https://api.github.com/repos/gaiadabali/yourtal/actions/runs/45975991969/jobs https://api.github.com/repos/gaiadabali/yourtal/actions/runs/45971629685/jobs https://api.github.com/repos/gaiadabali/yourtal/actions/runs/45970087146/jobs.
- Why serial: vitest config https://raw.githubusercontent.com/gaiadabali/yourtal/f84c006902c7d1160a4f9d890977c006c7636c0b/apps/api/vitest.config.ts#L160.
- Postgres: https://raw.githubusercontent.com/gaiadabali/yourtal/f84c006902c7d1160a4f9d890977c006c7636c0b/.github/workflows/integration.yml#L75 services.postgres.image postgres:18.6-alpine@sha256:77f585114c32fbca283dc835b0596f4e52b51b4c6662d7810b2f4084f60a1873.
- Company product: https://raw.githubusercontent.com/gaiadabali/yourtal/f84c006902c7d1160a4f9d890977c006c7636c0b/README.md#L24 — Organization; README: 'pricing'.
- Pays for CI (information only): no — github-hosted ubuntu-24.04 https://raw.githubusercontent.com/gaiadabali/yourtal/f84c006902c7d1160a4f9d890977c006c7636c0b/.github/workflows/integration.yml#L66.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 17.45 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): none recorded.

### 12. [Unitae/unitae](https://github.com/Unitae/unitae)

- What it is: Open-source congregation management for Jehovah's Witnesses: publishers and reports, meeting programmes, territories on a map, attendance and the information board. Self-host with Docker, or use the managed hosting at unitae.app. (https://www.unitae.app; 3 stars, Organization).
- Category K1; language / runner: TypeScript / vitest.
- DECLARED: 16.83 min, n=5 (pull_request); runs: https://api.github.com/repos/Unitae/unitae/actions/runs/47015734821/jobs https://api.github.com/repos/Unitae/unitae/actions/runs/47015703856/jobs https://api.github.com/repos/Unitae/unitae/actions/runs/47015674255/jobs https://api.github.com/repos/Unitae/unitae/actions/runs/47013560964/jobs https://api.github.com/repos/Unitae/unitae/actions/runs/47013416591/jobs.
- Why serial: vitest config https://raw.githubusercontent.com/Unitae/unitae/e610c9606ca6edfbe87a44c5f6bcda6fb9c7f467/app/tests/vitest.config.integration.ts#L23.
- Postgres: https://raw.githubusercontent.com/Unitae/unitae/e610c9606ca6edfbe87a44c5f6bcda6fb9c7f467/.github/workflows/continuous-integration.yml#L145 services.postgres.image postgres:17-alpine.
- Company product: https://raw.githubusercontent.com/Unitae/unitae/e610c9606ca6edfbe87a44c5f6bcda6fb9c7f467/README.md#L5 — Organization; README: 'managed service'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/Unitae/unitae/e610c9606ca6edfbe87a44c5f6bcda6fb9c7f467/.github/workflows/continuous-integration.yml#L142.
- E2E jobs: E2E Tests [playwright, parallel: Playwright default workers (half the runner's cores)] https://raw.githubusercontent.com/Unitae/unitae/e610c9606ca6edfbe87a44c5f6bcda6fb9c7f467/.github/workflows/continuous-integration.yml; minutes: DECLARED job sum 3.53 min, wall 3.53 min (median of 5 runs, up to 1 jobs; cancelled,success).
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 16.83 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): none recorded.

### 13. [fibtecltd/pyvar](https://github.com/fibtecltd/pyvar)

- What it is: Open-source financial risk platform with 385+ JIT-accelerated functions for fast VaR and Monte Carlo simulations. (https://www.pyvar.com; 1 stars, Organization).
- Category K3; language / runner: Python / pytest.
- DECLARED: 15.22 min, n=5 (pull_request); runs: https://api.github.com/repos/fibtecltd/pyvar/actions/runs/47096139156/jobs https://api.github.com/repos/fibtecltd/pyvar/actions/runs/47079596384/jobs https://api.github.com/repos/fibtecltd/pyvar/actions/runs/46956534828/jobs https://api.github.com/repos/fibtecltd/pyvar/actions/runs/46873561137/jobs https://api.github.com/repos/fibtecltd/pyvar/actions/runs/46688757975/jobs.
- Why serial: pytest without -n https://raw.githubusercontent.com/fibtecltd/pyvar/f6d2258e74514ee36aa74ab8733d55358bc403bc/.github/workflows/ci.yml#L125 (config https://raw.githubusercontent.com/fibtecltd/pyvar/f6d2258e74514ee36aa74ab8733d55358bc403bc/pytest.ini) - config without -n.
- Postgres: https://raw.githubusercontent.com/fibtecltd/pyvar/f6d2258e74514ee36aa74ab8733d55358bc403bc/.github/workflows/ci.yml#L101 services.postgres.image postgres:16-alpine.
- Company product: https://www.pyvar.com — Organization; homepage: 'Pricing'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/fibtecltd/pyvar/f6d2258e74514ee36aa74ab8733d55358bc403bc/.github/workflows/ci.yml#L85.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 15.22 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): AI term in test files (mocked).

### 14. [openwhistle/OpenWhistle](https://github.com/openwhistle/OpenWhistle)

- What it is: Free, open source whistleblowing software (Hinweisgebersystem) for EU Directive 2019/1937 and the German HinSchG: self-hosted, anonymous, Docker. (https://openwhistle.net; 11 stars, Organization).
- Category K2; language / runner: Python / pytest.
- DECLARED: 13.17 min, n=5 (push); runs: https://api.github.com/repos/openwhistle/OpenWhistle/actions/runs/46804153963/jobs https://api.github.com/repos/openwhistle/OpenWhistle/actions/runs/46573966623/jobs https://api.github.com/repos/openwhistle/OpenWhistle/actions/runs/46346455797/jobs https://api.github.com/repos/openwhistle/OpenWhistle/actions/runs/46211056783/jobs https://api.github.com/repos/openwhistle/OpenWhistle/actions/runs....
- Why serial: pytest without -n https://raw.githubusercontent.com/openwhistle/OpenWhistle/7653dabfad7643d6ac97e6eeaac1f4c8e5ae260f/.github/workflows/ci.yml#L138 (config https://raw.githubusercontent.com/openwhistle/OpenWhistle/7653dabfad7643d6ac97e6eeaac1f4c8e5ae260f/pyproject.toml) - config without -n.
- Postgres: https://raw.githubusercontent.com/openwhistle/OpenWhistle/7653dabfad7643d6ac97e6eeaac1f4c8e5ae260f/.github/workflows/ci.yml#L80 services.postgres.image postgres:18-alpine@sha256:898c60cb390d1085bc97bdd6a1ae968757421df394b071848b52b1c09c89d6a5.
- Company product: https://openwhistle.net — Organization; homepage: 'paid tier'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/openwhistle/OpenWhistle/7653dabfad7643d6ac97e6eeaac1f4c8e5ae260f/.github/workflows/ci.yml#L74.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: .github/workflows/e2e.yml job e2e [playwright, parallel, ubuntu-latest]; minutes from their own runs: e2e.yml: DECLARED job sum 8.62 min (n=5, push).
- Engine should win: serial today, 13.17 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): under 15 min: a smaller gain ceiling.

### 15. [langwatch/langwatch](https://github.com/langwatch/langwatch)

- What it is: Open-Source Agent Observability & Evals for AI Platform teams. Trace, test, route and govern every agent & coding assistant in the company. (https://langwatch.ai; 5058 stars, Organization).
- Category K3; language / runner: TypeScript / pytest.
- DECLARED: 11.75 min, n=3 (push); runs: https://api.github.com/repos/langwatch/langwatch/actions/runs/46589398155/jobs https://api.github.com/repos/langwatch/langwatch/actions/runs/46568142036/jobs https://api.github.com/repos/langwatch/langwatch/actions/runs/46468544215/jobs.
- Why serial: pytest without -n https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/sdks/python/Makefile#L3 (config https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/sdks/python/pyproject.toml) - config without -n.
- Postgres: https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/.github/workflows/sdk-python-ci.yml#L148 services.postgres.image postgres:16.
- Company product: https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/README.md#L77 — Organization; README: 'commercial license'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/langwatch/langwatch/68899439176ffabcb291b789efed6ccd2930c8bc/.github/workflows/sdk-python-ci.yml#L104.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: .github/workflows/clickhouse-serverless-chart.yml job e2e [other, unknown, ubuntu-latest]; .github/workflows/clickhouse-serverless.yml job e2e [other, unknown, ubuntu-latest]; .github/workflows/e2e-ci.yml job e2e [playwright, parallel, ubuntu-latest]; .github/workflows/langwatch-chart.yml job e2e [other, parallel, ubuntu-latest]; .github/workflows/sdk-javascript-ci.yml job e2e [other, unknown, ubuntu-latest]; minutes from their own runs: clickhouse-serverless-chart.yml: DECLARED job sum 5.78 min (n=5, push); clickhouse-serverless.yml: DECLARED job sum 5.08 min (n=5, push); e2e-ci.yml: DECLARED job sum 10.95 min (n=5, push); langwatch-chart.yml: DECLARED job sum 79.68 min (n=5, push); sdk-javascript-ci.yml: DECLARED job sum 9.7 min (n=5, push).
- Engine should win: serial today, 11.75 min DECLARED (n=3) in the Postgres test job.
- Engine may not win (assessment, not measured): e2e jobs take longer (79.68 min DECLARED job sum, longest e2e workflow) and are not the Postgres test job; under 15 min: a smaller gain ceiling; n=3 runs only; AI term in test files (recorded).

### 16. [pucardotorg/dristi-be](https://github.com/pucardotorg/dristi-be)

- What it is: Drisiti API Services (no homepage; 8 stars, Organization).
- Category K2; language / runner: Python / pytest.
- DECLARED: 10.77 min, n=5 (push); runs: https://api.github.com/repos/pucardotorg/dristi-be/actions/runs/46833145726/jobs https://api.github.com/repos/pucardotorg/dristi-be/actions/runs/46823245829/jobs https://api.github.com/repos/pucardotorg/dristi-be/actions/runs/46817935120/jobs https://api.github.com/repos/pucardotorg/dristi-be/actions/runs/46758787775/jobs https://api.github.com/repos/pucardotorg/dristi-be/actions/runs/465838099....
- Why serial: pytest without -n https://raw.githubusercontent.com/pucardotorg/dristi-be/48bbcab9ceb7fefb665c5ee6e55fb7064f799551/.github/workflows/ci.yml#L89.
- Postgres: https://raw.githubusercontent.com/pucardotorg/dristi-be/48bbcab9ceb7fefb665c5ee6e55fb7064f799551/.github/workflows/ci.yml#L22 services.postgres.image postgres:16-alpine.
- Company product: https://raw.githubusercontent.com/pucardotorg/dristi-be/48bbcab9ceb7fefb665c5ee6e55fb7064f799551/README.md#L256 — Organization; README: 'per user'.
- Pays for CI (information only): no — github-hosted ubuntu-latest https://raw.githubusercontent.com/pucardotorg/dristi-be/48bbcab9ceb7fefb665c5ee6e55fb7064f799551/.github/workflows/ci.yml#L15.
- E2E jobs: none in the test workflow; minutes: not measured.
- E2E in other push/PR workflows: none.
- Engine should win: serial today, 10.77 min DECLARED (n=5) in the Postgres test job.
- Engine may not win (assessment, not measured): under 15 min: a smaller gain ceiling.

## Search, pool and reads

- Wave 1 (q1-q6 search, commit 94ed5371f): rows 596; its report is in that commit.
- Wave 2 pool: `hits/q7.jsonl`, 100150 repositories from dbsc@85b36b24 (postgres x runner-term pairs; `import_pool.py`). A0 read so far: 101161.
- Sources: q1-q6 (GitHub code search), dbsc@85b36b24 (wave 2).

Decisions over all rows: dropped 1756, excluded 358, fail 6971, not screened 12, pending 1437, qualifies 16, unknown 7.

Read errors (unknown, never a fail; one retry each): 2 — [LCNINE/almondyoung-server](https://github.com/LCNINE/almondyoung-server) (read error (retry pending)), [HEPData/hepdata](https://github.com/HEPData/hepdata) (read error (retry pending)).
Other unknowns (not read yet, e.g. homepage): 5.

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
| 52 | H | 5 | results/52.jsonl, 5 lines |
| 53 | A | 300 | results/53.jsonl, 300 lines |
| 54 | A | 300 | results/54.jsonl, 300 lines |
| 55 | A0 | 3000 | results/55.jsonl, 3000 lines |
| 56 | A0 | 3000 | results/56.jsonl, 3000 lines |
| 57 | A0 | 3000 | results/57.jsonl, 3000 lines |
| 58 | A0 | 3000 | results/58.jsonl, 3000 lines |
| 75 | A | 300 | results/75.jsonl, 300 lines |
| 76 | A | 300 | results/76.jsonl, 300 lines |
| 77 | A0 | 3000 | results/77.jsonl, 3000 lines |
| 78 | A0 | 3000 | results/78.jsonl, 3000 lines |
| 79 | A0 | 3000 | results/79.jsonl, 3000 lines |
| 80 | A0 | 3000 | results/80.jsonl, 3000 lines |
| 81 | A0 | 3000 | results/81.jsonl, 3000 lines |
| 82 | A0 | 3000 | results/82.jsonl, 3000 lines |
| 83 | A0 | 3000 | results/83.jsonl, 3000 lines |
| 84 | A0 | 3000 | results/84.jsonl, 3000 lines |
| 85 | B | 50 | results/85.jsonl, 50 lines |
| 86 | B | 50 | results/86.jsonl, 50 lines |
| 87 | B | 50 | results/87.jsonl, 50 lines |
| 88 | B | 50 | results/88.jsonl, 50 lines |
| 89 | A | 300 | results/89.jsonl, 300 lines |
| 90 | A | 300 | results/90.jsonl, 300 lines |
| 91 | A0 | 3000 | results/91.jsonl, 3000 lines |
| 92 | A0 | 3000 | results/92.jsonl, 3000 lines |
| 93 | A0 | 3000 | results/93.jsonl, 3000 lines |
| 94 | A0 | 3000 | results/94.jsonl, 3000 lines |
| 95 | A0 | 3000 | results/95.jsonl, 3000 lines |
| 96 | A0 | 3000 | results/96.jsonl, 3000 lines |
| 97 | A0 | 1488 | results/97.jsonl, 1488 lines |
| 136 | H | 5 | results/136.jsonl, 5 lines |
| 137 | E | 3 | results/137.jsonl, 3 lines |
| 138 | B | 50 | results/138.jsonl, 50 lines |
| 139 | B | 14 | results/139.jsonl, 14 lines |
| 140 | B | 1 | results/140.jsonl, 1 lines |
| 141 | B | 1 | results/141.jsonl, 1 lines |
| 142 | B | 1 | results/142.jsonl, 1 lines |
| 143 | B | 2 | results/143.jsonl, 2 lines |
| 144 | B | 1 | results/144.jsonl, 1 lines |
| 145 | B | 2 | results/145.jsonl, 2 lines |
| 146 | B | 1 | results/146.jsonl, 1 lines |
| 147 | B | 1 | results/147.jsonl, 1 lines |
| 148 | B | 1 | results/148.jsonl, 1 lines |
| 149 | B | 50 | results/149.jsonl, 50 lines |
| 150 | B | 50 | results/150.jsonl, 50 lines |
| 151 | B | 30 | results/151.jsonl, 30 lines |
| 152 | B | 5 | results/152.jsonl, 5 lines |
| 153 | B | 2 | results/153.jsonl, 2 lines |
| 154 | B | 13 | results/154.jsonl, 13 lines |
| 155 | A | 300 | results/155.jsonl, 300 lines |
| 156 | A | 300 | results/156.jsonl, 300 lines |
| 157 | A | 300 | results/157.jsonl, 300 lines |
| 158 | A | 300 | results/158.jsonl, 300 lines |
| 159 | A | 300 | results/159.jsonl, 300 lines |
| 160 | A | 300 | results/160.jsonl, 300 lines |
| 161 | H | 5 | results/161.jsonl, 5 lines |
| 162 | E | 3 | results/162.jsonl, 3 lines |
| 163 | B | 7 | results/163.jsonl, 7 lines |
| 170 | A | 300 | results/170.jsonl, 300 lines |
| 171 | A | 300 | results/171.jsonl, 300 lines |
| 172 | A | 300 | results/172.jsonl, 300 lines |
| 173 | A | 300 | results/173.jsonl, 300 lines |
| 174 | A | 300 | results/174.jsonl, 300 lines |
| 175 | A | 300 | results/175.jsonl, 300 lines |
| 176 | B | 4 | results/176.jsonl, 4 lines |
| 177 | B | 50 | results/177.jsonl, 50 lines |
| 178 | B | 50 | results/178.jsonl, 50 lines |
| 179 | B | 50 | results/179.jsonl, 50 lines |
| 180 | B | 50 | results/180.jsonl, 50 lines |
| 181 | B | 50 | results/181.jsonl, 50 lines |
| 182 | B | 50 | results/182.jsonl, 50 lines |
| 183 | B | 50 | results/183.jsonl, 50 lines |
| 184 | B | 50 | results/184.jsonl, 50 lines |
| 185 | H | 7 | results/185.jsonl, 7 lines |
| 186 | E | 1 | results/186.jsonl, 1 lines |
| 187 | B | 50 | results/187.jsonl, 50 lines |
| 188 | B | 50 | results/188.jsonl, 50 lines |
| 189 | B | 50 | results/189.jsonl, 50 lines |
| 190 | B | 50 | results/190.jsonl, 50 lines |
| 191 | B | 50 | results/191.jsonl, 50 lines |
| 192 | B | 50 | results/192.jsonl, 50 lines |
| 193 | A | 300 | results/193.jsonl, 300 lines |
| 194 | A | 300 | results/194.jsonl, 300 lines |
| 195 | A | 300 | results/195.jsonl, 300 lines |
| 196 | A | 300 | results/196.jsonl, 300 lines |
| 197 | A | 300 | results/197.jsonl, 300 lines |
| 198 | A | 300 | results/198.jsonl, 300 lines |
| 199 | H | 2 | results/199.jsonl, 2 lines |
| 200 | B | 50 | results/200.jsonl, 50 lines |
| 201 | B | 50 | results/201.jsonl, 50 lines |
| 202 | B | 9 | results/202.jsonl, 9 lines |
| 203 | B | 6 | results/203.jsonl, 6 lines |
| 204 | B | 6 | results/204.jsonl, 6 lines |
| 205 | B | 7 | results/205.jsonl, 7 lines |
| 206 | B | 6 | results/206.jsonl, 6 lines |
| 207 | B | 7 | results/207.jsonl, 7 lines |
| 208 | A | 300 | results/208.jsonl, 300 lines |
| 209 | A | 172 | results/209.jsonl, 172 lines |
| 210 | H | 1 | results/210.jsonl, 1 lines |
| 211 | E | 1 | results/211.jsonl, 1 lines |
| 212 | A0 | 223 | results/212.jsonl, 223 lines |
| 213 | A | 145 | results/213.jsonl, 145 lines |
| 214 | B | 20 | results/214.jsonl, 20 lines |
| 215 | B | 50 | results/215.jsonl, 50 lines |
| 216 | B | 50 | results/216.jsonl, 50 lines |
| 217 | H | 1 | results/217.jsonl, 1 lines |
| 218 | B | 50 | results/218.jsonl, 50 lines |
| 219 | B | 50 | results/219.jsonl, 50 lines |
| 220 | B | 50 | results/220.jsonl, 50 lines |
| 221 | B | 43 | results/221.jsonl, 43 lines |
| 222 | W | 1 | results/222.jsonl, 1 lines |
| 223 | B | 8 | results/223.jsonl, 8 lines |
| 224 | A0 | 791 | results/224.jsonl, 791 lines |
| 225 | A | 300 | results/225.jsonl, 300 lines |
| 226 | A | 300 | results/226.jsonl, 300 lines |
| 227 | A | 52 | results/227.jsonl, 52 lines |
| 228 | W | 5 | results/228.jsonl, 5 lines |
| 229 | W | 5 | results/229.jsonl, 5 lines |
| 230 | W | 1 | results/230.jsonl, 1 lines |
| 231 | B | 50 | results/231.jsonl, 50 lines |
| 232 | B | 8 | results/232.jsonl, 8 lines |
| 233 | H | 4 | results/233.jsonl, 4 lines |
| 234 | B | 26 | no result |

# T3 extension: company-backed serial-on-purpose suites

Founder decision 2026-12-03 (new-brain `gstack/projects/Mircoguidetti-new-brain/main-ceo-review-validation-sources-20261203.md`, Founder answer): candidates for the 20-app set under the T3 rules unchanged; a matrix of shards each running one serial process counts as serial today.

Durations: GitHub Actions job timestamps (completed_at - started_at) of the last 10 successful runs that ran the suite, read by reader mode W. Label: DECLARED (our rule: numbers from GitHub's own records are DECLARED; MEASURED is reserved for our own timing). Sum = all DB-test shards added per run (the pipeline's DECLARED minutes); longest = critical path; wall = first job start to last job end of the whole workflow.

| App | Workflow (event/branch) | Runs | Shards | Shard median | Sum median (DECLARED) | Longest shard | Workflow wall | Per-shard concurrency | Runner |
|---|---|---|---|---|---|---|---|---|---|
| twentyhq/twenty | ci-server.yaml (pull_request) | 10 | 24 | 11.62 | 276.42 | 13.99 | 16.04 | serial per shard | jest |
| twentyhq/twenty | ci-server-integration-test-timings.yaml (any) | 5 | 16/24 | 8.69 | 169.6 | 11.62 | 11.93 | serial per shard | jest |
| medusajs/medusa | action.yml (develop) | 10 | 14 | 3.3 | 50.68 | 6.07 | 8.43 | parallel per shard | jest |
| calcom/cal.com | pr.yml (pull_request_target) | 10 | 5 | 4.5 | 20.07 | 4.69 | 18.4 | parallel per shard | vitest + jest |
| payloadcms/payload | main.yml (main) | 10 | 18 | 12.09 | 214.6 | 14.41 | 34.92 | serial per shard | vitest |
| triggerdotdev/trigger.dev | pr_checks.yml (merge_group) | 10 | 3/11 | 3.39 | 10.32 | 3.66 | 9.07 | mixed: internal serial per vitest process, 12 processes per job; webapp parallel | vitest |
| triggerdotdev/trigger.dev | publish.yml (main) | 10 | 11 | 3.42 | 42.12 | 5.77 | 8.26 | mixed: internal serial per vitest process, 12 processes per job; webapp parallel | vitest |
| n8n-io/n8n | ci-pull-requests.yml (merge_group) | 10 | 3 | 6.93 | 20.8 | 7.6 | 9.97 | parallel per shard | vitest |
| lightdash/lightdash | ai-agent-integration-tests.yml (any) | 10 | 2/4 | 5.42 | 22.52 | 7.52 | 18.86 | no regular CI Postgres test job (weekly LLM eval only) | vitest |
| formbricks/formbricks | integration-tests.yml (merge_group) | 10 | 1 | 19.24 | 19.24 | 19.24 | 19.24 | serial (one job) | vitest |
| strapi/strapi | tests.yml (develop) | 10 | 27 | 6.94 | 198.23 | 12.11 | 22.1 | serial per shard | jest |

## Per app

### twentyhq/twenty — ci-server.yaml

- Job filter: `^server-integration-test / server-integration-test \(\d+\)$`; event pull_request, branch None.
- Services: postgres:18, redis, clickhouse. Concurrency evidence: packages/twenty-server/jest-integration.config.ts L51 maxWorkers: 1.
- Runs (2026-12-03 to 2026-12-03): [47192905168](https://github.com/twentyhq/twenty/actions/runs/47192905168) 268.5, [47186220294](https://github.com/twentyhq/twenty/actions/runs/47186220294) 350.2, [47185740486](https://github.com/twentyhq/twenty/actions/runs/47185740486) 265.0, [47185044673](https://github.com/twentyhq/twenty/actions/runs/47185044673) 342.1, [47181946406](https://github.com/twentyhq/twenty/actions/runs/47181946406) 266.2, [47181495314](https://github.com/twentyhq/twenty/actions/runs/47181495314) 277.3, [47173157540](https://github.com/twentyhq/twenty/actions/runs/47173157540) 278.2, [47171626668](https://github.com/twentyhq/twenty/actions/runs/47171626668) 262.0, [47170733955](https://github.com/twentyhq/twenty/actions/runs/47170733955) 275.5, [47169793173](https://github.com/twentyhq/twenty/actions/runs/47169793173) 278.4 (sum, min).
- Runs passed over (suite not run or not successful): 10.

### twentyhq/twenty — ci-server-integration-test-timings.yaml

- Job filter: `server-integration-test \(\d+\)$`; event None, branch None.
- Services: postgres:18, redis, clickhouse. Concurrency evidence: packages/twenty-server/jest-integration.config.ts L51 maxWorkers: 1.
- Runs (2026-10-23 to 2026-11-22): [44965556245](https://github.com/twentyhq/twenty/actions/runs/44965556245) 244.0, [43657177374](https://github.com/twentyhq/twenty/actions/runs/43657177374) 227.7, [42428775469](https://github.com/twentyhq/twenty/actions/runs/42428775469) 169.6, [40325299974](https://github.com/twentyhq/twenty/actions/runs/40325299974) 135.0, [39961543657](https://github.com/twentyhq/twenty/actions/runs/39961543657) 136.1 (sum, min).
- Runs passed over (suite not run or not successful): 0.

### medusajs/medusa — action.yml

- Job filter: `^(Package Integration Tests \((slow|fast)\)|HTTP Integration Tests|Module Integration Tests) - Shard \d+$`; event None, branch develop.
- Services: postgres, redis. Concurrency evidence: .github/workflows/action.yml L260/338/416 --maxWorkers=<cpu cores>.
- Runs (2026-12-02 to 2026-12-03): [47130087621](https://github.com/medusajs/medusa/actions/runs/47130087621) 53.5, [47114107952](https://github.com/medusajs/medusa/actions/runs/47114107952) 52.1, [47079586779](https://github.com/medusajs/medusa/actions/runs/47079586779) 49.7, [47065070304](https://github.com/medusajs/medusa/actions/runs/47065070304) 51.7, [47062467603](https://github.com/medusajs/medusa/actions/runs/47062467603) 49.5, [46962975381](https://github.com/medusajs/medusa/actions/runs/46962975381) 49.6, [46958155145](https://github.com/medusajs/medusa/actions/runs/46958155145) 49.2, [46904861293](https://github.com/medusajs/medusa/actions/runs/46904861293) 53.2, [46902037334](https://github.com/medusajs/medusa/actions/runs/46902037334) 52.6, [46885030945](https://github.com/medusajs/medusa/actions/runs/46885030945) 49.5 (sum, min).
- Runs passed over (suite not run or not successful): 0.

### calcom/cal.com — pr.yml

- Job filter: `^Tests / (Integration|E2E API v2 \(\d+/4\))$`; event pull_request_target, branch None.
- Services: postgres:18, mailhog, redis. Concurrency evidence: vitest.config.mts L110 pool forks (default workers); apps/api/v2/jest-e2e.ts L9-12 maxWorkers 4.
- Runs (2026-07-02 to 2026-11-03): [41702122520](https://github.com/calcom/cal.diy/actions/runs/41702122520) 30.6, [41386532041](https://github.com/calcom/cal.diy/actions/runs/41386532041) 25.9, [40703699568](https://github.com/calcom/cal.diy/actions/runs/40703699568) 32.5, [36227913583](https://github.com/calcom/cal.diy/actions/runs/36227913583) 33.0, [29006754859](https://github.com/calcom/cal.diy/actions/runs/29006754859) 19.3, [28879952313](https://github.com/calcom/cal.diy/actions/runs/28879952313) 20.9, [28777923458](https://github.com/calcom/cal.diy/actions/runs/28777923458) 18.7, [28735252558](https://github.com/calcom/cal.diy/actions/runs/28735252558) 18.5, [28643910640](https://github.com/calcom/cal.diy/actions/runs/28643910640) 18.9, [28612788088](https://github.com/calcom/cal.diy/actions/runs/28612788088) 19.3 (sum, min).
- Runs passed over (suite not run or not successful): 1.

### payloadcms/payload — main.yml

- Job filter: `^int-(postgres(-custom-schema|-uuid|-uuidv7|-read-replica)?|supabase) \(\d/3\)$`; event None, branch main.
- Services: postgis-vector (docker compose), redis, storage emulators. Concurrency evidence: vitest.config.ts L124-126 project int fileParallelism: false.
- Runs (2026-12-01 to 2026-12-03): [47193724907](https://github.com/payloadcms/payload/actions/runs/47193724907) 209.8, [47003196717](https://github.com/payloadcms/payload/actions/runs/47003196717) 212.1, [46995380129](https://github.com/payloadcms/payload/actions/runs/46995380129) 218.4, [46902216309](https://github.com/payloadcms/payload/actions/runs/46902216309) 210.5, [46901669271](https://github.com/payloadcms/payload/actions/runs/46901669271) 210.2, [46767523153](https://github.com/payloadcms/payload/actions/runs/46767523153) 220.2, [46731678496](https://github.com/payloadcms/payload/actions/runs/46731678496) 222.2, [46727876958](https://github.com/payloadcms/payload/actions/runs/46727876958) 213.0, [46726906638](https://github.com/payloadcms/payload/actions/runs/46726906638) 218.9, [46679226855](https://github.com/payloadcms/payload/actions/runs/46679226855) 216.2 (sum, min).
- Runs passed over (suite not run or not successful): 0.

### triggerdotdev/trigger.dev — pr_checks.yml

- Job filter: `^(webapp / 🧪 Unit Tests: Webapp \(\d, 6\)|internal / 🧪 Unit Tests: Internal \(\d\)|packages / 🧪 Unit Tests: Packages \(\d, 3\))$`; event merge_group, branch None.
- Services: testcontainers postgres 14/17, clickhouse, redis, minio. Concurrency evidence: vitest.internal.config.ts L14-16; apps/webapp/vitest.config.ts L66-67 maxWorkers 50%.
- Runs (2026-12-01 to 2026-12-02): [46858252548](https://github.com/triggerdotdev/trigger.dev/actions/runs/46858252548) 40.1, [46671658870](https://github.com/triggerdotdev/trigger.dev/actions/runs/46671658870) 37.8, [46650596603](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650596603) 10.7, [46650548788](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650548788) 10.1, [46650498567](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650498567) 9.7, [46650449452](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650449452) 9.4, [46650380164](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650380164) 10.8, [46650310596](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650310596) 9.6, [46650237673](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650237673) 10.5, [46650166104](https://github.com/triggerdotdev/trigger.dev/actions/runs/46650166104) 9.6 (sum, min).
- Runs passed over (suite not run or not successful): 0.

### triggerdotdev/trigger.dev — publish.yml

- Job filter: `^units / (webapp / 🧪 Unit Tests: Webapp \(\d, 6\)|internal / 🧪 Unit Tests: Internal \(\d\)|packages / 🧪 Unit Tests: Packages \(\d, 3\))$`; event None, branch main.
- Services: testcontainers postgres 14/17, clickhouse, redis, minio. Concurrency evidence: vitest.internal.config.ts L14-16; apps/webapp/vitest.config.ts L66-67 maxWorkers 50%.
- Runs (2026-12-03 to 2026-12-03): [47163915439](https://github.com/triggerdotdev/trigger.dev/actions/runs/47163915439) 41.3, [47155471979](https://github.com/triggerdotdev/trigger.dev/actions/runs/47155471979) 44.1, [47153590027](https://github.com/triggerdotdev/trigger.dev/actions/runs/47153590027) 43.6, [47146453914](https://github.com/triggerdotdev/trigger.dev/actions/runs/47146453914) 45.8, [47146102984](https://github.com/triggerdotdev/trigger.dev/actions/runs/47146102984) 42.3, [47139116200](https://github.com/triggerdotdev/trigger.dev/actions/runs/47139116200) 41.8, [47136851171](https://github.com/triggerdotdev/trigger.dev/actions/runs/47136851171) 42.3, [47126862930](https://github.com/triggerdotdev/trigger.dev/actions/runs/47126862930) 42.0, [47122177652](https://github.com/triggerdotdev/trigger.dev/actions/runs/47122177652) 41.4, [47115847154](https://github.com/triggerdotdev/trigger.dev/actions/runs/47115847154) 40.4 (sum, min).
- Runs passed over (suite not run or not successful): 0.

### n8n-io/n8n — ci-pull-requests.yml

- Job filter: `^DB Tests / Postgres \d+ Integration \(\d/3\)$`; event merge_group, branch None.
- Services: postgres 18.4 (testcontainers). Concurrency evidence: .github/scripts/db-test-matrix.mjs L36 --maxWorkers=100%.
- Runs (2026-12-03 to 2026-12-03): [47185043236](https://github.com/n8n-io/n8n/actions/runs/47185043236) 21.4, [47164163108](https://github.com/n8n-io/n8n/actions/runs/47164163108) 20.2, [47164046884](https://github.com/n8n-io/n8n/actions/runs/47164046884) 18.1, [47163602650](https://github.com/n8n-io/n8n/actions/runs/47163602650) 18.1, [47155311616](https://github.com/n8n-io/n8n/actions/runs/47155311616) 19.9, [47154828576](https://github.com/n8n-io/n8n/actions/runs/47154828576) 21.8, [47154254164](https://github.com/n8n-io/n8n/actions/runs/47154254164) 22.2, [47153222418](https://github.com/n8n-io/n8n/actions/runs/47153222418) 21.6, [47151492631](https://github.com/n8n-io/n8n/actions/runs/47151492631) 20.1, [47149909828](https://github.com/n8n-io/n8n/actions/runs/47149909828) 22.2 (sum, min).
- Runs passed over (suite not run or not successful): 3.

### lightdash/lightdash — ai-agent-integration-tests.yml

- Job filter: `^ai-agent-tests \(`; event None, branch None.
- Services: pgvector pg16. Concurrency evidence: .github/workflows/ai-agent-integration-tests.yml (cron, continue-on-error).
- Runs (2026-02-23 to 2026-03-19): [23289170768](https://github.com/lightdash/lightdash/actions/runs/23289170768) 14.2, [23288547467](https://github.com/lightdash/lightdash/actions/runs/23288547467) 23.6, [23134583771](https://github.com/lightdash/lightdash/actions/runs/23134583771) 22.8, [23057246020](https://github.com/lightdash/lightdash/actions/runs/23057246020) 22.8, [23055356192](https://github.com/lightdash/lightdash/actions/runs/23055356192) 24.1, [22844424085](https://github.com/lightdash/lightdash/actions/runs/22844424085) 24.6, [22773484773](https://github.com/lightdash/lightdash/actions/runs/22773484773) 21.8, [22769063315](https://github.com/lightdash/lightdash/actions/runs/22769063315) 22.3, [22567302045](https://github.com/lightdash/lightdash/actions/runs/22567302045) 22.2, [22298059479](https://github.com/lightdash/lightdash/actions/runs/22298059479) 20.9 (sum, min).
- Runs passed over (suite not run or not successful): 0.

### formbricks/formbricks — integration-tests.yml

- Job filter: `^Better Auth integration tests$`; event merge_group, branch None.
- Services: pgvector, valkey. Concurrency evidence: apps/web/vitest.integration.config.mts L63 fileParallelism: false.
- Runs (2026-12-02 to 2026-12-03): [47131129517](https://github.com/formbricks/formbricks/actions/runs/47131129517) 21.4, [47121098516](https://github.com/formbricks/formbricks/actions/runs/47121098516) 21.8, [47072797965](https://github.com/formbricks/formbricks/actions/runs/47072797965) 14.3, [47068360367](https://github.com/formbricks/formbricks/actions/runs/47068360367) 14.8, [46958986447](https://github.com/formbricks/formbricks/actions/runs/46958986447) 20.6, [46906527598](https://github.com/formbricks/formbricks/actions/runs/46906527598) 15.3, [46868022179](https://github.com/formbricks/formbricks/actions/runs/46868022179) 19.5, [46868019621](https://github.com/formbricks/formbricks/actions/runs/46868019621) 19.0, [46852655364](https://github.com/formbricks/formbricks/actions/runs/46852655364) 18.5, [46852651977](https://github.com/formbricks/formbricks/actions/runs/46852651977) 21.7 (sum, min).
- Runs passed over (suite not run or not successful): 0.

### strapi/strapi — tests.yml

- Job filter: `^\[(CE|EE)\] API Integration \(postgres, node: \d+, shard: \d/\d\)$`; event None, branch develop.
- Services: postgres:18. Concurrency evidence: tests/scripts/run-api-tests.js L103/L166-169 workers 1 -> --runInBand.
- Runs (2026-12-01 to 2026-12-03): [47157204473](https://github.com/strapi/strapi/actions/runs/47157204473) 212.7, [47082731323](https://github.com/strapi/strapi/actions/runs/47082731323) 192.2, [47076090080](https://github.com/strapi/strapi/actions/runs/47076090080) 199.5, [46932960207](https://github.com/strapi/strapi/actions/runs/46932960207) 179.4, [46871061403](https://github.com/strapi/strapi/actions/runs/46871061403) 192.1, [46863728015](https://github.com/strapi/strapi/actions/runs/46863728015) 192.9, [46852793315](https://github.com/strapi/strapi/actions/runs/46852793315) 196.9, [46844329391](https://github.com/strapi/strapi/actions/runs/46844329391) 201.3, [46836703250](https://github.com/strapi/strapi/actions/runs/46836703250) 200.5, [46766418903](https://github.com/strapi/strapi/actions/runs/46766418903) 202.2 (sum, min).
- Runs passed over (suite not run or not successful): 4.

## Paid offer (reader mode H, request 233)

- twentyhq/twenty: https://twenty.com status 200 match 'Pricing'; https://twenty.com/pricing status 200 match '$9'
- payloadcms/payload: https://payloadcms.com status 200 match 'Schedule a Demo'; https://payloadcms.com/pricing status 404 match None
- strapi/strapi: https://strapi.io status 200 match 'Pricing'; https://strapi.io/pricing status 200 match '$35'
- formbricks/formbricks: https://formbricks.com status 200 match 'Pricing'; https://formbricks.com/pricing status 200 match '€1'

## Verdicts under the T3 rules (unchanged; shard rule read narrowly)

| App | Real app | Company product (Organization + paid offer) | Serial today | Long (sum >= 10 min DECLARED) | Postgres | Runner | Verdict | Earlier screen (rule) |
|---|---|---|---|---|---|---|---|---|
| twentyhq/twenty | pass (entry + deploy) | pass: twenty.com/pricing 200, '$9' (results/233.jsonl) | pass: 24 shards, jest maxWorkers 1 per shard (nx may run 3 projects at once) | pass: 276.42 (PR runs), >= 30 | pass: postgres:18 | jest | QUALIFIES (Jest: after-the-live list) | dropped: our picker chose ci-example-app-hello-world.yaml (vitest default workers, C10); the DB suite runs only on pull_request, outside our push-first read |
| formbricks/formbricks | pass (entry + deploy) | pass: README 'Cloud Version'; formbricks.com/pricing 200 (results/233.jsonl) | pass: one job, vitest fileParallelism false | pass: 19.24 (merge_group runs) | pass: pgvector service | vitest | QUALIFIES (Vitest: counts toward the first 20) | dropped: picker chose a vitest job without the integration config (default workers, C10) |
| payloadcms/payload | FAIL: description/topics say 'framework' (real_app rule) | unknown: homepage 'Schedule a Demo', /pricing 404 (results/233.jsonl) | pass: 3 shards per leg, vitest fileParallelism false | pass: 214.6, >= 30 | pass: postgis-vector (docker compose) | vitest | FAIL: real_app (framework) | dropped: sharding read as parallel before W2-8 |
| strapi/strapi | FAIL: description/topics say 'framework' (real_app rule) | pass: strapi.io/pricing 200, '$35' (results/233.jsonl) | pass: 4-5 shards per node version, jest --runInBand | pass: 198.23, >= 30 | pass: postgres:18 | jest | FAIL: real_app (framework) | dropped: picker chose a vitest job (default workers, C10) |
| medusajs/medusa | - | - | FAIL: --maxWorkers=<cpu cores> per shard | 50.68 | pass | jest | FAIL: serial today | dropped: sharding (C10); still parallel per shard |
| calcom/cal.com | - | - | FAIL: vitest forks default; api-v2 jest maxWorkers 4 | 20.07 | pass | vitest + jest | FAIL: serial today | not in our pool (no search hit) |
| triggerdotdev/trigger.dev | - | - | FAIL: internal runs 12 serial vitest processes at once per job; webapp maxWorkers 50% | 42.12 (publish.yml, main) | pass (testcontainers) | vitest | FAIL: serial today | fail: no test job with a Postgres service (testcontainers not seen by rule 1/3) |
| n8n-io/n8n | - | - | FAIL: --maxWorkers=100% | 20.8 | pass (testcontainers) | vitest | FAIL: serial today | fail: no test job with a Postgres service (testcontainers not seen by rule 1/3) |
| lightdash/lightdash | - | - | FAIL: no regular CI Postgres test job (weekly LLM eval) | 22.52 | pgvector | vitest | FAIL: no DB test job in push/PR CI | dropped: picker chose schema-compatibility.yml (C10) |

Node-first amendment (coordinator 2026-12-03): Vitest/node:test rows count toward the first 20; Jest and Python rows go to the 'after the live' list.
