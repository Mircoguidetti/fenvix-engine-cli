#!/bin/bash
# run_lane_n.sh N MODE : one node:test lane of block H's prototype (H-1, H-2), from M0's run_lane_m.sh (claude/m0-lanes).
# Run inside `nsenter --net=<the lane container's netns> unshare -m -p -f --propagation private` (run_n.sh): a lane has its
# own mount, pid and network namespaces (the network one is the empty --network none namespace of a Docker container, so
# the services' containers can join it).
# MODE lane:   the lane's own file list (N/assign, from assign_m.py before the lane starts) run by ONE detjs node:test
#              driver; every service of the job served at the job's own port from the step-start copies (SRCDIR/<svc>):
#              each Postgres by its image's server on a lane port behind the engine proxy (proxy.py: byte hashes per
#              connection and hold interval) on the job's port; the local Supabase's GoTrue (its image, on the lane's
#              Supabase copy) and auth proxy (the repository's own scripts/local-supabase/auth-proxy.mjs) on their job
#              ports. All of them outside the job's tree (hookpids).
# MODE verify: M2's verification lane: from VFROM/<svc> (lane i-1's end copies) with slice i's first file; at that file's
#              reset hold it records and the lane is ended.
# MODE wj:     the whole step serially (every file, one driver) in a lane from the step-start copies (block H: the job's
#              own services stay at job start, so a step after a laned step cannot use them; see REPORT-H.md).
# MODE unit:   a command that is not node:test (test:rls) as one unit: the engine itself holds "pre" before it starts
#              and the unit's key after it exits (no hook in the command's processes).
# Holds (hold.cjs in the job's processes, M0's FIFO protocol): at every main hold the lane's records are taken as in
# run_lane_m.sh (fd list, process list, store snapshot, socket table, proxy marks); at the reset hold of a slice's first
# file (and every reset hold in verify) the service fingerprint (svcfp.py on every Postgres, prefixed with the service's
# name) and the proxies' marks. Differences from run_lane_m.sh, each in REPORT-H.md: no Vitest patch (the hook is
# loaded through NODE_OPTIONS); no read-set statistics (Probe Q); the reset-hold fingerprint is read from the lane
# server directly while the job is held (no low-level copy: that copy served Probe Q's counters); the end copy of each
# Postgres is taken after the driver exits (servers stopped cleanly, merged data directory copied), not at the last hold.
set -u; [ -n "${LANEDEBUG:-}" ] && set -x
n=$1; MODE=$2; S=/lanes/$n; R=$S/root; H=$(cd $(dirname $0) && pwd); P=$H/proto
. $H/app.env; . $H/services.sh; . $STEPFILE   # STEPFILE: the step (CWD, TESTCMD for a lane file list, KIND)
sh $P/mklane.sh $n
ip link set lo up; python3 $P/mirror_if.py /lanes/hostif.json > $S/mirror.log 2>&1 || echo "M3b mirror failed" > $S/error
C=$S/ctl; mkdir -p $C/m $C/out; mkfifo $C/hold $C/ack $C/rack; chmod -R 777 $C; mkdir -p $R/run/fenvix; mount --bind $C $R/run/fenvix
readlink /proc/self/ns/mnt | tr -dc 0-9 > $S/ns; while [ ! -e $S/go ]; do sleep 0.1; done
python3 $P/snap.py $S > $S/snap-0.json
cat /proc/sys/net/ipv4/ip_local_port_range > $S/portrange.txt
: > $S/hookpids
ht(){ HT=$(date +%s%N); echo "$1 $2 $HT" >> $S/holdtimes; }
FROM=${LFROM:-/lanes/start}; [ "$MODE" = verify ] && FROM=$VFROM
HOOKPIDS=""
# --- the services. Each one is the job's own image run by Docker in this lane's network namespace (the lane's network is
# the namespace of the container nl-<run>-<lane>, which run_n.sh created with --network none); its data directory is a
# copy of FROM/<svc>/base under /srv/nt/ld (Docker's daemon reads it), its configuration the service's own with the
# lane's pg_hba (lane_hba.py, as run_lane_m.sh). The containers' processes are outside the job's tree.
LD=/srv/nt/ld/$RUNID/$n; mkdir -p $LD; NET=nl-$RUNID-$n
export PGAPPNAME=fenvix-harness   # H-10 c (I3): every harness connection is named; the job runs under env -i
for s in $PGSVCS; do svc $s; B=$FROM/$s
  cp -a $B/base $LD/$s; rm -f $LD/$s/postmaster.pid
  python3 $P/lane_hba.py /lanes/start/$s/pg_hba.orig "$(cat /lanes/start/$s/gateway)" > $S/pg_hba-$s.lane 2> $S/pg_hba-$s.err || \
    { echo "lane pg_hba of $s not decided: $(cat $S/pg_hba-$s.err)" > $S/error; echo nodb > $S/main-exit; exit 1; }
  V="-v $LD/$s:/var/lib/postgresql/data"
  if [ "$HBA" = data ]; then cat $S/pg_hba-$s.lane > $LD/$s/pg_hba.conf
  else cp -a /lanes/start/$s/etc $LD/$s-etc; cat $S/pg_hba-$s.lane > $LD/$s-etc/postgresql/pg_hba.conf
    V="$V -v $LD/$s-etc/postgresql:/etc/postgresql -v $LD/$s-etc/postgresql-custom:/etc/postgresql-custom"; fi
  # H-10 c (RL4's capture): every statement in jsonlog (log_statement=all, parameters whole), and auto_explain for the
  # statements a DO block, function or trigger executes (R2-13); the log directory is outside the data directory
  mkdir -p $LD/log-$s; chown $(cat /lanes/start/$s/owner) $LD/log-$s
  PRELOAD=auto_explain; [ "$s" = supa ] && PRELOAD="pg_stat_statements,pgaudit,plpgsql,plpgsql_check,pg_cron,pg_net,pgsodium,timescaledb,auto_explain,pg_tle,plan_filter,supabase_vault"
  LOGARGS="-c logging_collector=on -c log_destination=jsonlog -c log_directory=/pglog -c log_filename=pg -c log_statement=all -c log_parameter_max_length=-1 -c log_rotation_size=0 -c shared_preload_libraries=$PRELOAD -c auto_explain.log_min_duration=0 -c auto_explain.log_nested_statements=on -c auto_explain.log_format=json"
  docker run -d --name $NET-$s --network container:$NET $V -v $LD/log-$s:/pglog $IMG $CMD -c listen_addresses=127.0.0.1 -c port=$LP $LOGARGS > $S/cid-$s 2> $S/pg-$s.err
  docker inspect $NET-$s --format '{{.State.Pid}}' >> $S/cpids 2>/dev/null
done
for s in $PGSVCS; do svc $s
  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p $LP && break; sleep 0.05; done
  pg_isready -q -h 127.0.0.1 -p $LP || { docker logs $NET-$s > $S/pg-$s.log 2>&1; echo "lane database $s did not start" > $S/error; echo nodb > $S/main-exit; exit 1; }
  python3 $P/proxy.py $JP $LP $S/proxy-$s.sock > $S/proxy-$s.log 2>&1 & HOOKPIDS="$HOOKPIDS $!"
  for i in $(seq 1 1200); do [ -S $S/proxy-$s.sock ] && break; sleep 0.05; done
  if [ "$MODE" = verify ]; then cp /lanes/1/jobstart-fn-$s.txt $S/jobstart-fn-$s.txt
  else FP_USER=$U FP_PASSWORD=$PW FP_DB=$MAINT python3 $P/svcfp.py $LP $S/jobstart-fn-$s.txt --jobstart; fi
done
# GoTrue: its image with the container's own environment, its database URL on the lane's Supabase copy; the auth proxy:
# the repository's own scripts/local-supabase/auth-proxy.mjs, in the lane
svc supa
sed -e "s|@fenvix-db:5432/|@127.0.0.1:$LP/|" -e "s|^GOTRUE_API_PORT=.*|GOTRUE_API_PORT=15452|" -e "s|^GOTRUE_API_HOST=.*|GOTRUE_API_HOST=127.0.0.1|" /lanes/start/gotrue.env > $LD/gotrue.env
docker run -d --name $NET-gotrue --network container:$NET --env-file $LD/gotrue.env $GOTRUE_IMG > $S/cid-gotrue 2> $S/gotrue.err
docker inspect $NET-gotrue --format '{{.State.Pid}}' >> $S/cpids 2>/dev/null
for i in $(seq 1 600); do curl -sf http://127.0.0.1:15452/health >/dev/null && break; sleep 0.1; done
chroot $R /usr/bin/env -i PATH=/opt/node22/bin:/usr/bin:/bin GOTRUE_URL=http://127.0.0.1:15452 PORT=15453 node $SRC/scripts/local-supabase/auth-proxy.mjs > $S/authproxy.log 2>&1 &
HOOKPIDS="$HOOKPIDS $!"
for i in $(seq 1 300); do curl -sf http://127.0.0.1:15453/auth/v1/health >/dev/null && break; sleep 0.1; done
# H-10 h: both behind M0's proxy on their job ports (raw byte hashes): GoTrue 54321 -> 15452, auth proxy 54320 -> 15453
PROXY_RAW=1 python3 $P/proxy.py $GOTRUE_PORT 15452 $S/proxy-gotrue.sock > $S/proxy-gotrue.log 2>&1 & HOOKPIDS="$HOOKPIDS $!"
PROXY_RAW=1 python3 $P/proxy.py $AUTHPROXY_PORT 15453 $S/proxy-authproxy.sock > $S/proxy-authproxy.log 2>&1 & HOOKPIDS="$HOOKPIDS $!"
for i in $(seq 1 300); do [ -S $S/proxy-gotrue.sock ] && [ -S $S/proxy-authproxy.sock ] && break; sleep 0.05; done
curl -sf http://127.0.0.1:$AUTHPROXY_PORT/auth/v1/health >/dev/null || { docker logs $NET-gotrue > $S/gotrue.log 2>&1; echo "lane auth service did not answer" > $S/error; }
echo $HOOKPIDS > $S/hookpids
# H-10 a: the lane's service list, before the job starts: each job port a lane service listens on, with its listener's pid
ss -ltnpH | awk -v want=" $SVCPORTS_PG $SVCPORTS_HTTP " '{n=split($4,a,":"); p=a[n]; if (index(want, " " p " ")) { match($0, /pid=[0-9]+/); print p, substr($0, RSTART+4, RLENGTH-4) }}' | sort -un > $S/services.txt
# H-10 b: the engine's run directory, per lane and lane-private: the lane's own empty directory mounted on <project>/.detjs
# in this lane's mount namespace (no lane sees another's, nor the job-start tree's). H-10 f: /tmp and HOME (/root) are
# lane-private already: mklane.sh overlays every data mount, / included, with the lane's own upper (N/mounts).
if [ "$KIND" != unit ]; then mkdir -p $S/detjs-run $R$SRC/$CWD/.detjs; mount --bind $S/detjs-run $R$SRC/$CWD/.detjs; fi
# --- the keys and the lane's file list (assign_m.py ran before the lanes)
if [ -e $S/keys.json ]; then cp $S/keys.json $C/keys; else cp /lanes/keys.json $C/keys; fi
cp $S/assign $C/lane; cp /lanes/order $S/order
FIRSTS=$(python3 -c "import json; print(' '.join(s['first'] for s in json.load(open('/lanes/slices.json'))))" 2>/dev/null)
[ "$MODE" = wj ] && FIRSTS=""
[ "$MODE" = verify ] && FIRSTS=$(python3 -c "import json,sys; k=json.load(open('/lanes/keys.json')); print(k[open(sys.argv[1]).read().split()[0]])" $S/assign)
fp(){ : > $1; local s; for s in $PGSVCS; do svc $s
  FP_USER=$U FP_PASSWORD=$PW FP_DB=$MAINT FP_ITEMS=$1.$s.items python3 $P/svcfp.py $LP $S/jobstart-fn-$s.txt 2>&1 | sed -E "s/^(plain|canon|unlogged|temp) /\1 $s:/" >> $1; done; }
mark(){ local s; for s in $PGSVCS gotrue authproxy; do python3 -c "import socket,sys;s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);s.sendall(b'mark\\n');print(s.recv(1<<20).decode().strip())" $S/proxy-$s.sock > $1.$s 2>&1; done
  python3 -c "import json,sys; out=[]; [out.extend(json.load(open(x))) for x in sys.argv[2:]]; json.dump(out, open(sys.argv[1], 'w'))" $1 $(for s in $PGSVCS gotrue authproxy; do echo $1.$s; done) 2>> $1.err; }
# H-10 c (RL4's FULLDUMP): every user relation (r, m, p) of every connectable database of every Postgres service, one
# text row per line, sorted (a row multiset), and every sequence's last_value and is_called; timed
# H-10 c (P2-B3 backstop): every database's per-relation counters (M0's readset.py stats) at a slice's first reset hold
# and at the lane's end, after the job's backends exited
statsall(){ local d=$1 s db; mkdir -p $d; for s in $PGSVCS; do svc $s
  for db in $(PGPASSWORD=$PW psql -h 127.0.0.1 -p $LP -U $U -d $MAINT -AtX -c "select datname from pg_database where datallowconn order by 1"); do
    PGPASSWORD=$PW python3 $P/readset.py stats 127.0.0.1 $LP $U $db > "$d/$s.$db.json" 2>&1; done; done; }
fulldump(){ local d=$1 s db r t=$(date +%s%N); mkdir -p $d; for s in $PGSVCS; do svc $s
  for db in $(PGPASSWORD=$PW psql -h 127.0.0.1 -p $LP -U $U -d $MAINT -AtX -c "select datname from pg_database where datallowconn order by 1"); do
    for r in $(PGPASSWORD=$PW psql -h 127.0.0.1 -p $LP -U $U -d $db -AtX -c "select quote_ident(n.nspname)||'.'||quote_ident(c.relname) from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind in ('r','m','p') and n.nspname not in ('pg_catalog','information_schema','pg_toast') order by 1"); do
      PGPASSWORD=$PW psql -h 127.0.0.1 -p $LP -U $U -d $db -AtX -c "select t::text from $r t" 2>&1 | LC_ALL=C sort > "$d/$s.$db.$r.txt"; done
    : > "$d/$s.$db.__sequences.txt"; for r in $(PGPASSWORD=$PW psql -h 127.0.0.1 -p $LP -U $U -d $db -AtX -c "select quote_ident(schemaname)||'.'||quote_ident(sequencename) from pg_sequences order by 1"); do
      echo "$r|$(PGPASSWORD=$PW psql -h 127.0.0.1 -p $LP -U $U -d $db -AtX -c "select last_value||'|'||is_called from $r" 2>&1)" >> "$d/$s.$db.__sequences.txt"; done
  done; done; echo $(( ($(date +%s%N)-t)/1000000 )) > $d.ms; }
records(){ python3 $P/fdlist.py $R $S > $S/fd-$1.json 2> $S/fd-$1.err
  python3 $P/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-$1.txt
  python3 $P/snap.py $S > $S/snap-$1.json; ss -tuanpH > $S/ss-$1.txt; mark $S/bytes-$1.json; }
# --- the job's command: the lane's files, one detjs node:test driver; the hold hook after detjs' preload. H-13: the job
# declares the services the lane serves (FENVIX_JOB_SERVICES: two Postgres, GoTrue, the auth proxy), the engine's
# contract (node/src/svcguard.js): its undeclared-service guard is off and the run is on the real clock
if [ "$KIND" = unit ]; then
  # the unit's window: its start and end markers are stat'ed by the job's own shell (the analysis reads the job's tree);
  # what the engine hands the unit (FP-1 c) is the same at the pre hold and at the unit's start
  UK=$(python3 -c "import json,sys; print(list(json.load(open(sys.argv[1])).values())[0])" $C/keys)
  echo "$JOBENV $UNITCMD" | sha256sum | cut -d' ' -f1 | tee $C/out/_handed-pre > $C/out/_handed-$UK
  ( echo pre > $C/hold; read a < $C/ack; chroot $R setpriv --reuid=0 --regid=0 --init-groups env -i $JOBENV PATH=$(cat /lanes/binpath):/opt/node22/bin:/usr/bin:/bin \
      sh -c "stat /run/fenvix/m/start-$UK >/dev/null 2>&1; cd $SRC/$CWD && $UNITCMD; e=\$?; stat /run/fenvix/m/end-$UK >/dev/null 2>&1; exit \$e" > $S/console.txt 2>&1
    echo $? > $S/main-exit; echo $UK > $C/hold; read a < $C/ack; echo __exit > $C/hold ) &
else
  ( chroot $R setpriv --reuid=0 --regid=0 --init-groups env -i $JOBENV PATH=$(cat /lanes/binpath):/opt/node22/bin:/usr/bin:/bin NODE_OPTIONS="--require $H/hold.cjs" FENVIX_JOB_SERVICES=$(( $(echo $PGSVCS | wc -w) + 2 )) \
      sh -c "cd $SRC/$CWD && exec $(testcmd /run/fenvix/out/results.jsonl) $(tr '\n' ' ' < $S/assign)" > $S/console.txt 2>&1
    echo $? > $S/main-exit; echo __exit > $C/hold ) &
fi
while :; do
  read id rest < $C/hold
  [ "$id" = __exit ] && break
  if [ "$id" = R ]; then
    ht rarr $rest
    case " $FIRSTS " in *" $rest "*) fp $S/rfp-$rest.txt; mark $S/rbytes-$rest.json; fulldump $S/fdump-$rest; statsall $S/stats-$rest
      python3 $P/lanelist.py $R $(cat $C/main 2>/dev/null || echo 0) $C/workers $S/hookpids > $S/ps-R$rest.txt;; esac
    if [ "$MODE" = verify ]; then echo killed > $S/main-exit; kill -9 -1 2>/dev/null; break; fi
    ht rack $rest; echo ok > $C/rack; continue
  fi
  ht arr $id; records $id
  # H-10 c (b-rows writers): the WJ lane is the serial run from the step start: a full dump at every main hold
  [ "$MODE" = wj ] && fulldump $S/fdump-$id
  # H-10 c capture runs (FULLDUMP=1, a measurement, not a timed run): every lane dumps at every main hold, so a differing
  # row's writer is found in lane k-1's own dumps (RL4: serial A's own dumps)
  [ "$MODE" = lane ] && [ "${FULLDUMP:-}" = 1 ] && fulldump $S/fdump-$id
  [ "$id" = pre ] && touch $S/at-pre
  ht ack $id; echo ok > $C/ack
done
while [ ! -e $S/main-exit ]; do sleep 0.1; done
cp $C/out/* $S/ 2>/dev/null; cp $C/workers $C/main $S/ 2>/dev/null
[ "$KIND" != unit ] && [ -e $S/results.jsonl ] && python3 $H/tests.py vitest $S/results.jsonl $SRC/$CWD $S/results.json
[ "$KIND" = unit ] && python3 -c "
import json,sys; sys.path.insert(0,'$H'); import tests; t=tests.rls('$S/console.txt'); f=__import__('os').path.realpath('$SRC/$CWD/supabase/tests/run-local.sh')
json.dump({'testResults':[{'name':f,'status':'failed' if 'failed' in t['supabase/tests/run-local.sh'].values() else 'passed','assertionResults':[{'fullName':k,'status':v} for k,v in t['supabase/tests/run-local.sh'].items()]}]}, open('$S/results.json','w'))"
if [ "$MODE" = lane ]; then for i in $(seq 1 300); do k=0; for s in $PGSVCS; do svc $s; k=$((k + $(PGPASSWORD=$PW psql -h 127.0.0.1 -p $LP -U $U -d $MAINT -AtX -c "select count(*) from pg_stat_activity where backend_type='client backend' and coalesce(application_name,'')<>'fenvix-harness' and pid<>pg_backend_pid()" 2>/dev/null || echo 0))); done; [ $k = 0 ] && break; sleep 0.1; done; statsall $S/stats-end; fi
# the end copies (lane and wj): every lane container stopped cleanly (fast shutdown), its data directory is the copy
if [ "$MODE" != verify ]; then
  sleep 1; kill -INT $(cat $S/hookpids) 2>/dev/null
  docker stop -t 60 $NET-gotrue $(for s in $PGSVCS; do echo $NET-$s; done) > /dev/null 2>&1
  for s in $PGSVCS; do mkdir -p $S/end/$s; mv $LD/$s $S/end/$s/base; done
fi
for s in $PGSVCS; do cp $LD/log-$s/pg.json $S/pg-$s.json 2>/dev/null; done
docker rm -f $NET-gotrue $(for s in $PGSVCS; do echo $NET-$s; done) > /dev/null 2>&1
echo "lane $n done"
