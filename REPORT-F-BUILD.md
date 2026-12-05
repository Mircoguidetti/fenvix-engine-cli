# REPORT-F-BUILD: block F build, speed step 1 (fenvix-light)

Work order: new-brain `gstack/projects/Mircoguidetti-new-brain/specs/20261205-block-f-build.md` (main 230c430).
Plan: `main-eng-review-block-f-build-plan-20261205.md` with "Patch after reviewer round 1"; card
`main-eng-review-block-f-card-20261205.md`. Branch `claude/block-f-build` from `claude/release-1` 028dfbf65.

Labels: MEASURED (with the command), DECLARED (with its source), ESTIMATED, UNKNOWN. Machine: this cloud
container, x86_64 (MEASURED `uname -m`), 2026-12-05. Not the prototype's machine (4 vCPU, boot f4e2e597), so every
time below is this machine's and is compared with the prototype's only side by side.

## 0. Status

DONE: T1-T6 and the three first probes. 38 of 38 fixtures and 4 unit tests pass (MEASURED, section 2). Both apps
ran on this build (section 5). As the reviewer estimated, both apps' install verdicts are `full_install`:
- backenly on P-B3: npm's audit requests and Prisma's checkpoint request;
- rekey on P-B5 (Prisma's postinstall under the tracer) and on P-B3 (the global pnpm install and the checkpoint).

rekey's database copy is `copy` and restores in 0.79 s (job 2). backenly's database stays `full_load` (F-8). Seconds
saved at job start: backenly 0, rekey 0.37 (one run each). No exemption was added.

## 1. What was built (commits on `claude/block-f-build`)

| commit | task | what |
|---|---|---|
| 4baec16 | T1 | 35 fixtures as failing tests against the `fenvix-light` binary (the skeleton exits 2) |
| ade7f71 | T2 | `strace::parse` moved to `detpy_core::strace` (B1); fenvix-go re-exports it; additive pid/thread/exec fields |
| 862367e | T3-T6 | the crate: gate, keys, store, lookup, pre-state, restore with hash, fallback, build, db, status, switch |
| b06b39f | tests | each fixture prints its observed record; P-I1 disk probe fills the disk during the restore |
| 16585bc | T5 | the service starts as the `postgres` image does (`POSTGRES_PASSWORD`, `POSTGRES_DB`) + its fixture |
| 6f72006 | T5 | the db build loads on the job's installed tree (found on backenly) + its fixture, red then green |
| 8bd723b | T5 | ... only when the job installed (6f72006 broke 9 db-only fixtures in run 7; fixed, run 7 repeated) |
| (this) | T7 | this report, `harness/light_f_build/` (app runner, runs, observed lines) |

`crates/fenvix-light` is Rust: `install`, `dbsetup`, `build`, `status`, plus `stop` and `fingerprint`. The only
hook is Node (`hook/trace_hook.cjs`, copied from the prototype). There is no Python in the product. The test
references `tests/ref/svcfp.py` and `fp2.sh` are copied unchanged from the prototype, are run only by the port
check, and are never product code.

## 2. Fixtures (T1): command and observed result

Command: `cargo test -p fenvix-light --no-fail-fast -- --test-threads=8 --nocapture`. MEASURED twice:
- run 6, at b06b39f: 36 of 36 passed;
- run 7, at 8bd723b: 38 of 38 passed (the two new fixtures added) plus 4 unit tests.

Every `fenvix-light status` read prints one `OBSERVED` line. Run 7's lines are committed in
`harness/light_f_build/observed-fixtures.txt`. The observed strings quoted below come from runs 6 and 7; only temp
paths and pids differ between them.

Red first (MEASURED, at 4baec16): `cargo test -p fenvix-light --no-fail-fast -- --test-threads=12` gave 35 FAILED.
34 of them failed on `fenvix-light: not built yet` and MP-F4 failed on the exit code (2, want 3). An earlier red run
was invalid: its toy lockfiles failed on this machine's TLS proxy (`SELF_SIGNED_CERT_IN_CHAIN`) before the binary
ran. The helper now sets `NODE_EXTRA_CA_CERTS` to the machine's CA, and the run was repeated before the T1 commit.

| fixture | test | observed (the record line that decides it) | result |
|---|---|---|---|
| MF-F3 lockfile byte | `mf_f3_lockfile_byte_new_key` | job 2: `full_install (no index entry for the declared key ...)` | pass |
| MF-F4 pnpm-lock byte | `mf_f4_pnpm_lock_byte_new_key` | build `copy`; job 2 `full_install (no index entry for the declared key ...)` | pass |
| MF-F5 traced-read byte | `mf_f5_traced_read_byte_new_key` | `no copy for the full key (differs in: reads.content .../prisma/schema.prisma)` | pass |
| MF-F6 absent probe | `mf_f6_absent_probe_new_key` | `no copy for the full key (differs in: reads.meta .../home/.npmrc)` | pass |
| MF-F7 Node version | `mf_f7_node_version_new_key` | Node 24 vs 22: `no index entry for the declared key` | pass |
| MF-F7b pnpm + Node | `mf_f7b_pnpm_node_version_new_key` | same, pnpm 9.12.0 | pass |
| MF-F8 env value | `mf_f8_env_value_new_key` | `differs in: env.npm_config_registry` | pass |
| fx1 (P-B1) | `fx1_shell_env_read_new_key` | `differs in: env.TOY_FLAVOR`; tree `flavor=broken`, test `pass 0 fail 1` = serial | pass |
| fx2 (P-B2) | `fx2_machine_file_new_key` | `differs in: reads.content /tmp/.../toy.conf`; tree `openssl=1.1` | pass |
| P-I2 | `p_i2_step_only_env_in_key_and_copy` | `env_names` holds STEP_ONLY; job 2 `restored`, copy holds `from-the-step`; job 3 `differs in: env.STEP_ONLY` | pass |
| MP-F3 (toy) | `mp_f3_toy_hit_restore_equals_fresh` | job 2 `restored`, `restore_hash ok`; tree = a fresh install; tests equal | pass |
| MF-F9 proof passes, MP-F1 | `mf_f9_mp_f1_f1h_proof_passes_and_hits` | `f1h_proof passed`; job with other run id/sha `restored`, same full key | pass |
| MF-F9 proof fails | `mf_f9_f1h_proof_fails_keeps_names` | `f1h=failed`; next job `differs in: env.GITHUB_RUN_ID, ...`, tree holds 424242 | pass |
| MF-F10 | `mf_f10_node_unpinned_fetch_full_install` | `network: GET https://registry.npmjs.org/is-odd/latest (pid ..) is outside the registry and not pinned` | pass |
| fx3 (P-B3) | `fx3_curl_registry_host_full_install` | `network: /usr/bin/curl (not Node, pid ..) connected to 8.8.8.8:53; ...` | pass |
| fx4 (P-B3) | `fx4_curl_non_loopback_full_install` | `network: /usr/bin/curl (not Node, pid ..) connected to 192.0.2.2:18997` | pass |
| MF-F14 | `mf_f14_nondeterministic_tree_full_install` | `two fresh installs (#1, #3) differ inside the tree (F-1i, F-1f): .../node_modules/.rand` | pass |
| MF-F17 | `mf_f17_write_outside_roots_full_install` | `a write outside the copy roots (F-1c, FM15): /tmp/fxl-mff17-.../x` | pass |
| fx6 (P-B5) | `fx6_traced_tree_differs_full_install` | `#T differs from #1 (P-B5): .../node_modules/.gen` | pass |
| MF-F19 | `mf_f19_prepare_write_not_in_copy` | build `copy`; job 2 `restored`, no `.prisma/x`; tree = a fresh install | pass |
| pnpm 10 (new) | `pnpm10_workspace_state_full_install` | `two fresh installs differ inside the tree: .../node_modules/.pnpm-workspace-state-v1.json` | pass |
| MF-F11 | `mf_f11_prestate_extra_path_miss` | `pre-state (B5): .../node_modules exists before the restore` | pass |
| MF-F12 byte | `mf_f12_flipped_tar_byte_full_install` | `restore failed, every written path wiped: mismatch: the tar's sha256 is ef77..., the build recorded a676...`; tree = no-light run | pass |
| MF-F12 disk | `mf_f12_disk_full_falls_back` | `restore failed ...: Cannot write: No space left on device`; exit = the fallback's | pass |
| MF-F13 | `mf_f13_concurrent_builds_one_copy` | one `copies/<k>/verdict.json`, no `tmp-` left; next job `restored` | pass |
| MP-F4 | `mp_f4_switch_off_is_today` | unset and `off`: env + argv dump byte-equal to a direct run, exit 3 = 3, store and record untouched | pass |
| MF-F18 + P-I3 | `mf_f18_p_i3_events_that_build` | `pull_request`, `pull_request_target`, `workflow_run` (fork head) and a same-repo `pull_request`: `built false`, no copy; a push builds; a later `pull_request` `restored` | pass |
| fx5 (P-B4) | `fx5_setup_env_new_db_key` | job 2 `full_load (no db copy for the key)`; `seed=broken` = serial | pass |
| MF-F1 | `mf_f1_unread_migration_key_unchanged_job_applies_it` | job 2 `dbsetup=restored`; the job's own step writes the new file's sha256 | pass |
| MF-F2 | `mf_f2_setup_reads_migrations_new_key` | `full_load (no db copy for the key)`; `two` | pass |
| MF-F15 | `mf_f15_seed_byte_new_key` | `full_load (no db copy for the key)`; `onf` | pass |
| MF-F16 | `mf_f16_now_in_table_full_load` | build.db `full_load`: `two fresh loads (#1, #3) differ in postgres t outside the named noise (F-2b)` | pass |
| MP-F2 | `mp_f2_pg_authid_only_copy` | build.db `copy`, noise `["postgres pg_authid"]`; job 2 `restored`, `restore_hash ok` | pass |
| setup runs Node (new) | `db_setup_runs_node_on_the_install` | build: install `copy`, db `copy`, `uses_node true`; job 2 both `restored`; job 3 (lockfile byte) `full_load (a setup step runs Node and the install has no full key ...)` | pass |
| image service (new) | `service_env_like_the_image` | build.db `copy`, noise `["rekey pg_authid"]`; job 2 `restored`, data present | pass |
| P-I1 byte | `p_i1_flipped_db_byte_full_load` | `restore failed, the restored directory deleted: mismatch: ...`; canon fingerprint = no-light run | pass |
| P-I1 disk | `p_i1_disk_full_db_full_load` | `restore failed ...: Wrote only 512 of 8704 bytes / ...`; filler gone; canon = no-light run; 10 of 10 repeats | pass |
| T5 port | `db_fingerprint_port_equals_svcfp` | every `plain` and `canon` line of `fenvix-light fingerprint` = `python3 tests/ref/svcfp.py` on one server | pass |

Unit tests (MEASURED, same command): `gate::tests::gate`, `lockfile::tests::normalize_urls`,
`lockfile::tests::pnpm_urls_and_pins` (the checkpoint URL is not pinned; the Prisma engine commit is),
and `md5::tests::rfc1321_vectors`.

T2 check (MEASURED): `cargo test -p fenvix-go` passed 19 of 19 before the move (on 028dfbf, via `git stash`) and
after it, with the tests unchanged. `cargo test -p detpy-core -p fenvix-go` after T3-T6: all passed (202 + 19 + 9,
1 ignored as before).

## 3. Changes to tests, fixtures and tolerances (rule 3), each with its reason

1. **Toy helper (before the T1 commit):** `NODE_EXTRA_CA_CERTS=/root/.ccr/ca-bundle.crt`. This machine's TLS proxy
   is otherwise untrusted by Node (MEASURED: `SELF_SIGNED_CERT_IN_CHAIN`). A runner has no such variable.
2. **MF-F4 and MF-F7b use rekey's pnpm 9.12.0** in a toy toolchain directory on PATH. The machine's pnpm is 10.28.0.
   pnpm 10 writes `node_modules/.pnpm-workspace-state-v1.json` with a time in it, so two fresh installs differ inside
   the tree. F-1i and F-1f then correctly give `full_install` (MEASURED, run 1), and those two fixtures could not
   test a key change. The behaviour is kept as its own fixture, `pnpm10_workspace_state_full_install`.
3. **MF-F12 disk:** the free space is now set by a filler file. The first version (du + 8 KiB) left enough room, and
   the restore succeeded (MEASURED, run 1).
4. **P-I1 disk:** the disk is filled during the restore by a helper. From the restore's first entry it allocates
   1 MiB steps until ENOSPC, then closes the file. No static size works: on tmpfs the copy uses 40157184 B and a
   running fresh load 40226816 B (MEASURED), so a disk too small for the restore is too small for the fallback. Inode
   counts also do not separate them (997 against 999, MEASURED). A single large `fallocate` raced tar and passed 3 of
   10. The stepped helper passed 10 of 10 (MEASURED).
5. **P-I1 disk assertion:** it accepts both of GNU tar's full-disk messages, `No space left on device` and the short
   write `Wrote only N of M bytes` (both MEASURED).
6. **New fixture `db_setup_runs_node_on_the_install`** (red at 16585bc, green at 6f72006). backenly's first run
   (MEASURED) showed the db build loading on a clean tree, where `npx` fetched prisma 7.10.1, which rejects
   `--skip-generate`.
7. **dev profile:** sha2 is built at opt-level 3. An unoptimized toy key took 6.489 s (MEASURED, a status record);
   release builds are unchanged.

No threshold or expected verdict was changed to make a fixture pass.

## 4. First probes

- **P-I1 (MEASURED):** two cases, both passing. A flipped byte in the stored db tar gives a hash mismatch. A full
  disk during the restore gives a tar failure. In both, dbsetup stops the server, deletes the restored directory,
  starts a fresh service and runs the setup steps. The canon fingerprint then equals a no-light run's. dbsetup owns
  the start and never writes into a running server's directory: `clear()` stops the server first.
- **P-I2 (MEASURED):** a variable set only in the install step (`STEP_ONLY`) is in the key's env names and in the
  copy, even though the build ran from a shell without it. The build used `install.env.json` (P-I2).
- **P-I3 (MEASURED):** `pull_request`, `pull_request_target` and `workflow_run`, each with a fork head, build
  nothing. A same-repository `pull_request` builds nothing either. A `push` builds, and a later pull request can use
  the copy.

## 5. backenly and rekey on this build (MEASURED)

Command: `harness/light_f_build/run_app.sh <app> <node bin>` with the release binary at 6f72006. Raw records are in
`harness/light_f_build/runs/<app>/` (`job1|job2|serial.status.json`, `*.walls`, `run.txt`). Every job starts as a
runner does: a clean checkout at light-measure's sha, empty HOME and caches, and no npm prefix.

Differences from the prototype's runs, each stated:
- The service is this machine's PostgreSQL 16 binaries, started as the image's entrypoint starts it. No Docker
  daemon runs here (MEASURED, `docker ps`), so the image digest is not in the key: the stand-in names
  `postgres:16-alpine (stand-in...)`.
- The test commands were not run: comparing test results with serial is the exam's job (UNKNOWN here).
- The prepare steps that are not database setup were not run (speed step 2, F-9).
- Node: rekey v24.22.3 (/opt/node24). backenly v20.20.2, light-measure's version, downloaded from nodejs.org,
  tar sha256 `df770b2a...` (MEASURED).

### rekey (sha 7e6f8561, Node v24.22.3, `npm install -g pnpm@9.12.0` + `pnpm install --frozen-lockfile`)

Run at 6f72006, `harness/light_f_build/runs/rekey-dev__rekey/`. An earlier run at 16585bc gave the same verdicts and
reasons (install 15.60 s, job 2 dbsetup restored in 0.842 s wall).

| | this build (MEASURED) | prototype (REPORT-F, its machine) |
|---|---|---|
| install verdict | **full_install**, for two reasons. (a) P-B5: #T differs from #1 in 20 paths outside the noise: the generated `.prisma/client/*` and Prisma's HOME engine cache (`~/.cache/prisma/master/9b6285.../linux-arm64-openssl-3.0.x/...`, `~/.cache/prisma-nodejs`). (b) P-B3, 3 offenses: `GET https://registry.npmjs.org/pnpm` and `GET .../pnpm/-/pnpm-9.12.0.tgz` (the global pnpm install; not lockfile URLs), and `GET https://checkpoint.prisma.io/v1/check/prisma` | copy (before P-B3 and P-B5) |
| restored copy vs #1 | 0 of 60442 paths (the restore check runs even when the verdict is full_install) | 0 paths |
| installs #1 / #2 / #3 / #T (s) | 14.565 / 14.102 / 36.002 / 21.563 (#3 is an outlier this run; 15.106 in the 16585bc run) | 12.02 / 13.20 / 12.24 / 24.74 |
| F-1i noise (#1 vs #3) | 2 HOME files: `checkpoint-nodejs/signature`, `prisma-nodejs/last-generate` | the same 2 |
| F-1h proof | passed | passed |
| keyed reads; requests | 3849 reads; 976 requests, 967 of them registry (lockfile URLs) | 133 repo reads (another filter) |
| build after the job | 160.97 s. Install part: tar 4.085, manifests 4.706, restore check 14.994, key 0.282. Db part: install for setup 17.954 | about 4 x 12-25 s (ESTIMATED, reviewer) |
| job 2 install | full_install, the reason is the stored verdict; 16.12 s wall, key lookup 0.347 s | restore 1.39-5.29 s + key 0.15-0.17 s |
| db verdict | **copy**: restored copy vs source 0 items; noise #1 vs #3 `["rekey pg_authid"]` only; #T = #1; F-1h proof passed; 342 keyed reads; no Node | copy; noise pg_authid |
| db loads #1 / #T / #2 / #3 (s) | 1.308 / 1.490 / 1.330 / 1.548; pg_basebackup + tar 0.893; restore check 1.226 | full load 0.25 |
| job 2 dbsetup | **restored**, `restore_hash ok`: key 0.038 + restore and start 0.749 = 0.788 s (0.793 s wall) | restore 0.10-0.82 + start 1.76-1.93 |
| serial (switch off) | install 15.10 s wall; dbsetup 1.168 s (fresh init + start + setup) | install 12.82 s; load 0.25 s |

So on rekey, this build saves 0.37 s at job start (dbsetup 1.168 s → 0.793 s wall, MEASURED, one run each). The
install saves nothing, because the verdict is `full_install`. The lookup adds 0.35 s, measured inside job 2's
install.

### backenly (sha 6dd8ac86, Node v20.20.2, `npm ci`)

Run at 6f72006, `harness/light_f_build/runs/backenly__backenly/`. The first run, at 16585bc, found the db-build
bug that 6f72006 fixes (section 3, item 6). Its install verdict and reasons were the same.

| | this build (MEASURED) | prototype (REPORT-F, its machine) |
|---|---|---|
| install verdict | **full_install** on P-B3 alone. 58 offenses: `npm ci` runs npm's audit, which makes 1 `POST https://registry.npmjs.org/-/npm/v1/security/advisories/bulk` and 55 packument GETs (`/glob`, `/zod`, `/jest`, ...), none of them lockfile URLs; and 2 x `GET https://checkpoint.prisma.io/v1/check/prisma`. The Prisma engine downloads (`binaries.prisma.sh/all_commits/605197...`) are pinned (the commit is in the lockfile) | copy |
| #T vs #1 (P-B5) | equal outside the noise (0 paths) | not checked then |
| restored copy vs #1 | 0 of 105004 paths | 0 of 104990 |
| installs #1 / #2 / #3 / #T (s) | 82.727 / 90.617 / 88.262 / 103.887 | 70.50 / 65.76 / 68.44 / 98.93 |
| F-1i noise (#1 vs #3) | the same 2 HOME files | the same 2 |
| F-1h proof | passed | passed |
| keyed reads; requests | 3484 reads; 1417 requests, 1347 of them registry | - |
| build after the job | 593.62 s. Install part: tar 3.509, manifests 7.263, restore check 18.135, key 0.226. Db part: install for setup 92.548 | about 304 s (ESTIMATED by the reviewer, before the db part's install) |
| job 2 install | full_install, the reason is the stored verdict; 91.74 s wall, key lookup 0.334 s | restore 2.20-16.01 s + key 0.25-0.27 s |
| db verdict | **full_load**: `a setup step reaches the network (F-2): GET https://checkpoint.prisma.io/v1/check/prisma`. Measured anyway: noise `["backenly_test pg_authid"]`, F-1h proof passed, the setup runs Node | full load (F-8) |
| db loads #1 / #T / #2 / #3 (s) | 3.244 / 4.625 / 3.859 / 4.226; pg_basebackup + tar 0.917; restore check 1.922 | 1.77-1.97 |
| job 2 dbsetup | full_load, `a setup step reaches the network (F-2): full load`, 2.686 s | full load |
| serial (switch off) | install 88.67 s wall; dbsetup 3.596 s | install 101.01 s (light-measure), 68.13 s (its boot) |

So on backenly, this build saves 0 s at job start: both the install and the database are full, as the reviewer
estimated. The lookup adds 0.33 s.

## 6. Where this build differs from the plan or the work order (the plan wins; each written here)

1. **F-2b noise is named, not only measured.** The plan says the copy may differ from a second fresh load "only in
   the items two fresh loads differ in". With the copy equal to #1, comparing #1 to #2 alone is vacuous: a `now()`
   table differs in every pair of loads. MF-F16 still expects `full_load`. The build therefore measures the noise
   (#1 against #3) and allows only named catalog items, today `pg_authid` (the SCRAM salt). This is the db side of
   F-1f's named lines and F-1i's HOME-only rule. Any other differing item gives `full_load`.
2. **Four loads per db build** (#1 source, #T traced, #2 F-1h changed, #3 same env), the same as the install. The
   plan names a source load and "a second fresh load". The traced load is never the source (B3), and #T must equal
   #1 (P-B5, applied to the db too). Each extra load cost about 2 s on rekey.
3. **An install that changes or removes a path that existed before it gives `full_install`.** Restores never
   delete; there are no "recorded removals". This is stricter than component 6 and, for now, simpler. Neither app
   hits it.
4. **The setup steps' writes outside the database give `full_load`.** The copy holds only the data directory. This
   is the db analogue of F-1c and is not in the plan.
5. **Registry URLs for pnpm.** `pnpm-lock.yaml` has no `resolved` URL, so the registry URL is derived from
   name@version + integrity: `<registry>/<name>/-/<base>-<version>.tgz`. P-B3 rule 3, read literally, would make
   every pnpm install `full_install`. With this reading, 967 of rekey's 976 requests are registry (MEASURED).
6. **A connection to the proxy named in the env counts as network**, even on loopback (P-B3 rule 1 says
   non-loopback). Every outbound request here goes through a loopback proxy, so this keeps the rule fail-closed.
7. **`.git/hooks` pre-state:** the build's reset deletes every hook that is not `*.sample`, as a fresh checkout
   leaves them.
8. **Event rule:** the event name and repository come from the recorded step env (`GITHUB_EVENT_NAME`,
   `GITHUB_REPOSITORY`) and `JOB.json` `event.head_repository`. A missing event builds nothing.
9. **MF-F13 adds a build lock** per repository store (flock). Two builds at the same absolute paths would trample
   each other's trees. The temp dir, the atomic rename and the verdict written last are kept as planned.
10. **The db build runs the job's install first** (with the install step's recorded env), so its loads run on the
    tree the job's setup ran on. On backenly that adds one install (about 90 s) to the build, outside the job time.
11. **MF-F1 and MF-F2 are toys** (sha256 in a `_migrations` table, read by a job step after dbsetup). rekey's
    `_prisma_migrations` row is the exam's.

## 7. Verified, reused, could not check

- **Verified (MEASURED):** every row of sections 2, 4 and 5; the svcfp canon port against `svcfp.py` on one server;
  fenvix-go's tests unchanged after the move.
- **Reused:** `detpy_core::strace` (the fenvix-go parser, moved); `trace_hook.cjs` (the prototype's, verbatim except
  its header comment); the read and verdict rules of `fcopy.py` (rewritten in Rust); `fp2.sh`'s item queries
  (ported into `db.rs`).
- **Could not check:**
  - The real `postgres:16` and `postgres:16-alpine` images: no Docker daemon. The image digest and the image's own
    extensions are therefore not in this run's key (UNKNOWN).
  - Test results against serial on the apps (the exam's).
  - The prototype's machine and its times.
  - GitHub's real step environment. It has run-varying names outside F-1h (`ACTIONS_RUNTIME_TOKEN`,
    `ACTIONS_ID_TOKEN_REQUEST_TOKEN`, ...: DECLARED in GitHub's runner docs, not measured here). Under P-B1 they stay
    in the key, so on a real runner a key may never hit (ESTIMATED). That is safe, and it is a speed note for after
    the exam.
  - backenly's harness output (`runs/backenly__backenly/run.txt`) holds one line from git:
    `fatal: Invalid path '/srv/lfb/backenly__backenly/src/node_modules/@sentry': No such file or directory`. It
    appeared after the serial job, in the harness's final tree reset. Its cause is UNKNOWN, and every exit code of
    the run was 0.
  - `deps.rs`'s digests are not used. The read state is the file's sha256, its mode, the link target or the listing
    hash, written in `fsx.rs`.

## 8. Corpus proposal (for the block E owner; `harness/exam/corpus/` not edited)

All 37 integration tests in `crates/fenvix-light/tests/` (`install_keys.rs`, `install_verdicts.rs`,
`install_restore.rs`, `db.rs`) are proposed for the exam corpus. Each runs on the real binary with its own temp
root. The reviewer's `fx1`-`fx6` are among them, rewritten against the binary (same toy packages and the same
serial/light contrast).

Machine needs (MEASURED present here):
- git, Node 22 and 24, the npm registry, strace;
- PostgreSQL 16 binaries;
- root, for `runuser -u postgres`, tmpfs and bind mounts.

## 9. Speed, as the work order asks: reported as it is

- The plan expected `full_install` on both apps after P-B3 and P-B5 (ESTIMATED by the reviewer). On rekey the
  install is `full_install`, MEASURED, for the reasons in section 5. backenly: see section 5.
- No exemption was added. The candidates to win the speed back after the exam are those the patch lists:
  - the checkpoint telemetry request, whose answer is written only into F-1i noise files;
  - a tracer that does not change Prisma's postinstall path (eBPF in place of strace), with P-B5 still checked.

  This build adds two findings, both MEASURED:
  - backenly's `npm ci` runs npm's audit (1 POST, 55 packument GETs). Under P-B3 as written, that alone gives
    `full_install` to every `npm ci` job that does not pass `--no-audit` or set `audit=false`. The prototype counted
    the registry host as the registry, so it did not see this.
  - `npm install -g pnpm@9.12.0` fetches the pnpm packument and tarball, which are not lockfile URLs. That alone
    gives `full_install` to any job that installs its package manager that way.

  Both are the customer's own commands; the rule is applied as written.
