#!/bin/bash
# run_lane.sh N MODE : one lane of the Step 0 prototype, from the probe r2/run_lane.sh (rule11-iso-probes, plan L1).
# MODE lane: private mount, pid and net namespaces (the caller runs this under `unshare -m -p -f -n`), one overlay per
#            data mount (mklane.sh), the lane's own Postgres from the job's service copy (D1, the database hook's
#            stand-in), the runner as the job user with the serial run's command line, env and cwd (R7-2, R8-2).
# MODE psr:  the same, a fresh lane; its file list is the chain (given as the lane file; see the Step 0 report).
# MODE wj:   the whole job serially: the same overlays in a fresh mount namespace, the host network and the job's real
#            services (no lane database), the host devpts on /dev/pts (R6-5), no lane file.
# Holds: at 'pre' the engine waits for the orchestrator's assignment (/lanes/N/assign, /lanes/keys.json) and writes the
# lane file and the key map before the ack. At every hold: the process list (lanelist.py), the store snapshot
# (snap.py), the socket table with owners (ss -tuanpH, R9-2), the lane database fingerprint (fp-<hold>.txt).
set -u
n=$1; MODE=$2; S=/lanes/$n; R=$S/root; H=$(cd $(dirname $0) && pwd)
. $H/rekey/testenv.sh
PG=${PGSRC:-/srv/s0/pg}
sh $H/mklane.sh $n
[ "$MODE" != wj ] && ip link set lo up
[ "$MODE" = wj ] && mount --bind /dev/pts $R/dev/pts
C=$S/ctl; mkdir -p $C/m $C/out; mkfifo $C/hold $C/ack; chmod -R 777 $C; mkdir -p $R/run/fenvix; mount --bind $C $R/run/fenvix
python3 $H/patch_vitest.py $R "$VCHUNK" > $S/patch.log 2>&1 || { echo "patch failed" > $S/error; }
readlink /proc/self/ns/mnt | tr -dc 0-9 > $S/ns; while [ ! -e $S/go ]; do sleep 0.1; done
python3 $H/snap.py $S > $S/snap-0.json
cat /proc/sys/net/ipv4/ip_local_port_range > $S/portrange.txt
: > $S/hookpids
fp(){ [ "$MODE" = wj ] && return 0; PGPASSWORD=rekey psql -h 127.0.0.1 -p 5432 -U rekey -d rekey_test -qAtX -c "select pg_current_wal_lsn()" > $S/fp-$1.txt 2>&1; }
if [ "$MODE" != wj ]; then
  # the lane database (hook lane_up): the service image's root and the service's data copy, two overlays on the store,
  # the image's postgres as the image's postgres user, on 127.0.0.1:5432 in the lane's network namespace only
  D=$S/pg; mkdir -p $D/iu $D/iw $D/du $D/dw $D/img
  chown $(cat $PG/owner) $D/du; chmod 700 $D/du
  mount -t overlay pgroot$n -o lowerdir=$PG/img,upperdir=$D/iu,workdir=$D/iw $D/img
  mount -t overlay pgdata$n -o lowerdir=$PG/base,upperdir=$D/du,workdir=$D/dw $D/img/var/lib/postgresql/data
  mount -t proc proc $D/img/proc; mount -t tmpfs -o mode=755 pgdev$n $D/img/dev
  for d in null zero random urandom; do touch $D/img/dev/$d; mount --bind /dev/$d $D/img/dev/$d; done
  mkdir -p $D/img/dev/shm; mount -t tmpfs -o mode=1777 pgshm$n $D/img/dev/shm
  chroot $D/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin PGDATA=/var/lib/postgresql/data \
    su-exec postgres postgres -D /var/lib/postgresql/data -c listen_addresses=127.0.0.1 -p 5432 > $S/pg.log 2>&1 &
  echo $! > $S/hookpids
  until pg_isready -q -h 127.0.0.1 -p 5432; do sleep 0.05; done
  fp 0
fi
# the runner, as the job user, with the serial run's command line, environment and cwd; its exit status is kept
( chroot $R setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd /home/runner/rekey/apps/api && exec $(testcmd /run/fenvix/out/results.json)" > $S/console.txt 2>&1
  echo $? > $S/main-exit; echo __exit > $C/hold ) &
while :; do
  read id < $C/hold
  [ "$id" = __exit ] && break
  # the engine's view at the hold: leftover processes (the runner main and its ancestors, the reported workers and the
  # hook's processes with their children are left out), store, sockets, database
  python3 $H/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-$id.txt
  python3 $H/snap.py $S > $S/snap-$id.json
  ss -tuanpH > $S/ss-$id.txt
  fp $id
  if [ "$id" = pre ]; then
    cp $C/out/order $S/order; touch $S/at-pre
    while [ ! -e $S/assign ]; do sleep 0.1; done
    cp /lanes/keys.json $C/keys
    [ "$MODE" != wj ] && cp $S/assign $C/lane
  fi
  echo ok > $C/ack
done
while [ ! -e $S/main-exit ]; do sleep 0.1; done
kill -INT $(cat $S/hookpids) 2>/dev/null; sleep 1
cp $C/out/* $S/ 2>/dev/null; cp $C/workers $C/main $S/ 2>/dev/null; echo "lane $n done"
