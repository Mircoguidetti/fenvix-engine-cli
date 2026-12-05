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
# MODE prelude: Probe Q's C1: a lane from the job-start database that runs the job's prelude (globalSetup) once: at
#              the pre hold its database is fingerprinted (prefp, plain) and copied (pg/iu/var/lib/postgresql/snap), and
#              every process of the lane is ended. run_m.sh starts the lanes from that copy (LFROM).
# Probe Q's read-set data (lane mode): the server's per-relation counters at every main hold (stats-<id>.json) and at
# the end, after the job's backends have exited (stats-end.json, catalog.json); at the pre hold the plain fingerprint
# (prefp, C1's idempotence check against the prelude's). The lane side's reset-hold fingerprint is taken from a copy
# (pg_basebackup, then a throwaway server on it), so the fingerprint's own reads never move the lane's counters.
# Reset holds ("R <key>" on the hold FIFO, from the worker after the first test's beforeEach hooks; ack on rack): for a
# slice's first file (LANES/slices.json) the engine takes the service fingerprint (svcfp.py: plain and canon) and closes
# the proxy interval (rbytes-<key>.json); other reset holds are acked at once.
set -u
n=$1; MODE=$2; S=/lanes/$n; R=$S/root; H=$(cd $(dirname $0) && pwd)
export PGAPPNAME=fenvix-harness   # RL4 (scan-b): every harness connection is named; the job runs under env -i and does not inherit it
. $H/${APP:-rekey}/testenv.sh; . $H/${APP:-rekey}/app.sh   # APIDIR from the caller wins (a probe fixture project for P4)
export FP_USER=$DBUSER FP_PASSWORD=$DBPASS FP_DB=$DBMAINT READSET_DB=$DBNAME
PG=${PGSRC:-/srv/s0/pg}
SUEX=$(cat $PG/suexec 2>/dev/null || echo su-exec); PGD=$(cat $PG/pgdata 2>/dev/null || echo /var/lib/postgresql/data)   # from pgcopy.sh: the image's own
sh $H/mklane.sh $n
[ "$MODE" != wj ] && { ip link set lo up; python3 $H/mirror_if.py /lanes/hostif.json > $S/mirror.log 2>&1 || echo "M3b mirror failed" > $S/error; }   # M3b
[ "$MODE" = wj ] && mount --bind /dev/pts $R/dev/pts
C=$S/ctl; mkdir -p $C/m $C/out; mkfifo $C/hold $C/ack $C/rack; chmod -R 777 $C; mkdir -p $R/run/fenvix; mount --bind $C $R/run/fenvix
if [ -n "${VPKG:-}" ]; then python3 $H/patch_vitest4.py $R "$VPKG" > $S/patch.log 2>&1 || { echo "patch failed" > $S/error; }
else python3 $H/patch_vitest.py $R "$VCHUNK" "$RCHUNK" > $S/patch.log 2>&1 || { echo "patch failed" > $S/error; }; fi
readlink /proc/self/ns/mnt | tr -dc 0-9 > $S/ns; while [ ! -e $S/go ]; do sleep 0.1; done
python3 $H/snap.py $S > $S/snap-0.json
cat /proc/sys/net/ipv4/ip_local_port_range > $S/portrange.txt
: > $S/hookpids
stats(){ [ "$MODE" = lane ] && [ -z "${NODB:-}" ] || return 0
  if [ -n "${SCAN:-}" ] && [ -n "${3:-}" ]; then   # the scan: sample only when no client backend is left (30 s at most), else mark the hold unflushed
    local i k; for i in $(seq 1 300); do
      k=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15432 -U $DBUSER -d $DBMAINT -qAtX -c "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()" 2>/dev/null)
      [ "$k" = 0 ] && break; sleep 0.1; done
    [ "$k" = 0 ] || echo "$3" >> $S/unflushed
    echo "$3 $i" >> $S/flushwait; fi
  PGPASSWORD=$DBPASS python3 $H/readset.py ${2:-stats} 127.0.0.1 15432 $DBUSER $DBNAME > $1 2>&1; return 0; }
ht(){ echo "$1 $2 $(date +%s%N)" >> $S/holdtimes; }
copyfp(){ # KEY : the lane's fingerprint at a reset hold, from a copy of its database (no read in the lane's server)
  local c=/var/lib/postgresql/rsnap-$1; local t=$(date +%s%N)
  chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D $c -X stream -c fast > $S/rsnap-$1.log 2>&1
  rm -f $D/img$c/postmaster.pid
  chroot $D/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin:/usr/lib/postgresql/$(cat $PG/major 2>/dev/null)/bin $SUEX postgres postgres -D $c -c listen_addresses=127.0.0.1 -p 15433 -c unix_socket_directories=/tmp >> $S/rsnap-$1.log 2>&1 & local cp=$!
  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15433 && break; sleep 0.05; done
  FP_ITEMS=$S/rfp-$1.items python3 $H/svcfp.py 15433 $S/jobstart-fn.txt > $S/rfp-$1.txt 2>&1
  # CAPDUMP (cap probe harness, patch P3): "KEY[:rel,rel...] ..." names holds; at a named hold the copy's relations
  # (the listed ones, else every user relation of the job's databases) are dumped, one sorted text row per line, to
  # rdump-KEY/<db>.<relation>.txt, before the copy goes. Unset: nothing is dumped.
  local spec; for spec in ${CAPDUMP:-}; do [ "${spec%%:*}" = "$1" ] || continue
    local want="" rels db r; [ "$spec" != "${spec#*:}" ] && want=$(echo "${spec#*:}" | tr ',' ' '); mkdir -p $S/rdump-$1
    for db in $(echo $DBNAME | tr ',' ' '); do
      rels=$want; [ -n "$rels" ] || rels=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15433 -U $DBUSER -d $db -qAtX -c "select c.oid::regclass::text from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind in ('r','m','p') and n.nspname not in ('pg_catalog','information_schema','pg_toast') order by 1")
      for r in $rels; do PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15433 -U $DBUSER -d $db -qAtX -c "select t::text from $r t order by 1" > $S/rdump-$1/$db.$r.txt 2>&1; done
    done; done
  # RL4 FULLDUMP (scan-b): every user relation and sequence of the job's databases, from the same copy (fulldump.sh)
  if [ -n "${FULLDUMP:-}" ]; then DBNAME=$DBNAME DBUSER=$DBUSER DBPASS=$DBPASS bash $H/fulldump.sh $1 $S/fdump-$1 15433; [ "$(cat $S/fdump-$1.ms 2>/dev/null || echo 0)" -gt 30000 ] && touch $S/fdump-over30s; fi
  kill -INT $cp; wait $cp 2>/dev/null; rm -rf $D/img$c
  echo "reset fingerprint from a copy: $(( ($(date +%s%N)-t)/1000000 )) ms" >> $S/rsnap-$1.log; }
mark(){ { [ "$MODE" = wj ] || [ -n "${NODB:-}" ]; } && return 0; python3 -c "import socket,sys;s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);s.sendall(b'mark\n');print(s.recv(1<<20).decode().strip())" $S/proxy.sock > $1 2>&1; }
D=$S/pg
if [ "$MODE" != wj ] && [ -z "${NODB:-}" ]; then   # NODB=1: a fixture project with no service
  LOWER=${LFROM:-$PG/base}; { [ "$MODE" = verify ] || [ "$MODE" = fresh ]; } && LOWER=$VFROM; [ "$MODE" = prelude ] && LOWER=$PG/base
  mkdir -p $D/iu $D/iw $D/du $D/dw $D/img
  chown $(cat $PG/owner) $D/du; chmod 700 $D/du
  mount -t overlay pgroot$n -o lowerdir=$PG/img,upperdir=$D/iu,workdir=$D/iw $D/img
  mkdir -p $D/img$PGD; chown $(cat $PG/owner) $D/img$PGD
  mount -t overlay pgdata$n -o lowerdir=$LOWER,upperdir=$D/du,workdir=$D/dw $D/img$PGD
  mount -t proc proc $D/img/proc; mount -t tmpfs -o mode=755 pgdev$n $D/img/dev
  for d in null zero random urandom; do touch $D/img/dev/$d; mount --bind /dev/$d $D/img/dev/$d; done
  mkdir -p $D/img/dev/shm; mount -t tmpfs -o mode=1777 pgshm$n $D/img/dev/shm
  rm -f $D/img$PGD/postmaster.pid
  # the lane database authenticates the job's client as the service does (lane_hba.py); undecidable: no database (fail-closed)
  python3 $H/lane_hba.py $PG/pg_hba.orig "$(cat $PG/gateway)" > $S/pg_hba.lane 2> $S/pg_hba.err && cat $S/pg_hba.lane > $D/img$PGD/pg_hba.conf || \
    { echo "lane pg_hba not decided: $(cat $S/pg_hba.err)" > $S/error; echo nodb > $S/main-exit; exit 1; }
  # RL4 (scan-b, 2026-12-05): every lane-side Postgres logs every statement as JSON (application_name, user, pid), with bind parameters
  PGLOG="-c log_statement=all -c log_parameter_max_length=-1 -c log_destination=jsonlog -c logging_collector=on -c log_directory=/var/log/fenvix-pg -c log_filename=pg -c log_rotation_size=0 -c log_rotation_age=0"
  # RL5 (scan-b, 2026-12-05, R2-13): every statement a DO block, function or trigger executes is logged too, in the same jsonlog
  # (auto_explain: nested statements, every duration, JSON plans without VERBOSE, row counts without timing, trigger calls)
  PGLOG="$PGLOG -c shared_preload_libraries=auto_explain -c auto_explain.log_min_duration=0 -c auto_explain.log_nested_statements=on -c auto_explain.log_format=json -c auto_explain.log_analyze=on -c auto_explain.log_timing=off -c auto_explain.log_triggers=on"
  # RL5 (scan-b): the log lives outside PGDATA, so pg_basebackup (every hold) does not copy it (rekey-rl5-1 filled the disk that way)
  mkdir -p $D/img/var/log/fenvix-pg; chown $(cat $PG/owner) $D/img/var/log/fenvix-pg; chmod 700 $D/img/var/log/fenvix-pg
  chroot $D/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin:/usr/lib/postgresql/$(cat $PG/major 2>/dev/null)/bin PGDATA=$PGD \
    $SUEX postgres postgres -D $PGD -c listen_addresses=127.0.0.1 -p 15432 $PGLOG > $S/pg.log 2>&1 &
  PGPID=$!
  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15432 && break; sleep 0.05; done
  if ! pg_isready -q -h 127.0.0.1 -p 15432; then   # no database within 60 s: the lane ends, its boundary or file fails
    echo "lane database did not start" > $S/error; echo nodb > $S/main-exit; kill -9 $PGPID 2>/dev/null; exit 1; fi
  python3 $H/proxy.py ${JOBPGPORT:-5432} 15432 $S/proxy.sock > $S/proxy.log 2>&1 & PXPID=$!
  for i in $(seq 1 1200); do [ -S $S/proxy.sock ] && break; sleep 0.05; done
  echo "$PGPID $PXPID" > $S/hookpids
  # relfilenodes at job start: from this lane's own copy of the job-start data; a verification lane uses lane 1's
  # SERIAL2=1 (the determinism probe): lane 2 takes lane 1's file, so both lanes judge with the same jobstart-fn.txt
  if [ "$MODE" = verify ] || [ "$MODE" = fresh ]; then cp /lanes/1/jobstart-fn.txt $S/jobstart-fn.txt
  elif [ "$MODE" = lane ] && [ "${SERIAL2:-}" = 1 ] && [ "$n" != 1 ]; then
    for i in $(seq 1 6000); do [ -e /lanes/1/jobstart-fn.done ] && break; sleep 0.05; done; cp /lanes/1/jobstart-fn.txt $S/jobstart-fn.txt
  else python3 $H/svcfp.py 15432 $S/jobstart-fn.txt --jobstart; [ "${SERIAL2:-}" = 1 ] && touch $S/jobstart-fn.done; fi
fi
( chroot $R setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $APIDIR && exec $(testcmd /run/fenvix/out/results.json)" > $S/console.txt 2>&1
  echo $? > $S/main-exit; echo __exit > $C/hold ) &
FIRSTS=""; LAST=""
while :; do
  read id rest < $C/hold
  [ "$id" = __exit ] && break
  if [ "$id" = R ]; then   # a reset hold, key in $rest
    ht rarr $rest
    case " $FIRSTS " in *" $rest "*)
      if [ -z "${NODB:-}" ] && { [ "$MODE" = lane ] || [ "$MODE" = fresh ]; }; then copyfp $rest
      elif [ -z "${NODB:-}" ]; then FP_ITEMS=$S/rfp-$rest.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/rfp-$rest.txt 2>&1; fi
      mark $S/rbytes-$rest.json
      python3 $H/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-R$rest.txt;;
    esac
    if [ "$MODE" = verify ]; then echo killed > $S/main-exit; kill -9 -1 2>/dev/null; break; fi
    if [ "$MODE" = fresh ]; then case " $FIRSTS " in *" $rest "*) echo killed > $S/main-exit; kill -9 -1 2>/dev/null; break;; esac; fi
    ht rack $rest; echo ok > $C/rack; continue
  fi
  ht arr $id
  python3 $H/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-$id.txt
  python3 $H/snap.py $S > $S/snap-$id.json
  ss -tuanpH > $S/ss-$id.txt
  mark $S/bytes-$id.json
  if [ "$id" = pre ] && [ "$MODE" = prelude ]; then   # C1: the prelude has run; fingerprint and copy, then end the lane
    FP_ITEMS=$S/prefp.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/prefp.txt 2>&1
    t=$(date +%s%N); chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D /var/lib/postgresql/snap -X stream -c fast > $S/snap-db.log 2>&1
    echo "db copy after the prelude: exit $? $(( ($(date +%s%N)-t)/1000000 )) ms" >> $S/snap-db.log
    rm -f $D/iu/var/lib/postgresql/snap/postmaster.pid
    echo killed > $S/main-exit; kill -9 -1 2>/dev/null; break
  fi
  if [ "$id" = pre ] && [ "$MODE" = lane ] && [ -z "${NODB:-}" ]; then FP_ITEMS=$S/prefp.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/prefp.txt 2>&1; fi
  stats $S/stats-$id.json stats $id
  if [ "$id" = pre ]; then
    cp $C/out/order $S/order; touch $S/at-pre
    while [ ! -e $S/assign ]; do sleep 0.1; done
    if [ -e $S/keys.json ]; then cp $S/keys.json $C/keys; else cp /lanes/keys.json $C/keys; fi
    [ "$MODE" != wj ] && cp $S/assign $C/lane
    FIRSTS=$(python3 -c "import json; print(' '.join(s['first'] for s in json.load(open('/lanes/slices.json'))))" 2>/dev/null)
    [ -n "${SCAN:-}" ] && FIRSTS=$(python3 -c "import json; print(' '.join(json.load(open('/lanes/keys.json')).values()))")   # the scan: every reset hold
    [ "$MODE" = fresh ] && FIRSTS=$(cat $S/firsts)
    LAST=$(python3 -c "import json,sys; k=json.load(open(sys.argv[1])); a=open(sys.argv[2]).read().split(); print(k[a[-1]] if a else '')" $C/keys $S/assign 2>/dev/null)
  fi
  if [ "$MODE" = lane ] && [ -z "${NODB:-}" ] && [ -n "$LAST" ] && [ "$id" = "$LAST" ]; then
    t=$(date +%s%N)
    chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D /var/lib/postgresql/snap -X stream -c fast > $S/snap-db.log 2>&1
    echo "db copy at the last hold: exit $? $(( ($(date +%s%N)-t)/1000000 )) ms" >> $S/snap-db.log
  fi
  ht ack $id; echo ok > $C/ack
done
while [ ! -e $S/main-exit ]; do sleep 0.1; done
if [ "$MODE" = lane ] && [ -z "${NODB:-}" ]; then   # the end of the slice: wait for the job's backends to exit (their counters flush), then read
  for i in $(seq 1 300); do
    n=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15432 -U $DBUSER -d $DBMAINT -qAtX -c "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()" 2>/dev/null)
    [ "$n" = 0 ] && break; sleep 0.1; done
  echo "client backends left at the end: ${n:-?}" > $S/stats-end.log
  stats $S/stats-end.json; stats $S/catalog.json catalog
fi
[ "$MODE" != verify ] && [ "$MODE" != prelude ] && [ "$MODE" != fresh ] && kill -INT $(cat $S/hookpids) 2>/dev/null; sleep 1
cp $D/iu/var/log/fenvix-pg/pg.json $S/pg.json 2>/dev/null   # RL4/RL5: the lane Postgres's JSON statement log (RL5: outside PGDATA)
cp $C/out/* $S/ 2>/dev/null; cp $C/workers $C/main $S/ 2>/dev/null; echo "lane $n done"
