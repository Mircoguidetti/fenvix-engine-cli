#!/bin/bash
# unitae/setup.sh COMMIT : unitae's "Integration Tests" job (continuous-integration.yml:140-204) up to its database
# steps, as the job user in /home/runner/unitae: Node 22, pnpm from packageManager (corepack, own bin dir), install,
# `pnpm prisma generate && pnpm react-router typegen`. This machine reaches the internet only through the agent proxy,
# so Node's fetch is pointed at it (NODE_USE_ENV_PROXY=1; CI has direct access): the i18n compile loads its plugins from
# cdn.jsdelivr.net. The role, migrations and seed are app_prep (app.sh).
set -eux
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" /usr/local/share/proxy-ca.crt   # the proxy CA the job user can read (as rekey/setup.sh; this container only)
C=${1:-e2df57d}; B=/home/runner/unitae; NODE=$(bash $(dirname $0)/../node.sh 22.22.0)
[ -d $B/.git ] || { if [ -d /home/user/apps/unitae/.git ]; then cp -a /home/user/apps/unitae $B; else git clone -q --filter=blob:none https://github.com/Unitae/unitae $B; fi; chown -R runner:runner $B; }   # a local clone, else GitHub
cd $B; runuser -u runner -- env GIT_SSL_CAINFO=/usr/local/share/proxy-ca.crt SSL_CERT_FILE=/usr/local/share/proxy-ca.crt git -c advice.detachedHead=false checkout -q $C
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.un/bin:/usr/local/bin:/usr/bin:/bin CI=true \
  COREPACK_ENABLE_DOWNLOAD_PROMPT=0 NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt NODE_USE_ENV_PROXY=1 $NETENV bash -c "cd $B && $1"; }
RUN "mkdir -p /home/runner/.un/bin && corepack enable --install-directory /home/runner/.un/bin pnpm && pnpm --version"
RUN "pnpm install --frozen-lockfile"
RUN "pnpm prisma generate && pnpm react-router typegen"
echo setup done
