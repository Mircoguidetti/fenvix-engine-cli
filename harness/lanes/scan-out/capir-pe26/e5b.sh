#!/bin/bash
# e5b.sh APP FILE KIND OUT : e5.sh on pin e261299 (engine e261299 proto, scan-c app folders).
#   serial  : docker rm -f all; app_prep; the test command with FILES=FILE, on the host, as the job user
#   sensor  : as serial, inside a fresh private mount namespace, with the 84942cf sensor2.bt (6 pieces) tracing that namespace
#   netns   : as serial, inside a fresh network namespace with only loopback up (no sensor)
#   netmirror : as netns, plus the engine's own mirror_if.py (M3b: the host's links rebuilt as ifb links, routes removed), as run_lane_m.sh:29 does
#   pause   : as serial, with --config /srv/tri/e5-cfg/pause.config.mjs (the app config plus setupFiles pause-setup.mjs, (blocks the worker 10 s once, at the first test's beforeEach: the reset hold imitated)
#   pauseall: as pause, but the 10 s block is in a setup-file beforeAll (before the test file's own beforeAll; no test timer runs)
#   paNNNN  : as pauseall, with an NNNN ms block
#   lane1 / lane2 : docker rm -f all; services.sh; FILES=FILE APP=APP proto_m.sh OUT 1|2
set -u
P=/tmp/claude-0/s/554967275221/scratchpad/eng-e261299/harness/lanes/proto; H=$P
APP=$1; F=$2; K=$3; O=$4
[ ! -e $O ] || { echo "OUT $O exists: refused"; exit 2; }
ls /srv/lanes-img/store-* >/dev/null 2>&1 && rm -f /srv/lanes-img/store-*
mkdir -p $O; chmod 777 $O; exec > >(tee -a $O.log) 2>&1; echo "== $(date -u +%FT%TZ) $APP $F $K $O"
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
export FILES=$F
case $K in
lane1|lane2) bash $P/$APP/services.sh >/dev/null || exit 3; APP=$APP bash $P/proto_m.sh $O ${K#lane}; echo "next $(cat $O/next.txt 2>/dev/null)";;
serial|sensor|netns|netmirror|pause|pauseall|pa6000|pa7000|pa8000|pa9000)
  . $P/$APP/testenv.sh; . $P/$APP/app.sh; app_prep >/dev/null 2>&1 || { echo prep failed; exit 3; }
  CMD="cd $APIDIR && $(testcmd $O/results.json)"; RUN="setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c"
  [ $K = pauseall ] && CMD="$CMD --config /srv/tri/e5-cfg/pauseall.config.mjs"
  case $K in pa[0-9]*) CMD="$CMD --config /srv/tri/e5-cfg/$K.config.mjs";; esac
  [ $K = pause ] && CMD="$CMD --config /srv/tri/e5-cfg/pause.config.mjs"
  t=$(date +%s%N)
  if [ $K = serial ] || [ $K = pause ] || [ $K = pauseall ] || [ "${K#pa[0-9]}" != "$K" ]; then $RUN "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
  elif [ $K = netns ]; then unshare -n bash -c "ip link set lo up; $RUN \"\$0\"" "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
  elif [ $K = netmirror ]; then
    python3 -c "import json,subprocess as s; print(json.dumps({'link':json.loads(s.run(['ip','-j','link'],capture_output=True,text=True).stdout),'addr':json.loads(s.run(['ip','-j','addr'],capture_output=True,text=True).stdout)}))" > $O/hostif.json
    unshare -n bash -c "ip link set lo up; python3 $P/mirror_if.py $O/hostif.json > $O/mirror.log 2>&1 || echo MIRROR FAILED; $RUN \"\$0\"" "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
  else
    unshare -m --propagation private sleep 100000 & HP=$!; sleep 0.5; NS=$(stat -Lc %i /proc/$HP/ns/mnt)
    BPFTRACE_MAX_STRLEN=200 BPFTRACE_PERF_RB_PAGES=4096 BPFTRACE_MAX_PROBES=1024 bpftrace -B line -q $P/sensor2.bt $NS 0 0 > $O/trace.out 2> $O/trace.err & BP=$!
    until grep -q . $O/trace.out 2>/dev/null; do sleep 0.2; nsenter -t $HP -m true; kill -0 $BP 2>/dev/null || { echo sensor died; break; }; done
    t=$(date +%s%N); nsenter -t $HP -m $RUN "$CMD" > $O/console.txt 2>&1; echo $? > $O/exit
    echo $(( ($(date +%s%N)-t)/1000000 )) > $O/wall_ms; kill -INT $BP; wait $BP; kill $HP
    echo "trace lines $(grep -ac . $O/trace.out) Lost $(grep -c '^Lost' $O/trace.out)"; gzip $O/trace.out
  fi
  [ -s $O/wall_ms ] || echo $(( ($(date +%s%N)-t)/1000000 )) > $O/wall_ms; echo "exit $(cat $O/exit) wall_ms $(cat $O/wall_ms)";;
esac
echo "== $(date -u +%FT%TZ) done $O"
