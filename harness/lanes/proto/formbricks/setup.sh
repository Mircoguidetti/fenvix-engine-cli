#!/bin/bash
# formbricks/setup.sh COMMIT : formbricks' integration job up to its test step, as .github/workflows/integration-tests.yml
# runs it (lines 96-196), without the service steps (services.sh, then app_prep in app.sh: SpiceDB, the test database,
# the migrations, the shape SQL), as the job user in /home/runner/formbricks. Not run: the two "Verify online ..." steps (their
# own vitest runs against the service, not setup of the integration step). Stated in the report.
set -eux
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" /usr/local/share/proxy-ca.crt   # the proxy CA the job user can read (as rekey/setup.sh; this container only)
C=${1:-56e4b4a}; B=/home/runner/formbricks
NODE=$(bash $(dirname $0)/../node.sh 26.13.1)
[ -d $B/.git ] || { if [ -d /home/user/apps/formbricks/.git ]; then cp -a /home/user/apps/formbricks $B; else git clone -q --filter=blob:none https://github.com/formbricks/formbricks $B; fi; chown -R runner:runner $B; }   # a local clone, else GitHub
cd $B; runuser -u runner -- env GIT_SSL_CAINFO=/usr/local/share/proxy-ca.crt SSL_CERT_FILE=/usr/local/share/proxy-ca.crt git -c advice.detachedHead=false checkout -q $C
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.fb/bin:/usr/local/bin:/usr/bin:/bin CI=true \
  COREPACK_ENABLE_DOWNLOAD_PROMPT=0 NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $NETENV bash -c "cd $B && $1"; }
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN "npm install -g --prefix /home/runner/.fb pnpm@11.7.0 >/dev/null && pnpm --version"   # Node 26 has no corepack: the packageManager version, in its own prefix
RUN "pnpm install --frozen-lockfile --config.platform=linux --config.architecture=x64"
RUN "pnpm dev:setup"
RUN "sed -i 's|REDIS_URL=.*|REDIS_URL=redis://localhost:6379|' .env && \
  sed -i 's|DATABASE_URL=.*|DATABASE_URL=postgresql://postgres:postgres@localhost:5432/formbricks_ba_test?schema=public|' .env && \
  sed -i 's|PASSWORD_RESET_DISABLED=.*|PASSWORD_RESET_DISABLED=0|' .env && \
  sed -i 's|AUTHZED_CONSISTENCY=.*|AUTHZED_CONSISTENCY=fully_consistent|' .env"
RUN "pnpm build --filter=@formbricks/web^..."
RUN "cd apps/web && node integration/gen-boolean-client.mjs"
echo setup done
