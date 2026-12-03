#!/bin/bash
# proto_run.sh OUT : one prototype run of the rekey test step, after rekey_setup.sh (the services are up and the setup
# steps done). NL lanes (default 2). Writes OUT/final.json (per test: the result the prototype reports) and timings.
#  1 the copy (D1): pg_basebackup in the service, docker cp, uid 70 / mode 700; the image root exported once (cached)
#  2 the file ids (vrun.mjs FENVIX_IDS, no globalSetup), the plan (serial order, files dealt round robin to the lanes)
#  3 job-start listeners (ss -ltnH), the hard-link and symlink index (r2/e2e.sh's walk)
#  4 the lanes under the sensor (r2/sensor2.bt), each with its private Postgres
#  5 the analysis (analyze7fp.py: analyze7 + FP-1 + FP-2) -> PROVEN / UNPROVEN, JOB -> WJ or lanes
#  6 WJ: the whole step serially on the host network with the job's real services (as left by the setup steps), or
#    PSR: the unproven files and the chain (every earlier file whose writes match a chain file's lookups, closed) in
#    one fresh lane with its own copy, serial order. The prototype does not record PSR (no checks (i)-(iii)).
set -u
H=$(cd $(dirname $0) && pwd); . $H/rekey_env.sh; OUT=${1:?}; NL=${NL:-2}; D=/lanes; export D
mkdir -p $OUT; T0=$(date +%s%N); ms() { echo $(( ($(date +%s%N)-$1)/1000000 )); }
log() { echo "[$(ms $T0) ms] $*" | tee -a $OUT/timeline.txt; }
for n in 1 2 3 4 5; do [ -d $D/$n ] && { umount -R $D/$n/root 2>/dev/null; umount -R $D/$n/pg/img 2>/dev/null; rm -rf $D/$n; }; done
rm -f $D/trace.out $D/trace.err $D/analysis.json $D/plan.json
# 1 the copy, the image
if [ ! -d $D/img/usr ]; then mkdir -p $D/img; cid=$(docker create postgres:16-alpine); docker export $cid | tar -C $D/img -xpf - --numeric-owner; docker rm $cid >/dev/null; log "image exported"; fi
rm -rf $D/base; docker exec pgsvc rm -rf /tmp/fxbase
docker exec -u postgres pgsvc pg_basebackup -U rekey -D /tmp/fxbase -X stream -c fast && docker cp -q pgsvc:/tmp/fxbase $D/base && chown -R 70:70 $D/base && chmod 700 $D/base || { log "COPY FAILED: one lane"; exit 3; }
log "copy done ($(du -sh $D/base | cut -f1))"
# 2 ids and plan
cd $W/apps/api && setpriv --reuid=1001 --regid=1001 --init-groups env -i $JOBENV FENVIX_IDS=/tmp/fenvix-ids.txt node $H/vrun.mjs run --shard=$SHARD --reporter=default --reporter=blob --reporter=json >/dev/null 2>&1
cp /tmp/fenvix-ids.txt $OUT/ids.txt; cp /tmp/fenvix-ids.txt.reporters $D/reporters.json
python3 - $NL $OUT/ids.txt <<'PY' > $D/plan.json
import json, sys
n = int(sys.argv[1]); ids = [l.split()[0] for l in open(sys.argv[2]) if l.strip()]
lanes = {str(i + 1): ' '.join(ids[i::n]) for i in range(n)}
print(json.dumps({'order': ' '.join(ids), 'lanes': lanes, 'serial': None, 'db_ports': [5432]}))
PY
cp $D/plan.json $OUT/; log "plan: $(wc -l < $OUT/ids.txt) files, $NL lanes"
# 3 job-start state
ss -ltnH | awk '{print $4}' | sed 's/.*://' | sort -un > $D/jobstart-ports.txt
mkdir -p $D/idx; i=0
for M in $(findmnt -rn -o TARGET,FSTYPE | awk '$2 ~ /^(ext[234]|xfs|btrfs|tmpfs|squashfs|vfat|overlay)$/ {print $1}') /dev/shm; do
  case "$M" in /proc|/proc/*|/sys|/sys/*|/dev|/lanes|/lanes/*|/var/lib/docker|/var/lib/docker/*|/run/docker|/run/docker/*) continue;; esac
  i=$((i+1)); find $M -xdev \( -type f -links +1 -fprintf $D/idx/hl.$i '%D %i %p\n' \) -o \( -type l -fprintf $D/idx/sl.$i '%p\t%l\n' \) 2>/dev/null
done
cat $D/idx/hl.* > $D/hl.txt; cat $D/idx/sl.* > $D/sl.txt; rm -rf $D/idx
log "job-start index: $(wc -l < $D/hl.txt) hard-link names, $(wc -l < $D/sl.txt) symlinks; listeners $(tr '\n' ' ' < $D/jobstart-ports.txt)"
# 4 lanes
TL=$(date +%s%N)
for n in $(seq 1 $NL); do
  L=$(python3 -c "import json; print(json.load(open('$D/plan.json'))['lanes']['$n'])")
  unshare -m -p -f -n --propagation private bash $H/run_lane_pg.sh $n $L > $D/l$n.log 2>&1 &
done
for n in $(seq 1 $NL); do while [ ! -s $D/$n/ns ]; do sleep 0.2; done; done
NSARGS=$(for n in $(seq 1 3); do [ -s $D/$n/ns ] && echo $(cat $D/$n/ns) || echo 0; done | tr "\n" " ")
BPFTRACE_MAX_STRLEN=200 bpftrace -B line -q $H/r2/sensor2.bt $NSARGS > $D/trace.out 2>$D/trace.err &
BP=$!; while ! grep -q . $D/trace.out 2>/dev/null; do sleep 0.5; kill -0 $BP 2>/dev/null || { log "SENSOR FAILED: $(head -c 300 $D/trace.err)"; pkill -f run_lane_pg.sh; exit 4; }; for n in $(seq 1 $NL); do nsenter -t $(pgrep -f "run_lane_pg.sh $n " | head -1) -m true 2>/dev/null; done; done
log "sensor attached; lanes go ($(for n in $(seq 1 $NL); do cat $D/$n/pg-ready.txt; done | tr '\n' ';'))"
for n in $(seq 1 $NL); do touch $D/$n/go; done
while pgrep -f "run_lane_pg.sh [0-9] " >/dev/null; do sleep 0.5; done; sleep 1; kill -INT $BP; for i in $(seq 1 40); do kill -0 $BP 2>/dev/null || break; sleep 0.5; done; kill -9 $BP 2>/dev/null
LW=$(ms $TL); log "lanes done in $LW ms; trace $(du -sh $D/trace.out | cut -f1), $(grep -c . $D/trace.err) sensor error lines; lost: $(grep -i lost $D/trace.err | head -2 | tr '\n' ' ')"
for n in $(seq 1 $NL); do cp $D/$n/runner.log $OUT/lane$n-runner.log; cp $D/$n/results.json $OUT/lane$n-results.json 2>/dev/null; echo "lane $n main exit $(cat $D/$n/main-exit)" >> $OUT/timeline.txt; done
# 5 analysis
TA=$(date +%s%N); python3 $H/analyze7fp.py $D > $OUT/analysis.txt 2>&1; cp $D/analysis.json $OUT/ 2>/dev/null; log "analysis done in $(ms $TA) ms (exit $?)"
# 6 WJ or PSR
python3 - $D $OUT <<'PY' > $OUT/next.txt
import json, sys, posixpath as pp
D, O = sys.argv[1:]
a = json.load(open(D + '/analysis.json')); plan = json.load(open(D + '/plan.json')); order = plan['order'].split()
if a['wj']: print('WJ'); sys.exit()
res = {}
for n in plan['lanes']:
    try:
        for f in json.load(open('%s/lane%s-results.json' % (O, n)))['testResults']: res[f['name']] = f['status']
    except OSError: pass
ids = dict(l.split() for l in open(O + '/ids.txt') if l.strip())
unp = [k for k in order if a['verdict'][k] != 'PROVEN']
red = [k for k in order if a['verdict'][k] == 'PROVEN' and not any(n.endswith('/' + ids[k]) and s == 'passed' for n, s in res.items())]
print('PSR ' + ' '.join(k for k in order if k in set(unp) | set(red)))
PY
NEXT=$(cat $OUT/next.txt)
if [ "${NEXT%% *}" = WJ ]; then
  log "JOB -> WJ: $(python3 -c "import json; print(' | '.join(json.load(open('$D/analysis.json'))['wj'])[:400])")"
  TW=$(date +%s%N); OUT=$OUT/wj bash $H/rekey_serial.sh > /dev/null; log "WJ done in $(ms $TW) ms"
elif [ "$NEXT" != PSR ]; then
  CH=$(python3 $H/chain.py $D ${NEXT#PSR }); echo "$CH" > $OUT/psr-files.txt
  log "PSR: $(echo ${NEXT#PSR } | wc -w) unproven or red files, chain $(echo $CH | wc -w) files"
  TP=$(date +%s%N); umount -R $D/1/root $D/1/pg/img 2>/dev/null
  n=9; python3 -c "import json; p=json.load(open('$D/plan.json')); p['lanes']={'9': '$CH'}; json.dump(p, open('$D/plan-psr.json','w'))"
  (unshare -m -p -f -n --propagation private bash -c "touch_go() { while [ ! -s $D/9/ns ]; do sleep 0.2; done; touch $D/9/go; }; touch_go & bash $H/run_lane_pg.sh 9 $CH") > $D/l9.log 2>&1
  cp $D/9/results.json $OUT/psr-results.json 2>/dev/null; cp $D/9/runner.log $OUT/psr-runner.log; log "PSR done in $(ms $TP) ms (main exit $(cat $D/9/main-exit))"
else log "every file PROVEN and green: no PSR"; fi
log "TOTAL test step through the prototype: $(ms $T0) ms"
