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
# (a low-level backup copied on the hold, then, after the release, a throwaway server on it recovered to the hold's stop
# LSN: snapfp_hold, snapfp_after), so the fingerprint's own reads never move the lane's counters. Outputs of the reset-hold
# fix: rh-<key>.* (the on-hold part), rsnap-<key>.log, overbound ("overbound <key> <ms>": WJ in lane mode, the cut not
# provable in the scan), nolowlevel ("<key> <error>": WJ).
# Reset holds ("R <key>" on the hold FIFO, from the worker after the first test's beforeEach hooks; ack on rack): for a
# slice's first file (LANES/slices.json) the engine takes the service fingerprint (svcfp.py: plain and canon) and closes
# the proxy interval (rbytes-<key>.json); other reset holds are acked at once.
set -u
n=$1; MODE=$2; S=/lanes/$n; R=$S/root; H=$(cd $(dirname $0) && pwd)
. $H/${APP:-rekey}/testenv.sh; . $H/${APP:-rekey}/app.sh   # APIDIR from the caller wins (a probe fixture project for P4)
export FP_USER=$DBUSER FP_PASSWORD=$DBPASS FP_DB=$DBMAINT READSET_DB=$DBNAME
# E1 (the e1 switch, new-brain specs/20261205-e1-readset.md work 2): the lane logs and dumps e1 judges from. Unset: nothing
# below changes. Taken from scan-b's RL4/RL5 runner (8f5ac037f, 39eca7c0b): every harness connection is named (I3), the
# lane Postgres logs every statement and every nested statement as JSON outside PGDATA (I4, R2-12, R2-13), and every reset
# hold's copy is dumped in full (P2-B4: fulldump.sh, fdump-<key>).
[ -n "${E1:-}" ] && export PGAPPNAME=fenvix-harness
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
ht(){ HT=$(date +%s%N); echo "$1 $2 $HT" >> $S/holdtimes; }
# The reset-hold fix (new-brain main-eng-review-reset-hold-20261205.md, finding 1 with the round-1 patches): the lane's
# fingerprint at a reset hold is still taken from a copy of its database (no read in the lane's server: the read-set
# counters stay still), but only the copy is made on the hold (snapfp_hold); the copy server, svcfp, CAPDUMP and the
# teardown run after the release (snapfp_after), one at a time per lane.
RB=${RHOLD_BOUND_MS:-3000}   # the bound on the worker's wait, R to rack. RH-A3 (reset-hold amendment 1, rule 10): twice the largest on-hold time MEASURED across the scanned apps (capir 1567 ms under RH-A2: 3134 ms), capped at 3000 ms; 2.3x below the smallest known sensitivity (capir: fails from a 7000 ms hold). DECLARED; the exam's count of engine-caused reds checks it
RQ=""                        # the queued after-parts (pids), waited for at __exit
snapfp_hold(){ # KEY T0 BOUND_MS (0: no bound) : sets RHS to ok, tablespace, copyfail, nolow or over
  local k=$1 t0=$2 b=$3 c=/var/lib/postgresql/rsnap-$1 P=$S/rh-$1 L=$S/rsnap-$1.log; local C=$D/img$c dl=$(( $2 + $3*1000000 )) hp m
  RHS=ok; rm -rf $C $D/ru-$k $P.psql   # RH-A2: the copy is $D/ru-<key>, the upper layer only
  m=$(cat $PG/major 2>/dev/null)
  if ! [ "${m:-0}" -ge 15 ] 2>/dev/null; then   # P-I4: no pg_backup_start below 15: WJ at once, no slow fallback
    RHS=nolow; echo "$k Postgres major ${m:-unknown} is below 15" >> $S/nolowlevel
    echo "reset hold: no low-level backup (Postgres major ${m:-unknown} is below 15)" | tee -a $L > $S/rfp-$k.txt; return; fi
  # P-B3, the disk gate: the store's free space must be at least twice the lane's data directory; else wait (in the bound)
  local need=$(( 2 * $(du -sk $D/du 2>/dev/null | cut -f1) ))
  while [ "$(df -k --output=avail $D/iu | tail -1)" -lt $need ]; do
    if [ $b -gt 0 ] && [ $(date +%s%N) -ge $dl ]; then RHS=over; break; fi; sleep 0.05; done
  if [ $RHS = ok ]; then   # P-I2: the on-hold part runs under a timeout equal to the bound, as its own process group
    rm -f $P.pg; setsid -w bash $H/rhold_hold.sh $P $D/du $D/ru-$k fenvix_r_$n $D/img$PGD & hp=$!
    while [ ! -e $P.psql ] && kill -0 $hp 2>/dev/null; do
      if [ $b -gt 0 ] && [ $(date +%s%N) -ge $dl ]; then
        [ -s $P.pg ] && kill -KILL -- -$(cat $P.pg) 2>/dev/null; kill -KILL $hp 2>/dev/null; RHS=over; break; fi; sleep 0.01; done
    wait $hp 2>/dev/null
  fi
  if [ $RHS = over ]; then   # the session ends with psql: the backup is aborted, the slot dropped; the copy is deleted
    echo "reset hold over bound: on-hold part stopped at $(( ($(date +%s%N)-t0)/1000000 )) ms (bound $b ms)" | tee -a $L > $S/rfp-$k.txt
    rm -rf $D/ru-$k & return; fi
  if [ ! -e $P.copy ]; then   # P-I4: the slot or pg_backup_start refused (psql ended before the copy)
    RHS=nolow; m=$(grep -m1 . $P.err 2>/dev/null); [ -n "$m" ] || [ -e $P.psql ] || m="hold script ended with no psql status: $(grep -m1 . $P.sherr 2>/dev/null)"
    echo "$k ${m:-psql exit $(cat $P.psql 2>/dev/null)}" >> $S/nolowlevel
    echo "reset hold: no low-level backup (${m:-psql exit $(cat $P.psql 2>/dev/null)})" | tee -a $L > $S/rfp-$k.txt; rm -rf $D/ru-$k & return; fi
  m=$(cat $P.copy)
  if [ "$m" = tablespace ]; then RHS=tablespace; m="reset hold: tablespace, no split copy"   # P-B1
  elif [ "$m" != ok ]; then RHS=copyfail; m="reset hold: $m"                                # P-B2
  elif [ "$(cat $P.psql)" != 0 ]; then RHS=copyfail; m="reset hold: copy failed: pg_backup_stop: $(grep -m1 . $P.err)"
  elif [ "$(cut -d' ' -f1 $P.wal 2>/dev/null)" != ok ]; then RHS=copyfail; m="reset hold: copy failed: $(cat $P.wal 2>/dev/null)"
  else echo "on-hold part: $(( ($(date +%s%N)-t0)/1000000 )) ms from R; copy: $(cat $P.copy); wal: $(cat $P.wal)" >> $L; return; fi
  echo "$m" | tee -a $L > $S/rfp-$k.txt; rm -rf $D/ru-$k & }   # no canon line: the boundary is not held (boundary.py judge, R5)
snapfp_after(){ # KEY : after the release: the copy recovers to the stop LSN, then svcfp, CAPDUMP and the teardown
  local k=$1 c=/var/lib/postgresql/rsnap-$1 t=$(date +%s%N) cp i; local C=$D/img$c
  # RH-A2: the copy server's data directory is an overlay: the copied upper layer over the job-start copy ($LOWER)
  echo "sizes: upper copy $(du -sk $D/ru-$k | cut -f1) kB, lane upper $(du -sk $D/du | cut -f1) kB, merged $(du -sk $D/img$PGD | cut -f1) kB" >> $S/rsnap-$k.log
  mkdir -p $C $D/rw-$k/u $D/rw-$k/w; chown --reference=$D/du $C $D/rw-$k/u; chmod 700 $C $D/rw-$k/u
  mount -t overlay rs$n-$k -o lowerdir=$D/ru-$k:$LOWER,upperdir=$D/rw-$k/u,workdir=$D/rw-$k/w,metacopy=off $C >> $S/rsnap-$k.log 2>&1 || echo "copy overlay mount failed" >> $S/rsnap-$k.log
  if [ -n "${F11:-}" ] && [ -s $R/tmp/f11path ]; then   # F11 (amendment 1): a file the lane deleted must be absent in the copy server's view
    f=$(head -1 $R/tmp/f11path); { [ -e "$C/$f" ] && echo "F11 $f present in the copy" || echo "F11 $f absent in the copy"; [ -e "$D/img$PGD/$f" ] && echo "F11 $f present in the lane" || echo "F11 $f absent in the lane"; } >> $S/rsnap-$k.log; fi
  touch $C/recovery.signal; chown --reference=$C/PG_VERSION $C/recovery.signal
  # finding 2: the recovery target is mandatory (the copy's WAL runs past the hold). M3: these settings change the
  # copy's "item server" hash; the judge never reads the server item (svcfp leaves it out of plain and canon,
  # readset.differing drops it), and it must never be added to the judge for copies.
  printf "recovery_target_lsn = '%s'\nrecovery_target_action = promote\nrestore_command = '/bin/false'\n" "$(cat $S/rh-$k.stoplsn)" >> $C/postgresql.auto.conf
  chroot $D/img /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin:/usr/lib/postgresql/$(cat $PG/major 2>/dev/null)/bin $SUEX postgres postgres -D $c -c listen_addresses=127.0.0.1 -p 15433 -c unix_socket_directories=/tmp -c hot_standby=off >> $S/rsnap-$k.log 2>&1 & cp=$!
  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15433 && break; kill -0 $cp 2>/dev/null || break; sleep 0.05; done
  FP_ITEMS=$S/.rfp-$k.items python3 $H/svcfp.py 15433 $S/jobstart-fn.txt > $S/.rfp-$k.txt 2>&1
  # E1 (P2-B4): every user relation and sequence of the copy, in full (fulldump.sh, scan-b RL4), both sides of every cut
  [ -n "${E1:-}" ] && DBNAME=$DBNAME DBUSER=$DBUSER DBPASS=$DBPASS bash $H/fulldump.sh $k $S/.fdump-$k 15433
  # CAPDUMP (cap probe harness, patch P3): "KEY[:rel,rel...] ..." names holds; at a named hold the copy's relations
  # (the listed ones, else every user relation of the job's databases) are dumped, one sorted text row per line, to
  # rdump-KEY/<db>.<relation>.txt, before the copy goes. Unset: nothing is dumped.
  local spec; for spec in ${CAPDUMP:-}; do [ "${spec%%:*}" = "$k" ] || continue
    local want="" rels db r; [ "$spec" != "${spec#*:}" ] && want=$(echo "${spec#*:}" | tr ',' ' '); mkdir -p $S/.rdump-$k
    for db in $(echo $DBNAME | tr ',' ' '); do
      rels=$want; [ -n "$rels" ] || rels=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15433 -U $DBUSER -d $db -qAtX -c "select c.oid::regclass::text from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind in ('r','m','p') and n.nspname not in ('pg_catalog','information_schema','pg_toast') order by 1")
      for r in $rels; do PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15433 -U $DBUSER -d $db -qAtX -c "select t::text from $r t order by 1" > $S/.rdump-$k/$db.$r.txt 2>&1; done
    done; done
  kill -INT $cp 2>/dev/null; wait $cp 2>/dev/null; umount $C 2>/dev/null; rm -rf $C $D/ru-$k $D/rw-$k
  [ -e $S/.rfp-$k.items ] && mv $S/.rfp-$k.items $S/rfp-$k.items; [ -d $S/.rdump-$k ] && mv $S/.rdump-$k $S/rdump-$k
  [ -d $S/.fdump-$k ] && mv $S/.fdump-$k $S/fdump-$k && mv $S/.fdump-$k.ms $S/fdump-$k.ms   # E1
  mv $S/.rfp-$k.txt $S/rfp-$k.txt   # finding 4: written under temporary names, then renamed
  echo "after-part (copy server, svcfp, CAPDUMP, teardown): $(( ($(date +%s%N)-t)/1000000 )) ms" >> $S/rsnap-$k.log; }
mark(){ { [ "$MODE" = wj ] || [ -n "${NODB:-}" ]; } && return 0; python3 -c "import socket,sys;s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);s.sendall(b'mark\n');print(s.recv(1<<20).decode().strip())" $S/proxy.sock > $1 2>&1; }
D=$S/pg
if [ "$MODE" != wj ] && [ -z "${NODB:-}" ]; then   # NODB=1: a fixture project with no service
  LOWER=${LFROM:-$PG/base}; { [ "$MODE" = verify ] || [ "$MODE" = fresh ]; } && LOWER=$VFROM; [ "$MODE" = prelude ] && LOWER=$PG/base
  mkdir -p $D/iu $D/iw $D/du $D/dw $D/img
  chown $(cat $PG/owner) $D/du; chmod 700 $D/du
  mount -t overlay pgroot$n -o lowerdir=$PG/img,upperdir=$D/iu,workdir=$D/iw $D/img
  mkdir -p $D/img$PGD; chown $(cat $PG/owner) $D/img$PGD
  mount -t overlay pgdata$n -o lowerdir=$LOWER,upperdir=$D/du,workdir=$D/dw,metacopy=off $D/img$PGD
  mount -t proc proc $D/img/proc; mount -t tmpfs -o mode=755 pgdev$n $D/img/dev
  for d in null zero random urandom; do touch $D/img/dev/$d; mount --bind /dev/$d $D/img/dev/$d; done
  mkdir -p $D/img/dev/shm; mount -t tmpfs -o mode=1777 pgshm$n $D/img/dev/shm
  rm -f $D/img$PGD/postmaster.pid
  # the lane database authenticates the job's client as the service does (lane_hba.py); undecidable: no database (fail-closed)
  python3 $H/lane_hba.py $PG/pg_hba.orig "$(cat $PG/gateway)" > $S/pg_hba.lane 2> $S/pg_hba.err && cat $S/pg_hba.lane > $D/img$PGD/pg_hba.conf || \
    { echo "lane pg_hba not decided: $(cat $S/pg_hba.err)" > $S/error; echo nodb > $S/main-exit; exit 1; }
  PGLOG=""; [ "$MODE" = lane ] && [ -n "${C1:-}" ] && [ -z "${SCAN:-}" ] && PGLOG="-c log_statement=all -c log_line_prefix=%m_[%p]_"   # Probe Q: the query that read a differing relation
  if [ -n "${E1:-}" ]; then   # E1: scan-b RL4 + RL5 settings, the log outside PGDATA (39eca7c0b: the copies never carry it)
    PGLOG="-c log_statement=all -c log_parameter_max_length=-1 -c log_destination=jsonlog -c logging_collector=on -c log_directory=/var/log/fenvix-pg -c log_filename=pg -c log_rotation_size=0 -c log_rotation_age=0"
    PGLOG="$PGLOG -c shared_preload_libraries=auto_explain -c auto_explain.log_min_duration=0 -c auto_explain.log_nested_statements=on -c auto_explain.log_format=json -c auto_explain.log_analyze=on -c auto_explain.log_timing=off -c auto_explain.log_triggers=on"
    mkdir -p $D/img/var/log/fenvix-pg; chown $(cat $PG/owner) $D/img/var/log/fenvix-pg; chmod 700 $D/img/var/log/fenvix-pg
  fi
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
  [ "$id" = __exit ] && { [ -n "$RQ" ] && wait $RQ; break; }   # finding 4: the queue ends before the lane does
  if [ "$id" = R ]; then   # a reset hold, key in $rest
    ht rarr $rest; T0=$HT; RHS=""
    case " $FIRSTS " in *" $rest "*)
      if [ -z "${NODB:-}" ] && [ "$MODE" = lane ]; then snapfp_hold $rest $T0 $RB
      elif [ -z "${NODB:-}" ] && [ "$MODE" = fresh ]; then   # P-B3: the lane ends at this hold: both parts, in order, no bound
        snapfp_hold $rest $T0 0; [ "$RHS" = ok ] && ( echo $BASHPID >> $S/hookpids; snapfp_after $rest )   # RH-E2: a subshell, so its pid is its own
      elif [ -z "${NODB:-}" ]; then FP_ITEMS=$S/rfp-$rest.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/rfp-$rest.txt 2>&1
        [ -n "${E1:-}" ] && DBNAME=$DBNAME DBUSER=$DBUSER DBPASS=$DBPASS bash $H/fulldump.sh $rest $S/fdump-$rest 15432   # E1: verify mode reads its own server (the lane ends here)
      fi
      mark $S/rbytes-$rest.json
      python3 $H/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-R$rest.txt;;
    esac
    if [ "$MODE" = verify ]; then echo killed > $S/main-exit; kill -9 -1 2>/dev/null; break; fi
    if [ "$MODE" = fresh ]; then case " $FIRSTS " in *" $rest "*) echo killed > $S/main-exit; kill -9 -1 2>/dev/null; break;; esac; fi
    ht rack $rest; echo ok > $C/rack
    if [ -n "$RHS" ] && [ "$MODE" = lane ]; then
      m=$(( (HT-T0)/1000000 ))   # finding 3: the worker's wait, R to rack, over the bound: WJ in lane mode, overbound in the scan
      [ "$RHS" = over ] || [ $m -gt $RB ] && echo "overbound $rest $m" >> $S/overbound
      # RH-E2: the after-part's first action writes its own pid into hookpids (before it waits on the lock), so
      # lanelist.py's under(pid, hooks) leaves it and its descendants (pg_isready, psql, the copy server) out
      [ "$RHS" = ok ] && { ( echo $BASHPID >> $S/hookpids; exec 9> $S/rq.lock; flock 9; snapfp_after $rest ) & RQ="$RQ $!"; }   # finding 4: one per lane at a time
    fi
    continue
  fi
  ht arr $id
  python3 $H/fdlist.py $R $S > $S/fd-$id.json 2> $S/fd-$id.err   # fd carry-over: every lane process's open fds, first, before the release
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
[ "$MODE" != verify ] && [ "$MODE" != prelude ] && [ "$MODE" != fresh ] && kill -INT $(head -1 $S/hookpids) 2>/dev/null; sleep 1   # RH-E2: line 1 is the database and proxy; the after-parts have ended (finding 4)
[ -n "${E1:-}" ] && [ -d $S/pg/img/var/log/fenvix-pg ] && cp $S/pg/img/var/log/fenvix-pg/pg.json $S/pg.json 2>/dev/null   # E1: the lane's statement log
cp $C/out/* $S/ 2>/dev/null; cp $C/workers $C/main $S/ 2>/dev/null; echo "lane $n done"
