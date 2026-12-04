# unitae/app.sh: unitae (e2df57d) integration suite (see rekey/app.sh)
B=/home/runner/unitae
APIDIR=${APIDIR:-$B}
VCHUNK=""; RCHUNK=""; VPKG=$(readlink -f $B/node_modules/vitest)
PGSRC=/srv/un/pg; PGC=un-pg; PGIMG=postgres:17-alpine
DBUSER=unitae; DBPASS=unitae; DBMAINT=postgres; DBNAME=unitae_test
app_prep(){   # continuous-integration.yml: services (:143-161), the app role (:188-191), migrations (:193-194), seed (:196-197)
  bash $H/unitae/services.sh >&2 || return 3
  docker exec un-pg psql -U unitae -d postgres -qc "DROP DATABASE IF EXISTS unitae_test WITH (FORCE)" -c "DROP ROLE IF EXISTS unitae_app" -c "CREATE DATABASE unitae_test" >&2 || return 3
  docker exec un-redis redis-cli flushall >/dev/null
  psql "postgresql://unitae:unitae@localhost:5432/unitae_test" -qc "CREATE ROLE unitae_app LOGIN PASSWORD 'unitae_app' NOSUPERUSER;" -c "GRANT unitae_app TO unitae;" >&2 || return 3
  setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $B && pnpm prisma migrate deploy && pnpm prisma db seed" >&2 || return 3; }
