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
