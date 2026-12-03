#!/bin/bash
# rootless_probe.sh : hook interface amendment point 5. The services hook's copy steps against a ROOTLESS dockerd run by
# the user fenvix (uid 1002, subordinate ids 200000-265535), socket unix:///run/user/1002/docker.sock. Prints the
# ownership the host sees for: the service's files inside the container, the copy after `docker cp` (with the CLI run
# as root and as fenvix), and the exported image root; then whether the hook's chown to the image's uid works and what
# the lane server would run as. Needs the rootless daemon started first (see REPORT-DB).
RL=unix:///run/user/1002/docker.sock
asf() { setpriv --reuid=1002 --regid=1002 --init-groups env -i HOME=/home/fenvix PATH=/usr/bin:/bin XDG_RUNTIME_DIR=/run/user/1002 DOCKER_HOST=$RL "$@"; }
O=/srv/rootless; rm -rf $O; mkdir -p $O; chown fenvix: $O
for i in postgres:16-alpine valkey/valkey:8.1-alpine; do docker save $i | DOCKER_HOST=$RL docker load -q; done
DOCKER_HOST=$RL docker rm -f rlpg rlvk >/dev/null 2>&1
DOCKER_HOST=$RL docker run -d --name rlpg -e POSTGRES_USER=app -e POSTGRES_PASSWORD=pw -e POSTGRES_DB=appdb -p 127.0.0.1:55432:5432 postgres:16-alpine >/dev/null
DOCKER_HOST=$RL docker run -d --name rlvk -p 127.0.0.1:56379:6379 valkey/valkey:8.1-alpine >/dev/null
for i in $(seq 1 100); do DOCKER_HOST=$RL docker exec rlpg pg_isready -q -U app -d appdb && break; sleep 0.2; done
sleep 2
echo "== service processes as the host sees them (ps -o user,uid on the host)"
ps -eo uid,user,args | grep -E "postgres: |postgres -c|valkey-server" | grep -v grep | head -4
echo "== the container's view: id postgres / id valkey"
DOCKER_HOST=$RL docker exec rlpg id postgres; DOCKER_HOST=$RL docker exec rlvk id valkey
echo "== pg_basebackup in the service (docker exec -u postgres)"
DOCKER_HOST=$RL docker exec -u postgres rlpg sh -c 'rm -rf /tmp/fb && pg_basebackup -U app -D /tmp/fb -X stream -c fast' && echo ok
echo "== docker cp, CLI as root"
DOCKER_HOST=$RL docker cp -q rlpg:/tmp/fb $O/base-root && stat -c '%u:%g %a %n' $O/base-root $O/base-root/PG_VERSION
echo "== docker cp, CLI as fenvix"
asf docker cp -q rlpg:/tmp/fb $O/base-fenvix && stat -c '%u:%g %a %n' $O/base-fenvix $O/base-fenvix/PG_VERSION
echo "== the hook's chown to the image's postgres uid (70) on the root copy, as root"
chown -R 70:70 $O/base-root && chmod 700 $O/base-root && stat -c '%u:%g %a %n' $O/base-root && echo "chown as root: ok"
echo "== the same chown as fenvix (the job user that runs the rootless daemon)"
asf chown -R 70:70 $O/base-fenvix 2>&1 | head -2; stat -c '%u:%g %n' $O/base-fenvix
echo "== image export through the rootless daemon, untarred as root with --numeric-owner"
mkdir -p $O/img; cid=$(DOCKER_HOST=$RL docker create postgres:16-alpine); DOCKER_HOST=$RL docker export $cid | tar -C $O/img -xpf - --numeric-owner; DOCKER_HOST=$RL docker rm $cid >/dev/null
stat -c '%u:%g %a %n' $O/img/var/run/postgresql $O/img/var/lib/postgresql/data $O/img/usr/local/bin/postgres
echo "== image export untarred as fenvix"
mkdir -p $O/img-f && chown fenvix: $O/img-f; cid=$(DOCKER_HOST=$RL docker create postgres:16-alpine); DOCKER_HOST=$RL docker export $cid > $O/img.tar; DOCKER_HOST=$RL docker rm $cid >/dev/null; chown fenvix: $O/img.tar
asf tar -C $O/img-f -xpf $O/img.tar --numeric-owner 2>&1 | head -2; stat -c '%u:%g %n' $O/img-f/var/run/postgresql $O/img-f/var/lib/postgresql/data
echo "== valkey: SAVE and docker cp of dump.rdb (CLI as root)"
DOCKER_HOST=$RL docker exec rlvk valkey-cli SAVE; DOCKER_HOST=$RL docker cp -q rlvk:/data/dump.rdb $O/dump.rdb && stat -c '%u:%g %n' $O/dump.rdb
echo "== the job's TCP connection as the rootless service sees it (pg_stat_activity.client_addr) and its gateway"
PGPASSWORD=pw psql -h 127.0.0.1 -p 55432 -U app -d appdb -qAtXc "select client_addr from pg_stat_activity where pid = pg_backend_pid()"
DOCKER_HOST=$RL docker inspect -f '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}' rlpg
DOCKER_HOST=$RL docker rm -f rlpg rlvk >/dev/null
