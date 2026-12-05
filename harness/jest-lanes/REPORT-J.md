# REPORT-J: Jest lanes (block J)

Branch `claude/block-j`, from `claude/exam-machine` at `0404410`. Every number is MEASURED (command and what it
ran on), DECLARED (source) or UNKNOWN. Machine for every MEASURED number unless stated: this container, 4 CPUs,
15 GiB, Linux 6.18, Node 22.23.5 (`/opt/node22`), jest 30.5.2 and unrs 1.13.0 from `node/node_modules`.

## J-1: the stale Jest 30 refusal, and unrs pinned to its audited version

### What changed

1. `node/src/jest/cli.js`: the default-lane refusal for Jest 30 ("Jest 30 loads its native module resolver in
   each worker outside any test...") is removed. It was stale since the audit of `@unrs/resolver`
   (docs/NATIVE-AUDITS.md, commit 96e434ff2).
2. `crates/detpy-core/src/provable.rs`: `@unrs/resolver-binding-*` moved from the path-only list
   (`NODE_AUDITED_NATIVE`, which accepted any version) to `NODE_AUDITED_NATIVE_VERSIONED`, which accepts it only
   when the `package.json` of the binding's own package says `1.13.0`. Any other version, a missing
   `package.json` or one without a version is NOT audited, so the run is NOT PROVEN. The innermost package of
   the path is the one read (pnpm store layout). The table is in the surface digest.
3. `node/src/provable.js`: **a false green found and closed on the way.** In band (`--det-workers=1`) Jest loads
   the resolver in the main process *before* the sensor is installed, so the dlopen wrapper never saw it, and an
   unaudited unrs came out IDENTICAL. The sensor now judges, at start, the addons already loaded: in the main
   thread every `.node` shared object of the process report (`process.report.getReport().sharedObjects`), in a
   worker thread the `.node` entries of that thread's own module cache (the process report there also lists
   what the MAIN thread loaded -- Vitest's threads pool has rolldown's binding -- which a worker's JavaScript can
   only reach through a dlopen of its own, which the wrapper sees). A report that cannot be taken marks the run.
   Declared residual: a direct `process.dlopen` (not through `require`) made in a worker THREAD before the
   sensor starts is not seen; only the runner's worker bootstrap and the engine run there before it.
4. Docs: `docs/LIMITS.md` P6 closed (and P5's "not the default" sentence corrected: lanes are now the Jest
   default), `docs/NATIVE-AUDITS.md` states that the version is enforced.

### Tests

`node/test/jest30-unrs-audit.test.js` (8 files, 24 tests, two runs per case, `fenvix verify` on the pair):

| case | verdict | label |
|---|---|---|
| jest 30.5.2 + unrs 1.13.0, `--det-workers=4` | `IDENTICAL`, `covered by Level 0: 24`, `not proven: 0` | MEASURED |
| same, default lane count | no `parallel refused` line, runs in lanes | MEASURED |
| jest 30.5.2 + unrs 1.11.1 (npm, `overrides`), `--det-workers=4` | `NOT PROVEN` 24/24, reason `native:.../@unrs/resolver-binding-linux-x64-gnu/resolver.linux-x64-gnu.node` | MEASURED |
| jest 30.5.2 + unrs 1.11.1, `--det-workers=1` (in band) | before fix 3: `IDENTICAL`, `covered by Level 0: 24` (**false green**); after: `NOT PROVEN`, `reasons: native=24` | MEASURED |

Command: `cd node && node --test test/jest30-unrs-audit.test.js` -> `# pass 2 # fail 0` (16 s).
Red before green: with the core change stashed (path match, any version) the unaudited case fails
(`not ok 1 - jest 30.5.2 + an unaudited unrs (1.11.1) is NOT PROVEN`), MEASURED.
`cargo test -p detpy-core --lib` -> 203 passed, 0 failed (new: `the_unrs_resolver_is_audited_only_at_the_measured_version`).

No over-refusal from fix 3 on Vitest 5.1 (4 files, two runs each, `fenvix verify`): `--pool=threads`
IDENTICAL, `--pool=forks` IDENTICAL, MEASURED. (The first version of fix 3 used the process report in every
thread and made `--pool=threads` NOT PROVEN with `native:.../@rolldown/binding-linux-x64-gnu/...`: a false red,
fixed before commit.)

`node/test/parallel-p041.test.js` now expects Jest's default to be lanes (no refusal line).

Regressions, MEASURED (`node --test --test-concurrency=1 test/<file>`, this container, after all J-1 changes):
`parallel-p041` 38/38 pass, `native-work` 5/5, `runners-p041` 23/23, `cache-p041` 36/36 (after updating G-1586: it asserted the per-file refusal of a DEFAULT Jest run, which is now lanes; it now pins `--det-workers=1` for the per-file reason and also checks the project-level refusal in lanes: never reused, and a change fails the cached run like a fresh one; before the update it failed 1 of 36).
The whole `node/test` suite was not run here (UNKNOWN beyond these files); CI runs `parallel-p041` and the J-1 test
on every Node of the matrix.

## J-2: the Node 20 audit -- BLOCKED here, moved to CI

**Status: node20 is NOT yet in `AUDITED_RUNTIMES`.** The order is: diff the surface, then add. The diff that counts
is MEASURED on a running Node 20, and I could not run one in this container:

- Node 20.20.2 was downloaded from nodejs.org and its sha256 checked against `SHASUMS256.txt` (MEASURED: both
  `df770b2a6f130ed8627c9782c988fda9669fa23898329a61a871e32f965e007d`). Extracting and running it, and then
  `nvm install 20.20.2` (`/opt/nvm`, which checks the same sums), were both refused by this session's permission
  classifier ("Undermining Oversight"). I did not try to get around it. No Node 20 binary exists in the image
  (`/opt/node22`, `/opt/node24` only).
- What I did instead:
  - `harness/jest-lanes/surface.js` dumps a runtime's builtin surface (every public builtin module, its export
    names and types, the prototype names of function/class exports, `globalThis`, `process`). MEASURED here on
    Node 22.23.5 and 24.22.3.
  - `.github/workflows/parallel-node.yml`: matrix `["20", "22", "24", "26"]`, a step that runs `surface.js` and
    uploads `surface-node<N>.json` with the artifacts, the J-1 test, and `claude/block-j` (with provable.rs,
    provable.js and the J-1 test) as push triggers. On this push Node 20's tests are expected to FAIL (Node 20 is
    not audited, every test NOT PROVEN); the surface step runs before them, so the artifact holds the MEASURED
    Node 20 surface.
  - A diff of the published API docs (`docs/api/all.json` of v20.20.2 against v22.23.5,
    `harness/jest-lanes/docdiff.py`, data only) is dominated by documentation restructuring (globals listed
    differently, 447 vs 245 "only in" names), so it cannot carry the argument. Not used.
- Next: read the CI artifact, diff Node 20 against Node 22, write the diff here, then add `node20`.

## J-3: does backenly load `@prisma/client`'s native engine? Yes. Audit: not clearable

backenly at `bb01014dc65d394f0e73de285a431893350142f7` (default-branch HEAD, 2026-12-05): `@prisma/client` 5.22.0
(MEASURED, `node_modules/@prisma/client/package.json` after `npm ci`), `generator client { provider =
"prisma-client-js" }` with no `engineType`, so the default **library** engine:
`node_modules/.prisma/client/libquery_engine-debian-openssl-3.0.x.so.node`, loaded with `process.dlopen`.
`jest.setup.js` constructs a `PrismaClient` in every node-environment file; the engine is loaded when a client
first connects or queries.

Measurement (MEASURED, this container, Node 22.23.5, Postgres 16 on 127.0.0.1:5432;
`harness/jest-lanes/j3/prisma_probe.js` under `strace -f` over `openat, newfstatat, stat, lstat, statx,
getdents64, getrandom, clock_gettime, gettimeofday, socket, connect, readlink, uname, getpid, read, write, sendto,
recvfrom, sendmsg, recvmsg, bind, getsockname, getpeername, poll, epoll_wait, ioctl, futex`; excerpt in
`harness/jest-lanes/j3/strace-excerpt.txt`):

| window | syscalls |
|---|---|
| load + `$connect()` (MARK-LOAD to MARK-START) | futex 102, read 76, getpid 22, openat 17, statx 13, getrandom 11, write 8, epoll_wait 8, sendto 7, recvfrom 7, getdents64 3, newfstatat 2, socket 1, connect 1 |
| 50 `$queryRaw` (MARK-START to MARK-END) | futex 483, epoll_wait 88, write 81, sendto 59, recvfrom 58, read 50, getpid 11, socket 1, connect 1, getrandom 1 |

What it asks for, from its own C/Rust code: a TCP connection to the database (`connect` 127.0.0.1:5432), a TLS
handshake on it (`sendto`/`recvfrom` of TLS records), **a second connection opened during the queries** (its pool),
`getrandom` (TLS), `/etc/os-release`, the system CA bundle and `/usr/lib/ssl/certs/*`, `getdents64` of a
directory, `getpid`.

Verdict: **it cannot be audited into the table.** unrs was cleared because everything it reads is already a run
input the engine records. Prisma's engine is a network client: what it reads is the database's answers, which no
in-process sensor sees (the same class as the `libpq` hint in the verifier). By the rule its tests stay **NOT
PROVEN** in the engine's in-process proof, whatever the Node version. What could cover the database's answers is a
service-level proof outside the process (the lanes' fingerprints, J-4), not the native-addon table.
Also native in backenly's tree and not audited (not measured here): `bcrypt` 6 (`bcrypt` is a dependency).

