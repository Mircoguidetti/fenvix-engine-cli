#!/bin/bash
# formbricks/tri.sh : the triangle exam's runs for formbricks (new-brain specs/20261204-triangle-exam-scan.md with
# Amendments 1-2; main-eng-review-triangle-coverage-20261204.md). Run as root from anywhere, one app at a time.
#   tri.sh probe PDIR          step 1: 2-lane proto_m.sh after job.sh; df before, store real blocks (max) and du after
#   tri.sh serial RUNDIR       a serial run: job.sh, `step prep` around app_prep, serial.sh
#   tri.sh engine RUNDIR       an engine run: job.sh, proto_m.sh RUNDIR $LANES
#   tri.sh rerun FILE RUNDIR   one rerun of FILE alone (serial.sh with FILES), in the checkout left by the last run
# Every RUNDIR / OUT is new: refused if it exists (Amendment 1, 2). Before every run: docker rm -f of every container,
# then services.sh (step 3). machine.json: exactly job.machine() of the exam pin's worktree, flat, at the run's start.
set -u
H=$(cd $(dirname $0)/.. && pwd); EXAM=${EXAM:-/srv/exam-wt}; LANES=${LANES:-2}   # the scan's S = 2 (REPORT-SCAN-formbricks.md), capped at 3
fresh(){ [ ! -e "$1" ] || { echo "tri.sh: $1 exists: refused (a new, empty OUT for every run)" >&2; exit 3; }; mkdir -p "$1"; chmod 777 "$1"; }
machine(){ python3 -c 'import sys,json;sys.path.insert(0,sys.argv[2]+"/harness/exam");import job;json.dump(job.machine(),open(sys.argv[1],"w"))' "$1/machine.json" $EXAM; }
services(){ c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null; bash $H/formbricks/services.sh; }
storemax(){ local f=$1 mx=0 k; while [ ! -e $f.stop ]; do for s in /srv/lanes-img/store-formbricks-*.ext4; do [ -e $s ] && { k=$(du -k $s | cut -f1); [ $k -gt $mx ] && mx=$k && echo $mx > $f; }; done; sleep 15; done; }
case $1 in
probe)
  P=$2; fresh $P; machine $P; services > $P/services.txt 2>&1 || exit 3
  bash $H/formbricks/job.sh $P || exit 3
  df -k /srv/lanes-img /srv > $P/df-before.txt 2>&1; mkdir -p /srv/lanes-img; df -k /srv/lanes-img > $P/df-before.txt
  storemax $P/store-max-kb & SM=$!
  [ ! -e $P/out ] || exit 3
  APP=formbricks bash $H/proto_m.sh $P/out 2 > $P/proto.txt 2>&1
  touch $P/store-max-kb.stop; wait $SM; rm -f $P/store-max-kb.stop
  du -sk /home/runner/formbricks > $P/du-checkout.txt; df -k /srv/lanes-img > $P/df-after.txt
  ls $P/out/merged.json && echo "probe: merged.json present; next $(cat $P/out/next.txt 2>/dev/null || echo 'absent (wj)')" ;;
serial)
  D=$2; fresh $D; machine $D; services > $D/services.txt 2>&1 || exit 3
  bash $H/formbricks/job.sh $D || exit 3
  ( . $H/formbricks/testenv.sh; . $H/formbricks/app.sh; t=$(date +%s%N); app_prep > $D/prep.log 2>&1 || exit 3; echo "step prep $(( ($(date +%s%N)-t)/1000000 ))" >> $D/steps.txt ) || exit 3
  bash $H/formbricks/serial.sh $D > $D/serial.out 2>&1; echo "serial: exit $(cat $D/exit) wall $(cat $D/wall_ms)" ;;
engine)
  D=$2; fresh $D; machine $D; services > $D/services.txt 2>&1 || exit 3
  bash $H/formbricks/job.sh $D || exit 3
  df -k /srv/lanes-img > $D/df-before.txt; storemax $D/store-max-kb & SM=$!
  APP=formbricks bash $H/proto_m.sh $D $LANES > $D/proto.txt 2>&1
  touch $D/store-max-kb.stop; wait $SM; rm -f $D/store-max-kb.stop
  echo "engine: next $(cat $D/next.txt 2>/dev/null || echo 'absent (wj)'); merged.json $([ -s $D/merged.json ] && echo present || echo ABSENT)" ;;
rerun)
  F=$2; D=$3; fresh $D; services > $D/services.txt 2>&1 || exit 3
  FILES=$F bash $H/formbricks/serial.sh $D > $D/serial.out 2>&1; echo "rerun $F: exit $(cat $D/exit)" ;;
*) echo "usage: tri.sh probe|serial|engine|rerun ..." >&2; exit 2 ;;
esac
