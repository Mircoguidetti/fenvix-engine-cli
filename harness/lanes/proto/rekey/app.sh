# app.sh: sourced after testenv.sh by run_m.sh and run_lane_m.sh: what the scripts need to know about the app (the
# provability scan runs six apps through the same scripts). rekey: as every earlier run.
B=/home/runner/rekey
APIDIR=${APIDIR:-$B/apps/api}
VCHUNK=$(readlink -f $B/apps/api/node_modules/vitest)/dist/chunks/resolveConfig.rBxzbVsl.js
RCHUNK=$(readlink -f $B/node_modules/.pnpm/@vitest+runner@2.1.9/node_modules/@vitest/runner/dist/index.js)
VPKG=""                          # Vitest 4.1 / 5.x: the vitest package directory (patch_vitest4.py); empty: Vitest 2.1
PGSRC=/srv/s0/pg; PGC=rk-pg; PGIMG=postgres:16-alpine
DBUSER=rekey; DBPASS=rekey; DBMAINT=rekey; DBNAME=rekey_test
app_prep(){   # the job-start state, as the serial reference makes it
  bash $H/rekey/services.sh >&2 || return 3
  PGPASSWORD=rekey psql -h localhost -U rekey -d rekey -qc "DROP DATABASE IF EXISTS rekey_test WITH (FORCE)" -c "CREATE DATABASE rekey_test"
  docker exec rk-redis valkey-cli flushall >/dev/null
  setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $B/apps/api && pnpm run test:prepare >/dev/null 2>&1"; }
