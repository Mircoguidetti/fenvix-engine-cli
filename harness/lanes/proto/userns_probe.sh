#!/bin/bash
# userns_probe.sh : hook interface amendment point 8. Machine setup as root (as point 5: /dev/net/tun usable by the job
# user, the rootless dockerd of `fenvix`, the job images loaded into it); then, as `fenvix` and nothing as root: the
# job's services under the rootless daemon and the services hook's whole cycle inside a user namespace (userns_probe.py).
set -u
P=$(cd $(dirname $0) && pwd); R=$(cd $P/../../../runner && pwd)
RL=unix:///run/user/1002/docker.sock
SUB=$(grep '^fenvix:' /etc/subuid | cut -d: -f2); SUBG=$(grep '^fenvix:' /etc/subgid | cut -d: -f2)
echo "== machine setup (root): /dev/net/tun mode, the rootless dockerd of fenvix, images"
chmod 666 /dev/net/tun
mkdir -p /run/user/1002 && chown fenvix:fenvix /run/user/1002 && chmod 700 /run/user/1002
if ! DOCKER_HOST=$RL docker version >/dev/null 2>&1; then
  (cd /home/fenvix && setsid nohup setpriv --reuid=1002 --regid=1002 --init-groups env -i HOME=/home/fenvix PATH=/usr/bin:/bin:/usr/sbin:/sbin \
     XDG_RUNTIME_DIR=/run/user/1002 dockerd-rootless.sh > /tmp/dockerd-rootless.log 2>&1 < /dev/null &)
  for i in $(seq 1 40); do DOCKER_HOST=$RL docker version >/dev/null 2>&1 && break; sleep 1; done
fi
DOCKER_HOST=$RL docker version --format 'rootless dockerd {{.Server.Version}}'
for i in postgres:16-alpine valkey/valkey:8.1-alpine; do DOCKER_HOST=$RL docker image inspect $i >/dev/null 2>&1 || docker save $i | DOCKER_HOST=$RL docker load -q; done
W=/srv/userns-probe; rm -rf $W; mkdir -p $W; chown fenvix: $W
# the probe's code, readable by fenvix
rm -rf /home/fenvix/runner && cp -r $R /home/fenvix/runner && cp $P/userns_probe.py /home/fenvix/ && chown -R fenvix: /home/fenvix/runner /home/fenvix/userns_probe.py
asf() { setpriv --reuid=1002 --regid=1002 --init-groups env -i HOME=/home/fenvix PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin \
  XDG_RUNTIME_DIR=/run/user/1002 DOCKER_HOST=$RL FENVIX_RUNNER=/home/fenvix/runner PROBE_DIR=$W "$@"; }
echo "== as fenvix: the job's services (rootless) and the setup steps"
asf docker rm -f rlpg rlvk >/dev/null 2>&1
asf docker run -d --name rlpg -e POSTGRES_USER=app -e POSTGRES_PASSWORD=pw -e POSTGRES_DB=appdb -p 127.0.0.1:55432:5432 postgres:16-alpine >/dev/null
asf docker run -d --name rlvk -p 127.0.0.1:56379:6379 valkey/valkey:8.1-alpine >/dev/null
for i in $(seq 1 100); do asf docker exec rlpg pg_isready -q -U app -d appdb && break; sleep 0.2; done; sleep 2
asf docker exec rlpg psql -U app -d appdb -qc "create table t (id serial primary key, v text); insert into t (v) values ('setup')"
asf docker exec rlvk valkey-cli SET setup yes
echo "== as fenvix, inside a user namespace mapping 0 -> 1002 and 1..65536 -> $SUB..: the hook's whole cycle"
asf unshare --map-root-user --map-users=1:$SUB:65536 --map-groups=1:$SUBG:65536 --mount --pid --fork --mount-proc --propagation private \
  python3 /home/fenvix/userns_probe.py
rc=$?
echo "== cleanup"
asf docker rm -f rlpg rlvk >/dev/null 2>&1
exit $rc
