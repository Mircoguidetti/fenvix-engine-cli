#!/bin/bash
# pgcopy_n.sh SVC OUT : the step-start copy of one of the job's Postgres services (services.sh), from M0's pgcopy.sh
# (plan D1): an online physical copy of the running service's data directory at OUT/base, the service's pg_hba
# (OUT/pg_hba.orig), the job's address as the service sees it (OUT/gateway, measured as pgcopy.sh does, E3), the data
# directory's owner, and for a service whose configuration lives outside its data directory (Supabase's image:
# /etc/postgresql, /etc/postgresql-custom) a copy of that configuration (OUT/etc/...).
# The copy: pg_basebackup inside the container where the service's pg_hba allows a local replication connection
# (postgres:16); otherwise (Supabase's pg_hba has no replication line) the low-level backup API in one psql session
# inside the container: pg_backup_start, a file copy of the data directory without pg_wal, pg_backup_stop, its label
# as backup_label, then the WAL segments (the server recovers to a consistent state when the lane starts it).
set -euo pipefail
H=$(cd $(dirname $0) && pwd); . $H/services.sh
svc $1; O=$2; rm -rf $O; mkdir -p $O
ms(){ echo $(( ($(date +%s%N)-$1)/1000000 )); }
t=$(date +%s%N)
docker exec $SC rm -rf /tmp/fxbase /tmp/fxlabel
if docker exec -u postgres $SC pg_basebackup -U "$U" -D /tmp/fxbase -X stream -c fast >/dev/null 2>$O/basebackup.err; then echo basebackup > $O/method
else
  docker exec -u postgres -e PGPASSWORD="$PW" $SC bash -c "psql -h /var/run/postgresql -U $U -d $MAINT -qAtX -v ON_ERROR_STOP=1 <<'SQL'
select 1 from pg_backup_start('fenvix-h', true);
\\! mkdir -p /tmp/fxbase && cd /var/lib/postgresql/data && tar --exclude=./pg_wal --exclude=./postmaster.pid --exclude=./postmaster.opts -cf - . | tar -C /tmp/fxbase -xf - && mkdir -p /tmp/fxbase/pg_wal/archive_status
\\o /tmp/fxlabel
select labelfile from pg_backup_stop(false);
\\o
SQL
cp -p /var/lib/postgresql/data/pg_wal/0* /tmp/fxbase/pg_wal/ && cp /tmp/fxlabel /tmp/fxbase/backup_label" > /dev/null
  echo lowlevel > $O/method
fi
docker cp -q $SC:/tmp/fxbase $O/base; docker exec $SC rm -rf /tmp/fxbase /tmp/fxlabel
PUID=$(docker exec $SC id -u postgres); PGID=$(docker exec $SC id -g postgres)
chown -R $PUID:$PGID $O/base; chmod 700 $O/base; rm -f $O/base/postmaster.pid
echo "$PUID:$PGID" > $O/owner
echo "pgcopy $1 base $(ms $t) ms ($(cat $O/method))"
if [ "$HBA" = data ]; then cp $O/base/pg_hba.conf $O/pg_hba.orig
else docker cp -q $SC:$HBA $O/pg_hba.orig; mkdir -p $O/etc; docker cp -a -q $SC:/etc/postgresql $O/etc/postgresql; docker cp -a -q $SC:/etc/postgresql-custom $O/etc/postgresql-custom; chown -R $PUID:$PGID $O/etc; fi
GW=$(docker inspect $SC --format '{{range .NetworkSettings.Networks}}{{.Gateway}} {{end}}' | awk '{print $1}')
SEEN=$(PGPASSWORD=$PW psql -h localhost -p $JP -U $U -d $MAINT -qAtX -c "select host(inet_client_addr())" 2>&1)
echo "gateway (docker inspect) '$GW', job address as the service sees it '$SEEN'" > $O/gateway.check
if [ -n "$GW" ] && [ "$GW" = "$SEEN" ]; then echo $GW > $O/gateway; else : > $O/gateway; echo "pgcopy $1 gateway mismatch: $(cat $O/gateway.check)"; fi
