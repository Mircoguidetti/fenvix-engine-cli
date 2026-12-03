# M0: hook interface amendment (points 1, 2, 7) and the section-8 user-namespace probe

Branch `claude/m0-lanes`. Source: `specs/20261203-hook-interface-amendment.md` (new-brain main). Applied after the
step-1 report (`REPORT-STEP1-rekey.md`, 0606d21), as ordered.

## Points 1–2: the boundary check through the contract (898180d)

- `runner/lanes/hooks.py`:
  - `LaneHook` gets `fingerprints(lane) -> {service key: digest}` and
    `byte_hashes(lane, hold_id) -> {service key: [{conn, sha256, bytes}]}`.
  - `RESET_HOLD = 'reset'`.
  - `HookSet.fingerprints` / `HookSet.byte_hashes` merge by hook name (`<hook>:<service key>`). A hook without the
    calls (the test hook) gives `{}`. A hook that raises makes that side unreadable, so the boundary fails closed.
  - `HookSet.reset_hold(lane)` calls `hold(lane, 'reset')` first, then reads both. `judge_boundary(lane, verification)`
    holds only if both sides were read, every fingerprint is equal, and every service's byte hashes are equal
    connection for connection. The proxy's connection ids are not compared.
- Tests first: `tests/test_lanes_hooks.py` has 4 new cases (they failed on 3bc4afa's hooks.py and pass now; 10 in
  total).
- **The DB session must copy `hooks.py` byte for byte from 898180d**, as for the previous version.
- The DB session's production pieces are in the branch from `claude/db-lanes` e6e79b7, unchanged:
  `services.py`, `pgfp.py`, `valkeyfp.py`, `svcproxy.py`, `register.py`, `eligible.py`, plus their tests and fixtures.
  `tests/test_lanes_boundary_hooks.py` runs M2's check on the real `ServicesHook` (Postgres 16 and Valkey 8.1 in
  Docker), only through `HookSet`. 3 pass, MEASURED:
  - the reset covers the predecessor: holds;
  - the predecessor left a table the reset keeps: fails on the fingerprint;
  - the reset read different rows: fails on the bytes alone.
- All lanes tests: 79 passed, 27 skipped. The skips are images that aren't present (postgres:17/18, pgvector) and
  similar cases. The other suites cannot be collected here: they all stop on `No module named 'detpy'` (the native
  module is not built in this container), before and after this change alike.

## Point 7 (SCRAM/md5 canonicalised)

This is done in the DB session's `svcproxy.py`, which the build now uses. Its tests pass here:
- two equal SCRAM sessions hash equal;
- a refused password hashes differently from an accepted one (must-fail);
- the iteration count stays in the hash.

The prototype's `proxy.py` (step-1 probes only) is not changed; the build does not use it.

## Section 8: lanes, mounts and sensor as the job user in a user namespace (MEASURED, this container)

Command: `bash harness/lanes/proto/userns_probe.sh /var/tmp/userns-probe`, output in
`step1-rekey/userns-probe.txt`.
- The user `fenvix` has subuids 165536:65536 and uidmap is installed.
- `unshare --user --map-auto --map-root-user --mount --pid --net --fork --mount-proc` runs as fenvix, giving
  uid_map `0 30033 1; 1 165536 65536`. Nothing in the probe runs as root.

| Piece | Result |
|---|---|
| overlay per data mount; writes land in upper | PASS |
| tmpfs, bind (`/run/fenvix`), proc for the lane's pid ns, rbind of `/` | PASS |
| `chown` to the image's uid 70; `chroot`; `setpriv` to the runner uid 1001; FIFOs | PASS |
| lane netns: `lo` up; M3b mirror (`ifb` with name, index, MAC; `noprefixroute` address; up) | PASS |
| `kill -9 -1` in a pid namespace (ending the verification lane) | PASS |
| `ss -tuanp` in the lane netns; `io_uring_disabled=2` still in force | PASS |
| **the store: ext4 loop file mounted at `/lanes`** | **FAIL**: `failed to setup loop device` (loop devices need CAP_SYS_ADMIN in the initial user namespace) |
| store on tmpfs instead; `cp -a` snapshot keeps owner 70 | PASS |
| **sensor: tracefs** (`/sys/kernel/tracing` is `drwx------ root`) | **FAIL**: Permission denied |
| **sensor: bpftrace** | **FAIL**: tracepoint not found (no tracefs), RLIMIT_MEMLOCK refused. Outside the namespace, as fenvix: "bpftrace currently only supports running as the root user" |
| **sensor: raw `bpf(BPF_PROG_LOAD)` (kprobe type)** | **FAIL**: Operation not permitted (`unprivileged_bpf_disabled=2`; CAP_BPF/CAP_PERFMON count only in the initial user namespace) |
| **sensor: `perf_event_open` on a syscall tracepoint** | **FAIL**: the tracepoint id is unreadable (tracefs denied); `perf_event_paranoid=2` |

### Stopped (named exactly, for block C's `/plan-eng-review`)

1. **The sensor cannot run as the job user in a user namespace.** Loading a tracing BPF program and attaching it to
   syscall tracepoints needs CAP_BPF and CAP_PERFMON (or CAP_SYS_ADMIN) in the *initial* user namespace, plus read
   access to tracefs. A user namespace cannot grant either. The kernel's sysctls on this machine
   (`unprivileged_bpf_disabled=2`, `perf_event_paranoid=2`) close the unprivileged path as well. Without the sensor
   there is no proof, so every file would be UNPROVEN and every job WJ. Someone holding that privilege must load the
   sensor. That is the question the order sends to block C (the machine owns the privilege model). I stopped this
   piece and did not build a helper.
2. **The ext4 loop store cannot be mounted.** Loop devices need privilege in the initial user namespace. A tmpfs store
   works, with snapshots that keep owners. A directory on the host filesystem would also work. Whether the store needs
   its own filesystem (inode numbering, free-space isolation) is not settled by the order. I stopped the piece and did
   not choose.

Everything else the lanes need runs as fenvix inside the namespace.

## Next

The build parts A–E per the work order. The sensor's privilege (stop 1) blocks only the part that loads the sensor
on a production machine. The build keeps the sensor root-started in this container for the probes and labels that.
