# yourtal/app.sh: yourtal (667432c) apps/api suite (see rekey/app.sh). The job's Postgres port is 26432 (JOBPGPORT).
B=/home/runner/yourtal
APIDIR=${APIDIR:-$B/apps/api}
VCHUNK=""; RCHUNK=""; VPKG=$(readlink -f $B/apps/api/node_modules/vitest)
PGSRC=/srv/yt/pg; PGC=yt-pg; PGIMG=postgres:18.6-alpine@sha256:77f585114c32fbca283dc835b0596f4e52b51b4c6662d7810b2f4084f60a1873
DBUSER=yourtal; DBPASS=yourtal_local_only; DBMAINT=yourtal; DBNAME=yourtal_test_scan
export JOBPGPORT=26432
app_prep(){   # integration.yml: the services (services.sh), bootstrap (:303-304), migrations (:306-308), seed (:310-311), then
  # with-test-db.mjs's create step (test-db.mjs create: drop, create, bootstrap, migrate, seed) with the fixed name
  bash $H/yourtal/services.sh >&2 || return 3
  local J="HOME=/home/runner PATH=/opt/node24/bin:/home/runner/.yt/bin:/usr/local/bin:/usr/bin:/bin CI=true DATABASE_URL=postgres://yourtal_app:app_local_only@127.0.0.1:26432/yourtal DATABASE_OWNER_URL=postgres://yourtal:yourtal_local_only@127.0.0.1:26432/yourtal"
  setpriv --reuid=1001 --regid=1001 --init-groups env -i $J sh -c "cd $B && psql \"\$DATABASE_OWNER_URL\" -q -v ON_ERROR_STOP=1 -f infra/postgres/init/01-schemas.sql && pnpm db:migrate && pnpm db:seed && node packages/db/scripts/test-db.mjs create yourtal_test_scan" >&2 || return 3; }
