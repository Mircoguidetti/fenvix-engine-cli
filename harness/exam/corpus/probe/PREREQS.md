# Probe prerequisites (J1, J3, J4 and the J9 unlogged extension)

A fresh container has none of these. Each line says how this container was set up and how to check it.

| Need | Why | Check | Set up (Debian/Ubuntu, as root) |
|---|---|---|---|
| root | namespaces, overlay mounts, bpftrace | `id -u` is 0 | n/a |
| `bpftrace` (0.20.2 used) | the sensor `sensor2.bt` | `bpftrace --version` | `apt-get install -y bpftrace` |
| tracefs mounted | the sensor's syscall tracepoints, `gen_sensor2.py` | `ls /sys/kernel/tracing/events/syscalls` | `mount -t tracefs nodev /sys/kernel/tracing` |
| `iproute2` | `ip link set lo up` in `run_lane.sh`; without it the lanes' loopback is down and every loopback test is red | `ip -V` | `apt-get install -y iproute2` |
| `ss` (iproute2) | the job-start listener list | `ss -V` | as above |
| user `runner`, uid 1001, gid 1001 | the job user (`setpriv --reuid=1001 --regid=1001 --init-groups`) | `id runner` | `groupadd -g 1001 runner && useradd -m -u 1001 -g 1001 runner` |
| `kernel.io_uring_disabled=2` | libuv must use ordinary syscalls (plan L1) | `cat /proc/sys/kernel/io_uring_disabled` prints 2 | `sysctl -w kernel.io_uring_disabled=2` |
| Node 22 on `PATH` (22.23.5 used) | the mini runner and the fixtures | `node --version` | any Node 22 |
| `python3` | `snap.py`, `lanelist.py`, the analyses, fixture T | `python3 --version` | any Python 3 |
| `util-linux` (`unshare`, `nsenter`, `setpriv`, `findmnt`) | lanes | `unshare --version` | usually present |
| host devpts on `/dev/pts` | the serial reference lane binds it (fixture T) | `findmnt /dev/pts` | usually present |
| PostgreSQL 16 server binaries, user `postgres` | `d1docker/j9_unlogged.sh` only | `ls /usr/lib/postgresql/16/bin/postgres` | `apt-get install -y postgresql-16` |

Commands:
- J4: `unshare -m --propagation private sh r2/j4.sh <outdir>` (private tmpfs `/lanes`; it prints the lane results and
  `analyze4.py`'s analysis, which also runs `analyze3.py` on the same records for comparison). Isolated round 4 cases:
  `J4_ORDER="S3 S4" J4_L1=S3 J4_L2=S4 NODOOR=1 unshare -m --propagation private sh r2/j4.sh <outdir>` (output `r2/r7-iso-bind.txt`) and
  `J4_ORDER="S1 Q1 E2E V2 V3" J4_L1="S1 Q1 E2E" J4_L2="V2 V3" NODOOR=1 ...` (output `r2/r7-iso-prelude.txt`).
- Isolated runs of revisions 7 to 10 (`j4.sh` runs `analyze7.py`; every committed `r7-`, `r8-`, `r9-` and `r10-iso-*.txt`
  was re-made with it on revision 10, and each prints analyze6's verdicts for comparison). Each as
  `<vars> unshare -m --propagation private sh r2/j4.sh <outdir>`, with `NODOOR=1` in every one:
  - `r8-iso-udp`: `J4_ORDER="S5 S6" J4_L1=S5 J4_L2=S6`
  - `r8-iso-reuse`: `J4_ORDER="S7 S8" J4_L1=S7 J4_L2=S8 REUSE=1`
  - `r8-iso-env` and `r9-iso-env`: `J4_ORDER="S1 Q1 V4 V5" J4_L1="S1 Q1" J4_L2="V4 V5"`
  - `r8-iso-ctl`: `J4_ORDER="S1 U" J4_L1=S1 J4_L2=U`
  - `r9-iso-mainbind`: `J4_ORDER="S9 S10" J4_L1=S9 J4_L2=S10 MAINBIND=1`
  - `r9-iso-db`: `J4_ORDER="DB1 DB2 DB3 U DB4" J4_L1="DB1 DB3 DB4" J4_L2="DB2 U" DBSIM=5433`
  - `r9-iso-dbpre`: `J4_ORDER="DB1 U" J4_L1=DB1 J4_L2=U DBSIM=5433 DBPRE=1`
  - `r7-iso-bind`: `J4_ORDER="S3 S4" J4_L1=S3 J4_L2=S4`; `r7-iso-prelude`: `J4_ORDER="S1 Q1 E2E V2 V3" J4_L1="S1 Q1 E2E" J4_L2="V2 V3"`
  - `r10-iso-gapdb` (round 7 B1): `J4_ORDER="GJ GW GK" J4_L1=GW J4_L2="GJ GK" DBSIM=5433 GAPDB=1`; its control
    `r10-iso-gapctl`: `J4_ORDER="GJ GK" J4_L1=GJ J4_L2=GK DBSIM=5433 GAPDB=1`
  - `r10-iso-tdl` (round 7 B2): `J4_ORDER="LJ LW" J4_L1=LW J4_L2=LJ TDL=1`; `r10-iso-tdndb`: `J4_ORDER="GJ GW" J4_L1=GW J4_L2=GJ DBSIM=5433 TDNDB=1`
  With `DBSIM`, `run_lane.sh` starts `dbsim.py` (a writable stand-in for the lane database server, outside the job's
  tree) and reads its rows at every hold into `N/fp-<hold>.txt`, the stand-in for the hook's fingerprint (D2).
- Revision 11 (section 8i): `sh r2/rerun11.sh A` and `sh r2/rerun11.sh B` (outputs in `$O`, default
  `/tmp/claude-0/r11`). After a container restart mount tracefs first (row above). Every run goes in its own mount and
  network namespace with a private tmpfs over `/home/runner/r2e2e` (round 8 MINOR 3). `j4.sh` runs `analyze8.py`, which
  prints analyze7's verdicts on the same records. Batch A holds the round 8 fixtures (`gaponce`, `inonce`, `tdm`), their
  controls, R11-3's `filesdone`, and R10-5's `gapw`; batch B re-makes J4 and every earlier isolated run.
- Database: `bash d1docker/j9_unlogged.sh <outdir>`.
- Re-running the analysis on the committed J4 records (revision 10): `python3 r2/analyze7.py r2/snaps` (verdicts and
  reasons equal to `r2/e2e-analysis.txt`; lookup counts differ because the committed link index is filtered).
  The committed `snaps/hl.txt` and `snaps/sl.txt` keep only the index lines under `/home/runner/r2e2e` and `/dev/shm`
  (the full index is machine-specific, 2.5 MB); the verdicts are the same as with the full index (checked). The
  analysis also reads the job-start tree at `/home/runner/r2e2e` (directory copy-up check), so run `e2e.sh` first or
  restore that tree.

Not available in this container: a docker daemon, so the D1 service-image path (`d1docker/lane.sh`, `/srv/fx/img`) is
not re-run; `j9_unlogged.sh` uses host PostgreSQL 16 binaries, as the round 3 reviewer did.
