#!/bin/bash
# clean.sh OUT : our side of plan 8g G8 for Step 0: the job from a clean checkout on this machine (services, checkout,
# pnpm, install with an empty pnpm store, prisma generate, package build, test database, durability off, then the
# test step through the prototype with 2 lanes), wall time MEASURED, with the CPU count.
H=$(cd $(dirname $0) && pwd); O=$1; mkdir -p $O
rm -rf /home/runner/rekey /home/runner/.local/share/pnpm /home/runner/.cache/pnpm /srv/s0/pg
t=$(date +%s%N)
bash $H/rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc > $O/setup.txt 2>&1
s=$(date +%s%N)
bash $H/proto.sh $O/proto 2 > $O/proto.txt 2>&1
e=$(date +%s%N)
echo "setup_ms $(( (s-t)/1000000 )) test_step_ms $(( (e-s)/1000000 )) job_ms $(( (e-t)/1000000 )) cpus $(nproc)" | tee $O/wall.txt
