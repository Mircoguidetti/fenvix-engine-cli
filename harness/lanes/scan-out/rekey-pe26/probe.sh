#!/bin/bash
# rekey 1/4 (2 lanes) on M0's pin e26129991 (scratch /srv/pe26, engine unchanged): the reset-hold fix's exam, seed F7
# (coordinator 18:45). The configured serial once (serial.sh, as scan_app.sh: its wall is the serial wall), then
# proto_m.sh with 2 lanes. Nothing else on the machine; OUT new.
set -u; P=/srv/pe26/harness/lanes/proto; D=/srv/tri/rekey-pe26-1
[ ! -e $D ] || { echo "$D exists: refused"; exit 3; }; mkdir -p $D
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
date +%s%N > $D/t0
bash $P/rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc > $D/setup.log 2> $D/setup-steps.txt || { echo "setup failed" > $D/fail; exit 3; }
SHARD=1/4 bash $P/rekey/serial.sh $D/serial > $D/serial.log 2>&1
cd /srv/pe26 && SHARD=1/4 APP=rekey bash $P/proto_m.sh $D/out 2 > $D/proto.txt 2>&1
date +%s%N > $D/t1; echo done > $D/probe.done
