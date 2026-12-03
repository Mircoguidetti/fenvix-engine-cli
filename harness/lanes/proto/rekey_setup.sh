#!/bin/bash
# Step 0 prototype: the rekey "API tests (1/4)" job's steps before the test step, as .github/workflows/ci.yml
# (rekey 7e6f8561) runs them: services (postgres:16-alpine, valkey:8.1-alpine), checkout, pnpm 9.12.0, Node 24,
# pnpm install --frozen-lockfile, prisma generate, build packages/*, CREATE DATABASE rekey_test, durability off.
# Steps run as the job user runner (uid 1001). Prints one timing line per step (ms).
set -euo pipefail
SHA=${SHA:-7e6f856148c568a9de8cbf56adc3532c179f7afc}
W=${W:-/home/runner/work/rekey/rekey}
export PATH=/opt/node24/bin:$PATH
t() { local s=$(date +%s%N); "$@"; echo "step $(( ($(date +%s%N)-s)/1000000 )) ms: $*" >&2; }
# the setup steps need the network: this container's proxy and its CA (a copy readable by the job user)
NET="HTTPS_PROXY=$HTTPS_PROXY https_proxy=$HTTPS_PROXY NO_PROXY=$NO_PROXY no_proxy=$NO_PROXY GIT_SSL_CAINFO=/etc/ssl/ccr-ca.crt NODE_EXTRA_CA_CERTS=/etc/ssl/ccr-ca.crt SSL_CERT_FILE=/etc/ssl/ccr-ca.crt npm_config_https_proxy=$HTTPS_PROXY"
asr() { setpriv --reuid=1001 --regid=1001 --init-groups env -i HOME=/home/runner PATH=$PATH CI=true GITHUB_ACTIONS=true COREPACK_ENABLE_DOWNLOAD_PROMPT=0 $NET "$@"; }
svc() {
  docker rm -f pgsvc rdsvc >/dev/null 2>&1 || true
  docker run -d --name pgsvc -e POSTGRES_USER=rekey -e POSTGRES_PASSWORD=rekey -e POSTGRES_DB=rekey -p 5432:5432 \
    --health-cmd "pg_isready -U rekey" --health-interval 1s --health-timeout 5s --health-retries 30 postgres:16-alpine >/dev/null
  docker run -d --name rdsvc -p 6379:6379 --health-cmd "valkey-cli ping" --health-interval 1s --health-timeout 5s \
    --health-retries 30 valkey/valkey:8.1-alpine >/dev/null
  until [ "$(docker inspect -f '{{.State.Health.Status}}' pgsvc)" = healthy ] && [ "$(docker inspect -f '{{.State.Health.Status}}' rdsvc)" = healthy ]; do sleep 0.2; done
}
checkout() {
  rm -rf "$W"; mkdir -p "$W"; chown -R 1001:1001 /home/runner/work
  asr git -C "$W" init -q; asr git -C "$W" remote add origin https://github.com/rekey-dev/rekey
  asr git -C "$W" fetch -q --depth 1 origin "$SHA"; asr git -C "$W" checkout -q FETCH_HEAD
}
install() { cd "$W"; asr corepack pnpm@9.12.0 install --frozen-lockfile >/tmp/rekey-install.log 2>&1; }
gen() { cd "$W"; asr corepack pnpm@9.12.0 exec prisma generate --schema prisma/schema.prisma >/dev/null; }
build() { cd "$W"; asr corepack pnpm@9.12.0 exec turbo run build --filter="./packages/*" >/tmp/rekey-build.log 2>&1; }
db() {
  PGPASSWORD=rekey psql -h localhost -U rekey -d rekey -qc "CREATE DATABASE rekey_test;"
  PGPASSWORD=rekey psql -h localhost -U rekey -d rekey -q -c "ALTER SYSTEM SET fsync = off" -c "ALTER SYSTEM SET synchronous_commit = off" \
    -c "ALTER SYSTEM SET full_page_writes = off" -c "SELECT pg_reload_conf()" >/dev/null
}
case "${1:-all}" in
  svc) t svc;; db) t db;;
  all) t svc; t checkout; t install; t gen; t build; t db;;
esac
