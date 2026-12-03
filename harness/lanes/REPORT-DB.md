# Database session: the service side of the method change (amendment 20261203)

Order: `new-brain/gstack/projects/Mircoguidetti-new-brain/specs/20261203-db-lanes-build.md`, as amended by
`specs/20261203-method-change-amendment.md` (section "Database session", new-brain main 8a87c58) and
`main-eng-review-block-a-step1-trip-20261203.md` sections 5 and 7. Branch `claude/db-lanes`, from `claude/release-1` at
`028dfbf65`. Step 0's report: `harness/lanes/REPORT-STEP0-rekey.md` (sent at 9f60689).

Machine for every MEASURED number: this container, 4 CPUs, Linux 6.18.44, root, dockerd 29.9.3 (rootful), `ipv6.disable=1`.

## What was built (the amendment's four bullets)

| Amendment item | File | Tests |
|---|---|---|
| The hook interface, unchanged | `runner/lanes/hooks.py`: byte-identical to `claude/m0-lanes` f7564d666 (`cmp` against `git show f7564d666:runner/lanes/hooks.py`) | (M0's) |
| Postgres fingerprint, `relfilenode` canonicalised (`jobstart` / `new`), and the plain one, both callable | `runner/lanes/pgfp.py` | `tests/test_lanes_pgfp.py`, 7 |
| Per-lane Redis/Valkey copy the D1 way, and its fingerprint (keys, types, `DUMP` payloads, TTL set or not) | `runner/lanes/valkeyfp.py`, `runner/lanes/services.py` | `tests/test_lanes_valkeyfp.py` 4, `tests/test_lanes_services.py` 7 |
| The engine proxy per lane and per service: byte hashes per connection and per hold interval, minus Postgres `BackendKeyData`; byte-transparent | `runner/lanes/svcproxy.py` | `tests/test_lanes_svcproxy.py`, 6 |
| What goes: D2's cross-lane writer rule, the per-hold fingerprint, the sequence counters, `pg:seq` | not in the build: `services.py` takes no fingerprint at a hold and its `verdicts()` is empty; the step-0 prototype's code (`harness/lanes/proto/`) and the fixtures stay where they were | |

### `services.py`: the hook (name `services`), as built

- `job_start`: per service, the copy after the setup steps. Postgres: `docker exec -u postgres <c> pg_basebackup -U
  <user> -D /tmp/fenvix-base -X stream -c fast`, `docker cp`, `chown` to the image's postgres uid/gid (read from the
  exported image's `/etc/passwd`), mode 700. Valkey/Redis: `docker exec <c> valkey-cli SAVE` (or `redis-cli`), `docker
  cp` of the server's own `dir`/`dbfilename`, `chown` to the image's valkey (or redis) user. The image root is exported
  once per image id and cached. The server's own arguments are taken from the container's process arguments after the
  server binary's name (the valkey image runs `tini -- docker-entrypoint.sh valkey-server`). Any failure:
  `HookStart.one_lane = "service copy failed: ..."`; a service kind with no copy: `one_lane` ("it would be a door").
  `ports` = the services' job ports.
- `lane_up`: per service, under `<lane store>/services/<kind>-<port>/` (never inside the lane root): an overlay of the
  image root and one of the copy, `proc`, a minimal `/dev`, then the image's own server as the image's user
  (`su-exec`/`gosu` when the image has one, else `setpriv`), entered into the lane's network namespace only
  (`nsenter --net -t <init_pid>`), **listening on no TCP port**: Postgres with `listen_addresses=''` and a unix socket
  in its private directory, Valkey with `--port 0 --unixsocket`. Then `svcproxy.py` in the lane's network namespace on
  `127.0.0.1:<job port>`, relaying to that socket. `LaneUp.pids` = the proxies, `LaneUp.paths` = the service
  directories. Not ready within 10 s: the pre hold returns `one_lane`, later holds `fail_closed`.
- `hold`: closes each proxy's interval and records `{service: [{conn, sha256, bytes}, ...]}` for the hold (also
  appended to `<lane store>/services/hashes.jsonl`). A stopped server: `one_lane`. Unreadable hashes: `fail_closed`.
- `fingerprints(lane)` and `byte_hashes(lane, hold)`: the boundary check's inputs. **These two are additions next to
  the contract, not changes to it**; how M0's engine calls them is not settled by either order (open item 1).
- `lane_down`: stops proxies and servers (Postgres SIGINT, Valkey SIGTERM, 10 s, then kill), lazy-unmounts, removes.
- `verdicts`: empty `HookVerdicts` (D2's writer rule is dropped).

Why the servers have no TCP port (a construction choice inside the amendment's text, not an exemption): with the proxy
as the only listener on the job's port, the lane's socket table shows only `LaneUp.pids` on the hook ports (R9-2's
first condition, unchanged), and a job process cannot reach the server except through the hashing proxy. The engine's
own fingerprint connections go to the unix socket directly, so they add no hashed bytes (tested).

## Tests: cards, failing first, passing

Every test carries `protects= / fails_when= / no_claim=` in its docstring. Failing on `028dfbf65` (a worktree of that
commit with the four test files copied in), command `python3 -m pytest -q tests/test_lanes_<x>.py`:

| File | On 028dfbf65 | On this branch |
|---|---|---|
| `test_lanes_svcproxy.py` | `1 error in 0.21s` (collection: `ModuleNotFoundError: lanes.svcproxy`) | 6 passed |
| `test_lanes_pgfp.py` | `7 failed in 14.14s` (`tests/test_lanes_pgfp.py:194: ModuleNotFoundError`) | 7 passed |
| `test_lanes_valkeyfp.py` | `1 failed, 3 errors in 0.88s` (`tests/test_lanes_valkeyfp.py:120: ModuleNotFoundError`) | 4 passed |
| `test_lanes_services.py` | `1 error in 0.24s` (collection: `runner/lanes/hooks.py` absent) | 7 passed |

All four on this branch: `24 passed in 129.79s` (MEASURED). The integration tests need root, dockerd, `nsenter`, `psql`
and the job images `postgres:16-alpine` and `valkey/valkey:8.1-alpine`; they skip without them.

Changes to tests during the build (each before its result was taken):
- `test_lanes_pgfp.py`: the first version compared two independently initialised servers; they differ in
  `pg_authid` (each `initdb` salts the SCRAM password hash at random). Lanes are copies of one service, so the fixture
  now builds one server, commits its data and starts copies of it (`base_image`). The assertions did not change.
- `test_lanes_services.py`: the job fixture now brings down every lane it brought up, so a failing test leaves no
  server, proxy, mount or container (a first failing run under `-x` had left them).
- `test_lanes_svcproxy.py`: a unix-socket upstream case was added with the unix upstream.

No existing file of the trunk changed: `git diff --name-only --diff-filter=M 028dfbf65 HEAD` is empty (78 added).
The trunk's existing node and runner suites were therefore not re-run for this build (acceptance 9: nothing to break).

## Probe P6 (trip section 7): per-lane Valkey on rekey shard 1's Redis files

Command (after `harness/lanes/proto/rekey_setup.sh all`): `python3 harness/lanes/proto/p6.py /srv/s0/p6
/srv/s0/step0/ser1 /srv/s0/step0/ser2 /srv/s0/step0/ser3`. Each of the 7 shard-1 files that mention Redis runs in a
lane of its own (fresh network namespace, the hook's private Postgres and Valkey behind the proxies, the step's
environment, `vrun.mjs` with no holds), one lane after the other on the job's checkout; results compared test by test
with step 0's 3 serial runs. Output (MEASURED, `harness/lanes/proto/p6-results/p6.json`):

```
job_start: 4.7 s, one_lane=None, ports=[5432, 6379]
test/analytics-cache.test.ts                     tests   6 differences 0 (lane_up 0.69 s, run 22.5 s, exit 0)
test/auth-email-recipient-cap.test.ts            tests  28 differences 0 (lane_up 0.81 s, run 31.8 s, exit 0)
test/error-contract.test.ts                      tests  31 differences 0 (lane_up 0.80 s, run 12.8 s, exit 0)
test/operator-sign-in-failure-events.test.ts     tests   2 differences 0 (lane_up 0.79 s, run 18.8 s, exit 0)
test/organization-role-cache-pubsub.test.ts      tests   4 differences 0 (lane_up 0.70 s, run 11.8 s, exit 0)
test/redis-stalled.test.ts                       tests   5 differences 0 (lane_up 0.74 s, run 26.1 s, exit 0)
test/webhook-endpoint-isolation.test.ts          tests  19 differences 0 (lane_up 0.72 s, run 23.5 s, exit 0)
P6: 7 files, 95 tests, 0 differences -> Redis copies hold on these files
```

The 18 tests that differed in step 0's lanes (`analytics-cache` 6, `redis-stalled` 5, `webhook-endpoint-isolation` 7)
are now equal to serial. The Valkey proxies carried bytes for exactly those three files (1, 3 and 1 connections;
151,078, 17,946 and 7,507 bytes); the other four files name Redis in their source but made no Redis call. Outcome fixed
in advance: no Redis file still differs, so Redis is not left as a door on these files. Limits: one lane at a time,
no overlay root, no sensor and no holds (the lanes' filesystem side is M0's builder).

## Steps that need root on the host or a rootful Docker daemon (coordinator, 2026-12-03)

- `mount` (overlay, proc, tmpfs, bind) and `umount` of the service directories; `chroot` into the image root;
  `nsenter --net` into the lane; `chown` of the copy to the image's uid: root on the host.
- Starting the server as root before it drops to the image's user (`su-exec`/`gosu`/`setpriv`): root.
- `docker exec`, `docker cp`, `docker create`/`export`, `docker inspect`: any daemon that runs the service. Under a
  rootless daemon the container's uid 70 (postgres) or 999 (valkey) maps to a subordinate uid on the host, so the
  copy's owner and the exported image's owners as seen from the host differ from what this build assumes. Not probed:
  this container's dockerd is rootful.

## Open items (written, not decided)

1. **How the boundary check reaches the services' state.** The interface (unchanged) has no call that returns a
   fingerprint or the byte hashes. The hook offers `fingerprints(lane)` and `byte_hashes(lane, hold)` next to the
   contract; M0's engine has to call them (or the coordinator amends the interface). Not decided here.
2. **The reset hold.** M2's boundary compares at F's reset hold (after the first test's `beforeEach`). The hook records
   byte hashes at every hold it is called for, so it needs the engine to call `hold` at the reset hold as well; a hold
   id for it is not named by either order.
3. **The fingerprint's dependency on the host's `psql`.** `pgfp.py` runs the host's `psql` (16.15 here) against the
   lane server's socket, as `fp2.sh` did. Production machines need a `psql`; an alternative is the image's own `psql`
   inside the chroot. Not decided.
4. **Authentication path in the lane.** The job's client reaches the lane server through the proxy and a unix socket,
   where the image's `pg_hba.conf` says `trust`; against the real service on GitHub (a docker-published port, a
   non-loopback peer) it goes through `scram-sha-256`. D1's TCP lane server had the same difference (`127.0.0.1 trust`).
   The bytes the job sees differ in the authentication messages only; both sides of a boundary check see the same.
5. Step 0's open items stand (`REPORT-STEP0-rekey.md` section 6), in particular the Vitest 2.1 `/tmp/<random>/ssr`
   cache written by the runner main (now the trip's M3c and probe P2, M0's) and the `nscd` socket connect in every file
   (M3a covers a connect that returns `ENOENT`).

## Not done in this report (and why)

- The original order's parts that the amendment drops (D2's per-hold fingerprint and counters, `pg:seq`, J8/J9 as
  tests of the build) were not built; their fixtures stay in new-brain.
- The original order's eligibility port (E1-E10, `read_workflow`, `find_address` from `ce63ef998`), the summary and
  declared limits (part B) and the wiring into `fenvix-run node` (part C) are not in this report: the amendment's list
  for this session names the service pieces only. They are next, unless the coordinator says otherwise.
- The closing measurement (acceptance 10) needs M0's lanes with the boundary check (`claude/m0-lanes`), not run here.


---

# Round 2: the hook interface amendment (new-brain main 4ecb0be, `specs/20261203-hook-interface-amendment.md`)

Commits: 990cb45 (points 1-4), 0cb44e8 (point 5). Same machine as above.

## What changed, point by point

| Point | Done | Where |
|---|---|---|
| 1. `fingerprints` and `byte_hashes` join the contract | the hook's two calls now return the contract's shapes: `fingerprints(lane) -> {"<kind>-<port>": digest}` (Postgres: the canonical form, every database plus the server part, `pgfp.digest`; Valkey: `valkeyfp.digest`), `byte_hashes(lane, hold) -> {"<kind>-<port>": [{conn, sha256, bytes}]}`, `{}` for a hold not recorded; service keys are `<kind>-<port>`. `fingerprints_detail(lane)` keeps the forms behind the digests (plain and canon, for P5). `runner/lanes/hooks.py` stays byte-identical to f7564d666 until M0 ships the amended file | `runner/lanes/services.py`, `pgfp.py`, `valkeyfp.py` |
| 2. Reset hold id `reset` | treated like any hold (nothing special in the hook); the byte-hash tests now take their hashes at `reset` | `tests/test_lanes_services.py` |
| 3. The image's own `psql` | `pgfp.Conn.psql` is required (no default client); the hook runs `chroot <service root> /usr/bin/env -i LANG=C.UTF-8 <image psql>` on the server's socket, with the password in the connection URI; an image with no `psql` (looked for at `/usr/local/bin/psql`, `/usr/bin/psql`, `/usr/lib/postgresql/*/bin/psql`): `HookStart.one_lane` "the image has no psql of its own" | `pgfp.py`, `services.py` |
| 4. The lane authenticates as the service does | Postgres: the engine reads the service's credentials from the container (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`), finds the first `host`/`hostnossl` line of the copy's `pg_hba.conf` that matches the job's database, user and address (the service network's gateway: 172.17.0.1 here, the `client_addr` the service records for the job), and gives its method to every `local` line of the copy (here `scram-sha-256`). No matching line, a `pg_hba.conf` outside the data directory, or no gateway: `one_lane`. Valkey: the copy is taken with the job's password when the service has one (a `SAVE` answered `NOAUTH` with no password known: `one_lane`); the service's `ACL LIST` is re-applied to the lane server with `ACL SETUSER <user> reset <rules>`, the default user last, on the server's private socket before the proxy opens; the engine's fingerprint authenticates with the same password | `services.py`, `valkeyfp.py` |
| 5. Rootless Docker | probed: below | `harness/lanes/proto/rootless_probe.sh`, `rootless-probe.txt` |

## Tests

New: `test_digest_is_one_string_for_the_contract` (pgfp), `test_lane_authenticates_as_the_service_does`,
`test_valkey_password_is_enforced_in_the_lane`, `test_image_without_psql_runs_in_one_lane`,
`test_scram_sessions_hash_differently` (services). Changed (each on its own line, with the reason):
- `test_lanes_pgfp.py`: every connection uses the image's own `psql` (here `docker exec <server> psql`), as point 3 says.
- `test_lanes_services.py` (contract keys): `postgres:5432` -> `postgres-5432`, `valkey:6379` -> `valkey-6379`, and
  `fingerprints` compared as digests (point 1).
- `test_lanes_services.py` (credentials): the hook reads the Postgres credentials from the container; the Valkey
  password is handed to the hook as the job's `REDIS_URL` would (point 4).
- `test_hold_records_byte_hashes_equal_for_equal_sessions`: it now takes its hashes at the `reset` hold (point 2), and
  its service authenticates TCP clients with a cleartext password (`POSTGRES_HOST_AUTH_METHOD=password`) instead of the
  image's default `scram-sha-256`. Reason: with point 4, the lane uses the service's method, and both SCRAM (server nonce
  and signature) and md5 (salt) put a value that is random per connection into the bytes the service sends, so two
  equal sessions cannot hash equal under M2's rule ("minus BackendKeyData" only). The case GitHub's image actually
  gives is kept as its own test (`test_scram_sessions_hash_differently`: Postgres hashes differ, Valkey's are equal,
  byte counts equal). **This is open item A below, for the coordinator.**

Failing first, against the previous build (a worktree of d7f9351 with the two changed test files copied in):
`18 failed, 1 passed in 149.08s` (the one passing is `test_copy_failure_runs_the_job_in_one_lane`, unchanged in
meaning). On 990cb45: `29 passed in 263.06s` for all four files (MEASURED), nothing left behind (0 containers, 0
mounts).

## Point 5: rootless Docker, MEASURED in this container

`dockerd-rootless.sh` 29.9.3 (`docker-ce-rootless-extras`, `uidmap`, `slirp4netns` installed) as the user `fenvix`
(uid 1002, subordinate ids 165536-231071). Two things this container lacked, named as the order asks:
- `/dev/net/tun` is mode 600 (root only): rootlesskit's slirp4netns cannot open it ("open: Permission denied"). A
  normal host has it 666; for the probe it was set to 666 and put back to 600 afterwards.
- RootlessKit's `host` network driver is refused by the wrapper ("Unsupported RootlessKit network driver: host").

Then the daemon ran (`docker info`: `name=rootless`, overlayfs). What the hook's copy steps give under it
(`rootless-probe.txt`):

| Step | Rootful (this container's dockerd, above) | Rootless |
|---|---|---|
| Service processes as the host sees them | uid 70 (postgres), 999 (valkey) | uid 165605 (postgres = 165536 + 70 - 1), 166534 (valkey) |
| `docker exec -u postgres <c> pg_basebackup ...` | works | works |
| `docker cp` of the copy, CLI as root | owner kept: 70:70 | **owner 0:0** |
| `docker cp`, CLI as `fenvix` | (not tried) | owner 1002:1002 |
| the hook's `chown -R 70:70` + `chmod 700` of the copy | works as root | works as root; **as `fenvix`: "Operation not permitted"** |
| image export, untarred with `--numeric-owner` | container uids kept | as root: container uids kept (70:70, 0:0); as `fenvix`: everything 1002:1002 |
| the job's address as the service sees it (`pg_hba` rule, point 4) | 172.17.0.1 | 172.17.0.1 (same) |

What this means for the hook as built: with the engine running as **root on the host**, a rootless daemon changes
nothing that matters: the copy arrives as 0:0 and the hook's `chown` to the image's uid fixes it, the exported root
keeps the image's uids, and the lane server (not a container) runs as the image's uid on the host. With the engine
running as the **job user** (`fenvix`, no root), the hook cannot work as built: no `chown` to uid 70, and no `mount`,
`chroot` or `nsenter` either. It would need a user namespace mapping (as rootlesskit does), which is not built or
probed. Who the engine runs as on block D's machine is not settled by the orders I have.

## Open items after round 2 (written, not decided)

A. **SCRAM and md5 against the byte hash.** M2 hashes everything the service sends minus `BackendKeyData`. With point
   4 the lane uses the service's authentication, and on GitHub's Postgres image that is `scram-sha-256`: its
   server-first message carries a random nonce and its server-final message a signature over the nonces, so every
   Postgres connection hashes differently and every boundary on such a job fails (speed only: the boundary falls back
   to the serial path). Leaving the SCRAM exchange (`R` messages of types 10, 11, 12) or md5's salt (`R` type 5) out of
   the hash would be an exemption; M0's prototype proxy kept such a hash as a diagnostic only. Not decided here.
B. **Who the engine runs as under rootless Docker** (point 5 above).
C. A `pg_hba` address column that is a host name, `samehost` or `samenet` does not match in the hook's rule (the job
   then runs in one lane when no other line matches): fail-closed, speed only.

---

# Round 3: the parts listed as next (eligibility, summary, registration) and the step-1 facts

Commit 2342908 (code) and the commit of this section. Same machine.

## Eligibility E1-E10 (`runner/lanes/eligible.py`)

Ported from `ce63ef998` `runner/dblanes.py`: the YAML reader (`yaml_load`, verbatim, :209-410), `read_workflow` (:420),
`_url_parts`, `_points`, `find_address` (:480-540, verbatim), `eligible` (:825) and E10 (review :542-547). What differs
from v1, each from a later text that wins:
- **E2** reads services as M2 does: exactly one Postgres service (v1's S1) and any number of Redis/Valkey services; any
  other kind is "no" ("it would have no copy (a door)"). v1 said "exactly one stateful service, Postgres".
- **E4, E5, E8, E9** run through the service image's own `psql` (`docker exec <service> psql`, the job's credentials),
  and **E6** becomes "the service image has psql" (hook interface amendment point 3: never the host's client).
- **E7** keeps v1's discovery (`docker ps --filter publish=<port> --filter ancestor=<image>`, exactly one) for every
  service, to hand the containers to the hook; v1's log reading (R8) is not ported (the order: do not port R10's
  footprint).
- `redis_password(env, svc)`: the job's Redis password from its `redis://` URL, for the hook's copy (point 4).

`runner/lanes/register.py` `services_hooks(env, runner, workers, project, cache_dir)`: no service declared: no hook;
eligible: `[ServicesHook]` over the services E7 found; any other "no": a `ServicesHook` whose `job_start` gives
`one_lane` with the E reason. **The call site in `fenvix-run node` does not exist yet**: M0's lane runner on
`claude/m0-lanes` (15a45d8) has `HookSet` but nothing in `runner/fenvix-run` calls hooks. Part C's wiring and every
Vitest end-to-end test wait for it (order step 1 item 8).

## Summary and declared limits (order part B)

`services.declared_limits()`: Q1 (row order without `ORDER BY`), D5's sizes after rows were removed (with S4's list of
size functions), S4's planner statistics after `ANALYZE` or autovacuum, and the amendment's relfilenode limit.
`ServicesHook.summary()`: the one-lane reason when there is one, the services (key, kind, container), the declared
limits. The order's "number of database files that are table writers or sequence writers" is not in it: M2 dropped
D2's writer rule, so the hook no longer computes table writers.

## Tests

`tests/test_lanes_eligible.py` (25) and `tests/test_lanes_summary.py` (4), each with its card. Failing first: on the
previous commit 4435936 (worktree, the two files and `tests/fixtures/lanes` copied in): `29 failed in 12.64s`. On
2342908, the whole new suite (six files): `58 passed in 288.66s`, 0 containers and 0 mounts left (MEASURED).
Changes to v1's fixtures, each with its reason:
- `tests/fixtures/lanes/workflows/*.yml` are v1's `tests/fixtures/dblanes/workflows/` with `image: postgres:16` ->
  `postgres:16-alpine` (the image this machine has; E7 finds containers by image);
- `pg_redis.yml` now expects yes (M2 copies Redis/Valkey; v1 expected E2 no), with `@RPORT@` for the Redis port;
- new: `pg_mysql.yml` (a kind with no copy: no) and `two_pg.yml` (two Postgres services: no).
- v1's `tests/dblanes_pg.py` cluster with a `docker` stand-in is not ported: the tests use real service containers
  through dockerd.

## Step 1 facts (order step 1 items 1-3)

**Docker prerequisites, J7 and J8 unchanged** (`d1docker/` copied to `/srv/d1docker`, run as `./j7_1_service.sh;
./j7_2_copy.sh; ./j7_3_image.sh; ./j7_lanes.sh; ./j8_run.sh; docker rm -f fxsvc`; output
`harness/lanes/proto/step1/j7-j8-run.out`). The first run failed because the scripts expect `/srv/fx` to exist (the
brain container had it): `invalid output path: directory "/srv/fx" does not exist`; with `mkdir -p /srv/fx` the
unchanged scripts ran. MEASURED against the plan's numbers (`d1docker/RESULTS.md`):

| | Plan (brain container) | Here |
|---|---|---|
| service ready | 1085 ms | 1469 ms |
| `pg_basebackup` in the container | 443 ms | 884 ms |
| `docker cp` | 273 ms | 480 ms |
| image export | 4056 ms | 4499 ms |
| lane server exec -> accepts, two lanes at once | 105 / 105 ms | 136 / 137 ms |
| fast stop | 12 ms | 14 / 13 ms |
| lane 1's row and role invisible to lane 2 and to the service | yes | yes |
| copy checksum before / after (files+meta, content, files) | unchanged, 1271 files | unchanged (`424bcf585d425b6d`, `c454fac18dfd9e49`), 1271 files |
| J8 a, b: prepared transaction and slot change `server`, back after commit/drop | `facfc31a8a18` -> `992bf3af1720` / `047e1263c88e` -> back | the same three hashes |
| J8 c: counter deltas (read last_value, nextval, table only, default insert) | 1, 1, 0, 1 at 0 / 0.2 / 1 s | 1, 1, 0, 1 at 0 / 0.2 / 1 s |
| J8 d: rolled-back insert changes only the sequence line | yes | yes (`t_id_seq 19true` -> `20true`) |
| whole `fp2.sh` | 416-464 ms | 627-649 ms |

**IPv6 (item 2):** `grep -o 'ipv6.disable=[0-9]' /proc/cmdline` -> `ipv6.disable=1`; `socket(AF_INET6)` -> `[Errno 97]
Address family not supported by protocol`; `/proc/sys/net/ipv6` absent. The blocker stands: `::1` is UNKNOWN on this
machine, and the lane servers listen on unix sockets only behind the proxy on `127.0.0.1` (no `::1` listener).

**Eligibility of the database set with the ported reader (items 1 and 3)**, read on fresh clones:

| Project (commit) | Job | Services | Verdict | Command |
|---|---|---|---|---|
| rekey-dev/rekey (`7e6f8561`) | `api-test` ("API tests (1/4)") | `postgres:16-alpine`, `valkey/valkey:8.1-alpine` | **no: E2 "job api-test is matrix-expanded"** (the 4-shard matrix) and **E10 "Vitest 2.1.9 has no worker-stop signal"** | `eligible(env, 'vitest', 2, apps/api)` with the job's GitHub variables |
| plur-ai/plur (`e1d33f3`) | `test` | `pgvector/pgvector:pg16` | **no: E2 "job test is matrix-expanded"** (`node-version: [22, 24, 26]`) | `read_workflow` on `ci.yml` |
| plur-ai/plur | `smoke-packaged` | `pgvector/pgvector:pg16` | E2 yes; Vitest 4.1.1 in the lockfile (E10 yes); the job runs `scripts/smoke-release.sh`, not the test suite | as above |
| getyak/capir (`41150c3`) | `web`, `backend` | `postgres:18-alpine` | **no: E5** (Postgres 18; 16 only). Per the order: reported and dropped, not adapted | `read_workflow` on `ci.yml`; image tag read from the workflow (DECLARED by the workflow, not started) |

backenly's repository is not in the order with a name I can clone; not checked.

## Open items after round 3 (written, not decided)

D. **The ported E1-E10 make the whole database set ineligible.** E2's "matrix-expanded: no" removes rekey's sharded
   job and plur's Node-version matrix (v1 read a matrix as a risk that services vary per entry; in both jobs the
   matrix does not touch `services:`). E10 ("Vitest below 4") removes rekey; it guarded v1's worker-stop measurement,
   which the new method replaces (order step 1 item 6). E7-E9 likewise serve v1's log-based footprint, which is not
   ported; they only cost eligibility. As ported, every "no" is on the conservative side (correctness holds, speed is
   lost). Whether E2, E7-E10 stay as written is for the coordinator.
E. Part C's call site waits for M0's lane runner to call hooks (`claude/m0-lanes` 15a45d8 has `HookSet`, no caller).

---

# Round 4: hook interface amendment sections 7-9 (new-brain main c328243)

Commits: af1b471 (point 7), 4d63bc8 (point 8). Same machine.

## Point 7: SCRAM and md5 in the byte hash

`runner/lanes/svcproxy.py` `_canon_auth`: in the hashed copy of the server's stream (the relay is untouched: the job
receives every byte as sent), `AuthenticationSASLContinue` (R 11) has its nonce's server part replaced by `S`s and its
salt by `A`s, `AuthenticationSASLFinal` (R 12) its server signature by `V`s, `AuthenticationMD5Password` (R 5) its salt
by four zero bytes, each the same length. The message types, the mechanism list (R 10), the iteration count,
`AuthenticationOk`, any `ErrorResponse` and every later byte are hashed as sent. Declared next to D5
(`services.declared_limits()`, with point 9's `pg_hba` line).

**Where the text and its own test disagreed, and what was done (for the coordinator to confirm or reverse).** The
amendment names "the server nonce part after the client's nonce". But the server's first message also echoes the
client's nonce, which the job's driver (libpq, Prisma) draws at random on every connection; with only the server part
replaced, two equal SCRAM sessions still hash differently, and the test the amendment requires ("two equal SCRAM
sessions hash equal") and the restored `test_hold_records_byte_hashes_equal_for_equal_sessions` on scram-sha-256
cannot pass. So the echo is replaced too (`C`s), **only when it is byte for byte the nonce the client sent** in its
`SASLInitialResponse` (the proxy reads the client's side for that one value). A server that echoes anything else is
hashed as sent (fail-closed; `test_scram_echo_that_is_not_the_clients_nonce_stays_hashed`). The echoed value is the
job's own input reflected, not information from the service.

Tests (cards in the files), failing first against 10f18bd (worktree with the new test files): `5 failed, 3 passed`.
The 5 failing: `test_two_equal_scram_sessions_hash_equal`, `test_scram_echo_that_is_not_the_clients_nonce_stays_hashed`,
`test_md5_salt_canonicalised_outcome_kept`, `test_declared_limits_d5_and_relfilenode` (the new limit line), and
`test_hold_records_byte_hashes_equal_for_equal_sessions` (back on the image's default scram-sha-256, as asked). The 3
passing before are the guards that must pass before and after: `test_scram_refused_versus_accepted_differ` (the
must-fail case), `test_scram_iteration_count_stays_hashed`, and the integration `test_refused_password_hashes_differently_from_accepted`
(real psql, a wrong password in one lane). Changed: `test_scram_sessions_hash_differently` (round 2) is removed; it
recorded the behaviour point 7 replaces, and the refused-vs-accepted integration test takes its place. After:
`test_lanes_svcproxy.py` 11 passed, `test_lanes_summary.py` 4 passed, the two scram integration tests 2 passed.

## Point 8: the hook's whole cycle as the job user in a user namespace

`harness/lanes/proto/userns_probe.sh` + `userns_probe.py`, output `userns-probe.txt`. Machine setup as root (as point
5): `/dev/net/tun` mode 666 for the probe (put back to 600 after), `fenvix`'s rootless dockerd, the job images loaded.
Then nothing as root: as `fenvix`, the job's services under the rootless daemon and the setup steps, then
`unshare --map-root-user --map-users=1:165536:65536 --map-groups=1:165536:65536 --mount --pid --fork --mount-proc`
(`uid_map`: `0 1002 1 | 1 165536 65536`, the rootless Docker mapping) running the services hook. MEASURED:

```
STEP job_start (copy, image root)       OK     4782 ms  HookStart(one_lane=None, ports={55432, 56379})
STEP lane_up (overlays, server, proxy)  OK     1513 ms  LaneUp(pids={284, 301}, paths={.../postgres-55432, .../valkey-56379})
STEP hold pre                           OK        2 ms
STEP job query through the proxy        OK      101 ms  setup
STEP job write in the lane              OK       55 ms  2
STEP job Valkey read through the proxy  OK       32 ms  b'yes'
STEP hold reset (byte hashes)           OK        1 ms  {'postgres-55432': [two connections], 'valkey-56379': [...]}
STEP fingerprints                       OK      573 ms  {'postgres-55432': 'a48a9d72...', 'valkey-56379': 'aef2b369...'}
STEP server and copy owners             OK        0 ms  uid 70 in the namespace (host 165605 by the mapping, DERIVED from uid_map)
STEP lane_down                          OK      372 ms
RESULT: the whole cycle ran as the job user
```

Every piece of the hook ran there: `docker exec`/`docker cp`/`docker export` against the rootless daemon, `chown` to
the image's uid, overlay/proc/tmpfs/bind mounts, `chroot`, the image's `su-exec`, `nsenter --net`, the proxies. No
piece had to be stopped. Two runs failed first, both in the probe's own construction, not the hook: the probe's
namespace had no `--mount-proc` (`nsenter: cannot open /proc/168/ns/net`), and the first version lost the server's log
at `lane_down` (fixed by printing it first). What this container still needed from root: `/dev/net/tun` readable by the
job user (rootless Docker's slirp4netns; point 5) and starting `fenvix`'s rootless dockerd; both are machine setup
(block C/D), not the engine. The lanes' own namespaces, mounts and sensor under the same user namespace are M0's probe.

## Point 9

As built: a `pg_hba` address that is a host name, `samehost` or `samenet` matches nothing; with no other matching
line the job runs in one lane and the summary's `one_lane` names it; the declared limits say so.

## Next (unchanged list)

The order's remaining items need M0's lanes calling hooks (part C's call site, step 1 items 4-per-lane, 5, 6, the
Vitest end-to-end fixture, acceptance 5 and 10), except step 1 item 7 (R9-2 counter-fixtures DB1-DB4 and DBPRE with
the real hook on the probe builder), which is next here.

---

# Round 5: hook interface amendment section 10 and the eligibility table (new-brain main b589987)

Commit 3431afb (code and tests) and this section's commit. Same machine.

## Section 10, as built (`runner/lanes/eligible.py`)

- **E2:** a matrix-expanded job is read when its `services:` block holds no `${{ }}` expression; one that reads the
  matrix is still no ("its services read the matrix"). A `strategy` that is not a mapping is no.
- **E3:** "the addresses name N databases" is gone; every database the addresses name must exist and be connectable;
  the other E3 rules (pointing at the service, naming a database, one set of credentials, a user) are v1's.
- **E5:** majors 16, 17 and 18 (`160000 <= server_version_num < 190000`), read live from the service.
- **E7:** unchanged. **E8, E9, E10:** removed (and the unused `LOG_MIN_OK`).
- **A fix the new images needed:** the services hook started the lane server with a fixed `PATH`; the Debian
  `pgvector/pgvector:pg16` image keeps `postgres` in `/usr/lib/postgresql/16/bin`, so its lane server did not start
  (`error: exec: "postgres": executable file not found in $PATH`). The server now runs with the image's own `PATH`
  (from the container's environment). Postgres 18's new data directory (`PGDATA=/var/lib/postgresql/18/docker`) needed
  nothing: the hook passes `-D` explicitly.

## Tests

Changed (each on its own line, with the reason):
- `test_e2_no`: `matrix.yml` -> `matrix_services.yml` (new fixture: the service image reads `${{ matrix.pg }}`); a
  matrix job with fixed services is now yes (`test_e2_matrix_with_fixed_services`, new).
- `test_e3_address_rules`: two databases on the service are now accepted (was "2 databases" refused).
- `test_e5_server_major`: 170002 and 180001 now accepted, 190000 added as refused.
- `test_e10_vitest_version` and `test_e10_unreadable_version` -> `test_e10_dropped` (Vitest 2, 3 and an unreadable
  version are not refused by E10).
- `test_e8_track_counts_in_a_settings_row` and `test_e9_role_setting` -> `test_e8_e9_dropped` (eligible with both
  settings rows and Vitest 2); `test_e9_log_min_messages_fatal` -> `test_e9_log_min_messages_fatal_dropped` (eligible).
- `test_lanes_summary.py::test_register_ineligible_job_runs_in_one_lane`: its "no" was E10 (Vitest 3.2.7); now E1
  (one lane), since E10 is gone.
- New: `test_eligible_per_image` (eligible, live, on `postgres:16-alpine`, `17-alpine`, `18-alpine`,
  `pgvector/pgvector:pg16`); `tests/test_lanes_versions.py::test_cycle_per_image` (the hook's whole cycle on each of the
  four images: copy, privacy, wrong and right password, equal SCRAM sessions hash equal, fingerprints plain and canonical
  equal after equal work and different otherwise, `lane_down` leaves no mount); `test_lanes_pgfp.py`'s seven service
  tests now run on each of the four images (`base_image` parametrized).

Failing first: `test_lanes_eligible.py` before the code: `11 failed, 17 passed` (the 11: the matrix, E3, E10, E8/E9
cases, E5 at 17 and 18, and `test_eligible_per_image` on all four images). `test_cycle_per_image[pgvector/pgvector:pg16]`
failed before the PATH fix (`server postgres-5432 exited with 1`); the other three images passed at once. The
fingerprint module's tests on 17, 18 and pgvector passed at once (no code change was needed for them). After:
`test_lanes_pgfp.py` `29 passed in 228.89s`; the other six new-test files `62 passed in 259.90s`; 0 containers left.
The E5 evidence the amendment asks for is these two files: every accepted major passes the copy, fingerprint (plain and
canonical) and byte-hash tests on its official image.

## The eligibility table, live (`harness/lanes/proto/elig_table.py`, `step1/eligibility-table.json`)

Each job's services started as its workflow declares them (`docker run` with the workflow's image, env and ports), the
job's GitHub variables, its test step's environment, then `eligible(env, 'vitest', 2, <checkout>)`. MEASURED here:

| Project (commit) | Job | Matrix | Services | Databases the step names | Verdict |
|---|---|---|---|---|---|
| rekey-dev/rekey (`7e6f8561`) | `api-test` (step "Run API tests") | `shard: [1,2,3,4]`, services fixed | `postgres:16-alpine`, `valkey/valkey:8.1-alpine` | `rekey_test` (made by the job's own setup step, replayed) | **eligible**; services found: postgres 5432, valkey 6379 |
| plur-ai/plur (`e1d33f3`) | `test` (step `pnpm test`) | `node-version: [22,24,26]`, services fixed | `pgvector/pgvector:pg16` | `plur_test` (the service's own `POSTGRES_DB`) | **eligible** |
| getyak/capir (`41150c3`) | `web` (step "Verify staged password recovery in real Next and Chromium") | none | `postgres:18-alpine` | `get350_next_protocol_ci` (`POSTGRES_DB`) | **eligible** |
| getyak/capir | `backend` (step "Verify capir authorization and test provisioning with PostgreSQL") | none | `postgres:18-alpine` | `lab_regression_ci` (`POSTGRES_DB`), `capir_test_ci` | **eligible** |

Limits of the table: capir's `capir_test_ci` does not exist until the job's earlier steps create it; the table created
it (standing in for those steps, DECLARED by the step's URL, not replayed). capir's jobs run many test steps with
different URLs; one step per job is shown. Eligibility is not the Vitest lane check (M0's M5).

## Next

Step 1 item 7 (DB1-DB4, DBPRE, GAPDB, TDNDB with the real hook on the probe builder): built (ae4ed71, in progress),
run next.

---

# Round 6: step 1 item 7 (the R9-2 counter-fixtures and round 7's database cases, with the real hook)

Commits e6e79b7 (runner) and this section's. Same machine. Records: `harness/lanes/proto/step1/item7/` (`verdicts.txt`
and one log per case).

## How it ran

The probe lane builder (`r2/` copied to `harness/lanes/proto/r9db/`) with DBSIM replaced by the real services hook, as
the order says: `hookd.py` (on the host, outside every lane, the engine's own mount namespace) holds one `ServicesHook`
on the job's Postgres service (`postgres:16-alpine` on 127.0.0.1:5433, table `rows`); each lane's `run_lane.sh` asks it
for `lane_up` (naming its own network namespace by its host pid), for `hold` at every hold (which also writes the hook's
fingerprint to `N/fp-<hold>.txt`, read by analyze7's table-writer check), and `lane_down`. The lane servers and proxies
are the daemon's children: outside the lane's pid namespace and the job's tree. The serial reference lane (WJ shape)
uses the real service. The fixtures and the runner main reach the database in their Postgres form, `psql` (a child
process) in place of the HTTP read (`fx/pgq.js`); DB3 keeps its own listener (its point is the address). Analysis:
`analyze7fp.py` = `r2/analyze7.py` + the fixed patch FP-1/FP-2 (reading the runner's handed hash, `_handed-<id>`). Each
case is `r2/rerun11.sh`'s database run with its variables, via `r9db/runall.sh`.

The hook holds R9-2's first condition: at every hold the lane's socket table (`ss -tuanpH` in the lane) shows only the
proxy (`python3`, pid 12062 in case `db`, outside the job's tree) listening on 5433 (`db-lane1-ss-pre.txt`).

## Verdicts (MEASURED), against the order and against the brain's own runs of the same cases (`r2/r11-iso-*.txt`, DBSIM)

| Case | Expected (order item 7 / FP-1) | Brain (analyze8, DBSIM) | Here (real hook, Postgres form) |
|---|---|---|---|
| db: DB1, DB4 | PROVEN, equal to serial | PROVEN | **UNPROVEN**, only cause `door: connect unix /var/run/nscd/socket (R9-1)`; results equal to serial |
| db: DB2 (UDP bind on the port) | UNPROVEN | UNPROVEN | UNPROVEN: "a job bind to port 5433 since hold pre (R9-2)" |
| db: DB3 (127.0.0.2) | UNPROVEN | UNPROVEN | UNPROVEN: "address 127.0.0.2 is not one the lane server listens on (R9-2)" |
| dbpre: DB1 under DBPRE | UNPROVEN | UNPROVEN | UNPROVEN: "port not held only by the lane server at hold pre (R9-2)" |
| gapdb (GAPDB=1) | JOB -> WJ (FP-1) | WJ (handed payload) | WJ (FP-1: handed context, and the gap's network calls) |
| gapctl (its control) | item 7: "PROVEN" | **WJ** (handed payload) | WJ (as the brain) |
| gapw (GAPDBW=GJ) | JOB -> WJ | (lanes in r10; R10-5) | WJ (FP-1) |
| gapwctl | lanes | lanes, all PROVEN | lanes; GJ, GY PROVEN; DB1 UNPROVEN by the nscd door only |
| tdndb | JOB -> WJ | WJ | WJ (R10-2: a hook-port connect in the teardown while the other lane has a database file; FP-1) |
| gaponce, inonce | JOB -> WJ | WJ | WJ (FP-1) |
| gaponcectl | (not named) | WJ (handed payload) | WJ (as the brain) |

Two differences from the order's expectations, each with its cause, for the coordinator (a different verdict stops
the closing measurement, as item 7 says):
1. **The nscd door.** The Postgres-form client is `psql`; libpq looks up the OS user, and glibc first connects to
   `/var/run/nscd/socket` (ENOENT here). Under `analyze7`'s R9-1 every `AF_UNIX` connect in a file window is a door, so
   every file that runs `psql` is UNPROVEN, and a lane-persistent `psql` (the runner main's gap reads) also triggers
   FP-1's network rule. The same connect showed in every rekey file in step 0. This is exactly the method change's
   M3a (an `AF_UNIX` connect that returns `ENOENT` is a lookup of its path, not a door), which is M0's analysis
   (`claude/m0-lanes`), not `analyze7`; the r2 sensor does not record a connect's return value, so it cannot be applied
   here. With M3a, DB1 and DB4 would have no other cause (the R9-2 checks passed). Re-run on M0's builder when it
   lands, as item 7 says.
2. **gapctl.** Item 7 expects the control PROVEN; under the fixed patch (FP-1's third trigger: what the runner main
   hands a file differs from the pre hold) it goes to WJ, here and in the brain's own run. The founder's order (the
   fixed patch) wins over item 7's text; written, not decided.

## Next

What is left of the order waits for M0's lane runner calling hooks (part C, the per-lane parts of items 4-6, the
`vitest-pg` fixture, acceptance 5 and 10). Item 7 again on M0's builder when it is there.
