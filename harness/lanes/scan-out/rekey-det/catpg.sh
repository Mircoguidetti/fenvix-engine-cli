#!/bin/bash
# catpg.sh SRC DEST PORT : a throwaway Postgres from the engine's job-start copy SRC (/srv/cp/pg or /srv/un/pg), copied to DEST
# (image root + data), started in a chroot on 127.0.0.1:PORT, read-only use (catalog reads). SRC is not touched.
set -e
SRC=$1; D=$2; PORT=$3; [ ! -e $D ] || { echo "$D exists"; exit 2; }
PGD=$(cat $SRC/pgdata); SU=$(cat $SRC/suexec); OWN=$(cat $SRC/owner)
mkdir -p $D; cp -a $SRC/img $D/img; mkdir -p $D/img$PGD; cp -a $SRC/base/. $D/img$PGD/; chown -R $OWN $D/img$PGD; chmod 700 $D/img$PGD
rm -f $D/img$PGD/postmaster.pid
mkdir -p $D/img/proc $D/img/dev; mount -t proc proc $D/img/proc 2>/dev/null || true
chroot $D/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin:/usr/lib/postgresql/$(cat $SRC/major)/bin $SU postgres postgres -D $PGD -c listen_addresses=127.0.0.1 -p $PORT -c unix_socket_directories=/tmp -c dynamic_shared_memory_type=mmap > $D/pg.log 2>&1 &
for i in $(seq 1 300); do pg_isready -q -h 127.0.0.1 -p $PORT && break; sleep 0.2; done; pg_isready -h 127.0.0.1 -p $PORT
