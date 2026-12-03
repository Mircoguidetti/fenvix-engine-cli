#!/bin/bash
# run_lane_m.sh N MODE : one lane under the method change (block A step-1 trip, section 5), from run_lane.sh.
# MODE lane:   as run_lane.sh's lane, with M2's services: the lane's Postgres listens on 127.0.0.1:15432 and the engine
#              proxy (proxy.py, byte hashes per connection and hold interval) serves the job's port 5432; both are
#              outside the job's tree (hookpids). At every main hold the proxy's interval is closed (bytes-<id>.json).
#              At the hold for the last file of the lane's list the lane's database is copied (pg_basebackup over the
#              local socket, pg/iu/snap): the true state the next slice's verification lane starts from.
# MODE verify: the verification lane of M2's boundary check: a fresh lane from the job-start filesystem whose database
#              starts from VFROM (lane i-1's copy at its last hold); its lane file is slice i's first file. At that
#              file's reset hold it records and the lane is ended (every process of its pid namespace killed).
# MODE wj:     as run_lane.sh's wj (host network, the job's real services, no proxy).
# Reset holds ("R <key>" on the hold FIFO, from the worker after the first test's beforeEach hooks; ack on rack): for a
# slice's first file (LANES/slices.json) the engine takes the service fingerprint (svcfp.py: plain and canon) and closes
# the proxy interval (rbytes-<key>.json); other reset holds are acked at once.
set -u
n=$1; MODE=$2; S=/lanes/$n; R=$S/root; H=$(cd $(dirname $0) && pwd)
. $H/rekey/testenv.sh
APIDIR=${APIDIR:-/home/runner/rekey/apps/api}   # the project directory (a probe fixture project for P4)
PG=${PGSRC:-/srv/s0/pg}
sh $H/mklane.sh $n
[ "$MODE" != wj ] && { ip link set lo up; python3 $H/mirror_if.py /lanes/hostif.json > $S/mirror.log 2>&1 || echo "M3b mirror failed" > $S/error; }   # M3b
[ "$MODE" = wj ] && mount --bind /dev/pts $R/dev/pts
C=$S/ctl; mkdir -p $C/m $C/out; mkfifo $C/hold $C/ack $C/rack; chmod -R 777 $C; mkdir -p $R/run/fenvix; mount --bind $C $R/run/fenvix
python3 $H/patch_vitest.py $R "$VCHUNK" "$RCHUNK" > $S/patch.log 2>&1 || { echo "patch failed" > $S/error; }
readlink /proc/self/ns/mnt | tr -dc 0-9 > $S/ns; while [ ! -e $S/go ]; do sleep 0.1; done
python3 $H/snap.py $S > $S/snap-0.json
cat /proc/sys/net/ipv4/ip_local_port_range > $S/portrange.txt
: > $S/hookpids
mark(){ { [ "$MODE" = wj ] || [ -n "${NODB:-}" ]; } && return 0; python3 -c "import socket,sys;s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);s.sendall(b'mark\n');print(s.recv(1<<20).decode().strip())" $S/proxy.sock > $1 2>&1; }
D=$S/pg
if [ "$MODE" != wj ] && [ -z "${NODB:-}" ]; then   # NODB=1: a fixture project with no service
  LOWER=$PG/base; [ "$MODE" = verify ] && LOWER=$VFROM
  mkdir -p $D/iu $D/iw $D/du $D/dw $D/img
  chown $(cat $PG/owner) $D/du; chmod 700 $D/du
  mount -t overlay pgroot$n -o lowerdir=$PG/img,upperdir=$D/iu,workdir=$D/iw $D/img
  mount -t overlay pgdata$n -o lowerdir=$LOWER,upperdir=$D/du,workdir=$D/dw $D/img/var/lib/postgresql/data
  mount -t proc proc $D/img/proc; mount -t tmpfs -o mode=755 pgdev$n $D/img/dev
  for d in null zero random urandom; do touch $D/img/dev/$d; mount --bind /dev/$d $D/img/dev/$d; done
  mkdir -p $D/img/dev/shm; mount -t tmpfs -o mode=1777 pgshm$n $D/img/dev/shm
  rm -f $D/img/var/lib/postgresql/data/postmaster.pid
  chroot $D/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin PGDATA=/var/lib/postgresql/data \
    su-exec postgres postgres -D /var/lib/postgresql/data -c listen_addresses=127.0.0.1 -p 15432 > $S/pg.log 2>&1 &
  PGPID=$!
  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15432 && break; sleep 0.05; done
  if ! pg_isready -q -h 127.0.0.1 -p 15432; then   # no database within 60 s: the lane ends, its boundary or file fails
    echo "lane database did not start" > $S/error; echo nodb > $S/main-exit; kill -9 $PGPID 2>/dev/null; exit 1; fi
  python3 $H/proxy.py 5432 15432 $S/proxy.sock > $S/proxy.log 2>&1 & PXPID=$!
  for i in $(seq 1 1200); do [ -S $S/proxy.sock ] && break; sleep 0.05; done
  echo "$PGPID $PXPID" > $S/hookpids
  # relfilenodes at job start: from this lane's own copy of the job-start data; a verification lane uses lane 1's
  if [ "$MODE" = verify ]; then cp /lanes/1/jobstart-fn.txt $S/jobstart-fn.txt; else python3 $H/svcfp.py 15432 $S/jobstart-fn.txt --jobstart; fi
fi
( chroot $R setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $APIDIR && exec $(testcmd /run/fenvix/out/results.json)" > $S/console.txt 2>&1
  echo $? > $S/main-exit; echo __exit > $C/hold ) &
FIRSTS=""; LAST=""
while :; do
  read id rest < $C/hold
  [ "$id" = __exit ] && break
  if [ "$id" = R ]; then   # a reset hold, key in $rest
    case " $FIRSTS " in *" $rest "*)
      [ -z "${NODB:-}" ] && FP_ITEMS=$S/rfp-$rest.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/rfp-$rest.txt 2>&1; mark $S/rbytes-$rest.json
      python3 $H/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-R$rest.txt;;
    esac
    if [ "$MODE" = verify ]; then echo killed > $S/main-exit; kill -9 -1 2>/dev/null; break; fi
    echo ok > $C/rack; continue
  fi
  python3 $H/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-$id.txt
  python3 $H/snap.py $S > $S/snap-$id.json
  ss -tuanpH > $S/ss-$id.txt
  mark $S/bytes-$id.json
  if [ "$id" = pre ]; then
    cp $C/out/order $S/order; touch $S/at-pre
    while [ ! -e $S/assign ]; do sleep 0.1; done
    if [ -e $S/keys.json ]; then cp $S/keys.json $C/keys; else cp /lanes/keys.json $C/keys; fi
    [ "$MODE" != wj ] && cp $S/assign $C/lane
    FIRSTS=$(python3 -c "import json; print(' '.join(s['first'] for s in json.load(open('/lanes/slices.json'))))" 2>/dev/null)
    LAST=$(python3 -c "import json,sys; k=json.load(open(sys.argv[1])); a=open(sys.argv[2]).read().split(); print(k[a[-1]] if a else '')" $C/keys $S/assign 2>/dev/null)
  fi
  if [ "$MODE" = lane ] && [ -z "${NODB:-}" ] && [ -n "$LAST" ] && [ "$id" = "$LAST" ]; then
    t=$(date +%s%N)
    chroot $D/img su-exec postgres pg_basebackup -h /var/run/postgresql -p 15432 -U rekey -D /var/lib/postgresql/snap -X stream -c fast > $S/snap-db.log 2>&1
    echo "db copy at the last hold: exit $? $(( ($(date +%s%N)-t)/1000000 )) ms" >> $S/snap-db.log
  fi
  echo ok > $C/ack
done
while [ ! -e $S/main-exit ]; do sleep 0.1; done
[ "$MODE" != verify ] && kill -INT $(cat $S/hookpids) 2>/dev/null; sleep 1
cp $C/out/* $S/ 2>/dev/null; cp $C/workers $C/main $S/ 2>/dev/null; echo "lane $n done"
