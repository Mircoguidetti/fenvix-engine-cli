DONE: step 1 prototype (backenly 91.59 s removed, rekey 10.77 s, restores equal); F-9 0 s (telemetry); F-10 imports profiled; F-13 on rekey: (a) one batch per file removes 25.91 s of per-file setup with 0 test differences, (b) a V8 compile cache adds 19.92 s; fixtures pass for both

# Block F, step 1 prototype (card F-1 to F-5, amendments 1-3)

Card: `new-brain` main `gstack/projects/Mircoguidetti-new-brain/main-eng-review-block-f-card-20261205.md`, with
amendment 1 (c25d922, F-1a..F-1g), amendment 2 (a03456f, F-1f applied, F-1h, F-2b) and amendment 3 (82594ec,
F-1i, corrected F-1h list, GitHub constants). Harness: `harness/light_f/` on `claude/block-f` (Python driver
`fcopy.py` = a measurement, reusing light-measure's `measure.py`; one Node hook `trace_hook.cjs`, loaded only on the
traced build; `vendor/` = `pgcopy.sh`, `svcfp.py`, `fp2.sh` unchanged from `claude/m0-lanes` 1a15250). Nothing here
is product code; the build (step 3) is Rust.

**Machine for every MEASURED number:** Intel(R) Xeon(R) Processor, 4 vCPU, 16473424 kB, host `vm`, boot
`f4e2e597-5ef5-49bc-9bb3-7362f3a6c0e6`. Harness commits: build/check 6162fa2b (amendment 3 code; the run files
record the HEAD at their start), timed runs 0ab4f572 / 5cda8f75 (same driver code), fixtures b45f3b9c, F-3 5afd566d.
Apps at light-measure's shas: backenly `6dd8ac864657` (Node v20.20.2, npm 10.8.2), rekey `7e6f856148c5` (Node
v24.23.0, pnpm 9.12.0). Light-measure's reference medians are MEASURED on the same machine type, another boot
(`7b29fc4f`), so the table gives both "vs light-measure" and "vs this boot's own fresh install".

## 1. The two numbers per app (F-5)

| app | seconds removed at job start (median of 3, vs light-measure) | vs this boot's fresh install | restored copy equal to a fresh install |
|---|---|---|---|
| backenly | **91.59 s** (install 101.01 -> 9.43; database load: full load, 0 by design) | 58.71 s (68.13 -> 9.43) | **yes** (0 paths vs its source; vs fresh #2 and #3 only the 2 HOME noise files, F-1i) |
| rekey | **10.77 s** (install 12.82 -> 2.06, 10.76; database load 0.25 -> 0.25, 0.01) | 10.55 s (12.61 -> 2.06) | **yes** (same rule); database copy F-2b pass |

## 2. The timed runs (job with the copies, 3 runs each, MEASURED)

Per run: clean checkout, key lookup, restore (or full install), database from its copy (or fresh services plus the
setup steps), the prepare steps that are not database setup, then light-measure's pinned serial test command.

| phase (s) | light-measure median | run 1 | run 2 | run 3 | median | removed vs light-measure |
|---|---|---|---|---|---|---|
| **backenly** install (key + restore) | 101.01 | 0.25 + 16.01 | 0.27 + 2.20 | 0.25 + 9.17 | **9.43** | **91.59** |
| backenly database load (`prisma db push`, full load) | 2.83 | 1.97 | 1.97 | 1.77 | 1.97 | 0.86 (not the copy: boot difference) |
| backenly prepare, other steps (not touched) | 8.26 | 5.41 | 5.41 | 5.41 | 5.41 | 2.85 (not the copy: boot difference, apt/docker steps already cached) |
| backenly test command wall | 1680.21 | 1275.35 | 1284.35 | 1257.76 | | |
| **rekey** install (key + restore) | 12.82 | 0.17 + 1.39 | 0.17 + 5.29 | 0.15 + 1.91 | **2.06** | **10.76** |
| rekey database load (key + `cp -a` of the copy) | 0.25 | 0.09 + 0.82 | 0.08 + 0.10 | 0.08 + 0.17 | 0.25 | 0.01 |
| rekey prepare, other steps (not touched) | 18.18 | 14.65 | 13.87 | 13.10 | 13.87 | 4.31 (not the copy: boot difference) |
| rekey test command wall | 1931.93 | 1420.74 | 1411.65 | 1375.77 | | |

- Restore time varies with the page cache (backenly 2.20-16.01 s, rekey 1.39-5.29 s; `tar -x` of 1.38 GB / 1.20 GB).
- Postgres service start on the copy (not in light-measure's phases): rekey 1.76-1.93 s; fresh with init 2.45 s
  (first check). backenly starts fresh every run: 2.62-2.66 s.
- **Every test's result vs light-measure's serial runs** (majority of its 3): backenly runs 1 and 3: 0 differ
  (4114 passed / 94 failed / 3 skipped / 1 error); run 2: 11 differ, all 11 in `rate-limit` shared-store suites that
  also changed outcome between light-measure's own 3 serial runs (flaky there too). rekey: 0 differ in all 3 runs
  (4003 / 2 / 3); one test name carries today's date (`?range=custom&from=2026-12-05...`), so it is a different id
  on another day, same outcome.
- The test walls are far below light-measure's on this boot (another boot); no claim on them.

## 3. F-1, the install copy (final, after amendments 1-3)

- **What the copy is.** Every path the untraced fresh install #1 created or changed under the repo (with
  `.git/hooks`), the npm prefix, and its writes under HOME (`~/.cache/prisma` engines, `~/.cache/checkpoint-nodejs`,
  `~/.cache/prisma-nodejs`, `~/.config/prisma-nodejs`; F-1c), as `tar` (numeric owners, modes, symlinks), restored
  at the same absolute paths (F-1a: they are in the key). Every job starts cold (empty npm/pnpm caches, those HOME
  roots removed; F-1d) and the restore replaces the install (F-1e). backenly 1,375,539,200 B / 105,004 paths (14
  under HOME); rekey 1,197,219,840 B / 60,440 paths (18 under HOME).
- **Key.** sha256 over: install commands; Node, npm (pnpm) versions; OS, arch, libc; absolute paths; the state of
  every path the install read (traced with strace + the Node hook, plus lockfile, every `package.json`, rc files,
  patches): content, symlink target, listing or existence, or absent (backenly 44 paths incl. `prisma/schema.prisma`,
  rekey 133); every env value a Node process of the install read (npm, pnpm and Prisma enumerate the whole
  environment: backenly 307 names, rekey 611) except the F-1h per-run variables once proved; the GitHub constants
  (`GITHUB_ACTIONS=true`, `CI=true`, `RUNNER_OS=Linux`, `RUNNER_ARCH=X64`) set in every install's env and kept by
  value; the pinned download URLs. Key computation at job start: 0.15-0.27 s.
- **Check (three fresh installs per key build).** #1 untraced (the copy's source), #2 with every listed per-run
  variable changed (20 names), #3 with the unchanged environment.

| | backenly | rekey |
|---|---|---|
| fresh installs #1, #2, #3 (s) | 70.50, 65.76, 68.44 | 12.02, 13.20, 12.24 |
| restored vs its source #1 | 0 paths | 0 paths |
| #1 vs #3 (noise, F-1i) | 2 paths, both HOME: `~/.cache/checkpoint-nodejs/signature` (random UUID), `~/.cache/prisma-nodejs/last-generate` (epoch ms) | the same 2 |
| #1 vs #2 (listed vars changed) | the same 2 paths, within the noise | the same 2 |
| inside the tree | 0 paths | 0 paths once `.modules.yaml`'s `prunedAt` / `storeDir` lines are left out (F-1f) |
| F-1h proof | passed | passed |
| key on two jobs whose listed vars differ | equal (`26e3e158...`), both hit | equal (`2b30a4ff...`), both hit |
| writes outside what the copy restores | none | none |
| **verdict** | **copy** | **copy** |

- **Network (F-1g).** Prisma's engines download from `binaries.prisma.sh/all_commits/<commit>/...` (6 URLs per app).
  Pinned: the commit is the lockfile's `@prisma/engines-version` (backenly `package-lock.json`:4221-4224 =
  `605197351a3c...`; rekey `pnpm-lock.yaml`:1797 = `9b628578b3b7...`), `@prisma/fetch-engine` rejects a sha256
  mismatch (rekey 6.10.1 `chunk-H5RYYN3Z.js`:11451-11456, READ), and the files are in the traced write set and in
  the copy (`~/.cache/prisma`, `node_modules/@prisma/engines`). The URLs are in the key. Prisma's telemetry GET to
  `checkpoint.prisma.io` writes only `~/.cache/checkpoint-nodejs` (in the copy; the F-1i noise above).
- **Finding: a traced (slower) install is not a fresh install on rekey.** Under strace, and with only the Node hook
  (1 run each), `@prisma/client`'s postinstall did not find the Prisma CLI (`localPath: null`) and left the stub
  client (18 paths); 3 of 3 plain installs generated it. The copy is always taken from an untraced install.
- **Finding (before amendment 3):** with `GITHUB_ACTIONS` changed from unset to set, the generated Prisma client
  embeds `"ciName": "GitHub Actions"` (`index.js`, `edge.js`); amendment 3 makes it a constant kept by value.

## 4. F-2, the database copy (final, after F-2b)

| | backenly | rekey |
|---|---|---|
| setup steps | `npx prisma db push --accept-data-loss --skip-generate` | `psql ... CREATE DATABASE rekey_test`; `psql ... ALTER SYSTEM SET fsync / synchronous_commit / full_page_writes = off; SELECT pg_reload_conf()` |
| traced repo reads | `package.json`, `prisma/schema.prisma` (+ absent `.env`, `prisma/.env`, ...) | none |
| network | yes: 1 telemetry GET to `checkpoint.prisma.io` | none |
| verdict | **full load** (every run: 1.77-1.97 s) | **copy** |
| copy vs its source load (svcfp items) | n/a | 0 items |
| copy vs a second fresh load | n/a | `pg_authid` only (SCRAM salt chosen at initdb); two fresh loads differ in exactly that item: F-2b pass |
| key | (none: full load) | commands, image digest `postgres@sha256:f2f98726...`, 62 available extensions, service env, `psql --version` (no Node, so no install key) |
| restore + start | n/a | `cp -a` 0.10-0.82 s, start 1.76-1.93 s |

rekey's migrations are not in the setup steps: they run in the runner's `globalSetup` (`apps/api/test/global-setup.ts`,
`prisma migrate deploy`) at every job, on the restored copy (the timed runs show it migrates and passes). The
globalSetup is not touched.

## 5. Must-fail fixtures (MEASURED, harness b45f3b9c)

Each fixture changes exactly one byte (lockfile: the final newline becomes a space; schema / migration: one letter
of the first comment line changes case) or the Node version; then lookup, then the path taken.

| app | fixture | install key | install path | database |
|---|---|---|---|---|
| backenly | `package-lock.json` 1 byte | new | full install 73.61 s | full load (always) |
| backenly | `prisma/schema.prisma` 1 byte (read by the install's `prisma generate` and by `db push`) | new | full install 69.03 s | full load |
| backenly | Node v20.20.1 (patch) | new | full install 68.98 s | full load |
| rekey | `pnpm-lock.yaml` 1 byte | new | full install 10.82 s | copy (key unchanged: the psql steps read no lockfile) |
| rekey | `prisma/migrations/0_init/migration.sql` 1 byte | **unchanged** | **copy** | **copy (key unchanged)** |
| rekey | Node v24.22.3 (no other 24.23.x exists; differs in minor and patch) | new | full install 12.93 s | copy (key unchanged) |

- **rekey's migration fixture does not give a new key.** By the traced read sets, neither the install nor the
  database setup steps read any migration file; the copies hold no migration state (the database copy is an empty
  `rekey_test` plus three settings). The migrations run in the runner's globalSetup at every job, after the
  restore, so the changed migration is applied in that job. No copy holds a stale migration. The fixture's
  expectation ("a new key and a full install or load") does not hold on rekey; for the coordinator.
- rekey's database key does not change with the lockfile or Node: its setup steps run `psql` only (in the key by
  version) and read no repository file.

## 6. F-3: rekey's per-file setup, broken down (measure only; nothing built)

One full rekey run (`fcopy.py f3 rekey-dev__rekey 1`; light-measure's pinned serial command with
`vitest_config_f3.mjs`, which only timestamps vite-node's module serving and transforms in the main process).
MEASURED, harness 5afd566d; 444 files, 4003 passed / 2 failed / 3 skipped; test wall 1435.89 s.

| part of phase 4 (sum over 444 files) | s | median file (ms) |
|---|---|---|
| phase 4 (environmentLoad + prepareDuration + setupDuration + collectDuration) | **134.46** | 293.5 |
| environment creation (`environmentLoad`) | 0.00 | 0.0 |
| worker prepare (`prepareDuration`) | 0.06 (first file only) | 0.0 |
| transform (main-process `_transformRequest`, cache misses, in the file's setup window) | **5.96** | 6.5 |
| imports (`setupDuration` + `collectDuration` - transform) | **128.45** | 286.2 |
| of which the setup file `test/setup.ts` (`setupDuration`) | 19.82 | |
| of which the test file and its imports (`collectDuration`) | 114.59 | |
| main process serving module requests, cached or not (inside imports) | 8.99 | 13.5 |

- Modules per file: median 592 served to the worker, 1 transformed; 233,324 module requests and 1,041 transforms
  in the run (6.82 s summed, 6.32 s union). With `isolate`, every file re-imports and re-evaluates ~590 modules whose
  transform is already cached in the main process.
- So rekey's per-file setup is almost all **imports** (module evaluation in the fresh per-file context plus rpc;
  the main process's serving is 9 s of it), not transform (6 s) and not environment creation (0 s).
- **Not the same total as light-measure:** light-measure's phase 4 is 229.05 s (median of 3, boot 7b29fc4f, test wall
  1931.93 s); this run gives 134.46 s with a test wall of 1435.89 s, the same machine type on another boot. One
  run, not a median: the split is the result, the absolute seconds are this boot's.

## 9. F-9 (amendment 4): speed step 2, the prepare steps that read only repository files (MEASURED)

Every non-database prepare step was traced like the install (`fprep.py trace`, on a restored install copy; harness
2f58ce34), and judged by F-9: a step that reaches the network or writes outside what the copy restores stays a
full run.

| app | step | traced wall (s) | network | other | eligible |
|---|---|---|---|---|---|
| backenly | `npx prisma generate` | 4.88 | 1 GET `checkpoint.prisma.io` (Prisma telemetry) | writes repo tree + HOME | **no** |
| backenly | pgvector (`sudo apt-get ...`) | 5.93 | 34 outbound connects (apt mirrors) | apt, dpkg, sudo; writes `/etc`, `/usr` | no |
| backenly | PostgREST (`docker pull` / `docker cp`) | 0.92 | none (image cached) | docker daemon; writes runner temp | no |
| rekey | `pnpm exec prisma generate --schema prisma/schema.prisma` | 2.87 | 1 GET `checkpoint.prisma.io` | writes repo tree + HOME | **no** |
| rekey | `pnpm exec turbo run build --filter="./packages/*"` | 11.60 | 2 outbound connects: turbo telemetry (they vanish with `TURBO_TELEMETRY_DISABLED=1`, MEASURED; `turbo telemetry status`: Enabled) | writes repo tree (400 paths) | **no** |
| rekey | `pnpm run test:prepare` (shared-types build + `prisma generate`) | 7.14 | 1 GET `checkpoint.prisma.io` | writes repo tree + HOME | **no** |

**Result per app (the F-9 returns):**

| app | seconds removed (median of 3) | restored outputs equal a fresh run | must-fail fixture |
|---|---|---|---|
| backenly | **0 s**: no eligible step (no timed runs needed: the job is the step-1 job of section 2) | n/a (no copy) | n/a (no prepare copy, so no key) |
| rekey | **0 s**: no eligible step | n/a | n/a |

Information only, NOT a verdict (`FX_WHATIF=telemetry`: the telemetry-only steps treated as eligible, to show what
the coordinator would get if those calls were allowed; 3 fresh runs each, same check as F-1/F-1f/F-1i):
- backenly `prisma generate`: the copy would be **equal** (restored = source, 0 paths; #1 vs #2 and #1 vs #3 only the
  two Prisma HOME noise files; F-1h proof passed). It would remove 2.78-2.88 s per job (fresh step time; the
  combined copy is the same 1,375,539,200 B as the install copy: `prisma generate` rewrites the client the install's
  postinstall already wrote).
- rekey's three steps: the copy would **not be equal**: two fresh runs differ in 14 files inside the tree,
  `.turbo/cache/<hash>-meta.json` and `-manifest.json` for the 7 package builds (turbo's local cache metadata), plus
  the two Prisma HOME files. Under F-1i a difference inside the tree needs a named line, so it would be full run
  unless the coordinator names those files. Fresh time of the three steps 13.35-14.65 s; the combined restore
  3.52 s (install + outputs).
- Also seen: turbo keeps its telemetry state in `~/.config/turborepo/telemetry.json` (random `telemetry_id`,
  `telemetry_salt`); it was created on this machine before this harness cleared HOME state, so a cold runner would
  write it on every job.

## 10. F-10 (amendment 4): rekey's imports, per module (measure only; nothing built)

One full rekey run with the job's copies (`fcopy.py f10 rekey-dev__rekey 1`; started at HEAD eff1c49e, hook code as
committed in 2f58ce34; MEASURED, boot f4e2e597): light-measure's pinned serial command with
`vitest_config_f3.mjs` (main-process serving and transforms) and `vn_worker_hook.mjs` loaded with `--import` in the
worker (per module: `eval` = the module's own top-level code, exclusive of nested module requests; `rpc` = the
worker's `fetchModule` round trip, which contains the main process's `serving`; `ext` = Node's own import of an
externalized dependency). 4003 passed / 2 failed / 3 skipped, test wall 1471.41 s. The hooks add time: imports
151.62 s here against 134.46 s in the F-3 run.

Whole run (443 files after the first): imports 151.62 s = eval 69.08 s + rpc 71.68 s (of which main-process
serving 9.91 s, so ~61.8 s is the round trip itself) + ext 1.35 s + ~9.5 s not attributed (resolve calls, context
set-up, hook cost); transforms in the setup windows 5.79 s.

| file (chosen on this run's imports) | role | imports (ms) | modules | eval | rpc | serving | ext | transform in window |
|---|---|---|---|---|---|---|---|---|
| `test/trial-eligibility.test.ts` | median | 331.2 | 591 | 157.6 | 147.0 | 15.8 | 2.2 | 6.1 |
| `test/device-sessions.test.ts` | median | 331.7 | 593 | 177.1 | 130.0 | 19.5 | 2.1 | 10.6 |
| `test/billing-config-unavailable-currency.test.ts` | median | 331.8 | 593 | 177.1 | 126.6 | 17.0 | 2.1 | 5.1 |
| `test/custom-email-templates.test.ts` | slowest | 3309.7 | 591 | 465.8 | 2531.6 | 2044.2 | 264.3 | 1998.4 |

- **At the median the time is flat:** ~590 modules, ~0.27 ms eval and ~0.23 ms rpc each; the top 20 modules hold
  69-98 ms of the ~330 ms. The largest single items: `apps/api/src/lib/openapi.ts` eval 33.7 ms (in one file),
  `stripe.routes.ts` eval 15.8 ms, the test file's own rpc 5.8-11.5 ms (mostly serving: its transform), `setup.ts`
  rpc 9.5 ms, `shared-types/dist/index.js` eval ~5.1 ms, `app.ts` eval ~3.5-4.2 ms.
- **The slowest file is a cold file**, not a heavy one: its setup window holds 2.0 s of transforms (new modules
  reached for the first time), 2.04 s of serving, and the first native import of dependencies
  (`@simplewebauthn/server` 128 ms, `bullmq` 51 ms, `fastify` 29 ms); its evaluation is 466 ms.
- **Top 20 modules over the whole run** (summed over files): `packages/shared-types/dist/index.js` 3.37 s eval +
  0.59 s rpc (443 files), `tenant-applications.routes.ts` 1.52 + 1.05 s, `shared-types/dist/billing-log.js` 0.75 +
  1.67 s, `app.ts` 1.66 + 0.25 s, `test/setup.ts` 0.72 + 0.92 s, `lib/client-ip.ts` 0.07 + 1.04 s, `auth.service.ts`
  0.72 + 0.37 s, ... down to 0.59 s (full list in `runs/rekey-dev__rekey/f10-1.profile.json`). No module holds more
  than ~3% of the imports.
- So per-file setup on rekey is the re-import of the same ~590 modules in every file: about half their evaluation
  and half the worker-to-main round trips (the main process's serving is only ~10 s of 72 s rpc). Transform
  (cached) and Node's externalized dependencies are small.

## 11. F-13 (amendment 5): speed step 3 prototypes on rekey (MEASURED, boot f4e2e597)

Isolation unchanged in both: every file still requests and evaluates its ~590 modules in its own fresh module cache
(Vitest resets it per file). Both are measurement hooks only: `vitest_config_f13.mjs` (main process) and
`vn_f13_hook.mjs` (worker, `--import`), harness 7fb741f8 (run a-1 started at d8d6868e, same hook code).

- **(a) fewer round trips.** The main process records every result vite-node's `fetchResult` gives the worker
  (same id, same transformed code) with its sha256 and a sequence number. At each file's start (Vitest sets
  `workerState.filepath`) the worker makes one request on a unix socket and receives every entry newer than what it
  holds; before answering, the main process asks `fetchResult` again for every held entry, so a module Vite
  invalidated is transformed anew and gets a new hash: the batch is what per-module rpc would answer at that moment.
  The worker then answers module requests it holds from the batch; anything else goes over the usual rpc.
- **(b) compile cache.** `runModule` compiles the same wrapper vite-node compiles, with V8 cached data keyed by the
  sha256 of that source (in memory, per worker process: the run uses one long-lived fork); evaluation runs per file
  as before.

Baseline = the same harness without the change: the 3 step-1 timed runs (`copy-1..3`, section 2). Import seconds =
light-measure's phase 4 (environmentLoad + prepareDuration + setupDuration + collectDuration; environment and prepare
are ~0 here, F-3).

| | run 1 | run 2 | run 3 | median | removed vs baseline | test wall (median) |
|---|---|---|---|---|---|---|
| baseline (`copy-1..3`) | 136.48 | 131.39 | 139.33 | 136.48 | | 1411.65 |
| **(a) one batch per file** | 112.90 | 106.98 | 110.57 | **110.57** | **25.91 s** | 1366.6 |
| **(b) V8 compile cache** | 156.40 | 151.22 | 157.16 | **156.40** | **-19.92 s (slower)** | 1446.9 |

- **Every test's result vs light-measure's serial (majority of 3): 0 differences in all 6 runs** (4003 passed /
  2 failed / 3 skipped; the one date-named test id differs only by today's date, same outcome, as in section 2).
- **(a) counters (each run):** 445 batches; 232,221 module requests answered from the batch, 1,097 over rpc (the
  modules' first serve); batch payload 34.2 MB in all; the batch's cost is 25.7-26.4 s per run, of which the main
  process's revalidation of every held entry is 24.7-25.3 s (the price of answering exactly what rpc would).
- **(b) counters (each run):** 217,264 compilations with V8 cached data accepted, 1,029 compiled without (first
  sight of a source), 0 rejected; the sha256 of every compiled source costs 12.6-12.8 s per run. Compiling with the
  cached data did not shorten compilation here: the variant is slower than the baseline by more than the hashing.
- **Must-fail fixture (both pass; `fix13.py`, `runs/rekey-dev__rekey/f13-fixture.json`).** A two-file project in
  rekey's `apps/api/.fx13/` (pool forks, singleFork, rekey's vitest 2.1.9): file a imports `mod.ts` (`VALUE 'one'`)
  and `helper.ts`; its afterAll has the main process rewrite `mod.ts` to `'two'` and invalidate it in Vite's module
  graph; file b imports both and expects `'two'`. Baseline, (a) and (b): 2/2 pass.
  - (a): in file b, `/mod.ts` is answered from the batch with its new content (the main process re-recorded it,
    `changed_keys: ['/mod.ts']`); `/helper.ts` from the batch unchanged.
  - (b): in file b, `mod.ts` is compiled anew under a new hash (`c9507c21103b` in a, `29e269a1c836` in b);
    `helper.ts` hits the cache (`71346eb45543` both times).
- **Result for F-13's rule:** not both under 10 s. (a) removes 25.91 s (median of 3) of rekey's per-file setup with
  0 differences; (b) removes nothing (it adds 19.92 s). (a) is the one that removes more.

## 7. Open points for the coordinator

1. rekey's migration fixture gives no new key (section 5): correct by the trace, against the fixture's wording.
2. backenly's database is a full load only because of Prisma's telemetry GET (amendment 2 keeps it so; cost here
   1.77-1.97 s plus the fresh service start).
3. F-9: every repo-only prepare step makes a telemetry call (Prisma checkpoint, turbo telemetry), so none is
   eligible; with telemetry allowed backenly's `prisma generate` would copy equal (~2.8 s), rekey's turbo cache
   metadata (14 files under `.turbo/cache`) would still differ between two fresh runs (section 9).

## 8. History (kept as measured)

- First build/check (before the amendments): backenly copy; rekey full install on `.modules.yaml` `prunedAt`
  (later excluded by F-1f).
- After amendments 1+2: both apps full install on the two Prisma HOME files (later allowed as noise by F-1i), and
  the F-1h proof failed on `GITHUB_ACTIONS` (later a constant). A backenly timed run started before amendment 1 was
  stopped and discarded.
- Smoke runs (one test file each) and the build/check/fixture records are in `runs/<app>/`.
