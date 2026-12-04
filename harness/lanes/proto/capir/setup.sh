#!/bin/bash
# capir/setup.sh COMMIT : capir's `backend` job (ci.yml:400-440) up to its database steps: Node 22, pnpm 11.18.0 (the
# job's pnpm/action-setup version) in its own prefix, install, `pnpm backend:ci`. The databases, migrations and seed are app_prep.
set -eux
# The machine's egress proxy CA, readable by the job user (this container only; as rekey/setup.sh)
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" /usr/local/share/proxy-ca.crt
C=${1:-41150c3}; B=/home/runner/capir; NODE=$(bash $(dirname $0)/../node.sh 22.22.0)
[ -d $B/.git ] || { if [ -d /home/user/getyak/capir/.git ]; then cp -a /home/user/getyak/capir $B; else git clone -q --filter=blob:none https://github.com/getyak/capir $B; fi; chown -R runner:runner $B; }   # a local clone, else GitHub
cd $B; runuser -u runner -- git -c advice.detachedHead=false checkout -q $C
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.cp/bin:/usr/local/bin:/usr/bin:/bin CI=true \
  NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $NETENV bash -c "cd $B && $1"; }
RUN "npm install -g --prefix /home/runner/.cp pnpm@11.18.0 >/dev/null && pnpm --version"
RUN "pnpm install --frozen-lockfile"
RUN "pnpm backend:ci"   # ci.yml step "Typecheck, test, and build": builds contracts, agent, evaluation, backend (seed.ts imports contracts/dist)
echo setup done
