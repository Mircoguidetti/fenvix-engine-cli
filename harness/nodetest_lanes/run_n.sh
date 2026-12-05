#!/bin/bash
# run_n.sh STEPFILE OUT L FROM : one laned step of block H's prototype, end to end, from M0's run_m.sh (run inside
# `unshare -m --propagation private`). FROM: the step-start copies (FROM/<svc>/base, pg_hba.orig, gateway, owner, etc;
# FROM/gotrue.env). Phases, timed into OUT/phases.txt:
#   store    /lanes: a fresh ext4 loop file
#   assign   the serial order (detjs node-test's own: node's file list, sorted by path) and M0's assignment
#            (assign_m.py: contiguous slices, linear partition on the serial runs' file durations, M2 overlap)
#   index    the job-start hard-link and symlink index, the host's interface table and listeners (as run_m.sh)
#   lanes    L lanes (run_lane_n.sh) recorded by M0's sensor (sensor2.bt under bpftrace)
#   verify   M2: one verification lane per slice i > 1 from lane i-1's end copies, then boundary.py
#   analysis analyze_m.py and decide_m.py (M0's, with the node:test port of M4, see REPORT-H.md)
#   wj       when the decision is WJ: the whole step in one lane from FROM (M6: no PSR)
# OUT/merged.json: the step's per-test result (merge.py). OUT/endcopy: the directory holding the step's end copies (the
# last lane's, or WJ's), the next laned step's FROM.
set -u
H=$(cd $(dirname $0) && pwd); P=$H/proto; . $H/app.env; . $H/services.sh
export STEPFILE=$(readlink -f $1); . $STEPFILE; O=$2; L=$3; FROM=$4; mkdir -p $O; : > $O/phases.txt
export H SRC; export RUNID=$$
lanens(){ # N : the lane's network namespace (a --network none container) and the command prefix that enters it
  docker rm -f nl-$RUNID-$1 > /dev/null 2>&1
  docker run -d --name nl-$RUNID-$1 --network none --entrypoint sleep postgres:16 infinity > /dev/null
  echo "nsenter --net=/proc/$(docker inspect nl-$RUNID-$1 --format '{{.State.Pid}}')/ns/net"; }
now(){ date +%s%N; }; T0=$(now); PT=$T0
phase(){ local t=$(now); echo "$1 $(( (t-PT)/1000000 ))" >> $O/phases.txt; PT=$t; }
STORE=/srv/lanes-img/store-n-$$.ext4; mkdir -p /lanes /srv/lanes-img; rm -f $STORE
truncate -s 60G $STORE && mkfs.ext4 -q -F $STORE && mount -o loop $STORE /lanes
mkdir -p /lanes/start; mount --bind $FROM /lanes/start
phase store
# --- the serial order and the assignment
binpath(){ local d=$1 p=""; while [ "$d" != / ]; do [ -d $d/node_modules/.bin ] && p="$p:$d/node_modules/.bin"; d=$(dirname $d); done; echo ${p#:}; }
binpath $SRC/$CWD > /lanes/binpath
(cd $SRC/$CWD && for f in $FILES; do readlink -f $f; done) | sort > /lanes/order
for n in $(seq 1 $L); do mkdir -p /lanes/$n; cp /lanes/order /lanes/$n/order; done
mkdir -p /lanes/durcache/node_modules/.vite/vitest
python3 - "$DURFROM" $SRC/$CWD > /lanes/durcache/node_modules/.vite/vitest/results.json <<'EOF'
import json, os, sys, glob
sys.path.insert(0, os.environ['H'])
dur = {}
for p in sys.argv[1].split():   # the serial runs' reporter lines: a file's duration (process: its file-level test; none: its top-level tests)
    cwd = sys.argv[2]; per = {}
    for line in open(p):
        try: e = json.loads(line)
        except ValueError: continue
        if e.get('ev') != 'test:complete' or e.get('nesting', 0) != 0 or not e.get('file'): continue
        f = os.path.realpath(e['file']); per[f] = per.get(f, 0) + (e.get('duration_ms') or 0)
    for f, d in per.items(): dur.setdefault(f, []).append(d)
print(json.dumps({'results': [[':' + f, {'duration': sorted(v)[len(v) // 2]}] for f, v in dur.items()]}))
EOF
if [ "$KIND" = unit ]; then   # one unit, one lane: no slices to assign
  python3 -c "import json; f=open('/lanes/order').read().split()[0]; json.dump({f:'F0'},open('/lanes/keys.json','w')); json.dump({f:'F0'},open('/lanes/1/keys.json','w')); open('/lanes/1/assign','w').write(f+'\n'); json.dump({'order':'F0','lanes':{'1':'F0'},'serial':None,'db_ports':[],'config':{'custom_reporter':False,'teardown':True}},open('/lanes/plan.json','w')); json.dump([{'slice':1,'keys':['F0'],'first':'F0','first_path':f,'overlap':None,'prev_last':None}],open('/lanes/slices.json','w'))"
  echo "unit: one lane" > $O/assign.txt; L=1
else python3 $P/assign_m.py /lanes /lanes/durcache $L > $O/assign.txt 2>&1 || echo "assign failed" >> $O/assign.txt; fi
# the job's service ports are the hooks' ports (R9-2): the Postgres ones and, behind M0's proxy since H-10 h, GoTrue and the
# auth proxy
python3 -c "import json; p=json.load(open('/lanes/plan.json')); p['db_ports']=[int(x) for x in '$SVCPORTS_PG $SVCPORTS_HTTP ${EXTRA_DB_PORTS:-}'.split()]; json.dump(p,open('/lanes/plan.json','w'))"
L=$(python3 -c "import json; print(len(json.load(open('/lanes/plan.json'))['lanes']))")
phase assign
echo 200 > /lanes/strlen.txt; echo 8192 > /lanes/rbpages.txt; echo line > /lanes/buffer.txt; echo 6 > /lanes/pieces.txt
cat /proc/sys/kernel/io_uring_disabled > /lanes/io_uring.txt 2>/dev/null || echo unknown > /lanes/io_uring.txt
ulimit -l unlimited 2>/dev/null || true; ulimit -l > /lanes/ulimit-l.txt
i=0; mkdir -p /lanes/idx
for M in $(findmnt -rn -o TARGET,FSTYPE | awk '$2 ~ /^(ext[234]|xfs|btrfs|tmpfs|squashfs|vfat|overlay)$/ {print $1}') /dev/shm; do
  case "$M" in /proc|/proc/*|/sys|/sys/*|/dev|/lanes|/lanes/*|/var/lib/docker|/var/lib/docker/*|/run/docker|/run/docker/*|/srv/lanes-img*) continue;; esac
  i=$((i+1)); find $M -xdev \( -type f -links +1 -fprintf /lanes/idx/hl.$i '%D %i %p\n' \) -o \( -type l -fprintf /lanes/idx/sl.$i '%p\t%l\n' \) 2>/dev/null
done
cat /lanes/idx/hl.* > /lanes/hl.txt; cat /lanes/idx/sl.* > /lanes/sl.txt; rm -rf /lanes/idx
python3 -c "import json,subprocess as s; print(json.dumps({'link':json.loads(s.run(['ip','-j','link'],capture_output=True,text=True).stdout),'addr':json.loads(s.run(['ip','-j','addr'],capture_output=True,text=True).stdout)}))" > /lanes/hostif.json
ss -ltnuH | awk '{print $5}' | sed 's/.*://' | sort -un > /lanes/jobstart-ports.txt
phase index
SENSOR_L=200; SENSOR_RB=8192; SENSOR_BUF=line   # H-10 e: 8192 pages per CPU (M0: 4096)
sensor_start(){ local o=$1 e=$2; shift 2
  SENSOR_OUT=$o; BPFTRACE_MAX_STRLEN=$SENSOR_L BPFTRACE_PERF_RB_PAGES=$SENSOR_RB BPFTRACE_MAX_PROBES=2048 bpftrace -B $SENSOR_BUF -q $P/sensor2.bt ${1:-0} ${2:-0} ${3:-0} > $o 2>$e &
  BP=$!; SENSOR_T0=$(date +%s%N); while ! grep -q . $o 2>/dev/null; do sleep 0.2; kill -0 $BP 2>/dev/null || { echo "sensor died before its first record: $(head -c 300 $e)" >&2; exit 3; }
    for u in $UPIDS; do nsenter -t $(pgrep -P $u | head -1) -m true 2>/dev/null; done; done; }
sensor_stop(){ sleep 1; local t0=$(date +%s%N) st k=""; kill -INT $BP; for i in $(seq 1 1500); do kill -0 $BP 2>/dev/null || break; sleep 0.2; done
  if kill -0 $BP 2>/dev/null; then kill -9 $BP 2>/dev/null; k=" kill-9"; echo "$(basename $SENSOR_OUT)" >> /lanes/sensor-killed; fi
  wait $BP; st=$?; echo "$(basename $SENSOR_OUT) wait-status $st int-to-exit-ms $((($(date +%s%N) - t0) / 1000000))$k records $(grep -ac . $SENSOR_OUT) lost-lines $(grep -ac '^Lost' $SENSOR_OUT)" >> /lanes/sensor-stop.txt; }
# --- lanes
LANESET=$(seq 1 $L | tr '\n' ' ')
declare -A LP; for n in $LANESET; do $(lanens $n) unshare -m -p -f --propagation private bash $H/run_lane_n.sh $n lane > /lanes/l$n.log 2>&1 & LP[$n]=$!; done
for n in $LANESET; do while [ ! -s /lanes/$n/ns ]; do sleep 0.1; done; done
NSL=""; for n in $LANESET; do NSL="$NSL $(cat /lanes/$n/ns)"; done
UPIDS="${LP[*]}"; sensor_start /lanes/trace.out /lanes/trace.err $NSL
phase sensor
for n in $LANESET; do touch /lanes/$n/go; done
for n in $LANESET; do wait ${LP[$n]}; done
sensor_stop
phase lanes
# --- M2: verification lanes, one per slice i > 1, from lane i-1's end copies
for i in $(python3 -c "import json; print(' '.join(str(s['slice']) for s in json.load(open('/lanes/slices.json'))[1:]))" 2>/dev/null); do
  V=v$i; mkdir -p /lanes/$V
  python3 -c "import json,sys; s=json.load(open('/lanes/slices.json'))[int(sys.argv[1])-1]; open('/lanes/'+sys.argv[2]+'/assign','w').write(s['first_path']+'\n')" $i $V
  VFROM=/lanes/$((i-1))/end $(lanens $V) unshare -m -p -f --propagation private bash $H/run_lane_n.sh $V verify > /lanes/l$V.log 2>&1 & PP=$!
  while [ ! -s /lanes/$V/ns ]; do sleep 0.1; done
  UPIDS=$PP; sensor_start /lanes/trace-$V.out /lanes/trace-$V.err $(cat /lanes/$V/ns)
  touch /lanes/$V/go; wait $PP; sensor_stop
done
JOBPGPORT=54329 python3 $P/boundary.py /lanes $O > $O/boundary.txt 2>&1
phase verify
# --- analysis and decision (M0's)
mkdir -p $O/rec; cp -a /lanes/io_uring.txt /lanes/buffer.txt /lanes/sensor-stop.txt /lanes/strlen.txt /lanes/pieces.txt /lanes/rbpages.txt /lanes/ulimit-l.txt /lanes/sensor-killed /lanes/plan.json /lanes/slices.json /lanes/keys.json /lanes/order /lanes/jobstart-ports.txt /lanes/trace.err $O/rec/ 2>/dev/null
for n in $LANESET $(cd /lanes && ls -d v[0-9]* 2>/dev/null); do mkdir -p $O/rec/$n; (cd /lanes/$n && cp -a $(ls | grep -vE '^(root|u|w|ctl|pg-scratch|pg-supa|gotrue|end|mounts)$') $O/rec/$n/); cp /lanes/$n/mounts $O/rec/$n/ 2>/dev/null; done
python3 $P/analyze_m.py /lanes > $O/analyze_m.txt 2>&1
rm -f $O/next.txt $O/decision.json
python3 $P/decide_m.py /lanes $O > $O/decision.txt 2>&1
phase analysis
NEXT=$(head -1 $O/next.txt 2>/dev/null || echo wj)
[ -n "${FORCELANES:-}" ] && NEXT=none
if [ "$NEXT" != none ]; then   # M6: anything but "none" is WJ (no PSR)
  echo "wj (decision: $NEXT)" > $O/next.txt.wj
  W=9; mkdir -p /lanes/$W; cp /lanes/order /lanes/$W/assign; cp /lanes/keys.json /lanes/$W/keys.json
  $(lanens $W) unshare -m -p -f --propagation private bash $H/run_lane_n.sh $W wj > /lanes/l$W.log 2>&1 & PP=$!
  while [ ! -s /lanes/$W/ns ]; do sleep 0.1; done; touch /lanes/$W/go; wait $PP
  mkdir -p $O/rec/wj; (cd /lanes/$W && cp -a $(ls | grep -vE '^(root|u|w|ctl|pg-scratch|pg-supa|gotrue|end|mounts)$') $O/rec/wj/)
  echo wj > $O/next.txt
  ENDFROM=/lanes/$W/end
  phase wj
else ENDFROM=/lanes/$L/end; fi
cp /lanes/l*.log $O/rec/ 2>/dev/null
for t in /lanes/trace*.out; do gzip -c $t > $O/rec/$(basename $t).gz; done
python3 $P/merge.py $O > $O/merge.txt 2>&1
# the step's end copies for the next laned step (outside the store, which goes)
rm -rf $O/endcopy; mkdir -p $O/endcopy; for s in $PGSVCS; do mkdir -p $O/endcopy/$s; cp -a $ENDFROM/$s/base $O/endcopy/$s/base
  cp -a /lanes/start/$s/{owner,pg_hba.orig,gateway,gateway.check} $O/endcopy/$s/; [ -d /lanes/start/$s/etc ] && cp -a /lanes/start/$s/etc $O/endcopy/$s/; done
cp /lanes/start/gotrue.env $O/endcopy/
echo "total $(( ($(now)-T0)/1000000 ))" >> $O/phases.txt
docker rm -f $(docker ps -aq --filter name=nl-$RUNID-) > /dev/null 2>&1; rm -rf /srv/nt/ld/$RUNID
for d in /lanes/*/root /lanes/*/pg-*/img /lanes/*/gotrue/img; do umount -R $d 2>/dev/null; done; umount -R /lanes/start 2>/dev/null; umount -R /lanes 2>/dev/null; rm -f $STORE
cat $O/phases.txt
