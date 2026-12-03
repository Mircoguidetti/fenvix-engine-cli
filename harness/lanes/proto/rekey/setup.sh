#!/bin/bash
# Step 0 prototype: the setup steps of rekey's CI job "API tests (1/4)" (.github/workflows/ci.yml, job api-test),
# run on this machine as the job user (runner, uid 1001). Services as GitHub starts them: postgres:16-alpine on 5432,
# valkey:8.1-alpine on 6379. Then checkout (depth 1), pnpm 9.12.0, Node 24, install, prisma generate, the package
# build, the test database and the durability switch-off, exactly as the workflow's steps.
# Usage: setup.sh [REV]   (prints one "step <name> <ms>" line per step on stderr; REV defaults to the default branch head)
set -euo pipefail
REV=${1:-}
B=/home/runner/rekey
ms(){ echo $(( ($(date +%s%N)-$1)/1000000 )); }
step(){ local n=$1; shift; local t=$(date +%s%N); "$@"; echo "step $n $(ms $t)" >&2; }
# The machine's egress proxy and its CA (this container only; a GitHub runner has direct network)
CA=/usr/local/share/proxy-ca.crt   # a copy of the proxy CA the job user can read
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" $CA
NETENV="HTTPS_PROXY=${HTTPS_PROXY:-} https_proxy=${https_proxy:-} NO_PROXY=${NO_PROXY:-} no_proxy=${no_proxy:-} NODE_EXTRA_CA_CERTS=$CA SSL_CERT_FILE=$CA GIT_SSL_CAINFO=$CA npm_config_https_proxy=${npm_config_https_proxy:-} npm_config_noproxy=${npm_config_noproxy:-}"
as_runner(){ setpriv --reuid=1001 --regid=1001 --init-groups env -i $NETENV HOME=/home/runner PATH=/opt/node24/bin:/home/runner/.local/bin:/usr/local/bin:/usr/bin:/bin COREPACK_ENABLE_DOWNLOAD_PROMPT=0 "$@"; }
services(){
  docker rm -f rk-pg rk-redis >/dev/null 2>&1 || true
  docker run -d --name rk-pg -e POSTGRES_USER=rekey -e POSTGRES_PASSWORD=rekey -e POSTGRES_DB=rekey -p 5432:5432 postgres:16-alpine >/dev/null
  docker run -d --name rk-redis -p 6379:6379 valkey/valkey:8.1-alpine >/dev/null
  until PGPASSWORD=rekey psql -h 127.0.0.1 -U rekey -d rekey -qAtXc 'select 1' >/dev/null 2>&1; do sleep 0.2; done
  until docker exec rk-redis valkey-cli ping 2>/dev/null | grep -q PONG; do sleep 0.2; done
}
checkout(){
  rm -rf $B; mkdir -p $B; chown 1001:1001 $B
  as_runner git clone -q --depth 1 https://github.com/rekey-dev/rekey $B
  if [ -n "$REV" ]; then as_runner git -C $B fetch -q --depth 1 origin "$REV"; as_runner git -C $B checkout -q FETCH_HEAD; fi
}
setup_pnpm(){ as_runner sh -c 'mkdir -p ~/.local/bin && corepack enable --install-directory ~/.local/bin pnpm && cd /home/runner && corepack prepare pnpm@9.12.0 --activate >/dev/null && pnpm --version'; }
install(){ as_runner sh -c "cd $B && pnpm install --frozen-lockfile --reporter=silent"; }
generate(){ as_runner sh -c "cd $B && pnpm exec prisma generate --schema prisma/schema.prisma >/dev/null"; }
build(){ as_runner sh -c "cd $B && pnpm exec turbo run build --filter='./packages/*' --output-logs=errors-only"; }
testdb(){ PGPASSWORD=rekey psql -h localhost -U rekey -d rekey -qc "CREATE DATABASE rekey_test;"; }
durability(){ PGPASSWORD=rekey psql -h localhost -U rekey -d rekey -q -c "ALTER SYSTEM SET fsync = off" -c "ALTER SYSTEM SET synchronous_commit = off" -c "ALTER SYSTEM SET full_page_writes = off" -c "SELECT pg_reload_conf()" >/dev/null; }
step services services
step checkout checkout
step pnpm setup_pnpm
step install install
step generate generate
step build build
step testdb testdb
step durability durability
echo "rekey at $(git -c safe.directory=$B -C $B rev-parse HEAD)" >&2
