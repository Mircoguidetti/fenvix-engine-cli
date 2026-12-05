PARTIAL: after card amendments 1+2 both apps' install verdict is full install (two Prisma HOME files differ between fresh installs); rekey db copy passes F-2b; F-3 run and the timed runs pending

# Block F, step 1 prototype (card decisions F-1 to F-5)

Card: `new-brain` `gstack/projects/Mircoguidetti-new-brain/main-eng-review-block-f-card-20261205.md` (main).
Harness: `harness/light_f/` on `claude/block-f` (Python driver = a measurement, reusing light-measure's
`measure.py` for the job's environment, services, prepare steps and pinned test command; one Node hook,
`trace_hook.cjs`, loaded only on the traced build). Nothing here is product code; the build (step 3) is Rust.

Machine for every number marked MEASURED below unless said otherwise: Intel(R) Xeon(R) Processor, 4 vCPU,
16473424 kB, host `vm`, boot `f4e2e597-5ef5-49bc-9bb3-7362f3a6c0e6` (the same machine type as light-measure's runs,
a different boot: light-measure's were boot `7b29fc4f`). Harness commit: the build and check runs ran with the
`light_f` files as committed in this branch's first commit (the driver recorded `1711e5e` because the files were not
yet committed); later runs record their own commit. Apps at the light-measure shas: backenly `6dd8ac864657`,
rekey `7e6f856148c5`. Toolchains as light-measure: Node v20.20.2 (backenly), v24.23.0 (rekey), pnpm 9.12.0.

## 0. After card amendments 1 and 2 (new-brain main c25d922 / a03456f), MEASURED, boot f4e2e597

The harness now applies F-1a (absolute paths in the key, restore at the same path), F-1c (the copy holds the
install's writes under HOME: `~/.cache/prisma`, `~/.cache/checkpoint-nodejs`, `~/.cache/prisma-nodejs`,
`~/.config/prisma-nodejs`; any other write outside repo, npm prefix, caches and /tmp means full install), F-1d
(cold reference: empty caches and HOME state at every job start), F-1e (the restore replaces the install, nothing
installs on top), F-1f (`.modules.yaml` compared without its `prunedAt` and `storeDir` lines), F-1h (install #2 runs
with every listed per-run variable changed; on failure the listed variables stay in the key and install #3 with
the unchanged environment judges the copy), F-2b (the db copy passes when it equals its source load and its
difference from a second fresh load is within the difference between two fresh loads). A copy without a passing
check is never used.

| | backenly | rekey |
|---|---|---|
| copy | 1,375,539,200 B, 105,004 paths (14 under HOME) | 1,197,219,840 B, 60,440 paths (18 under HOME) |
| restored = its source install | yes (0 paths) | yes (0 paths) |
| install #1 vs #3 (same env) | 2 paths differ | 2 paths differ |
| the 2 paths | `~/.cache/checkpoint-nodejs/signature` (random UUID, Prisma telemetry), `~/.cache/prisma-nodejs/last-generate` (epoch-ms time of the last generate) | the same 2 |
| install #1 vs #2 (listed vars changed) | 4 paths: the 2 above + `.prisma/client/index.js`, `edge.js` | the same 4 |
| F-1h proof | failed: listed vars stay in the key | failed |
| key on two jobs whose listed vars differ | different (`95e3835f...` vs `c1cbf047...`), no hit | different (`f91cd4b6...` vs `bdbe59d8...`), no hit |
| **install verdict** | **full install** | **full install** |
| fresh installs (#1, #2, #3) | 70.04, 69.46, 66.32 s | 13.30, 11.83, 11.72 s |
| restore (`tar -x`, incl. HOME files) | 12.83 s | 7.68 s |
| **db verdict** | full load (network) | **copy (F-2b pass)**: 0 items vs source; vs fresh #2 only `pg_authid`, the same item fresh #1 vs fresh #2 differ in |

- **Why the client differs under F-1h:** the generated Prisma client embeds `"ciName": "GitHub Actions"` when
  `GITHUB_ACTIONS` is set (Prisma's CI detection); `GITHUB_ACTIONS` is matched by the `GITHUB_ACTION*` pattern and
  goes from unset to set in the varied install. With `GITHUB_ACTIONS=true` held on both sides and every other
  listed variable changed, `prisma generate` gives the same `index.js` (sha256 `60f5c43c8cb301fa...` twice;
  a generate-level check, not a full-install proof).
- **Open for the coordinator** (asked 2026-12-05): whether the two Prisma HOME files stay in the identity check
  (as written, they make every Prisma app full install), and whether `GITHUB_ACTIONS` belongs in the F-1h list.
  Nothing is excluded here.

Sections 1-3 below are the first build/check (before the amendments), kept as measured.

## 1. What the prototype does

- **Install copy (F-1).** `fcopy.py build`: one install under `strace -f` plus the Node hook (traced: the read set,
  programs, writes, HTTP requests, env reads), then one untraced fresh install (#1) whose output is the copy: every
  path the install created or changed under the repo (with `.git/hooks`) and the npm prefix, as `tar`
  (numeric owners, modes, symlinks). Key = sha256 over: the exact install commands; Node, npm (and pnpm) versions;
  OS, arch, libc; the state of every read path (traced read set ∪ lockfile, every `package.json`, rc files,
  patches from git): file content sha256, symlink target, directory listing (listed dirs) or existence (stat'd
  dirs), or `absent`; the values of every env name a Node process of the step read; the pinned download URLs.
  Lookup = index by the declared part (commands, tools, declared files) -> the stored read set and env names ->
  full key over the tree as it is at job start. Only frozen installs (`npm ci`, `pnpm install --frozen-lockfile`,
  or a pinned `npm install -g <pm>@<exact>`); anything else: full install.
- **Must-pass (F-1).** `fcopy.py check`: a second untraced fresh install (#2); then a clean tree + restore of the
  copy. Manifests compare paths, content sha256, modes and symlink targets (not mtimes). Two fresh installs that
  differ make the app full install (a verdict file the lookup reads).
- **Database copy (F-2).** On fresh services after install #1, the job's setup steps (the `service_step` prepare
  steps) run traced; then `vendor/pgcopy.sh` (unchanged from `claude/m0-lanes` 1a15250) takes the copy. Key = the
  exact commands, the traced read set of the setup steps (repo files outside `node_modules`), the Postgres image
  digest, the image's extensions (`pg_available_extensions`), the service env, and the install key when the setup
  steps run Node (they read `node_modules` and Node itself), `psql --version` when they run psql. A setup step that
  reaches the network: no copy, full load. Restore = `cp -a` of the kept copy into a job-private directory and the
  service container started on it (the image skips initialisation). Must-pass: `vendor/svcfp.py` canon lines of
  the restored copy vs a second fresh load.
- **The job with the copies.** `fcopy.py run`: clean tree, key lookup, restore (or full install), database from its
  copy (or fresh services + setup steps), the prepare steps that are not database setup, then light-measure's
  pinned serial test command.
- **Cold start, every job.** The npm/pnpm caches are emptied; Prisma's state under HOME (`~/.cache/prisma` engine
  cache, `~/.cache/checkpoint-nodejs`, `~/.cache/prisma-nodejs`, `~/.config/prisma-nodejs`) is removed at every job
  start: the traced install showed Prisma writes them outside the tree and reads them back (a GitHub runner starts
  without them).

## 2. F-1 results (MEASURED, machine above)

| | backenly | rekey |
|---|---|---|
| install commands | `npm ci` (frozen) | `npm install -g pnpm@9.12.0`, `pnpm install --frozen-lockfile` (frozen) |
| keyed read paths (traced ∪ declared) | 44 | 133 |
| env names read (keyed by value) | 307 (npm, Prisma read the whole environment: 5 processes enumerate it) | 611 (npm, pnpm, Prisma: 4 processes enumerate it) |
| downloads outside the registry | Prisma engines from `binaries.prisma.sh` (6 URLs), plus 2 `checkpoint.prisma.io` telemetry GETs | same (6 URLs) plus 1 telemetry GET |
| download pinned? | yes (below) | yes (below) |
| two fresh installs equal | **yes** (0 differing paths of 104,990 copied) | **no**: `node_modules/.modules.yaml` differs (pnpm writes `prunedAt: <wall-clock date>`) |
| verdict | **copy** | **full install** (F-1: two fresh installs differ) |
| restored copy = fresh #2 | yes | no (only `.modules.yaml`, as above) |
| restored copy = its source install #1 | yes | yes |
| copy size | 1,340,549,120 B tar, 104,990 paths | 1,144,401,920 B tar, 60,422 paths |
| fresh install, untraced (#1, #2) | 69.04 s, 68.95 s | 11.98 s, 12.13 s |
| restore (`tar -x`) | 23.29 s (check), 7.48 s (smoke run, page cache warm) | 5.15 s (check; not used, the verdict is full install) |
| traced install (strace + hook) | 103.91 s | 25.44 s |

- **Download pinning (evidence, READ).** Prisma's engine URL is
  `binaries.prisma.sh/all_commits/<engine commit>/debian-openssl-3.0.x/...`; the commit comes from the lockfile's
  `@prisma/engines-version` (backenly `5.22.0-44.605197351a3c...` in `package-lock.json`:4221-4224; rekey
  `6.10.1-1.9b628578b3b7...` in `pnpm-lock.yaml`:1797), and `@prisma/fetch-engine` rejects a file whose sha256
  differs from the published `.sha256` (`chunk-H5RYYN3Z.js`:11451-11456 in rekey's 6.10.1). So the download is
  pinned by the lockfile (by URL; the digest it is checked against comes from the same host, not from the repo).
  Two backenly fresh installs downloaded byte-identical engines (MEASURED, the manifest equality). The URLs are in
  the key. The telemetry GET writes only `~/.cache/checkpoint-nodejs` (outside the tree; removed at job start); it
  is listed, not keyed.
- **Finding: the traced install is not a fresh install on rekey.** Under strace, and also with only the Node hook
  (1 run each), `@prisma/client`'s postinstall did not find the Prisma CLI (`localPath: null`, its own debug
  output) and left the generated-client stub: 18 paths under `node_modules/.pnpm/@prisma+client.../.prisma/client`
  differ from an untraced install; 3 of 3 plain installs generated the client (MEASURED). A slower install gives a
  different tree. So the copy is taken from an untraced install, never from the traced one. backenly: the traced
  and untraced trees are equal.
- **Finding: the env part of the key.** npm, pnpm and Prisma read the whole environment (`Object.entries` over
  `process.env`), so by F-1 every env value is in the key (307 / 611 names). This harness runs every job with one
  frozen environment, so the key is stable here. On a runner whose environment differs per run (GitHub's
  `GITHUB_RUN_ID`, `RUNNER_TRACKING_ID`, ...), this key would never hit. Not changed here (outside F-1); for the
  coordinator.

## 3. F-2 results (MEASURED)

| | backenly | rekey |
|---|---|---|
| setup steps | `npx prisma db push --accept-data-loss --skip-generate` | `psql ... CREATE DATABASE rekey_test`, `psql ... ALTER SYSTEM SET fsync/synchronous_commit/full_page_writes = off; SELECT pg_reload_conf()` |
| traced repo reads | `package.json`, `prisma/schema.prisma` (+ 6 absent: `.env`, `prisma/.env`, `schema.prisma`, ...) | none |
| network | **yes**: Prisma CLI's checkpoint telemetry, 1 GET to `checkpoint.prisma.io` (the only outbound connection) | none |
| verdict | **full load** (F-2: a setup step reads the network) | **copy** |
| copy (`pgcopy.sh`) | none | 4.99 s (base 2.9 s + image export once) |
| restored canon = its source load | n/a | yes, all 4 databases |
| restored canon = a second fresh load | n/a | **no, in one item**: `rekey` database, `pg_authid` |
| restore (`cp -a`) | n/a | 0.16 s (check), 0.25 s (smoke) |
| Postgres service start | fresh 1.58 s | fresh 2.45 s, on the copy 1.37-1.65 s |
| setup steps (fresh) | 1.57 s | 0.18 s |

- **Finding: `pg_authid` differs between any two fresh loads.** The only differing svcfp item, restored vs fresh
  #2 and fresh #1 vs fresh #2 alike, is `item rekey pg_authid` (fp2.sh hashes the shared catalogs in the
  maintenance database): the role's SCRAM password verifier carries a random salt chosen at `initdb`. So a copy
  can never equal "a fresh load" on canon as svcfp computes it; it equals the load it was taken from (0 differing
  items) and differs from another fresh load exactly as two fresh loads differ from each other. Whether
  `pg_authid`'s verifier is left out of the F-2 comparison is the coordinator's call; the timed runs below use the
  copy, and this point stays open.
- **rekey: the migrations are not in the setup steps.** They run in the runner's `globalSetup`
  (`apps/api/test/global-setup.ts`: `prisma migrate deploy`), at every job, against whatever database it finds.
  The setup steps read no repository file (traced), so a migration change gives the same database key, and that is
  correct for what the copy holds (an empty `rekey_test` plus three settings). The globalSetup (in-runner DB setup,
  2.73 s in light-measure) is not touched (F-4 spirit; no runner hook is changed).

## 4. Must-fail fixtures

Running (results in `runs/<app>/fixture-<name>.json`). For rekey, the "different Node patch version" fixture uses
v24.22.3: no other 24.23.x exists on nodejs.org (index read 2026-12-05).

## 5. The job with the copies, 3 runs per app

Running. Smoke runs (one test file each, MEASURED): backenly install restore 7.48 s + key 0.25 s, database full
load 1.42 s, 4 tests pass; rekey full install 11.69 s, database from copy 0.25 s + key 0.07 s, globalSetup
migrations ran on the restored copy, 4 tests pass.

## 6. F-3: rekey's per-file setup, broken down (measure only; nothing built)

One full rekey run (`fcopy.py f3 rekey-dev__rekey 1`; light-measure's pinned serial command with
`vitest_config_f3.mjs`, which only timestamps vite-node's module serving and transforms in the main process).
MEASURED, boot f4e2e597, harness commit 5afd566d; 444 files, 4003 passed / 2 failed / 3 skipped (light-measure's
serial: the same counts); test wall 1435.89 s.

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

- Modules per file: median 592 served to the worker, 1 transformed. In the whole run 233,324 module requests were
  served and 1,041 transforms ran (6.82 s summed, 6.32 s as a union): with `isolate`, every file re-imports and
  re-evaluates ~590 modules whose transform is already cached in the main process.
- The first file carries the cold part: 45 transforms (240 ms) and 59 ms worker prepare in its setup; its window
  also holds globalSetup (migrations).
- So per-file setup on rekey is almost all **imports** (module evaluation in the fresh per-file context, plus the
  rpc round trips; the main process's serving is 9 s of it), not transform (6 s) and not environment creation (0 s).
- **Not the same total as light-measure:** light-measure measured phase 4 = 229.05 s and a test wall of 1931.93 s
  (median of 3, boot 7b29fc4f); this run gives 134.46 s and 1435.89 s on the same machine type, another boot
  (backenly's install is also faster on this boot: 66-70 s vs 101.01 s). One run, not a median; the split above is
  the result, the absolute seconds are this boot's.

## Reference values (light-measure, MEASURED on boot 7b29fc4f, commit 1a4cb070 / c6ff65de, medians of 3)

- backenly: install 101.01 s; prepare 11.09 s, of which `prisma db push` (the database load) 2.83 s.
- rekey: install 12.82 s; prepare 18.43 s, of which the two psql setup steps 0.20 + 0.05 s; per-file setup 229.05 s.
