#!/bin/bash
# pgcopy.sh CONTAINER IMAGE OUT : the lane database's source, after the job's setup steps (plan D1, probes J7/J8,
# rule11-iso-probes/d1docker/j7_2_copy.sh and j7_3_image.sh): an online physical copy of the running service's data
# directory (pg_basebackup inside the service container) at OUT/base, and the service image's root filesystem at
# OUT/img (exported once per image). Prints one "pgcopy <step> <ms>" line per step.
set -euo pipefail
C=$1; IMG=$2; O=$3; mkdir -p $O
ms(){ echo $(( ($(date +%s%N)-$1)/1000000 )); }
U=$(docker exec $C sh -c 'echo $POSTGRES_USER')
t=$(date +%s%N)
docker exec $C rm -rf /tmp/fxbase
docker exec -u postgres $C pg_basebackup -U "$U" -D /tmp/fxbase -X stream -c fast >/dev/null
rm -rf $O/base; docker cp -q $C:/tmp/fxbase $O/base; docker exec $C rm -rf /tmp/fxbase
PUID=$(docker exec $C id -u postgres); PGID=$(docker exec $C id -g postgres)
chown -R $PUID:$PGID $O/base; chmod 700 $O/base; rm -f $O/base/postmaster.pid
echo "pgcopy base $(ms $t)"
if [ ! -f $O/img/.done ] || [ "$(cat $O/img/.done)" != "$IMG" ]; then
  t=$(date +%s%N); rm -rf $O/img; mkdir -p $O/img
  cid=$(docker create $IMG); docker export $cid | tar -C $O/img -xpf - --numeric-owner; docker rm $cid >/dev/null
  echo "$IMG" > $O/img/.done; echo "pgcopy img $(ms $t)"
fi
echo "$PUID:$PGID" > $O/owner
# the service's own pg_hba.conf and the job's address as the service sees it (its network's gateway): lane_hba.py
cp $O/base/pg_hba.conf $O/pg_hba.orig
# E3 (main-eng-review-triangle-coverage-20261204): the gateway is measured, not assumed: the address the service sees
# for a client at the job's own position (the host, the job's published port HOSTPGPORT) must equal the gateway docker
# names; else no gateway is recorded, lane_hba.py exits 1, no lane database starts and the job runs WJ.
GW=$(docker inspect $C --format '{{range .NetworkSettings.Networks}}{{.Gateway}} {{end}}' | awk '{print $1}')
SEEN=$(PGPASSWORD=$DBPASS psql -h localhost -p ${HOSTPGPORT:-5432} -U $DBUSER -d $DBMAINT -qAtX -c "select host(inet_client_addr())" 2>&1)
echo "gateway (docker inspect) '$GW', job address as the service sees it '$SEEN'" > $O/gateway.check
if [ -n "$GW" ] && [ "$GW" = "$SEEN" ]; then echo $GW > $O/gateway; else : > $O/gateway; echo "pgcopy gateway mismatch: $(cat $O/gateway.check)"; fi
# the image's own PGDATA, major version and privilege-dropping tool (alpine: su-exec; debian: gosu), for the lane server
docker image inspect $IMG --format '{{range .Config.Env}}{{println .}}{{end}}' | sed -n 's/^PGDATA=//p' > $O/pgdata
docker image inspect $IMG --format '{{range .Config.Env}}{{println .}}{{end}}' | sed -n 's/^PG_MAJOR=//p' > $O/major
if [ -x $O/img/usr/local/bin/su-exec ] || [ -x $O/img/sbin/su-exec ]; then echo su-exec; else echo gosu; fi > $O/suexec
