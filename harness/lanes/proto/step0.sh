#!/bin/bash
# step0.sh OUT : the step-0 measurement on rekey "API tests (1/4)". 3 serial runs (the reference) and 3 prototype runs
# (NL=2 lanes), each a whole job from a clean checkout: services started fresh, checkout, install, generate, build,
# CREATE DATABASE, durability off (rekey_setup.sh), then the test step. Job wall = setup + test step, MEASURED.
H=$(cd $(dirname $0) && pwd); OUT=${1:?}; mkdir -p $OUT; bash $H/machine_prep.sh > $OUT/machine.txt
echo "cpus $(nproc); $(uname -r); node $(/opt/node24/bin/node --version)" >> $OUT/machine.txt
ms() { echo $(( ($(date +%s%N)-$1)/1000000 )); }
for arm in ${ARMS:-ser1 ser2 ser3 pro1 pro2 pro3}; do
  [ -f $OUT/$arm/job-wall.txt ] && continue
  rm -rf $OUT/$arm; mkdir -p $OUT/$arm; T=$(date +%s%N)
  bash $H/rekey_setup.sh all 2> $OUT/$arm/setup.txt; S=$(ms $T)
  case $arm in
    ser*) OUT=$OUT/$arm bash $H/rekey_serial.sh > /dev/null ;;
    pro*) bash $H/proto_run.sh $OUT/$arm > $OUT/$arm/proto.log 2>&1 ;;
  esac
  echo "$arm setup $S ms, job $(ms $T) ms" | tee $OUT/$arm/job-wall.txt
done
