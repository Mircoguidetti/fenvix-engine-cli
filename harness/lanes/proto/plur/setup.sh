#!/bin/bash
# plur/setup.sh COMMIT : plur's `test` job (ci.yml) up to its test step, for the core-pglite project's Postgres-server
# files: Node 22 (the GitHub job "test (22)", one entry of the job's [22, 24, 26] matrix), pnpm 9 (the job's pnpm/action-setup version) in its own
# prefix, install, build. Not run: the Codex install and git identity steps (they serve other files of the job).
set -eux
# The machine's egress proxy CA, readable by the job user (this container only; as rekey/setup.sh)
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" /usr/local/share/proxy-ca.crt
C=${1:-8a64cfd}; B=/home/runner/plur; NODE=$(bash $(dirname $0)/../node.sh 22.23.5)
[ -d $B/.git ] || { if [ -d /home/user/plur-ai/plur/.git ]; then cp -a /home/user/plur-ai/plur $B; else git clone -q --filter=blob:none https://github.com/plur-ai/plur $B; fi; chown -R runner:runner $B; }   # a local clone, else GitHub
cd $B; runuser -u runner -- git -c advice.detachedHead=false checkout -q $C
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.pl/bin:/usr/local/bin:/usr/bin:/bin CI=true \
  NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $NETENV bash -c "cd $B && $1"; }
RUN "npm install -g --prefix /home/runner/.pl pnpm@9 >/dev/null && pnpm --version"
RUN "pnpm install --frozen-lockfile"
RUN "pnpm build"
echo setup done
