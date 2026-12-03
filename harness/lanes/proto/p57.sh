#!/bin/bash
# p57.sh : the rest of P5 and P7 after engine run 1 (/srv/s1/r1): P5's arm without the overlap (OVERLAP=0), engine runs
# 2 and 3, then the job from a clean checkout through the prototype (per-file arm), one at a time.
H=$(cd $(dirname $0) && pwd)
OVERLAP=0 ARM=perfile bash $H/proto_m.sh /srv/s1/r-noov 2
for i in 2 3; do ARM=perfile bash $H/proto_m.sh /srv/s1/r$i 2; done
rm -rf /home/runner/rekey /home/runner/.local/share/pnpm /home/runner/.cache/pnpm /srv/s0/pg; mkdir -p /srv/s1/clean
t=$(date +%s%N); bash $H/rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc > /srv/s1/clean/setup.txt 2>&1; s=$(date +%s%N)
ARM=perfile bash $H/proto_m.sh /srv/s1/clean/proto 2 > /srv/s1/clean/proto.txt 2>&1; e=$(date +%s%N)
echo "setup_ms $(( (s-t)/1000000 )) test_step_ms $(( (e-s)/1000000 )) job_ms $(( (e-t)/1000000 )) cpus $(nproc)" > /srv/s1/clean/wall.txt
echo p57 done
