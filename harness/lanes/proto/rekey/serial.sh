#!/bin/bash
# serial.sh OUTDIR : the reference. The job's test step, serially, on the host, as the job user; per-test JSON results
# in OUTDIR/results.json, the console in OUTDIR/console.txt, wall time (ms) in OUTDIR/wall_ms, exit in OUTDIR/exit.
# The test database is reset to its post-setup state first (drop + create rekey_test), so every run starts equal.
set -u
H=$(cd $(dirname $0) && pwd); . $H/testenv.sh; O=$1; mkdir -p $O; chmod 777 $O
B=/home/runner/rekey
APIDIR=${APIDIR:-$B/apps/api}   # a probe fixture project (P4) with NODB=1
if [ -z "${NODB:-}" ]; then
bash $H/./services.sh >&2 || { echo "services down: run refused" >&2; exit 3; }
PGPASSWORD=rekey psql -h localhost -U rekey -d rekey -qc "DROP DATABASE IF EXISTS rekey_test WITH (FORCE)" -c "CREATE DATABASE rekey_test"
docker exec rk-redis valkey-cli flushall >/dev/null
setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $B/apps/api && pnpm run test:prepare >/dev/null 2>&1"
fi
t=$(date +%s%N)
setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $APIDIR && exec $(testcmd $O/results.json)" > $O/console.txt 2>&1
echo $? > $O/exit; echo $(( ($(date +%s%N)-t)/1000000 )) > $O/wall_ms
echo "serial: exit $(cat $O/exit) wall $(cat $O/wall_ms) ms"
