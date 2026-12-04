# formbricks/app.sh: formbricks (56e4b4a) apps/web integration suite (see rekey/app.sh)
B=/home/runner/formbricks
APIDIR=${APIDIR:-$B/apps/web}
VCHUNK=""; RCHUNK=""; VPKG=$(readlink -f $B/node_modules/vitest)   # pnpm 11 hoists it to the root (node-linker)
PGSRC=/srv/fb/pg; PGC=fb-pg; PGIMG=pgvector/pgvector@sha256:9ae02a756ba16a2d69dd78058e25915e36e189bb36ddf01ceae86390d7ed786a
DBUSER=postgres; DBPASS=postgres; DBMAINT=postgres; DBNAME=formbricks_ba_test
app_prep(){   # integration-tests.yml: the services, SpiceDB (:142-145), the test database (:170-173), the migrations (:175-189), the shape SQL (:191-195)
  bash $H/formbricks/services.sh >&2 || return 3
  (cd $B && bash scripts/start-authzed-ci.sh) >&2 || return 3
  PGPASSWORD=postgres psql -h localhost -U postgres -d postgres -qc "DROP DATABASE IF EXISTS formbricks_ba_test WITH (FORCE)" -c "CREATE DATABASE formbricks_ba_test" || return 3
  docker exec fb-valkey valkey-cli flushall >/dev/null
  setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $B && pnpm --filter=@formbricks/database db:migrate:ci" >&2 || return 3
  PGPASSWORD=postgres psql "postgresql://postgres:postgres@localhost:5432/formbricks_ba_test" -v ON_ERROR_STOP=1 -qf $B/apps/web/integration/ba-test-schema-shape.sql >&2 || return 3; }
