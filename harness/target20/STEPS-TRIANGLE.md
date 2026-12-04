# Per-step times for the six triangle apps (Target 20)

Order: new-brain `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261204-target20-steps.md` (from `main-eng-review-triangle-coverage-20261204.md` Amendment 1, A3). Source: reader mode S, request 239, `results/239.jsonl`; JSON beside this file. Every number is DECLARED: GitHub's own job and step timestamps (`completed_at - started_at`), whole seconds. One job per app; a sum over several jobs is never a speed reference.

## Probe

rekey run [42878086749](https://github.com/rekey-dev/rekey/actions/runs/42878086749), job "API tests (1/4)" ([job](https://github.com/rekey-dev/rekey/actions/runs/42878086749/job/130047059440)): 19 steps, every step has both timestamps: True; step sum 407 s vs job 412 s (1.2% gap, limit 5%): **per-step times available**.

## Job medians from the same runs

| App | Job | Runs | Median (s) | Order table (s) | Match | Steps sum within 5% of job, every run |
|---|---|---|---|---|---|---|
| rekey-dev/rekey | API tests (1/4) | 5 | 358.0 | 358.0 | yes | True |
| getyak/capir | Backend quality | 5 | 1030.0 | 1030.0 | yes | True |
| plur-ai/plur | test (22) | 5 | 1190.0 | 1190.0 | yes | True |
| gaiadabali/yourtal | Postgres-backed suites | 5 | 1047.0 | 1047.0 | yes | True |
| Unitae/unitae | Integration Tests | 5 | 1010.0 | 1010.0 | yes | True |
| formbricks/formbricks | Better Auth integration tests | 10 | 1154.5 | 1154.4 | yes | True |

## rekey-dev/rekey: API tests (1/4)

Runs: [42878086749](https://github.com/rekey-dev/rekey/actions/runs/42878086749), [40577462964](https://github.com/rekey-dev/rekey/actions/runs/40577462964), [40107986363](https://github.com/rekey-dev/rekey/actions/runs/40107986363), [40026671856](https://github.com/rekey-dev/rekey/actions/runs/40026671856), [39670797227](https://github.com/rekey-dev/rekey/actions/runs/39670797227)

| # | Step | 42878086749 | 40577462964 | 40107986363 | 40026671856 | 39670797227 |
|---|---|---|---|---|---|---|
| 1 | Set up job | 2 | 2 | 3 | 1 | 2 |
| 2 | Initialize containers | 12 | 13 | 16 | 13 | 15 |
| 3 | Run actions/checkout@v4 | 3 | 2 | 1 | 3 | 1 |
| 4 | Run pnpm/action-setup@v4 | 1 | 0 | 1 | 1 | 1 |
| 5 | Run actions/setup-node@v4 | 7 | 6 | 8 | 12 | 8 |
| 6 | Run pnpm install --frozen-lockfile | 4 | 3 | 3 | 3 | 4 |
| 7 | Run pnpm exec prisma generate --schema prisma/schema.prisma | 3 | 2 | 2 | 3 | 2 |
| 8 | Run ./.github/actions/turbo-cache | 1 | 1 | 2 | 2 | 2 |
| 9 | Build test dependencies | 11 | 8 | 9 | 11 | 1 |
| 10 | Create the test database | 1 | 0 | 0 | 0 | 0 |
| 11 | Turn off durability on the throwaway Postgres | 0 | 0 | 0 | 0 | 0 |
| 12 | Run API tests (shard 1/4) | 358 | 219 | 263 | 313 | 314 |
| 13 | Upload shard report | 3 | 1 | 3 | 2 | 2 |
| 22 | Post Run ./.github/actions/turbo-cache | 0 | 1 | 0 | 0 | 0 |
| 23 | Post Run actions/setup-node@v4 | 0 | 0 | 0 | 0 | 0 |
| 24 | Post Run pnpm/action-setup@v4 | 0 | 0 | 0 | 1 | 0 |
| 25 | Post Run actions/checkout@v4 | 1 | 1 | 0 | 0 | 1 |
| 26 | Stop containers | 0 | 1 | 1 | 0 | 0 |
| 27 | Complete job | 0 | 0 | 0 | 0 | 0 |
| | **job (matrix 1/4)** | **412** | **262** | **316** | **370** | **358** |
| | steps sum | 407 | 260 | 312 | 365 | 353 |

## getyak/capir: Backend quality

Runs: [46931213753](https://github.com/getyak/capir/actions/runs/46931213753), [46921489678](https://github.com/getyak/capir/actions/runs/46921489678), [46916308459](https://github.com/getyak/capir/actions/runs/46916308459), [46911742423](https://github.com/getyak/capir/actions/runs/46911742423), [42552010422](https://github.com/getyak/capir/actions/runs/42552010422)

| # | Step | 46931213753 | 46921489678 | 46916308459 | 46911742423 | 42552010422 |
|---|---|---|---|---|---|---|
| 1 | Set up job | 1 | 2 | 1 | 1 | 1 |
| 2 | Initialize containers | 14 | 13 | 15 | 13 | 10 |
| 3 | Check out repository | 5 | 3 | 3 | 4 | 4 |
| 4 | Set up pnpm | 5 | 5 | 5 | 5 | 5 |
| 5 | Set up Node.js | 1 | 6 | 9 | 8 | 9 |
| 6 | Install dependencies | 12 | 8 | 7 | 7 | 8 |
| 7 | Typecheck, test, and build | 140 | 157 | 122 | 131 | 172 |
| 8 | Verify local research configuration and recovery | 25 | 28 | 23 | 24 | 32 |
| 9 | Verify AI entry and isolated default fixture | 4 | 4 | 4 | 6 | 5 |
| 10 | Verify Lab regression consumer boundaries | 1 | 1 | 2 | 1 | 1 |
| 11 | Verify screenshot and Session authority with PostgreSQL | 396 | 422 | 411 | 384 | 444 |
| 12 | Verify Chat media upload and deletion completion with PostgreSQL | 5 | 6 | 6 | 5 | 7 |
| 13 | Verify Memory proposal HTTP commit ordering with PostgreSQL | 6 | 7 | 6 | 6 | 7 |
| 14 | Verify account authority and isolated workspace cleanup | 40 | 48 | 43 | 42 | 48 |
| 15 | Verify persistent first-party sessions with PostgreSQL | 30 | 35 | 31 | 30 | 35 |
| 16 | Verify capir authorization and test provisioning with PostgreSQL | 81 | 99 | 85 | 84 | 99 |
| 17 | Verify message-scoped Memory draft targets with PostgreSQL | 7 | 7 | 8 | 7 | 7 |
| 18 | Verify Memory source clocks with PostgreSQL | 10 | 10 | 10 | 10 | 11 |
| 19 | Verify final Memory content reads with PostgreSQL | 154 | 181 | 161 | 157 | 181 |
| 20 | Verify canonical Memory literal writers with PostgreSQL | 30 | 38 | 32 | 31 | 37 |
| 21 | Verify exact Memory literal SQL with a populated isolated upgrade | 4 | 5 | 4 | 4 | 5 |
| 22 | Exercise saved regression lifecycle with a synthetic provider | 10 | 13 | 11 | 11 | 13 |
| 23 | Verify feedback and observation deletion across database connections | 17 | 17 | 20 | 18 | 21 |
| 24 | Verify Lab workspace feedback cleanup | 5 | 6 | 4 | 4 | 6 |
| 25 | Preserve Lab regression fixture metadata | 1 | 1 | 2 | 2 | 0 |
| 26 | Consume the selected Lab regression | 0 | 0 | 0 | 0 | 0 |
| 27 | Preserve selected Lab regression consumption metadata | 0 | 0 | 0 | 0 | 0 |
| 51 | Post Set up Node.js | 4 | 0 | 0 | 0 | 1 |
| 52 | Post Set up pnpm | 0 | 0 | 0 | 0 | 0 |
| 53 | Post Check out repository | 0 | 1 | 0 | 0 | 0 |
| 54 | Stop containers | 1 | 0 | 1 | 1 | 0 |
| 55 | Complete job | 0 | 0 | 0 | 0 | 0 |
| | **job (matrix None)** | **1013** | **1126** | **1030** | **1001** | **1172** |
| | steps sum | 1009 | 1123 | 1026 | 996 | 1169 |

## plur-ai/plur: test (22)

Runs: [46721459172](https://github.com/plur-ai/plur/actions/runs/46721459172), [46691057170](https://github.com/plur-ai/plur/actions/runs/46691057170), [46678715571](https://github.com/plur-ai/plur/actions/runs/46678715571), [46474715700](https://github.com/plur-ai/plur/actions/runs/46474715700), [46459728006](https://github.com/plur-ai/plur/actions/runs/46459728006)

| # | Step | 46721459172 | 46691057170 | 46678715571 | 46474715700 | 46459728006 |
|---|---|---|---|---|---|---|
| 1 | Set up job | 1 | 1 | 1 | 2 | 2 |
| 2 | Initialize containers | 13 | 15 | 13 | 12 | 15 |
| 3 | Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262 | 5 | 5 | 6 | 7 | 6 |
| 4 | Run pnpm/action-setup@b906affcce14559ad1aafd4ab0e942779e9f58b1 | 1 | 1 | 1 | 1 | 2 |
| 5 | Run actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 | 5 | 1 | 7 | 6 | 1 |
| 6 | Run pnpm install --frozen-lockfile | 5 | 8 | 3 | 4 | 10 |
| 7 | Install Codex for real registration tests | 3 | 5 | 7 | 6 | 6 |
| 8 | Run git config --global user.email "ci@plur.ai" | 0 | 0 | 0 | 0 | 0 |
| 9 | Run git config --global user.name "PLUR CI" | 0 | 0 | 0 | 0 | 0 |
| 10 | Run pnpm build | 19 | 20 | 29 | 30 | 26 |
| 11 | Type-check core (module-cycle gate) | 5 | 4 | 7 | 7 | 6 |
| 12 | Conformance vectors — no pack vector or index entry was edited by hand | 0 | 0 | 0 | 0 | 0 |
| 13 | Conformance vectors — no capsule fixture or capsules.json entry was edited by hand | 0 | 0 | 0 | 0 | 1 |
| 14 | Conformance vectors — verify from outside the reference, declarations included | 0 | 0 | 0 | 0 | 0 |
| 15 | Type-check test suites | 13 | 15 | 22 | 22 | 19 |
| 16 | Guarantee inventory — checker self-test | 3 | 4 | 5 | 5 | 4 |
| 17 | Guarantee inventory — every stated rule is accounted for | 1 | 1 | 2 | 2 | 2 |
| 18 | KNOWN_ISSUES Stage 3b v2 tracking sentinel | 0 | 0 | 0 | 0 | 0 |
| 19 | Check spec schemas are in sync with Zod | 1 | 1 | 1 | 1 | 1 |
| 20 | Assert better-sqlite3 built — the gated suites must run, not skip | 0 | 0 | 0 | 0 | 0 |
| 21 | Install the outside provenance implementations | 1 | 1 | 1 | 2 | 3 |
| 22 | Assert the outside implementations are importable — the conformance suite must run, not skip | 0 | 0 | 1 | 1 | 0 |
| 23 | Run pnpm test | 810 | 899 | 1250 | 1232 | 1075 |
| 24 | Run examples | 3 | 3 | 4 | 4 | 4 |
| 45 | Post Run actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 | 0 | 3 | 0 | 1 | 4 |
| 46 | Post Run pnpm/action-setup@b906affcce14559ad1aafd4ab0e942779e9f58b1 | 0 | 0 | 1 | 0 | 0 |
| 47 | Post Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262 | 1 | 0 | 0 | 0 | 0 |
| 48 | Stop containers | 0 | 1 | 0 | 0 | 0 |
| 49 | Complete job | 0 | 0 | 0 | 0 | 0 |
| | **job (matrix 22)** | **894** | **991** | **1367** | **1348** | **1190** |
| | steps sum | 890 | 988 | 1361 | 1345 | 1187 |

## gaiadabali/yourtal: Postgres-backed suites

Runs: [47068521534](https://github.com/gaiadabali/yourtal/actions/runs/47068521534), [45994810595](https://github.com/gaiadabali/yourtal/actions/runs/45994810595), [45975991969](https://github.com/gaiadabali/yourtal/actions/runs/45975991969), [45971629685](https://github.com/gaiadabali/yourtal/actions/runs/45971629685), [45970087146](https://github.com/gaiadabali/yourtal/actions/runs/45970087146)

| # | Step | 47068521534 | 45994810595 | 45975991969 | 45971629685 | 45970087146 |
|---|---|---|---|---|---|---|
| 1 | Set up job | 2 | 1 | 2 | 2 | 2 |
| 2 | Initialize containers | 10 | 12 | 11 | 13 | 14 |
| 3 | Checkout | 2 | 2 | 2 | 6 | 2 |
| 4 | Install ffmpeg (F50/F62) | 19 | 16 | 18 | 26 | 28 |
| 5 | Start RustFS | 5 | 8 | 6 | 6 | 6 |
| 6 | Grant public read on RustFS's HLS/poster/teaser/caption prefixes | 0 | 0 | 0 | 5 | 5 |
| 7 | Start Valkey (compose declares it; the workflow did not) | 1 | 1 | 2 | 1 | 2 |
| 8 | Start Cerbos (it needs the repo, so it cannot be a service) | 1 | 2 | 2 | 1 | 3 |
| 9 | Wait for Cerbos, and assert it loaded actual policies | 2 | 2 | 3 | 2 | 3 |
| 10 | Set up pnpm | 3 | 3 | 3 | 10 | 3 |
| 11 | Set up Node.js | 6 | 5 | 7 | 10 | 7 |
| 12 | Set up Go | 2 | 2 | 3 | 3 | 3 |
| 13 | Install dependencies | 5 | 6 | 5 | 6 | 7 |
| 14 | Bootstrap schemas and roles | 0 | 0 | 0 | 1 | 0 |
| 15 | Apply migrations | 8 | 12 | 9 | 14 | 13 |
| 16 | Seed | 2 | 1 | 2 | 2 | 1 |
| 17 | packages/db | 151 | 110 | 151 | 125 | 132 |
| 18 | packages/idempotency | 8 | 6 | 8 | 9 | 8 |
| 19 | packages/paysim (Postgres store) | 8 | 7 | 8 | 7 | 9 |
| 20 | apps/api (live PDP boot check) | 434 | 313 | 434 | 341 | 391 |
| 21 | Assert apps/api reported nothing skipped | 0 | 0 | 0 | 0 | 0 |
| 22 | Go ledger | 36 | 30 | 31 | 33 | 45 |
| 23 | Go voucher | 24 | 15 | 17 | 15 | 25 |
| 24 | Build ledger binary (F43) | 1 | 2 | 2 | 2 | 1 |
| 25 | Build voucher binary (F43) | 1 | 0 | 0 | 0 | 1 |
| 26 | Generate voucher signing keys (F43) | 0 | 0 | 0 | 0 | 0 |
| 27 | Start live ledger + voucher (F43) | 1 | 2 | 1 | 1 | 1 |
| 28 | Offline voucher e2e against a live ledger + voucher (6.9, F43) | 57 | 55 | 64 | 57 | 59 |
| 29 | Ledger contract spec against the live Go ledger (1.28.d) | 12 | 9 | 11 | 9 | 12 |
| 30 | Every remaining suite | 312 | 228 | 316 | 249 | 258 |
| 31 | Assert the sweep reported nothing skipped | 0 | 0 | 0 | 0 | 0 |
| 58 | Post Set up Go | 0 | 1 | 0 | 0 | 0 |
| 59 | Post Set up Node.js | 0 | 0 | 1 | 0 | 1 |
| 60 | Post Set up pnpm | 0 | 0 | 0 | 0 | 0 |
| 61 | Post Checkout | 0 | 0 | 0 | 1 | 0 |
| 62 | Stop containers | 1 | 0 | 0 | 0 | 0 |
| 63 | Complete job | 0 | 0 | 0 | 0 | 0 |
| | **job (matrix None)** | **1117** | **855** | **1125** | **959** | **1047** |
| | steps sum | 1114 | 851 | 1119 | 957 | 1042 |

## Unitae/unitae: Integration Tests

Runs: [47015734821](https://github.com/Unitae/unitae/actions/runs/47015734821), [47015703856](https://github.com/Unitae/unitae/actions/runs/47015703856), [47015674255](https://github.com/Unitae/unitae/actions/runs/47015674255), [47013560964](https://github.com/Unitae/unitae/actions/runs/47013560964), [47013416591](https://github.com/Unitae/unitae/actions/runs/47013416591)

| # | Step | 47015734821 | 47015703856 | 47015674255 | 47013560964 | 47013416591 |
|---|---|---|---|---|---|---|
| 1 | Set up job | 1 | 2 | 1 | 1 | 1 |
| 2 | Initialize containers | 22 | 20 | 22 | 23 | 22 |
| 3 | Checkout repository | 2 | 2 | 2 | 2 | 2 |
| 4 | Setup pnpm | 7 | 5 | 6 | 2 | 7 |
| 5 | Setup Node.js | 10 | 8 | 9 | 6 | 9 |
| 6 | Install dependencies | 4 | 5 | 3 | 3 | 5 |
| 7 | Generate Prisma client and i18n messages | 13 | 12 | 8 | 8 | 13 |
| 8 | Create non-superuser app role for RLS | 0 | 1 | 1 | 0 | 0 |
| 9 | Apply database migrations | 4 | 3 | 2 | 3 | 3 |
| 10 | Seed database | 6 | 7 | 4 | 4 | 7 |
| 11 | Run integration tests | 966 | 945 | 601 | 557 | 939 |
| 19 | Post Setup Node.js | 0 | 0 | 0 | 0 | 0 |
| 20 | Post Setup pnpm | 0 | 1 | 0 | 1 | 0 |
| 21 | Post Checkout repository | 0 | 0 | 0 | 0 | 0 |
| 22 | Stop containers | 1 | 1 | 0 | 0 | 1 |
| 23 | Complete job | 0 | 0 | 0 | 0 | 0 |
| | **job (matrix None)** | **1040** | **1016** | **663** | **613** | **1010** |
| | steps sum | 1036 | 1012 | 659 | 610 | 1009 |

## formbricks/formbricks: Better Auth integration tests

Runs: [47131129517](https://github.com/formbricks/formbricks/actions/runs/47131129517), [47121098516](https://github.com/formbricks/formbricks/actions/runs/47121098516), [47072797965](https://github.com/formbricks/formbricks/actions/runs/47072797965), [47068360367](https://github.com/formbricks/formbricks/actions/runs/47068360367), [46958986447](https://github.com/formbricks/formbricks/actions/runs/46958986447), [46906527598](https://github.com/formbricks/formbricks/actions/runs/46906527598), [46868022179](https://github.com/formbricks/formbricks/actions/runs/46868022179), [46868019621](https://github.com/formbricks/formbricks/actions/runs/46868019621), [46852655364](https://github.com/formbricks/formbricks/actions/runs/46852655364), [46852651977](https://github.com/formbricks/formbricks/actions/runs/46852651977)

| # | Step | 47131129517 | 47121098516 | 47072797965 | 47068360367 | 46958986447 | 46906527598 | 46868022179 | 46868019621 | 46852655364 | 46852651977 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Set up job | 1 | 2 | 2 | 1 | 1 | 2 | 1 | 2 | 2 | 2 |
| 2 | Initialize containers | 22 | 22 | 26 | 25 | 27 | 25 | 20 | 26 | 27 | 23 |
| 3 | Pre Harden the runner (Audit all outbound calls) | 5 | 5 | 4 | 4 | 5 | 5 | 5 | 5 | 5 | 5 |
| 4 | Harden the runner (Audit all outbound calls) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 5 | Run actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 | 4 | 4 | 4 | 4 | 8 | 9 | 3 | 4 | 5 | 5 |
| 6 | Restore test services after runner hardening | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 7 | Run ./.github/actions/dangerous-git-checkout | 2 | 1 | 1 | 2 | 2 | 1 | 2 | 1 | 1 | 1 |
| 8 | Detect Better Auth integration harness | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 9 | Install pnpm | 4 | 5 | 3 | 3 | 4 | 8 | 4 | 4 | 4 | 5 |
| 10 | Setup Node.js (version from .nvmrc) | 15 | 1 | 1 | 11 | 5 | 15 | 7 | 12 | 14 | 13 |
| 11 | Install dependencies | 21 | 31 | 67 | 17 | 96 | 15 | 20 | 23 | 27 | 22 |
| 12 | Create .env | 1 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 1 | 0 |
| 13 | Point .env at the CI services + test database | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| 14 | Start AuthZed CI fixture | 6 | 9 | 8 | 12 | 8 | 11 | 9 | 12 | 13 | 9 |
| 15 | Build workspace package dependencies | 54 | 57 | 33 | 36 | 45 | 37 | 52 | 50 | 45 | 58 |
| 16 | Verify online migration recovery against PostgreSQL | 8 | 8 | 7 | 7 | 8 | 7 | 8 | 8 | 7 | 8 |
| 17 | Verify online queue handoff against Redis | 3 | 3 | 1 | 2 | 2 | 2 | 3 | 2 | 3 | 3 |
| 18 | Create the test database | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| 19 | Apply schema + data migrations to the test database | 4 | 4 | 3 | 3 | 4 | 2 | 3 | 4 | 4 | 4 |
| 20 | Shape the schema for Better Auth (emailVerified boolean, Account.type nullable) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 21 | Run Better Auth integration tests | 1130 | 1138 | 689 | 758 | 993 | 769 | 1028 | 979 | 947 | 1138 |
| 22 | Output AuthZed logs | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 39 | Post Setup Node.js (version from .nvmrc) | 1 | 9 | 5 | 0 | 7 | 0 | 1 | 0 | 0 | 0 |
| 40 | Post Install pnpm | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 41 | Post Run ./.github/actions/dangerous-git-checkout | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 0 |
| 42 | Post Run actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 1 |
| 43 | Post Harden the runner (Audit all outbound calls) | 2 | 1 | 1 | 1 | 2 | 1 | 2 | 1 | 1 | 1 |
| 44 | Stop containers | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 1 | 1 | 0 |
| 45 | Complete job | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| | **job (matrix None)** | **1286** | **1305** | **860** | **889** | **1234** | **919** | **1171** | **1138** | **1112** | **1302** |
| | steps sum | 1283 | 1302 | 856 | 888 | 1219 | 912 | 1168 | 1136 | 1108 | 1298 |
