#!/bin/bash
# e1scratch.sh DIR LOWER : e1's scratch server (E1 only; readset_e1.py: EXPLAIN and the two copies of the differing rows).
# The job's schema at the job start: an overlay of LOWER (the prelude's database copy, read-only below) in the lane's
# Postgres image, started as the lanes start theirs, on 127.0.0.1:15434. Run under `unshare -m`: the mounts go with it.
# Stopped by SIGINT (Postgres's fast shutdown) or SIGTERM.
set -u; Dd=$1; LOWER=$2; H=$(cd $(dirname $0) && pwd)
. $H/${APP:-rekey}/testenv.sh; . $H/${APP:-rekey}/app.sh
PG=${PGSRC:-/srv/s0/pg}
SUEX=$(cat $PG/suexec 2>/dev/null || echo su-exec); PGD=$(cat $PG/pgdata 2>/dev/null || echo /var/lib/postgresql/data)
mkdir -p $Dd/iu $Dd/iw $Dd/du $Dd/dw $Dd/img; chown $(cat $PG/owner) $Dd/du; chmod 700 $Dd/du
mount -t overlay e1sroot -o lowerdir=$PG/img,upperdir=$Dd/iu,workdir=$Dd/iw $Dd/img
mkdir -p $Dd/img$PGD; chown $(cat $PG/owner) $Dd/img$PGD
mount -t overlay e1sdata -o lowerdir=$LOWER,upperdir=$Dd/du,workdir=$Dd/dw,metacopy=off $Dd/img$PGD
mount -t proc proc $Dd/img/proc; mount -t tmpfs -o mode=755 e1sdev $Dd/img/dev
for d in null zero random urandom; do touch $Dd/img/dev/$d; mount --bind /dev/$d $Dd/img/dev/$d; done
mkdir -p $Dd/img/dev/shm; mount -t tmpfs -o mode=1777 e1sshm $Dd/img/dev/shm
rm -f $Dd/img$PGD/postmaster.pid
exec chroot $Dd/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin:/usr/lib/postgresql/$(cat $PG/major 2>/dev/null)/bin PGDATA=$PGD \
  $SUEX postgres postgres -D $PGD -c listen_addresses=127.0.0.1 -p 15434 -c unix_socket_directories=/tmp
