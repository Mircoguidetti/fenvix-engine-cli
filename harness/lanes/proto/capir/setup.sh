#!/bin/bash
# capir/setup.sh COMMIT : capir's `backend` job (ci.yml:400-440) up to its database steps: Node 22, pnpm 11.18.0 (the
# job's pnpm/action-setup version) in its own prefix, install. The databases, migrations and seed are app_prep.
set -eux
C=${1:-41150c3}; B=/home/runner/capir; NODE=$(bash $(dirname $0)/../node.sh 22.22.0)
[ -d $B/.git ] || { if [ -d /home/user/getyak/capir/.git ]; then cp -a /home/user/getyak/capir $B; else git clone -q --filter=blob:none https://github.com/getyak/capir $B; fi; chown -R runner:runner $B; }   # a local clone, else GitHub
cd $B; runuser -u runner -- git -c advice.detachedHead=false checkout -q $C
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.cp/bin:/usr/local/bin:/usr/bin:/bin CI=true \
  NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $NETENV bash -c "cd $B && $1"; }
RUN "npm install -g --prefix /home/runner/.cp pnpm@11.18.0 >/dev/null && pnpm --version"
RUN "pnpm install --frozen-lockfile"
# ci.yml:42 (pnpm backend:ci, apps/backend/scripts/ci.sh) emits the workspace packages the backend imports before the
# database steps: contracts, agent (tsconfig.build.json), evaluation (tsconfig.build.json). The seed needs them.
RUN "packages/contracts/node_modules/.bin/tsc6 -p packages/contracts/tsconfig.json && apps/agent/node_modules/.bin/tsc6 -p apps/agent/tsconfig.build.json && packages/evaluation/node_modules/.bin/tsc6 -p packages/evaluation/tsconfig.build.json"
echo setup done
