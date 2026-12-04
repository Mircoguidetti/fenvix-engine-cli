#!/bin/bash
# yourtal/setup.sh COMMIT : yourtal's integration job (.github/workflows/integration.yml) up to the apps/api step, as the
# job user in /home/runner/yourtal: ffmpeg (:139-141), pnpm from packageManager (pnpm/action-setup, :278-279), Node from
# .nvmrc ("24": this image's /opt/node24, :281-285), `pnpm install --frozen-lockfile` (:295-297). Not run: Set up Go
# (:287-293; the Go suites are not the scanned step). The job user is put in the docker group: the CI runner user can
# run docker, and the job's `pnpm db:migrate` (atlas.mjs) runs Atlas with `docker run`. The services and the database
# steps (:303-311, then test-db.mjs create) are services.sh and app_prep (app.sh).
set -eux
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" /usr/local/share/proxy-ca.crt   # the proxy CA the job user can read (this container only)
C=${1:-667432c}; B=/home/runner/yourtal; NODE=/opt/node24/bin
[ -d $B/.git ] || { if [ -d /home/user/apps/yourtal/.git ]; then cp -a /home/user/apps/yourtal $B; else git clone -q --filter=blob:none https://github.com/gaiadabali/yourtal $B; fi; chown -R runner:runner $B; }   # a local clone, else GitHub
cd $B; runuser -u runner -- env GIT_SSL_CAINFO=/usr/local/share/proxy-ca.crt SSL_CERT_FILE=/usr/local/share/proxy-ca.crt git -c advice.detachedHead=false checkout -q $C
timeout 150 apt-get -o Acquire::Retries=3 update -y >/dev/null && timeout 150 apt-get -o Acquire::Retries=3 install -y ffmpeg >/dev/null
usermod -aG docker runner
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.yt/bin:/usr/local/bin:/usr/bin:/bin CI=true \
  COREPACK_ENABLE_DOWNLOAD_PROMPT=0 NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $NETENV bash -c "cd $B && $1"; }
RUN "node --version && npm install -g --prefix /home/runner/.yt pnpm@$(python3 -c "import json;print(json.load(open('$B/package.json'))['packageManager'].split('@')[1])") >/dev/null && pnpm --version"
RUN "pnpm install --frozen-lockfile"
echo setup done
