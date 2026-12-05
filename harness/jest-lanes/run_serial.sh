#!/bin/bash
# run_serial.sh OUT [holds] : backenly's integration step as CI runs it (ci.yml:645-646: the database-backed suites,
# --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json), as user runner, from the job-start
# database (/srv/jl/pg-jobstart, the cluster right after `prisma db push`) and an empty Redis.
# With "holds": the same command with the per-file holds (holdenv.js) and the controller recording at each hold.
set -u
OUT=$1; MODE=${2:-plain}; B=/home/runner/backenly; J=/srv/jl
mkdir -p $OUT && chown runner $OUT
pg_ctlcluster 16 main stop 2>/dev/null; rm -rf /var/lib/postgresql/16/main && cp -a $J/pg-jobstart /var/lib/postgresql/16/main; pg_ctlcluster 16 main start
redis-cli -p 6379 FLUSHALL >/dev/null
SUITES=$(grep -vE '^[[:space:]]*(#|$)' ${SUITES_FILE:-$B/.github/database-backed-suites.txt} | tr '\n' ' ')
EXTRA=""
if [ "$MODE" = holds ]; then
  python3 $J/ctl.py $OUT localhost 5432 postgres postgres 6379 > $OUT/ctl.log 2>&1 & CTL=$!
  for i in $(seq 1 100); do [ -p $OUT/hold ] && break; sleep 0.1; done
  EXTRA="--testEnvironment=$J/holdenv.js"
  HENV="JLANES_DIR=$OUT JLANES_BASE_ENV=$B/tests/helpers/db-release-environment.js JLANES_ROOT=$B"
fi
t0=$(date +%s.%N)
su runner -c ". $J/jobenv.sh; cd $B; ${HENV:-} npx jest --runTestsByPath $SUITES --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=$OUT/results.json $EXTRA" > $OUT/console.txt 2>&1
rc=$?
t1=$(date +%s.%N)
[ "$MODE" = holds ] && { echo "QUIT x" > $OUT/hold; wait $CTL; }
echo "rc=$rc wall_s=$(echo "$t1 - $t0" | bc)" > $OUT/wall.txt
cat $OUT/wall.txt
