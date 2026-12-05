#!/bin/bash
# harness/light_f_build/step3/rekey.sh setup | run <tag> <FENVIX_LIGHT value> [detjs vitest args...]
# Speed step 3 on rekey apps/api, a build-machine measurement (not an exam number). Harness; nothing ships.
#  setup: the checkout at light-measure's sha (from run_app.sh's /srv/lfb tree), rekey's install (pnpm 9.12.0 into the
#         npm prefix, pnpm install --frozen-lockfile), the prepare steps (prisma generate, turbo build of packages/*,
#         apps/api test:prepare), Redis on 6379.
#  run:   a fresh Postgres (rekey/rekey, databases rekey and rekey_test, durability off, as the job's service steps), then
#         `detjs vitest run --det` in apps/api with FENVIX_LIGHT=<value>; outputs in runs/<tag>/.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
W=/srv/lfb/rekey-dev__rekey; SRC=$W/src; HOMEDIR=$W/home-s3; SHA=7e6f856148c568a9de8cbf56adc3532c179f7afc
NODEBIN=/opt/node24/bin; PG=/usr/lib/postgresql/16/bin; PGDATA=$W/pg-s3
export PATH=$W/npm/bin:$NODEBIN:/usr/local/bin:/usr/bin:/bin HOME=$HOMEDIR CI=true GITHUB_ACTIONS=true npm_config_prefix=$W/npm \
  NODE_EXTRA_CA_CERTS=/root/.ccr/ca-bundle.crt LANG=C.UTF-8
case "$1" in
setup)
  git -C $SRC checkout -q --force $SHA && git -C $SRC clean -qffdx && rm -rf $HOMEDIR $W/npm && mkdir -p $HOMEDIR
  cd $SRC && npm install -g pnpm@9.12.0 >/dev/null && pnpm install --frozen-lockfile >/dev/null || exit 1
  pnpm exec prisma generate --schema prisma/schema.prisma >/dev/null || exit 1
  pnpm exec turbo run build --filter="./packages/*" >/dev/null || exit 1
  (cd apps/api && pnpm run test:prepare >/dev/null) || exit 1
  redis-server --port 6379 --daemonize yes --save '' >/dev/null
  echo "setup done: node $(node -v), pnpm $(pnpm -v), vitest $(cd apps/api && node -p "require('vitest/package.json').version")"
  ;;
run)
  tag=$2; light=$3; shift 3
  out=$HERE/runs/$tag; rm -rf $out; mkdir -p $out
  # the job's database service and its setup steps, fresh for every run
  /usr/sbin/runuser -u postgres -- $PG/pg_ctl -D $PGDATA -m immediate -w stop >/dev/null 2>&1; rm -rf $PGDATA; mkdir -p $PGDATA; chown postgres: $PGDATA; chmod 700 $PGDATA
  echo rekey > /tmp/s3pw && chmod 644 /tmp/s3pw
  /usr/sbin/runuser -u postgres -- $PG/initdb -D $PGDATA -U rekey --pwfile=/tmp/s3pw -A trust >/dev/null || exit 1
  /usr/sbin/runuser -u postgres -- $PG/pg_ctl -D $PGDATA -o "-p 5432 -k /tmp -c listen_addresses=127.0.0.1" -w -l /tmp/s3-rekey-pg.log start >/dev/null || exit 1
  PGPASSWORD=rekey $PG/psql -qX -h localhost -U rekey -d postgres -c "CREATE DATABASE rekey" -c "CREATE DATABASE rekey_test" >/dev/null
  PGPASSWORD=rekey $PG/psql -qX -h localhost -U rekey -d rekey -c "ALTER SYSTEM SET fsync = off" -c "ALTER SYSTEM SET synchronous_commit = off" -c "ALTER SYSTEM SET full_page_writes = off" -c "SELECT pg_reload_conf()" >/dev/null
  cd $SRC/apps/api && rm -rf .detjs
  t0=$(date +%s.%N)
  env TEST_DATABASE_URL="postgresql://rekey:rekey@localhost:5432/rekey_test?schema=public" REDIS_URL=redis://localhost:6379 \
    SUPER_ADMIN_KEY=test-admin-key-test-admin-key-test-admin-key JWT_SECRET=test-jwt-secret-test-jwt-secret-test-jwt-secret \
    NODE_OPTIONS=--max-old-space-size=6144 FENVIX_LIGHT="$light" S3_P4_OUT=$out/phase4.json \
    node $REPO/node/bin/detjs.js vitest run --det "$@" --reporter=default --reporter=$HERE/phase4_reporter.mjs > $out/stdout.txt 2> $out/stderr.txt
  echo "exit $? wall_s $(echo "$(date +%s.%N) - $t0" | bc)" > $out/exit.txt
  cp .detjs/trace.jsonl $out/trace.jsonl 2>/dev/null
  /usr/sbin/runuser -u postgres -- $PG/pg_ctl -D $PGDATA -m fast -w stop >/dev/null 2>&1
  cat $out/exit.txt
  ;;
esac
