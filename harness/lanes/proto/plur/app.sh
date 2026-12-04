# plur/app.sh: plur (8a64cfd) core-pglite Postgres-server files (see rekey/app.sh)
B=/home/runner/plur
APIDIR=${APIDIR:-$B}
VCHUNK=""; RCHUNK=""; VPKG=$(readlink -f $B/node_modules/vitest)
PGSRC=/srv/pl/pg; PGC=pl-pg; PGIMG=pgvector/pgvector:pg16
DBUSER=plur_test; DBPASS=plur_test_only; DBMAINT=postgres; DBNAME=plur_test
app_prep(){   # the service as the job starts it (ci.yml: postgres service), its database recreated empty
  bash $H/plur/services.sh >&2 || return 3
  docker exec pl-pg psql -U plur_test -d postgres -qc "DROP DATABASE IF EXISTS plur_test WITH (FORCE)" -c "CREATE DATABASE plur_test" >&2 || return 3; }
