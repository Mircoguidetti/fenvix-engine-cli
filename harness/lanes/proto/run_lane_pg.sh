#!/bin/bash
# run_lane_pg.sh N FILES... : one lane of the step-0 prototype (r2/run_lane.sh with the real Vitest runner and a
# private Postgres). Run as `unshare -m -p -f -n --propagation private bash run_lane_pg.sh N <ids>` with $D the run dir.
#  - r2/mklane.sh: one overlay per data mount, lane store /lanes/N; lo up; /run/fenvix bound into the lane root.
#  - the private Postgres (d1docker J7): an overlay of the image's root and one of the service copy ($D/base), under
#    the lane store, NOT inside the lane root; the image's postgres run with chroot + su-exec, in this lane's netns, on
#    127.0.0.1:5432 (the job's port; IPv6 is off on this kernel, so only 127.0.0.1). Its pid is the hook pid
#    (lanelist.py leaves it out; R9-2 reads the socket table).
#  - the runner: the step's own command (rekey_env.sh), vitest replaced by vrun.mjs, as the job user.
#  - at each hold: process list, store snapshot, socket table, then the database (D2): wait up to 2 s for no other
#    client backend (one left is written to ps-<id>.txt as a leftover, so the file is a leaker), the fingerprint
#    (fp2.sh, seqio lines kept apart in seq-<id>.txt: they are not part of D2's change test), the wait again.
#  - PSR=1: the PSR lane (same shape; the lane file lists PSR's files). WJ is not this script.
n=$1; shift; H=$(cd $(dirname $0) && pwd); . $H/rekey_env.sh
S=/lanes/$n; R=$S/root
bash $H/r2/mklane.sh $n; ip link set lo up
C=$S/ctl; mkdir -p $C/m $C/out; mkfifo $C/hold $C/ack; chmod -R 777 $C; mkdir -p $R/run/fenvix; mount --bind $C $R/run/fenvix
# the lane server (outside the lane root)
G=$S/pg; mkdir -p $G/iu $G/iw $G/du $G/dw $G/img; chown 70:70 $G/du; chmod 700 $G/du
mount -t overlay pgimg$n -o lowerdir=$D/img,upperdir=$G/iu,workdir=$G/iw $G/img
mount -t overlay pgdata$n -o lowerdir=$D/base,upperdir=$G/du,workdir=$G/dw $G/img/var/lib/postgresql/data
mount -t proc proc $G/img/proc; mount -t tmpfs -o mode=755 pgdev$n $G/img/dev
for d in null zero random urandom; do touch $G/img/dev/$d; mount --bind /dev/$d $G/img/dev/$d; done
mkdir -p $G/img/dev/shm; mount -t tmpfs -o mode=1777 pgshm$n $G/img/dev/shm
T1=$(date +%s%N)
chroot $G/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin LANG=en_US.utf8 PGDATA=/var/lib/postgresql/data \
  su-exec postgres postgres -D /var/lib/postgresql/data -c listen_addresses=127.0.0.1 -p 5432 > $S/pg.log 2>&1 &
PM=$!; echo $PM > $S/hookpids
# the hook's processes: the postmaster and every process under it (its server processes and backends), outside the
# job's tree; lanelist.py leaves them out (read in the lane's own /proc, $R/proc, mounted by mklane.sh)
hooktree() { local q=$PM all=$PM; while [ -n "$q" ]; do local nx=""; for p in $q; do nx="$nx $(cat $R/proc/$p/task/*/children 2>/dev/null)"; done; q=$(echo $nx); all="$all $q"; done; echo $all > $S/hookpids; }
for i in $(seq 1 500); do pg_isready -q -h 127.0.0.1 -p 5432 -U rekey -d rekey && break; sleep 0.02; done
pg_isready -q -h 127.0.0.1 -p 5432 -U rekey -d rekey && echo "lane server ready $(( ($(date +%s%N)-T1)/1000000 )) ms" > $S/pg-ready.txt || echo "lane server NOT ready in 10 s" > $S/pg-ready.txt
readlink /proc/self/ns/mnt | tr -dc 0-9 > $S/ns; while [ ! -e $S/go ]; do sleep 0.2; done
python3 $H/r2/snap.py $S > $S/snap-0.json
cat /proc/sys/net/ipv4/ip_local_port_range > $S/portrange.txt
Q="psql -h 127.0.0.1 -p 5432 -U rekey -d rekey -qAtX"
others() { $Q -c "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()"; }
dbwait() { for i in $(seq 1 100); do [ "$(others)" = 0 ] && return 0; sleep 0.02; done; return 1; }
fp() {   # D2 at a hold: leftover sessions, fingerprint, own backends settle (fp2 runs one psql per query)
  local id=$1 lk=0
  dbwait || lk=1
  sh $H/r2/fp2.sh 127.0.0.1 5432 rekey rekey > $S/fpall-$id.txt 2>$S/fperr-$id.txt || echo "FINGERPRINT FAILED" >> $S/fpall-$id.txt
  grep -v '^seqio ' $S/fpall-$id.txt > $S/fp-$id.txt; grep '^seqio ' $S/fpall-$id.txt > $S/seq-$id.txt
  dbwait || lk=1
  [ $lk = 1 ] && echo "999999 1 pg-session-left-$( $Q -c "select string_agg(pid::text||':'||coalesce(application_name,''),',') from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()")" >> $S/ps-$id.txt
  return 0
}
fp 0
ALL=$(python3 -c "import json; print(json.load(open('$D/plan.json'))['order'])")
OUTJSON=/run/fenvix/out/results.json
chroot $R setpriv --reuid=1001 --regid=1001 --init-groups env -i $JOBENV OUTJSON=$OUTJSON sh -c "cd $W/apps/api && pnpm run test:prepare >/dev/null && pnpm exec node $H/vrun.mjs run --shard=$SHARD --reporter=default --reporter=blob --reporter=json --outputFile.json=\$OUTJSON" > $S/runner.log 2>&1 &
MAIN=$!
for f in pre "$@"; do
  read id < $C/hold
  hooktree
  python3 $H/r2/lanelist.py $R $MAIN $C/workers $S/hookpids > $S/ps-$id.txt
  python3 $H/r2/snap.py $S > $S/snap-$id.json
  ss -tuanpH > $S/ss-$id.txt
  fp $id
  [ "$id" = pre ] && echo "$*" > $C/lane
  echo ok > $C/ack
done
wait $MAIN; rc=$?; cp $C/out/* $S/ 2>/dev/null; echo $rc > $S/main-exit-raw
# a non-zero exit that the runner plugin attributes to file reds only (no unhandled error) is not a prelude or teardown red
python3 -c "import json,sys; o=json.load(open('$S/outcome.json')); sys.exit(0 if o['unhandledErrors']==0 and (o['exitCode']==0 or o['failedFiles']>0) else 1)" 2>/dev/null && [ $rc -le 1 ] && echo 0 > $S/main-exit || echo $rc > $S/main-exit
dbwait; sh $H/r2/fp2.sh 127.0.0.1 5432 rekey rekey > $S/fpall-end.txt 2>&1
kill -INT $PM; for i in $(seq 1 200); do kill -0 $PM 2>/dev/null || break; sleep 0.05; done
echo "lane $n done"
