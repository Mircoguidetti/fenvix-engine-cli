#!/bin/bash
# lane.sh OUT [FILELIST] : one lane of the Jest lanes prototype (block J, J-4), run as root. Inside its own network and
# mount namespaces (unshare -n -m): loopback only, a private /tmp (tmpfs). The lane's services, as the job sees them:
#   Postgres  a copy of the job-start cluster (/srv/jl/pg-jobstart), on 127.0.0.1:15432, ssl=off (postgres:16's default)
#   proxy     proxy.py on 127.0.0.1:5432 -> 15432 (the job's port): per-connection byte hashes per hold interval,
#             and the SSLRequest answer per connection (Amendment 1, C1)
#   Redis     redis-server on 127.0.0.1:6379, empty, no persistence, DEBUG DIGEST allowed
# The controller (ctl.py) answers the holds; it reads Postgres on 15432 directly, never through the proxy.
# The job: the serial command (run_serial.sh's), as user runner, with --runner=runner.js and
# --testEnvironment=holdenv.js, under strace -f (connect and bind only, seccomp-bpf, timestamps) for C0.
# FILELIST (one file per line, relative to the repo root) is handed over at the pre hold; without it, every file.
set -u
OUT=$1; LIST=${2:-}; B=/home/runner/backenly; J=/srv/jl; BIN=/usr/lib/postgresql/16/bin
# SERIALREF=1 (J-7): the serial reference through the proxy -- the host's network and /tmp (as CI's job has), no
# strace, and the controller records only the proxy's interval at each hold (CTL_ONLY_PROXY).
if [ -z "${JL_INSIDE:-}" ]; then
  rm -rf $OUT; mkdir -p $OUT; chown runner $OUT
  if [ -n "${SERIALREF:-}" ]; then JL_INSIDE=1 exec bash $0 "$@"; fi
  JL_INSIDE=1 exec unshare -n -m --propagation private bash $0 "$@"
fi
# diagnosis switches (J-7, the tenancy-migration false red): NOTMPFS=1 keeps the host's /tmp, LIGHT=1 makes every hold
# record only the proxy interval (as SERIALREF), NOSTRACE=1 runs the job without strace
if [ -z "${SERIALREF:-}" ]; then
  ip link set lo up
  [ -z "${NOTMPFS:-}" ] && mount -t tmpfs -o mode=1777 tmpfs /tmp
fi
PGD=$OUT/pgdata; cp -a $J/pg-jobstart $PGD; mkdir -p $OUT/sock; chown -R postgres $PGD $OUT/sock; chmod 700 $PGD
# M0REC=serial|fresh (J-5): M0's record layout (m0rec.py) and the server's statement log as M0's RL1 ran it
PGLOG=""; [ -n "${M0REC:-}" ] && PGLOG="-c log_statement=all -c log_line_prefix=%m_[%p]_ -c log_parameter_max_length=-1"
su postgres -s /bin/sh -c "$BIN/postgres -D $PGD -c config_file=/etc/postgresql/16/main/postgresql.conf -c data_directory=$PGD -c port=15432 -c ssl=off -c listen_addresses=127.0.0.1 -c unix_socket_directories=$OUT/sock -c external_pid_file= $PGLOG" > $OUT/pg.log 2>&1 &
for i in $(seq 1 600); do $BIN/pg_isready -q -h 127.0.0.1 -p 15432 && break; sleep 0.05; done
python3 $J/proxy.py 5432 15432 $OUT/proxy.sock > $OUT/proxy.log 2>&1 &
redis-server --port 6379 --bind 127.0.0.1 --save "" --appendonly no --enable-debug-command local --dir $OUT > $OUT/redis.log 2>&1 &
for i in $(seq 1 100); do [ -S $OUT/proxy.sock ] && redis-cli -p 6379 ping >/dev/null 2>&1 && break; sleep 0.05; done
[ -n "$LIST" ] && cp $LIST $OUT/lane.next
if [ -n "${M0REC:-}" ]; then
  [ "$M0REC" = fresh ] && cp $M0KEYS $OUT/keys.json
  READSET_DB=backenly_test python3 $J/m0rec.py $OUT $M0REC > $OUT/ctl.log 2>&1 & CTL=$!
else
  CTL_ONLY_PROXY=${SERIALREF:-${LIGHT:-0}} CTL_PROXY=$OUT/proxy.sock CTL_R_FULL=0 python3 $J/ctl.py $OUT 127.0.0.1 15432 postgres postgres 6379 > $OUT/ctl.log 2>&1 & CTL=$!
fi
for i in $(seq 1 100); do [ -p $OUT/hold ] && break; sleep 0.05; done
SUITES=$(grep -vE '^[[:space:]]*(#|$)' $B/.github/database-backed-suites.txt | tr '\n' ' ')
t0=$(date +%s.%N)
# ENGINE=1 (J-9): the same command inside the engine, as the build runs it: detjs (/srv/jl/detjs, this branch's node
# shell) with --det, the job's services declared (FENVIX_JOB_SERVICES=2: Postgres and Redis, as CI's job has), so real
# clocks and seeds on. Without it: Jest as CI runs it (npx jest).
LAUNCH="npx jest"; [ -n "${ENGINE:-}" ] && LAUNCH="FENVIX_JOB_SERVICES=2 node $J/detjs/bin/detjs.js jest --det --det-trace=$OUT/trace.jsonl"
TRACE="strace -f -qq --seccomp-bpf -ttt -e trace=connect,bind -o $OUT/net.trace"; [ -n "${SERIALREF:-}${NOSTRACE:-}" ] && TRACE=""
$TRACE su runner -c ". $J/jobenv.sh; cd $B; JLANES_DIR=$OUT JLANES_BASE_ENV=$B/tests/helpers/db-release-environment.js JLANES_ROOT=$B $LAUNCH --runTestsByPath $SUITES --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=$OUT/results.json --runner=$J/runner.js --testEnvironment=$J/holdenv.js" > $OUT/console.txt 2>&1
rc=$?
t1=$(date +%s.%N)
echo "QUIT x" > $OUT/hold; wait $CTL
redis-cli -p 6379 shutdown nosave >/dev/null 2>&1; su postgres -s /bin/sh -c "$BIN/pg_ctl -D $PGD stop -m fast" >/dev/null 2>&1
pkill -f "proxy.py 5432 15432 $OUT/" 2>/dev/null
echo "rc=$rc wall_s=$(echo "$t1 - $t0" | bc)" > $OUT/wall.txt
cat $OUT/wall.txt
