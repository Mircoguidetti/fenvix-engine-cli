#!/bin/bash
# run_m.sh OUT [LANES] : one prototype run under the method change (block A step-1 trip, section 5), end to end (run
# inside `unshare -m --propagation private`, see proto_m.sh). From run.sh (Step 0), with: run_lane_m.sh (M2 services,
# reset holds, the database copy at each lane's last hold), assign_m.py (M1 slices, M2 overlap), the verification
# lanes and boundary.py (M2), analyze_m.py and decide_m.py (M3a, M3c, M4, M6: WJ, never PSR).
# Phases, each timed into OUT/phases.txt (verify: the boundary checks, one verification lane per slice i > 1):
#   prep     the job-start state (the same as serial.sh: test database recreated, Redis flushed, test:prepare)
#   pgcopy   the lane database's source from the service (D1)
#   store    /lanes: a fresh ext4 loop file (disk-backed, plan L1)
#   index    the job-start hard-link and symlink index of the overlaid trees (L2 record 3, P2), and the listener list
#   lanes    LANES lanes, recorded by the sensor (r2 sensor2.bt under bpftrace), files assigned at the pre hold
#   analysis analyze7.py on the records plus the fixed patch FP-1/FP-2 and the L5 decision (decide.py)
#   psr|wj   the unproven chain in one fresh recorded lane, or the whole job serially in WJ's lane
# OUT/results.json is the job's per-test result: each file's tests from the lane that ran it if PROVEN, from PSR if
# it went to PSR, and every file from WJ if the job went to WJ.
set -u
H=$(cd $(dirname $0) && pwd); export APP=${APP:-rekey}; . $H/$APP/testenv.sh; . $H/$APP/app.sh   # APP: the app's directory beside this script
O=$1; L=${2:-2}; mkdir -p $O; : > $O/phases.txt
export APIDIR VCHUNK RCHUNK VPKG PGSRC; export READSET_DB=$DBNAME
now(){ date +%s%N; }; T0=$(now); PT=$T0
phase(){ local t=$(now); echo "$1 $(( (t-PT)/1000000 ))" >> $O/phases.txt; PT=$t; }
# --- prep (same job-start state as the serial reference)
if [ -z "${NODB:-}" ]; then
app_prep || { echo "services down or prep failed: run refused" >&2; exit 3; }
phase prep
DBUSER=$DBUSER DBPASS=$DBPASS DBMAINT=$DBMAINT HOSTPGPORT=${HOSTPGPORT:-${JOBPGPORT:-5432}} bash $H/pgcopy.sh $PGC $PGIMG $PGSRC > $O/pgcopy.txt 2>&1; phase pgcopy
fi
# --- store
STORE=/srv/lanes-img/store-$APP-$$.ext4   # one store file per run: two runs (two apps) can overlap in time
mkdir -p /lanes /srv/lanes-img; rm -f $STORE
truncate -s 40G $STORE && mkfs.ext4 -q -F $STORE && mount -o loop $STORE /lanes
phase store
SENSOR_L=200   # the sensor's string limit L (bpftrace 0.20.2 refuses more); the analyzers read it (Amendment 4)
echo $SENSOR_L > /lanes/strlen.txt
SENSOR_RB=4096   # the sensor's perf buffer, pages per CPU: the largest of 4096, 2048, 1024 that loaded (lanes-auth spec Amendment 4, probed 2026-12-04)
echo $SENSOR_RB > /lanes/rbpages.txt
SENSOR_BUF=${SENSOR_BUF:-line}   # engine findings E2: bpftrace -B line|full|none (the probe picks the one with the fewest Lost lines)
echo $SENSOR_BUF > /lanes/buffer.txt
cat /proc/sys/kernel/io_uring_disabled > /lanes/io_uring.txt 2>/dev/null || echo unknown > /lanes/io_uring.txt   # cross-lane fix I9: anything but 2 is WJ
[ -n "${SERIAL2:-}" ] && echo $SERIAL2 > /lanes/serial2.txt   # (only when set) cap probe harness: SERIAL2=1, every lane the full serial order (assign_m.py, run_lane_m.sh)
SENSOR_PIECES=6   # engine findings E1: a string field in up to 6 pieces of 199 bytes; whole up to 1193 bytes (the order says 5; 5 x 199 = 995 leaves a 995- or 1000-byte path cut, against its fixtures). The sensor is built with it (gen_sensor2.py 6)
echo $SENSOR_PIECES > /lanes/pieces.txt
# NF-1: the sensor frames every string field by its byte count; CR-M0-P4: the trace's first line says so (no side file)
ulimit -l unlimited 2>/dev/null || true; ulimit -l > /lanes/ulimit-l.txt   # the locked-memory limit the sensor runs with
[ -z "${NODB:-}" ] && [ ! -s $PGSRC/gateway ] && cp $PGSRC/gateway.check /lanes/no-lane-db   # E3: no lane database can start: WJ (decide_m)
# --- index and listeners (job start)
i=0; mkdir -p /lanes/idx
for M in $(findmnt -rn -o TARGET,FSTYPE | awk '$2 ~ /^(ext[234]|xfs|btrfs|tmpfs|squashfs|vfat|overlay)$/ {print $1}') /dev/shm; do
  case "$M" in /proc|/proc/*|/sys|/sys/*|/dev|/lanes|/lanes/*|/var/lib/docker|/var/lib/docker/*|/run/docker|/run/docker/*) continue;; esac
  i=$((i+1)); find $M -xdev \( -type f -links +1 -fprintf /lanes/idx/hl.$i '%D %i %p\0' \) -o \( -type l -fprintf /lanes/idx/sl.$i '%p\0%l\0' \)   # newline-path fix: NUL-separated, a name may hold a newline 2>/dev/null
done
cat /lanes/idx/hl.* > /lanes/hl.txt; cat /lanes/idx/sl.* > /lanes/sl.txt; rm -rf /lanes/idx
python3 -c "import json,subprocess as s; print(json.dumps({'link':json.loads(s.run(['ip','-j','link'],capture_output=True,text=True).stdout),'addr':json.loads(s.run(['ip','-j','addr'],capture_output=True,text=True).stdout)}))" > /lanes/hostif.json   # M3b: the host's interface table
ss -ltnuH | awk '{print $5}' | sed 's/.*://' | sort -un > /lanes/jobstart-ports.txt
echo "index: $(wc -l < /lanes/hl.txt) hard-link names, $(wc -l < /lanes/sl.txt) symlinks" > $O/index.txt
phase index
sensor_start(){ # OUT ERR NS... : the sensor on up to three mount namespaces
  local o=$1 e=$2; shift 2; [ $# -gt 3 ] && { echo "more than 3 lanes: the probe sensor takes 3 namespaces" >&2; exit 1; }
  SENSOR_OUT=$o; BPFTRACE_MAX_STRLEN=$SENSOR_L BPFTRACE_PERF_RB_PAGES=$SENSOR_RB BPFTRACE_MAX_PROBES=1024 bpftrace -B $SENSOR_BUF -q $H/sensor2.bt ${1:-0} ${2:-0} ${3:-0} > $o 2>$e &
  BP=$!; SENSOR_T0=$(date +%s%N); while ! grep -q . $o 2>/dev/null; do sleep 0.2; kill -0 $BP 2>/dev/null || { echo "sensor died before its first record: $(head -c 300 $e)" >&2; exit 3; }   # Amendment 4
    for u in $UPIDS; do nsenter -t $(pgrep -P $u | head -1) -m true 2>/dev/null; done; done; }
# sensor_stop: SIGINT, then up to SENSOR_STOP_S (300) seconds for bpftrace to drain and detach (the piece sensor has
# about 600 probes); past that kill -9 and mark sensor-killed (Amendment 4: a kill -9 may cut the record). Engine
# findings E2 (patch 7): the status of `wait $BP` and the seconds from SIGINT to exit go to /lanes/sensor-stop.txt.
SENSOR_STOP_S=${SENSOR_STOP_S:-300}
sensor_stop(){ sleep 1; local t0=$(date +%s%N) st k="" w=$(awk '/^syscw/{print $2}' /proc/$BP/io 2>/dev/null); kill -INT $BP; for i in $(seq 1 $((SENSOR_STOP_S * 5))); do kill -0 $BP 2>/dev/null || break; w=$(awk '/^syscw/{print $2}' /proc/$BP/io 2>/dev/null || echo $w); sleep 0.2; done
  if kill -0 $BP 2>/dev/null; then kill -9 $BP 2>/dev/null; k=" kill-9"; echo "$(basename ${SENSOR_OUT:-trace})" >> /lanes/sensor-killed; fi
  wait $BP; st=$?; echo "$(basename ${SENSOR_OUT:-trace}) wait-status $st int-to-exit-ms $((($(date +%s%N) - t0) / 1000000))$k buffer $SENSOR_BUF records $(grep -ac . ${SENSOR_OUT:-/dev/null}) write-syscalls ${w:-?} (last seen) sensor-s $((($(date +%s%N) - SENSOR_T0) / 1000000000)) lost-lines $(grep -ac '^Lost' ${SENSOR_OUT:-/dev/null})" >> /lanes/sensor-stop.txt; }
# --- C1 (Probe Q): the prelude once, in its own lane from the job-start copy; the lanes and the verification lanes
# start from its database copy taken at the pre hold (LFROM; the verification lanes keep VFROM, lane i-1's copy)
if [ -n "${C1:-}" ]; then
  unshare -m -p -f -n --propagation private bash $H/run_lane_m.sh p prelude > /lanes/lp.log 2>&1 & PP=$!
  while [ ! -s /lanes/p/ns ]; do sleep 0.1; done
  UPIDS=$PP; sensor_start /lanes/trace-p.out /lanes/trace-p.err $(cat /lanes/p/ns)
  touch /lanes/p/go; wait $PP; sensor_stop
  export LFROM=/lanes/p/pg/iu/var/lib/postgresql/snap
  [ -s $LFROM/PG_VERSION ] || { echo "C1: the prelude's database copy is missing" > $O/c1.txt; }
  phase prelude
  # A1a (cap work list, Amendment A1): a job-level WJ cause known at the prelude sends the job to WJ before the lanes
  # start (prelude_wj.py); the scan (SCAN) has no WJ and goes on
  if [ -z "${SCAN:-}" ] && ! python3 $H/prelude_wj.py /lanes > $O/early-wj.txt 2>&1; then EARLYWJ=1; fi
fi
if [ -z "${EARLYWJ:-}" ]; then   # A1a: the lanes, the verification and the analysis only when no early WJ
# --- lanes
LANESET=$(seq 1 $L | tr '\n' ' ')
declare -A LP; for n in $LANESET; do unshare -m -p -f -n --propagation private bash $H/run_lane_m.sh $n lane > /lanes/l$n.log 2>&1 & LP[$n]=$!; done
for n in $LANESET; do while [ ! -s /lanes/$n/ns ]; do sleep 0.1; done; done
NSL=""; for n in $LANESET; do NSL="$NSL $(cat /lanes/$n/ns)"; done
UPIDS="${LP[*]}"; sensor_start /lanes/trace.out /lanes/trace.err $NSL
for n in $LANESET; do touch /lanes/$n/go; done
# the assignment, at the pre hold: every lane's runner must compute the same serial order
for n in $LANESET; do while [ ! -e /lanes/$n/at-pre ] && [ ! -e /lanes/$n/main-exit ]; do sleep 0.1; done; done
python3 $H/assign_m.py /lanes $APIDIR $L > $O/assign.txt 2>&1 || echo "assign failed" >> $O/assign.txt
for n in $LANESET; do wait ${LP[$n]}; done
sensor_stop
phase lanes
# --- M2: the boundary checks, one verification lane per slice i > 1, from lane i-1's database copy at its last hold
for i in $(python3 -c "import json; print(' '.join(str(s['slice']) for s in json.load(open('/lanes/slices.json'))[1:]))" 2>/dev/null); do
  V=v$i; mkdir -p /lanes/$V
  python3 -c "import json,sys; s=json.load(open('/lanes/slices.json'))[int(sys.argv[1])-1]; open('/lanes/'+sys.argv[2]+'/assign','w').write(s['first_path']+'\n')" $i $V
  VFROM=/lanes/$((i-1))/pg/iu/var/lib/postgresql/snap unshare -m -p -f -n --propagation private bash $H/run_lane_m.sh $V verify > /lanes/l$V.log 2>&1 & PP=$!
  while [ ! -s /lanes/$V/ns ]; do sleep 0.1; done
  UPIDS=$PP; sensor_start /lanes/trace-$V.out /lanes/trace-$V.err $(cat /lanes/$V/ns)
  touch /lanes/$V/go; wait $PP; sensor_stop
done
# E1 (the e1 switch): the scratch server e1 judges on (EXPLAIN, the copies of the differing rows), from the prelude's copy
if [ -n "${E1:-}" ] && [ -n "${C1:-}" ]; then
  unshare -m --propagation private bash $H/e1scratch.sh /lanes/e1s $LFROM > /lanes/e1s.log 2>&1 & E1SP=$!
  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15434 && break; sleep 0.05; done
  export E1_SCRATCH="{\"host\": \"127.0.0.1\", \"port\": 15434, \"user\": \"$DBUSER\", \"password\": \"$DBPASS\", \"template\": \"$DBNAME\", \"admin_db\": \"$DBMAINT\"}"
fi
READSET=${C1:+1} python3 $H/boundary.py /lanes $O > $O/boundary.txt 2>&1
phase verify
# --- the provability scan (SCAN=1, one lane): fresh-at-k for every k >= 1, three at a time: from the prelude copy,
# file k-1 in full, then file k to its reset hold (fingerprint from a copy, bytes since k-1's hold), then the lane ends
if [ -n "${SCAN:-}" ]; then
  fresh(){ local k=$1 sfx=${2:-} F=/lanes/f$1${2:-}; mkdir -p $F
    if [ -n "$sfx" ]; then cp $O/brows-assign/$k $F/assign   # E1 b-rows (R2-3): the writers, file k-1, file k
    else python3 -c "import json,sys; k=json.load(open('/lanes/keys.json')); inv={v:p for p,v in k.items()}; i=int(sys.argv[1]); open(sys.argv[2]+'/assign','w').write(inv['F%d'%(i-1)]+'\n'+inv['F%d'%i]+'\n')" $k $F; fi
    echo F$k > $F/firsts
    VFROM=$LFROM unshare -m -p -f -n --propagation private bash $H/run_lane_m.sh f$k$sfx fresh > /lanes/lf$k$sfx.log 2>&1 &
    local pp=$!; while [ ! -s $F/ns ] && kill -0 $pp 2>/dev/null; do sleep 0.1; done; touch $F/go; wait $pp
    for d in $F/root $F/pg/img; do umount -R $d 2>/dev/null; done; rm -rf $F/u $F/w $F/pg $F/root; }
  nrun(){ jobs -rp | grep -vxc "${E1SP:-none}"; }   # the running fresh lanes (E1's scratch server is a job of this shell too)
  fwait(){ for p in $(jobs -rp); do [ "$p" = "${E1SP:-}" ] || wait $p; done; }
  NF=$(python3 -c "import json; print(len(json.load(open('/lanes/keys.json'))))")
  for k in $(seq 1 $((NF-1))); do
    fresh $k & while [ $(nrun) -ge ${SCANPAR:-3} ]; do sleep 0.5; done
  done; fwait
  phase fresh
  if [ -n "${E1:-}" ] && [ -n "${E1_SCRATCH:-}" ]; then   # E1: e1 on every cut, then b-rows' replay lanes and the cut again
    python3 $H/scan_e1.py /lanes $O pass1 > $O/scan-e1.txt 2>&1; phase e1-pass1
    python3 $H/scan_e1.py /lanes $O candidates >> $O/scan-e1.txt 2>&1
    for f in $O/brows-assign/*; do [ -e "$f" ] || continue
      fresh $(basename $f) b & while [ $(nrun) -ge ${SCANPAR:-3} ]; do sleep 0.5; done
    done; fwait; phase brows
    python3 $H/scan_e1.py /lanes $O pass2 >> $O/scan-e1.txt 2>&1; phase e1-pass2
  fi
fi
[ -n "${E1SP:-}" ] && { kill -INT $E1SP 2>/dev/null; wait $E1SP 2>/dev/null; }   # E1: the scratch server, after the boundaries and the scan
# --- analysis and decision
mkdir -p $O/rec; cp -a /lanes/io_uring.txt /lanes/serial2.txt /lanes/buffer.txt /lanes/sensor-stop.txt /lanes/strlen.txt /lanes/pieces.txt /lanes/framing.txt /lanes/rbpages.txt /lanes/ulimit-l.txt /lanes/sensor-killed /lanes/plan.json /lanes/slices.json /lanes/keys.json /lanes/jobstart-ports.txt /lanes/hl.txt /lanes/sl.txt /lanes/trace.err $O/rec/ 2>/dev/null
for n in $LANESET $(cd /lanes && ls -d v[0-9]* p f[0-9]* 2>/dev/null); do mkdir -p $O/rec/$n; (cd /lanes/$n && cp -a $(ls | grep -vE '^(root|u|w|ctl|pg|mounts|pg.json)$') $O/rec/$n/); cp /lanes/$n/mounts $O/rec/$n/
  [ -e /lanes/$n/pg.json ] && stat -c %s /lanes/$n/pg.json > $O/rec/$n/pg.json.size; done   # E1: the lane's jsonlog is not kept (0.02-0.65 GB a lane on rekey 1/4), its size is
python3 $H/analyze_m.py /lanes > $O/analyze_m.txt 2>&1
rm -f $O/next.txt $O/decision.json   # no stale decision from an earlier run in this OUT (triangle review, Amendment 3)
python3 $H/decide_m.py /lanes $O > $O/decision.txt 2>&1
phase analysis
else   # A1a: the decision is WJ, from the prelude; no lanes, verify or analysis phase
  mkdir -p $O/rec; cp -a /lanes/io_uring.txt /lanes/serial2.txt /lanes/buffer.txt /lanes/sensor-stop.txt /lanes/strlen.txt /lanes/pieces.txt /lanes/framing.txt /lanes/rbpages.txt /lanes/ulimit-l.txt /lanes/sensor-killed /lanes/jobstart-ports.txt /lanes/trace-p.err $O/rec/ 2>/dev/null
  mkdir -p $O/rec/p; (cd /lanes/p && cp -a $(ls | grep -vE '^(root|u|w|ctl|pg|mounts)$') $O/rec/p/)
  rm -f $O/next.txt $O/decision.json
  { echo "JOB -> WJ (A1a, decided at the prelude): $(head -1 $O/early-wj.txt)"; cat $O/early-wj.txt; } > $O/decision.txt
  echo wj > $O/next.txt
fi
NEXT=$(head -1 $O/next.txt 2>/dev/null || echo wj)
[ -n "${SCAN:-}" ] && NEXT=scan
[ -n "${NOWJ:-}" ] && NEXT=nowj   # a probe run whose services are not the host's (the toy suite): no WJ lane   # the scan has no WJ: the configured serial is timed apart (serial.sh)
if [ "$NEXT" = wj ]; then   # M6: no PSR
  P=9; LANESET=$P; MODE=$NEXT
  # PSR and WJ start from the job-start state of the services they use (WJ: the job's real services, untouched by
  # the lanes; PSR: a fresh lane database copy)
  NETNS=""; [ $MODE = psr ] && NETNS=-n   # PSR: a lane network; WJ: the host network and the real services
  unshare -m -p -f $NETNS --propagation private bash $H/run_lane_m.sh $P $MODE > /lanes/l$P.log 2>&1 & PP=$!
  while [ ! -s /lanes/$P/ns ]; do sleep 0.1; done
  UPIDS=$PP; sensor_start /lanes/trace-$MODE.out /lanes/trace-$MODE.err $(cat /lanes/$P/ns)
  touch /lanes/$P/go
  while [ ! -e /lanes/$P/at-pre ] && [ ! -e /lanes/$P/main-exit ]; do sleep 0.1; done
  # A1a: an early WJ has no assignment, so no keys.json: the keys come from the WJ lane's own serial order, as assign_m.py
  [ -e /lanes/keys.json ] || python3 -c "import json,sys; o=json.load(open(sys.argv[1])); json.dump({f: 'F%d' % i for i, f in enumerate(o)}, open('/lanes/keys.json', 'w'))" /lanes/$P/order
  cp /lanes/keys.json /lanes/$P/keys.json; : > /lanes/$P/assign   # WJ: no lane file, every file runs
  wait $PP
  sensor_stop
  mkdir -p $O/rec/$MODE; (cd /lanes/$P && cp -a $(ls | grep -vE '^(root|u|w|ctl|pg|mounts)$') $O/rec/$MODE/); cp /lanes/trace-$MODE.err /lanes/trace-v*.err $O/rec/ 2>/dev/null
  phase $MODE
fi
for t in /lanes/trace*.out; do gzip -c $t > $O/rec/$(basename $t).gz; done   # the records, for P2/P3 and the report
python3 $H/merge.py $O > $O/merge.txt 2>&1
echo "total $(( ($(now)-T0)/1000000 ))" >> $O/phases.txt
for d in /lanes/*/root /lanes/*/pg/img; do umount -R $d 2>/dev/null; done; umount -R /lanes 2>/dev/null; rm -f $STORE
cat $O/phases.txt
