# REPORT-F-BUILD: block F build, speed step 1 (fenvix-light)

Work order: new-brain `gstack/projects/Mircoguidetti-new-brain/specs/20261205-block-f-build.md` (main 230c430).
Plan: `main-eng-review-block-f-build-plan-20261205.md` with "Patch after reviewer round 1"; card
`main-eng-review-block-f-card-20261205.md`. Branch `claude/block-f-build` from `claude/release-1` 028dfbf65.

Labels: MEASURED (with the command), DECLARED (with its source), ESTIMATED, UNKNOWN. Machine: this cloud
container, x86_64 (MEASURED `uname -m`), 2026-12-05. Not the prototype's machine (4 vCPU, boot f4e2e597), so every
time below is this machine's and is compared with the prototype's only side by side.

## 0. Status

**Code review round 2, the last (this delivery, section 11):**
- `cr_f2.rs` was added unchanged. It was 0 of 4 at 8243c34 (MEASURED) and is 4 of 4 now.
- R2-1 to R2-4 are fixed as decided.
- Full suite (run 9, `--test-threads=4`): 54 of 54 integration tests and 4 unit tests pass. That covers `cr_f2`,
  `cr_f1`, `later_f1` and every earlier fixture.
- Both apps were run once each on 950b0c4, with the verdicts in section 11.4.
- One test changed: L7 now runs on a real cluster with a live server (11.3).

**Code review round 1 (section 10):**
- `cr_f1.rs` was added unchanged. It was 0 of 7 at 35a74bc (MEASURED) and is 7 of 7 now.
- D1-D7 are fixed as decided.
- L4, L5, L7, L2 and L10 are written as tests. All five were red: L5 only once its test exercised the reset after
  #1. All five are fixed in the same change.
- L8 and L1 are done.
- Full suite (MEASURED, run 8, `--test-threads=4`): 50 of 50 integration tests and 4 unit tests pass; fenvix-go 19
  of 19.
- Both apps were re-run once on d0cf818. Their verdicts are unchanged:
  - install `full_install` on both: backenly on P-B3; rekey on P-B5 and P-B3;
  - rekey's db is `copy` and restores in 0.49 s;
  - backenly's db is `full_load`, now with D1 as a second reason.
  - No D4 offense came from either app's real traffic.

**First delivery (35a74bc), kept below:** T1-T6 and the first probes; 38 of 38 fixtures; app runs at 6f72006
(section 5). Seconds saved at job start: backenly 0, rekey 0.37 then, 0.59 at round 1, 0.60 at round 2 (one run each). No exemption was
added.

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

## 5. backenly and rekey on this build (MEASURED, first delivery at 6f72006; round-1 re-runs in section 10)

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

## 10. Code review round 1 (new-brain 4e1d89b: plan section "Code review round 1", `review-block-f-build-code-round-1.md`)

All in commit d0cf818.

### 10.1 The reviewer's tests

`crates/fenvix-light/tests/cr_f1.rs` was copied unchanged from new-brain `fixtures/f-build-code-review/cr_f1.rs`
(sha256 `a9a6283f...` on both, MEASURED).

Command: `cargo test -p fenvix-light --test cr_f1 -- --test-threads=1`.
- At 35a74bc: 0 passed, 7 failed (MEASURED). The output is in `harness/light_f_build/cr_f1-red-at-35a74bc.txt`.
  The values match the reviewer's: D1 a row from job 1's tree, D2 0 rows against 1, D3 and D4 `engine=v1`, D5
  `none`, D6 `(Some(255), None)` against `(None, Some(15))`, D7 `<absent>`.
- At d0cf818: 7 passed (MEASURED, runs `cr-g2` and 8).

| defect | fix (as decided) | where | observed after (run 8 `CR-D` lines) |
|---|---|---|---|
| D1 | the db key uses the install key only when that key's install verdict is `copy`. dbsetup requires the job's install `restored`, or the stored verdict for its full key `copy` | `db.rs` dbsetup and build | db `full_load` (`a setup step runs Node and the install's verdict is full_install (D1) ...`); the row equals the job's own tree |
| D2 | any unlogged or temp relation in #1's fingerprint gives `full_load` | `db.rs` build | `full_load (unlogged or temp relations, which a copy does not hold (D2): postgres unlogged public.u)`; light rows = serial rows |
| D3 | P-B3 rule 4: only a whole path token of 40 or more hex characters, present as a whole token in a lockfile, pins. A version never pins | `lockfile.rs` `pinned`, plus unit test cases | `network: GET http://192.0.2.2:19591/7.0.0/engine.txt ... not pinned`; backenly's 6 `binaries.prisma.sh/all_commits/605197...` URLs are still pins (MEASURED) |
| D4 | the hook records every `net.Socket` connect (destination, each connection attempt, the peer, and the hooked request it serves, via `AsyncLocalStorage`) and every `dgram` send. Every strace connect of a Node process must match a socket serving a judged request; a raw socket or a UDP send is an offense | `hook/trace_hook.cjs`, `trace.rs` `judge_net` | `network: a raw socket of Node process ... to 192.0.2.2:19592 serves no hooked request` plus the strace match line |
| D5 | an existing `npm_prefix` is a pre-state miss | `install.rs` `prestate` | `pre-state (B5): the npm prefix .../prefix exists`; the tree is `v2`, as serial |
| D6 | the fallback's signal is re-raised after the record is written (`SIG_DFL` + `raise`). `run_step` reports 128 + signal | `install.rs`, `util.rs` `exit_code` | step1 `code=None signal=Some(15)` = off |
| D7 | the light path only when argv is exactly the keyed command (`job.install` has one command, and argv is it joined or `bash -c <it>`). Otherwise it runs as given, with no copy and no build | `install.rs` `argv_is_keyed` | `full_install (the command given differs from JOB.json install (D7) ...)`; `.extra` present |

Two judgement details came from running the suite and the apps, not from the review:
- **DNS.** UDP to port 53 of a `/etc/resolv.conf` nameserver is name resolution, not network. Before D4 it was
  hidden inside "a Node pid with a request".
- **Port 0.** A connect to port 0 is glibc `getaddrinfo`'s address sorting (RFC 3484: a UDP connect per candidate
  address that sends nothing). Without this, every npm toy became `full_install` on D4 lines such as
  `reached the network at 104.16.0.34:0` (MEASURED, run cr-g1).

### 10.2 The later list as tests (`crates/fenvix-light/tests/later_f1.rs`)

| item | test | before the fix (MEASURED) | fix | after |
|---|---|---|---|---|
| L4 | `l4_no_trace_full_install` (a `strace` first on PATH that runs the command untraced) | verdict `copy` with an empty read set | `trace::run` records a parse error, or a log with no system call. Install and db builds give `full_install` / `full_load`: `no trace (L4): ...` | pass |
| L5 | `l5_reset_error_fails_the_build` (an immutable file the install leaves once a marker exists) | red (see below) | every reset between #1, #T, #2, #3 and the final one fail the build, `reset failed between the build's installs (L5)`, and nothing is published; the same in the db build | pass |
| L7 | `l7_failed_stop_leaves_the_directory` (a stale `postmaster.pid`) | dbsetup emptied the directory and loaded fresh | `stop` returns Err while `postmaster.pid` remains. `clear` and P-I1's fallback leave the directory, and the record is `full_load` with `the service did not stop (L7)` | pass |
| L2 | `l2_noisy_home_file_with_run_value_fails_proof` | `f1h_proof passed` | after #2, every HOME state file is searched for the marker the changed F-1h values carry (`fenvix-f1h`); a hit fails the proof | pass |
| L10 | `l10_loopback_and_unix_socket_full_install` (curl to 127.0.0.1 and `--unix-socket`) | both `copy` | loopback and unix connects are inputs: an offense unless the run bound them, or they are the job's own service endpoints (db setup steps only) | pass |

### 10.3 Changes to tests and fixtures (rule 3), each on its own line

1. **L1, fx6 (`install_verdicts.rs`).** The postinstall now takes the stub path when it is traced (`TracerPid` in
   `/proc/self/status`), not on a 400 ms threshold. It keeps the fixture's point: the traced install takes another
   path and never reads `gen.config`. It also adds a precondition that the untraced install read `gen.config`. Run 8
   uses 4 threads, the setting under which the reviewer saw it fail, and it passed.
2. **`later_f1.rs` L5, before its first commit.** My first version locked the file during the job's own install, so
   the build failed on its first reset, a path already handled, and the test passed. The lock now starts after the
   job's install (a marker file), so the reset after #1 is the one that fails. Red, then green.
3. **`later_f1.rs` L10, before its first commit.** It checked its precondition after the build, which resets the
   tree. The precondition now runs before the build. Its server is killed by a drop guard on a per-process port: a
   leftover server from the panicked first run held the port.
4. **`common/mod.rs` and every earlier fixture:** unchanged.
5. **`cr_f1.rs`:** unchanged (byte-equal to new-brain's).

### 10.4 L8

The `POSTGRES_PASSWORD` file is written with mode 0600 and chowned to the service user before `initdb` reads it
(`db.rs` `init`). It is covered by `service_env_like_the_image` and the apps' runs, which still pass.

### 10.5 The apps again, once each, at d0cf818 (MEASURED)

Command: `harness/light_f_build/run_app.sh <app> <node bin>`. The records in `harness/light_f_build/runs/` are now
these runs.

| | rekey (Node v24.22.3) | backenly (Node v20.20.2) |
|---|---|---|
| install verdict | **full_install**: P-B5 (#T differs from #1: Prisma's client and HOME engine cache) + P-B3, 3 offenses (`/pnpm` packument, `pnpm-9.12.0.tgz`, `checkpoint.prisma.io`); unchanged | **full_install**: P-B3, 58 offenses (npm audit: 1 POST + 55 packument GETs; 2 x `checkpoint.prisma.io`); unchanged |
| new offenses from D4 or L10 | none | none |
| pins (D3) | none needed (registry 967 of 976 requests) | 6, all `binaries.prisma.sh/all_commits/605197...` (a 40-hex commit in the lockfile) |
| restored install vs #1 | 0 of 60442 paths | 0 of 105004 paths |
| F-1h proof (with L2) | passed | passed |
| installs #1 / #2 / #3 / #T (s) | 16.868 / 15.444 / 14.939 / 22.450 | 89.915 / 94.192 / 92.197 / 95.501 |
| build after the job | 136.61 s | 596.81 s |
| db verdict | **copy**: noise `rekey pg_authid` only; no Node; no unlogged relation | **full_load**: the checkpoint GET (F-2), and D1 (the setup runs Node; the install verdict is full_install). Noise `backenly_test pg_authid` |
| job 2 install | full_install (the stored verdict), 15.17 s wall, key 0.365 s | full_install (the stored verdict), 89.94 s wall, key 0.327 s |
| job 2 dbsetup | **restored**, `restore_hash ok`, 0.494 s wall (key 0.035 + restore and start 0.452) | full_load, 3.32 s |
| serial: install / dbsetup (s) | 15.93 / 1.088 | 85.40 / 3.693 |

Seconds saved at job start (one run each): rekey 0.59 (dbsetup 1.088 → 0.494 s wall); backenly 0. The key lookup
adds 0.33-0.37 s on a miss.

### 10.6 Not done this round, as decided

- L3, L6, L9, L11 and L12 stay on the later list. L11 is also covered by the D3 fix.
- L13-L15 were not in the plan's lists for this round.
- The exam corpus was not touched.

## 11. Code review round 2, the last (new-brain b52efc7: plan section "Code review round 2, the last", `review-block-f-build-code-round-2.md`)

All in commit 950b0c4.

### 11.1 The reviewer's tests

`crates/fenvix-light/tests/cr_f2.rs` was copied unchanged (sha256 `d8b04795...` on both, MEASURED).

Command: `cargo test -p fenvix-light --test cr_f2 -- --test-threads=1 --nocapture`.
- At 8243c34: 0 passed, 4 failed (MEASURED, `harness/light_f_build/cr_f2-red-at-8243c34.txt`). The values match the
  reviewer's: `row=none tree=v2`, `engine=v1`, `cfg=v1`, and `dbsetup exit=Some(1) ... could not send stop signal`.
- At 950b0c4: 4 passed (MEASURED, run 9).

| defect | fix (as decided) | observed after (run 9 `CR2` lines) |
|---|---|---|
| R2-1 | dbsetup trusts the install key only when this job's own install was `restored`. A stored `copy` verdict is no longer enough | `job2.dbsetup=full_load (a setup step runs Node and this job's install did not restore a copy (D1, R2-1): full load) row=v2 tree=v2` |
| R2-2 | the hook no longer uses AsyncLocalStorage. Every `net.Socket` connect is recorded with `req: null`. A request claims its own socket, and the raw socket under a TLS socket made over another socket (`_parent`, a proxy tunnel). The claim comes from the `ClientRequest`'s `socket` event, or for fetch from undici's `undici:client:sendHeaders` channel. Any unclaimed socket is raw | `full_install (network: a raw socket of Node process ... to 192.0.2.2:19593 serves no hooked request; ...)`; job 2 `engine=v2` |
| R2-3 | the DNS exemption is removed. The hook records `dns.lookup` names and every `dns.resolve*`, `reverse` and `Resolver` query (callback and promises). A query is an offense. A Node process's port-53 traffic counts as name resolution only when it made no query and every name it looked up is the host of one of its judged requests. Non-Node port-53 traffic is an offense like any connect. The same judge serves the db setup trace | `full_install (network: DNS queries of Node process ...: promises.Resolver.resolveTxt(cfg.example.test) (R2-3); ... 127.0.0.77:53 ...)`; job 2 `cfg=v2` |
| R2-4 | after a failed `pg_ctl stop`, the directory is left only when the pid in `postmaster.pid` is alive (`kill(pid, 0)` succeeds, or gives EPERM) and is a postgres process whose cwd is this data directory. Otherwise the file is stale: it is removed and dbsetup goes on | `dbsetup exit=Some(0) ... seed_tables=1` |

- Port 0 is kept for TCP and UDP, as accepted.
- A smaller change: `fresh_load` no longer calls `stop` a second time when `init` already failed on the stop. That
  call only waited another 60 s on a live server.

### 11.2 How the hook claims sockets (MEASURED on one script, Node 22)

- An `https.get` socket is claimed by its request.
- A `net.connect` made inside that request's response callback stays unclaimed (`req: null`). That is R2-2's case.
- A global `fetch` socket is claimed through `sendHeaders`.
- `dns.promises.resolveTxt` is recorded as a query.

### 11.3 Test changes (rule 3), each on its own line

1. **`later_f1.rs` `l7_failed_stop_leaves_the_directory`, extended as decided.** It now runs on a real cluster
   (`initdb` + `pg_ctl start` on the job's data directory) whose postmaster is `SIGSTOP`ped. `pg_ctl stop` then times
   out (60 s) while the server stays alive. The test asserts `full_load` with `the service did not stop`, the
   directory untouched (marker, `PG_VERSION` and `postmaster.pid` kept), and a non-zero exit. The fake pid 999999
   scenario is gone: a dead pid is now stale by R2-4, and `cr2_4` covers that case. The test takes about 60 s.
2. **`cr_f2.rs`, `cr_f1.rs`, `common/mod.rs` and every other fixture:** unchanged.

### 11.4 The apps, once each, at 950b0c4 (MEASURED)

Command: `harness/light_f_build/run_app.sh <app> <node bin>`. The records in `harness/light_f_build/runs/` are now
these runs.

| | rekey (Node v24.22.3) | backenly (Node v20.20.2) |
|---|---|---|
| install verdict | **full_install**: P-B5 (#T differs from #1: Prisma's client and HOME engine cache) + P-B3, 3 offenses (the `/pnpm` packument, `pnpm-9.12.0.tgz`, `checkpoint.prisma.io`). Unchanged from rounds 0 and 1 | **full_install**: P-B3, 58 offenses (npm audit: 1 POST + 55 packument GETs; 2 x checkpoint). Unchanged |
| new offenses from R2-2 or R2-3 | none: every socket is claimed by its request; every lookup is a judged host | none |
| requests / registry / pins | 976 / 967 / 0 | 1417 / 1347 / 6 (`binaries.prisma.sh/all_commits/605197...`) |
| restored install vs #1; F-1h proof | 0 of 60442 paths; passed | 0 of 105004 paths; passed |
| installs #1 / #2 / #3 / #T (s) | 16.498 / 16.141 / 16.937 / 22.954 | 86.281 / 88.056 / 85.255 / 93.739 |
| build after the job | 136.56 s | 571.13 s |
| db verdict | **copy** (noise `rekey pg_authid` only) | **full_load**: the checkpoint GET (F-2), and D1 (the setup runs Node on a `full_install` install) |
| job 2 install | full_install (the stored verdict), 13.62 s wall, key 0.426 s | full_install (the stored verdict), 83.64 s wall, key 0.357 s |
| job 2 dbsetup | **restored**, `restore_hash ok`, 0.661 s wall (key 0.036 + restore and start 0.619) | full_load, 2.88 s |
| serial: install / dbsetup (s) | 14.38 / 1.265 | 88.63 / 3.886 |

Seconds saved at job start (one run each, MEASURED): rekey 0.60 (dbsetup 1.265 → 0.661 s wall), backenly 0. The
key lookup adds 0.36-0.43 s on a miss.

### 11.5 Later list

The review's L-a to L-g stay later, as decided: ICMP and raw sockets on port 0; L10's port-only match; `socketPath`
and `lookup` in `urlOf`; the L2 marker form; the D7 argv words; yarn v1 sha1 tokens; the 200000-entry hook cap.
Round 1's L3, L6, L9, L11, L12 and L13-L15 are unchanged. The exam corpus was not touched.

## 12. Speed step 3 (new-brain 79e883f: work order `specs/20261205-block-f-step3.md`; plan sections "Speed step 3 build plan" and "Speed step 3: patch after reviewer round 1")

Same branch, on top of ecf2ea95b. The code is Node, in `node/src/vitest/`; nothing in Rust changed.

| commit | what |
|---|---|
| 9294861 | tests first: `node/test/light-step3.test.js` (S3-F1..S3-F15, S3-MP1); the prototype's two hooks copied unchanged as a test reference (`node/test/fixtures/step3-proto/`) |
| 471ea2e | the build: `step3.js` (main side), `step3-worker.js` (hidden worker preload), hooks in `cli.js` and `shell.js`; two test changes (12.3) |
| df97dc0 | the rekey harness (`compare.js`, run setup fixes) |
| 52fcc69 | P-S3-I1: step 3 off in a run of more than one lane; test S3-I1 (lanes) |
| eefe325 | P-S3-I1: step 3 off under `--det-sites=off`; test S3-I1 (sites off) |
| 7867d4b | `evdiff.js` (per-test trace comparison) |
| dfd8b19 | the rekey runs' comparisons, `flaky.js`, the chain scripts, section 12.4 |
| 81907ec | S3-F16, the tombstone path (amendment S3-A3); the mutant script; the real-trigger attempt |
| (this) | P-S3-A2 (`off-w2-2`, `hazards.js`, `p-s3-a2.txt`), section 12.6 |

### 12.1 What was built (plan items 1-8, as patched)

- **The switch (item 1).** Step 3 is asked for only when `FENVIX_LIGHT` holds `step3`. When it is not asked for,
  nothing of step 3 runs: no preload, no channel, no record key. S3-MP1 checks this against `claude/release-1`
  itself (12.2).
  Asked for, it is still off, with the reason in the trace header's `light_step3`, when:
  - Vitest is not 2.1.x;
  - the run is collect-only;
  - no project runs the forks pool (threads, vmThreads, vmForks, browser and typecheck projects are refused one by
    one);
  - the run has more than one lane, or runs under `--det-sites=off`: P-S3-I1 was not met in those modes on rekey
    (12.4).
- **The main side (items 2, 3; D-S3-1, D-S3-3; P-S3-B1).** Per project, it wraps `vitenode.fetchResult` and
  records every `(mode, id)` key. A worker's batch request (`{v, project, since, file}`) first revalidates every
  entry of that project through that project's own server.
  - The held answer is `{id}`, exactly what Vitest's forks rpc answers (cacheFs is on for forks), or
    `{externalize}`.
  - Anything else becomes a tombstone with a new sequence number: a throw, a rejection, or neither form. There is
    no catch-all.
- **The flag (item 4, P-S3-B2).** It is armed from install. Any call of a project server's
  `moduleGraph.invalidateModule` writes the flag file synchronously, before the original runs. It records the
  module, the file in progress (the project's last batch file) and the project. After that, no revalidation runs,
  every batch is answered "off", and every worker checks the flag before every local answer.
- **The worker (items 5, 6, 7; D-S3-4, D-S3-5; P-S3-I1, P-S3-I2).** It is a `--require` preload, put first among
  the worker's preloads. It is hidden from `process.execArgv` by the shell's existing `hideOwnExecArgv`, because it
  lives in the shell's directory. It is never loaded through `NODE_OPTIONS`.
  - At load, before any control installs, it keeps the real `net.Socket` and its `connect`, `fs.existsSync` and
    `fs.writeFileSync`. Then it reads its channel from `DETJS_S3` and deletes that variable from `process.env`.
  - The batch runs in `DetRunner.onBeforeCollect`, before `__open`, as one length-prefixed JSON exchange on a unix
    socket inside a fresh 0700 directory.
  - `state.rpc` is replaced by a forwarding Proxy. Its `fetch(id, mode)` answers from a held entry (a fresh object)
    and forwards everything else. Vitest's own worker step then reads the `{id}` file, as without step 3.
  - Any transport failure turns step 3 off for that worker for the rest of the run and drops its entries: a socket
    error, a status other than 200, a parse error, or a sequence number that goes backwards.
- **The record (item 8).** It is `light_step3` in the trace header: on/off and the reason, batches, batches answered
  "off", bytes, the revalidation's milliseconds, revalidated entries and tombstones, the flag (module, file,
  project), per-project entries, and the workers' counters (local and rpc answers, failures, why a worker went off).

### 12.2 Fixtures: command and observed result

Command: `node --test --test-concurrency=1 test/light-step3.test.js` (in `node/`).
- Before the build: 10 of 16 red (`harness/light_f_build/step3/red-engine-before-build.txt`). The 6 green ones assert
  results only, which a step 3 that does not exist cannot change.
- After the build: 16 of 16 (`suite-engine-run1.txt`, with one `# OBSERVED` line per run pair). After the P-S3-I1
  change: 18 of 18 (`suite-engine-run2.txt`; the 2 new S3-I1 tests were red on df97dc0, `red-s3-i1-before-change.txt`).
- Against the prototype's hooks (`S3_ARM=prototype`, `red-prototype-arm.txt`): red on S3-F2, F3, F4, F5, F6, F12, F13
  and F14, as the plan and the review measured. F6 is red because the prototype loads through `NODE_OPTIONS`, so its
  hook reaches a test's child process.

| fixture | results with step 3 on | on vs off | the step-3 record (on) |
|---|---|---|---|
| S3-F1 (fix13) | a.test.ts passed; b.test.ts passed | equal | batches 1, local 0, rpc 8, tombstones 0, flag on `mod.ts` in `a.test.ts` |
| S3-F2 (p2) | a.test.ts passed; b.test.ts passed | equal | batches 2, local 0, rpc 6, tombstones 0, flag on `mod.ts` in `b.test.ts` |
| S3-F3 (p3c) | a.test.ts passed; b.test.ts (file) failed | equal | batches 1, local 0, rpc 6, tombstones 0, flag on `gone.ts` in `a.test.ts` |
| S3-F4 (p3b) | a.test.ts passed; b.test.ts passed | equal | batches 1, local 0, rpc 6, tombstones 0, flag on `gone.ts` in `a.test.ts` |
| S3-F4 (p3) | a.test.ts passed; b.test.ts passed | equal | batches 1, local 0, rpc 6, tombstones 0, flag on `gone.ts` in `a.test.ts` |
| S3-F5 (p4c) | p2.test.ts passed; p1.test.ts passed | equal | batches 2, local 0, rpc 4, tombstones 0, no flag |
| S3-F5 (p4) | p1.test.ts passed; p2.test.ts passed | equal | batches 2, local 0, rpc 4, tombstones 0, no flag |
| S3-F5 (p4b) | p1.test.ts passed; p2.test.ts passed | equal | batches 2, local 0, rpc 6, tombstones 0, no flag |
| S3-F7 | f1.test.ts passed; f2.test.ts passed; f3.test.ts passed | equal | batches 1, local 0, rpc 9, tombstones 0, no flag, failures ['socket: ENOENT'] |
| S3-F8 | a.test.ts passed; b.test.ts failed | equal | batches 2, local 1, rpc 3, tombstones 0, no flag |
| S3-F10 (vitest 3.2.4) | f1.test.ts passed; f2.test.ts passed | equal | off: `vitest 3.2.4 is not in the step-3 list (2.1.x)` |
| S3-F10 (vmForks) | f1.test.ts passed; f2.test.ts passed | equal | off: `no project can run step 3: (root): pool vmForks (step 3 runs on the forks pool only)` |
| S3-F15 (r1-threads) | f1.test.ts passed; f2.test.ts passed | equal | off: `no project can run step 3: (root): pool threads (step 3 runs on the forks pool only)` |
| S3-I1 (lanes, `--det-workers=2`) | f1.test.ts passed; f2.test.ts passed | equal, trace body byte-equal | off: `2 parallel lanes (P-S3-I1: the hazard list on was not the list off on rekey apps/api, --det-workers=2)` |
| S3-I1 (sites off, `--det-sites=off`) | f1.test.ts passed; f2.test.ts passed | equal, trace body byte-equal | off: `--det-sites=off (P-S3-I1: the trace bytes on were not the bytes off on rekey apps/api, --det-sites=off)` |
| S3-F11 (r1-cachefs) | f1.test.ts passed; f2.test.ts passed; f3.test.ts passed | equal | batches 3, local 4, rpc 5, tombstones 0, no flag |
| S3-F12 (r3-tmpclean) | a.test.ts passed; b.test.ts failed | equal | batches 2, local 0, rpc 0, tombstones 0, no flag |
| S3-F13 (r2-pretransform) | a.test.ts passed; b.test.ts passed | equal | batches 1, local 0, rpc 8, tombstones 0, flag on `mod.ts` in `a.test.ts` |
| S3-F14 (r2b-falsegreen) | a.test.ts passed; b.test.ts failed | equal | batches 1, local 0, rpc 8, tombstones 0, flag on `mod.ts` in `a.test.ts` |
| S3-F6 | the child's `execArgv` and `NODE_OPTIONS`, the worker's `execArgv` and its environment keys | equal (both files) | step 3 on, as asserted |
| S3-F9 | b sees the same value on and off | equal | step 3 on |
| S3-MP1 | `FENVIX_LIGHT=step1`: no `light_step3` key, the trace body equal to the switch unset, no `step3` in the output | - | - |

**S3-MP1, checked against `claude/release-1` itself (MEASURED).** One toy project (two files) was run with
`FENVIX_LIGHT=step1` by release-1's `detjs` (a 028dfbf worktree) and by this branch's.
- The trace body is byte-equal, and the header holds the same meta keys.
- stdout and stderr differ only in the per-file milliseconds, a pid, and the "test-file time" estimate line.

**The engine's whole Node suite** (`DETJS_TEST_RUNNERS=vitest node --test --test-concurrency=1 test/*.test.js`): 1048
passed, 4 failed, 4 skipped of 1056. All 4 failures fail identically on 028dfbf (a worktree, the same commands):
- a missing Python `detpy` module;
- `--det-order` (vitest);
- `bun: Level 0 controls`;
- `node-test: adversarial`.

No new failure. This whole-suite run was on 471ea2e. It was not re-run after 52fcc69 and eefe325. Those two commits
change only when step 3 is decided (after the lane count) and add two refusal reasons; with `FENVIX_LIGHT` not
holding `step3`, `decide()` still returns null before any of it. S3-MP1 (green in run 2) checks that path.

### 12.3 Changes to tests (rule 3), each on its own line

1. **`pair()` (all engine-arm fixtures), after the first build run.** It now asserts that step 3 really ran (on, and
   at least one batch) unless the fixture expects a refusal. The first build run passed S3-F5 with step 3 never
   running: `batches: 0`, because Vitest 2.1's forks pool reads `execArgv` from the root configuration only. The code
   fix is in 471ea2e.
2. **S3-F5.** It also asserts that both projects' workers loaded the preload (`workers.count >= 2`).
3. **Before the first commit (no committed test changed):**
   - S3-F8 looks for the code frame on stderr, where Vitest prints it;
   - every fixture carries a path-sorting sequencer, which plain Vitest needs in the prototype arm (the engine sorts
     files itself).
4. **Two tests added after the rekey runs (no existing test changed):** S3-I1 (lanes) and S3-I1 (sites off). The
   helper `refused()` now passes extra arguments (`--det-workers=2`, `--det-sites=off`) to `pair()`; every earlier
   call passes none, so they run as before. The step-3 file is now 18 of 18 green (`suite-engine-run2.txt`).
5. **`cr_f1`, `cr_f2` and every earlier fixture:** untouched.

### 12.4 P-S3-I1 and P-S3-I2, and rekey `apps/api` (MEASURED on this build machine; not exam numbers)

**Setup.** `harness/light_f_build/step3/rekey.sh` (rekey at 7e6f8561; pnpm 9.12.0; a fresh Postgres 16 per run;
redis on 6379). Each run is `FENVIX_LIGHT=<value> node node/bin/detjs.js vitest run --det [args]
--reporter=default --reporter=phase4_reporter.mjs` in `apps/api`. Its outputs (stdout, stderr, exit, trace, phase 4)
are in `runs/<tag>/`, which is not committed (125-146 MB per run). The runs were chained one at a time on a quiet
machine (`chain.sh`, then `chain2.sh`).
- off = `FENVIX_LIGHT=step1`; on = `FENVIX_LIGHT=step1,step3`.
- "serial" = no worker option. apps/api's own `singleFork` keeps the run in one lane (the header says `refused:
  singleThread/singleFork`, `workers: 1`).
- "w2" = `--det-workers=2` (the override of singleFork: each file in a fresh worker, 2 lanes, hazards re-run in one
  lane).
- "nosites" = `--det-sites=off` (serial, as above).
- All comparisons: `harness/light_f_build/step3/compare-all.txt`, from `node compare.js A B`, `node evdiff.js A B` and
  `node flaky.js`.

Every run exits 1. With step 3 off, 158-164 tests fail on this machine (serial; 958 in w2). That is this machine's
environment (the same failures appear with step 3 off), not step 3, and not an exam number.

**The rekey runs, once each (MEASURED; plus one control pair, serial)**

| run | wall s | passed / failed / skipped | phase 4 s | step 3 |
|---|---|---|---|---|
| off-serial | 1081.8 | 2449 / 158 / 3 | 192.33 | - |
| on-serial | 1139.0 | 2448 / 159 / 3 | 170.96 | on |
| off-serial-2 (control) | 1111.4 | 2456 / 164 / 3 | 200.34 | - |
| on-serial-2 (control) | 1038.6 | 2457 / 161 / 3 | 137.62 | on |
| off-nosites | 1054.0 | 2462 / 161 / 3 | 187.90 | - |
| on-nosites | 1017.0 | 2460 / 160 / 3 | 137.38 | on (this build: now off in this mode, below) |
| off-w2 | 1763.3 | 3050 / 958 / 3 | 25.60 (the hazard re-run files) | - |
| on-w2 | 1736.0 | 3112 / 896 / 3 | 18.37 (the hazard re-run files) | on (this build: now off in this mode, below) |

Phase 4 is the per-file sum of environment load, prepare, setup and collect (`phase4_reporter.mjs`). Serial phase 4
with step 3 on is lower in all three pairs: -21.37 s, -62.73 s (control pair) and -50.52 s (nosites). The two off
runs differ by 8.02 s and the two on runs by 33.34 s, so the size of the saving is not pinned by one pair. Wall time
is not lower in a stable way: on-serial was 57 s slower than off-serial, and on-serial-2 73 s faster than
off-serial-2.

**The step-3 record of the on runs (MEASURED, trace header `light_step3`)**

| run | batches (off) | local / rpc answers | entries sent | bytes | revalidate ms (entries revalidated) | tombstones | flag | worker failures |
|---|---|---|---|---|---|---|---|---|
| on-serial | 283 (0) | 151011 / 918 | 923 | 154813 | 2621.36 (217131) | 0 | none | 0 |
| on-serial-2 | 283 (0) | 151011 / 918 | 923 | 154813 | 2210.19 (217131) | 0 | none | 0 |
| on-nosites | 284 (0) | 151602 / 919 | 924 | 155048 | 2292.37 (218056) | 0 | none | 0 |
| on-w2 | 444 (0) | 231186 / 1683 | 378744 | 56962914 | 6757.32 | 0 | none | 0 |

- **Did the flag fire?** No, in every run. Nothing in apps/api's run calls `invalidateModule`: no file is watched or
  changed, and no forced source-map read happened.
- **Tombstones:** 0 everywhere. No fixture exercises them either, because in every fixture that changes a module the
  flag fires first. A tombstone is reached only by a revalidation that fails without an invalidation. This is not
  exercised by any test here (12.5).
- **w2:** each file runs in a fresh worker (444 workers), so every batch starts from `since = 0`. That is why it sends
  56.9 MB in total, against 155 KB serially.

**P-S3-I2 (the `state.rpc` wrapper is not silently doing nothing): PASS.** Local answers are 151011 (serial), 151602
(nosites) and 231186 (w2), all greater than 0. This is also the second half of S3-MP2.

**P-S3-I1 (the hazard list and the trace bytes equal, on against off), with `--det-workers=2` and with
`--det-sites=off`: NOT MET in either mode. Step 3 is now off in both, and the record says so.**
- **w2.** The hazard list is not equal: 92 off, 96 on. 6 pairs are only in off and 10 only in on, all of the kind
  `shared-service tcp:example.invalid:443`. The re-run file lists differ (31 files each), and the trace body is not
  equal.
- **nosites.** There is no hazard list in either run (serial; equal: both null). The trace body is not equal: 648 of
  2623 test lines are byte-equal, 1592 have the same events (source, operation, site) in another order, and 383 have
  other events.
- **The code change** (52fcc69, eefe325), as the work order says:
  - `decide()` now runs after the lane count is final.
  - It returns off with the reason `2 parallel lanes (P-S3-I1: ...)` for a run of more than one lane, and
    `--det-sites=off (P-S3-I1: ...)` under `--det-sites=off`.
  - New tests S3-I1 (lanes) and S3-I1 (sites off) check this. Both were red on df97dc0
    (`red-s3-i1-before-change.txt`: step 3 was on, `actual: true`). Both are green now, with the trace body
    byte-equal to off.
  - No fixture ran in more than one lane: every fixture's header says `workers: 1`. So no fixture lost its step-3
    coverage.

**The serial mode, and S3-MP2's "per-test results equal step 3 off": NOT MET as written. The control runs show the
same difference between two runs with step 3 off.**

| pair (MEASURED: `node compare.js`, `node evdiff.js`) | outcomes differing | byte-equal test lines | same events, other order | other events |
|---|---|---|---|---|
| off-serial vs on-serial | 11 | 643 / 2610 | 1606 | 361 |
| off-serial vs off-serial-2 (control: off/off) | 25 | 637 / 2610 | 1597 | 376 |
| on-serial vs on-serial-2 (control: on/on) | 19 | 645 / 2610 | 1614 | 351 |
| off-serial-2 vs on-serial-2 | 13 | 651 / 2621 | 1599 | 371 |
| off-nosites vs on-nosites | 12 | 648 / 2623 | 1592 | 383 |

- The trace bytes are not stable on rekey apps/api even with step 3 off. Two off runs differ in 1973 of 2610 test
  lines, mostly in the order of clock reads during Prisma's async work: the virtual clock gives increasing values, so
  another order gives other values.
- The outcomes differ by about as much between two off runs as between off and on. The tests that differ are
  database race and concurrency tests: `end-user-profile`, `lifecycle-webhooks`, `magic-link-race`, the billing
  webhook tests.
- Across all six serial runs (`node flaky.js`), no test has one outcome in every off run and another in every on
  run. 31 tests vary across the three off runs, and 25 across the three on runs.
  - Two tests looked tied to step 3 in the four serial-only pairings. One is `end-user-erasure` "erases the address
    ..." (passed off ×2, failed on ×2). The other is `end-user-profile` "a publishable key sees ..." (failed off ×2,
    passed on ×2).
  - Both flip with step 3 off as well: off-nosites failed the first and passed the second.
- **What this does not show.** It shows no difference attributable to step 3 that two runs without it do not also
  show. It does not show that step 3 makes no difference on rekey: equality on/off cannot be measured on a suite
  whose own off/off runs differ.
- **What I did and did not do.** I did not turn step 3 off in the serial mode. The work order's off-rule names the
  two modes of P-S3-I1, and the serial on/off differences are inside the off/off control. I did not change S3-MP2's
  criterion either (rule 3).
- **The decision is the coordinator's.** If the serial mode must also go off under rule 6, it is the same one-line
  rule in `decide()`, and step 3 is then off on rekey altogether.

### 12.5 Where this build differs from the plan, verified, reused, could not check

- **The root project's name.** Vitest 2.1.9 serializes the root project's `name` as `undefined` and maps it to `''`
  itself (`TestProject.getName: config.name || ""`). The worker and the main side apply that same rule; any other
  non-string name turns the worker off. The patch's MINOR says the root's `''` is a readable name.
- **The root configuration's `poolOptions.forks.execArgv`.** The preload also goes there, because Vitest 2.1's forks
  pool reads only that one, for every project. A worker of a project without a main side is answered "off".
- **`getSourceMap(id, force)`.** Vitest's own rpc calls `invalidateModule` on a forced source-map read. With the flag
  armed from install, that turns step 3 off for the rest of the run, as decided; the record names the module.
- **S3-F7's failure is made by removing the socket file.** The test cannot reach the main side to close it, since
  the path is hidden from test code.
- **S3-F12's counters.** That test empties the temporary directory, which holds step 3's own directory too. Its
  record therefore lacks the workers' counters, and the results are still equal.
- **Reused:** the shell's preload hiding (G-2164), `addPreload`, `DetRunner.onBeforeCollect`, the trace header's meta.
- **S3-MP2 is the rekey pair, not a `node --test` test.** Its result is in 12.4: local answers > 0 PASS; per-test
  results equal NOT MET as written, inside the off/off control.
- **Tombstones.** No end-to-end fixture and no rekey run produced one: the flag always fires first in the fixtures,
  and rekey never invalidates. S3-F16 (12.6) now covers the path at the main and worker level.
- **Could not check:** Vitest 3, 4 and 5 (refused, by design); the threads pool (refused); the exam (the exam
  session's job); whether step 3 changes any rekey outcome at all, which needs a suite whose off/off runs are
  equal.

### 12.6 After the amendment (new-brain eefd9b6, "Speed step 3: amendment after the build report", S3-A1..S3-A4)

- **S3-A1 (serial stays on) and S3-A2 (lanes and `--det-sites=off` stay off):** no code change. `decide()` is as at
  eefe325.

**S3-A3: S3-F16, the tombstone path (81907ec).**
- The test is `node/test/light-step3-tombstone.test.js`.
- **Setup.** The real main side (`step3.js`) runs with a project server whose `fetchResult` answers `{id}` while it
  holds. It then fails in one of three ways, one case each: it throws, it rejects, or it returns `{code}` without
  `id`. Nothing calls `invalidateModule` (asserted: 0 calls, flag null). The real worker (`step3-worker.js`) is loaded
  fresh per case on that main side's channel. A stand-in for Vitest's worker state has an `rpc.fetch` that calls the
  project server as the forks rpc does (async, answered as `{id}`).
- **Checks, per case:**
  - the next batch carries the tombstone with a new sequence number (1 -> 2, the newest);
  - the worker deletes the entry;
  - the next `fetch` goes over rpc (one call of the server) and gives the same result as the rpc itself, step 3 off.
    That result is the same error message for throws and rejects, and the same `{code}` object for the third case;
  - the record counts it: main `tombstones` 1, workers `tombstones` 1, local 1 (before the tombstone), no failures.
- **Red first.** `harness/light_f_build/step3/mutant-keep-old-answer.sh` builds a copy of `step3.js` whose revalidation
  keeps the old answer on any failure (the prototype's p3c path; the one-line diff is in the output). It runs S3-F16
  against it with `S3_F16_MAIN`. Result: 3 of 3 red on `the tombstone carries a new sequence number (1 -> 1)`
  (`red-s3-f16-mutant.txt`). On the build: 3 of 3 green, `node --test node/test/light-step3-tombstone.test.js`
  (`s3-f16-build.txt`, with one `# OBSERVED` line per case). It was not red on the build, so no fix was needed.
- **A test change before the first green (rule 3).** In the first run the stand-in rpc called the server
  synchronously, so the "throws" case threw out of the test itself. Vitest's rpc fetch is an async birpc call, where a
  server throw arrives as a rejection, so the stand-in is now `async`. The step-3 code is unchanged.
- **A real Vitest 2.1.9 trigger: none found.** What I tried is in `try-real-tombstone-trigger.txt`. With Vitest 2.1.9,
  forks, singleFork and no plugin, file a's `afterAll` deletes `gone.ts` and rewrites `keep.ts`; file b imports both.
  - Step 3 off and on give the same result: `gone.ts` fails with "Failed to load url ./gone" at resolve, before any
    `fetch`, and `keep.ts` is served at its old value by vite-node's own cache in both modes.
  - The step-3 record shows 0 tombstones, no flag, local 1 and rpc 7. `vitest run` has no watcher, so nothing
    invalidated.
  - The other way to reach the path is a cached result whose revalidation fails or loses its `id` with no
    invalidation. I found no 2.1.9 code path that does this: `fetchResult` answers from its cache by file path. So
    S3-F16 (the unit fixture) is the check.

**P-S3-A2: a second `--det-workers=2` run with step 3 off on rekey `apps/api` (`off-w2-2`), its hazard list compared
with `off-w2`'s (MEASURED).**
- Commands: `./rekey.sh run off-w2-2 step1 --det-workers=2` (wall 1717.6 s, exit 1), then `node hazards.js off-w2
  off-w2-2` and `node compare.js off-w2 off-w2-2`. The output is in `p-s3-a2.txt`.
- **Result: NOT EQUAL. The lanes' hazard list changes from run to run with step 3 off.**
  - off-w2 has 92 hazards (24 `6379`, 66 `tcp:example.invalid:443`, 2 `tcp:example.com:443`); off-w2-2 has 98 (24, 70,
    4). The re-run files differ too: 31 vs 32. Only off-w2 re-ran `webhook-scheduler-teardown`; only off-w2-2 re-ran
    `cancel-at-period-end` and `checkout-paypal-onetime`.
  - The 6 pairs only in off-w2 are all `<file> | test/webhook-scheduler-teardown.test.ts | shared-service |
    tcp:example.invalid:443`, with auth-lifecycle-outbox, credit-events, end-user-profile, lifecycle-webhooks,
    trial-eligibility-checkout and trial-lifecycle-events.
  - The 12 pairs only in off-w2-2:
    - 10 `test/checkout-paypal-onetime.test.ts` pairs on `tcp:example.invalid:443`, with billing-outbound-events,
      dunning, end-user-client-platform, external-billing-webhook, magic-link-race, onboarding-lifecycle,
      onboarding-skip, stripe-renewal-lifecycle, subscription-grant and unverified-account-claim;
    - 2 `test/cancel-at-period-end.test.ts` pairs on `tcp:example.com:443`, with end-user-erasure and
      unverified-operator-claim.
  - Those 10 checkout-paypal-onetime pairs are exactly the 10 pairs that on-w2 had and off-w2 lacked (12.4).
    `node hazards.js off-w2-2 on-w2`: nothing only in on-w2; only in off-w2-2 are the 2 cancel-at-period-end pairs.
  - Outcomes off-w2 vs off-w2-2: 564 of 4011 differ (off/on was 570); the trace body is not equal.
- **What this says (S3-A2's "not equal" branch).** The 92/96 difference of 12.4 is within what the lanes' hazard list
  does between two runs with nothing changed. It is a fact for the engine's lane rule, not step 3's: a hazard pair
  found in one run and missed in another is a file pair that ran concurrently unflagged, a path to a false green. Step
  3 stays off with lanes, as decided; the coordinator gives the lane rule an owner.
